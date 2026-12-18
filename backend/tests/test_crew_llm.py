from typing import Any

import pytest
from crewai.llms.base_llm import BaseLLM, call_stop_override
from pydantic import BaseModel

from app.core.config import Settings
from app.llm import crew_llm
from app.llm.crew_llm import GroqCrewLLM
from app.llm.groq_service import GroqAPIError, GroqConfigurationError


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


def test_groq_crew_llm_configures_model_from_settings_without_duplicating_key() -> None:
    test_settings = _make_settings(model="llama-3.3-70b-versatile")
    llm = GroqCrewLLM(app_settings=test_settings)

    assert isinstance(llm, BaseLLM)
    assert llm.model == "groq/llama-3.3-70b-versatile"
    assert llm.provider == "groq"
    assert llm.api_key is None
    assert llm.supports_function_calling() is False
    assert llm.supports_stop_words() is False


def test_groq_crew_llm_call_normalizes_string_input(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    captured: dict[str, Any] = {}

    def fake_generate(**kwargs: Any) -> str:
        captured.update(kwargs)
        return "Analyzed job description."

    monkeypatch.setattr(crew_llm, "generate_groq_completion", fake_generate)
    test_settings = _make_settings()
    llm = GroqCrewLLM(app_settings=test_settings)

    result = llm.call("Analyze this job description.")

    assert result == "Analyzed job description."
    assert captured["messages"] == [
        {"role": "user", "content": "Analyze this job description."}
    ]
    assert captured["model"] == "groq/llama-3.3-70b-versatile"
    assert captured["app_settings"] is test_settings


def test_groq_crew_llm_call_forwards_messages_and_generation_params(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    captured: dict[str, Any] = {}

    def fake_generate(**kwargs: Any) -> str:
        captured.update(kwargs)
        return "Structured response"

    monkeypatch.setattr(crew_llm, "generate_groq_completion", fake_generate)
    test_settings = _make_settings()
    llm = GroqCrewLLM(
        app_settings=test_settings,
        temperature=0.2,
        top_p=0.9,
        max_tokens=512,
        seed=7,
        stop=["Observation:", "Final Answer:"],
    )
    messages = [
        {"role": "system", "content": "You are a recruitment analyst."},
        {"role": "user", "content": "Evaluate skills."},
    ]

    result = llm.call(messages)

    assert result == "Structured response"
    assert captured["messages"] == messages
    assert captured["temperature"] == 0.2
    assert captured["top_p"] == 0.9
    assert captured["max_tokens"] == 512
    assert captured["seed"] == 7
    assert captured["stop"] == ["Observation:", "Final Answer:"]


def test_groq_crew_llm_stop_words_truncate_and_honor_override(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    monkeypatch.setattr(
        crew_llm,
        "generate_groq_completion",
        lambda **kwargs: "Thought: check skills\nObservation: raw tool text",
    )
    test_settings = _make_settings()
    llm = GroqCrewLLM(app_settings=test_settings, stop=["Observation:"])

    assert llm.supports_stop_words() is True
    assert llm.call("Evaluate") == "Thought: check skills"

    llm_no_stop = GroqCrewLLM(app_settings=test_settings)
    assert llm_no_stop.supports_stop_words() is False
    with call_stop_override(llm_no_stop, ["Observation:"]):
        assert llm_no_stop.supports_stop_words() is True
        assert llm_no_stop.call("Evaluate") == "Thought: check skills"


def test_groq_crew_llm_preserves_groq_service_exceptions(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    test_settings = _make_settings(api_key="")
    llm = GroqCrewLLM(app_settings=test_settings)

    def raise_config_error(**kwargs: Any) -> str:
        raise GroqConfigurationError("GROQ_API_KEY is not configured.")

    monkeypatch.setattr(crew_llm, "generate_groq_completion", raise_config_error)
    with pytest.raises(GroqConfigurationError, match="GROQ_API_KEY"):
        llm.call("Hello")

    def raise_api_error(**kwargs: Any) -> str:
        raise GroqAPIError("Groq LLM request failed due to a provider error (TimeoutError).")

    monkeypatch.setattr(crew_llm, "generate_groq_completion", raise_api_error)
    with pytest.raises(GroqAPIError, match="TimeoutError"):
        llm.call("Hello")


def test_groq_crew_llm_rejects_empty_messages() -> None:
    llm = GroqCrewLLM(app_settings=_make_settings())

    with pytest.raises(ValueError, match="non-empty"):
        llm.call("")

    with pytest.raises(ValueError, match="non-empty"):
        llm.call("   ")

    with pytest.raises(ValueError, match="non-empty"):
        llm.call([])


def test_groq_crew_llm_validates_response_model_when_provided(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    class SampleOutput(BaseModel):
        title: str

    monkeypatch.setattr(
        crew_llm,
        "generate_groq_completion",
        lambda **kwargs: '{"title": "Backend Engineer"}',
    )
    llm = GroqCrewLLM(app_settings=_make_settings())

    parsed = llm.call("Extract title", response_model=SampleOutput)

    assert isinstance(parsed, SampleOutput)
    assert parsed.title == "Backend Engineer"
