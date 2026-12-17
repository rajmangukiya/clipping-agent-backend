class LLMError(Exception):
    """The LLM call failed (credentials, API, refusal or unusable answer)."""
