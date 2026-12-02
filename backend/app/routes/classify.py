from typing import Annotated

from fastapi import APIRouter, File, HTTPException, Response, UploadFile, status

from .. import config
from ..schemas import ClassificationResponse
from ..services.classification_service import (
    ClassifierUnavailable,
    InvalidClassificationResponse,
    classify_image,
)
from ..services.guidance_service import GuidanceUnavailable, get_guidance
from ..utils.image_validation import InvalidImage, UnsupportedImageType, validate_image


router = APIRouter(prefix="/api", tags=["Classification"])
MAX_IMAGE_SIZE = 5 * 1024 * 1024


@router.post("/classify")
def submit_image(image: Annotated[UploadFile, File()], response: Response) -> ClassificationResponse:
    try:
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
        media_type = validate_image(data, content_type)
    except UnsupportedImageType as exc:
        raise HTTPException(status.HTTP_415_UNSUPPORTED_MEDIA_TYPE, detail=str(exc)) from exc
    except InvalidImage as exc:
        raise HTTPException(status.HTTP_400_BAD_REQUEST, detail=str(exc)) from exc

    try:
        provider = config.get_classification_provider()
        if provider is None:
            raise ClassifierUnavailable
        result = classify_image(provider, data, media_type)
    except ClassifierUnavailable as exc:
        raise HTTPException(
            status.HTTP_503_SERVICE_UNAVAILABLE, detail="Classification service is unavailable"
        ) from exc
    except InvalidClassificationResponse as exc:
        raise HTTPException(
            status.HTTP_502_BAD_GATEWAY, detail="Classification provider returned an invalid response"
        ) from exc

    guidance_category = "general_waste" if result.uncertain else result.category
    try:
        guidance = get_guidance(guidance_category)
    except GuidanceUnavailable as exc:
        raise HTTPException(
            status.HTTP_500_INTERNAL_SERVER_ERROR, detail="Recycling guidance is unavailable"
        ) from exc

    response.headers["X-SortSmart-Classifier"] = provider.name
    return ClassificationResponse(result=result, guidance=guidance)
