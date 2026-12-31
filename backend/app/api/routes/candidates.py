import logging
from collections.abc import Callable
from contextlib import AbstractContextManager
from uuid import UUID

from fastapi import APIRouter, Depends, File, HTTPException, Query, Response, UploadFile, status
from fastapi.concurrency import run_in_threadpool
from sqlalchemy.exc import SQLAlchemyError
from sqlalchemy.orm import Session

from app.core.database import get_db, get_session_factory
from app.crews.recruitment_crew import (
    RecruitmentPipelineError,
    run_candidate_evaluation_pipeline,
)
from app.llm.groq_service import (
    GroqConfigurationError,
    GroqRateLimitError,
    GroqServiceError,
)
from app.repositories.candidate_repository import (
    create_candidate,
    delete_candidate as delete_candidate_record,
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


SessionFactory = Callable[[], AbstractContextManager[Session]]


def _load_job_analysis(
    session_factory: SessionFactory,
    job_id: UUID,
) -> tuple[UUID, JobAnalysisResult]:
    """Load and validate a job's stored analysis inside a short-lived session."""
    with session_factory() as db:
        job = get_job_by_id(db, job_id)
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
        return job.id, JobAnalysisResult.model_validate(job.analysis)


def _persist_evaluated_candidate(
    session_factory: SessionFactory,
    job_id: UUID,
    result: RecruitmentPipelineResult,
) -> CandidateSummaryResponse:
    """Persist all structured outputs from RecruitmentPipelineResult in a fresh session."""
    parsed = result.resume_data
    with session_factory() as db:
        candidate = create_candidate(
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
        return CandidateSummaryResponse.model_validate(candidate)


@router.post(
    "/jobs/{job_id}/candidates",
    response_model=BatchEvaluationResponse,
    status_code=status.HTTP_200_OK,
    summary="Upload and evaluate up to 5 PDF resumes for a job",
)
async def evaluate_job_candidates(
    job_id: UUID,
    response: Response,
    files: list[UploadFile] = File(..., description="1 to 5 PDF resume files."),
    session_factory: SessionFactory = Depends(get_session_factory),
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

    resolved_job_id, job_analysis = await run_in_threadpool(
        _load_job_analysis,
        session_factory,
        job_id,
    )

    candidates: list[CandidateSummaryResponse] = []
    failures: list[BatchEvaluationFailure] = []
    rate_limit_hit = False
    rate_limit_retry_after: int | None = None

    for index, upload in enumerate(files):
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
        except GroqRateLimitError as exc:
            logger.warning(
                "Candidate evaluation rate-limited (%s, retry_after=%s).",
                type(exc).__name__,
                exc.retry_after_seconds,
            )
            rate_limit_hit = True
            rate_limit_retry_after = exc.retry_after_seconds
            failures.append(
                BatchEvaluationFailure(
                    filename=filename,
                    error="Rate limit reached; evaluation stopped. Please retry later.",
                )
            )
            for remaining in files[index + 1 :]:
                remaining_name = (remaining.filename or "").strip() or "unknown.pdf"
                failures.append(
                    BatchEvaluationFailure(
                        filename=remaining_name,
                        error="Skipped due to upstream rate limit. Please retry later.",
                    )
                )
            break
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

        try:
            candidate_summary = await run_in_threadpool(
                _persist_evaluated_candidate,
                session_factory,
                resolved_job_id,
                pipeline_result,
            )
        except SQLAlchemyError as exc:
            logger.error("Candidate persistence database error (%s).", type(exc).__name__)
            failures.append(
                BatchEvaluationFailure(
                    filename=filename,
                    error="Failed to save evaluated candidate.",
                )
            )
            continue
        except Exception as exc:
            logger.error("Unexpected candidate persistence error (%s).", type(exc).__name__)
            failures.append(
                BatchEvaluationFailure(
                    filename=filename,
                    error="Failed to save evaluated candidate.",
                )
            )
            continue

        candidates.append(candidate_summary)

    if rate_limit_hit and not candidates:
        headers = (
            {"Retry-After": str(rate_limit_retry_after)}
            if rate_limit_retry_after is not None
            else None
        )
        raise HTTPException(
            status_code=status.HTTP_429_TOO_MANY_REQUESTS,
            detail="Candidate evaluation rate limit reached. Please retry later.",
            headers=headers,
        )

    if rate_limit_hit and rate_limit_retry_after is not None:
        response.headers["Retry-After"] = str(rate_limit_retry_after)

    return BatchEvaluationResponse(
        job_id=resolved_job_id,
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


@router.delete(
    "/candidates/{candidate_id}",
    status_code=status.HTTP_204_NO_CONTENT,
    summary="Delete a candidate by ID",
)
def remove_candidate(
    candidate_id: UUID,
    db: Session = Depends(get_db),
) -> None:
    """Delete one candidate or return 404 if the candidate does not exist."""
    candidate = get_candidate_by_id(db, candidate_id)
    if candidate is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Candidate not found.",
        )
    delete_candidate_record(db, candidate)
