import logging
from types import SimpleNamespace
from typing import Any

import pytest

from app.core.config import Settings
from app.llm import groq_service
from app.llm.groq_service import (
    GroqAPIError,
    GroqConfigurationError,
    GroqRateLimitError,
    generate_groq_completion,
)


def _make_settings(
    *,
    api_key: str = "gsk_test_fake_secret_123",
    model: str = "llama-3.3-70b-versatile",
) -> Settings:
    return Settings(
        _env_file=None,
        GROQ_API_KEY=api_key,
        GROQ_MODEL=model,
    )


def test_generate_groq_completion_success_with_defaults(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    captured_kwargs: dict[str, Any] = {}

    def fake_completion(**kwargs: Any) -> SimpleNamespace:
        captured_kwargs.update(kwargs)
        return SimpleNamespace(
            choices=[
                SimpleNamespace(
                    message=SimpleNamespace(content="Structured evaluation summary")
                )
            ]
        )

    monkeypatch.setattr(groq_service, "completion", fake_completion)
    test_settings = _make_settings()
    messages = [{"role": "user", "content": "Summarize this candidate profile."}]

    result = generate_groq_completion(messages, app_settings=test_settings)

    assert result == "Structured evaluation summary"
    assert captured_kwargs["model"] == "groq/llama-3.3-70b-versatile"
    assert captured_kwargs["messages"] == messages
    assert captured_kwargs["api_key"] == "gsk_test_fake_secret_123"
    assert captured_kwargs["stream"] is False


def test_generate_groq_completion_passes_optional_parameters(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    captured_kwargs: dict[str, Any] = {}

    def fake_completion(**kwargs: Any) -> dict[str, Any]:
        captured_kwargs.update(kwargs)
        return {
            "choices": [
                {"message": {"content": '{"skills": ["Python", "FastAPI"]}'}}
            ]
        }

    monkeypatch.setattr(groq_service, "completion", fake_completion)
    test_settings = _make_settings(model="groq/mixtral-8x7b-32768")
    messages = [
        {"role": "system", "content": "Return JSON."},
        {"role": "user", "content": "Extract skills."},
    ]

    result = generate_groq_completion(
        messages,
        temperature=0.1,
        max_tokens=256,
        top_p=0.9,
        timeout=15.0,
        response_format={"type": "json_object"},
        seed=42,
        app_settings=test_settings,
    )

    assert result == '{"skills": ["Python", "FastAPI"]}'
    assert captured_kwargs["model"] == "groq/mixtral-8x7b-32768"
    assert captured_kwargs["temperature"] == 0.1
    assert captured_kwargs["max_tokens"] == 256
    assert captured_kwargs["top_p"] == 0.9
    assert captured_kwargs["timeout"] == 15.0
    assert captured_kwargs["response_format"] == {"type": "json_object"}
    assert captured_kwargs["seed"] == 42


def test_generate_groq_completion_missing_api_key_raises_config_error(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    called = False

    def fake_completion(**kwargs: Any) -> None:
        nonlocal called
        called = True

    monkeypatch.setattr(groq_service, "completion", fake_completion)
    test_settings = _make_settings(api_key="   ")

    with pytest.raises(GroqConfigurationError, match="GROQ_API_KEY is not configured"):
        generate_groq_completion(
            [{"role": "user", "content": "Hello"}],
            app_settings=test_settings,
        )

    assert called is False


def test_generate_groq_completion_missing_model_raises_config_error(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    monkeypatch.setattr(groq_service, "completion", lambda **kwargs: None)
    test_settings = _make_settings(model="   ")

    with pytest.raises(GroqConfigurationError, match="GROQ_MODEL is not configured"):
        generate_groq_completion(
            [{"role": "user", "content": "Hello"}],
            app_settings=test_settings,
        )


def test_generate_groq_completion_rejects_empty_messages_and_streaming() -> None:
    test_settings = _make_settings()

    with pytest.raises(ValueError, match="non-empty"):
        generate_groq_completion([], app_settings=test_settings)

    with pytest.raises(ValueError, match="Streaming"):
        generate_groq_completion(
            [{"role": "user", "content": "Hello"}],
            app_settings=test_settings,
            stream=True,
        )


def test_generate_groq_completion_hides_secrets_on_provider_error(
    monkeypatch: pytest.MonkeyPatch,
    caplog: pytest.LogCaptureFixture,
) -> None:
    secret_key = "gsk_super_secret_do_not_expose"

    def failing_completion(**kwargs: Any) -> None:
        raise RuntimeError(f"Authentication failed for key {secret_key}")

    monkeypatch.setattr(groq_service, "completion", failing_completion)
    test_settings = _make_settings(api_key=secret_key)

    with caplog.at_level(logging.ERROR):
        with pytest.raises(GroqAPIError) as exc_info:
            generate_groq_completion(
                [{"role": "user", "content": "Hello"}],
                app_settings=test_settings,
            )

    assert secret_key not in str(exc_info.value)
    assert exc_info.value.__cause__ is None
    assert secret_key not in caplog.text
    assert "RuntimeError" in str(exc_info.value)


def test_generate_groq_completion_empty_response_raises_api_error(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    monkeypatch.setattr(
        groq_service,
        "completion",
        lambda **kwargs: SimpleNamespace(choices=[SimpleNamespace(message=SimpleNamespace(content="   "))]),
    )
    test_settings = _make_settings()

    with pytest.raises(GroqAPIError, match="empty text content"):
        generate_groq_completion(
            [{"role": "user", "content": "Hello"}],
            app_settings=test_settings,
        )


def test_generate_groq_completion_rate_limit_extracts_retry_after_without_leaking_secrets(
    monkeypatch: pytest.MonkeyPatch,
    caplog: pytest.LogCaptureFixture,
) -> None:
    import litellm

    secret_key = "gsk_rate_limit_secret_key"
    pii_prompt = "Candidate John Doe john.doe@secret.example +1-555-9999"

    class FakeRateLimitError(litellm.RateLimitError):
        def __init__(self) -> None:
            Exception.__init__(self, f"429 for {secret_key} prompt={pii_prompt}")
            self.status_code = 429
            self.response = SimpleNamespace(
                status_code=429,
                headers={"Retry-After": "654"},
            )

    monkeypatch.setattr(
        groq_service,
        "completion",
        lambda **kwargs: (_ for _ in ()).throw(FakeRateLimitError()),
    )

    with caplog.at_level(logging.WARNING):
        with pytest.raises(GroqRateLimitError) as exc_info:
            generate_groq_completion(
                [{"role": "user", "content": pii_prompt}],
                app_settings=_make_settings(api_key=secret_key),
            )

    assert isinstance(exc_info.value, GroqAPIError)
    assert exc_info.value.retry_after_seconds == 654
    assert exc_info.value.__cause__ is None
    assert secret_key not in str(exc_info.value)
    assert pii_prompt not in str(exc_info.value)
    assert secret_key not in caplog.text
    assert pii_prompt not in caplog.text


def test_litellm_verbose_debug_is_disabled() -> None:
    import litellm

    assert litellm.suppress_debug_info is True
    assert litellm.set_verbose is False
