from abc import ABC, abstractmethod
from enum import StrEnum
from typing import BinaryIO


class StorageFolder(StrEnum):
    """The only folders files can be stored in."""

    VIDEOS = "videos"


class Storage(ABC):
    """What every storage backend (local disk, S3, ...) must provide."""

    @abstractmethod
    def save(self, path: StorageFolder, file_name: str, data: BinaryIO) -> str:
        """Save `data` as path/file_name and return its stored path."""

    @abstractmethod
    def get(self, path: StorageFolder, file_name: str) -> BinaryIO:
        """Open path/file_name for reading. The caller must close it."""
