from types import SimpleNamespace

import numpy as np

from listner.recorder import SAMPLE_RATE, resample_to_16k
from listner.transcriber import (
    check_audio,
    is_hallucination,
    normalize_audio,
    postprocess,
    segments_to_text,
)


def seg(text, no_speech=0.0, logprob=-0.2):
    return SimpleNamespace(text=text, no_speech_prob=no_speech, avg_logprob=logprob)


def test_too_short_rejected():
    audio = np.full(1000, 0.5, dtype=np.float32)
    assert not check_audio(audio, SAMPLE_RATE, 0.4, 0.008).ok


def test_silence_rejected():
    audio = np.zeros(SAMPLE_RATE * 2, dtype=np.float32)
    res = check_audio(audio, SAMPLE_RATE, 0.4, 0.008)
    assert not res.ok and "Тишина" in res.reason


def test_good_audio_accepted():
    audio = (np.random.rand(SAMPLE_RATE * 2).astype(np.float32) - 0.5) * 0.4
    assert check_audio(audio, SAMPLE_RATE, 0.4, 0.008).ok


def test_normalize_boosts_quiet_but_not_loud():
    quiet = np.full(100, 0.07, dtype=np.float32)
    assert np.isclose(np.max(np.abs(normalize_audio(quiet))), 0.7, atol=1e-4)
    loud = np.full(100, 0.9, dtype=np.float32)
    assert np.array_equal(normalize_audio(loud), loud)
    tiny = np.full(100, 0.001, dtype=np.float32)
    assert np.max(np.abs(normalize_audio(tiny))) <= 0.0101  # gain capped at 10x


def test_hallucination_detection():
    assert is_hallucination("Продолжение следует...")
    assert is_hallucination("Субтитры сделал DimaTorzok")
    assert is_hallucination("Спасибо за просмотр!")
    assert not is_hallucination("Привет, как дела?")


def test_segments_filtering_and_join():
    segments = [
        seg("  Привет, мир. "),
        seg("Продолжение следует..."),
        seg("шум", no_speech=0.9, logprob=-1.5),
        seg("Как дела?"),
        seg("   "),
    ]
    assert segments_to_text(segments) == "Привет, мир. Как дела?"


def test_postprocess_collapses_whitespace():
    assert postprocess("  a \n  b\t c ") == "a b c"


def test_resample_integer_ratio():
    audio = np.ones(48000, dtype=np.float32)
    out = resample_to_16k(audio, 48000)
    assert out.size == 16000 and np.allclose(out, 1.0)


def test_resample_non_integer_ratio():
    audio = np.sin(np.linspace(0, 20, 44100)).astype(np.float32)
    out = resample_to_16k(audio, 44100)
    assert abs(out.size - 16000) <= 1


def test_resample_noop_at_16k():
    audio = np.arange(10, dtype=np.float32)
    assert resample_to_16k(audio, 16000) is audio or np.array_equal(resample_to_16k(audio, 16000), audio)
