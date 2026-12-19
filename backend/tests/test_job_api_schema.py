from datetime import datetime, timezone
from types import SimpleNamespace
from uuid import uuid4

import pytest
from pydantic import ValidationError

from app.schemas.job_analysis import JobAnalysisResult
from app.schemas.job_api import JobCreateRequest, JobResponse


def test_job_create_request_valid_and_trimmed() -> None:
    req = JobCreateRequest(
        title="  Senior Backend Engineer  ",
        description="  Build FastAPI and PostgreSQL services.  ",
    )

    assert req.title == "Senior Backend Engineer"
    assert req.description == "Build FastAPI and PostgreSQL services."


@pytest.mark.parametrize(
    "invalid_kwargs",
    [
        {"title": "", "description": "Valid description"},
        {"title": "   ", "description": "Valid description"},
        {"title": "Backend Engineer", "description": ""},
        {"title": "Backend Engineer", "description": " \n\t "},
        {"title": "A" * 256, "description": "Valid description"},
        {"title": "Backend Engineer", "description": "Valid", "extra_field": "nope"},
    ],
)
def test_job_create_request_rejects_invalid_and_extra_fields(
    invalid_kwargs: dict,
) -> None:
    with pytest.raises(ValidationError):
        JobCreateRequest(**invalid_kwargs)


def test_job_response_validates_from_orm_object() -> None:
    now = datetime.now(timezone.utc)
    job_id = uuid4()
    analysis_dict = {
        "job_title": "Backend Engineer",
        "job_summary": "Build FastAPI APIs.",
        "responsibilities": ["Develop REST endpoints"],
        "required_skills": ["Python", "FastAPI"],
        "preferred_skills": ["Docker"],
        "minimum_experience_years": 3.0,
        "education_requirements": [],
        "certifications": [],
        "seniority_level": "Mid-level",
        "employment_type": "Full-time",
    }
    orm_job = SimpleNamespace(
        id=job_id,
        title="Backend Engineer",
        description="Build FastAPI APIs.",
        required_skills=["Python", "FastAPI"],
        analysis=analysis_dict,
        created_at=now,
        updated_at=now,
    )

    response = JobResponse.model_validate(orm_job)

    assert response.id == job_id
    assert response.title == "Backend Engineer"
    assert response.required_skills == ["Python", "FastAPI"]
    assert isinstance(response.analysis, JobAnalysisResult)
    assert response.analysis.minimum_experience_years == 3.0
    assert response.created_at == now
    assert response.updated_at == now


def test_job_response_rejects_invalid_nested_analysis() -> None:
    now = datetime.now(timezone.utc)
    orm_job = SimpleNamespace(
        id=uuid4(),
        title="Backend Engineer",
        description="Build FastAPI APIs.",
        required_skills=["Python"],
        analysis={"job_title": "Backend Engineer", "unexpected": True},
        created_at=now,
        updated_at=now,
    )

    with pytest.raises(ValidationError):
        JobResponse.model_validate(orm_job)
