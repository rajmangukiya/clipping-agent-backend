import dataclasses
import tempfile
import uuid
from pathlib import Path, PurePosixPath

from sqlalchemy.exc import IntegrityError

from clipping_agent.clients.speech_to_text.base import SpeechToText
from clipping_agent.clients.storage.base import Storage
from clipping_agent.transcripts.exceptions import TranscriptNotFound
from clipping_agent.transcripts.models import Transcript
from clipping_agent.transcripts.repository import TranscriptRepository
from clipping_agent.transcripts.schemas import TranscriptOut
from clipping_agent.videos.exceptions import VideoNotFound
from clipping_agent.videos.repository import VideoRepository


class TranscriptService:
    def __init__(
        self,
        repo: TranscriptRepository,
        video_repo: VideoRepository,
        storage: Storage,
        speech_to_text: SpeechToText,
    ) -> None:
        self._repo = repo
        self._video_repo = video_repo
        self._storage = storage
        self._speech_to_text = speech_to_text

    def create_for_video(self, video_id: uuid.UUID) -> TranscriptOut:
        """Transcribe the video (slow: seconds to minutes) unless it already has a transcript."""
        video = self._video_repo.get(video_id)
        if video is None:
            raise VideoNotFound(video_id)

        existing = self._repo.get_by_video(video_id)
        if existing is not None:
            return TranscriptOut.model_validate(existing)

        suffix = PurePosixPath(video.storage_key).suffix
        with tempfile.TemporaryDirectory() as tmp:
            local_video = Path(tmp) / f"video{suffix}"
            self._storage.download(video.storage_key, local_video)
            result = self._speech_to_text.transcribe(local_video)

        transcript = Transcript(
            video_id=video_id,
            language=result.language,
            language_probability=result.language_probability,
            duration_seconds=result.duration,
            text=result.text,
            segments=[dataclasses.asdict(segment) for segment in result.segments],
            model=self._speech_to_text.model_name,
        )
        try:
            self._repo.add(transcript)
        except IntegrityError:
            self._repo.rollback()
            existing = self._repo.get_by_video(video_id)
            if existing is None:
                raise
            return TranscriptOut.model_validate(existing)

        return TranscriptOut.model_validate(transcript)

    def get_for_video(self, video_id: uuid.UUID) -> TranscriptOut:
        transcript = self._repo.get_by_video(video_id)
        if transcript is None:
            if self._video_repo.get(video_id) is None:
                raise VideoNotFound(video_id)
            raise TranscriptNotFound(video_id)
        return TranscriptOut.model_validate(transcript)
