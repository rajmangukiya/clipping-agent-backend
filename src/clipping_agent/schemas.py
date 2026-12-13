from typing import Any, Literal

from pydantic import BaseModel, ConfigDict, Field


class AppModel(BaseModel):
    model_config = ConfigDict(
        extra="forbid",
        str_strip_whitespace=True,
        # build model from object's attributes too, not just from dict
        from_attributes=True,
    )


# Every response body has one of these two shapes.


class SuccessResponse[T](AppModel):
    """{"status": "success", "data": ...}"""

    model_config = ConfigDict(frozen=True)

    status: Literal["success"] = "success"
    data: T


class ErrorDetail(AppModel):
    model_config = ConfigDict(frozen=True)

    message: str = Field(description="What failed, for humans")
    details: dict[str, Any] = Field(default_factory=dict, description="Extra facts, for machines")


class ErrorResponse(AppModel):
    """{"status": "error", "error_code": "VIDEO_NOT_FOUND", "error": {"message": ..., "details": {...}}}"""

    model_config = ConfigDict(frozen=True)

    status: Literal["error"] = "error"
    error_code: str = Field(description="Stable code to branch on, e.g. VIDEO_NOT_FOUND")
    error: ErrorDetail
