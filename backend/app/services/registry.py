"""Which models Parakh AI uses, for the admin page. Read from the code, not a database."""

from pathlib import Path

from app.config import get_settings
from app.schemas.feedback import ModelInfo
from app.services import audio_detector
from ml.common import borrowed

_BORROWED = {
    "image": ("Photos and video frames", borrowed.IMAGE),
    "face": ("Faces in video", borrowed.FACE),
    "text": ("Text", borrowed.TEXT),
    "speaker": ("Voice match", borrowed.SPEAKER),
}


def models() -> list[ModelInfo]:
    folder = Path(get_settings().models_dir or "-missing-")
    listed = [
        ModelInfo(
            task="Voice and audio",
            name=audio_detector.MODEL_NAME,
            version=audio_detector.MODEL_VERSION,
            source="trained for this project",
            licence=None,
            revision=None,
            installed=audio_detector.enabled(),
        )
    ]
    for task, model in _BORROWED.values():
        listed.append(
            ModelInfo(
                task=task,
                name=model.repo,
                version=model.revision[:12],
                source="ready-made public model",
                licence=model.licence,
                revision=model.revision,
                installed=(folder / model.folder / "model.safetensors").is_file(),
            )
        )
    return listed
