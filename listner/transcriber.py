"""faster-whisper wrapper plus pure helpers (audio checks, hallucination filter)."""

from __future__ import annotations

import re
import threading
from dataclasses import dataclass
from typing import Callable, Optional

import numpy as np

SAMPLE_RATE_WARMUP = 16000  # one second of silence

# Known Whisper hallucinations on silence / noise (Russian).
HALLUCINATION_PATTERNS = [
    r"продолжение следует",
    r"субтитры\s+(сделал|создавал|подогнал|делал|предоставил)",
    r"редактор субтитров",
    r"корректор\s+[а-я]\.",
    r"спасибо за просмотр",
    r"подписывайтесь на (наш )?канал",
    r"ставьте лайки",
    r"dimatorzok",
    r"amara\.org",
    r"с вами был",
]
_HALLUCINATION_RE = re.compile("|".join(HALLUCINATION_PATTERNS), re.IGNORECASE)


@dataclass
class AudioCheck:
    ok: bool
    reason: str = ""


def check_audio(audio: np.ndarray, sample_rate: int, min_seconds: float, min_peak: float) -> AudioCheck:
    """Reject recordings that are too short or silent before running Whisper."""
    if audio.size == 0 or audio.size / sample_rate < min_seconds:
        return AudioCheck(False, "Слишком короткая запись")
    if float(np.max(np.abs(audio))) < min_peak:
        return AudioCheck(False, "Тишина: микрофон ничего не услышал")
    return AudioCheck(True)


def normalize_audio(audio: np.ndarray, target_peak: float = 0.7, max_gain: float = 10.0) -> np.ndarray:
    """Boost quiet recordings (never attenuate, bounded gain)."""
    peak = float(np.max(np.abs(audio))) if audio.size else 0.0
    if peak <= 0.0 or peak >= target_peak:
        return audio
    gain = min(max_gain, target_peak / peak)
    return (audio * gain).astype(np.float32)


def is_hallucination(text: str) -> bool:
    return bool(_HALLUCINATION_RE.search(text))


def postprocess(text: str) -> str:
    text = re.sub(r"\s+", " ", text).strip()
    return text


def segments_to_text(segments, max_no_speech: float = 0.7, min_logprob: float = -1.0) -> str:
    """Join segments, dropping likely hallucinated ones."""
    parts = []
    for seg in segments:
        text = seg.text.strip()
        if not text:
            continue
        no_speech = getattr(seg, "no_speech_prob", 0.0) or 0.0
        logprob = getattr(seg, "avg_logprob", 0.0) or 0.0
        if no_speech > max_no_speech and logprob < min_logprob:
            continue
        if is_hallucination(text):
            continue
        parts.append(text)
    return postprocess(" ".join(parts))


class Transcriber:
    def __init__(
        self,
        model: str = "small",
        language: str = "ru",
        beam_size: int = 5,
        cpu_threads: int = 4,
        initial_prompt: Optional[str] = None,
    ):
        self.model_name = model
        self.language = language
        self.beam_size = beam_size
        self.cpu_threads = cpu_threads
        self.initial_prompt = initial_prompt or None
        self._model = None
        self._lock = threading.Lock()

    @property
    def loaded(self) -> bool:
        return self._model is not None

    def load(self) -> None:
        """Load (downloading on first run) and warm up the model."""
        from faster_whisper import WhisperModel

        model = WhisperModel(
            self.model_name,
            device="cpu",
            compute_type="int8",
            cpu_threads=self.cpu_threads,
        )
        # Warm-up: initialises VAD and decoder buffers so the first dictation is fast.
        segs, _ = model.transcribe(
            np.zeros(SAMPLE_RATE_WARMUP, dtype=np.float32),
            language=self.language,
            beam_size=1,
            vad_filter=True,
        )
        list(segs)
        self._model = model

    def transcribe(self, audio: np.ndarray) -> str:
        if self._model is None:
            raise RuntimeError("Модель ещё не загружена")
        audio = normalize_audio(np.asarray(audio, dtype=np.float32))
        with self._lock:
            segs, _info = self._model.transcribe(
                audio,
                language=self.language,
                beam_size=self.beam_size,
                vad_filter=True,
                condition_on_previous_text=False,
                initial_prompt=self.initial_prompt,
            )
            return segments_to_text(segs)