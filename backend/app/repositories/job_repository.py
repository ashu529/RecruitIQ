
from uuid import UUID

from sqlalchemy import desc, select
from sqlalchemy.orm import Session

from app.models.job import Job


def create_job(
    db: Session,
    *,
    title: str,
    description: str,
    required_skills: list[str] | None = None,
    analysis: dict | None = None,
) -> Job:
    """Create and persist a recruitment job."""

    job = Job(
        title=title,
        description=description,
        required_skills=required_skills or [],
        analysis=analysis,
    )

    try:
        db.add(job)
        db.commit()
        db.refresh(job)
        return job
    except Exception:
        db.rollback()
        raise


def get_job_by_id(db: Session, job_id: UUID) -> Job | None:
    """Retrieve a job by its UUID."""

    statement = select(Job).where(Job.id == job_id)
    return db.scalar(statement)


def list_jobs(
    db: Session,
    *,
    skip: int = 0,
    limit: int = 100,
) -> list[Job]:
    """Return jobs ordered by newest first."""

    statement = (
        select(Job)
        .order_by(desc(Job.created_at))
        .offset(skip)
        .limit(limit)
    )
    return list(db.scalars(statement).all())


def delete_job(db: Session, job: Job) -> None:
    """Delete a job and its associated candidates."""

    try:
        db.delete(job)
        db.commit()
    except Exception:
        db.rollback()
        raise
