
from uuid import UUID

from sqlalchemy import desc, select
from sqlalchemy.orm import Session

from app.models.candidate import Candidate


def create_candidate(
    db: Session,
    *,
    job_id: UUID,
    resume_filename: str,
    full_name: str | None = None,
    email: str | None = None,
    phone: str | None = None,
    resume_text: str | None = None,
    skills: list[str] | None = None,
    experience_years: float | None = None,
    parsed_resume: dict | None = None,
    candidate_match: dict | None = None,
    score: float | None = None,
    score_breakdown: dict | None = None,
    evaluation: dict | None = None,
    interview_questions: dict | list | None = None,
    recruitment_report: dict | None = None,
) -> Candidate:
    """Create and persist an evaluated candidate."""

    candidate = Candidate(
        job_id=job_id,
        resume_filename=resume_filename,
        full_name=full_name,
        email=email,
        phone=phone,
        resume_text=resume_text,
        skills=skills or [],
        experience_years=experience_years,
        parsed_resume=parsed_resume,
        candidate_match=candidate_match,
        score=score,
        score_breakdown=score_breakdown,
        evaluation=evaluation,
        interview_questions=interview_questions,
        recruitment_report=recruitment_report,
    )

    try:
        db.add(candidate)
        db.commit()
        db.refresh(candidate)
        return candidate
    except Exception:
        db.rollback()
        raise


def get_candidate_by_id(
    db: Session,
    candidate_id: UUID,
) -> Candidate | None:
    """Retrieve a candidate by UUID."""

    statement = select(Candidate).where(Candidate.id == candidate_id)
    return db.scalar(statement)


def delete_candidate(db: Session, candidate: Candidate) -> None:
    """Delete and persist removal of a single candidate."""

    try:
        db.delete(candidate)
        db.commit()
    except Exception:
        db.rollback()
        raise


def list_candidates_by_job(
    db: Session,
    job_id: UUID,
    *,
    skip: int = 0,
    limit: int = 100,
) -> list[Candidate]:
    """List candidates for a job, ranked by score."""

    statement = (
        select(Candidate)
        .where(Candidate.job_id == job_id)
        .order_by(
            desc(Candidate.score).nullslast(),
            desc(Candidate.created_at),
        )
        .offset(skip)
        .limit(limit)
    )

    return list(db.scalars(statement).all())
