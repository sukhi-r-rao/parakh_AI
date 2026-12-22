"""Runs one queued analysis. Called by the Celery tasks."""

import logging
import time
from datetime import UTC, datetime

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.config import get_settings
from app.db.models import Analysis, File, FileKind, Job
from app.schemas.errors import ErrorCode
from app.schemas.result import (
    AnalysisResult,
    AnalysisStatus,
    InputInfo,
    Modality,
    Overall,
    Provenance,
)
from app.schemas.warnings import WARNING_MESSAGES, WarningCode
from app.services import (
    analyses,
    audio_detector,
    media_detectors,
    mock_detectors,
    provenance,
    speaker_detector,
)
from app.services.storage import Storage
from app.services.summaries import summarise
from ml.common import borrowed
from ml.common.decision.fusion import fuse, voice_check
from ml.common.decision.labels import Label

logger = logging.getLogger(__name__)

# (stage name, progress percentage), in order (specification section 15).
STAGES = [
    ("decoding", 10),
    ("preprocessing", 25),
    ("detecting", 45),
    ("provenance", 70),
    ("deciding", 80),
    ("reporting", 90),
]


def _detect(modality: str, info: dict, options: dict) -> mock_detectors.MockOutput:
    digest = info["sha256"]
    if modality == Modality.IMAGE:
        warnings = [WarningCode.GRAYSCALE_CONVERTED] if options["grayscale"] else []
        return mock_detectors.image(digest, options["width"], options["height"], warnings)
    if modality == Modality.AUDIO:
        return mock_detectors.audio(digest, info["duration_s"])
    if modality == Modality.VOICE_CHECK:
        return mock_detectors.voice_check(digest, options["reference_sha256"], info["duration_s"])
    if modality == Modality.VIDEO:
        return mock_detectors.video(
            digest, info["duration_s"], options["width"], options["height"], options["has_audio"]
        )
    return mock_detectors.text(digest)


def _with_real_models(
    session: Session,
    storage: Storage,
    analysis_id: str,
    modality: str,
    info: dict,
    options: dict,
    mock: mock_detectors.MockOutput,
) -> mock_detectors.MockOutput:
    """Swap mock findings for real ones wherever the model files are installed."""

    def uploaded(kind: str = FileKind.INPUT) -> bytes:
        files = analyses.files_of(session, analysis_id)
        source = next(f for f in files if f.kind == kind)
        return b"".join(storage.stream(source.storage_key))

    if modality == Modality.IMAGE and media_detectors.enabled(borrowed.IMAGE):
        warnings = [WarningCode.GRAYSCALE_CONVERTED] if options["grayscale"] else []
        return media_detectors.image(uploaded(), warnings)
    if modality == Modality.TEXT and media_detectors.enabled(borrowed.TEXT):
        return media_detectors.text(uploaded().decode())
    if modality == Modality.AUDIO and audio_detector.enabled():
        return audio_detector.analyse(uploaded())
    if modality == Modality.VOICE_CHECK and audio_detector.enabled():
        real = audio_detector.analyse(uploaded())
        if speaker_detector.enabled():
            match = speaker_detector.compare(uploaded(FileKind.REFERENCE), uploaded())
            return mock_detectors.MockOutput([match, *real.findings], real.assets)
        speaker = mock.findings[0].model_copy(
            update={
                "label": Label.INCONCLUSIVE,
                "calibrated_probability": 0.5,
                "raw_score": 0.0,
                "prediction_set": ["different", "same"],
                "warnings": [WarningCode.SPEAKER_CHECK_MISSING],
                "model_name": "not_built",
            }
        )
        return mock_detectors.MockOutput([speaker, *real.findings], real.assets)
    real_video = media_detectors.enabled(borrowed.FACE) and media_detectors.enabled(borrowed.IMAGE)
    if modality == Modality.VIDEO and real_video:
        data = uploaded()
        output = media_detectors.video(data, info["duration_s"])
        if options["has_audio"]:
            sound = (
                audio_detector.analyse(data)
                if audio_detector.enabled()
                else mock_detectors.audio(info["sha256"], info["duration_s"], position=1)
            )
            output.findings += sound.findings
            output.assets += sound.assets
        else:
            output.findings[0].warnings.append(WarningCode.NO_AUDIO_TRACK)
        return output
    return mock


def _provenance(session: Session, storage: Storage, analysis_id: str, modality: str) -> Provenance:
    """What the uploaded file's own metadata says. Text has none, and failures say so."""
    if modality == Modality.TEXT:
        return provenance.inspect(modality, None, "")
    try:
        files = analyses.files_of(session, analysis_id)
        source = next(f for f in files if f.kind == FileKind.INPUT)
        data = b"".join(storage.stream(source.storage_key))
        return provenance.inspect(modality, data, source.mime, source.storage_key)
    except Exception:  # noqa: BLE001 - metadata is a bonus, never a reason to fail a check
        logger.exception("Provenance failed for %s", analysis_id)
        return Provenance(
            c2pa="not_checked", exif_software=None, ai_tool_tags=[], watermark="not_checked"
        )


