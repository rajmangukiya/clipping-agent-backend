import uuid

from fastapi import APIRouter

from clipping_agent.clips.constants import ClipAspect
from clipping_agent.clips.dependencies import ClipServiceDep
from clipping_agent.clips.schemas import ClipList, ClipOut
from clipping_agent.schemas import SuccessResponse

router = APIRouter(tags=["clips"])


# sync def: FastAPI runs blocking work in its threadpool
@router.post("/videos/{video_id}/clips/suggest")
def suggest_clips(video_id: uuid.UUID, service: ClipServiceDep) -> SuccessResponse[ClipList]:
    """Have the LLM pick clips from the transcript (returns stored ones if already suggested)."""
    return SuccessResponse(data=service.suggest_for_video(video_id))


@router.get("/videos/{video_id}/clips")
def list_clips(video_id: uuid.UUID, service: ClipServiceDep) -> SuccessResponse[ClipList]:
    return SuccessResponse(data=service.list_for_video(video_id))


@router.post("/clips/{clip_id}/render")
def render_clip(
    clip_id: uuid.UUID,
    service: ClipServiceDep,
    aspect: ClipAspect | None = None,
    force: bool = False,
) -> SuccessResponse[ClipOut]:
    """Cut the clip into its own video file. `?aspect=9:16` centre-crops to vertical, `original` keeps the
    source shape (default: CLIP_ASPECT). `?force=true` re-renders and replaces the stored file."""
    return SuccessResponse(data=service.render(clip_id, aspect=aspect, force=force))


@router.get("/clips/{clip_id}")
def get_clip(clip_id: uuid.UUID, service: ClipServiceDep) -> SuccessResponse[ClipOut]:
    return SuccessResponse(data=service.get(clip_id))
