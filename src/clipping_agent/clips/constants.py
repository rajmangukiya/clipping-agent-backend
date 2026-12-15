from enum import StrEnum


class ClipStatus(StrEnum):
    SUGGESTED = "suggested"  # picked by the LLM, no video file yet
    RENDERED = "rendered"  # cut and stored; storage_key is set


# Breathing room around the spoken words, so a clip doesn't start or end on a cut-off syllable.
CLIP_START_PADDING_SECONDS = 0.2
CLIP_END_PADDING_SECONDS = 0.4

# Longest a clip title may be (matches the DB column).
CLIP_TITLE_MAX_LENGTH = 200

# Scores the LLM is asked to give.
MIN_SCORE = 1
MAX_SCORE = 10
