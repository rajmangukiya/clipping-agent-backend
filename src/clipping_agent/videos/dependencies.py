from typing import Annotated

from fastapi import Depends
from sqlalchemy.orm import Session

from clipping_agent.clients.downloader.base import VideoDownloader
from clipping_agent.clients.downloader.factory import get_video_downloader
from clipping_agent.clients.media.base import VideoProcessor
from clipping_agent.clients.media.factory import get_video_processor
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
    video_processor: Annotated[VideoProcessor, Depends(get_video_processor)],
    downloader: Annotated[VideoDownloader, Depends(get_video_downloader)],
    settings: Annotated[Settings, Depends(get_settings)],
) -> VideoService:
    return VideoService(
        VideoRepository(db),
        storage,
        video_processor,
        downloader,
        url_expiry_seconds=settings.download_url_expiry_seconds,
        max_duration_seconds=settings.video_max_duration_seconds,
        related_files=[ClipRepository(db)],
    )


VideoServiceDep = Annotated[VideoService, Depends(get_video_service)]
