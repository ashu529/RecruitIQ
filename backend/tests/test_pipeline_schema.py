from typing import Any

import pytest
from pydantic import ValidationError

from app.schemas.candidate_evaluation import CandidateEvaluation
from app.schemas.candidate_match import CandidateMatchResult
from app.schemas.interview_questions import InterviewQuestionsResult
from app.schemas.job_analysis import JobAnalysisResult
from app.schemas.pipeline import RecruitmentPipelineResult
from app.schemas.recruitment_report import RecruitmentReport
from app.schemas.resume import ResumeData
from app.schemas.scoring import CriterionScore, ScoreBreakdown


def _build_valid_payload() -> dict[str, Any]:
    return {
        "job_analysis": JobAnalysisResult(
            job_title="Backend Engineer",
            job_summary="Design and build FastAPI backend services.",
            required_skills=["Python", "FastAPI"],
            preferred_skills=["Docker"],
            minimum_experience_years=3.0,
        ),
        "resume_data": ResumeData(
            filename="jane_doe.pdf",
            full_name="Jane Doe",
            skills=["Python", "FastAPI", "Docker"],
            total_experience_years=4.0,
            raw_text="Jane Doe\nPython, FastAPI, Docker\n4 years experience",
        ),
        "candidate_match": CandidateMatchResult(
            matching_required_skills=["Python", "FastAPI"],
            missing_required_skills=[],
            matching_preferred_skills=["Docker"],
            relevant_experience_summary="4 years backend experience meets 3-year requirement.",
            education_match_summary="No education requirements specified.",
            certification_match_summary="No certifications specified.",
        ),
        "score_breakdown": ScoreBreakdown(
            overall_score=100.0,
            status="scored",
            active_weight_total=85.0,
            evaluated_weight_total=85.0,
            scoring_version="1.0.0",
            criteria=[
                CriterionScore(
                    name="required_skills",
                    configured_weight=45.0,
                    effective_weight=52.94,
                    raw_score=1.0,
                    weighted_score=52.94,
                    applicable=True,
                    status="met",
                    details="Matched 2 of 2 required skills.",
                )
            ],
        ),
        "candidate_evaluation": CandidateEvaluation(
            overall_assessment="Strong alignment on core backend skills and experience.",
            strengths=["Python and FastAPI expertise"],
            weaknesses=[],
            experience_assessment="4 years exceeds 3-year baseline.",
            technical_assessment="All required and preferred skills matched.",
            education_assessment="Not required.",
            certification_assessment="Not required.",
            recommendation="Strong Match",
        ),
        "interview_questions": InterviewQuestionsResult(
            technical_questions=["How do you manage SQLAlchemy sessions in FastAPI?"],
            hr_questions=["Tell me about a challenging backend project."],
            project_questions=[],
        ),
        "recruitment_report": RecruitmentReport(
            job_title="Backend Engineer",
            candidate_name="Jane Doe",
            executive_summary="Strong alignment with Python/FastAPI role requirements.",
            key_strengths=["Python and FastAPI expertise"],
            identified_gaps=[],
            evaluation_recommendation="Strong Match",
            interview_focus_areas=["FastAPI architecture and SQLAlchemy pooling"],
            recruiter_notes=["Verify deployment experience during screen."],
        ),
    }


def test_recruitment_pipeline_result_valid_construction() -> None:
    payload = _build_valid_payload()
    result = RecruitmentPipelineResult(**payload)

    assert isinstance(result.job_analysis, JobAnalysisResult)
    assert isinstance(result.resume_data, ResumeData)
    assert isinstance(result.candidate_match, CandidateMatchResult)
    assert isinstance(result.score_breakdown, ScoreBreakdown)
    assert isinstance(result.candidate_evaluation, CandidateEvaluation)
    assert isinstance(result.interview_questions, InterviewQuestionsResult)
    assert isinstance(result.recruitment_report, RecruitmentReport)
    assert result.score_breakdown.overall_score == 100.0
    assert result.score_breakdown.scoring_version == "1.0.0"
    assert result.recruitment_report.evaluation_recommendation == "Strong Match"


def test_recruitment_pipeline_result_validates_nested_dict_inputs() -> None:
    raw_dicts = {
        key: value.model_dump() for key, value in _build_valid_payload().items()
    }

    result = RecruitmentPipelineResult.model_validate(raw_dicts)

    assert result.job_analysis.job_title == "Backend Engineer"
    assert result.resume_data.filename == "jane_doe.pdf"
    assert result.score_breakdown.overall_score == 100.0


def test_recruitment_pipeline_result_rejects_invalid_nested_schema() -> None:
    raw_dicts = {
        key: value.model_dump() for key, value in _build_valid_payload().items()
    }
    raw_dicts["candidate_evaluation"]["recommendation"] = "Auto Hire"

    with pytest.raises(ValidationError):
        RecruitmentPipelineResult.model_validate(raw_dicts)


@pytest.mark.parametrize(
    "missing_field",
    [
        "job_analysis",
        "resume_data",
        "candidate_match",
        "score_breakdown",
        "candidate_evaluation",
        "interview_questions",
        "recruitment_report",
    ],
)
def test_recruitment_pipeline_result_rejects_missing_required_fields(
    missing_field: str,
) -> None:
    payload = _build_valid_payload()
    payload.pop(missing_field)

    with pytest.raises(ValidationError):
        RecruitmentPipelineResult(**payload)


def test_recruitment_pipeline_result_rejects_unexpected_fields() -> None:
    payload = _build_valid_payload()
    payload["hiring_decision"] = "Approve"

    with pytest.raises(ValidationError):
        RecruitmentPipelineResult(**payload)
