from pathlib import Path

from PIL import Image, UnidentifiedImageError

from django.core.exceptions import ValidationError
from django.core.validators import URLValidator
from django.utils.http import url_has_allowed_host_and_scheme


def validate_image_upload(file):

    # Existing uploaded images do not need revalidation.
    if getattr(file, "_committed", False):
        return

    if file.size > 8 * 1024 * 1024:
        raise ValidationError("Image size must not exceed 8 MB.")

    allowed_formats = {
        ".jpg": "JPEG",
        ".jpeg": "JPEG",
        ".png": "PNG",
        ".webp": "WEBP",
    }

    extension = Path(file.name).suffix.lower()

    if extension not in allowed_formats:
        raise ValidationError(
            "Upload a JPG, JPEG, PNG or WebP image."
        )

    try:

        file.seek(0)

        with Image.open(file) as image:

            if image.format != allowed_formats[extension]:
                raise ValidationError(
                    "Image content does not match its file extension."
                )

            if image.width > 6000 or image.height > 6000:
                raise ValidationError(
                    "Image dimensions must not exceed 6000 × 6000 pixels."
                )

            image.verify()

    except (UnidentifiedImageError, OSError, ValueError,
            Image.DecompressionBombError):

        raise ValidationError("Please upload a valid image.")

    finally:
        file.seek(0)


def validate_social_urls(value):

    if not isinstance(value, dict):
        raise ValidationError(
            "Social links must be provided as a JSON object."
        )

    validator = URLValidator(schemes=["https"])

    for platform, url in value.items():

        if not isinstance(url, str):
            raise ValidationError("Invalid social media URL.")

        validator(url)


def validate_internal_link(value):

    if value and (
        not value.startswith("/")
        or not url_has_allowed_host_and_scheme(
            value,
            allowed_hosts=set()
        )
    ):
        raise ValidationError(
            "Enter an internal link such as /shop/."
        )