import json
from typing import Any

import pytest
from crewai import Agent, Task
from pydantic import ValidationError

from app.agents.recruitment_report_generator import (
    RECRUITMENT_REPORT_GENERATOR_BACKSTORY,
    RECRUITMENT_REPORT_GENERATOR_GOAL,
    RECRUITMENT_REPORT_GENERATOR_ROLE,
    create_recruitment_report_generator,
    create_recruitment_report_task,
)
from app.core.config import Settings
from app.llm import crew_llm
from app.llm.crew_llm import GroqCrewLLM
from app.schemas.recruitment_report import RecruitmentReport


def _make_settings() -> Settings:
    return Settings(
        _env_file=None,
        GROQ_API_KEY="gsk_test_fake_key",
        GROQ_MODEL="llama-3.3-70b-versatile",
    )


@pytest.mark.parametrize("recommendation", ["Strong Match", "Potential Match", "Weak Match"])
def test_recruitment_report_schema_valid_and_defaults(recommendation: str) -> None:
    first = RecruitmentReport(
        job_title="  Backend Engineer  ",
        candidate_name="   ",
        executive_summary="  Candidate aligns well with Python and FastAPI requirements.  ",
        evaluation_recommendation=f"  {recommendation}  ",  # type: ignore[arg-type]
    )
    second = RecruitmentReport(
        job_title="Backend Engineer",
        candidate_name="  Jane Doe  ",
        executive_summary="Summary text.",
        key_strengths=[" Python ", " ", "FastAPI"],
        identified_gaps=None,  # type: ignore[arg-type]
        evaluation_recommendation=recommendation,  # type: ignore[arg-type]
        interview_focus_areas=["Kubernetes fundamentals"],
        recruiter_notes=["Confirm production deployment ownership"],
    )

    assert first.job_title == "Backend Engineer"
    assert first.candidate_name is None
    assert (
        first.executive_summary
        == "Candidate aligns well with Python and FastAPI requirements."
    )
    assert first.evaluation_recommendation == recommendation
    assert first.key_strengths == []
    assert first.identified_gaps == []
    assert first.interview_focus_areas == []
    assert first.recruiter_notes == []

    # Ensure default lists do not share state across instances.
    first.key_strengths.append("Python")
    assert second.candidate_name == "Jane Doe"
    assert second.key_strengths == ["Python", "FastAPI"]
    assert second.identified_gaps == []


@pytest.mark.parametrize(
    "invalid_kwargs",
    [
        {
            "job_title": "",
            "executive_summary": "Summary.",
            "evaluation_recommendation": "Strong Match",
        },
        {
            "job_title": "Backend Engineer",
            "executive_summary": "   ",
            "evaluation_recommendation": "Potential Match",
        },
        {
            "job_title": "Backend Engineer",
            "executive_summary": "Summary.",
            "evaluation_recommendation": "Hire",
        },
        {
            "job_title": "Backend Engineer",
            "executive_summary": "Summary.",
            "evaluation_recommendation": "weak match",
        },
        {
            "job_title": "Backend Engineer",
            "executive_summary": "Summary.",
            "evaluation_recommendation": "",
        },
        {
            "job_title": "Backend Engineer",
            "executive_summary": "Summary.",
            "evaluation_recommendation": "Strong Match",
            "key_strengths": "Python",
        },
        {
            "job_title": "Backend Engineer",
            "executive_summary": "Summary.",
            "evaluation_recommendation": "Strong Match",
            "recruiter_notes": ["Note", 42],
        },
        {
            "job_title": "Backend Engineer",
            "executive_summary": "Summary.",
            "evaluation_recommendation": "Strong Match",
            "score": 88.0,
        },
    ],
)
def test_recruitment_report_schema_rejects_invalid_and_extra_fields(
    invalid_kwargs: dict[str, Any],
) -> None:
    with pytest.raises(ValidationError):
        RecruitmentReport(**invalid_kwargs)


