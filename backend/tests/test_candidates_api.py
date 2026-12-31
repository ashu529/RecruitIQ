from contextlib import contextmanager
from io import BytesIO
from typing import Any
from uuid import uuid4

import pymupdf
import pytest
from fastapi.testclient import TestClient
from sqlalchemy.exc import OperationalError
from sqlalchemy.orm import sessionmaker

from app.api.routes import candidates as candidates_route
from app.core.database import get_db, get_session_factory
from app.crews.recruitment_crew import RecruitmentPipelineError
from app.llm.groq_service import GroqAPIError, GroqConfigurationError, GroqRateLimitError
from app.main import app
from app.repositories.candidate_repository import create_candidate
from app.repositories.job_repository import create_job
from app.schemas.candidate_evaluation import CandidateEvaluation
from app.schemas.candidate_match import CandidateMatchResult
from app.schemas.interview_questions import InterviewQuestionsResult
from app.schemas.job_analysis import JobAnalysisResult
from app.schemas.pipeline import RecruitmentPipelineResult
from app.schemas.recruitment_report import RecruitmentReport
from app.schemas.resume import ResumeData
from app.services.scoring_engine import calculate_candidate_score


def _build_pdf_bytes(text: str = "Jane Doe\nPython, FastAPI, PostgreSQL") -> bytes:
    doc = pymupdf.open()
    try:
        page = doc.new_page()
        if text:
            page.insert_text((72, 72), text)
        return doc.tobytes()
    finally:
        doc.close()


def _sample_job_analysis() -> JobAnalysisResult:
    return JobAnalysisResult(
        job_title="Backend Engineer",
        job_summary="Build FastAPI services.",
        required_skills=["Python", "FastAPI"],
        preferred_skills=["Docker"],
        minimum_experience_years=3.0,
    )


def _sample_pipeline_result(
    job_analysis: JobAnalysisResult,
    filename: str,
    raw_text: str,
    *,
    full_name: str = "Jane Doe",
    skills: list[str] | None = None,
    experience_years: float = 4.0,
) -> RecruitmentPipelineResult:
    resume_data = ResumeData(
        filename=filename,
        full_name=full_name,
        email="jane@example.com",
        phone="+1-555-0100",
        skills=skills if skills is not None else ["Python", "FastAPI", "Docker"],
        total_experience_years=experience_years,
        raw_text=raw_text,
    )
    match = CandidateMatchResult(
        matching_required_skills=resume_data.skills,
        missing_required_skills=[],
        matching_preferred_skills=["Docker"] if "Docker" in resume_data.skills else [],
        relevant_experience_summary="Relevant backend experience.",
        education_match_summary="No education required.",
        certification_match_summary="No certifications required.",
    )
    score_breakdown = calculate_candidate_score(job_analysis, resume_data, match)
    return RecruitmentPipelineResult(
        job_analysis=job_analysis,
        resume_data=resume_data,
        candidate_match=match,
        score_breakdown=score_breakdown,
        candidate_evaluation=CandidateEvaluation(
            overall_assessment="Strong alignment.",
            strengths=["Python and FastAPI"],
            weaknesses=[],
            experience_assessment="Meets baseline.",
            technical_assessment="Strong.",
            education_assessment="Not required.",
            certification_assessment="Not required.",
            recommendation="Strong Match",
        ),
        interview_questions=InterviewQuestionsResult(
            technical_questions=["Explain FastAPI dependency injection."],
        ),
        recruitment_report=RecruitmentReport(
            job_title=job_analysis.job_title,
            candidate_name=full_name,
            executive_summary="Strong backend candidate.",
            key_strengths=["Python and FastAPI"],
            identified_gaps=[],
            evaluation_recommendation="Strong Match",
            interview_focus_areas=["FastAPI architecture"],
        ),
    )


