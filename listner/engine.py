"""Engine: ties recorder, transcriber, state machine and paste together (Qt signals)."""

from __future__ import annotations

import logging
import threading
from typing import Callable, Optional, Set

import numpy as np
from PySide6.QtCore import QObject, Signal

from . import paste, sounds
from .config import Config
from .recorder import SAMPLE_RATE, Recorder, RecorderError
from .state import State, StateMachine
from .transcriber import Transcriber, check_audio

log = logging.getLogger(__name__)

_BUSY_NOTICES = {
    State.LOADING: "Модель ещё загружается, подождите…",
    State.TRANSCRIBING: "Идёт расшифровка, подождите…",
    State.ERROR: "Модель не загружена. Нажмите кнопку записи, чтобы повторить.",
}


class Engine(QObject):
    stateChanged = Signal(str)  # State value
    textReady = Signal(str)  # a new recognised fragment
    notice = Signal(str)  # short info for the status line
    errorOccurred = Signal(str)  # something went wrong (also shown as tray notification)
    _limitHit = Signal()

    def __init__(self, config: Config, own_windows: Callable[[], Set[int]], parent=None):
        super().__init__(parent)
        self.config = config
        self._own_windows = own_windows
        self.sm = StateMachine(on_change=lambda old, new: self.stateChanged.emit(new.value))
        self.transcriber = self._make_transcriber()
        self.recorder: Optional[Recorder] = None
        self._target: Optional[int] = None
        self._started_by_hold = False
        self._limitHit.connect(self.stop_recording)

    # ---- setup ----
    def _make_transcriber(self) -> Transcriber:
        c = self.config
        return Transcriber(c.model, c.language, c.beam_size, c.cpu_threads, c.initial_prompt)

    def apply_config(self, config: Config) -> None:
        """Settings that can change at runtime (the model itself needs a restart)."""
        self.config = config
        t = self.transcriber
        t.language, t.beam_size, t.initial_prompt = config.language, config.beam_size, config.initial_prompt or None

    @property
    def state(self) -> State:
        return self.sm.state

    # ---- model ----
    def load_model(self) -> None:
        def run():
            try:
                self.transcriber.load()
                self.sm.model_ready()
            except Exception as exc:
                log.exception("model load failed")
                self.sm.model_failed()
                self.errorOccurred.emit(f"Не удалось загрузить модель: {exc}")

        threading.Thread(target=run, name="model-load", daemon=True).start()

    def retry_load(self) -> None:
        if self.sm.retry_load():
            self.load_model()

    # ---- live info for the UI ----
    def level(self) -> float:
        return self.recorder.level if self.recorder else 0.0

    def elapsed(self) -> float:
        return self.recorder.elapsed if self.recorder else 0.0

    # ---- recording control (GUI thread) ----
    def toggle(self, source: str = "ui") -> None:
        if self.sm.state == State.RECORDING:
            self.stop_recording()
        else:
            self.start_recording(source)

    def hold_start(self, source: str = "hotkey") -> None:
        self.start_recording(source, hold=True)

    def hold_stop(self) -> None:
        if self.sm.state == State.RECORDING and self._started_by_hold:
            self.stop_recording()

    def start_recording(self, source: str = "ui", hold: bool = False) -> bool:
        if self.sm.state == State.ERROR:
            self.retry_load()
            return False
        if not self.sm.start_recording():
            msg = _BUSY_NOTICES.get(self.sm.state)
            if msg:
                self.notice.emit(msg)
            return False
        # Remember where the text should go. Starting from our own window means "stay in the field".
        target = None
        if source != "ui":
            wid = paste.get_active_window()
            if wid is not None and wid not in self._own_windows():
                target = wid
        self._target = target
        self._started_by_hold = hold
        if self.config.sounds:
            sounds.play("start", block=True)  # finish before opening the mic so it is not recorded
        rec = Recorder(self.config.input_device, self.config.max_record_seconds, on_limit=self._limitHit.emit)
        try:
            rec.start()
        except RecorderError as exc:
            self.sm.abort_start()
            self.errorOccurred.emit(str(exc))
            return False
        self.recorder = rec
        return True

    def stop_recording(self) -> None:
        if not self.sm.stop_recording():
            return
        rec, self.recorder = self.recorder, None
        audio = rec.stop() if rec else np.zeros(0, dtype=np.float32)
        if self.config.sounds:
            sounds.play("stop")
        threading.Thread(target=self._work, args=(audio, self._target), name="transcribe", daemon=True).start()

    def cancel_recording(self) -> None:
        if self.sm.cancel_recording():
            rec, self.recorder = self.recorder, None
            if rec:
                rec.cancel()
            self.notice.emit("Запись отменена")

    # ---- background work ----
    def _work(self, audio: np.ndarray, target: Optional[int]) -> None:
        cfg = self.config
        try:
            check = check_audio(audio, SAMPLE_RATE, cfg.min_record_seconds, cfg.min_peak)
            if not check.ok:
                self.notice.emit(check.reason)
                return
            text = self.transcriber.transcribe(audio)
            if not text:
                self.notice.emit("Речь не распознана")
                return
            self.textReady.emit(text)
            if cfg.auto_copy:
                paste.set_clipboard(text)
            if cfg.auto_paste and target is not None:
                ok = paste.paste_text(
                    text,
                    target,
                    cfg.terminal_classes,
                    restore_clipboard=cfg.restore_clipboard and not cfg.auto_copy,
                )
                if not ok:
                    self.notice.emit("Не удалось вставить текст (проверьте xdotool и xclip)")
        except Exception as exc:
            log.exception("transcription failed")
            self.errorOccurred.emit(f"Ошибка расшифровки: {exc}")
        finally:
            self.sm.finish_transcribing()

    def paste_text_async(self, text: str, target: Optional[int]) -> None:
        """Paste arbitrary text (used by the 'paste into active window' button)."""
        cfg = self.config

        def run():
            ok = paste.paste_text(text, target, cfg.terminal_classes, restore_clipboard=cfg.restore_clipboard)
            self.notice.emit("Вставлено" if ok else "Не удалось вставить текст")

        threading.Thread(target=run, name="paste", daemon=True).start()
