import uuid
from collections.abc import Collection

from clipping_agent.exceptions import NotFound, UnsupportedMediaType


class UnsupportedVideoType(UnsupportedMediaType):
    error_code = "UNSUPPORTED_VIDEO_TYPE"

    def __init__(self, extension: str, allowed: Collection[str]):
        allowed = sorted(allowed)
        shown = f"'{extension}'" if extension else "a file without an extension"
        super().__init__(
            f"Cannot upload {shown}: only {', '.join(allowed)} files are allowed",
            details={"extension": extension, "allowed": allowed},
        )


class VideoNotFound(NotFound):
    error_code = "VIDEO_NOT_FOUND"

    def __init__(self, video_id: uuid.UUID):
        super().__init__(f"Video {video_id} not found", details={"video_id": str(video_id)})
