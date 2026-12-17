from abc import ABC, abstractmethod
from collections.abc import Iterator
from pathlib import Path

from clipping_agent.clients.media.schemas import Crop, MediaInfo, SampledFrame


class VideoProcessor(ABC):
    """Video backend working on local files. Raises MediaError on failure."""

    @abstractmethod
    def probe(self, path: Path) -> MediaInfo:
        """Read a video's duration, size and audio. Raises InvalidMedia if it is not a playable video."""

    @abstractmethod
    def sample_frames(self, path: Path, start: float, end: float, fps: float, width: int) -> Iterator[SampledFrame]:
        """Yield `fps` frames per second of start..end, scaled to `width` pixels wide, one at a time."""

    @abstractmethod
    def scene_cuts(self, path: Path, start: float, end: float, threshold: float = 5.0) -> list[float]:
        """Times (from `start`) where the picture changes abruptly, e.g. a switch between cameras.
        `threshold`: how much of the picture must change, 0-100."""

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
