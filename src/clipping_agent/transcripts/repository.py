import uuid

from sqlalchemy import select
from sqlalchemy.orm import Session

from clipping_agent.transcripts.models import Transcript


class TranscriptRepository:
    """All database access for transcripts. No business rules here."""

    def __init__(self, session: Session) -> None:
        self._session = session

    def add(self, transcript: Transcript) -> Transcript:
        self._session.add(transcript)
        self._session.commit()
        self._session.refresh(transcript)
        return transcript

    def get_by_video(self, video_id: uuid.UUID) -> Transcript | None:
        return self._session.scalar(select(Transcript).where(Transcript.video_id == video_id))

    def rollback(self) -> None:
        self._session.rollback()
