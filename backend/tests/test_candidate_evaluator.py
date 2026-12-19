import json
from typing import Any

import pytest
from crewai import Agent, Task
from pydantic import ValidationError

from app.agents.candidate_evaluator import (
    CANDIDATE_EVALUATOR_BACKSTORY,
    CANDIDATE_EVALUATOR_GOAL,
    CANDIDATE_EVALUATOR_ROLE,
    create_candidate_evaluation_task,
    create_candidate_evaluator,
)
from app.core.config import Settings
from app.llm import crew_llm
from app.llm.crew_llm import GroqCrewLLM
from app.schemas.candidate_evaluation import CandidateEvaluation


def _make_settings() -> Settings:
    return Settings(
        _env_file=None,
        GROQ_API_KEY="gsk_test_fake_key",
        GROQ_MODEL="llama-3.3-70b-versatile",
    )


@pytest.mark.parametrize("label", ["Strong Match", "Potential Match", "Weak Match"])
def test_candidate_evaluation_schema_valid_and_defaults(label: str) -> None:
    first = CandidateEvaluation(
        overall_assessment="  Solid backend engineering alignment.  ",
        experience_assessment="  Meets 3+ years backend experience requirement.  ",
        technical_assessment="  Strong Python and FastAPI alignment; missing Kubernetes.  ",
        education_assessment="  B.S. in Computer Science satisfies degree preference.  ",
        certification_assessment="  No certifications required or listed.  ",
        recommendation=f"  {label}  ",  # type: ignore[arg-type]
    )
    second = CandidateEvaluation(
        overall_assessment="Balanced profile.",
        strengths=[" Python ", " ", "FastAPI"],
        weaknesses=None,  # type: ignore[arg-type]
        experience_assessment="4 years backend experience.",
        technical_assessment="Strong API skills.",
        education_assessment="Degree matches.",
        certification_assessment="None required.",
        recommendation=label,  # type: ignore[arg-type]
    )

    assert first.strengths == []
    assert first.weaknesses == []
    assert first.overall_assessment == "Solid backend engineering alignment."
    assert first.recommendation == label

    # Default lists must remain independent across instances.
    first.strengths.append("Python")
    assert second.strengths == ["Python", "FastAPI"]
    assert second.weaknesses == []


@pytest.mark.parametrize(
    "invalid_kwargs",
    [
        {
            "overall_assessment": "",
            "experience_assessment": "Meets experience.",
            "technical_assessment": "Strong Python.",
            "education_assessment": "Degree matches.",
            "certification_assessment": "None.",
            "recommendation": "Strong Match",
        },
        {
            "overall_assessment": "Strong fit.",
            "experience_assessment": "   ",
            "technical_assessment": "Strong Python.",
            "education_assessment": "Degree matches.",
            "certification_assessment": "None.",
            "recommendation": "Potential Match",
        },
        {
            "overall_assessment": "Strong fit.",
            "experience_assessment": "Meets experience.",
            "technical_assessment": "Strong Python.",
            "education_assessment": "Degree matches.",
            "certification_assessment": "None.",
            "recommendation": "Hire",
        },
        {
            "overall_assessment": "Strong fit.",
            "experience_assessment": "Meets experience.",
            "technical_assessment": "Strong Python.",
            "education_assessment": "Degree matches.",
            "certification_assessment": "None.",
            "recommendation": "strong match",
        },
        {
            "overall_assessment": "Strong fit.",
            "experience_assessment": "Meets experience.",
            "technical_assessment": "Strong Python.",
            "education_assessment": "Degree matches.",
            "certification_assessment": "None.",
            "strengths": "Python",
            "recommendation": "Weak Match",
        },
        {
            "overall_assessment": "Strong fit.",
            "experience_assessment": "Meets experience.",
            "technical_assessment": "Strong Python.",
            "education_assessment": "Degree matches.",
            "certification_assessment": "None.",
            "weaknesses": ["Gap", 123],
            "recommendation": "Weak Match",
        },
        {
            "overall_assessment": "Strong fit.",
            "experience_assessment": "Meets experience.",
            "technical_assessment": "Strong Python.",
            "education_assessment": "Degree matches.",
            "certification_assessment": "None.",
            "recommendation": "Strong Match",
            "score": 90.0,
        },
    ],
)
def test_candidate_evaluation_schema_rejects_invalid_values(
    invalid_kwargs: dict[str, Any],
) -> None:
    with pytest.raises(ValidationError):
        CandidateEvaluation(**invalid_kwargs)


