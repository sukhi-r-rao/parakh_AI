"""Run the borrowed models. Imports PyTorch, so only the model workers use it."""

from functools import lru_cache
from pathlib import Path

import numpy as np
from PIL import Image

from ml.common.borrowed import Borrowed


def _positive(model, spec: Borrowed) -> int:  # type: ignore[no-untyped-def]
    labels = {name.lower(): int(index) for index, name in model.config.id2label.items()}
    return labels[spec.positive.lower()]


@lru_cache
def _image_model(folder: str):  # type: ignore[no-untyped-def]
    from transformers import AutoImageProcessor, AutoModelForImageClassification

    model = AutoModelForImageClassification.from_pretrained(
        folder, local_files_only=True, use_safetensors=True
    ).eval()
    return AutoImageProcessor.from_pretrained(folder, local_files_only=True), model


@lru_cache
def _text_model(folder: str):  # type: ignore[no-untyped-def]
    from transformers import AutoModelForSequenceClassification, AutoTokenizer

    model = AutoModelForSequenceClassification.from_pretrained(
        folder, local_files_only=True, use_safetensors=True
    ).eval()
    return AutoTokenizer.from_pretrained(folder, local_files_only=True), model


def images(root: Path, spec: Borrowed, pictures: list[Image.Image]) -> list[float]:
    """Probability of "AI or manipulated" for each picture."""
    import torch

    processor, model = _image_model(str(root / spec.folder))
    index, scores = _positive(model, spec), []
    with torch.no_grad():
        for start in range(0, len(pictures), 4):
            batch = processor(images=pictures[start : start + 4], return_tensors="pt")
            scores.extend(torch.softmax(model(**batch).logits, dim=1)[:, index].tolist())
    return scores


def text(root: Path, spec: Borrowed, content: str) -> float:
    """Probability that the text is AI-written, averaged over chunks by their length."""
    import torch

    tokenizer, model = _text_model(str(root / spec.folder))
    index = _positive(model, spec)
    ids = tokenizer(content, add_special_tokens=False)["input_ids"]
    chunks = [ids[i : i + 510] for i in range(0, len(ids), 510)] or [[]]
    total, weight = 0.0, 0
    with torch.no_grad():
        for chunk in chunks:
            row = torch.tensor([[tokenizer.cls_token_id, *chunk, tokenizer.sep_token_id]])
            score = torch.softmax(model(input_ids=row).logits, dim=1)[0, index].item()
            total, weight = total + score * max(len(chunk), 1), weight + max(len(chunk), 1)
    return total / weight


@lru_cache
def _speaker_model(folder: str):  # type: ignore[no-untyped-def]
    from transformers import AutoFeatureExtractor, AutoModelForAudioXVector

    model = AutoModelForAudioXVector.from_pretrained(
        folder, local_files_only=True, use_safetensors=True
    ).eval()
    return AutoFeatureExtractor.from_pretrained(folder, local_files_only=True), model


def speaker_embedding(root: Path, spec: Borrowed, samples: "np.ndarray") -> "np.ndarray":
    """A unit-length voice fingerprint for 16 kHz mono samples."""
    import torch

    extractor, model = _speaker_model(str(root / spec.folder))
    inputs = extractor(samples, sampling_rate=16000, return_tensors="pt")
    with torch.no_grad():
        vector = model(**inputs).embeddings[0]
    vector = torch.nn.functional.normalize(vector, dim=-1)
    return vector.numpy()
