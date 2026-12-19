from pydantic import BaseModel, ConfigDict, Field

from app.schemas.candidate_evaluation import CandidateEvaluation
from app.schemas.candidate_match import CandidateMatchResult
from app.schemas.interview_questions import InterviewQuestionsResult
from app.schemas.job_analysis import JobAnalysisResult
from app.schemas.recruitment_report import RecruitmentReport
from app.schemas.resume import ResumeData
from app.schemas.scoring import ScoreBreakdown


class RecruitmentPipelineResult(BaseModel):
    """Combined structured output from the staged recruitment analysis pipeline."""

    model_config = ConfigDict(
        extra="forbid",
    )

    job_analysis: JobAnalysisResult = Field(
        ...,
        description="Structured job requirements produced by Agent 1 (Job Analyzer).",
    )
    resume_data: ResumeData = Field(
        ...,
        description="Structured candidate profile produced by Agent 2 (Resume Parser).",
    )
    candidate_match: CandidateMatchResult = Field(
        ...,
        description="Evidence-based skill and qualification alignment produced by Agent 3 (Candidate Matcher).",
    )
    score_breakdown: ScoreBreakdown = Field(
        ...,
        description="Deterministic weighted score and audit breakdown produced by the Python scoring engine.",
    )
    candidate_evaluation: CandidateEvaluation = Field(
        ...,
        description="Qualitative evaluation produced by Agent 4 (Candidate Evaluator).",
    )
    interview_questions: InterviewQuestionsResult = Field(
        ...,
        description="Tailored interview questions produced by Agent 5 (Interview Question Generator).",
    )
    recruitment_report: RecruitmentReport = Field(
        ...,
        description="Consolidated human-review report produced by Agent 6 (Recruitment Report Generator).",
    )
