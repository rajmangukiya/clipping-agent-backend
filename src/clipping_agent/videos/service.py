import uuid

from clipping_agent.clients.storage.base import Storage, StorageFolder
from clipping_agent.videos.constants import ALLOWED_EXTENSIONS
from clipping_agent.videos.exceptions import UnsupportedVideoType, VideoNotFound
from clipping_agent.videos.models import Video
from clipping_agent.videos.repository import VideoRepository
from clipping_agent.videos.schemas import VideoOut, VideoUploadForm
from clipping_agent.videos.utils import get_extension


class VideoService:
    def __init__(self, repo: VideoRepository, storage: Storage, url_expiry_seconds: int) -> None:
        self._repo = repo
        self._storage = storage
        self._url_expiry_seconds = url_expiry_seconds

    def upload(self, form: VideoUploadForm) -> VideoOut:
        upload = form.file
        ext = get_extension(upload.filename)
        if ext not in ALLOWED_EXTENSIONS:
            raise UnsupportedVideoType(ext, ALLOWED_EXTENSIONS)

        # The storage object is named after the row id, so the two can always be matched.
        video_id = uuid.uuid4()
        key = self._storage.save(StorageFolder.VIDEOS, f"{video_id}{ext}", upload.file)

        video = Video(
            id=video_id,
            title=form.title,
            original_filename=upload.filename or f"{video_id}{ext}",
            content_type=upload.content_type or "application/octet-stream",
            size_bytes=upload.size or 0,
            storage_key=key,
        )
        try:
            self._repo.add(video)
        except Exception:
            # Don't leave an orphan file in storage if the row could not be saved.
            self._storage.delete(key)
            raise

        return self._to_out(video)

    def get(self, video_id: uuid.UUID) -> VideoOut:
        video = self._repo.get(video_id)
        if video is None:
            raise VideoNotFound(video_id)
        return self._to_out(video)

    def _to_out(self, video: Video) -> VideoOut:
        return VideoOut(
            id=video.id,
            title=video.title,
            original_filename=video.original_filename,
            content_type=video.content_type,
            size_bytes=video.size_bytes,
            created_at=video.created_at,
            url=self._storage.get_url(video.storage_key, self._url_expiry_seconds),
        )