@pytest.fixture
def client(db_session):
    TestingSessionLocal = sessionmaker(
        bind=db_session.get_bind(),
        autocommit=False,
        autoflush=False,
        expire_on_commit=False,
    )

    def _override_get_db():
        yield db_session

    @contextmanager
    def _test_session_scope():
        session = TestingSessionLocal()
        try:
            yield session
        finally:
            session.close()

    app.dependency_overrides[get_db] = _override_get_db
    app.dependency_overrides[get_session_factory] = lambda: _test_session_scope
    try:
        with TestClient(app) as test_client:
            yield test_client
    finally:
        app.dependency_overrides.clear()


def _create_persisted_job(db_session):
    analysis = _sample_job_analysis()
    return create_job(
        db_session,
        title=analysis.job_title,
        description="3+ years Python, FastAPI. Docker nice to have.",
        required_skills=analysis.required_skills,
        analysis=analysis.model_dump(mode="json"),
    )


def test_delete_candidate_preserves_job_and_sibling(client: TestClient, db_session) -> None:
    job = _create_persisted_job(db_session)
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

    response = client.delete(f"/candidates/{candidate.id}")

    assert response.status_code == 204
    assert response.content == b""
    assert client.get(f"/jobs/{job.id}").status_code == 200
    assert client.get(f"/candidates/{candidate.id}").status_code == 404
    remaining_candidates = client.get(f"/jobs/{job.id}/candidates").json()
    assert [item["id"] for item in remaining_candidates] == [str(sibling.id)]


def test_delete_nonexistent_candidate_returns_404(client: TestClient) -> None:
    response = client.delete(f"/candidates/{uuid4()}")

    assert response.status_code == 404
    assert response.json()["detail"] == "Candidate not found."


