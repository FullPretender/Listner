"""Short start/stop beeps (generated, no asset files)."""

from __future__ import annotations

import logging

import numpy as np

log = logging.getLogger(__name__)
_RATE = 44100


def _tone(freqs, seconds: float, volume: float = 0.2) -> np.ndarray:
    parts = []
    for f in freqs:
        t = np.arange(int(_RATE * seconds / len(freqs))) / _RATE
        wave = np.sin(2 * np.pi * f * t)
        fade = np.minimum(1.0, np.minimum(t, t[::-1] + 1 / _RATE) / 0.008)  # click-free edges
        parts.append(wave * fade)
    return (np.concatenate(parts) * volume).astype(np.float32)


_TONES = {
    "start": _tone([660, 880], 0.09),  # rising
    "stop": _tone([880, 550], 0.09),  # falling
}


def play(kind: str, block: bool = False) -> None:
    """Play a beep; never raises. `block=True` waits until it finished."""
    try:
        import sounddevice as sd

        sd.play(_TONES[kind], _RATE, blocking=block)
    except Exception:
        log.debug("beep failed", exc_info=True)
