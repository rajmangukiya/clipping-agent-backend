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

    # which Storage to use: "local" (disk) or "s3"
    storage_backend: Literal["local", "s3"] = "local"

    # local storage
    storage_dir: Path = Path("media")

    # s3 storage (AWS keys are NOT here: boto3 reads them from ~/.aws or the environment)
    s3_bucket_videos: str | None = None
    aws_region: str | None = None
    # which ~/.aws profile to use; leave unset on servers that use an IAM role / env credentials
    aws_profile: str | None = None

    # how long a download URL stays valid
    download_url_expiry_seconds: int = Field(default=3600, gt=0, le=7 * 24 * 3600)

    # speech-to-text (faster-whisper)
    # model: tiny, base, small, medium, large-v3-turbo, large-v3 (bigger = slower, more accurate)
    whisper_model: str = "small"
    # "cpu", "cuda" (NVIDIA GPU), "mps" (Apple GPU, experimental) or "auto"
    whisper_device: Literal["cpu", "cuda", "mps", "auto"] = "cpu"
    # how the weights are held in memory: "int8" for CPU, "float16" for GPU
    whisper_compute_type: str = "int8"


    # LLM (Anthropic). Without a key here the SDK falls back to the ANTHROPIC_API_KEY
    # environment variable or an `ant auth login` profile.
    anthropic_api_key: SecretStr | None = None
    llm_model: str = "claude-opus-5-5"
    # how hard the model thinks: low, medium, high, xhigh, max (higher = slower, costlier)
    llm_effort: Literal["low", "medium", "high", "xhigh", "max"] = "medium"

    # clip suggestions
    clip_min_seconds: float = Field(default=15, gt=0)
    clip_max_seconds: float = Field(default=60, gt=0)
    clip_max_count: int = Field(default=5, ge=1, le=20)

    # clip rendering (ffmpeg)
    ffmpeg_path: str = "ffmpeg"
    ffprobe_path: str = "ffprobe"
    # encoding speed vs file size: ultrafast, superfast, veryfast, faster, fast, medium, slow, ...
    ffmpeg_preset: str = "veryfast"
    # quality: lower = better and bigger; 18-23 is typical
    ffmpeg_crf: int = Field(default=20, ge=0, le=51)

    # burned-in captions on rendered clips
    captions_enabled: bool = True
    # "highlight": the spoken word lights up; "plain": whole line in one colour
    caption_style: Literal["highlight", "plain"] = "highlight"
    caption_max_words: int = Field(default=3, ge=1, le=12)
    caption_font: str = "Arial"
    # font size as a fraction of the video's shorter side (0.075 -> 81px on 1080px)
    caption_font_scale: float = Field(default=0.075, gt=0, le=0.3)
    # distance from the bottom as a fraction of the height (keeps clear of app buttons)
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