def _decide(modality: str, output: mock_detectors.MockOutput) -> Overall:
    findings = output.findings
    if modality == Modality.VOICE_CHECK:
        label, message = voice_check(findings[0].label, findings[1].label)
        return Overall(label=label, summary=message, disagreement=False)
    label, disagreement = fuse([finding.label for finding in findings])
    return Overall(
        label=label, summary=summarise(findings, disagreement), disagreement=disagreement
    )


def _result(
    analysis: Analysis,
    info: dict,
    status: AnalysisStatus,
    overall: Overall,
    output: mock_detectors.MockOutput,
    found: Provenance | None = None,
) -> dict:
    codes = {code for finding in output.findings for code in finding.warnings}
    return AnalysisResult(
        analysis_id=analysis.id,
        created_at=analysis.created_at,
        modality=Modality(analysis.modality),
        status=status,
        overall=overall,
        findings=output.findings,
        provenance=found
        or Provenance(
            c2pa="not_checked", exif_software=None, ai_tool_tags=[], watermark="not_checked"
        ),
        input=InputInfo(**info),
        warning_messages={code.value: WARNING_MESSAGES[code] for code in sorted(codes)},
    ).model_dump(mode="json")


def _attach_assets(
    session: Session,
    storage: Storage,
    analysis: Analysis,
    output: mock_detectors.MockOutput,
    stored: list[str],
) -> None:
    for asset in output.assets:
        key = analyses.storage_key(analysis.id, asset.kind, "png")
        storage.put_bytes(key, asset.data, "image/png")
        stored.append(key)
        session.add(
            File(
                analysis_id=analysis.id,
                kind=asset.kind,
                storage_key=key,
                mime="image/png",
                size_bytes=len(asset.data),
                delete_after=analysis.expires_at,
            )
        )
        url = analyses.asset_url(analysis.id, key)
        if asset.kind == FileKind.FRAME:
            asset.evidence.thumbnail_url = url  # type: ignore[union-attr]
        else:
            asset.evidence.url = url  # type: ignore[union-attr]


def run(session: Session, storage: Storage, analysis_id: str) -> None:
    """Take an analysis from queued to complete or failed.

    Does nothing if the analysis was deleted (cancelled) or already started.
    """
    analysis = session.get(Analysis, analysis_id)
    if analysis is None or analysis.status != AnalysisStatus.QUEUED:
        return
    job = session.scalars(select(Job).where(Job.analysis_id == analysis_id)).one()
    queued = analysis.result_json
    assert queued is not None  # set when the analysis was created
    info = dict(queued["input"])
    options = queued["options"]
    modality = analysis.modality
    analysis.status = AnalysisStatus.PROCESSING
    job.started_at = datetime.now(UTC)
    stored: list[str] = []
    try:
        for stage, progress in STAGES:
            job.stage, job.progress_pct = stage, progress
            session.commit()
            time.sleep(get_settings().mock_stage_delay_seconds)
            if session.get(Analysis, analysis_id, populate_existing=True) is None:
                return

        output = _detect(modality, info, options)
        output = _with_real_models(session, storage, analysis_id, modality, info, options, output)
        locked = session.get(Analysis, analysis_id, with_for_update=True, populate_existing=True)
        if locked is None:
            return
        for file in analyses.files_of(session, analysis_id):
            url = analyses.asset_url(analysis_id, file.storage_key)
            if file.kind == FileKind.INPUT and modality != Modality.TEXT:
                info["media_url"] = url
            elif file.kind == FileKind.REFERENCE:
                info["reference_url"] = url
        _attach_assets(session, storage, locked, output, stored)
        overall = _decide(modality, output)
        found = _provenance(session, storage, analysis_id, modality)
        locked.status = AnalysisStatus.COMPLETE
        locked.overall_label = overall.label
        locked.result_json = _result(locked, info, AnalysisStatus.COMPLETE, overall, output, found)
        locked.completed_at = job.finished_at = datetime.now(UTC)
        job.stage, job.progress_pct = "complete", 100
        session.commit()
    except Exception:
        # Log the id only: never file contents or text.
        logger.exception("Analysis %s failed", analysis_id)
        session.rollback()
        for key in stored:
            storage.delete(key)
        mark_failed(session, analysis_id)


def mark_failed(session: Session, analysis_id: str) -> None:
    analysis = session.get(Analysis, analysis_id)
    if analysis is None:
        return
    job = session.scalars(select(Job).where(Job.analysis_id == analysis_id)).one()
    overall = Overall(label=Label.FAILED, summary="The analysis failed.", disagreement=False)
    assert analysis.result_json is not None
    info = analysis.result_json["input"]
    analysis.status = AnalysisStatus.FAILED
    analysis.overall_label = Label.FAILED
    analysis.result_json = _result(
        analysis, info, AnalysisStatus.FAILED, overall, mock_detectors.MockOutput([])
    )
    job.stage, job.error_code = "failed", ErrorCode.INTERNAL_ERROR
    job.finished_at = datetime.now(UTC)
    session.commit()
