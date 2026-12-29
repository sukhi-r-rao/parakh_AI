"""Voice match: does the suspicious voice sound like the person in the reference sample?

Uses a ready-made speaker-verification model. It turns each voice into a fingerprint and
compares them. The cut-offs below are cautious guesses, not measured on this project's data.
"""

from pathlib import Path

import numpy as np

from app.config import get_settings
from app.schemas.result import DetectorResult
from app.schemas.warnings import WarningCode
from app.services.findings import finding
from ml.audio.preprocess import SAMPLE_RATE, AudioRejected, decode, prepare
from ml.common import borrowed
from ml.common.decision.labels import Label

# Raised from 0.90: on 6 test clips, two different people scored as high as 0.978.
SAME_AT, DIFFERENT_BELOW = 0.985, 0.80
MAX_SECONDS = 30  # the fingerprint needs a few seconds, not minutes
NAME = borrowed.SPEAKER.repo


def enabled() -> bool:
    root = get_settings().models_dir
    return bool(root) and (Path(root) / borrowed.SPEAKER.folder / "model.safetensors").is_file()


def _embed(samples: np.ndarray) -> np.ndarray:
    from ml.common import classify  # PyTorch is only in the model workers' image

    return classify.speaker_embedding(Path(get_settings().models_dir), borrowed.SPEAKER, samples)


def _voice(data: bytes) -> np.ndarray:
    return prepare(decode(data)).audio[: MAX_SECONDS * SAMPLE_RATE]


def label_for(similarity: float) -> Label:
    if similarity >= SAME_AT:
        return Label.SAME_SPEAKER
    if similarity < DIFFERENT_BELOW:
        return Label.DIFFERENT_SPEAKER
    return Label.INCONCLUSIVE


def compare(reference: bytes, suspect: bytes, embed=None) -> DetectorResult:  # type: ignore[no-untyped-def]
    """Compare two recordings. `embed` is for tests; by default the installed model is used."""
    embed = embed or _embed
    warnings = [WarningCode.BORROWED_MODEL, WarningCode.UNCALIBRATED]
    try:
        similarity = float(np.dot(embed(_voice(reference)), embed(_voice(suspect))))
    except AudioRejected:
        return finding(
            "speaker_match", "speaker_verification", 0.5,
            [WarningCode.UNUSABLE_AUDIO], NAME, borrowed.SPEAKER.revision[:12],
            classes=("different", "same"), label=Label.INCONCLUSIVE,
        )  # fmt: skip
    return finding(
        "speaker_match", "speaker_verification", min(max(similarity, 0.0), 1.0), warnings,
        NAME, borrowed.SPEAKER.revision[:12], classes=("different", "same"),
        label=label_for(similarity),
    )  # fmt: skip
