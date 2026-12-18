from __future__ import annotations

from typing import TYPE_CHECKING, Any

from crewai.llms.base_llm import BaseLLM
from pydantic import BaseModel, Field

from app.core.config import Settings, settings
from app.llm.groq_service import _format_groq_model, generate_groq_completion

if TYPE_CHECKING:
    from crewai.agents.agent_builder.base_agent import BaseAgent
    from crewai.task import Task
    from crewai.tools.base_tool import BaseTool
    from crewai.utilities.types import LLMMessage


class GroqCrewLLM(BaseLLM):
    """Synchronous CrewAI BaseLLM adapter backed by RecruitIQ's Groq service."""

    app_settings: Settings | None = Field(default=None, exclude=True)

    def __init__(self, **data: Any) -> None:
        active_settings = data.get("app_settings") or settings
        configured_model = data.get("model") or active_settings.GROQ_MODEL
        data["model"] = _format_groq_model(str(configured_model))
        data.setdefault("provider", "groq")
        data.setdefault("llm_type", "groq")
        super().__init__(**data)

    def supports_function_calling(self) -> bool:
        """Disable native tool/function calling so CrewAI uses prompt-based JSON conversion."""
        return False

    def supports_stop_words(self) -> bool:
        """Return True when stop sequences are configured for this adapter."""
        return self._supports_stop_words_implementation()

    def call(
        self,
        messages: str | list[LLMMessage],
        tools: list[dict[str, BaseTool]] | None = None,
        callbacks: list[Any] | None = None,
        available_functions: dict[str, Any] | None = None,
        from_task: Task | None = None,
        from_agent: BaseAgent | None = None,
        response_model: type[BaseModel] | None = None,
    ) -> str | Any:
        """Execute a synchronous completion through generate_groq_completion()."""
        if not messages or (isinstance(messages, str) and not messages.strip()):
            raise ValueError("messages must be a non-empty string or list of messages.")

        formatted_messages = self._format_messages(messages)
        stop_sequences = self.stop_sequences
        max_tokens = int(self.max_tokens) if self.max_tokens is not None else None

        extra_params: dict[str, Any] = {}
        if self.seed is not None:
            extra_params["seed"] = self.seed
        if stop_sequences:
            extra_params["stop"] = list(stop_sequences)

        response_text = generate_groq_completion(
            messages=formatted_messages,
            temperature=self.temperature,
            max_tokens=max_tokens,
            top_p=self.top_p,
            model=self.model,
            app_settings=self.app_settings,
            **extra_params,
        )

        if stop_sequences:
            response_text = self._apply_stop_words(response_text)

        if response_model is not None:
            return self._validate_structured_output(response_text, response_model)

        return response_text
