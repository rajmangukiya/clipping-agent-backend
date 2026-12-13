import uuid


class TranscriptError(Exception):
    """Base class for all transcript errors."""


class TranscriptNotFound(TranscriptError):
    def __init__(self, video_id: uuid.UUID):
        self.video_id = video_id
        super().__init__(f"Video {video_id} has no transcript yet")
