from datetime import datetime
from uuid import UUID

from pydantic import BaseModel, ConfigDict, Field, field_validator, model_validator

from app.schemas.candidate_evaluation import CandidateEvaluation
from app.schemas.candidate_match import CandidateMatchResult
from app.schemas.interview_questions import InterviewQuestionsResult
from app.schemas.recruitment_report import RecruitmentReport
from app.schemas.resume import ResumeData
from app.schemas.scoring import ScoreBreakdown


class CandidateSummaryResponse(BaseModel):
    """Compact API response schema for listing candidates without raw resume text."""

    model_config = ConfigDict(
        from_attributes=True,
    )

    id: UUID = Field(..., description="Unique identifier of the candidate record.")
    job_id: UUID = Field(..., description="Identifier of the associated job posting.")
    full_name: str | None = Field(default=None, description="Candidate full name, if extracted.")
    email: str | None = Field(default=None, description="Candidate email address, if extracted.")
    phone: str | None = Field(default=None, description="Candidate phone number, if extracted.")
    resume_filename: str = Field(..., description="Original uploaded PDF resume filename.")
    score: float | None = Field(
        default=None,
        ge=0.0,
        le=100.0,
        allow_inf_nan=False,
        description="Deterministic overall fit score (0.0–100.0), or None if not scored.",
    )
    score_breakdown: ScoreBreakdown | None = Field(
        default=None,
        description="Deterministic weighted score breakdown, if computed.",
    )
    created_at: datetime = Field(..., description="Timestamp when the candidate was created.")


class CandidateDetailResponse(BaseModel):
    """Complete API response schema for a single candidate record."""

    model_config = ConfigDict(
        from_attributes=True,
    )

    id: UUID = Field(..., description="Unique identifier of the candidate record.")
    job_id: UUID = Field(..., description="Identifier of the associated job posting.")
    full_name: str | None = Field(default=None, description="Candidate full name, if extracted.")
    email: str | None = Field(default=None, description="Candidate email address, if extracted.")
    phone: str | None = Field(default=None, description="Candidate phone number, if extracted.")
    resume_filename: str = Field(..., description="Original uploaded PDF resume filename.")
    resume_text: str | None = Field(
        default=None,
        description="Cleaned text extracted from the uploaded resume PDF.",
    )
    skills: list[str] = Field(
        default_factory=list,
        description="Structured list of candidate skills.",
    )
    experience_years: float | None = Field(
        default=None,
        ge=0.0,
        le=80.0,
        allow_inf_nan=False,
        description="Total years of candidate experience, if extracted.",
    )
    parsed_resume: ResumeData | None = Field(
        default=None,
        description="Complete structured ResumeData produced by Agent 2.",
    )
    candidate_match: CandidateMatchResult | None = Field(
        default=None,
        description="Structured alignment and evidence produced by Agent 3.",
    )
    score: float | None = Field(
        default=None,
        ge=0.0,
        le=100.0,
        allow_inf_nan=False,
        description="Deterministic overall fit score (0.0–100.0), or None if not scored.",
    )
    score_breakdown: ScoreBreakdown | None = Field(
        default=None,
        description="Deterministic weighted score breakdown and audit details.",
    )
    evaluation: CandidateEvaluation | None = Field(
        default=None,
        description="Qualitative evaluation produced by Agent 4.",
    )
    interview_questions: InterviewQuestionsResult | None = Field(
        default=None,
        description="Tailored interview questions produced by Agent 5.",
    )
    recruitment_report: RecruitmentReport | None = Field(
        default=None,
        description="Consolidated human-review report produced by Agent 6.",
    )
    created_at: datetime = Field(..., description="Timestamp when the candidate was created.")
    updated_at: datetime = Field(..., description="Timestamp when the candidate was last updated.")


class BatchEvaluationFailure(BaseModel):
    """Per-file failure detail returned during batch resume evaluation."""

    model_config = ConfigDict(
        extra="forbid",
    )

    filename: str = Field(..., min_length=1, description="Filename of the failed resume upload.")
    error: str = Field(..., min_length=1, description="Clear human-readable error message.")

    @field_validator("filename", "error")
    @classmethod
    def validate_non_blank(cls, value: str) -> str:
        cleaned = value.strip()
        if not cleaned:
            raise ValueError("Field must not be blank.")
        return cleaned


class BatchEvaluationResponse(BaseModel):
    """API response schema summarizing a batch resume evaluation run for a job."""

    model_config = ConfigDict(
        extra="forbid",
    )

    job_id: UUID = Field(..., description="Identifier of the job posting evaluated against.")
    total_resumes: int = Field(..., ge=0, description="Total number of resumes submitted in the batch.")
    successful_count: int = Field(..., ge=0, description="Number of resumes processed successfully.")
    failed_count: int = Field(..., ge=0, description="Number of resumes that failed processing.")
    candidates: list[CandidateSummaryResponse] = Field(
        default_factory=list,
        description="Summary records for successfully evaluated candidates.",
    )
    failures: list[BatchEvaluationFailure] = Field(
        default_factory=list,
        description="Per-file errors for resumes that failed validation or processing.",
    )

    @model_validator(mode="after")
    def validate_counts_consistency(self) -> "BatchEvaluationResponse":
        if self.successful_count != len(self.candidates):
            raise ValueError("successful_count must match the length of candidates.")
        if self.failed_count != len(self.failures):
            raise ValueError("failed_count must match the length of failures.")
        if self.total_resumes != self.successful_count + self.failed_count:
            raise ValueError("total_resumes must equal successful_count + failed_count.")
        return self
