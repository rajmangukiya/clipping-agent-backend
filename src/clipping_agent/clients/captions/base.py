from abc import ABC, abstractmethod
from collections.abc import Sequence
from dataclasses import dataclass
from pathlib import Path


@dataclass(frozen=True, slots=True)
class CaptionWord:
    text: str
    start: float  # seconds from the start of the video
    end: float


@dataclass(frozen=True, slots=True)
class CaptionStyle:
    font: str
    # fraction of the video's shorter side
    font_scale: float
    # fraction of the video's height
    bottom_margin: float
    text_color: str
    highlight_color: str
    highlight_words: bool
    uppercase: bool
    max_words_per_line: int


class CaptionGenerator(ABC):
    """Timed words in, subtitle file out. Raises CaptionError on failure."""

    @abstractmethod
    def write(self, words: Sequence[CaptionWord], width: int, height: int, dest: Path) -> None:
        """Write captions for `words` to `dest`, sized for a `width` x `height` video."""
