from functools import lru_cache

from clipping_agent.clients.captions.ass_caption_generator import AssCaptionGenerator
from clipping_agent.clients.captions.base import CaptionGenerator, CaptionStyle
from clipping_agent.config import get_settings


@lru_cache
def get_caption_generator() -> CaptionGenerator | None:
    """The one place that decides how captions are made; None when captions are turned off."""
    settings = get_settings()
    if not settings.captions_enabled:
        return None
    return AssCaptionGenerator(
        CaptionStyle(
            font=settings.caption_font,
            font_scale=settings.caption_font_scale,
            bottom_margin=settings.caption_bottom_margin,
            text_color=settings.caption_text_color,
            highlight_color=settings.caption_highlight_color,
            highlight_words=settings.caption_style == "highlight",
            uppercase=settings.caption_uppercase,
            max_words_per_line=settings.caption_max_words,
        )
    )
