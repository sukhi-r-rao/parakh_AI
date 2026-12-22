"""The result of an analysis (specification section 14)."""

from datetime import datetime
from enum import StrEnum
from typing import Annotated, Literal

from pydantic import BaseModel, Field

from app.schemas.warnings import WarningCode
from ml.common.decision.labels import Label


class Modality(StrEnum):
    TEXT = "text"
    IMAGE = "image"
    AUDIO = "audio"
    VOICE_CHECK = "voice_check"
    VIDEO = "video"


class AnalysisStatus(StrEnum):
    QUEUED = "queued"
    PROCESSING = "processing"
    COMPLETE = "complete"
    FAILED = "failed"


class FrameEvidence(BaseModel):
    type: Literal["frame"] = "frame"
    timestamp_s: float
    score: float
    face_box: tuple[int, int, int, int] | None
    thumbnail_url: str | None = None


class SegmentEvidence(BaseModel):
    type: Literal["segment"] = "segment"
    start_s: float
    end_s: float
    score: float


class HeatmapEvidence(BaseModel):
    type: Literal["heatmap"] = "heatmap"
    url: str


class SpectrogramEvidence(BaseModel):
    type: Literal["spectrogram"] = "spectrogram"
    url: str


Evidence = Annotated[
    FrameEvidence | SegmentEvidence | HeatmapEvidence | SpectrogramEvidence,
    Field(discriminator="type"),
]


class DetectorResult(BaseModel):
    detector: str
    task: str
    label: Label
    raw_score: float = Field(description="Uncalibrated logit. Never shown as a percentage.")
    calibrated_probability: float = Field(ge=0, le=1)
    prediction_set: list[str]
    alpha: float
    ood_flag: bool
    evidence: list[Evidence] = []
    warnings: list[WarningCode] = []
    model_name: str
    model_version: str


class Overall(BaseModel):
    label: Label
    summary: str
    disagreement: bool


class Provenance(BaseModel):
    """What the file's own metadata says. A clue only: metadata can be faked or stripped."""

    c2pa: str
    c2pa_issuer: str | None = None
    exif_software: str | None
    ai_tool_tags: list[str]
    watermark: str


class InputInfo(BaseModel):
    filename_display: str
    size_bytes: int
    sha256: str
    duration_s: float | None = None
    media_url: str | None = None
    reference_url: str | None = None


class AnalysisResult(BaseModel):
    analysis_id: str
    created_at: datetime
    modality: Modality
    status: AnalysisStatus
    overall: Overall
    findings: list[DetectorResult]
    provenance: Provenance
    input: InputInfo
    warning_messages: dict[str, str] = {}
    errors: list[str] = []