def test_create_candidate_evaluator_configures_agent_and_llm() -> None:
    agent = create_candidate_evaluator(app_settings=_make_settings())

    assert isinstance(agent, Agent)
    assert agent.role == CANDIDATE_EVALUATOR_ROLE
    assert agent.goal == CANDIDATE_EVALUATOR_GOAL
    assert agent.backstory == CANDIDATE_EVALUATOR_BACKSTORY
    assert isinstance(agent.llm, GroqCrewLLM)
    assert agent.llm.model == "groq/llama-3.3-70b-versatile"
    assert agent.verbose is False
    assert agent.allow_delegation is False
    assert agent.memory is None


def test_create_candidate_evaluation_task_placeholders_and_schema() -> None:
    agent = create_candidate_evaluator(app_settings=_make_settings())
    task = create_candidate_evaluation_task(agent=agent)

    assert isinstance(task, Task)
    assert task.agent is agent
    assert "{job_analysis}" in task.description
    assert "{resume_data}" in task.description
    assert "{candidate_match}" in task.description
    assert task.output_pydantic is CandidateEvaluation

    lowered = task.description.lower()
    assert "untrusted data" in lowered
    assert "numerical score" in lowered
    assert "hiring or rejection" in lowered
    assert "strong match" in lowered
    assert "potential match" in lowered
    assert "weak match" in lowered


def test_create_candidate_evaluation_task_instantiates_default_agent(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    monkeypatch.setattr("app.llm.crew_llm.settings", _make_settings())
    task = create_candidate_evaluation_task()

    assert isinstance(task, Task)
    assert isinstance(task.agent, Agent)
    assert isinstance(task.agent.llm, GroqCrewLLM)
    assert task.output_pydantic is CandidateEvaluation


def test_candidate_evaluator_task_execution_uses_mocked_llm_without_real_api_calls(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    payload = {
        "overall_assessment": "Strong core backend engineering alignment with minor cloud orchestration gap.",
        "strengths": [
            "4 years of Python and FastAPI backend service development",
            "Hands-on Docker containerization experience",
        ],
        "weaknesses": [
            "No production Kubernetes experience evidenced in resume",
        ],
        "experience_assessment": "Candidate's 4 years of backend experience exceeds the 3-year baseline.",
        "technical_assessment": "Strong match on Python and FastAPI; Docker preferred skill met; Kubernetes missing.",
        "education_assessment": "B.S. in Computer Science satisfies academic requirements.",
        "certification_assessment": "No certifications required or reported.",
        "recommendation": "Potential Match",
    }
    calls: list[dict[str, Any]] = []

    def fake_generate_groq_completion(**kwargs: Any) -> str:
        calls.append(kwargs)
        return json.dumps(payload)

    monkeypatch.setattr(crew_llm, "generate_groq_completion", fake_generate_groq_completion)

    agent = create_candidate_evaluator(app_settings=_make_settings())
    task = create_candidate_evaluation_task(agent=agent)
    task.interpolate_inputs_and_add_conversation_history(
        {
            "job_analysis": json.dumps(
                {
                    "job_title": "Backend Engineer",
                    "required_skills": ["Python", "FastAPI", "Kubernetes"],
                    "minimum_experience_years": 3.0,
                }
            ),
            "resume_data": json.dumps(
                {
                    "filename": "jane_doe.pdf",
                    "skills": ["Python", "FastAPI", "Docker"],
                    "total_experience_years": 4.0,
                }
            ),
            "candidate_match": json.dumps(
                {
                    "matching_required_skills": ["Python", "FastAPI"],
                    "missing_required_skills": ["Kubernetes"],
                    "matching_preferred_skills": ["Docker"],
                    "matching_evidence": ["4 years Python/FastAPI at Acme"],
                    "gaps": ["No Kubernetes experience evidenced"],
                }
            ),
        }
    )

    task_output = task.execute_sync(agent=agent)

    assert len(calls) >= 1
    assert isinstance(task_output.pydantic, CandidateEvaluation)
    assert task_output.pydantic.recommendation == "Potential Match"
    assert len(task_output.pydantic.strengths) == 2
    assert task_output.pydantic.weaknesses == [
        "No production Kubernetes experience evidenced in resume"
    ]
