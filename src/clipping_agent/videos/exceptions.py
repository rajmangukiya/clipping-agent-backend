import uuid
from collections.abc import Collection

from clipping_agent.exceptions import NotFound, UnprocessableContent, UnsupportedMediaType


class UnsupportedVideoType(UnsupportedMediaType):
    error_code = "UNSUPPORTED_VIDEO_TYPE"

    def __init__(self, extension: str, allowed: Collection[str]):
        allowed = sorted(allowed)
        shown = f"'{extension}'" if extension else "a file without an extension"
        super().__init__(
            f"Cannot upload {shown}: only {', '.join(allowed)} files are allowed",
            details={"extension": extension, "allowed": allowed},
        )


class InvalidVideoFile(UnsupportedMediaType):
    error_code = "INVALID_VIDEO_FILE"

    def __init__(self, file_name: str, reason: str):
        super().__init__(f"{file_name} is not a playable video", details={"file_name": file_name, "reason": reason})


class VideoTooLong(UnprocessableContent):
    error_code = "VIDEO_TOO_LONG"

    def __init__(self, duration: float, limit: float):
        super().__init__(
            f"Video is {duration / 60:.1f} min long; the limit is {limit / 60:.1f} min",
            details={"duration_seconds": duration, "max_duration_seconds": limit},
        )


class VideoNotFound(NotFound):
    error_code = "VIDEO_NOT_FOUND"

    def __init__(self, video_id: uuid.UUID):
        super().__init__(f"Video {video_id} not found", details={"video_id": str(video_id)})
