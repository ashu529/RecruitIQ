import logging
from uuid import UUID

from fastapi import APIRouter, Depends, HTTPException, Query, status
from sqlalchemy.orm import Session

from app.core.database import get_db
from app.crews.recruitment_crew import RecruitmentPipelineError, analyze_job
from app.llm.groq_service import (
    GroqConfigurationError,
    GroqRateLimitError,
    GroqServiceError,
)
from app.repositories.job_repository import create_job, get_job_by_id, list_jobs
from app.schemas.job_api import JobCreateRequest, JobResponse

logger = logging.getLogger(__name__)

router = APIRouter()


@router.post(
    "/jobs",
    response_model=JobResponse,
    status_code=status.HTTP_201_CREATED,
    summary="Create and analyze a job posting",
)
def create_and_analyze_job(
    payload: JobCreateRequest,
    db: Session = Depends(get_db),
) -> JobResponse:
    """Validate a job posting, analyze it once via Agent 1, and persist it."""
    try:
        analysis = analyze_job(
            job_title=payload.title,
            job_description=payload.description,
        )
    except GroqConfigurationError as exc:
        logger.error("Job analysis configuration error (%s).", type(exc).__name__)
        raise HTTPException(
            status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
            detail="Job analysis service is not properly configured.",
        ) from None
    except GroqRateLimitError as exc:
        logger.warning(
            "Job analysis rate-limited (%s, retry_after=%s).",
            type(exc).__name__,
            exc.retry_after_seconds,
        )
        headers = (
            {"Retry-After": str(exc.retry_after_seconds)}
            if exc.retry_after_seconds is not None
            else None
        )
        raise HTTPException(
            status_code=status.HTTP_429_TOO_MANY_REQUESTS,
            detail="Job analysis rate limit reached. Please retry later.",
            headers=headers,
        ) from None
    except GroqServiceError as exc:
        logger.error("Job analysis provider error (%s).", type(exc).__name__)
        raise HTTPException(
            status_code=status.HTTP_502_BAD_GATEWAY,
            detail="Job analysis failed due to an upstream language model error.",
        ) from None
    except RecruitmentPipelineError as exc:
        logger.error("Job analysis pipeline error (%s).", type(exc).__name__)
        raise HTTPException(
            status_code=status.HTTP_502_BAD_GATEWAY,
            detail="Job analysis did not return a valid structured result.",
        ) from None

    job = create_job(
        db,
        title=payload.title,
        description=payload.description,
        required_skills=list(analysis.required_skills),
        analysis=analysis.model_dump(mode="json"),
    )
    return JobResponse.model_validate(job)


@router.get(
    "/jobs",
    response_model=list[JobResponse],
    summary="List job postings",
)
def get_jobs(
    skip: int = Query(default=0, ge=0, description="Number of records to skip."),
    limit: int = Query(
        default=20,
        ge=1,
        le=100,
        description="Maximum number of records to return (1–100).",
    ),
    db: Session = Depends(get_db),
) -> list[JobResponse]:
    """Return persisted job postings ordered by newest first with pagination."""
    jobs = list_jobs(db, skip=skip, limit=limit)
    return [JobResponse.model_validate(job) for job in jobs]


@router.get(
    "/jobs/{job_id}",
    response_model=JobResponse,
    summary="Get a job posting by ID",
)
def get_job(
    job_id: UUID,
    db: Session = Depends(get_db),
) -> JobResponse:
    """Return a single persisted job posting or 404 if not found."""
    job = get_job_by_id(db, job_id)
    if job is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Job not found.",
        )
    return JobResponse.model_validate(job)
