from abc import ABC, abstractmethod
from pathlib import Path


class VideoProcessor(ABC):
    """What every video-processing backend (local ffmpeg, a remote service, ...) must provide.

    Works on local files only: callers download from / upload to storage themselves.
    Any failure is raised as MediaError, never the tool's own errors.
    """

    @abstractmethod
    def duration(self, path: Path) -> float:
        """Length of the media file at `path`, in seconds."""

    @abstractmethod
    def cut(self, source: Path, dest: Path, start: float, end: float) -> None:
        """Write the part of `source` between `start` and `end` seconds to `dest` (an .mp4)."""
