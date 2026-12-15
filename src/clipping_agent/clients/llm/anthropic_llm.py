import anthropic
from pydantic import BaseModel, ValidationError

from clipping_agent.clients.llm.base import LLM
from clipping_agent.clients.llm.exceptions import LLMError

# On a policy decline, the API re-runs the request on a fallback model inside the same call.
_FALLBACK_BETA = "server-side-fallback-2026-07-01"


class AnthropicLLM(LLM):
    """Claude through the Anthropic SDK, with structured (Pydantic) output."""

    def __init__(self, model: str, effort: str, api_key: str | None = None) -> None:
        self._model = model
        self._effort = effort
        # api_key=None -> SDK's normal lookup: ANTHROPIC_API_KEY env var or an `ant auth login` profile
        self._client = anthropic.Anthropic(api_key=api_key)

    @property
    def model_name(self) -> str:
        return f"anthropic/{self._model}"

    def generate[T: BaseModel](
        self,
        *,
        system: str,
        prompt: str,
        output_type: type[T],
        max_tokens: int = 16000,
    ) -> T:
        try:
            response = self._client.beta.messages.parse(
                model=self._model,
                max_tokens=max_tokens,
                system=system,
                messages=[{"role": "user", "content": prompt}],
                output_format=output_type,
                output_config={"effort": self._effort},
                betas=[_FALLBACK_BETA],
                fallbacks="default",
            )
        except anthropic.APIStatusError as e:
            raise LLMError(f"Anthropic API error {e.status_code}: {e.message}") from e
        except anthropic.APIConnectionError as e:
            raise LLMError(f"Could not reach the Anthropic API: {e}") from e
        except anthropic.AnthropicError as e:
            raise LLMError(f"Anthropic SDK error: {e}") from e
        except ValidationError as e:
            raise LLMError(f"Model answer does not match {output_type.__name__}: {e}") from e
        except TypeError as e:
            # The SDK raises TypeError when it finds no credentials at all.
            if "authentication" in str(e).lower():
                raise LLMError(
                    "No Anthropic credentials: set ANTHROPIC_API_KEY in .env or run `ant auth login`"
                ) from e
            raise

        if response.stop_reason == "refusal":
            category = response.stop_details.category if response.stop_details else None
            raise LLMError(f"Model declined the request (category: {category or 'unknown'})")
        if response.stop_reason == "max_tokens":
            raise LLMError(f"Model answer was cut off at max_tokens={max_tokens}")
        if response.parsed_output is None:
            raise LLMError(f"Model returned no {output_type.__name__} (stop_reason: {response.stop_reason})")
        return response.parsed_output
