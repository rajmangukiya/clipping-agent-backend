import uuid

from sqlalchemy import select
from sqlalchemy.orm import Session

from clipping_agent.clips.models import Clip


class ClipRepository:
    """All database access for clips. No business rules here."""

    def __init__(self, session: Session) -> None:
        self._session = session

    def add_all(self, clips: list[Clip]) -> list[Clip]:
        """Save all clips in one transaction: either every clip is stored or none is."""
        self._session.add_all(clips)
        self._session.commit()
        for clip in clips:
            self._session.refresh(clip)
        return clips

    def save(self, clip: Clip) -> Clip:
        """Commit changes made to a clip that is already stored."""
        self._session.commit()
        self._session.refresh(clip)
        return clip

    def get(self, clip_id: uuid.UUID) -> Clip | None:
        return self._session.get(Clip, clip_id)

    def list_by_video(self, video_id: uuid.UUID) -> list[Clip]:
        stmt = select(Clip).where(Clip.video_id == video_id).order_by(Clip.start_seconds)
        return list(self._session.scalars(stmt))
