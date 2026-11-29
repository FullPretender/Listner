"""Runs the real model on silence/noise: nothing must be hallucinated.

Skipped when the model is not in the local Hugging Face cache (no network use in tests).
"""

import numpy as np
import pytest

from listner.transcriber import Transcriber


@pytest.fixture(scope="module")
def transcriber():
    t = Transcriber(model="small", language="ru")
    try:
        from faster_whisper.utils import download_model

        download_model("small", local_files_only=True)
    except Exception:
        pytest.skip("small model not cached")
    t.load()
    return t


def test_silence_gives_empty_text(transcriber):
    assert transcriber.transcribe(np.zeros(16000 * 3, dtype=np.float32)) == ""


def test_low_noise_gives_empty_text(transcriber):
    rng = np.random.default_rng(0)
    noise = (rng.standard_normal(16000 * 3) * 0.003).astype(np.float32)
    assert transcriber.transcribe(noise) == ""
