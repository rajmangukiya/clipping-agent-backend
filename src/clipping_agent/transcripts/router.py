import uuid

from fastapi import APIRouter

from clipping_agent.schemas import SuccessResponse
from clipping_agent.transcripts.dependencies import TranscriptServiceDep
from clipping_agent.transcripts.schemas import TranscriptOut

router = APIRouter(tags=["transcripts"])

# Errors are not caught here: error_handlers.py turns them into ErrorResponse.


# Plain `def` (not async): transcription blocks for a long time, so FastAPI runs it in its thread pool.
@router.post("/videos/{video_id}/transcript")
def create_transcript(video_id: uuid.UUID, service: TranscriptServiceDep) -> SuccessResponse[TranscriptOut]:
    """Transcribe the video and wait for the result (returns the stored one if it already exists)."""
    return SuccessResponse(data=service.create_for_video(video_id))


@router.get("/videos/{video_id}/transcript")
def get_transcript(video_id: uuid.UUID, service: TranscriptServiceDep) -> SuccessResponse[TranscriptOut]:
    return SuccessResponse(data=service.get_for_video(video_id))
