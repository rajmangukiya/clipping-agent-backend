from abc import ABC, abstractmethod

from pydantic import BaseModel


class LLM(ABC):
    """What every LLM backend (Anthropic, ...) must provide.

    The client is transport only: callers own the prompt and the output schema.
    Any failure is raised as LLMError, never the provider SDK's own exceptions.
    """

    @property
    @abstractmethod
    def model_name(self) -> str:
        """Which model answers, e.g. "anthropic/claude-opus-5-5" (stored with results)."""

    @abstractmethod
    def generate[T: BaseModel](
        self,
        *,
        system: str,
        prompt: str,
        output_type: type[T],
        max_tokens: int = 16000,
    ) -> T:
        """Ask the model and return its answer validated as `output_type`."""
