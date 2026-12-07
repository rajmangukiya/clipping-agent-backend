import shutil
from pathlib import Path
from typing import BinaryIO

from clipping_agent.clients.storage.base import Storage, StorageFolder


class LocalStorage(Storage):
    """Stores files on the local disk, under a single root folder."""

    def __init__(self, root: Path | str) -> None:
        self._root = Path(root).resolve()
        self._mkdir(self._root)

    @staticmethod
    def _mkdir(folder: Path) -> None:
        """Create `folder` and any missing parents; do nothing if it exists."""
        folder.mkdir(parents=True, exist_ok=True)

    def _full_path(self, path: StorageFolder, file_name: str) -> Path:
        """
        Build root/path/file_name and make sure it stays inside root.
        """
        
        full = (self._root / path / file_name).resolve()
        if not full.is_relative_to(self._root):
            raise ValueError(f"Path escapes storage root: {path}/{file_name}")
        
        return full

    def save(self, path: StorageFolder, file_name: str, data: BinaryIO) -> str:
        target = self._full_path(path, file_name)
        self._mkdir(target.parent)

        with target.open("wb") as out:
            shutil.copyfileobj(data, out)

        return str(target.relative_to(self._root))

    def get(self, path: StorageFolder, file_name: str) -> BinaryIO:
        target = self._full_path(path, file_name)
        if not target.is_file():
            raise FileNotFoundError(f"No such file in storage: {path}/{file_name}")

        return target.open("rb")
