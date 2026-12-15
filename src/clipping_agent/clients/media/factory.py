from functools import lru_cache

from clipping_agent.clients.media.base import VideoProcessor
from clipping_agent.clients.media.ffmpeg_video_processor import FfmpegVideoProcessor
from clipping_agent.config import get_settings


@lru_cache
def get_video_processor() -> VideoProcessor:
    """The one place that decides which video-processing backend the app uses."""
    settings = get_settings()
    return FfmpegVideoProcessor(
        ffmpeg_path=settings.ffmpeg_path,
        ffprobe_path=settings.ffprobe_path,
        preset=settings.ffmpeg_preset,
        crf=settings.ffmpeg_crf,
    )
