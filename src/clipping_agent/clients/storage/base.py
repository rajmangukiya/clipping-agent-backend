from abc import ABC, abstractmethod
from enum import StrEnum
from typing import BinaryIO


class StorageFolder(StrEnum):
    """The only folders files can be stored in."""

    VIDEOS = "videos"


class Storage(ABC):
    """What every storage backend (local disk, S3, ...) must provide.

    Writing takes (folder, file_name) so new files can only land in known folders.
    Everything after that uses the key that `save` returned.
    """

    @abstractmethod
    def save(self, path: StorageFolder, file_name: str, data: BinaryIO) -> str:
        """Save `data` as path/file_name and return its key."""

    @abstractmethod
    def get(self, key: str) -> BinaryIO:
        """Open the file at `key` for reading. The caller must close it."""

    @abstractmethod
    def delete(self, key: str) -> None:
        """Delete the file at `key`; do nothing if it does not exist."""

    @abstractmethod
    def get_url(self, key: str, expires_in: int) -> str:
        """Return a URL the client can download the file from."""
