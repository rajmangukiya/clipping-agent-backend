"""Groups timed words into the lines shown on screen together (format-independent)."""

from collections.abc import Sequence
from dataclasses import dataclass

from clipping_agent.clients.captions.base import CaptionWord

# A pause longer than this starts a new line, so a line never spans a silence.
MAX_GAP_SECONDS = 0.6
# How long a line stays up after its last word, unless the next line starts sooner.
HOLD_SECONDS = 0.4
# A word ending in one of these ends its line (end of a sentence or question).
LINE_ENDINGS = (".", "?", "!")


@dataclass(frozen=True, slots=True)
class CaptionLine:
    words: tuple[CaptionWord, ...]
    end: float  # when the line disappears (may be after its last word ends)

    @property
    def start(self) -> float:
        return self.words[0].start


def group_into_lines(words: Sequence[CaptionWord], max_words_per_line: int) -> tuple[CaptionLine, ...]:
    groups: list[list[CaptionWord]] = []
    for word in words:
        current = groups[-1] if groups else None
        if (
            current is None
            or len(current) >= max_words_per_line
            or word.start - current[-1].end > MAX_GAP_SECONDS
            or current[-1].text.endswith(LINE_ENDINGS)
        ):
            groups.append([word])
        else:
            current.append(word)

    lines = []
    for i, group in enumerate(groups):
        next_start = groups[i + 1][0].start if i + 1 < len(groups) else None
        end = group[-1].end + HOLD_SECONDS
        if next_start is not None:
            end = min(end, next_start)
        lines.append(CaptionLine(words=tuple(group), end=max(end, group[-1].end)))
    return tuple(lines)
