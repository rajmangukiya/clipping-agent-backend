from fastapi import File, UploadFile
from pydantic import Field

from clipping_agent.schemas import AppModel


class VideoUploadForm(AppModel):
    file: UploadFile = File(description="Video file to upload")
    title: str | None = Field(default=None, min_length=1, max_length=200)