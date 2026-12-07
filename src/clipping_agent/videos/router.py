from functools import lru_cache
from typing import Annotated

from fastapi import APIRouter, Depends, HTTPException, status
from fastapi.params import Form

from clipping_agent.clients.storage.base import Storage, StorageFolder
from clipping_agent.clients.storage.local_storage import LocalStorage
from clipping_agent.clients.storage.s3_storage import S3Storage
from clipping_agent.config import get_settings
from clipping_agent.videos.schemas import VideoUploadForm
from clipping_agent.videos.utils import get_extension, make_unique_file_name

router = APIRouter(prefix="/videos", tags=["videos"])

ALLOWED_EXTENSIONS = {".mp4"}


@lru_cache
def get_storage() -> Storage:
    settings = get_settings()

    if settings.storage_backend == "s3":
        if not settings.s3_bucket:
            raise RuntimeError("STORAGE_BACKEND=s3 needs S3_BUCKET to be set")
        return S3Storage(settings.s3_bucket, settings.aws_region)

    return LocalStorage(settings.storage_dir)


@router.post("/upload")
def upload_video(
    form: Annotated[VideoUploadForm, Form(media_type="multipart/form-data")],
    storage: Annotated[Storage, Depends(get_storage)],
):
    ext = get_extension(form.file.filename)
    if ext not in ALLOWED_EXTENSIONS:
        raise HTTPException(
            status_code=status.HTTP_415_UNSUPPORTED_MEDIA_TYPE,
            detail=f"Only {', '.join(sorted(ALLOWED_EXTENSIONS))} files are allowed",
        )

    file_name = make_unique_file_name(ext)
    stored_path = storage.save(StorageFolder.VIDEOS, file_name, form.file.file)

    return {
        "path": stored_path,
        "original_filename": form.file.filename,
        "title": form.title,
    }
