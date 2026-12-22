"""The ready-made public models used for image, video and text.

They are other people's work, pinned to one revision each and loaded from safetensors only
(no pickled code). This project has not measured how accurate they are.
"""

from dataclasses import dataclass


@dataclass(frozen=True)
class Borrowed:
    folder: str
    repo: str
    revision: str
    licence: str
    files: tuple[str, ...]
    positive: str  # the label in the model's config that means "AI or manipulated"


_VIT = ("config.json", "preprocessor_config.json", "model.safetensors")

IMAGE = Borrowed(
    "image", "Ateeqq/ai-vs-human-image-detector",
    "60e82406916921b823616bee33397baab38af3f0", "apache-2.0", _VIT, "ai",
)  # fmt: skip
FACE = Borrowed(
    "face", "prithivMLmods/Deep-Fake-Detector-v2-Model",
    "3a99ae26f52c7ac7c3a53103b6cf3a8b617f7093", "apache-2.0", _VIT, "Deepfake",
)  # fmt: skip
TEXT = Borrowed(
    "text", "fakespot-ai/roberta-base-ai-text-detection-v1",
    "f9cdb14d1f8b105f597d80fa7b56f20c6ea0e9db", "apache-2.0",
    ("config.json", "model.safetensors", "merges.txt", "vocab.json", "tokenizer.json",
     "tokenizer_config.json", "special_tokens_map.json"),
    "AI",
)  # fmt: skip
SPEAKER = Borrowed(
    "speaker", "microsoft/wavlm-base-plus-sv",
    "feb593a6c23c1cc3d9510425c29b0a14d2b07b1e", "mit",
    ("config.json", "preprocessor_config.json", "pytorch_model.bin"), "",
)  # fmt: skip
ALL = (IMAGE, FACE, TEXT, SPEAKER)
