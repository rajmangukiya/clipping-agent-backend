import uuid
from datetime import datetime

from pydantic import ConfigDict

from clipping_agent.schemas import AppModel


class WordOut(AppModel):
    start: float
    end: float
    text: str
    probability: float


class SegmentOut(AppModel):
    start: float
    end: float
    text: str
    words: list[WordOut]


class TranscriptOut(AppModel):
    model_config = ConfigDict(frozen=True)

    id: uuid.UUID
    video_id: uuid.UUID
    language: str
    language_probability: float
    duration_seconds: float
    text: str
    segments: list[SegmentOut]
    model: str
    created_at: datetime
