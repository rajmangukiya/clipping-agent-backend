class LLMError(Exception):
    """The LLM call failed: no credentials, API/network error, refusal, or an unusable answer.

    Plain Exception on purpose: clients know nothing about HTTP.
    """
