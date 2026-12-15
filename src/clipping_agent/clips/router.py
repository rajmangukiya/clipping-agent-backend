import uuid

from fastapi import APIRouter

from clipping_agent.clips.dependencies import ClipServiceDep
from clipping_agent.clips.schemas import ClipList, ClipOut
from clipping_agent.schemas import SuccessResponse

router = APIRouter(tags=["clips"])

# Errors are not caught here: error_handlers.py turns them into ErrorResponse.


# Plain `def`: the LLM call blocks for a while, so FastAPI runs it in its thread pool.
@router.post("/videos/{video_id}/clips/suggest")
def suggest_clips(video_id: uuid.UUID, service: ClipServiceDep) -> SuccessResponse[ClipList]:
    """Have the LLM pick the best clips from the transcript (returns stored ones if already suggested)."""
    return SuccessResponse(data=service.suggest_for_video(video_id))


@router.get("/videos/{video_id}/clips")
def list_clips(video_id: uuid.UUID, service: ClipServiceDep) -> SuccessResponse[ClipList]:
    return SuccessResponse(data=service.list_for_video(video_id))


@router.get("/clips/{clip_id}")
def get_clip(clip_id: uuid.UUID, service: ClipServiceDep) -> SuccessResponse[ClipOut]:
    return SuccessResponse(data=service.get(clip_id))
