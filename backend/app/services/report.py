"""The PDF report (specification section 14): HTML from a template, drawn by WeasyPrint."""

import base64
from datetime import datetime
from pathlib import Path

from jinja2 import Environment, FileSystemLoader, select_autoescape
from PIL import ImageFile
from sqlalchemy.orm import Session

from app.db.models import Analysis
from app.schemas.result import AnalysisResult, DetectorResult
from app.services import analyses
from app.services.storage import Storage

# The wording is the same as the on-screen result (frontend/src/lib/labels.ts).
LABELS = {
    "indicators_detected": "Indicators of AI generation detected",
    "no_strong_indicators": "No strong indicators detected",
    "inconclusive": "Inconclusive",
    "failed": "Analysis failed",
    "same_speaker": "Same speaker likely",
    "different_speaker": "Different speaker likely",
}
KINDS = {
    "image": "Photo",
    "audio": "Voice note",
    "voice_check": "Voice check",
    "video": "Video",
    "text": "Text",
}
DISCLAIMER = (
    "This is an automated assessment based on model-derived indicators. It does not prove who "
    "created the content, whether it is true, or whether it has been altered. Results can be "
    "wrong, especially for new AI tools, edited or compressed files. Do not use this result "
    "alone for legal, academic, employment or financial decisions. Verify important content "
    "independently."
)
CAN = [
    "Find patterns associated with AI generation or manipulation",
    "Analyse text, image, audio and video with specialist models",
    "Show evidence, scores and uncertainty",
]
CANNOT = [
    "Prove who created a file, or certify it as authentic",
    "Guarantee detection of every AI tool, especially new ones",
    "Decide whether the content's claims are factually true",
]
PROVENANCE = {
    "not_checked": "Not checked",
    "not_applicable": "Not applicable",
    "none_found": "None in this file",
    "unreadable": "Could not be read",
    "found": "Present in this file",
    "found_invalid": "Present, but it does not check out",
}

_templates = Environment(
    loader=FileSystemLoader(Path(__file__).parent / "templates"),
    autoescape=select_autoescape(["html"]),
)


def _picture(session: Session, storage: Storage, analysis_id: str, url: str | None) -> str | None:
    """An evidence image as a data address, so the PDF needs nothing else."""
    if not url:
        return None
    name = url.rsplit("/", 1)[-1]
    for file in analyses.files_of(session, analysis_id):
        if file.storage_key.rsplit("/", 1)[-1] == name:
            data = b"".join(storage.stream(file.storage_key))
            return f"data:{file.mime};base64,{base64.b64encode(data).decode()}"
    return None


def _evidence(
    session: Session, storage: Storage, analysis_id: str, finding: DetectorResult
) -> list[dict]:
    shown: list[dict] = []
    for item in finding.evidence:
        if item.type in ("heatmap", "spectrogram"):
            picture = _picture(session, storage, analysis_id, item.url)
            if picture:
                shown.append({"title": item.type.capitalize(), "picture": picture})
        elif item.type == "frame":
            picture = _picture(session, storage, analysis_id, item.thumbnail_url)
            shown.append({"title": f"Frame at {item.timestamp_s:.1f} s", "picture": picture})
        elif item.type == "segment":
            shown.append({"title": f"{item.start_s:.1f} s to {item.end_s:.1f} s", "picture": None})
    return shown


def render(session: Session, storage: Storage, analysis: Analysis) -> bytes:
    result = AnalysisResult.model_validate(analysis.result_json)
    findings = [
        {
            "item": finding,
            "label": LABELS[finding.label],
            "evidence": _evidence(session, storage, analysis.id, finding),
            "warnings": [result.warning_messages.get(w.value, w.value) for w in finding.warnings],
        }
        for finding in result.findings
    ]
    created: datetime = result.created_at
    html = _templates.get_template("report.html").render(
        result=result,
        kind=KINDS[result.modality],
        label=LABELS[result.overall.label],
        findings=findings,
        warnings=list(result.warning_messages.values()),
        created=created.strftime("%d %B %Y, %H:%M UTC"),
        disclaimer=DISCLAIMER,
        can=CAN,
        cannot=CANNOT,
        provenance=PROVENANCE,
        size_kb=f"{result.input.size_bytes / 1024:.1f}",
    )
    return _draw(html)


def _draw(html: str) -> bytes:
    # WeasyPrint switches Pillow into accepting truncated images, which upload checks rely on
    # refusing. Put the setting back, whatever happens.
    allowed = ImageFile.LOAD_TRUNCATED_IMAGES
    try:
        from weasyprint import HTML  # imported here: it loads the system's drawing libraries

        return HTML(string=html).write_pdf()
    finally:
        ImageFile.LOAD_TRUNCATED_IMAGES = allowed
