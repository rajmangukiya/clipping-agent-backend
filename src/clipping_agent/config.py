from functools import lru_cache
from pathlib import Path
from typing import Literal, Self

from pydantic import Field, PostgresDsn, SecretStr, model_validator
from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    model_config = SettingsConfigDict(env_file=".env", extra="ignore")

    app_name: str = "Clipping Agent"

    debug: bool = False

    database_url: PostgresDsn

    storage_backend: Literal["local", "s3"] = "local"

    storage_dir: Path = Path("media")

    # AWS keys are not here: boto3 reads ~/.aws or the environment
    s3_bucket_videos: str | None = None
    aws_region: str | None = None
    # ~/.aws profile; leave unset on servers with an IAM role
    aws_profile: str | None = None

    download_url_expiry_seconds: int = Field(default=3600, gt=0, le=7 * 24 * 3600)

    # speech-to-text (faster-whisper)
    # model: tiny, base, small, medium, large-v3-turbo, large-v3 (bigger = slower, more accurate)
    whisper_model: str = "small"
    # "cpu", "cuda" (NVIDIA GPU), "mps" (Apple GPU, experimental) or "auto"
    whisper_device: Literal["cpu", "cuda", "mps", "auto"] = "cpu"
    # how the weights are held in memory: "int8" for CPU, "float16" for GPU
    whisper_compute_type: str = "int8"

    # unset: the SDK uses the ANTHROPIC_API_KEY env var or `ant auth login`
    anthropic_api_key: SecretStr | None = None
    llm_model: str = "claude-opus-5-5"
    llm_effort: Literal["low", "medium", "high", "xhigh", "max"] = "medium"

    clip_min_seconds: float = Field(default=15, gt=0)
    clip_max_seconds: float = Field(default=60, gt=0)
    clip_max_count: int = Field(default=5, ge=1, le=20)
    # render shape when the request does not say: "9:16" centre-crops to vertical
    clip_aspect: Literal["original", "9:16"] = "9:16"
    # how 9:16 picks the crop: follow faces and switch to whoever talks, follow faces only, or the centre
    clip_reframe: Literal["speaker", "face", "centre"] = "speaker"
    # frames checked for faces per second (10 sees mouths move), and their width in pixels
    clip_face_sample_fps: float = Field(default=10, gt=0, le=30)
    clip_face_sample_width: int = Field(default=640, ge=160, le=1920)
    # unset: downloaded once to ~/.cache/clipping-agent
    face_model_path: Path | None = None
    # a person counts once they score this in a shot: real faces ~0.9, blurry shoulders and backs of heads ~0.6-0.75
    face_min_score: float = Field(default=0.8, gt=0, lt=1)
    # after that, their weaker detections still count (side-on faces, caps): stops them flickering out
    face_track_score: float = Field(default=0.6, gt=0, lt=1)

    ffmpeg_path: str = "ffmpeg"
    ffprobe_path: str = "ffprobe"
    # ultrafast ... veryslow: speed vs file size
    ffmpeg_preset: str = "veryfast"
    # lower = better quality, bigger file
    ffmpeg_crf: int = Field(default=20, ge=0, le=51)

    # uploads and imports longer than this are refused
    video_max_duration_seconds: float = Field(default=4 * 3600, gt=0)
    # sites /videos/from-url may download from (subdomains included); JSON list in .env
    download_allowed_hosts: list[str] = ["youtube.com", "youtu.be"]

    captions_enabled: bool = True
    caption_style: Literal["highlight", "plain"] = "highlight"
    caption_max_words: int = Field(default=3, ge=1, le=12)
    caption_font: str = "Arial"
    # fraction of the video's shorter side
    caption_font_scale: float = Field(default=0.075, gt=0, le=0.3)
    # fraction of the height
    caption_bottom_margin: float = Field(default=0.2, ge=0, le=0.9)
    caption_text_color: str = Field(default="#FFFFFF", pattern=r"^#[0-9A-Fa-f]{6}$")
    caption_highlight_color: str = Field(default="#FFE600", pattern=r"^#[0-9A-Fa-f]{6}$")
    caption_uppercase: bool = False

    @model_validator(mode="after")
    def _clip_range_is_valid(self) -> Self:
        if self.clip_min_seconds >= self.clip_max_seconds:
            raise ValueError("CLIP_MIN_SECONDS must be smaller than CLIP_MAX_SECONDS")
        return self

@lru_cache
def get_settings() -> Settings:
    return Settings()
