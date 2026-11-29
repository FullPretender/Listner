"""Recording state machine (pure logic, no Qt, no audio)."""

from __future__ import annotations

import threading
from enum import Enum
from typing import Callable, Optional


class State(str, Enum):
    LOADING = "loading_model"
    IDLE = "idle"
    RECORDING = "recording"
    TRANSCRIBING = "transcribing"
    ERROR = "error"  # model could not be loaded


class StateMachine:
    """Thread-safe transitions: loading -> idle -> recording -> transcribing -> idle."""

    def __init__(self, on_change: Optional[Callable[[State, State], None]] = None):
        self._state = State.LOADING
        self._lock = threading.Lock()
        self._on_change = on_change

    @property
    def state(self) -> State:
        return self._state

    def _move(self, allowed: tuple, new: State) -> bool:
        with self._lock:
            old = self._state
            if old not in allowed:
                return False
            self._state = new
        if self._on_change and old != new:
            self._on_change(old, new)
        return True

    # model loading
    def model_ready(self) -> bool:
        return self._move((State.LOADING, State.ERROR), State.IDLE)

    def model_failed(self) -> bool:
        return self._move((State.LOADING,), State.ERROR)

    def retry_load(self) -> bool:
        return self._move((State.ERROR,), State.LOADING)

    # recording
    def start_recording(self) -> bool:
        return self._move((State.IDLE,), State.RECORDING)

    def stop_recording(self) -> bool:
        return self._move((State.RECORDING,), State.TRANSCRIBING)

    def cancel_recording(self) -> bool:
        return self._move((State.RECORDING,), State.IDLE)

    def abort_start(self) -> bool:
        """Recording could not actually start (e.g. no microphone)."""
        return self._move((State.RECORDING,), State.IDLE)

    def finish_transcribing(self) -> bool:
        return self._move((State.TRANSCRIBING,), State.IDLE)

    # convenience
    def toggle(self) -> Optional[str]:
        """Returns "start", "stop" or None when the request is ignored."""
        if self.start_recording():
            return "start"
        if self.stop_recording():
            return "stop"
        return None
