from pathlib import Path


def get_extension(file_name: str | None) -> str:
    """Return the lowercased extension, e.g. "My Clip.MP4" -> ".mp4"."""
    return Path(file_name or "").suffix.lower()
