"""Provenance reads a file's own metadata. It is a clue, never proof."""

import io

from PIL import Image, PngImagePlugin

from app.services import provenance


def _png(**text: str) -> bytes:
    info = PngImagePlugin.PngInfo()
    for key, value in text.items():
        info.add_text(key, value)
    out = io.BytesIO()
    Image.new("RGB", (32, 32), "white").save(out, "PNG", pnginfo=info)
    return out.getvalue()


def _jpeg(software: str | None) -> bytes:
    picture = Image.new("RGB", (32, 32), "white")
    exif = Image.Exif()
    if software:
        exif[305] = software
    out = io.BytesIO()
    picture.save(out, "JPEG", exif=exif)
    return out.getvalue()


def test_a_plain_picture_has_nothing_to_report():
    found = provenance.inspect("image", _jpeg(None), "image/jpeg")
    assert found.c2pa == "none_found"
    assert found.ai_tool_tags == []
    assert found.exif_software is None


def test_an_ai_tool_named_in_exif_is_reported():
    found = provenance.inspect("image", _jpeg("Midjourney v6"), "image/jpeg")
    assert found.exif_software == "Midjourney v6"
    assert found.ai_tool_tags == ["Midjourney"]


def test_stable_diffusion_settings_in_png_text_are_reported():
    settings = "a cat\nSteps: 20, Sampler: Euler a, CFG scale: 7"
    found = provenance.inspect("image", _png(parameters=settings), "image/png")
    assert found.ai_tool_tags == ["Stable Diffusion"]


def test_an_ordinary_editor_is_not_called_ai():
    found = provenance.inspect("image", _jpeg("Adobe Photoshop 25.0"), "image/jpeg")
    assert found.exif_software == "Adobe Photoshop 25.0"
    assert found.ai_tool_tags == []


def test_the_iptc_ai_source_type_is_reported():
    found = provenance.inspect(
        "image", _png(xmp="digitalsourcetype/trainedAlgorithmicMedia"), "image/png"
    )
    assert found.ai_tool_tags == ["Marked as AI-generated (digital source type)"]


def test_text_has_no_metadata_and_damaged_files_do_not_raise():
    assert provenance.inspect("text", None, "").c2pa == "not_applicable"
    found = provenance.inspect("image", b"not really an image", "image/png")
    assert found.ai_tool_tags == []
    assert found.c2pa in {"none_found", "unreadable"}
