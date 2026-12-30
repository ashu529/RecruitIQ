import json
from contextlib import contextmanager
from io import BytesIO
from typing import Any

import pymupdf
import pytest
from fastapi.testclient import TestClient
from sqlalchemy.orm import sessionmaker

from app.core.config import settings
from app.core.database import get_db, get_session_factory
from app.llm import crew_llm
from app.main import app
from app.repositories.job_repository import create_job


def _build_pdf_bytes(text: str) -> bytes:
    """Create a real in-memory single-page PDF document."""
    doc = pymupdf.open()
    try:
        page = doc.new_page()
        page.insert_text((72, 72), text)
        return doc.tobytes()
    finally:
        doc.close()


@pytest.fixture
def client(db_session):
    """Provide a FastAPI TestClient wired to the isolated in-memory SQLite session."""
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


def test_app_smoke_endpoints_openapi_and_cors(client: TestClient) -> None:
    root_res = client.get("/")
    assert root_res.status_code == 200
    root_body = root_res.json()
    assert root_body["name"] == settings.APP_NAME
    assert root_body["version"] == settings.APP_VERSION
    assert root_body["status"] == "running"
    assert root_body["docs_url"] == "/docs"

    health_res = client.get("/health")
    assert health_res.status_code == 200
    assert health_res.json() == {
        "status": "ok",
        "app_name": settings.APP_NAME,
        "version": settings.APP_VERSION,
    }

    openapi_res = client.get("/openapi.json")
    assert openapi_res.status_code == 200
    paths = openapi_res.json()["paths"]
    for expected_path in (
        "/",
        "/health",
        "/jobs",
        "/jobs/{job_id}",
        "/jobs/{job_id}/candidates",
        "/candidates/{candidate_id}",
    ):
        assert expected_path in paths

    origin = settings.CORS_ORIGINS[0] if settings.CORS_ORIGINS else "http://localhost:5173"
    cors_res = client.options(
        "/jobs",
        headers={
            "Origin": origin,
            "Access-Control-Request-Method": "POST",
        },
    )
    assert cors_res.status_code == 200
    assert cors_res.headers.get("access-control-allow-origin") == origin


