from typing import Annotated

from fastapi import APIRouter, File, HTTPException, UploadFile, status

from ..utils.image_validation import InvalidImage, UnsupportedImageType, validate_image


router = APIRouter(prefix="/api", tags=["Classification"])
MAX_IMAGE_SIZE = 5 * 1024 * 1024


@router.post("/classify")
def submit_image(image: Annotated[UploadFile, File()]) -> dict[str, bool | str | int | None]:
    try:
        filename = image.filename
        content_type = image.content_type
        data = image.file.read(MAX_IMAGE_SIZE + 1)
    finally:
        image.file.close()

    size = len(data)
    if size == 0:
        raise HTTPException(status.HTTP_400_BAD_REQUEST, detail="Uploaded file is empty")
    if size > MAX_IMAGE_SIZE:
        raise HTTPException(
            status.HTTP_413_CONTENT_TOO_LARGE,
            detail="Uploaded file exceeds the 5 MiB limit",
        )

    try:
        validate_image(data, content_type)
    except UnsupportedImageType as exc:
        raise HTTPException(status.HTTP_415_UNSUPPORTED_MEDIA_TYPE, detail=str(exc)) from exc
    except InvalidImage as exc:
        raise HTTPException(status.HTTP_400_BAD_REQUEST, detail=str(exc)) from exc

    return {
        "success": True,
        "message": "Image received successfully",
        "filename": filename,
        "content_type": content_type,
        "size": size,
    }
