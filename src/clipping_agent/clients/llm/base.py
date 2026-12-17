from abc import ABC, abstractmethod

from pydantic import BaseModel


class LLM(ABC):
    """LLM backend: callers own the prompt and output schema. Raises LLMError on failure."""

    @property
    @abstractmethod
    def model_name(self) -> str:
        """Model id, e.g. "anthropic/claude-opus-5-5"."""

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
