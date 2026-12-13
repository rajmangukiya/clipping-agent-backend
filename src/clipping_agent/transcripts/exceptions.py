import uuid

from clipping_agent.exceptions import NotFound


class TranscriptNotFound(NotFound):
    error_code = "TRANSCRIPT_NOT_FOUND"

    def __init__(self, video_id: uuid.UUID):
        super().__init__(
            f"Video {video_id} has no transcript yet: POST /videos/{video_id}/transcript to create it",
            details={"video_id": str(video_id)},
        )
