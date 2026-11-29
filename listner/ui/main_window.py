"""Main (small) window: record button, text field, copy / paste / clear."""

from __future__ import annotations

from typing import Optional

from PySide6.QtCore import Qt, QTimer, Signal
from PySide6.QtGui import QGuiApplication
from PySide6.QtWidgets import (
    QComboBox,
    QHBoxLayout,
    QLabel,
    QPlainTextEdit,
    QProgressBar,
    QPushButton,
    QVBoxLayout,
    QWidget,
)

from .. import paste
from ..config import Config
from ..engine import Engine
from ..hotkey import pretty_combo
from ..state import State

_RECORD_IDLE_CSS = "QPushButton { background:#2b8a3e; color:white; font-size:15px; font-weight:bold; border-radius:6px; padding:8px; } QPushButton:disabled { background:#8a8f98; }"
_RECORD_ACTIVE_CSS = "QPushButton { background:#e5383b; color:white; font-size:15px; font-weight:bold; border-radius:6px; padding:8px; }"


class MainWindow(QWidget):
    settingsRequested = Signal()
    quitRequested = Signal()

    def __init__(self, engine: Engine, config: Config, tray_available: bool = True):
        super().__init__()
        self.engine = engine
        self.config = config
        self._tray_available = tray_available
        self._really_quit = False
        self._last_foreign: Optional[int] = None  # last active window that is not ours
        self._history: list = []
        self._notice_timer = QTimer(self, singleShot=True)
        self._notice_timer.timeout.connect(self._refresh_status)

        self.setWindowTitle("Listner")
        self.resize(440, 380)
        self.setMinimumSize(360, 300)
        self._apply_window_flags()
        self._build()

        engine.stateChanged.connect(self._on_state)
        engine.textReady.connect(self.append_text)
        engine.notice.connect(lambda m: self.show_notice(m))
        engine.errorOccurred.connect(lambda m: self.show_notice(m, error=True))

        self._tick = QTimer(self, interval=100)
        self._tick.timeout.connect(self._on_tick)
        self._tick.start()
        self._focus_poll = QTimer(self, interval=1000)
        self._focus_poll.timeout.connect(self._track_foreign_window)
        self._focus_poll.start()
        self._on_state(engine.state.value)

    # ---- construction ----
    def _build(self) -> None:
        root = QVBoxLayout(self)

        top = QHBoxLayout()
        self.record_btn = QPushButton("● Запись")
        self.record_btn.setMinimumHeight(44)
        self.record_btn.clicked.connect(lambda: self._on_record_clicked())
        self.cancel_btn = QPushButton("Отмена")
        self.cancel_btn.setToolTip("Отменить запись без расшифровки")
        self.cancel_btn.setMinimumHeight(44)
        self.cancel_btn.clicked.connect(self.engine.cancel_recording)
        self.cancel_btn.hide()
        self.settings_btn = QPushButton("⚙")
        self.settings_btn.setToolTip("Настройки")
        self.settings_btn.setMinimumHeight(44)
        self.settings_btn.setFixedWidth(44)
        self.settings_btn.clicked.connect(self.settingsRequested)
        top.addWidget(self.record_btn, 1)
        top.addWidget(self.cancel_btn)
        top.addWidget(self.settings_btn)
        root.addLayout(top)

        self.status = QLabel()
        self.status.setWordWrap(True)
        self.level = QProgressBar()
        self.level.setRange(0, 100)
        self.level.setTextVisible(False)
        self.level.setFixedHeight(6)
        root.addWidget(self.status)
        root.addWidget(self.level)

        self.text = QPlainTextEdit()
        self.text.setPlaceholderText("Здесь появится расшифрованный текст…")
        self.text.textChanged.connect(self._update_counter)
        root.addWidget(self.text, 1)

        row = QHBoxLayout()
        self.copy_btn = QPushButton("Копировать")
        self.copy_btn.setToolTip("Копировать выделенное (или весь текст) в буфер обмена")
        self.copy_btn.clicked.connect(self.copy_text)
        self.paste_btn = QPushButton("Вставить в окно")
        self.paste_btn.setToolTip("Вставить текст в последнее активное окно")
        self.paste_btn.clicked.connect(self.paste_to_active)
        self.clear_btn = QPushButton("Очистить")
        self.clear_btn.clicked.connect(self.text.clear)
        row.addWidget(self.copy_btn)
        row.addWidget(self.paste_btn)
        row.addWidget(self.clear_btn)
        root.addLayout(row)

        bottom = QHBoxLayout()
        self.history_box = QComboBox()
        self.history_box.addItem("История…")
        self.history_box.setToolTip("Последние расшифровки: выберите, чтобы добавить в поле")
        self.history_box.activated.connect(self._on_history_chosen)
        self.counter = QLabel("0 симв.")
        self.counter.setStyleSheet("color: gray;")
        bottom.addWidget(self.history_box, 1)
        bottom.addWidget(self.counter)
        root.addLayout(bottom)

        self.hint = QLabel()
        self.hint.setStyleSheet("color: gray;")
        root.addWidget(self.hint)
        self.refresh_hint()

    # ---- window behaviour ----
    def _apply_window_flags(self) -> None:
        self.setWindowFlag(Qt.WindowStaysOnTopHint, self.config.always_on_top)

    def apply_config(self, config: Config) -> None:
        self.config = config
        was_visible = self.isVisible()
        self._apply_window_flags()
        if was_visible:
            self.show()  # changing window flags hides the window
        self.refresh_hint()

    def refresh_hint(self) -> None:
        mode = "переключатель" if self.config.hotkey_mode == "toggle" else "удержание"
        self.hint.setText(f"Горячая клавиша: {pretty_combo(self.config.hotkey)} ({mode})")

    def own_window_ids(self) -> set:
        return {int(self.winId())}

    def quit_for_real(self) -> None:
        self._really_quit = True
        self.close()

    def closeEvent(self, event) -> None:
        if self._tray_available and not self._really_quit:
            event.ignore()
            self.hide()  # keep living in the tray
        else:
            event.accept()
            self.quitRequested.emit()

    # ---- text actions ----
    def append_text(self, text: str) -> None:
        if not text:
            return
        existing = self.text.toPlainText()
        sep = self.config.append_separator if existing and not existing.endswith((" ", "\n")) else ""
        cursor = self.text.textCursor()
        cursor.movePosition(cursor.MoveOperation.End)
        cursor.insertText(sep + text)
        self.text.setTextCursor(cursor)
        self.text.ensureCursorVisible()
        self._remember(text)

    def _remember(self, text: str) -> None:
        self._history.insert(0, text)
        del self._history[self.config.history_size :]
        self.history_box.clear()
        self.history_box.addItem("История…")
        for item in self._history:
            label = item if len(item) <= 60 else item[:57] + "…"
            self.history_box.addItem(label)

    def _on_history_chosen(self, index: int) -> None:
        if index > 0:
            self.append_text(self._history[index - 1])
        self.history_box.setCurrentIndex(0)

    def _current_text(self) -> str:
        sel = self.text.textCursor().selectedText().replace("\u2029", "\n")
        return sel if sel else self.text.toPlainText()

    def copy_text(self) -> None:
        text = self._current_text()
        if not text:
            self.show_notice("Нечего копировать")
            return
        QGuiApplication.clipboard().setText(text)
        self.show_notice("Скопировано в буфер обмена")

    def paste_to_active(self) -> None:
        text = self._current_text()
        if not text:
            self.show_notice("Нечего вставлять")
            return
        if self._last_foreign is None:
            self.show_notice("Нет окна для вставки: сначала переключитесь в нужное приложение", error=True)
            return
        self.engine.paste_text_async(text, self._last_foreign)

    def _update_counter(self) -> None:
        self.counter.setText(f"{len(self.text.toPlainText())} симв.")

    def _track_foreign_window(self) -> None:
        if self.isActiveWindow():
            return
        wid = paste.get_active_window()
        if wid is not None and wid not in self.own_window_ids():
            self._last_foreign = wid

    # ---- state ----
    def _on_record_clicked(self) -> None:
        if self.engine.state == State.ERROR:
            self.engine.retry_load()
        else:
            self.engine.toggle("ui")

    def _on_state(self, value: str) -> None:
        state = State(value)
        recording = state == State.RECORDING
        self.record_btn.setEnabled(state in (State.IDLE, State.RECORDING, State.ERROR))
        self.record_btn.setText("■ Стоп" if recording else ("Повторить загрузку" if state == State.ERROR else "● Запись"))
        self.record_btn.setStyleSheet(_RECORD_ACTIVE_CSS if recording else _RECORD_IDLE_CSS)
        self.cancel_btn.setVisible(recording)
        if not recording:
            self.level.setValue(0)
        self._refresh_status()

    def _refresh_status(self) -> None:
        state = self.engine.state
        if state == State.LOADING:
            text = "Загрузка модели… (при первом запуске скачивается ~500 МБ)"
        elif state == State.IDLE:
            text = "Готово"
        elif state == State.RECORDING:
            text = self._recording_text()
        elif state == State.TRANSCRIBING:
            text = "Расшифровка…"
        else:
            text = "Ошибка загрузки модели"
        self.status.setStyleSheet("")
        self.status.setText(text)

    def _recording_text(self) -> str:
        secs = int(self.engine.elapsed())
        return f"Идёт запись  {secs // 60:02d}:{secs % 60:02d}"

    def _on_tick(self) -> None:
        if self.engine.state == State.RECORDING and not self._notice_timer.isActive():
            self.status.setText(self._recording_text())
        if self.engine.state == State.RECORDING:
            self.level.setValue(int(self.engine.level() * 100))

    def show_notice(self, message: str, error: bool = False) -> None:
        self.status.setStyleSheet("color: #c92a2a;" if error else "color: #1c7ed6;")
        self.status.setText(message)
        self._notice_timer.start(4000)
