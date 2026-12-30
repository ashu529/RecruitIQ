import logging
import math
from collections.abc import Mapping, Sequence
from typing import Any

import litellm
from litellm import completion
from pydantic import BaseModel

from app.core.config import Settings, settings

litellm.suppress_debug_info = True
litellm.set_verbose = False

logger = logging.getLogger(__name__)


class GroqServiceError(RuntimeError):
    """Base exception for Groq LLM service failures."""


class GroqConfigurationError(GroqServiceError):
    """Raised when required Groq configuration settings are missing or invalid."""


class GroqAPIError(GroqServiceError):
    """Raised when a Groq API call fails or returns an unusable response."""


class GroqRateLimitError(GroqAPIError):
    """Raised when Groq rejects a request due to rate limiting (HTTP 429)."""

    def __init__(
        self,
        message: str = "Groq LLM rate limit reached. Please retry later.",
        *,
        retry_after_seconds: int | None = None,
    ) -> None:
        super().__init__(message)
        self.retry_after_seconds = retry_after_seconds
        # Prevent CrewAI's BaseLLM rate-limit wrapper from sleeping/retrying on 429.
        self.code = "ServiceQuotaExceededException"


def _is_rate_limit_error(exc: Exception) -> bool:
    """Detect rate-limit errors across LiteLLM and provider exception shapes."""
    if isinstance(exc, litellm.RateLimitError):
        return True
    status_code = getattr(exc, "status_code", None)
    if status_code == 429:
        return True
    response = getattr(exc, "response", None)
    if getattr(response, "status_code", None) == 429:
        return True
    return type(exc).__name__ == "RateLimitError"


def _extract_retry_after_seconds(exc: Exception) -> int | None:
    """Safely parse a Retry-After header in seconds from an exception, if present."""
    headers = getattr(exc, "headers", None)
    if headers is None:
        response = getattr(exc, "response", None)
        headers = getattr(response, "headers", None)
    if not isinstance(headers, Mapping):
        return None

    raw_value: Any = None
    for key, val in headers.items():
        if str(key).lower() == "retry-after":
            raw_value = val
            break

    if raw_value is None:
        return None

    try:
        parsed = float(str(raw_value).strip())
    except (TypeError, ValueError):
        return None

    if not math.isfinite(parsed) or parsed < 0:
        return None
    return math.ceil(parsed)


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
        if _is_rate_limit_error(exc):
            retry_after = _extract_retry_after_seconds(exc)
            logger.warning(
                "Groq completion rate-limited for model %s (retry_after=%s).",
                litellm_model,
                retry_after,
            )
            raise GroqRateLimitError(retry_after_seconds=retry_after) from None

        logger.error(
            "Groq completion failed for model %s (%s).",
            litellm_model,
            type(exc).__name__,
        )
        raise GroqAPIError(
            f"Groq LLM request failed due to a provider error ({type(exc).__name__})."
        ) from None

    return _extract_response_text(response)
