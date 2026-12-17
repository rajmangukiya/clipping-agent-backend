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
