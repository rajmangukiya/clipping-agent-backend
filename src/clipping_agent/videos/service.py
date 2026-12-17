import logging
import uuid
from collections.abc import Sequence
from typing import Protocol

from clipping_agent.clients.storage.base import Storage, StorageFolder
from clipping_agent.clients.storage.exceptions import StorageError
from clipping_agent.videos.constants import ALLOWED_VIDEO_TYPES
from clipping_agent.videos.exceptions import UnsupportedVideoType, VideoNotFound
from clipping_agent.videos.models import Video
from clipping_agent.videos.repository import VideoRepository
from clipping_agent.videos.schemas import VideoDeleted, VideoListParams, VideoOut, VideoPage, VideoUploadForm
from clipping_agent.videos.utils import get_extension

logger = logging.getLogger(__name__)


class VideoFiles(Protocol):
    """Anything storing files for a video: lets videos clean them up without importing that feature."""

    def storage_keys_for_video(self, video_id: uuid.UUID) -> list[str]: ...


class VideoService:
    def __init__(
        self,
        repo: VideoRepository,
        storage: Storage,
        url_expiry_seconds: int,
        related_files: Sequence[VideoFiles] = (),
    ) -> None:
        self._repo = repo
        self._storage = storage
        self._url_expiry_seconds = url_expiry_seconds
        self._related_files = related_files

    def upload(self, form: VideoUploadForm) -> VideoOut:
        upload = form.file
        ext = get_extension(upload.filename)
        content_type = ALLOWED_VIDEO_TYPES.get(ext)
        if content_type is None:
            raise UnsupportedVideoType(ext, ALLOWED_VIDEO_TYPES.keys())

        key = self._storage.save(StorageFolder.VIDEOS, upload.file, content_type=content_type)

        video = Video(
            title=form.title,
            original_filename=upload.filename or "unnamed",
            content_type=content_type,
            size_bytes=upload.size or 0,
            storage_key=key,
        )
        try:
            self._repo.add(video)
        except Exception:
            # don't leave an orphan file in storage
            try:
                self._storage.delete(key)
            except StorageError:
                logger.exception("Could not remove orphan file %s after a failed save", key)
            raise

        return self._to_out(video)

    def get(self, video_id: uuid.UUID) -> VideoOut:
        video = self._repo.get(video_id)
        if video is None:
            raise VideoNotFound(video_id)
        return self._to_out(video)

    def delete(self, video_id: uuid.UUID) -> VideoDeleted:
        video = self._repo.get(video_id)
        if video is None:
            raise VideoNotFound(video_id)

        # Collect file keys first: once the rows are gone, nothing remembers where the files are.
        keys = [video.storage_key]
        for owner in self._related_files:
            keys.extend(owner.storage_keys_for_video(video_id))

        self._repo.delete(video)

        # files go after the commit: a failure leaves an unused file, never a dangling row
        failed = []
        for key in keys:
            try:
                self._storage.delete(key)
            except StorageError:
                logger.exception("Video %s deleted, but its file %s could not be removed", video_id, key)
                failed.append(key)

        return VideoDeleted(id=video_id, files_deleted=len(keys) - len(failed), files_not_deleted=failed)

    def list(self, params: VideoListParams) -> VideoPage:
        videos = self._repo.list(limit=params.limit, offset=params.offset)
        return VideoPage(
            items=[self._to_out(v) for v in videos],
            total=self._repo.count(),
            limit=params.limit,
            offset=params.offset,
        )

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
