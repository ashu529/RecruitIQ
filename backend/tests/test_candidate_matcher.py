import json
from typing import Any

import pytest
from crewai import Agent, Task
from pydantic import ValidationError

from app.agents.candidate_matcher import (
    CANDIDATE_MATCHER_BACKSTORY,
    CANDIDATE_MATCHER_GOAL,
    CANDIDATE_MATCHER_ROLE,
    create_candidate_matcher,
    create_candidate_matching_task,
)
from app.core.config import Settings
from app.llm import crew_llm
from app.llm.crew_llm import GroqCrewLLM
from app.schemas.candidate_match import CandidateMatchResult


def _make_settings() -> Settings:
    return Settings(
        _env_file=None,
        GROQ_API_KEY="gsk_test_fake_key",
        GROQ_MODEL="llama-3.3-70b-versatile",
    )


def test_candidate_match_result_validation_and_defaults() -> None:
    first = CandidateMatchResult(
        relevant_experience_summary="  4 years building FastAPI services.  ",
        education_match_summary="  B.S. in Computer Science meets degree requirement.  ",
        certification_match_summary="  No certifications listed or required.  ",
    )
    second = CandidateMatchResult(
        matching_required_skills=[" Python ", " ", "FastAPI"],
        missing_required_skills=None,  # type: ignore[arg-type]
        matching_preferred_skills=["Docker"],
        relevant_experience_summary="4 years backend experience.",
        education_match_summary="Degree matches.",
        certification_match_summary="None specified.",
        matching_evidence=["Built FastAPI services at Acme"],
        gaps=["No PostgreSQL tuning experience mentioned"],
    )

    assert first.matching_required_skills == []
    assert first.missing_required_skills == []
    assert first.matching_preferred_skills == []
    assert first.matching_evidence == []
    assert first.gaps == []
    assert first.relevant_experience_summary == "4 years building FastAPI services."

    # Ensure default lists are not shared across instances.
    first.matching_required_skills.append("Python")
    assert second.matching_required_skills == ["Python", "FastAPI"]
    assert second.missing_required_skills == []


@pytest.mark.parametrize(
    "invalid_kwargs",
    [
        {
            "relevant_experience_summary": "",
            "education_match_summary": "Matches.",
            "certification_match_summary": "None.",
        },
        {
            "relevant_experience_summary": "Matches.",
            "education_match_summary": "   ",
            "certification_match_summary": "None.",
        },
        {
            "relevant_experience_summary": "Matches.",
            "education_match_summary": "Matches.",
            "certification_match_summary": "None.",
            "matching_required_skills": "Python",
        },
        {
            "relevant_experience_summary": "Matches.",
            "education_match_summary": "Matches.",
            "certification_match_summary": "None.",
            "gaps": ["Missing Docker", 123],
        },
        {
            "relevant_experience_summary": "Matches.",
            "education_match_summary": "Matches.",
            "certification_match_summary": "None.",
            "score": 88.5,
        },
    ],
)
def test_candidate_match_result_rejects_invalid_and_extra_fields(
    invalid_kwargs: dict[str, Any],
) -> None:
    with pytest.raises(ValidationError):
        CandidateMatchResult(**invalid_kwargs)


def test_create_candidate_matcher_configures_agent_and_llm() -> None:
    agent = create_candidate_matcher(app_settings=_make_settings())

    assert isinstance(agent, Agent)
    assert agent.role == CANDIDATE_MATCHER_ROLE
    assert agent.goal == CANDIDATE_MATCHER_GOAL
    assert agent.backstory == CANDIDATE_MATCHER_BACKSTORY
    assert isinstance(agent.llm, GroqCrewLLM)
    assert agent.llm.model == "groq/llama-3.3-70b-versatile"
    assert agent.verbose is False
    assert agent.allow_delegation is False
    assert agent.memory is None


def test_create_candidate_matching_task_placeholders_and_output_schema() -> None:
    agent = create_candidate_matcher(app_settings=_make_settings())
    task = create_candidate_matching_task(agent=agent)

    assert isinstance(task, Task)
    assert task.agent is agent
    assert "{job_analysis}" in task.description
    assert "{resume_data}" in task.description
    assert task.output_pydantic is CandidateMatchResult

    lowered = task.description.lower()
    assert "untrusted data" in lowered
    assert "numerical score" in lowered
    assert "hiring or rejection" in lowered


def test_create_candidate_matching_task_instantiates_default_agent(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    monkeypatch.setattr("app.llm.crew_llm.settings", _make_settings())
    task = create_candidate_matching_task()

    assert isinstance(task, Task)
    assert isinstance(task.agent, Agent)
    assert isinstance(task.agent.llm, GroqCrewLLM)
    assert task.output_pydantic is CandidateMatchResult


def test_candidate_matcher_task_execution_uses_mocked_llm_without_real_api_calls(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    payload = {
        "matching_required_skills": ["Python", "FastAPI"],
        "missing_required_skills": ["Kubernetes"],
        "matching_preferred_skills": ["Docker"],
        "relevant_experience_summary": "4 years of backend Python API development aligns with the 3-year requirement.",
        "education_match_summary": "B.S. in Computer Science matches required degree.",
        "certification_match_summary": "No certifications required or reported.",
        "matching_evidence": [
            "Backend Engineer at Acme (4 years) building FastAPI and Docker services"
        ],
        "gaps": ["No Kubernetes experience evidenced in resume"],
    }
    calls: list[dict[str, Any]] = []

    def fake_generate_groq_completion(**kwargs: Any) -> str:
        calls.append(kwargs)
        return json.dumps(payload)

    monkeypatch.setattr(crew_llm, "generate_groq_completion", fake_generate_groq_completion)

    agent = create_candidate_matcher(app_settings=_make_settings())
    task = create_candidate_matching_task(agent=agent)
    task.interpolate_inputs_and_add_conversation_history(
        {
            "job_analysis": json.dumps(
                {
                    "job_title": "Backend Engineer",
                    "required_skills": ["Python", "FastAPI", "Kubernetes"],
                    "preferred_skills": ["Docker"],
                    "minimum_experience_years": 3.0,
                }
            ),
            "resume_data": json.dumps(
                {
                    "filename": "jane_doe.pdf",
                    "skills": ["Python", "FastAPI", "Docker"],
                    "experience": ["Backend Engineer at Acme (4 years)"],
                    "total_experience_years": 4.0,
                }
            ),
        }
    )

    task_output = task.execute_sync(agent=agent)

    assert len(calls) >= 1
    assert isinstance(task_output.pydantic, CandidateMatchResult)
    assert task_output.pydantic.matching_required_skills == ["Python", "FastAPI"]
    assert task_output.pydantic.missing_required_skills == ["Kubernetes"]
    assert task_output.pydantic.matching_preferred_skills == ["Docker"]
    assert len(task_output.pydantic.matching_evidence) == 1
    assert task_output.pydantic.gaps == ["No Kubernetes experience evidenced in resume"]
