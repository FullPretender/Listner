"""Microphone capture: 16 kHz mono float32 in memory."""

from __future__ import annotations

import threading
import time
from typing import Callable, List, Optional, Tuple

import numpy as np

SAMPLE_RATE = 16000


class RecorderError(Exception):
    """Microphone is missing or cannot be opened."""


def resample_to_16k(audio: np.ndarray, sample_rate: int) -> np.ndarray:
    """Cheap speech-grade resampler (block mean for integer ratios, else linear)."""
    audio = np.asarray(audio, dtype=np.float32)
    if sample_rate == SAMPLE_RATE or audio.size == 0:
        return audio
    if sample_rate % SAMPLE_RATE == 0:
        k = sample_rate // SAMPLE_RATE
        n = (audio.size // k) * k
        return audio[:n].reshape(-1, k).mean(axis=1).astype(np.float32)
    n_out = int(round(audio.size * SAMPLE_RATE / sample_rate))
    x_old = np.linspace(0.0, 1.0, audio.size, endpoint=False)
    x_new = np.linspace(0.0, 1.0, n_out, endpoint=False)
    return np.interp(x_new, x_old, audio).astype(np.float32)


def list_input_devices() -> List[Tuple[int, str]]:
    """(index, name) of devices that can capture audio."""
    import sounddevice as sd

    result = []
    try:
        devices = sd.query_devices()
    except Exception:
        return result
    for idx, dev in enumerate(devices):
        if dev.get("max_input_channels", 0) > 0:
            result.append((idx, dev["name"]))
    return result


def _resolve_device(name: Optional[str]) -> Optional[int]:
    if not name:
        return None
    for idx, dev_name in list_input_devices():
        if dev_name == name:
            return idx
    return None  # not found -> system default


class Recorder:
    def __init__(
        self,
        device: Optional[str] = None,
        max_seconds: float = 600,
        on_limit: Optional[Callable[[], None]] = None,
    ):
        self.device = device
        self.max_seconds = max_seconds
        self.on_limit = on_limit
        self._chunks: List[np.ndarray] = []
        self._frames = 0
        self._stream = None
        self._native_rate = SAMPLE_RATE
        self._level = 0.0
        self._started_at = 0.0
        self._limit_fired = False
        self._lock = threading.Lock()

    # ---- state ----
    @property
    def recording(self) -> bool:
        return self._stream is not None

    @property
    def level(self) -> float:
        """Recent signal level, 0..1 (for a UI meter)."""
        return self._level

    @property
    def elapsed(self) -> float:
        return time.monotonic() - self._started_at if self._stream is not None else 0.0

    # ---- control ----
    def _callback(self, indata, frames, time_info, status):  # audio thread
        mono = indata[:, 0] if indata.shape[1] == 1 else indata.mean(axis=1)
        chunk = np.array(mono, dtype=np.float32)
        rms = float(np.sqrt(np.mean(chunk**2))) if chunk.size else 0.0
        self._level = min(1.0, rms * 8.0)
        with self._lock:
            self._chunks.append(chunk)
            self._frames += chunk.size
            over = self._frames / self._native_rate >= self.max_seconds
        if over and not self._limit_fired:
            self._limit_fired = True
            if self.on_limit:
                self.on_limit()

    def start(self) -> None:
        import sounddevice as sd

        if self._stream is not None:
            return
        self._chunks, self._frames, self._level = [], 0, 0.0
        self._limit_fired = False
        device = _resolve_device(self.device)
        attempts = [(SAMPLE_RATE, 1)]
        try:
            info = sd.query_devices(device, "input")
            attempts.append(
                (int(info["default_samplerate"]), 1 if info["max_input_channels"] < 2 else 2)
            )
        except Exception as exc:
            raise RecorderError(f"Микрофон не найден: {exc}") from exc

        last_exc: Optional[Exception] = None
        for rate, channels in attempts:
            try:
                stream = sd.InputStream(
                    samplerate=rate,
                    channels=channels,
                    dtype="float32",
                    device=device,
                    callback=self._callback,
                )
                stream.start()
            except Exception as exc:
                last_exc = exc
                continue
            self._native_rate = rate
            self._stream = stream
            self._started_at = time.monotonic()
            return
        raise RecorderError(f"Не удалось открыть микрофон: {last_exc}")

    def _close(self) -> None:
        stream, self._stream = self._stream, None
        if stream is not None:
            try:
                stream.stop()
                stream.close()
            except Exception:
                pass
        self._level = 0.0

    def stop(self) -> np.ndarray:
        """Stop capturing and return the audio as 16 kHz mono float32."""
        self._close()
        with self._lock:
            chunks, self._chunks = self._chunks, []
        if not chunks:
            return np.zeros(0, dtype=np.float32)
        return resample_to_16k(np.concatenate(chunks), self._native_rate)

    def cancel(self) -> None:
        self._close()
        with self._lock:
            self._chunks = []
