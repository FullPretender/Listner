"""System tray icon with state colours and a context menu."""

from __future__ import annotations

from PySide6.QtCore import QObject, Signal
from PySide6.QtWidgets import QMenu, QSystemTrayIcon

from ..state import State
from .icons import all_icons


class Tray(QObject):
    showRequested = Signal()
    toggleRecordingRequested = Signal()
    settingsRequested = Signal()
    quitRequested = Signal()

    _TOOLTIPS = {
        State.LOADING: "Listner: загрузка модели…",
        State.IDLE: "Listner: готов",
        State.RECORDING: "Listner: идёт запись",
        State.TRANSCRIBING: "Listner: расшифровка…",
        State.ERROR: "Listner: ошибка модели",
    }

    def __init__(self, parent=None):
        super().__init__(parent)
        self._icons = all_icons()
        self.icon = QSystemTrayIcon(self._icons[State.LOADING], self)
        menu = QMenu()
        self._show = menu.addAction("Показать окно", self.showRequested.emit)
        self._record = menu.addAction("Начать запись", self.toggleRecordingRequested.emit)
        menu.addAction("Настройки…", self.settingsRequested.emit)
        menu.addSeparator()
        menu.addAction("Выход", self.quitRequested.emit)
        self._menu = menu  # keep a reference
        self.icon.setContextMenu(menu)
        self.icon.activated.connect(self._on_activated)
        self.set_state(State.LOADING)

    @staticmethod
    def available() -> bool:
        return QSystemTrayIcon.isSystemTrayAvailable()

    def show(self) -> None:
        self.icon.show()

    def hide(self) -> None:
        self.icon.hide()

    def _on_activated(self, reason) -> None:
        if reason in (QSystemTrayIcon.Trigger, QSystemTrayIcon.DoubleClick):
            self.showRequested.emit()

    def set_state(self, state: State) -> None:
        self.icon.setIcon(self._icons[state])
        self.icon.setToolTip(self._TOOLTIPS[state])
        self._record.setText("Остановить запись" if state == State.RECORDING else "Начать запись")
        self._record.setEnabled(state in (State.IDLE, State.RECORDING, State.ERROR))

    def notify(self, message: str, error: bool = False) -> None:
        icon = QSystemTrayIcon.Critical if error else QSystemTrayIcon.Information
        self.icon.showMessage("Listner", message, icon, 4000)
