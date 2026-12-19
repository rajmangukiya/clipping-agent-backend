import uuid
from datetime import datetime

from pydantic import ConfigDict, Field, computed_field

from clipping_agent.clips.constants import ClipAspect, ClipFraming, ClipStatus
from clipping_agent.schemas import AppModel


class ClipOut(AppModel):
    model_config = ConfigDict(frozen=True)

    id: uuid.UUID
    video_id: uuid.UUID
    start_seconds: float
    end_seconds: float
    title: str
    reason: str
    score: int
    text: str
    model: str
    status: ClipStatus
    aspect: ClipAspect | None = Field(description="Shape of the rendered file; null until rendered")
    framing: ClipFraming | None = Field(
        description="How the 9:16 crop was placed: following whoever talks, following faces, "
        "or centred (no face found / tracking off)"
    )
    url: str | None = Field(description="Temporary download URL; null until the clip is rendered")
    download_url: str | None = Field(description="Like `url`, but the browser saves the file, named after the title")
    created_at: datetime

    @computed_field
    @property
    def duration_seconds(self) -> float:
        return round(self.end_seconds - self.start_seconds, 3)


class ClipList(AppModel):
    model_config = ConfigDict(frozen=True)

    items: list[ClipOut]
