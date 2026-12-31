
from app.repositories.job_repository import (
    create_job,
    get_job_by_id,
    list_jobs,
    delete_job,
)


def test_create_and_get_job(db_session):
    job = create_job(
        db_session,
        title="Python Developer",
        description="Backend developer with Python experience.",
        required_skills=["Python", "FastAPI"],
    )

    assert job.id is not None
    assert job.title == "Python Developer"

    retrieved = get_job_by_id(db_session, job.id)

    assert retrieved is not None
    assert retrieved.id == job.id
    assert retrieved.required_skills == ["Python", "FastAPI"]


def test_list_jobs(db_session):
    create_job(
        db_session,
        title="Backend Developer",
        description="Backend role",
    )
    create_job(
        db_session,
        title="Frontend Developer",
        description="Frontend role",
    )

    jobs = list_jobs(db_session)

    assert len(jobs) == 2


def test_delete_job(db_session):
    job = create_job(
        db_session,
        title="DevOps Engineer",
        description="DevOps role",
    )

    job_id = job.id

    delete_job(db_session, job)

    assert get_job_by_id(db_session, job_id) is None


from app.repositories.candidate_repository import (
    create_candidate,
    delete_candidate,
    get_candidate_by_id,
    list_candidates_by_job,
)


def test_create_and_get_candidate(db_session):
    job = create_job(
        db_session,
        title="Python Developer",
        description="Backend developer role",
    )

    candidate = create_candidate(
        db_session,
        job_id=job.id,
        resume_filename="candidate.pdf",
        full_name="Test Candidate",
        email="candidate@example.com",
        skills=["Python", "FastAPI"],
        score=85.0,
        parsed_resume={"skills": ["Python", "FastAPI"]},
        candidate_match={"matching_required_skills": ["Python"]},
        recruitment_report={"executive_summary": "Good match"},
    )

    assert candidate.id is not None
    assert candidate.job_id == job.id

    retrieved = get_candidate_by_id(db_session, candidate.id)

    assert retrieved is not None
    assert retrieved.full_name == "Test Candidate"
    assert retrieved.score == 85.0
    assert retrieved.parsed_resume["skills"] == ["Python", "FastAPI"]


def test_list_candidates_by_job_ranked_by_score(db_session):
    job = create_job(
        db_session,
        title="Backend Developer",
        description="Backend role",
    )

    create_candidate(
        db_session,
        job_id=job.id,
        resume_filename="low.pdf",
        full_name="Low Scorer",
        score=60.0,
    )

    create_candidate(
        db_session,
        job_id=job.id,
        resume_filename="high.pdf",
        full_name="High Scorer",
        score=90.0,
    )

    candidates = list_candidates_by_job(db_session, job.id)

    assert len(candidates) == 2
    assert candidates[0].score == 90.0
    assert candidates[1].score == 60.0


def test_list_candidates_only_for_requested_job(db_session):
    job_one = create_job(
        db_session,
        title="Python Developer",
        description="Python role",
    )

    job_two = create_job(
        db_session,
        title="Java Developer",
        description="Java role",
    )

    create_candidate(
        db_session,
        job_id=job_one.id,
        resume_filename="python.pdf",
        full_name="Python Candidate",
        score=80.0,
    )

    create_candidate(
        db_session,
        job_id=job_two.id,
        resume_filename="java.pdf",
        full_name="Java Candidate",
        score=90.0,
    )

    candidates = list_candidates_by_job(db_session, job_one.id)

    assert len(candidates) == 1
    assert candidates[0].full_name == "Python Candidate"


def test_candidates_with_missing_scores_appear_last(db_session):
    job = create_job(
        db_session,
        title="Security Analyst",
        description="SOC Analyst role",
    )

    create_candidate(
        db_session,
        job_id=job.id,
        resume_filename="missing.pdf",
        full_name="Missing Score",
        score=None,
    )

    create_candidate(
        db_session,
        job_id=job.id,
        resume_filename="scored.pdf",
        full_name="Scored Candidate",
        score=75.0,
    )

    candidates = list_candidates_by_job(db_session, job.id)

    assert candidates[0].full_name == "Scored Candidate"
    assert candidates[1].full_name == "Missing Score"


def test_delete_candidate_preserves_job_and_sibling_candidates(db_session):
    job = create_job(
        db_session,
        title="Backend Developer",
        description="Backend role",
    )
    candidate = create_candidate(
        db_session,
        job_id=job.id,
        resume_filename="candidate.pdf",
        full_name="Candidate to Delete",
    )
    sibling = create_candidate(
        db_session,
        job_id=job.id,
        resume_filename="sibling.pdf",
        full_name="Sibling Candidate",
    )

    candidate_id = candidate.id
    job_id = job.id

    delete_candidate(db_session, candidate)

    assert get_candidate_by_id(db_session, candidate_id) is None
    assert get_job_by_id(db_session, job_id) is not None
    remaining_candidates = list_candidates_by_job(db_session, job_id)
    assert len(remaining_candidates) == 1
    assert remaining_candidates[0].id == sibling.id


def test_deleting_job_cascades_to_candidates(db_session):
    job = create_job(
        db_session,
        title="Backend Developer",
        description="Backend role",
    )

    candidate = create_candidate(
        db_session,
        job_id=job.id,
        resume_filename="candidate.pdf",
        full_name="Test Candidate",
    )

    candidate_id = candidate.id

    delete_job(db_session, job)

    assert get_candidate_by_id(db_session, candidate_id) is None
