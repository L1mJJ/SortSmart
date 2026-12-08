from io import BytesIO
from struct import error as StructError

from PIL import Image


MAX_IMAGE_PIXELS = 25_000_000
SUPPORTED_MEDIA_TYPES = {
    "image/jpeg": "JPEG",
    "image/png": "PNG",
    "image/webp": "WEBP",
}


class UnsupportedImageType(ValueError):
    """The declared or detected image format is unsupported or mismatched."""


class InvalidImage(ValueError):
    """The uploaded image cannot be safely decoded."""


def validate_image(data: bytes, content_type: str | None) -> str:
    """Verify the image, decode its primary frame and return its media type."""
    media_type = (content_type or "").partition(";")[0].strip().lower()
    expected_format = SUPPORTED_MEDIA_TYPES.get(media_type)
    if expected_format is None:
        raise UnsupportedImageType("Supported image media types are image/jpeg, image/png, and image/webp")

    try:
        with BytesIO(data) as buffer, Image.open(buffer) as image:
            if image.format != expected_format:
                raise UnsupportedImageType("Detected image format does not match the declared media type")
            width, height = image.size
            if width < 1 or height < 1 or width * height > MAX_IMAGE_PIXELS:
                raise InvalidImage("Image dimensions must be positive and contain at most 25,000,000 pixels")
            image.verify()

        # Pillow requires the image to be reopened after verify().
        with BytesIO(data) as buffer, Image.open(buffer) as image:
            image.load()
    except (Image.DecompressionBombWarning, Image.DecompressionBombError) as exc:
        raise InvalidImage("Image exceeds the 25,000,000-pixel limit") from exc
    except (UnsupportedImageType, InvalidImage):
        raise
    except (OSError, ValueError, SyntaxError, EOFError, StructError, OverflowError) as exc:
        raise InvalidImage("Uploaded file contains invalid or corrupted image data") from exc

    return media_type
