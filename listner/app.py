"""Application wiring: engine + window + tray + global hotkey + settings."""

from __future__ import annotations

import logging
from typing import Callable, Optional

from PySide6.QtCore import QObject, Signal
from PySide6.QtWidgets import QDialog

from . import autostart
from .config import Config
from .engine import Engine
from .hotkey import HotkeyListener
from .state import State
from .ui.main_window import MainWindow
from .ui.settings import SettingsDialog
from .ui.tray import Tray

log = logging.getLogger(__name__)


class _HotkeyBridge(QObject):
    """pynput callbacks arrive on its thread; Qt signals queue them onto the GUI thread."""

    toggle = Signal()
    holdStart = Signal()
    holdStop = Signal()


class ListnerApp(QObject):
    def __init__(self, config: Config):
        super().__init__()
        self.config = config
        self._dialog: Optional[SettingsDialog] = None

        self.tray_available = Tray.available()
        self.engine = Engine(config, self._own_window_ids)
        self.window = MainWindow(self.engine, config, tray_available=self.tray_available)
        self.window.settingsRequested.connect(self.open_settings)
        self.window.quitRequested.connect(self.quit)

        self.tray: Optional[Tray] = None
        if self.tray_available:
            self.tray = Tray()
            self.tray.showRequested.connect(self.toggle_window)
            self.tray.toggleRecordingRequested.connect(lambda: self.engine.toggle("tray"))
            self.tray.settingsRequested.connect(self.open_settings)
            self.tray.quitRequested.connect(self.quit)
            self.tray.show()
            self.engine.stateChanged.connect(lambda v: self.tray.set_state(State(v)))
            self.engine.errorOccurred.connect(lambda m: self.tray.notify(m, error=True))
            self.engine.notice.connect(self._notice_to_tray)
        else:
            log.warning("system tray is not available; running without it")

        bridge = _HotkeyBridge()
        bridge.toggle.connect(lambda: self.engine.toggle("hotkey"))
        bridge.holdStart.connect(lambda: self.engine.hold_start("hotkey"))
        bridge.holdStop.connect(self.engine.hold_stop)
        self._bridge = bridge
        self.hotkeys = HotkeyListener(
            config.hotkey,
            config.hotkey_mode,
            on_toggle=bridge.toggle.emit,
            on_hold_start=bridge.holdStart.emit,
            on_hold_stop=bridge.holdStop.emit,
        )

    # ---- lifecycle ----
    def start(self, show_window: bool = True) -> None:
        try:
            self.hotkeys.start()
        except Exception as exc:
            log.exception("global hotkey listener failed")
            self.window.show_notice(f"Глобальная клавиша недоступна: {exc}", error=True)
        self.engine.load_model()
        if show_window or not self.tray_available:
            self.show_window()

    def quit(self) -> None:
        from PySide6.QtWidgets import QApplication

        self.engine.cancel_recording()
        self.hotkeys.stop()
        if self.tray:
            self.tray.hide()
        self.window.quit_for_real()
        QApplication.quit()

    # ---- window ----
    def show_window(self) -> None:
        self.window.show()
        self.window.raise_()
        self.window.activateWindow()

    def toggle_window(self) -> None:
        if self.window.isVisible() and self.window.isActiveWindow():
            self.window.hide()
        else:
            self.show_window()

    def _own_window_ids(self) -> set:
        ids = self.window.own_window_ids()
        if self._dialog is not None:
            ids.add(int(self._dialog.winId()))
        return ids

    def _notice_to_tray(self, message: str) -> None:
        if self.tray and not self.window.isVisible():
            self.tray.notify(message)

    # ---- settings ----
    def open_settings(self) -> None:
        if self._dialog is not None:
            self._dialog.raise_()
            return
        self.config.autostart = autostart.is_enabled()
        parent = self.window if self.window.isVisible() else None
        dialog = SettingsDialog(self.config, self.hotkeys.begin_capture, self.hotkeys.cancel_capture, parent)
        self._dialog = dialog
        try:
            accepted = dialog.exec() == QDialog.Accepted
        finally:
            self._dialog = None
        if accepted:
            self.apply_config(dialog.result_config())

    def apply_config(self, config: Config) -> None:
        self.config = config
        config.save()
        self.engine.apply_config(config)
        self.hotkeys.configure(config.hotkey, config.hotkey_mode)
        self.window.apply_config(config)
        try:
            autostart.set_enabled(config.autostart)
        except OSError:
            log.exception("could not update autostart entry")
