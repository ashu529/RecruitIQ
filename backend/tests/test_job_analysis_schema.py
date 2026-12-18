import pytest
from pydantic import ValidationError

from app.schemas.job_analysis import JobAnalysisResult


def test_job_analysis_result_valid_full_payload() -> None:
    result = JobAnalysisResult(
        job_title="  Senior Backend Engineer  ",
        job_summary="  Design and scale FastAPI and PostgreSQL services for RecruitIQ.  ",
        responsibilities=[" Build REST APIs ", "Mentor junior engineers", "  "],
        required_skills=[" Python ", "FastAPI", "PostgreSQL"],
        preferred_skills=["Docker", "CrewAI"],
        minimum_experience_years=4.5,
        education_requirements=["B.S. in Computer Science or equivalent experience"],
        certifications=["AWS Certified Developer - Associate"],
        seniority_level="  Senior  ",
        employment_type="  Full-time  ",
    )

    assert result.job_title == "Senior Backend Engineer"
    assert (
        result.job_summary
        == "Design and scale FastAPI and PostgreSQL services for RecruitIQ."
    )
    assert result.responsibilities == ["Build REST APIs", "Mentor junior engineers"]
    assert result.required_skills == ["Python", "FastAPI", "PostgreSQL"]
    assert result.preferred_skills == ["Docker", "CrewAI"]
    assert result.minimum_experience_years == 4.5
    assert result.education_requirements == [
        "B.S. in Computer Science or equivalent experience"
    ]
    assert result.certifications == ["AWS Certified Developer - Associate"]
    assert result.seniority_level == "Senior"
    assert result.employment_type == "Full-time"


def test_job_analysis_result_defaults_and_optional_fields() -> None:
    first = JobAnalysisResult(
        job_title="Backend Engineer",
        job_summary="Build backend APIs.",
    )
    second = JobAnalysisResult(
        job_title="Backend Engineer",
        job_summary="Build backend APIs.",
        required_skills=None,
        seniority_level="   ",
        employment_type="",
    )

    assert first.responsibilities == []
    assert first.required_skills == []
    assert first.preferred_skills == []
    assert first.education_requirements == []
    assert first.certifications == []
    assert first.minimum_experience_years is None
    assert first.seniority_level is None
    assert first.employment_type is None

    # Default lists must not share mutable state across instances.
    first.required_skills.append("Python")
    assert second.required_skills == []
    assert second.seniority_level is None
    assert second.employment_type is None


def test_job_analysis_result_has_field_descriptions() -> None:
    for field_name, field_info in JobAnalysisResult.model_fields.items():
        assert field_info.description, f"{field_name} must define a description"


@pytest.mark.parametrize(
    "missing_or_blank_payload",
    [
        {"job_summary": "Build APIs."},
        {"job_title": "Backend Engineer"},
        {},
        {"job_title": "", "job_summary": "Build APIs."},
        {"job_title": "   ", "job_summary": "Build APIs."},
        {"job_title": "Backend Engineer", "job_summary": ""},
        {"job_title": "Backend Engineer", "job_summary": " \t\n "},
    ],
)
def test_job_analysis_result_rejects_missing_or_blank_required_fields(
    missing_or_blank_payload: dict,
) -> None:
    with pytest.raises(ValidationError):
        JobAnalysisResult(**missing_or_blank_payload)


@pytest.mark.parametrize(
    "bad_experience",
    [-1, -0.1, 50.1, 100, float("nan"), float("inf"), float("-inf"), True, False, "five"],
)
def test_job_analysis_result_rejects_invalid_experience_values(
    bad_experience: object,
) -> None:
    with pytest.raises(ValidationError):
        JobAnalysisResult(
            job_title="Backend Engineer",
            job_summary="Build backend APIs.",
            minimum_experience_years=bad_experience,  # type: ignore[arg-type]
        )


@pytest.mark.parametrize(
    "invalid_list_kwargs",
    [
        {"required_skills": "Python"},
        {"required_skills": ["Python", 123]},
        {"preferred_skills": {"skill": "Docker"}},
        {"responsibilities": [None]},
    ],
)
def test_job_analysis_result_rejects_invalid_list_fields(
    invalid_list_kwargs: dict,
) -> None:
    with pytest.raises(ValidationError):
        JobAnalysisResult(
            job_title="Backend Engineer",
            job_summary="Build backend APIs.",
            **invalid_list_kwargs,
        )


def test_job_analysis_result_rejects_unexpected_fields() -> None:
    with pytest.raises(ValidationError):
        JobAnalysisResult(
            job_title="Backend Engineer",
            job_summary="Build backend APIs.",
            salary_range="$150k-$180k",  # type: ignore[call-arg]
        )
