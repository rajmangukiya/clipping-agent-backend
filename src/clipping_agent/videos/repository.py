import uuid

from sqlalchemy.orm import Session

from clipping_agent.videos.models import Video


class VideoRepository:
    """All database access for videos. No business rules here."""

    def __init__(self, session: Session) -> None:
        self._session = session

    def add(self, video: Video) -> Video:
        self._session.add(video)
        self._session.commit()
        self._session.refresh(video)
        return video

    def get(self, video_id: uuid.UUID) -> Video | None:
        return self._session.get(Video, video_id)
