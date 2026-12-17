from abc import ABC, abstractmethod
from pathlib import Path

from clipping_agent.clients.downloader.schemas import DownloadedVideo


class VideoDownloader(ABC):
    """Fetches a video from a link. Raises SourceRejected (the link's fault) or DownloadError."""

    @abstractmethod
    def download(self, url: str, dest_dir: Path) -> DownloadedVideo:
        """Download the video at `url` into `dest_dir` (an empty folder the caller cleans up)."""
