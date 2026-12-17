from abc import ABC, abstractmethod
from collections.abc import Sequence
from dataclasses import dataclass
from pathlib import Path


@dataclass(frozen=True, slots=True)
class CaptionWord:
    text: str
    start: float  # seconds from the start of the video the captions are for
    end: float


@dataclass(frozen=True, slots=True)
class CaptionStyle:
    font: str
    # font size as a fraction of the video's shorter side (0.075 -> 81px on 1080px)
    font_scale: float
    # distance of the captions from the bottom, as a fraction of the video's height
    bottom_margin: float
    text_color: str  # "#RRGGBB"
    highlight_color: str  # "#RRGGBB", colour of the word being spoken
    # True: the spoken word lights up; False: the line is shown in one colour
    highlight_words: bool
    uppercase: bool
    max_words_per_line: int


class CaptionGenerator(ABC):
    """What every caption backend must provide: timed words in, a subtitle file out.

    It decides how words are grouped into lines and how they look; burning the file
    into a video is the media client's job. Any failure is raised as CaptionError.
    """

    @abstractmethod
    def write(self, words: Sequence[CaptionWord], width: int, height: int, dest: Path) -> None:
        """Write captions for `words` to `dest`, sized for a `width` x `height` video."""
