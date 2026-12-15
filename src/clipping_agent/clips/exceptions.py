import uuid

from clipping_agent.exceptions import Conflict, NotFound


class ClipNotFound(NotFound):
    error_code = "CLIP_NOT_FOUND"

    def __init__(self, clip_id: uuid.UUID):
        super().__init__(f"Clip {clip_id} not found", details={"clip_id": str(clip_id)})


class TranscriptRequired(Conflict):
    """Clips are picked from the transcript, so the video must be transcribed first."""

    error_code = "TRANSCRIPT_REQUIRED"

    def __init__(self, video_id: uuid.UUID):
        super().__init__(
            f"Video {video_id} has no transcript yet: POST /videos/{video_id}/transcript first",
            details={"video_id": str(video_id)},
        )
