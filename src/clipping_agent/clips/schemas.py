import uuid
from datetime import datetime

from pydantic import ConfigDict, computed_field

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
    created_at: datetime

    @computed_field
    @property
    def duration_seconds(self) -> float:
        return round(self.end_seconds - self.start_seconds, 3)


class ClipList(AppModel):
    model_config = ConfigDict(frozen=True)

    items: list[ClipOut]
