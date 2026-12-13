import uuid
from typing import Annotated

from fastapi import APIRouter, Form, HTTPException, Query, status

from clipping_agent.videos.dependencies import VideoServiceDep
from clipping_agent.videos.exceptions import UnsupportedVideoType, VideoNotFound
from clipping_agent.videos.schemas import VideoListParams, VideoOut, VideoPage, VideoUploadForm

router = APIRouter(prefix="/videos", tags=["videos"])


@router.post("/upload", status_code=status.HTTP_201_CREATED)
def upload_video(
    form: Annotated[VideoUploadForm, Form(media_type="multipart/form-data")],
    service: VideoServiceDep,
) -> VideoOut:
    try:
        return service.upload(form)
    except UnsupportedVideoType as e:
        raise HTTPException(status.HTTP_415_UNSUPPORTED_MEDIA_TYPE, detail=str(e))


@router.get("")
def list_videos(
    params: Annotated[VideoListParams, Query()],
    service: VideoServiceDep,
) -> VideoPage:
    return service.list(params)


@router.get("/{video_id}")
def get_video(video_id: uuid.UUID, service: VideoServiceDep) -> VideoOut:
    try:
        return service.get(video_id)
    except VideoNotFound as e:
        raise HTTPException(status.HTTP_404_NOT_FOUND, detail=str(e))