def test_complete_http_recruitment_flow_end_to_end(
    client: TestClient,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    alice_raw_marker = "ALICE_UNIQUE_RAW_RESUME_MARKER"
    bob_raw_marker = "BOB_UNIQUE_RAW_RESUME_MARKER"
    groq_calls: list[str] = []

    def fake_generate_groq_completion(*, messages: list[dict[str, Any]], **kwargs: Any) -> str:
        prompt_text = "\n".join(str(m.get("content", "")) for m in messages)
        is_alice = "Alice Strong" in prompt_text or alice_raw_marker in prompt_text

        if "Analyze the supplied job posting" in prompt_text:
            groq_calls.append("job_analyzer")
            return json.dumps(
                {
                    "job_title": "Backend Engineer",
                    "job_summary": "Build FastAPI and PostgreSQL services.",
                    "responsibilities": ["Design REST APIs"],
                    "required_skills": ["Python", "FastAPI", "PostgreSQL"],
                    "preferred_skills": ["Docker"],
                    "minimum_experience_years": 3.0,
                    "education_requirements": [],
                    "certifications": [],
                    "seniority_level": "Mid-level",
                    "employment_type": "Full-time",
                }
            )

        if "<<<RESUME_TEXT_START>>>" in prompt_text:
            groq_calls.append("resume_parser")
            if is_alice:
                return json.dumps(
                    {
                        "filename": "alice_strong.pdf",
                        "full_name": "Alice Strong",
                        "email": "alice@example.com",
                        "phone": "+1-555-0101",
                        "skills": ["Python", "FastAPI", "PostgreSQL", "Docker"],
                        "education": ["B.S. Computer Science"],
                        "experience": ["Backend Engineer at Acme (4 years)"],
                        "projects": ["Order Sync API"],
                        "certifications": [],
                        "total_experience_years": 4.0,
                        "raw_text": (
                            f"{alice_raw_marker}\n"
                            "Alice Strong\n"
                            "Python, FastAPI, PostgreSQL, Docker\n"
                            "4 years backend experience"
                        ),
                    }
                )
            return json.dumps(
                {
                    "filename": "bob_partial.pdf",
                    "full_name": "Bob Partial",
                    "email": "bob@example.com",
                    "phone": "+1-555-0102",
                    "skills": ["Python"],
                    "education": [],
                    "experience": ["Junior Developer at Beta (1 year)"],
                    "projects": [],
                    "certifications": [],
                    "total_experience_years": 1.0,
                    "raw_text": (
                        f"{bob_raw_marker}\n"
                        "Bob Partial\n"
                        "Python\n"
                        "1 year experience"
                    ),
                }
            )

        if "Matching instructions:" in prompt_text:
            groq_calls.append("candidate_matcher")
            if is_alice:
                return json.dumps(
                    {
                        "matching_required_skills": ["Python", "FastAPI", "PostgreSQL"],
                        "missing_required_skills": [],
                        "matching_preferred_skills": ["Docker"],
                        "relevant_experience_summary": "4 years exceeds 3-year requirement.",
                        "education_match_summary": "No education required.",
                        "certification_match_summary": "No certifications required.",
                        "matching_evidence": ["Backend Engineer at Acme (4 years)"],
                        "gaps": [],
                    }
                )
            return json.dumps(
                {
                    "matching_required_skills": ["Python"],
                    "missing_required_skills": ["FastAPI", "PostgreSQL"],
                    "matching_preferred_skills": [],
                    "relevant_experience_summary": "1 year below 3-year requirement.",
                    "education_match_summary": "No education required.",
                    "certification_match_summary": "No certifications required.",
                    "matching_evidence": ["Junior Developer at Beta (1 year)"],
                    "gaps": ["Missing FastAPI, PostgreSQL, and 2 years experience"],
                }
            )

        if "Evaluation instructions:" in prompt_text:
            groq_calls.append("candidate_evaluator")
            if is_alice:
                return json.dumps(
                    {
                        "overall_assessment": "Strong alignment across all required criteria.",
                        "strengths": ["Python, FastAPI, PostgreSQL, Docker"],
                        "weaknesses": [],
                        "experience_assessment": "4 years exceeds baseline.",
                        "technical_assessment": "All required and preferred skills matched.",
                        "education_assessment": "Not required.",
                        "certification_assessment": "Not required.",
                        "recommendation": "Strong Match",
                    }
                )
            return json.dumps(
                {
                    "overall_assessment": "Partial alignment with key skill and tenure gaps.",
                    "strengths": ["Python fundamentals"],
                    "weaknesses": ["Missing FastAPI and PostgreSQL"],
                    "experience_assessment": "1 year is below 3-year requirement.",
                    "technical_assessment": "1 of 3 required skills matched.",
                    "education_assessment": "Not required.",
                    "certification_assessment": "Not required.",
                    "recommendation": "Weak Match",
                }
            )

        if "Question generation instructions:" in prompt_text:
            groq_calls.append("interview_question_generator")
            if is_alice:
                return json.dumps(
                    {
                        "technical_questions": ["How do you tune PostgreSQL pools in FastAPI?"],
                        "hr_questions": ["Tell me about leading backend work at Acme."],
                        "project_questions": ["How did you design Order Sync API?"],
                    }
                )
            return json.dumps(
                {
                    "technical_questions": ["How would you structure a FastAPI service?"],
                    "hr_questions": ["What backend areas are you looking to grow next?"],
                    "project_questions": [],
                }
            )

        if "Reporting instructions:" in prompt_text:
            groq_calls.append("recruitment_report_generator")
            if is_alice:
                return json.dumps(
                    {
                        "job_title": "Backend Engineer",
                        "candidate_name": "Alice Strong",
                        "executive_summary": "Strong match for Backend Engineer.",
                        "key_strengths": ["Python, FastAPI, PostgreSQL, Docker"],
                        "identified_gaps": [],
                        "evaluation_recommendation": "Strong Match",
                        "interview_focus_areas": ["Order Sync API architecture"],
                        "recruiter_notes": ["Verify production deployment ownership."],
                    }
                )
            return json.dumps(
                {
                    "job_title": "Backend Engineer",
                    "candidate_name": "Bob Partial",
                    "executive_summary": "Early-career Python candidate with FastAPI/PostgreSQL gaps.",
                    "key_strengths": ["Python fundamentals"],
                    "identified_gaps": ["Missing FastAPI and PostgreSQL"],
                    "evaluation_recommendation": "Weak Match",
                    "interview_focus_areas": ["FastAPI and relational database readiness"],
                    "recruiter_notes": ["Assess ramp-up timeline."],
                }
            )

        raise AssertionError(f"Unexpected prompt routed to Groq mock: {prompt_text[:120]}")

    monkeypatch.setattr(crew_llm, "generate_groq_completion", fake_generate_groq_completion)

    # 1. Create and analyze job via POST /jobs
    job_res = client.post(
        "/jobs",
        json={
            "title": "Backend Engineer",
            "description": "3+ years Python, FastAPI, PostgreSQL. Docker preferred.",
        },
    )
    assert job_res.status_code == 201
    job_body = job_res.json()
    job_id = job_body["id"]
    assert job_body["required_skills"] == ["Python", "FastAPI", "PostgreSQL"]
    assert job_body["analysis"]["preferred_skills"] == ["Docker"]

    # 2. Upload and evaluate two valid PDF resumes via POST /jobs/{job_id}/candidates
    bob_pdf = _build_pdf_bytes(
        f"{bob_raw_marker}\nBob Partial\nPython\n1 year experience"
    )
    alice_pdf = _build_pdf_bytes(
        f"{alice_raw_marker}\nAlice Strong\nPython, FastAPI, PostgreSQL, Docker\n4 years backend experience"
    )
    batch_res = client.post(
        f"/jobs/{job_id}/candidates",
        files=[
            ("files", ("bob_partial.pdf", BytesIO(bob_pdf), "application/pdf")),
            ("files", ("alice_strong.pdf", BytesIO(alice_pdf), "application/pdf")),
        ],
    )
    assert batch_res.status_code == 200
    batch_body = batch_res.json()
    assert batch_body["total_resumes"] == 2
    assert batch_body["successful_count"] == 2
    assert batch_body["failed_count"] == 0
    assert alice_raw_marker not in batch_res.text
    assert bob_raw_marker not in batch_res.text

    # Job Analyzer ran once (on POST /jobs); candidate pipeline ran 5 agents x 2 candidates.
    assert groq_calls.count("job_analyzer") == 1
    assert groq_calls.count("resume_parser") == 2
    assert groq_calls.count("candidate_matcher") == 2
    assert groq_calls.count("candidate_evaluator") == 2
    assert groq_calls.count("interview_question_generator") == 2
    assert groq_calls.count("recruitment_report_generator") == 2

    # 3. Verify ranked listing via GET /jobs/{job_id}/candidates and no raw text leakage
    list_res = client.get(f"/jobs/{job_id}/candidates")
    assert list_res.status_code == 200
    ranked = list_res.json()
    assert len(ranked) == 2
    assert ranked[0]["full_name"] == "Alice Strong"
    assert ranked[1]["full_name"] == "Bob Partial"
    assert ranked[0]["score"] == 100.0
    assert ranked[1]["score"] < ranked[0]["score"]
    assert alice_raw_marker not in list_res.text
    assert bob_raw_marker not in list_res.text

    # 4. Verify persisted detail via GET /candidates/{candidate_id}
    alice_detail_res = client.get(f"/candidates/{ranked[0]['id']}")
    assert alice_detail_res.status_code == 200
    alice_detail = alice_detail_res.json()
    assert alice_detail["score"] == 100.0
    assert alice_detail["score_breakdown"]["status"] == "scored"
    assert alice_detail["parsed_resume"]["filename"] == "alice_strong.pdf"
    assert alice_detail["candidate_match"]["matching_required_skills"] == [
        "Python",
        "FastAPI",
        "PostgreSQL",
    ]
    assert alice_detail["evaluation"]["recommendation"] == "Strong Match"
    assert len(alice_detail["interview_questions"]["technical_questions"]) == 1
    assert alice_detail["recruitment_report"]["candidate_name"] == "Alice Strong"


def test_upload_candidates_returns_422_when_job_analysis_is_missing(
    client: TestClient,
    db_session,
) -> None:
    job = create_job(
        db_session,
        title="Unanalyzed Job",
        description="Job persisted without analysis.",
        required_skills=[],
        analysis=None,
    )
    pdf = _build_pdf_bytes("Jane Doe\nPython")

    res = client.post(
        f"/jobs/{job.id}/candidates",
        files=[("files", ("cv.pdf", BytesIO(pdf), "application/pdf"))],
    )
    assert res.status_code == 422
    assert "analysis" in res.json()["detail"].lower()


@pytest.mark.parametrize(
    ("method", "path"),
    [
        ("GET", "/jobs/not-a-uuid"),
        ("GET", "/jobs/not-a-uuid/candidates"),
        ("POST", "/jobs/not-a-uuid/candidates"),
        ("GET", "/candidates/not-a-uuid"),
    ],
)
def test_invalid_uuid_path_params_return_422(
    client: TestClient,
    method: str,
    path: str,
) -> None:
    if method == "POST":
        pdf = _build_pdf_bytes("Jane Doe")
        res = client.post(
            path,
            files=[("files", ("cv.pdf", BytesIO(pdf), "application/pdf"))],
        )
    else:
        res = client.get(path)

    assert res.status_code == 422


def test_candidate_listing_pagination_validation_returns_422(
    client: TestClient,
    db_session,
) -> None:
    job = create_job(
        db_session,
        title="Backend Engineer",
        description="Python role",
        required_skills=["Python"],
        analysis=None,
    )

    assert client.get(f"/jobs/{job.id}/candidates?skip=-1").status_code == 422
    assert client.get(f"/jobs/{job.id}/candidates?limit=0").status_code == 422
    assert client.get(f"/jobs/{job.id}/candidates?limit=101").status_code == 422
