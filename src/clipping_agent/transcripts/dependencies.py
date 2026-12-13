from typing import Annotated

from fastapi import Depends
from sqlalchemy.orm import Session

from clipping_agent.clients.speech_to_text.base import SpeechToText
from clipping_agent.clients.speech_to_text.factory import get_speech_to_text
from clipping_agent.clients.storage.base import Storage
from clipping_agent.clients.storage.factory import get_storage
from clipping_agent.database import get_db
from clipping_agent.transcripts.repository import TranscriptRepository
from clipping_agent.transcripts.service import TranscriptService
from clipping_agent.videos.repository import VideoRepository


def get_transcript_service(
    db: Annotated[Session, Depends(get_db)],
    storage: Annotated[Storage, Depends(get_storage)],
    speech_to_text: Annotated[SpeechToText, Depends(get_speech_to_text)],
) -> TranscriptService:
    return TranscriptService(TranscriptRepository(db), VideoRepository(db), storage, speech_to_text)


TranscriptServiceDep = Annotated[TranscriptService, Depends(get_transcript_service)]
