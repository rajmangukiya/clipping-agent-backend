from typing import Annotated

from fastapi import Depends
from sqlalchemy.orm import Session

from clipping_agent.clients.captions.base import CaptionGenerator
from clipping_agent.clients.captions.factory import get_caption_generator
from clipping_agent.clients.face_detection.base import FaceDetector
from clipping_agent.clients.face_detection.factory import get_face_detector
from clipping_agent.clients.llm.base import LLM
from clipping_agent.clients.llm.factory import get_llm
from clipping_agent.clients.media.base import VideoProcessor
from clipping_agent.clients.media.factory import get_video_processor
from clipping_agent.clients.storage.base import Storage
from clipping_agent.clients.storage.factory import get_storage
from clipping_agent.clips.constants import ClipAspect
from clipping_agent.clips.repository import ClipRepository
from clipping_agent.clips.service import ClipRules, ClipService, FaceTracking
from clipping_agent.config import Settings, get_settings
from clipping_agent.database import get_db
from clipping_agent.transcripts.repository import TranscriptRepository
from clipping_agent.videos.repository import VideoRepository


def get_clip_service(
    db: Annotated[Session, Depends(get_db)],
    llm: Annotated[LLM, Depends(get_llm)],
    settings: Annotated[Settings, Depends(get_settings)],
    storage: Annotated[Storage, Depends(get_storage)],
    video_processor: Annotated[VideoProcessor, Depends(get_video_processor)],
    caption_generator: Annotated[CaptionGenerator | None, Depends(get_caption_generator)],
    face_detector: Annotated[FaceDetector | None, Depends(get_face_detector)],
) -> ClipService:
    rules = ClipRules(
        min_seconds=settings.clip_min_seconds,
        max_seconds=settings.clip_max_seconds,
        max_count=settings.clip_max_count,
    )
    return ClipService(
        ClipRepository(db),
        VideoRepository(db),
        TranscriptRepository(db),
        llm,
        rules,
        storage,
        video_processor,
        settings.download_url_expiry_seconds,
        default_aspect=ClipAspect(settings.clip_aspect),
        caption_generator=caption_generator,
        face_tracking=FaceTracking(
            face_detector,
            settings.clip_face_sample_fps,
            settings.clip_face_sample_width,
            follow_speaker=settings.clip_reframe == "speaker",
            min_score=settings.face_min_score,
        )
        if face_detector
        else None,
    )


ClipServiceDep = Annotated[ClipService, Depends(get_clip_service)]
