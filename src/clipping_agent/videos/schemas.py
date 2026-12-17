import uuid
from datetime import datetime

from fastapi import File, UploadFile
from pydantic import ConfigDict, Field, HttpUrl

from clipping_agent.schemas import AppModel


class VideoUploadForm(AppModel):
    file: UploadFile = File(description="Video file to upload")
    title: str | None = Field(default=None, min_length=1, max_length=200)


class VideoImportRequest(AppModel):
    url: HttpUrl = Field(description="Link to a single video, e.g. a YouTube watch or youtu.be URL")
    title: str | None = Field(default=None, min_length=1, max_length=200, description="Defaults to the video's own title")


class VideoOut(AppModel):
    model_config = ConfigDict(frozen=True)

    id: uuid.UUID
    title: str | None
    original_filename: str
    content_type: str
    size_bytes: int = Field(ge=0)
    duration_seconds: float | None
    width: int | None
    height: int | None
    source_url: str | None
    created_at: datetime
    url: str = Field(description="Temporary download URL")


class VideoListParams(AppModel):
    limit: int = Field(default=20, ge=1, le=100)
    offset: int = Field(default=0, ge=0)


class VideoPage(AppModel):
    model_config = ConfigDict(frozen=True)

    items: list[VideoOut]
    total: int = Field(ge=0, description="Number of videos in total, across all pages")
    limit: int
    offset: int


class VideoDeleted(AppModel):
    model_config = ConfigDict(frozen=True)

    id: uuid.UUID
    files_deleted: int = Field(ge=0, description="Video and clip files removed from storage")
    files_not_deleted: list[str] = Field(
        description="Storage keys that could not be removed (logged; safe to clean up later)"
    )
