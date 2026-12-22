"""Provenance: what a file's own metadata says about where it came from.

Metadata can be faked or stripped, so an empty result proves nothing, and a match is a clue,
not proof. Nothing here reads the pixels or the sound.
"""

import io
import json
import re
import subprocess
import tempfile
from pathlib import Path

from PIL import Image

from app.schemas.result import Provenance

# Names that tools leave in a file's metadata. Matched as whole words, case ignored.
AI_TOOLS = {
    "Midjourney": r"midjourney",
    "DALL-E": r"dall[-·. ]?e",
    "OpenAI": r"openai",
    "Stable Diffusion": r"stable[ -]?diffusion|stablediffusion|sdxl",
    "Adobe Firefly": r"firefly",
    "ComfyUI": r"comfyui",
    "Automatic1111": r"automatic1111",
    "NovelAI": r"novelai",
    "Leonardo.Ai": r"leonardo\.ai",
    "Google Imagen": r"imagen",
    "Ideogram": r"ideogram",
    "Flux": r"\bflux\b",
    "Sora": r"\bsora\b",
    "ElevenLabs": r"elevenlabs|eleven labs",
    "Runway": r"runwayml|\brunway gen",
}
# IPTC and C2PA say so directly when a file was made by a generative model.
AI_SOURCE = re.compile(r"trainedalgorithmicmedia|compositewithtrainedalgorithmicmedia", re.I)
# What Stable Diffusion front ends write into PNG text.
SD_PARAMS = re.compile(r"\bsteps:\s*\d+.*\bsampler:", re.I | re.S)


def _find_tools(text: str) -> list[str]:
    found = [name for name, pattern in AI_TOOLS.items() if re.search(pattern, text, re.I)]
    if AI_SOURCE.search(text):
        found.append("Marked as AI-generated (digital source type)")
    if SD_PARAMS.search(text) and "Stable Diffusion" not in found:
        found.append("Stable Diffusion")
    return found


def _image_metadata(data: bytes) -> tuple[str | None, str]:
    """The EXIF Software tag, and all the text metadata joined for searching."""
    software, parts = None, []
    with Image.open(io.BytesIO(data)) as picture:
        for key, value in picture.info.items():
            name = str(key)
            if isinstance(value, str):
                parts.append(f"{name} {value}")
            elif isinstance(value, bytes) and name.lower() in {"xmp", "exif"}:
                parts.append(value.decode("utf-8", "ignore"))
        try:
            exif = picture.getexif()
        except Exception:  # noqa: BLE001 - Pillow fails on some odd files; keep the text found
            exif = Image.Exif()
        software = str(exif.get(305) or "").strip() or None
        parts += [value for value in exif.values() if isinstance(value, str)]
    return software, "\n".join(parts)


def _media_metadata(data: bytes, suffix: str) -> tuple[str | None, str]:
    """Tags that ffprobe reads from an audio or video container."""
    with tempfile.NamedTemporaryFile(suffix=suffix) as handle:
        handle.write(data)
        handle.flush()
        try:
            done = subprocess.run(
                ["ffprobe", "-v", "quiet", "-print_format", "json", "-show_format", "-show_streams",
                 handle.name],
                capture_output=True, timeout=20, check=True,
            )  # fmt: skip
            info = json.loads(done.stdout)
        except (OSError, subprocess.SubprocessError, ValueError):
            return None, ""
    tags = [info.get("format", {}).get("tags", {})]
    tags += [stream.get("tags", {}) for stream in info.get("streams", [])]
    flat = {str(k).lower(): str(v) for tag in tags for k, v in tag.items()}
    software = flat.get("encoder") or flat.get("software")
    return software, "\n".join(f"{k} {v}" for k, v in flat.items())


def _c2pa(data: bytes, mime: str) -> tuple[str, str | None, list[str]]:
    """Read a Content Credentials manifest: (status, who signed it, AI marks inside it)."""
    try:
        import c2pa  # type: ignore[import-untyped]
    except ImportError:
        return "not_checked", None, []
    try:
        reader = c2pa.Reader(mime, io.BytesIO(data))
    except c2pa.C2paError.ManifestNotFound:
        return "none_found", None, []
    except Exception:  # noqa: BLE001 - an unsupported or damaged file simply has no readable one
        return "unreadable", None, []
    try:
        manifest = reader.get_active_manifest() or {}
        state = str(reader.get_validation_state() or "")
        signer = (manifest.get("signature_info") or {}).get("issuer")
        marks = _find_tools(json.dumps(manifest, default=str))
    finally:
        reader.close()
    status = "found_invalid" if state.lower() == "invalid" else "found"
    return status, signer, marks


def inspect(modality: str, data: bytes | None, mime: str, name: str = "") -> Provenance:
    """Read a file's metadata. Never raises: a file that cannot be read says so."""
    if modality == "text" or data is None:
        return Provenance(c2pa="not_applicable", exif_software=None, ai_tool_tags=[],
                          watermark="not_checked")  # fmt: skip
    status, signer, marks = _c2pa(data, mime)
    try:
        if modality == "image":
            software, text = _image_metadata(data)
        else:
            software, text = _media_metadata(data, Path(name).suffix or ".bin")
    except Exception:  # noqa: BLE001 - damaged metadata must not fail the whole check
        software, text = None, ""
    tags = list(dict.fromkeys([*marks, *_find_tools(text), *_find_tools(software or "")]))
    return Provenance(
        c2pa=status, c2pa_issuer=signer, exif_software=software, ai_tool_tags=tags,
        watermark="not_checked",
    )  # fmt: skip
