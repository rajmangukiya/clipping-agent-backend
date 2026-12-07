import uuid
from datetime import datetime

from fastapi import File, UploadFile
from pydantic import ConfigDict, Field

from clipping_agent.schemas import AppModel


class VideoUploadForm(AppModel):
    file: UploadFile = File(description="Video file to upload")
    title: str | None = Field(default=None, min_length=1, max_length=200)


class VideoOut(AppModel):
    model_config = ConfigDict(frozen=True)

    id: uuid.UUID
    title: str | None
    original_filename: str
    content_type: str
    size_bytes: int = Field(ge=0)
    created_at: datetime
    url: str = Field(description="Temporary download URL")