def test_create_recruitment_report_generator_configures_agent_and_llm() -> None:
    agent = create_recruitment_report_generator(app_settings=_make_settings())

    assert isinstance(agent, Agent)
    assert agent.role == RECRUITMENT_REPORT_GENERATOR_ROLE
    assert agent.goal == RECRUITMENT_REPORT_GENERATOR_GOAL
    assert agent.backstory == RECRUITMENT_REPORT_GENERATOR_BACKSTORY
    assert isinstance(agent.llm, GroqCrewLLM)
    assert agent.llm.model == "groq/llama-3.3-70b-versatile"
    assert agent.verbose is False
    assert agent.allow_delegation is False
    assert agent.memory is None


def test_create_recruitment_report_task_placeholders_and_schema() -> None:
    agent = create_recruitment_report_generator(app_settings=_make_settings())
    task = create_recruitment_report_task(agent=agent)

    assert isinstance(task, Task)
    assert task.agent is agent
    assert "{job_analysis}" in task.description
    assert "{resume_data}" in task.description
    assert "{candidate_match}" in task.description
    assert "{candidate_evaluation}" in task.description
    assert "{interview_questions}" in task.description
    assert task.output_pydantic is RecruitmentReport

    lowered = task.description.lower()
    assert "untrusted data" in lowered
    assert "preserve the evaluation_recommendation" in lowered
    assert "numerical scores" in lowered
    assert "hiring or rejection" in lowered


def test_create_recruitment_report_task_instantiates_default_agent(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    monkeypatch.setattr("app.llm.crew_llm.settings", _make_settings())
    task = create_recruitment_report_task()

    assert isinstance(task, Task)
    assert isinstance(task.agent, Agent)
    assert isinstance(task.agent.llm, GroqCrewLLM)
    assert task.output_pydantic is RecruitmentReport


def test_recruitment_report_task_execution_uses_mocked_llm_without_real_api_calls(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    payload = {
        "job_title": "Backend Engineer",
        "candidate_name": "Jane Doe",
        "executive_summary": (
            "Jane Doe demonstrates solid Python and FastAPI experience aligned with "
            "core role requirements, with Kubernetes remaining an unverified gap."
        ),
        "key_strengths": [
            "4 years of Python and FastAPI API engineering",
            "Docker containerization experience",
        ],
        "identified_gaps": [
            "No production Kubernetes experience evidenced in resume",
        ],
        "evaluation_recommendation": "Potential Match",
        "interview_focus_areas": [
            "Assess container orchestration readiness and Kubernetes fundamentals",
            "Verify SQLAlchemy pooling and PostgreSQL performance tuning depth",
        ],
        "recruiter_notes": [
            "Confirm role scope on the Order Sync Pipeline project during technical screen",
        ],
    }
    calls: list[dict[str, Any]] = []

    def fake_generate_groq_completion(**kwargs: Any) -> str:
        calls.append(kwargs)
        return json.dumps(payload)

    monkeypatch.setattr(crew_llm, "generate_groq_completion", fake_generate_groq_completion)

    agent = create_recruitment_report_generator(app_settings=_make_settings())
    task = create_recruitment_report_task(agent=agent)
    task.interpolate_inputs_and_add_conversation_history(
        {
            "job_analysis": json.dumps({"job_title": "Backend Engineer"}),
            "resume_data": json.dumps({"full_name": "Jane Doe", "filename": "jane_doe.pdf"}),
            "candidate_match": json.dumps({"missing_required_skills": ["Kubernetes"]}),
            "candidate_evaluation": json.dumps({"recommendation": "Potential Match"}),
            "interview_questions": json.dumps(
                {"technical_questions": ["How would you design Kubernetes probes?"]}
            ),
        }
    )

    task_output = task.execute_sync(agent=agent)

    assert len(calls) >= 1
    assert isinstance(task_output.pydantic, RecruitmentReport)
    assert task_output.pydantic.job_title == "Backend Engineer"
    assert task_output.pydantic.candidate_name == "Jane Doe"
    assert task_output.pydantic.evaluation_recommendation == "Potential Match"
    assert len(task_output.pydantic.key_strengths) == 2
    assert task_output.pydantic.identified_gaps == [
        "No production Kubernetes experience evidenced in resume"
    ]
    assert len(task_output.pydantic.interview_focus_areas) == 2
    assert len(task_output.pydantic.recruiter_notes) == 1
