import json
from typing import Any

import pytest
from crewai import Agent, Task

from app.agents.job_analyzer import (
    JOB_ANALYZER_BACKSTORY,
    JOB_ANALYZER_GOAL,
    JOB_ANALYZER_ROLE,
    create_job_analysis_task,
    create_job_analyzer,
)
from app.core.config import Settings
from app.llm import crew_llm
from app.llm.crew_llm import GroqCrewLLM
from app.schemas.job_analysis import JobAnalysisResult


def _make_settings() -> Settings:
    return Settings(
        _env_file=None,
        GROQ_API_KEY="gsk_test_fake_key",
        GROQ_MODEL="llama-3.3-70b-versatile",
    )


def test_create_job_analyzer_configures_agent_and_llm() -> None:
    agent = create_job_analyzer(app_settings=_make_settings())

    assert isinstance(agent, Agent)
    assert agent.role == JOB_ANALYZER_ROLE
    assert agent.goal == JOB_ANALYZER_GOAL
    assert agent.backstory == JOB_ANALYZER_BACKSTORY
    assert isinstance(agent.llm, GroqCrewLLM)
    assert agent.llm.model == "groq/llama-3.3-70b-versatile"
    assert agent.verbose is False
    assert agent.allow_delegation is False
    assert agent.memory is None


def test_create_job_analysis_task_placeholders_and_output_schema() -> None:
    test_settings = _make_settings()
    agent = create_job_analyzer(app_settings=test_settings)
    task = create_job_analysis_task(agent=agent)

    assert isinstance(task, Task)
    assert task.agent is agent
    assert "{job_title}" in task.description
    assert "{job_description}" in task.description
    assert task.output_pydantic is JobAnalysisResult

    for expected_field in (
        "job_title",
        "job_summary",
        "responsibilities",
        "required_skills",
        "preferred_skills",
        "education_requirements",
        "certifications",
        "minimum_experience_years",
        "seniority_level",
        "employment_type",
    ):
        assert expected_field in task.description


def test_create_job_analysis_task_instantiates_default_agent(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    monkeypatch.setattr("app.llm.crew_llm.settings", _make_settings())
    task = create_job_analysis_task()

    assert isinstance(task, Task)
    assert isinstance(task.agent, Agent)
    assert isinstance(task.agent.llm, GroqCrewLLM)
    assert task.output_pydantic is JobAnalysisResult


def test_job_analyzer_task_execution_uses_mocked_llm_without_real_api_calls(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    payload = {
        "job_title": "Backend Engineer",
        "job_summary": "Build FastAPI services and PostgreSQL schemas.",
        "responsibilities": ["Develop REST endpoints"],
        "required_skills": ["Python", "FastAPI", "PostgreSQL"],
        "preferred_skills": ["Docker"],
        "minimum_experience_years": 3.0,
        "education_requirements": [],
        "certifications": [],
        "seniority_level": "Mid-level",
        "employment_type": "Full-time",
    }
    calls: list[dict[str, Any]] = []

    def fake_generate_groq_completion(**kwargs: Any) -> str:
        calls.append(kwargs)
        return json.dumps(payload)

    monkeypatch.setattr(crew_llm, "generate_groq_completion", fake_generate_groq_completion)

    agent = create_job_analyzer(app_settings=_make_settings())
    task = create_job_analysis_task(agent=agent)
    task.interpolate_inputs_and_add_conversation_history(
        {
            "job_title": "Backend Engineer",
            "job_description": "3+ years Python, FastAPI, PostgreSQL. Docker nice to have.",
        }
    )

    task_output = task.execute_sync(agent=agent)

    assert len(calls) >= 1
    assert isinstance(task_output.pydantic, JobAnalysisResult)
    assert task_output.pydantic.job_title == "Backend Engineer"
    assert task_output.pydantic.required_skills == ["Python", "FastAPI", "PostgreSQL"]
    assert task_output.pydantic.minimum_experience_years == 3.0
    assert task_output.pydantic.education_requirements == []
