from datetime import datetime, timezone
from types import SimpleNamespace
from uuid import uuid4

import pytest
from pydantic import ValidationError

from app.schemas.candidate_api import (
    BatchEvaluationFailure,
    BatchEvaluationResponse,
    CandidateDetailResponse,
    CandidateSummaryResponse,
)
from app.schemas.candidate_evaluation import CandidateEvaluation
from app.schemas.candidate_match import CandidateMatchResult
from app.schemas.interview_questions import InterviewQuestionsResult
from app.schemas.recruitment_report import RecruitmentReport
from app.schemas.resume import ResumeData
from app.schemas.scoring import ScoreBreakdown


def _build_orm_candidate() -> SimpleNamespace:
    now = datetime.now(timezone.utc)
    return SimpleNamespace(
        id=uuid4(),
        job_id=uuid4(),
        full_name="Jane Doe",
        email="jane.doe@example.com",
        phone="+1-555-0100",
        resume_filename="jane_doe.pdf",
        resume_text="SENSITIVE_RAW_RESUME_TEXT",
        skills=["Python", "FastAPI", "Docker"],
        experience_years=4.0,
        parsed_resume={
            "filename": "jane_doe.pdf",
            "full_name": "Jane Doe",
            "email": "jane.doe@example.com",
            "phone": "+1-555-0100",
            "skills": ["Python", "FastAPI", "Docker"],
            "education": ["B.S. Computer Science"],
            "experience": ["Backend Engineer at Acme"],
            "projects": ["Order Sync"],
            "certifications": [],
            "total_experience_years": 4.0,
            "raw_text": "SENSITIVE_RAW_RESUME_TEXT",
        },
        candidate_match={
            "matching_required_skills": ["Python", "FastAPI"],
            "missing_required_skills": [],
            "matching_preferred_skills": ["Docker"],
            "relevant_experience_summary": "4 years backend experience.",
            "education_match_summary": "Degree matches.",
            "certification_match_summary": "None required.",
            "matching_evidence": ["Backend Engineer at Acme"],
            "gaps": [],
        },
        score=100.0,
        score_breakdown={
            "overall_score": 100.0,
            "status": "scored",
            "active_weight_total": 85.0,
            "evaluated_weight_total": 85.0,
            "scoring_version": "1.0.0",
            "criteria": [
                {
                    "name": "required_skills",
                    "configured_weight": 45.0,
                    "effective_weight": 52.94,
                    "raw_score": 1.0,
                    "weighted_score": 52.94,
                    "applicable": True,
                    "status": "met",
                    "requires_human_review": False,
                    "details": "Matched 2 of 2 required skills.",
                }
            ],
            "missing_data_notes": [],
        },
        evaluation={
            "overall_assessment": "Strong fit for backend role.",
            "strengths": ["Python and FastAPI expertise"],
            "weaknesses": [],
            "experience_assessment": "Exceeds baseline.",
            "technical_assessment": "All required skills met.",
            "education_assessment": "Degree matches.",
            "certification_assessment": "Not required.",
            "recommendation": "Strong Match",
        },
        interview_questions={
            "technical_questions": ["Explain SQLAlchemy session management."],
            "hr_questions": ["Tell me about a production incident."],
            "project_questions": ["How did Order Sync handle retries?"],
        },
        recruitment_report={
            "job_title": "Backend Engineer",
            "candidate_name": "Jane Doe",
            "executive_summary": "Strong match across all criteria.",
            "key_strengths": ["Python and FastAPI expertise"],
            "identified_gaps": [],
            "evaluation_recommendation": "Strong Match",
            "interview_focus_areas": ["Order Sync reliability"],
            "recruiter_notes": ["Verify team scale."],
        },
        created_at=now,
        updated_at=now,
    )


def test_candidate_summary_response_from_orm_hides_raw_text() -> None:
    orm_candidate = _build_orm_candidate()

    summary = CandidateSummaryResponse.model_validate(orm_candidate)
    dumped = summary.model_dump()

    assert summary.id == orm_candidate.id
    assert summary.job_id == orm_candidate.job_id
    assert summary.full_name == "Jane Doe"
    assert summary.resume_filename == "jane_doe.pdf"
    assert summary.score == 100.0
    assert isinstance(summary.score_breakdown, ScoreBreakdown)
    assert "resume_text" not in dumped
    assert "parsed_resume" not in dumped
    assert "SENSITIVE_RAW_RESUME_TEXT" not in summary.model_dump_json()


def test_candidate_detail_response_from_orm_validates_all_nested_models() -> None:
    orm_candidate = _build_orm_candidate()

    detail = CandidateDetailResponse.model_validate(orm_candidate)

    assert detail.id == orm_candidate.id
    assert detail.resume_text == "SENSITIVE_RAW_RESUME_TEXT"
    assert isinstance(detail.parsed_resume, ResumeData)
    assert isinstance(detail.candidate_match, CandidateMatchResult)
    assert isinstance(detail.score_breakdown, ScoreBreakdown)
    assert isinstance(detail.evaluation, CandidateEvaluation)
    assert isinstance(detail.interview_questions, InterviewQuestionsResult)
    assert isinstance(detail.recruitment_report, RecruitmentReport)
    assert detail.recruitment_report.evaluation_recommendation == "Strong Match"


def test_candidate_detail_response_rejects_invalid_nested_evaluation() -> None:
    orm_candidate = _build_orm_candidate()
    orm_candidate.evaluation["recommendation"] = "Auto Hire"

    with pytest.raises(ValidationError):
        CandidateDetailResponse.model_validate(orm_candidate)


def test_batch_evaluation_response_valid_and_count_checks() -> None:
    orm_candidate = _build_orm_candidate()
    summary = CandidateSummaryResponse.model_validate(orm_candidate)
    failure = BatchEvaluationFailure(filename="bad.pdf", error="Invalid PDF signature.")

    batch = BatchEvaluationResponse(
        job_id=orm_candidate.job_id,
        total_resumes=2,
        successful_count=1,
        failed_count=1,
        candidates=[summary],
        failures=[failure],
    )

    assert batch.total_resumes == 2
    assert batch.successful_count == 1
    assert batch.failed_count == 1
    assert batch.failures[0].filename == "bad.pdf"


@pytest.mark.parametrize(
    "bad_kwargs",
    [
        {"total_resumes": 3, "successful_count": 1, "failed_count": 0},
        {"total_resumes": 0, "successful_count": 1, "failed_count": 0},
        {"total_resumes": 1, "successful_count": 0, "failed_count": 1},
        {"total_resumes": 0, "successful_count": 0, "failed_count": 0, "extra": "nope"},
    ],
)
def test_batch_evaluation_response_rejects_inconsistent_counts_and_extras(
    bad_kwargs: dict,
) -> None:
    with pytest.raises(ValidationError):
        BatchEvaluationResponse(job_id=uuid4(), **bad_kwargs)


def test_batch_evaluation_failure_rejects_blank_fields() -> None:
    with pytest.raises(ValidationError):
        BatchEvaluationFailure(filename="   ", error="Some error")
    with pytest.raises(ValidationError):
        BatchEvaluationFailure(filename="cv.pdf", error="   ")
