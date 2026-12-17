class StorageError(Exception):
    """The storage backend failed (network, permissions, disk, ...)."""

    def __init__(self, operation: str, key: str | None, reason: str) -> None:
        self.operation = operation
        self.key = key
        self.reason = reason
        where = f" for '{key}'" if key else ""
        super().__init__(f"Storage {operation} failed{where}: {reason}")


class StorageFileNotFound(StorageError):
    """There is no file at this key."""

    def __init__(self, operation: str, key: str) -> None:
        super().__init__(operation, key, "file does not exist")
