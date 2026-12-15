from typing import Annotated

from fastapi import Depends
from sqlalchemy.orm import Session

from clipping_agent.clients.llm.base import LLM
from clipping_agent.clients.llm.factory import get_llm
from clipping_agent.clips.repository import ClipRepository
from clipping_agent.clips.service import ClipRules, ClipService
from clipping_agent.config import Settings, get_settings
from clipping_agent.database import get_db
from clipping_agent.transcripts.repository import TranscriptRepository
from clipping_agent.videos.repository import VideoRepository


def get_clip_service(
    db: Annotated[Session, Depends(get_db)],
    llm: Annotated[LLM, Depends(get_llm)],
    settings: Annotated[Settings, Depends(get_settings)],
) -> ClipService:
    rules = ClipRules(
        min_seconds=settings.clip_min_seconds,
        max_seconds=settings.clip_max_seconds,
        max_count=settings.clip_max_count,
    )
    return ClipService(ClipRepository(db), VideoRepository(db), TranscriptRepository(db), llm, rules)


ClipServiceDep = Annotated[ClipService, Depends(get_clip_service)]
