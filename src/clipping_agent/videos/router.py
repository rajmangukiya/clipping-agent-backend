import uuid
from typing import Annotated

from fastapi import APIRouter, Form, Query, status

from clipping_agent.schemas import SuccessResponse
from clipping_agent.videos.dependencies import VideoServiceDep
from clipping_agent.videos.schemas import VideoListParams, VideoOut, VideoPage, VideoUploadForm

router = APIRouter(prefix="/videos", tags=["videos"])

# Errors are not caught here: error_handlers.py turns them into ErrorResponse.


@router.post("/upload", status_code=status.HTTP_201_CREATED)
def upload_video(
    form: Annotated[VideoUploadForm, Form(media_type="multipart/form-data")],
    service: VideoServiceDep,
) -> SuccessResponse[VideoOut]:
    return SuccessResponse(data=service.upload(form))


@router.get("")
def list_videos(
    params: Annotated[VideoListParams, Query()],
    service: VideoServiceDep,
) -> SuccessResponse[VideoPage]:
    return SuccessResponse(data=service.list(params))


@router.get("/{video_id}")
def get_video(video_id: uuid.UUID, service: VideoServiceDep) -> SuccessResponse[VideoOut]:
    return SuccessResponse(data=service.get(video_id))
