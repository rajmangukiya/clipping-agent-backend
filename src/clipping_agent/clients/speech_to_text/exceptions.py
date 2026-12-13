class SpeechToTextError(Exception):
    """Speech-to-text failed: model could not load, or the audio could not be decoded/transcribed.

    Plain Exception on purpose: clients know nothing about HTTP.
    """
