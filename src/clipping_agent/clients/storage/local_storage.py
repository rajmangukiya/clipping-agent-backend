import shutil
from pathlib import Path
from typing import BinaryIO

from clipping_agent.clients.storage.base import Storage, StorageFolder
from clipping_agent.clients.storage.exceptions import StorageError, StorageFileNotFound


class LocalStorage(Storage):
    """Files on local disk under one root folder (development only)."""

    def __init__(self, root: Path | str) -> None:
        self._root = Path(root).resolve()
        self._mkdir(self._root)

    @staticmethod
    def _mkdir(folder: Path) -> None:
        folder.mkdir(parents=True, exist_ok=True)

    def _full_path(self, key: str) -> Path:
        """root/key, refusing keys that escape the root."""
        full = (self._root / key).resolve()
        if not full.is_relative_to(self._root):
            raise StorageError("resolve", key, "key points outside the storage folder")
        return full

    def save(self, folder: StorageFolder, data: BinaryIO, content_type: str | None = None) -> str:
        key = self._new_key(folder, content_type)
        target = self._full_path(key)
        try:
            self._mkdir(target.parent)
            # "xb": fail rather than overwrite
            with target.open("xb") as out:
                shutil.copyfileobj(data, out)
        except OSError as e:
            raise StorageError("upload", key, e.strerror or str(e)) from e

        return key

    def get(self, key: str) -> BinaryIO:
        target = self._full_path(key)
        if not target.is_file():
            raise StorageFileNotFound("read", key)
        try:
            return target.open("rb")
        except OSError as e:
            raise StorageError("read", key, e.strerror or str(e)) from e

    def download(self, key: str, dest: Path) -> None:
        source = self._full_path(key)
        if not source.is_file():
            raise StorageFileNotFound("download", key)
        try:
            shutil.copyfile(source, dest)
        except OSError as e:
            raise StorageError("download", key, e.strerror or str(e)) from e

    def delete(self, key: str) -> None:
        try:
            self._full_path(key).unlink(missing_ok=True)
        except OSError as e:
            raise StorageError("delete", key, e.strerror or str(e)) from e

    def get_url(self, key: str, expires_in: int, download_name: str | None = None) -> str:
        return self._full_path(key).as_uri()
