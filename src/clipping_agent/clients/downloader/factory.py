from functools import lru_cache

from clipping_agent.clients.downloader.base import VideoDownloader
from clipping_agent.clients.downloader.yt_dlp_downloader import YtDlpDownloader
from clipping_agent.config import get_settings


@lru_cache
def get_video_downloader() -> VideoDownloader:
    settings = get_settings()
    return YtDlpDownloader(
        allowed_hosts=settings.download_allowed_hosts,
        max_duration_seconds=settings.video_max_duration_seconds,
        ffmpeg_path=settings.ffmpeg_path,
    )
