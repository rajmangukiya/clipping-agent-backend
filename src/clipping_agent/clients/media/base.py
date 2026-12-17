from abc import ABC, abstractmethod
from pathlib import Path


class VideoProcessor(ABC):
    """Video backend working on local files. Raises MediaError on failure."""

    @abstractmethod
    def duration(self, path: Path) -> float:
        """Length of the media file at `path`, in seconds."""

    @abstractmethod
    def video_size(self, path: Path) -> tuple[int, int]:
        """(width, height) of the video at `path`, as it is displayed (rotation applied)."""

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
