from dataclasses import dataclass
from pathlib import Path


@dataclass(frozen=True, slots=True)
class DownloadedVideo:
    path: Path
    title: str | None
    source_url: str  # canonical page URL, e.g. https://www.youtube.com/watch?v=...
