import uuid

from sqlalchemy import func, select
from sqlalchemy.orm import Session

from clipping_agent.videos.models import Video


class VideoRepository:
    def __init__(self, session: Session) -> None:
        self._session = session

    def add(self, video: Video) -> Video:
        self._session.add(video)
        self._session.commit()
        self._session.refresh(video)
        return video

    def delete(self, video: Video) -> None:
        """Deletes the video; the DB cascades to its transcript and clips."""
        self._session.delete(video)
        self._session.commit()

    def get(self, video_id: uuid.UUID) -> Video | None:
        return self._session.get(Video, video_id)

    def list(self, limit: int, offset: int) -> list[Video]:
        # id breaks ties so pages stay stable when two rows share a created_at
        stmt = (
            select(Video)
            .order_by(Video.created_at.desc(), Video.id.desc())
            .limit(limit)
            .offset(offset)
        )
        return list(self._session.scalars(stmt))

    def count(self) -> int:
        return self._session.scalar(select(func.count()).select_from(Video)) or 0
