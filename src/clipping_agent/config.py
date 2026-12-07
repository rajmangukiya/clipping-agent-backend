from functools import lru_cache
from pathlib import Path
from typing import Literal

from pydantic import Field, PostgresDsn
from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    model_config = SettingsConfigDict(env_file=".env", extra="ignore")

    app_name: str = "Clipping Agent"

    database_url: PostgresDsn

    # which Storage to use: "local" (disk) or "s3"
    storage_backend: Literal["local", "s3"] = "local"

    # local storage
    storage_dir: Path = Path("media")

    # s3 storage (AWS keys are NOT here: boto3 reads them from ~/.aws or the environment)
    s3_bucket: str | None = None
    aws_region: str | None = None

    # how long a download URL stays valid
    download_url_expiry_seconds: int = Field(default=3600, gt=0, le=7 * 24 * 3600)


@lru_cache
def get_settings() -> Settings:
    return Settings()
