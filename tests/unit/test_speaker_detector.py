"""Voice match: the cut-offs and the failure path, with a stand-in for the model."""

import io
import wave

import numpy as np
import pytest

from app.services import speaker_detector
from ml.common.decision.labels import Label


def _wav(seconds: float = 4.0, hz: float = 220.0) -> bytes:
    t = np.arange(int(16000 * seconds)) / 16000
    pcm = (0.4 * np.sin(2 * np.pi * hz * t) * 32767).astype("<i2")
    out = io.BytesIO()
    with wave.open(out, "wb") as handle:
        handle.setnchannels(1)
        handle.setsampwidth(2)
        handle.setframerate(16000)
        handle.writeframes(pcm.tobytes())
    return out.getvalue()


@pytest.mark.parametrize(
    ("similarity", "label"),
    [
        (0.99, Label.SAME_SPEAKER),
        (0.985, Label.SAME_SPEAKER),
        (0.978, Label.INCONCLUSIVE),
        (0.85, Label.INCONCLUSIVE),
        (0.79, Label.DIFFERENT_SPEAKER),
        (-0.2, Label.DIFFERENT_SPEAKER),
    ],
)
def test_cutoffs(similarity, label):
    assert speaker_detector.label_for(similarity) == label


def test_identical_fingerprints_are_the_same_speaker():
    unit = np.array([1.0, 0.0], dtype=np.float32)
    found = speaker_detector.compare(_wav(), _wav(), embed=lambda _: unit)
    assert found.label == Label.SAME_SPEAKER
    assert found.prediction_set == ["same"]
    assert "uncalibrated" in found.warnings


def test_opposite_fingerprints_are_different_speakers():
    vectors = iter([np.array([1.0, 0.0]), np.array([0.0, 1.0])])
    found = speaker_detector.compare(_wav(), _wav(), embed=lambda _: next(vectors))
    assert found.label == Label.DIFFERENT_SPEAKER
    assert found.prediction_set == ["different"]


def test_unreadable_audio_is_inconclusive_not_an_error():
    found = speaker_detector.compare(b"garbage", _wav(), embed=lambda _: np.ones(2))
    assert found.label == Label.INCONCLUSIVE
    assert "unusable_audio" in found.warnings
