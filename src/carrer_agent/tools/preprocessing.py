"""In-memory image preprocessing to keep vision calls fast, cheap, and private."""

from io import BytesIO

from PIL import Image, ImageOps


def preprocess_image(
    image_bytes: bytes,
    max_dimension: int = 1600,
    jpeg_quality: int = 80,
) -> bytes:
    """Resize and compress an image in memory while stripping EXIF metadata.

    Args:
        image_bytes: Raw image bytes from WhatsApp or web chat.
        max_dimension: Maximum width or height in pixels.
        jpeg_quality: Output JPEG quality (1-95).

    Returns:
        Compressed JPEG bytes with EXIF metadata removed.
    """
    with Image.open(BytesIO(image_bytes)) as img:
        # Apply EXIF orientation before stripping metadata, then convert to RGB.
        oriented = ImageOps.exif_transpose(img)
        rgb = oriented.convert("RGB")
        rgb.thumbnail((max_dimension, max_dimension), Image.Resampling.LANCZOS)

        output = BytesIO()
        rgb.save(output, format="JPEG", quality=jpeg_quality, optimize=True)
        return output.getvalue()
