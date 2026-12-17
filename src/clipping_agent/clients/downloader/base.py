from abc import ABC, abstractmethod
from dataclasses import dataclass
from pathlib import Path


@dataclass(frozen=True, slots=True)
class DownloadedVideo:
    path: Path
    title: str | None
    source_url: str  # canonical page URL, e.g. https://www.youtube.com/watch?v=...


class VideoDownloader(ABC):
    """Fetches a video from a link. Raises SourceRejected (the link's fault) or DownloadError."""

    @abstractmethod
    def download(self, url: str, dest_dir: Path) -> DownloadedVideo:
        """Download the video at `url` into `dest_dir` (an empty folder the caller cleans up)."""
