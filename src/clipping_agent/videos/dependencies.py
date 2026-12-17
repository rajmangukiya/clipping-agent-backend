from typing import Annotated

from fastapi import Depends
from sqlalchemy.orm import Session

from clipping_agent.clients.storage.base import Storage
from clipping_agent.clients.storage.factory import get_storage
from clipping_agent.clips.repository import ClipRepository
from clipping_agent.config import Settings, get_settings
from clipping_agent.database import get_db
from clipping_agent.videos.repository import VideoRepository
from clipping_agent.videos.service import VideoService


def get_video_service(
    db: Annotated[Session, Depends(get_db)],
    storage: Annotated[Storage, Depends(get_storage)],
    settings: Annotated[Settings, Depends(get_settings)],
) -> VideoService:
    return VideoService(
        VideoRepository(db),
        storage,
        settings.download_url_expiry_seconds,
        related_files=[ClipRepository(db)],
    )


VideoServiceDep = Annotated[VideoService, Depends(get_video_service)]
