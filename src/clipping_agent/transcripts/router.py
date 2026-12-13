import uuid

from fastapi import APIRouter, HTTPException, status

from clipping_agent.transcripts.dependencies import TranscriptServiceDep
from clipping_agent.transcripts.exceptions import TranscriptNotFound
from clipping_agent.transcripts.schemas import TranscriptOut
from clipping_agent.videos.exceptions import VideoNotFound

router = APIRouter(tags=["transcripts"])


@router.post("/videos/{video_id}/transcript")
def create_transcript(video_id: uuid.UUID, service: TranscriptServiceDep) -> TranscriptOut:
    """Transcribe the video and wait for the result (returns the stored one if it already exists)."""
    try:
        return service.create_for_video(video_id)
    except VideoNotFound as e:
        raise HTTPException(status.HTTP_404_NOT_FOUND, detail=str(e))


@router.get("/videos/{video_id}/transcript")
def get_transcript(video_id: uuid.UUID, service: TranscriptServiceDep) -> TranscriptOut:
    try:
        return service.get_for_video(video_id)
    except (VideoNotFound, TranscriptNotFound) as e:
        raise HTTPException(status.HTTP_404_NOT_FOUND, detail=str(e))
