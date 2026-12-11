import logging
from collections.abc import Mapping, Sequence
from typing import Any

from litellm import completion
from pydantic import BaseModel

from app.core.config import Settings, settings

logger = logging.getLogger(__name__)


class GroqServiceError(RuntimeError):
    """Base exception for Groq LLM service failures."""


class GroqConfigurationError(GroqServiceError):
    """Raised when required Groq configuration settings are missing or invalid."""


class GroqAPIError(GroqServiceError):
    """Raised when a Groq API call fails or returns an unusable response."""


def _format_groq_model(model: str) -> str:
    """Ensure the model name uses LiteLLM's groq/ provider prefix."""
    cleaned = model.strip()
    if not cleaned:
        raise GroqConfigurationError("GROQ_MODEL is not configured.")
    if cleaned.startswith("groq/"):
        return cleaned
    return f"groq/{cleaned}"


def _extract_response_text(response: Any) -> str:
    """Extract the assistant message content string from a LiteLLM response."""
    choices = (
        response.get("choices")
        if isinstance(response, Mapping)
        else getattr(response, "choices", None)
    )
    if not choices:
        raise GroqAPIError("Groq completion response contained no choices.")

    first_choice = choices[0]
    message = (
        first_choice.get("message")
        if isinstance(first_choice, Mapping)
        else getattr(first_choice, "message", None)
    )
    if message is None:
        raise GroqAPIError("Groq completion response choice contained no message.")

    content = (
        message.get("content")
        if isinstance(message, Mapping)
        else getattr(message, "content", None)
    )
    if not isinstance(content, str) or not content.strip():
        raise GroqAPIError("Groq completion response returned empty text content.")

    return content


def generate_groq_completion(
    messages: Sequence[Mapping[str, Any]],
    temperature: float | None = None,
    max_tokens: int | None = None,
    top_p: float | None = None,
    timeout: float | None = None,
    response_format: Mapping[str, Any] | type[BaseModel] | None = None,
    model: str | None = None,
    app_settings: Settings | None = None,
    **extra_params: Any,
) -> str:
    """Execute a synchronous chat completion against Groq via LiteLLM and return text."""
    if not messages:
        raise ValueError("messages must be a non-empty sequence.")

    if extra_params.get("stream") is True:
        raise ValueError("Streaming responses are not supported by generate_groq_completion.")

    active_settings = app_settings or settings
    api_key = (active_settings.GROQ_API_KEY or "").strip()
    if not api_key:
        logger.error("Groq completion attempted without GROQ_API_KEY configured.")
        raise GroqConfigurationError(
            "GROQ_API_KEY is not configured. Set GROQ_API_KEY in backend/.env or environment variables."
        )

    configured_model = model if model is not None else active_settings.GROQ_MODEL
    litellm_model = _format_groq_model(configured_model)

    request_kwargs: dict[str, Any] = {
        "model": litellm_model,
        "messages": list(messages),
        "api_key": api_key,
        "stream": False,
    }
    optional_params: dict[str, Any] = {
        "temperature": temperature,
        "max_tokens": max_tokens,
        "top_p": top_p,
        "timeout": timeout,
        "response_format": response_format,
    }
    for key, value in optional_params.items():
        if value is not None:
            request_kwargs[key] = value

    for key, value in extra_params.items():
        if key not in {"api_key", "model", "messages", "stream"} and value is not None:
            request_kwargs[key] = value

    try:
        response = completion(**request_kwargs)
    except Exception as exc:
        logger.error(
            "Groq completion failed for model %s (%s).",
            litellm_model,
            type(exc).__name__,
        )
        raise GroqAPIError(
            f"Groq LLM request failed due to a provider error ({type(exc).__name__})."
        ) from None

    return _extract_response_text(response)
