import mimetypes
import uuid
from abc import ABC, abstractmethod
from enum import StrEnum
from pathlib import Path
from typing import BinaryIO


class StorageFolder(StrEnum):
    """The only folders files can be stored in."""

    VIDEOS = "videos"
    CLIPS = "clips"


class Storage(ABC):
    """What every storage backend (local disk, S3, ...) must provide.

    Storage owns naming: callers hand over bytes and get back a unique key.
    Everything after that (get, delete, get_url) uses that key.
    Anything the caller wants to remember about the file (original name, size, ...)
    belongs in the caller's own records, not in the key.

    Errors: every method raises StorageFileNotFound when a key has no file and
    StorageError for any other failure, never the backend library's own exceptions.
    """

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
    def get_url(self, key: str, expires_in: int) -> str:
        """Return a URL the client can download the file from."""

    @staticmethod
    def _new_key(folder: StorageFolder, content_type: str | None) -> str:
        """A fresh key like "videos/<uuid>.mp4"; the extension only helps humans and tools."""
        extension = (mimetypes.guess_extension(content_type) or "") if content_type else ""
        return f"{folder}/{uuid.uuid4()}{extension}"
