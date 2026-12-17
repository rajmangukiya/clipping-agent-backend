import uuid

from sqlalchemy import select
from sqlalchemy.orm import Session

from clipping_agent.clips.models import Clip


class ClipRepository:
    def __init__(self, session: Session) -> None:
        self._session = session

    def add_all(self, clips: list[Clip]) -> list[Clip]:
        self._session.add_all(clips)
        self._session.commit()
        for clip in clips:
            self._session.refresh(clip)
        return clips

    def save(self, clip: Clip) -> Clip:
        self._session.commit()
        self._session.refresh(clip)
        return clip

    def get(self, clip_id: uuid.UUID) -> Clip | None:
        return self._session.get(Clip, clip_id)

    def storage_keys_for_video(self, video_id: uuid.UUID) -> list[str]:
        stmt = select(Clip.storage_key).where(Clip.video_id == video_id, Clip.storage_key.is_not(None))
        return list(self._session.scalars(stmt))

    def list_by_video(self, video_id: uuid.UUID) -> list[Clip]:
        stmt = select(Clip).where(Clip.video_id == video_id).order_by(Clip.start_seconds)
        return list(self._session.scalars(stmt))
