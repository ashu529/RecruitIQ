import json
from typing import Any

import pytest
from crewai import Agent, Task
from pydantic import ValidationError

from app.agents.interview_question_generator import (
    INTERVIEW_QUESTION_GENERATOR_BACKSTORY,
    INTERVIEW_QUESTION_GENERATOR_GOAL,
    INTERVIEW_QUESTION_GENERATOR_ROLE,
    create_interview_question_generator,
    create_interview_question_task,
)
from app.core.config import Settings
from app.llm import crew_llm
from app.llm.crew_llm import GroqCrewLLM
from app.schemas.interview_questions import InterviewQuestionsResult


def _make_settings() -> Settings:
    return Settings(
        _env_file=None,
        GROQ_API_KEY="gsk_test_fake_key",
        GROQ_MODEL="llama-3.3-70b-versatile",
    )


def test_interview_questions_result_validation_and_defaults() -> None:
    first = InterviewQuestionsResult()
    second = InterviewQuestionsResult(
        technical_questions=["  How do you design idempotent FastAPI endpoints?  "],
        hr_questions=["  Tell me about a production incident you helped resolve.  "],
        project_questions=None,  # type: ignore[arg-type]
    )

    assert first.technical_questions == []
    assert first.hr_questions == []
    assert first.project_questions == []

    # Default lists must not share state across instances.
    first.technical_questions.append("Explain PostgreSQL indexing.")
    assert second.technical_questions == [
        "How do you design idempotent FastAPI endpoints?"
    ]
    assert second.hr_questions == [
        "Tell me about a production incident you helped resolve."
    ]
    assert second.project_questions == []


@pytest.mark.parametrize(
    "invalid_kwargs",
    [
        {"technical_questions": [""]},
        {"hr_questions": ["   "]},
        {"project_questions": ["Valid question", "\t\n"]},
        {"technical_questions": "Not a list"},
        {"hr_questions": [123]},
        {"technical_questions": ["Q1"], "answers": ["A1"]},
        {"technical_questions": ["Q1"], "score": 85.0},
    ],
)
def test_interview_questions_result_rejects_invalid_and_extra_fields(
    invalid_kwargs: dict[str, Any],
) -> None:
    with pytest.raises(ValidationError):
        InterviewQuestionsResult(**invalid_kwargs)


def test_create_interview_question_generator_configures_agent_and_llm() -> None:
    agent = create_interview_question_generator(app_settings=_make_settings())

    assert isinstance(agent, Agent)
    assert agent.role == INTERVIEW_QUESTION_GENERATOR_ROLE
    assert agent.goal == INTERVIEW_QUESTION_GENERATOR_GOAL
    assert agent.backstory == INTERVIEW_QUESTION_GENERATOR_BACKSTORY
    assert isinstance(agent.llm, GroqCrewLLM)
    assert agent.llm.model == "groq/llama-3.3-70b-versatile"
    assert agent.verbose is False
    assert agent.allow_delegation is False
    assert agent.memory is None


def test_create_interview_question_task_placeholders_and_schema() -> None:
    agent = create_interview_question_generator(app_settings=_make_settings())
    task = create_interview_question_task(agent=agent)

    assert isinstance(task, Task)
    assert task.agent is agent
    assert "{job_analysis}" in task.description
    assert "{resume_data}" in task.description
    assert "{candidate_match}" in task.description
    assert "{candidate_evaluation}" in task.description
    assert task.output_pydantic is InterviewQuestionsResult

    lowered = task.description.lower()
    assert "untrusted data" in lowered
    assert "do not generate answers" in lowered
    assert "hiring/rejection" in lowered


def test_create_interview_question_task_instantiates_default_agent(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    monkeypatch.setattr("app.llm.crew_llm.settings", _make_settings())
    task = create_interview_question_task()

    assert isinstance(task, Task)
    assert isinstance(task.agent, Agent)
    assert isinstance(task.agent.llm, GroqCrewLLM)
    assert task.output_pydantic is InterviewQuestionsResult


def test_interview_question_task_execution_uses_mocked_llm_without_real_api_calls(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    payload = {
        "technical_questions": [
            "How have you managed SQLAlchemy session lifecycles and connection pooling in FastAPI?",
            "How would you design Kubernetes liveness and readiness probes for a Python API service?",
        ],
        "hr_questions": [
            "In your 4 years at Acme, how did you prioritize competing API feature and reliability work?",
        ],
        "project_questions": [
            "In your Order Sync Pipeline project, how did you handle retry idempotency on partial failures?",
        ],
    }
    calls: list[dict[str, Any]] = []

    def fake_generate_groq_completion(**kwargs: Any) -> str:
        calls.append(kwargs)
        return json.dumps(payload)

    monkeypatch.setattr(crew_llm, "generate_groq_completion", fake_generate_groq_completion)

    agent = create_interview_question_generator(app_settings=_make_settings())
    task = create_interview_question_task(agent=agent)
    task.interpolate_inputs_and_add_conversation_history(
        {
            "job_analysis": json.dumps(
                {
                    "job_title": "Backend Engineer",
                    "required_skills": ["Python", "FastAPI", "Kubernetes"],
                }
            ),
            "resume_data": json.dumps(
                {
                    "filename": "jane_doe.pdf",
                    "skills": ["Python", "FastAPI"],
                    "experience": ["Backend Engineer at Acme (4 years)"],
                    "projects": ["Order Sync Pipeline"],
                }
            ),
            "candidate_match": json.dumps(
                {
                    "matching_required_skills": ["Python", "FastAPI"],
                    "missing_required_skills": ["Kubernetes"],
                }
            ),
            "candidate_evaluation": json.dumps(
                {
                    "recommendation": "Potential Match",
                    "weaknesses": ["No production Kubernetes experience evidenced"],
                }
            ),
        }
    )

    task_output = task.execute_sync(agent=agent)

    assert len(calls) >= 1
    assert isinstance(task_output.pydantic, InterviewQuestionsResult)
    assert len(task_output.pydantic.technical_questions) == 2
    assert len(task_output.pydantic.hr_questions) == 1
    assert len(task_output.pydantic.project_questions) == 1
