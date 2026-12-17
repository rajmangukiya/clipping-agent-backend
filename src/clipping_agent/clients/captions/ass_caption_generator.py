"""Captions as an ASS subtitle file: the styled-subtitle format that ffmpeg's libass draws."""

import re
from collections.abc import Sequence
from pathlib import Path

from clipping_agent.clients.captions.base import CaptionGenerator, CaptionStyle, CaptionWord
from clipping_agent.clients.captions.exceptions import CaptionError
from clipping_agent.clients.captions.lines import CaptionLine, group_into_lines

_HEX_COLOR = re.compile(r"^#([0-9A-Fa-f]{6})$")


def _ass_color(hex_color: str, alpha: int = 0) -> str:
    """"#RRGGBB" -> ASS "&HAABBGGRR" (ASS stores blue first; alpha 0 = opaque)."""
    match = _HEX_COLOR.match(hex_color)
    if match is None:
        raise CaptionError(f"Caption colour must be #RRGGBB, got {hex_color!r}")
    rgb = match.group(1)
    return f"&H{alpha:02X}{rgb[4:6]}{rgb[2:4]}{rgb[0:2]}".upper()


def _ass_time(seconds: float) -> str:
    """Seconds -> "H:MM:SS.cc" (ASS times are in centiseconds)."""
    total = max(0, round(seconds * 100))
    hours, rest = divmod(total, 360000)
    minutes, rest = divmod(rest, 6000)
    secs, centis = divmod(rest, 100)
    return f"{hours}:{minutes:02d}:{secs:02d}.{centis:02d}"


class AssCaptionGenerator(CaptionGenerator):
    """Writes captions as an .ass file; the style comes from settings, the size from each video."""

    _STYLE_NAME = "Caption"
    # outline thickness relative to the font size, and side margins relative to the width
    _OUTLINE_SCALE = 0.08
    _SIDE_MARGIN_SCALE = 0.06

    def __init__(self, style: CaptionStyle) -> None:
        if style.max_words_per_line < 1:
            raise CaptionError("max_words_per_line must be at least 1")
        self._style = style
        # Colours are checked once here, so a bad setting fails before any video work.
        self._text_color = _ass_color(style.text_color)
        self._highlight_color = _ass_color(style.highlight_color)

    def write(self, words: Sequence[CaptionWord], width: int, height: int, dest: Path) -> None:
        if width <= 0 or height <= 0:
            raise CaptionError(f"Cannot size captions for a {width}x{height} video")
        lines = group_into_lines(words, self._style.max_words_per_line)
        try:
            dest.write_text(self._document(lines, width, height), encoding="utf-8")
        except OSError as e:
            raise CaptionError(f"Could not write captions to {dest}: {e.strerror or e}") from e

    # --- document parts --------------------------------------------------------------------

    def _document(self, lines: tuple[CaptionLine, ...], width: int, height: int) -> str:
        events = [event for line in lines for event in self._line_events(line)]
        return self._header(width, height) + "\n".join(events) + "\n"

    def _header(self, width: int, height: int) -> str:
        font_size = round(min(width, height) * self._style.font_scale)
        outline = max(2, round(font_size * self._OUTLINE_SCALE))
        shadow = max(1, outline // 2)
        margin_v = round(height * self._style.bottom_margin)
        margin_h = round(width * self._SIDE_MARGIN_SCALE)
        return f"""\
[Script Info]
ScriptType: v4.00+
PlayResX: {width}
PlayResY: {height}
WrapStyle: 0
ScaledBorderAndShadow: yes

[V4+ Styles]
Format: Name, Fontname, Fontsize, PrimaryColour, SecondaryColour, OutlineColour, BackColour, \
Bold, Italic, Underline, StrikeOut, ScaleX, ScaleY, Spacing, Angle, BorderStyle, Outline, Shadow, \
Alignment, MarginL, MarginR, MarginV, Encoding
Style: {self._STYLE_NAME},{self._style.font},{font_size},{self._text_color},{self._text_color},\
&H00000000,&H80000000,-1,0,0,0,100,100,0,0,1,{outline},{shadow},2,\
{margin_h},{margin_h},{margin_v},1

[Events]
Format: Layer, Start, End, Style, Name, MarginL, MarginR, MarginV, Effect, Text
"""

    def _line_events(self, line: CaptionLine) -> list[str]:
        words = [self._clean(word.text) for word in line.words]
        if not self._style.highlight_words:
            return [self._dialogue(line.start, line.end, " ".join(words))]

        # One event per word: the whole line, with the spoken word in the highlight colour.
        # Each event lasts until the next word starts, so the line never flickers.
        events = []
        for i, word in enumerate(line.words):
            until = line.words[i + 1].start if i + 1 < len(line.words) else line.end
            if until <= word.start:
                continue  # zero-length word (Whisper does this): the next event covers it
            text = " ".join(
                f"{{\\c{self._highlight_color}}}{w}{{\\r}}" if j == i else w for j, w in enumerate(words)
            )
            events.append(self._dialogue(word.start, until, text))
        return events

    def _dialogue(self, start: float, end: float, text: str) -> str:
        return f"Dialogue: 0,{_ass_time(start)},{_ass_time(end)},{self._STYLE_NAME},,0,0,0,,{text}"

    def _clean(self, text: str) -> str:
        # "{", "}" and "\" are ASS markup: replace them so a word can never inject styling.
        text = text.replace("\\", "/").replace("{", "(").replace("}", ")").strip()
        return text.upper() if self._style.uppercase else text
