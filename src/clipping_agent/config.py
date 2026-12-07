from functools import lru_cache
from pathlib import Path

from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    model_config = SettingsConfigDict(env_file=".env", extra="ignore")

    app_name: str = "Clipping Agent"
    storage_dir: Path = Path("media")


@lru_cache
def get_settings() -> Settings:
    return Settings()