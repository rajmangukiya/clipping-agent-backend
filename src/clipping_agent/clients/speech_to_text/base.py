from abc import ABC, abstractmethod

from clipping_agent.clients.speech_to_text.schemas import AudioSource, Transcript


class SpeechToText(ABC):
    """What every speech-to-text backend (faster-whisper, a cloud API, ...) must provide.

    Backends return the plain dataclasses in schemas.py, never their library's own types,
    so callers never depend on which backend is in use.
    Any failure is raised as SpeechToTextError, never the library's own exception.
    """

    @property
    @abstractmethod
    def model_name(self) -> str:
        """Which backend and model produce the transcripts, e.g. "faster-whisper/small"."""

    @abstractmethod
    def transcribe(self, audio: AudioSource, language: str | None = None) -> Transcript:
        """Transcribe `audio` with word-level timestamps.

        `language` is an ISO code like "en"; None means detect it from the audio.
        This is slow (seconds to minutes): call it from a background job, not a request.
        """
