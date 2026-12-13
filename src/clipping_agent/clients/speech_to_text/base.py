from abc import ABC, abstractmethod
from dataclasses import dataclass
from pathlib import Path
from typing import BinaryIO

# What can be transcribed: a path on disk, or an open, seekable file (video or audio).
AudioSource = str | Path | BinaryIO


@dataclass(frozen=True, slots=True)
class Word:
    start: float 
    end: float
    text: str
    probability: float  # 0..1


@dataclass(frozen=True, slots=True)
class Segment:
    """A sentence-like chunk of speech, as the model split it."""

    start: float
    end: float
    text: str
    words: list[Word]


@dataclass(frozen=True, slots=True)
class Transcript:
    language: str  # ISO code, e.g. "en"
    language_probability: float
    duration: float  # seconds of media that were transcribed
    segments: list[Segment]

    @property
    def text(self) -> str:
        """The whole transcript as one string."""
        return " ".join(segment.text for segment in self.segments)


class SpeechToText(ABC):
    """What every speech-to-text backend (faster-whisper, a cloud API, ...) must provide.

    Backends return the plain dataclasses above, never their library's own types,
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
