import logging
import re
from collections.abc import Collection
from pathlib import Path
from typing import Any
from urllib.parse import urlparse

import yt_dlp

from clipping_agent.clients.downloader.base import VideoDownloader
from clipping_agent.clients.downloader.schemas import DownloadedVideo
from clipping_agent.clients.downloader.exceptions import DownloadError, SourceRejected

logger = logging.getLogger(__name__)

_ANSI = re.compile(r"\x1b\[[0-9;]*m")


class YtDlpDownloader(VideoDownloader):
    def __init__(
        self,
        allowed_hosts: Collection[str],
        max_duration_seconds: float,
        ffmpeg_path: str,
        max_height: int = 1080,
    ) -> None:
        self._allowed_hosts = {h.lower().removeprefix("www.") for h in allowed_hosts}
        self._max_duration = max_duration_seconds
        self._ffmpeg_path = ffmpeg_path
        self._max_height = max_height

    def download(self, url: str, dest_dir: Path) -> DownloadedVideo:
        # yt-dlp fetches almost any URL, so without this a user could make the server
        # request internal addresses or download from sites we never meant to support.
        self._check_host(url)

        with yt_dlp.YoutubeDL(self._options(dest_dir)) as ydl:
            # Read the metadata first so a 10-hour or live video is refused before any download.
            try:
                info = ydl.extract_info(url, download=False)
            except yt_dlp.utils.DownloadError as e:
                raise SourceRejected(f"Cannot read {url}: {_clean(e)}") from e
            self._check_info(url, info)

            try:
                info = ydl.process_ie_result(info, download=True)
            except yt_dlp.utils.DownloadError as e:
                raise DownloadError(f"Downloading {url} failed: {_clean(e)}") from e

        try:
            path = Path(info["requested_downloads"][0]["filepath"])
        except (KeyError, IndexError, TypeError):
            raise DownloadError(f"Downloading {url} produced no file") from None
        if not path.is_file():
            raise DownloadError(f"Downloading {url} produced no file")

        return DownloadedVideo(path=path, title=info.get("title"), source_url=info.get("webpage_url") or url)

    def _check_host(self, url: str) -> None:
        parsed = urlparse(url)
        host = (parsed.hostname or "").lower()
        allowed = any(host == h or host.endswith(f".{h}") for h in self._allowed_hosts)
        if parsed.scheme not in ("http", "https") or not allowed:
            raise SourceRejected(
                f"Cannot import from {host or url}: supported sites are {', '.join(sorted(self._allowed_hosts))}"
            )

    def _check_info(self, url: str, info: dict[str, Any]) -> None:
        if info.get("_type") in ("playlist", "multi_video"):
            raise SourceRejected(f"{url} is a playlist; link a single video")
        if info.get("is_live") or info.get("live_status") in ("is_live", "is_upcoming"):
            raise SourceRejected(f"{url} is a live or upcoming stream")
        duration = info.get("duration")
        if duration and duration > self._max_duration:
            raise SourceRejected(
                f"{url} is {duration / 60:.1f} min long; the limit is {self._max_duration / 60:.1f} min"
            )

    def _options(self, dest_dir: Path) -> dict[str, Any]:
        h = self._max_height
        return {
            # Plain https (DASH) first: YouTube's "Premium" HLS streams are ~3x bigger and download
            # piece by piece. At equal resolution prefer H.264: usually smallest, fastest to decode.
            "format": f"bv*[height<={h}][protocol=https]+ba/b[height<={h}]/bv*+ba/b",
            "format_sort": [f"res:{h}", "vcodec:h264"],
            "merge_output_format": "mp4",
            # for sources that only offer HLS / fragmented streams
            "concurrent_fragment_downloads": 8,
            "outtmpl": str(dest_dir / "video.%(ext)s"),
            "ffmpeg_location": self._ffmpeg_path,
            "noplaylist": True,
            "quiet": True,
            "noprogress": True,
            "logger": logger,
        }


def _clean(error: Exception) -> str:
    return _ANSI.sub("", str(error)).removeprefix("ERROR: ").strip()
