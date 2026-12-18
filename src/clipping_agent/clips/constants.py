from enum import StrEnum


class ClipAspect(StrEnum):
    ORIGINAL = "original"
    VERTICAL = "9:16"


class ClipFraming(StrEnum):
    CENTRE = "centre"
    FACE = "face"
    SPEAKER = "speaker"  # followed faces and switched to whoever was talking


# Shorts / Reels / TikTok size
VERTICAL_OUTPUT_WIDTH = 1080
VERTICAL_OUTPUT_HEIGHT = 1920


class ClipStatus(StrEnum):
    SUGGESTED = "suggested"
    RENDERED = "rendered"


CLIP_START_PADDING_SECONDS = 0.2
CLIP_END_PADDING_SECONDS = 0.4

CLIP_TITLE_MAX_LENGTH = 200

MIN_SCORE = 1
MAX_SCORE = 10
