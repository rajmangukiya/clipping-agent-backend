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
        """Write the part of `source` between `start` and `end` seconds to `dest` (an .mp4).

        `subtitles`: a subtitle file (e.g. .ass) to burn into the picture, timed from the
        start of the cut (0 = first frame of `dest`).
        """