def test_upload_candidates_evaluates_using_stored_job_analysis_and_ranks(
    client: TestClient,
    db_session,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    job = _create_persisted_job(db_session)
    seen_job_analyses: list[JobAnalysisResult] = []

    def fake_pipeline(
        *,
        job_analysis: JobAnalysisResult,
        resume_filename: str,
        resume_text: str,
        **kwargs: Any,
    ) -> RecruitmentPipelineResult:
        seen_job_analyses.append(job_analysis)
        if "low" in resume_filename:
            return _sample_pipeline_result(
                job_analysis,
                resume_filename,
                resume_text,
                full_name="Low Scorer",
                skills=["Python"],
                experience_years=1.0,
            )
        return _sample_pipeline_result(
            job_analysis,
            resume_filename,
            resume_text,
            full_name="High Scorer",
        )

    monkeypatch.setattr(candidates_route, "run_candidate_evaluation_pipeline", fake_pipeline)

    files = [
        ("files", ("low_cv.pdf", BytesIO(_build_pdf_bytes("Low Scorer Python")), "application/pdf")),
        ("files", ("high_cv.pdf", BytesIO(_build_pdf_bytes("High Scorer Python FastAPI")), "application/pdf")),
    ]
    res = client.post(f"/jobs/{job.id}/candidates", files=files)

    assert res.status_code == 200
    body = res.json()
    assert body["job_id"] == str(job.id)
    assert body["total_resumes"] == 2
    assert body["successful_count"] == 2
    assert body["failed_count"] == 0
    assert body["failures"] == []
    assert len(seen_job_analyses) == 2
    assert all(ja.model_dump() == job.analysis for ja in seen_job_analyses)

    # Summary hides raw text.
    assert "resume_text" not in body["candidates"][0]

    # GET /jobs/{job_id}/candidates returns ranked by score descending.
    list_res = client.get(f"/jobs/{job.id}/candidates?skip=0&limit=10")
    assert list_res.status_code == 200
    ranked = list_res.json()
    assert len(ranked) == 2
    assert ranked[0]["full_name"] == "High Scorer"
    assert ranked[1]["full_name"] == "Low Scorer"
    assert ranked[0]["score"] > ranked[1]["score"]

    # GET /candidates/{candidate_id} returns complete detail.
    detail_res = client.get(f"/candidates/{ranked[0]['id']}")
    assert detail_res.status_code == 200
    detail = detail_res.json()
    assert detail["full_name"] == "High Scorer"
    assert detail["parsed_resume"]["filename"] == "high_cv.pdf"
    assert detail["candidate_match"] is not None
    assert detail["evaluation"]["recommendation"] == "Strong Match"
    assert detail["interview_questions"]["technical_questions"]
    assert detail["recruitment_report"]["candidate_name"] == "High Scorer"


def test_upload_candidates_handles_partial_batch_failures_and_hides_secrets(
    client: TestClient,
    db_session,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    job = _create_persisted_job(db_session)

    def fake_pipeline(
        *,
        job_analysis: JobAnalysisResult,
        resume_filename: str,
        resume_text: str,
        **kwargs: Any,
    ) -> RecruitmentPipelineResult:
        if "groq_err" in resume_filename:
            raise GroqAPIError("Failed with gsk_secret_should_not_leak")
        if "cfg_err" in resume_filename:
            raise GroqConfigurationError("Missing gsk_cfg_secret")
        if "pipe_err" in resume_filename:
            raise RecruitmentPipelineError("Invalid output")
        return _sample_pipeline_result(job_analysis, resume_filename, resume_text)

    monkeypatch.setattr(candidates_route, "run_candidate_evaluation_pipeline", fake_pipeline)

    files = [
        ("files", ("good.pdf", BytesIO(_build_pdf_bytes("Valid Resume")), "application/pdf")),
        ("files", ("bad_ext.txt", BytesIO(b"plain text"), "text/plain")),
        ("files", ("scanned.pdf", BytesIO(_build_pdf_bytes("")), "application/pdf")),
        ("files", ("groq_err.pdf", BytesIO(_build_pdf_bytes("Candidate A")), "application/pdf")),
        ("files", ("cfg_err.pdf", BytesIO(_build_pdf_bytes("Candidate B")), "application/pdf")),
    ]
    res = client.post(f"/jobs/{job.id}/candidates", files=files)

    assert res.status_code == 200
    body = res.json()
    assert body["total_resumes"] == 5
    assert body["successful_count"] == 1
    assert body["failed_count"] == 4
    assert len(body["candidates"]) == 1
    assert body["candidates"][0]["resume_filename"] == "good.pdf"
    assert [f["filename"] for f in body["failures"]] == [
        "bad_ext.txt",
        "scanned.pdf",
        "groq_err.pdf",
        "cfg_err.pdf",
    ]
    assert "gsk_secret_should_not_leak" not in res.text
    assert "gsk_cfg_secret" not in res.text
    assert all("groq" not in failure["error"].lower() for failure in body["failures"])


def test_upload_candidates_rejects_more_than_5_resumes(
    client: TestClient,
    db_session,
) -> None:
    job = _create_persisted_job(db_session)
    pdf = _build_pdf_bytes("Candidate")
    files = [
        ("files", (f"cv_{i}.pdf", BytesIO(pdf), "application/pdf"))
        for i in range(6)
    ]

    res = client.post(f"/jobs/{job.id}/candidates", files=files)
    assert res.status_code == 400
    assert "5" in res.json()["detail"]


def test_candidate_endpoints_return_404_for_missing_job_or_candidate(
    client: TestClient,
) -> None:
    missing_id = uuid4()
    pdf = _build_pdf_bytes("Candidate")

    assert (
        client.post(
            f"/jobs/{missing_id}/candidates",
            files=[("files", ("cv.pdf", BytesIO(pdf), "application/pdf"))],
        ).status_code
        == 404
    )
    assert client.get(f"/jobs/{missing_id}/candidates").status_code == 404
    assert client.get(f"/candidates/{missing_id}").status_code == 404


def test_upload_candidates_closes_db_session_before_crewai_and_uses_fresh_sessions(
    client: TestClient,
    db_session,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    job = _create_persisted_job(db_session)
    TestingSessionLocal = sessionmaker(
        bind=db_session.get_bind(),
        autocommit=False,
        autoflush=False,
        expire_on_commit=False,
    )

    session_events: list[tuple[str, int]] = []
    active_sessions: set[int] = set()
    active_counts_during_pipeline: list[int] = []

    @contextmanager
    def _spy_session_scope():
        session = TestingSessionLocal()
        sid = id(session)
        active_sessions.add(sid)
        session_events.append(("open", sid))
        try:
            yield session
        finally:
            session.close()
            active_sessions.discard(sid)
            session_events.append(("close", sid))

    app.dependency_overrides[get_session_factory] = lambda: _spy_session_scope

    def fake_pipeline(
        *,
        job_analysis: JobAnalysisResult,
        resume_filename: str,
        resume_text: str,
        **kwargs: Any,
    ) -> RecruitmentPipelineResult:
        active_counts_during_pipeline.append(len(active_sessions))
        return _sample_pipeline_result(job_analysis, resume_filename, resume_text)

    monkeypatch.setattr(candidates_route, "run_candidate_evaluation_pipeline", fake_pipeline)

    files = [
        ("files", ("first.pdf", BytesIO(_build_pdf_bytes("First Candidate")), "application/pdf")),
        ("files", ("second.pdf", BytesIO(_build_pdf_bytes("Second Candidate")), "application/pdf")),
    ]
    res = client.post(f"/jobs/{job.id}/candidates", files=files)

    assert res.status_code == 200
    assert res.json()["successful_count"] == 2
    assert active_counts_during_pipeline == [0, 0]
    assert len(active_sessions) == 0

    opened_ids = [sid for event, sid in session_events if event == "open"]
    closed_ids = [sid for event, sid in session_events if event == "close"]
    assert len(opened_ids) == 3  # 1 job read + 2 candidate writes
    assert len(set(opened_ids)) == 3
    assert opened_ids == closed_ids


def test_upload_candidates_handles_db_failure_per_file_without_leaking_secrets_or_pii(
    client: TestClient,
    db_session,
    monkeypatch: pytest.MonkeyPatch,
    caplog: pytest.LogCaptureFixture,
) -> None:
    job = _create_persisted_job(db_session)

    def fake_pipeline(
        *,
        job_analysis: JobAnalysisResult,
        resume_filename: str,
        resume_text: str,
        **kwargs: Any,
    ) -> RecruitmentPipelineResult:
        return _sample_pipeline_result(
            job_analysis,
            resume_filename,
            resume_text,
            full_name=f"Person {resume_filename}",
        )

    monkeypatch.setattr(candidates_route, "run_candidate_evaluation_pipeline", fake_pipeline)

    real_create_candidate = candidates_route.create_candidate
    secret_dsn = "postgresql+psycopg://neondb_owner:super_secret_pw@ep-host/neondb"
    pii_marker = "sensitive.candidate@private-domain.com"

    def flaky_create_candidate(db, **kwargs: Any):
        if kwargs.get("resume_filename") == "fail_db.pdf":
            raise OperationalError(
                "INSERT INTO candidates ...",
                {"email": pii_marker},
                RuntimeError(f"Connection lost to {secret_dsn}"),
            )
        return real_create_candidate(db, **kwargs)

    monkeypatch.setattr(candidates_route, "create_candidate", flaky_create_candidate)

    files = [
        ("files", ("fail_db.pdf", BytesIO(_build_pdf_bytes("Fail Candidate")), "application/pdf")),
        ("files", ("succeed_db.pdf", BytesIO(_build_pdf_bytes("Good Candidate")), "application/pdf")),
    ]

    with caplog.at_level("ERROR"):
        res = client.post(f"/jobs/{job.id}/candidates", files=files)

    assert res.status_code == 200
    body = res.json()
    assert body["total_resumes"] == 2
    assert body["successful_count"] == 1
    assert body["failed_count"] == 1
    assert body["candidates"][0]["resume_filename"] == "succeed_db.pdf"
    assert body["failures"] == [
        {
            "filename": "fail_db.pdf",
            "error": "Failed to save evaluated candidate.",
        }
    ]
    assert secret_dsn not in res.text
    assert pii_marker not in res.text
    assert secret_dsn not in caplog.text
    assert pii_marker not in caplog.text


def test_upload_candidates_stops_batch_on_rate_limit_and_preserves_partial_success(
    client: TestClient,
    db_session,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    job = _create_persisted_job(db_session)
    evaluated_filenames: list[str] = []

    def fake_pipeline(
        *,
        job_analysis: JobAnalysisResult,
        resume_filename: str,
        resume_text: str,
        **kwargs: Any,
    ) -> RecruitmentPipelineResult:
        evaluated_filenames.append(resume_filename)
        if resume_filename == "second_rate_limited.pdf":
            raise GroqRateLimitError(retry_after_seconds=654)
        return _sample_pipeline_result(job_analysis, resume_filename, resume_text)

    monkeypatch.setattr(candidates_route, "run_candidate_evaluation_pipeline", fake_pipeline)

    files = [
        ("files", ("first_ok.pdf", BytesIO(_build_pdf_bytes("First Candidate")), "application/pdf")),
        ("files", ("second_rate_limited.pdf", BytesIO(_build_pdf_bytes("Second Candidate")), "application/pdf")),
        ("files", ("third_skipped.pdf", BytesIO(_build_pdf_bytes("Third Candidate")), "application/pdf")),
    ]
    res = client.post(f"/jobs/{job.id}/candidates", files=files)

    assert res.status_code == 200
    assert res.headers.get("retry-after") == "654"
    body = res.json()
    assert body["total_resumes"] == 3
    assert body["successful_count"] == 1
    assert body["failed_count"] == 2
    assert evaluated_filenames == ["first_ok.pdf", "second_rate_limited.pdf"]
    assert [c["resume_filename"] for c in body["candidates"]] == ["first_ok.pdf"]
    assert body["failures"][0]["filename"] == "second_rate_limited.pdf"
    assert body["failures"][1]["filename"] == "third_skipped.pdf"
    assert "rate limit" in body["failures"][0]["error"].lower()
    assert "rate limit" in body["failures"][1]["error"].lower()


def test_upload_candidates_returns_429_when_rate_limited_with_zero_successes(
    client: TestClient,
    db_session,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    job = _create_persisted_job(db_session)
    evaluated_filenames: list[str] = []

    def fake_pipeline(
        *,
        job_analysis: JobAnalysisResult,
        resume_filename: str,
        resume_text: str,
        **kwargs: Any,
    ) -> RecruitmentPipelineResult:
        evaluated_filenames.append(resume_filename)
        raise GroqRateLimitError(retry_after_seconds=120)

    monkeypatch.setattr(candidates_route, "run_candidate_evaluation_pipeline", fake_pipeline)

    files = [
        ("files", ("first.pdf", BytesIO(_build_pdf_bytes("First Candidate")), "application/pdf")),
        ("files", ("second.pdf", BytesIO(_build_pdf_bytes("Second Candidate")), "application/pdf")),
    ]
    res = client.post(f"/jobs/{job.id}/candidates", files=files)

    assert res.status_code == 429
    assert res.headers.get("retry-after") == "120"
    assert evaluated_filenames == ["first.pdf"]
    assert "rate limit" in res.json()["detail"].lower()


def test_configure_logging_clamps_third_party_loggers_in_debug_mode() -> None:
    import logging

    from app.main import configure_logging

    configure_logging(True)
    for name in ("LiteLLM", "LiteLLM Router", "LiteLLM Proxy", "litellm", "httpx", "httpcore"):
        assert logging.getLogger(name).level == logging.WARNING
