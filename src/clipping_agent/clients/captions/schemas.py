from dataclasses import dataclass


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


@dataclass(frozen=True, slots=True)
class CaptionLine:
    words: tuple[CaptionWord, ...]
    end: float

    @property
    def start(self) -> float:
        return self.words[0].start
