"""Turning a model score into a finding, the same way for every real detector."""

import math

from app.schemas.result import DetectorResult
from app.schemas.warnings import WarningCode
from ml.common.decision.labels import Label

# Provisional bands until Stage 6 adds calibrated, conformal prediction.
DETECT_AT, CLEAR_AT = 0.70, 0.30


def logit(p: float) -> float:
    p = min(max(p, 1e-6), 1 - 1e-6)
    return math.log(p / (1 - p))


def label_for(probability: float) -> Label:
    if probability >= DETECT_AT:
        return Label.INDICATORS_DETECTED
    if probability <= CLEAR_AT:
        return Label.NO_STRONG_INDICATORS
    return Label.INCONCLUSIVE


def finding(
    detector: str,
    task: str,
    probability: float,
    warnings: list[WarningCode],
    model_name: str,
    model_version: str,
    *,
    classes: tuple[str, str],
    raw: float | None = None,
    label: Label | None = None,
) -> DetectorResult:
    """`classes` is (negative, positive). `label` overrides the score when there is no answer."""
    label = label or label_for(probability)
    negative, positive = classes
    prediction = {
        Label.INDICATORS_DETECTED: [positive],
        Label.NO_STRONG_INDICATORS: [negative],
        Label.SAME_SPEAKER: [positive],
        Label.DIFFERENT_SPEAKER: [negative],
    }.get(label, [negative, positive])
    return DetectorResult(
        detector=detector,
        task=task,
        label=label,
        raw_score=round(logit(probability if raw is None else raw), 2),
        calibrated_probability=round(probability, 4),
        prediction_set=prediction,
        alpha=0.05,
        ood_flag=False,
        warnings=warnings,
        model_name=model_name,
        model_version=model_version,
    )
