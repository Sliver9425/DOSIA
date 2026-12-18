import io

import pytest
from PIL import Image

from app.contexts.photos.domain.exceptions import InvalidImageError
from app.contexts.photos.infrastructure.pillow_processor import MAX_SIDE, PillowImageProcessor

processor = PillowImageProcessor()


def make_image(fmt: str = "JPEG", size: tuple[int, int] = (100, 80), mode: str = "RGB", **kwargs) -> bytes:  # noqa: ANN003
    buffer = io.BytesIO()
    Image.new(mode, size, "red").save(buffer, format=fmt, **kwargs)
    return buffer.getvalue()


async def test_the_result_is_a_clean_jpeg_without_metadata() -> None:
    exif = Image.Exif()
    exif[0x010F] = "FakeCamera"  # fabricante
    raw = make_image("JPEG", exif=exif.tobytes())
    assert Image.open(io.BytesIO(raw)).getexif().get(0x010F) == "FakeCamera"

    result = await processor.process(raw)

    assert result.content_type == "image/jpeg"
    cleaned = Image.open(io.BytesIO(result.data))
    assert cleaned.format == "JPEG"
    assert not cleaned.getexif()


async def test_large_images_are_downscaled_and_orientation_is_applied() -> None:
    big = await processor.process(make_image("JPEG", (3000, 2000)))
    assert max(big.width, big.height) == MAX_SIDE
    assert (big.width, big.height) == (1600, 1067)

    exif = Image.Exif()
    exif[0x0112] = 6  # girada 90°
    rotated = await processor.process(make_image("JPEG", (200, 100), exif=exif.tobytes()))
    assert (rotated.width, rotated.height) == (100, 200)


async def test_png_and_webp_with_transparency_become_opaque_jpeg() -> None:
    for fmt in ("PNG", "WEBP"):
        result = await processor.process(make_image(fmt, (50, 50), "RGBA"))
        assert Image.open(io.BytesIO(result.data)).mode == "RGB"


async def test_invalid_unsupported_and_oversized_files_are_rejected() -> None:
    gif = make_image("GIF", (10, 10), "P")
    huge = make_image("PNG", (10_000, 5_000), "1")  # ~50 Mpx, pesa unos pocos KB
    for raw in (b"", b"no soy una imagen", b"%PDF-1.4", gif, huge):
        with pytest.raises(InvalidImageError):
            await processor.process(raw)