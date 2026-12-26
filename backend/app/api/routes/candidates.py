import logging
from uuid import UUID

from fastapi import APIRouter, Depends, File, HTTPException, Query, UploadFile, status
from fastapi.concurrency import run_in_threadpool
from sqlalchemy.orm import Session

from app.core.database import get_db
from app.crews.recruitment_crew import (
    RecruitmentPipelineError,
    run_candidate_evaluation_pipeline,
)
from app.llm.groq_service import GroqConfigurationError, GroqServiceError
from app.repositories.candidate_repository import (
    create_candidate,
    get_candidate_by_id,
    list_candidates_by_job,
)
from app.repositories.job_repository import get_job_by_id
from app.schemas.candidate_api import (
    BatchEvaluationFailure,
    BatchEvaluationResponse,
    CandidateDetailResponse,
    CandidateSummaryResponse,
)
from app.schemas.job_analysis import JobAnalysisResult
from app.schemas.pipeline import RecruitmentPipelineResult
from app.services.pdf_validator import PDFValidationError
from app.services.resume_parser import ResumeParseError
from app.services.resume_processing import MAX_RESUME_BATCH_SIZE, process_resume_upload
from app.services.text_cleaner import TextCleaningError

logger = logging.getLogger(__name__)

router = APIRouter()


def _persist_evaluated_candidate(
    db: Session,
    job_id: UUID,
    result: RecruitmentPipelineResult,
):
    """Persist all structured outputs from RecruitmentPipelineResult into Candidate."""
    parsed = result.resume_data
    return create_candidate(
        db,
        job_id=job_id,
        resume_filename=parsed.filename,
        full_name=parsed.full_name,
        email=str(parsed.email) if parsed.email is not None else None,
        phone=parsed.phone,
        resume_text=parsed.raw_text,
        skills=list(parsed.skills),
        experience_years=parsed.total_experience_years,
        parsed_resume=parsed.model_dump(mode="json"),
        candidate_match=result.candidate_match.model_dump(mode="json"),
        score=result.score_breakdown.overall_score,
        score_breakdown=result.score_breakdown.model_dump(mode="json"),
        evaluation=result.candidate_evaluation.model_dump(mode="json"),
        interview_questions=result.interview_questions.model_dump(mode="json"),
        recruitment_report=result.recruitment_report.model_dump(mode="json"),
    )


@router.post(
    "/jobs/{job_id}/candidates",
    response_model=BatchEvaluationResponse,
    status_code=status.HTTP_200_OK,
    summary="Upload and evaluate up to 5 PDF resumes for a job",
)
async def evaluate_job_candidates(
    job_id: UUID,
    files: list[UploadFile] = File(..., description="1 to 5 PDF resume files."),
    db: Session = Depends(get_db),
) -> BatchEvaluationResponse:
    """Validate, extract, and evaluate up to 5 PDF resumes against a stored job analysis."""
    if not files:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="At least one resume file must be provided.",
        )
    if len(files) > MAX_RESUME_BATCH_SIZE:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail=f"A maximum of {MAX_RESUME_BATCH_SIZE} resumes can be processed per request.",
        )

    job = await run_in_threadpool(get_job_by_id, db, job_id)
    if job is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Job not found.",
        )
    if job.analysis is None:
        raise HTTPException(
            status_code=status.HTTP_422_UNPROCESSABLE_CONTENT,
            detail="Stored job analysis is not available for this job.",
        )

    job_analysis = JobAnalysisResult.model_validate(job.analysis)
    candidates: list[CandidateSummaryResponse] = []
    failures: list[BatchEvaluationFailure] = []

    for upload in files:
        filename = (upload.filename or "").strip() or "unknown.pdf"

        try:
            resume_input = await process_resume_upload(upload)
        except (PDFValidationError, ResumeParseError, TextCleaningError, ValueError) as exc:
            failures.append(BatchEvaluationFailure(filename=filename, error=str(exc)))
            continue

        try:
            pipeline_result = await run_in_threadpool(
                run_candidate_evaluation_pipeline,
                job_analysis=job_analysis,
                resume_filename=resume_input.filename,
                resume_text=resume_input.raw_text,
            )
        except GroqConfigurationError as exc:
            logger.error("Candidate evaluation configuration error (%s).", type(exc).__name__)
            failures.append(
                BatchEvaluationFailure(
                    filename=filename,
                    error="Candidate evaluation service is not properly configured.",
                )
            )
            continue
        except (GroqServiceError, RecruitmentPipelineError) as exc:
            logger.error("Candidate evaluation pipeline error (%s).", type(exc).__name__)
            failures.append(
                BatchEvaluationFailure(
                    filename=filename,
                    error="Candidate evaluation failed due to an upstream processing error.",
                )
            )
            continue
        except Exception as exc:
            logger.error("Unexpected candidate evaluation error (%s).", type(exc).__name__)
            failures.append(
                BatchEvaluationFailure(
                    filename=filename,
                    error="Unexpected error while evaluating resume.",
                )
            )
            continue

        candidate = await run_in_threadpool(
            _persist_evaluated_candidate,
            db,
            job.id,
            pipeline_result,
        )
        candidates.append(CandidateSummaryResponse.model_validate(candidate))

    return BatchEvaluationResponse(
        job_id=job.id,
        total_resumes=len(files),
        successful_count=len(candidates),
        failed_count=len(failures),
        candidates=candidates,
        failures=failures,
    )


@router.get(
    "/jobs/{job_id}/candidates",
    response_model=list[CandidateSummaryResponse],
    summary="List ranked candidates for a job",
)
def get_job_candidates(
    job_id: UUID,
    skip: int = Query(default=0, ge=0, description="Number of records to skip."),
    limit: int = Query(
        default=20,
        ge=1,
        le=100,
        description="Maximum number of records to return (1–100).",
    ),
    db: Session = Depends(get_db),
) -> list[CandidateSummaryResponse]:
    """Return score-ranked candidate summaries for a job or 404 if job not found."""
    job = get_job_by_id(db, job_id)
    if job is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Job not found.",
        )

    candidates = list_candidates_by_job(db, job_id, skip=skip, limit=limit)
    return [CandidateSummaryResponse.model_validate(c) for c in candidates]


@router.get(
    "/candidates/{candidate_id}",
    response_model=CandidateDetailResponse,
    summary="Get full candidate details by ID",
)
def get_candidate(
    candidate_id: UUID,
    db: Session = Depends(get_db),
) -> CandidateDetailResponse:
    """Return complete candidate evaluation details or 404 if not found."""
    candidate = get_candidate_by_id(db, candidate_id)
    if candidate is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Candidate not found.",
        )
    return CandidateDetailResponse.model_validate(candidate)
