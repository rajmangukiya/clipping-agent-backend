from abc import ABC, abstractmethod
from dataclasses import dataclass
from pathlib import Path


@dataclass(frozen=True, slots=True)
class MediaInfo:
    duration: float
    width: int  # as displayed (rotation applied)
    height: int
    has_audio: bool


class VideoProcessor(ABC):
    """Video backend working on local files. Raises MediaError on failure."""

    @abstractmethod
    def probe(self, path: Path) -> MediaInfo:
        """Read a video's duration, size and audio. Raises InvalidMedia if it is not a playable video."""

    @abstractmethod
    def cut(
        self,
        source: Path,
        dest: Path,
        start: float,
        end: float,
        subtitles: Path | None = None,
    ) -> None:
        """Cut `source` to `dest` (.mp4), burning in `subtitles` (timed from the cut's start) if given."""
