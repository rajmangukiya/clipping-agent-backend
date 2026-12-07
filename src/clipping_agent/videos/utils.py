from pathlib import Path
from uuid import uuid4


def get_extension(file_name: str | None) -> str:
    """Return the lowercased extension, e.g. "My Clip.MP4" -> ".mp4"."""
    return Path(file_name or "").suffix.lower()


def make_unique_file_name(extension: str) -> str:
    """Return a random, collision-free name, e.g. "3f2a...b7.mp4"."""
    return f"{uuid4()}{extension}"
