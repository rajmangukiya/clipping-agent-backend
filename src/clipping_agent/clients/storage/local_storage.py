import shutil
from pathlib import Path
from typing import BinaryIO

from clipping_agent.clients.storage.base import Storage, StorageFolder


class LocalStorage(Storage):
    """Stores files on the local disk, under a single root folder. For development only."""

    def __init__(self, root: Path | str) -> None:
        self._root = Path(root).resolve()
        self._mkdir(self._root)

    @staticmethod
    def _mkdir(folder: Path) -> None:
        """Create `folder` and any missing parents; do nothing if it exists."""
        folder.mkdir(parents=True, exist_ok=True)

    def _full_path(self, key: str) -> Path:
        """Turn a key into root/key and make sure it stays inside root."""
        full = (self._root / key).resolve()
        if not full.is_relative_to(self._root):
            raise ValueError(f"Path escapes storage root: {key}")
        return full

    def save(self, folder: StorageFolder, data: BinaryIO, content_type: str | None = None) -> str:
        key = self._new_key(folder, content_type)
        target = self._full_path(key)
        self._mkdir(target.parent)

        # "xb" = create only: fails instead of overwriting if the file somehow exists.
        with target.open("xb") as out:
            shutil.copyfileobj(data, out)

        return key

    def get(self, key: str) -> BinaryIO:
        target = self._full_path(key)
        if not target.is_file():
            raise FileNotFoundError(f"No such file in storage: {key}")
        return target.open("rb")

    def download(self, key: str, dest: Path) -> None:
        source = self._full_path(key)
        if not source.is_file():
            raise FileNotFoundError(f"No such file in storage: {key}")
        shutil.copyfile(source, dest)

    def delete(self, key: str) -> None:
        self._full_path(key).unlink(missing_ok=True)

    def get_url(self, key: str, expires_in: int) -> str:
        # A file:// URL only works on this machine; fine for local development.
        return self._full_path(key).as_uri()
