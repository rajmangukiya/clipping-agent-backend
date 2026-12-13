from functools import lru_cache

from clipping_agent.clients.speech_to_text.base import SpeechToText
from clipping_agent.clients.speech_to_text.faster_whisper_speech_to_text import FasterWhisperSpeechToText
from clipping_agent.config import get_settings


@lru_cache
def get_speech_to_text() -> SpeechToText:
    """The one place that decides which speech-to-text backend the app uses.

    Cached, so the whole process shares one instance and therefore one loaded model.
    """
    settings = get_settings()
    return FasterWhisperSpeechToText(
        model_name=settings.whisper_model,
        device=settings.whisper_device,
        compute_type=settings.whisper_compute_type,
    )
