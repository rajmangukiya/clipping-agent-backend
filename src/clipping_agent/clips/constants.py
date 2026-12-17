from enum import StrEnum


class ClipStatus(StrEnum):
    SUGGESTED = "suggested"
    RENDERED = "rendered"


CLIP_START_PADDING_SECONDS = 0.2
CLIP_END_PADDING_SECONDS = 0.4

CLIP_TITLE_MAX_LENGTH = 200

MIN_SCORE = 1
MAX_SCORE = 10
