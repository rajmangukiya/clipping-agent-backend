import logging
import shutil
import uuid
from collections.abc import Sequence
from pathlib import Path
from tempfile import TemporaryDirectory
from typing import Protocol

from clipping_agent.clients.downloader.base import VideoDownloader
from clipping_agent.clients.media.base import VideoProcessor
from clipping_agent.clients.media.exceptions import InvalidMedia
from clipping_agent.clients.storage.base import Storage, StorageFolder
from clipping_agent.clients.storage.exceptions import StorageError
from clipping_agent.videos.constants import ALLOWED_VIDEO_TYPES
from clipping_agent.videos.exceptions import InvalidVideoFile, UnsupportedVideoType, VideoNotFound, VideoTooLong
from clipping_agent.videos.models import Video
from clipping_agent.videos.repository import VideoRepository
from clipping_agent.videos.schemas import (
    VideoDeleted,
    VideoImportRequest,
    VideoListParams,
    VideoOut,
    VideoPage,
    VideoUploadForm,
)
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
        video_processor: VideoProcessor,
        downloader: VideoDownloader,
        url_expiry_seconds: int,
        max_duration_seconds: float,
        related_files: Sequence[VideoFiles] = (),
    ) -> None:
        self._repo = repo
        self._storage = storage
        self._video_processor = video_processor
        self._downloader = downloader
        self._url_expiry_seconds = url_expiry_seconds
        self._max_duration_seconds = max_duration_seconds
        self._related_files = related_files

    def upload(self, form: VideoUploadForm) -> VideoOut:
        file_name = form.file.filename or "unnamed"
        content_type = self._content_type(file_name)  # before copying a large file for nothing
        # ffprobe needs a real file; the upload may only be in memory
        with TemporaryDirectory() as tmp:
            path = Path(tmp) / f"upload{get_extension(file_name)}"
            with path.open("wb") as out:
                shutil.copyfileobj(form.file.file, out)
            return self._ingest(path, content_type, file_name, form.title)

    def import_from_url(self, request: VideoImportRequest) -> VideoOut:
        with TemporaryDirectory() as tmp:
            downloaded = self._downloader.download(str(request.url), Path(tmp))
            title = request.title or (downloaded.title or "")[:200] or None
            file_name = f"{title or 'video'}{downloaded.path.suffix}"[-255:]
            content_type = self._content_type(downloaded.path.name)
            return self._ingest(downloaded.path, content_type, file_name, title, downloaded.source_url)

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

    def _ingest(
        self,
        path: Path,
        content_type: str,
        original_filename: str,
        title: str | None,
        source_url: str | None = None,
    ) -> VideoOut:
        """Validate a local video file, store it and add its row: the one path for every way a video arrives."""
        try:
            info = self._video_processor.probe(path)
        except InvalidMedia as e:
            raise InvalidVideoFile(original_filename, str(e)) from e
        if info.duration > self._max_duration_seconds:
            raise VideoTooLong(info.duration, self._max_duration_seconds)

        with path.open("rb") as data:
            key = self._storage.save(StorageFolder.VIDEOS, data, content_type=content_type)

        video = Video(
            title=title,
            original_filename=original_filename,
            content_type=content_type,
            size_bytes=path.stat().st_size,
            storage_key=key,
            duration_seconds=info.duration,
            width=info.width,
            height=info.height,
            source_url=source_url,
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

    @staticmethod
    def _content_type(file_name: str) -> str:
        ext = get_extension(file_name)
        content_type = ALLOWED_VIDEO_TYPES.get(ext)
        if content_type is None:
            raise UnsupportedVideoType(ext, ALLOWED_VIDEO_TYPES.keys())
        return content_type

    def _to_out(self, video: Video) -> VideoOut:
        return VideoOut(
            id=video.id,
            title=video.title,
            original_filename=video.original_filename,
            content_type=video.content_type,
            size_bytes=video.size_bytes,
            duration_seconds=video.duration_seconds,
            width=video.width,
            height=video.height,
            source_url=video.source_url,
            created_at=video.created_at,
            url=self._storage.get_url(video.storage_key, self._url_expiry_seconds),
        )
