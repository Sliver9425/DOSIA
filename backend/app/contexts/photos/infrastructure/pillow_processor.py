import asyncio
import io

from PIL import Image, ImageOps, UnidentifiedImageError

from app.contexts.photos.domain.exceptions import InvalidImageError
from app.contexts.photos.domain.models import ProcessedImage

MAX_SIDE = 1600
MAX_PIXELS = 40_000_000  # protege contra "bombas de descompresión"
ALLOWED_FORMATS = {"JPEG", "PNG", "WEBP"}


def _to_rgb(image: Image.Image) -> Image.Image:
    if image.mode in ("RGBA", "LA", "P"):
        rgba = image.convert("RGBA")
        background = Image.new("RGB", rgba.size, "white")
        background.paste(rgba, mask=rgba.getchannel("A"))
        return background
    return image.convert("RGB")


def _process(raw: bytes) -> ProcessedImage:
    try:
        with Image.open(io.BytesIO(raw)) as source:
            if source.format not in ALLOWED_FORMATS:
                raise InvalidImageError("Only JPEG, PNG or WebP images are accepted")
            if source.width * source.height > MAX_PIXELS:
                raise InvalidImageError("The image has too many pixels")
            image = _to_rgb(ImageOps.exif_transpose(source))
        image.thumbnail((MAX_SIDE, MAX_SIDE))
        buffer = io.BytesIO()
        # No se pasa `exif`: el resultado no conserva ningún metadato (ni la ubicación)
        image.save(buffer, format="JPEG", quality=85, optimize=True)
    except (UnidentifiedImageError, OSError, ValueError, Image.DecompressionBombError) as exc:
        raise InvalidImageError("The file is not a valid image") from exc
    return ProcessedImage(buffer.getvalue(), "image/jpeg", image.width, image.height)


class PillowImageProcessor:
    async def process(self, raw: bytes) -> ProcessedImage:
        return await asyncio.to_thread(_process, raw)  # trabajo de CPU fuera del bucle de eventos