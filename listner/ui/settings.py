"""Settings dialog."""

from __future__ import annotations

import copy
from typing import Callable, Optional

from PySide6.QtCore import Qt, QTimer, Signal
from PySide6.QtWidgets import (
    QCheckBox,
    QComboBox,
    QDialog,
    QDialogButtonBox,
    QFormLayout,
    QHBoxLayout,
    QLabel,
    QPushButton,
    QVBoxLayout,
)

from .. import version_string
from ..config import Config
from ..hotkey import pretty_combo
from ..recorder import list_input_devices


class SettingsDialog(QDialog):
    """Edits a copy of the config; `result_config()` returns it after accept()."""

    _captured = Signal(object)

    def __init__(
        self,
        config: Config,
        begin_capture: Callable[[Callable[[Optional[str]], None]], None],
        cancel_capture: Callable[[], None],
        parent=None,
    ):
        super().__init__(parent)
        self.setWindowTitle("Настройки Listner")
        self._cfg = copy.deepcopy(config)
        self._begin_capture = begin_capture
        self._cancel_capture = cancel_capture
        self._capturing = False
        self._captured.connect(self._on_captured)
        self._capture_timeout = QTimer(self, singleShot=True, interval=10000)
        self._capture_timeout.timeout.connect(self._stop_capture)

        form = QFormLayout()

        self.mode = QComboBox()
        self.mode.addItem("Переключатель: нажал - запись, ещё раз - стоп", "toggle")
        self.mode.addItem("Удержание: держу - запись, отпустил - стоп", "hold")
        self.mode.setCurrentIndex(0 if self._cfg.hotkey_mode == "toggle" else 1)
        form.addRow("Режим клавиши", self.mode)

        row = QHBoxLayout()
        self.hotkey_label = QLabel(pretty_combo(self._cfg.hotkey))
        self.hotkey_btn = QPushButton("Изменить…")
        self.hotkey_btn.clicked.connect(self._start_capture)
        row.addWidget(self.hotkey_label, 1)
        row.addWidget(self.hotkey_btn)
        form.addRow("Горячая клавиша", row)

        self.device = QComboBox()
        self.device.addItem("Системный по умолчанию", None)
        for _idx, name in list_input_devices():
            self.device.addItem(name, name)
        i = self.device.findData(self._cfg.input_device)
        self.device.setCurrentIndex(max(0, i))
        form.addRow("Микрофон", self.device)

        self.separator = QComboBox()
        self.separator.addItem("Пробел", " ")
        self.separator.addItem("Новая строка", "\n")
        self.separator.setCurrentIndex(1 if self._cfg.append_separator == "\n" else 0)
        form.addRow("Между фразами", self.separator)

        self.auto_paste = self._check("Вставлять текст в активное окно после расшифровки (при запуске хоткеем)", self._cfg.auto_paste)
        self.auto_copy = self._check("Оставлять результат в буфере обмена", self._cfg.auto_copy)
        self.restore = self._check("Возвращать прежний буфер после вставки (если буфер не оставляется)", self._cfg.restore_clipboard)
        self.on_top = self._check("Окно поверх остальных", self._cfg.always_on_top)
        self.sounds = self._check("Звуковые сигналы начала и конца записи", self._cfg.sounds)
        self.autostart = self._check("Запускать при входе в систему", self._cfg.autostart)

        layout = QVBoxLayout(self)
        layout.addLayout(form)
        for box in (self.auto_paste, self.auto_copy, self.restore, self.on_top, self.sounds, self.autostart):
            layout.addWidget(box)
        version = QLabel(f"Версия: {version_string()}")
        version.setStyleSheet("color: gray;")
        version.setTextInteractionFlags(Qt.TextSelectableByMouse)
        layout.addWidget(version)
        buttons = QDialogButtonBox(QDialogButtonBox.Ok | QDialogButtonBox.Cancel)
        buttons.accepted.connect(self.accept)
        buttons.rejected.connect(self.reject)
        layout.addWidget(buttons)

    @staticmethod
    def _check(text: str, value: bool) -> QCheckBox:
        box = QCheckBox(text)
        box.setChecked(bool(value))
        return box

    # ---- hotkey capture ----
    def _start_capture(self) -> None:
        if self._capturing:
            self._stop_capture()
            return
        self._capturing = True
        self.hotkey_btn.setText("Отмена")
        self.hotkey_label.setText("Нажмите комбинацию… (Esc - отмена)")
        self._capture_timeout.start()
        self._begin_capture(self._captured.emit)  # called from the pynput thread

    def _stop_capture(self) -> None:
        self._cancel_capture()
        self._finish_capture_ui(None)

    def _on_captured(self, combo) -> None:
        self._finish_capture_ui(combo)

    def _finish_capture_ui(self, combo: Optional[str]) -> None:
        self._capture_timeout.stop()
        self._capturing = False
        self.hotkey_btn.setText("Изменить…")
        if combo:
            self._cfg.hotkey = combo
        self.hotkey_label.setText(pretty_combo(self._cfg.hotkey))

    def done(self, code: int) -> None:
        if self._capturing:
            self._cancel_capture()
            self._capturing = False
        super().done(code)

    # ---- result ----
    def result_config(self) -> Config:
        c = self._cfg
        c.hotkey_mode = self.mode.currentData()
        c.input_device = self.device.currentData()
        c.append_separator = self.separator.currentData()
        c.auto_paste = self.auto_paste.isChecked()
        c.auto_copy = self.auto_copy.isChecked()
        c.restore_clipboard = self.restore.isChecked()
        c.always_on_top = self.on_top.isChecked()
        c.sounds = self.sounds.isChecked()
        c.autostart = self.autostart.isChecked()
        return c.validate()
