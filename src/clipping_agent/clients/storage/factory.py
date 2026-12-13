from functools import lru_cache

from clipping_agent.clients.storage.base import Storage
from clipping_agent.clients.storage.local_storage import LocalStorage
from clipping_agent.clients.storage.s3_storage import S3Storage
from clipping_agent.config import get_settings


@lru_cache
def get_storage() -> Storage:
    """The one place that decides which storage backend the app uses."""
    settings = get_settings()

    if settings.storage_backend == "s3":
        if not settings.s3_bucket_videos:
            raise RuntimeError("STORAGE_BACKEND=s3 needs S3_BUCKET_VIDEOS to be set")
        return S3Storage(settings.s3_bucket_videos, settings.aws_region, settings.aws_profile)

    return LocalStorage(settings.storage_dir)
