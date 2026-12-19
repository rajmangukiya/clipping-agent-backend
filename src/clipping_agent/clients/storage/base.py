import mimetypes
import uuid
from abc import ABC, abstractmethod
from enum import StrEnum
from pathlib import Path
from typing import BinaryIO


class StorageFolder(StrEnum):
    VIDEOS = "videos"
    CLIPS = "clips"


class Storage(ABC):
    """Storage backend: save() picks a new unique key. Raises StorageFileNotFound / StorageError."""

    @abstractmethod
    def save(self, folder: StorageFolder, data: BinaryIO, content_type: str | None = None) -> str:
        """Store `data` under a new unique key inside `folder` and return the key."""

    @abstractmethod
    def get(self, key: str) -> BinaryIO:
        """Open the file at `key` for reading. The caller must close it."""

    @abstractmethod
    def download(self, key: str, dest: Path) -> None:
        """Copy the file at `key` to the local path `dest` (for tools that need a real file)."""

    @abstractmethod
    def delete(self, key: str) -> None:
        """Delete the file at `key`; do nothing if it does not exist."""

    @abstractmethod
    def get_url(self, key: str, expires_in: int, download_name: str | None = None) -> str:
        """Return a URL for the file; with `download_name`, browsers save it under that name instead of playing it."""

    @staticmethod
    def _new_key(folder: StorageFolder, content_type: str | None) -> str:
        extension = (mimetypes.guess_extension(content_type) or "") if content_type else ""
        return f"{folder}/{uuid.uuid4()}{extension}"
