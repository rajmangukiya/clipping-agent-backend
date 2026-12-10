import uuid
from collections.abc import Collection


class VideoError(Exception):
    """Base class for all video errors."""


class UnsupportedVideoType(VideoError):
    def __init__(self, extension: str, allowed: Collection[str]):
        self.extension = extension
        super().__init__(f"Only {', '.join(sorted(allowed))} files are allowed")


class VideoNotFound(VideoError):
    def __init__(self, video_id: uuid.UUID):
        self.video_id = video_id
        super().__init__(f"Video {video_id} not found")
