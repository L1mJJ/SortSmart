from typing import Annotated, Literal

from pydantic import BaseModel, ConfigDict, Field, StrictBool, StringConstraints


MaterialCategory = Literal["plastic", "paper", "cardboard", "glass", "metal", "general_waste"]
RequiredText = Annotated[str, StringConstraints(strict=True, strip_whitespace=True, min_length=1)]


class ClassificationResult(BaseModel):
    model_config = ConfigDict(revalidate_instances="always")

    item: RequiredText
    category: MaterialCategory
    explanation: RequiredText
    uncertain: StrictBool


class RecyclingGuidance(BaseModel):
    preparation: Annotated[list[RequiredText], Field(min_length=1)]
    disposal: RequiredText


class StoredRecyclingGuidance(RecyclingGuidance):
    local_acceptance: RequiredText
    source: RequiredText


class ClassificationResponse(BaseModel):
    success: Literal[True] = True
    result: ClassificationResult
    guidance: RecyclingGuidance
