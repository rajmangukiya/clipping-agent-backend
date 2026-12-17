from abc import ABC, abstractmethod
from pathlib import Path

from clipping_agent.clients.media.schemas import Crop, MediaInfo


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
        crop: Crop | None = None,
        subtitles: Path | None = None,
    ) -> None:
        """Cut `source` to `dest` (.mp4), optionally cropped, burning in `subtitles` (timed from the cut's start, sized for the output)."""
