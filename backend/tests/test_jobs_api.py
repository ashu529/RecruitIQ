from typing import Any
from uuid import uuid4

import pytest
from fastapi.testclient import TestClient

from app.api.routes import jobs as jobs_route
from app.core.database import get_db
from app.crews.recruitment_crew import RecruitmentPipelineError
from app.llm.groq_service import GroqAPIError, GroqConfigurationError, GroqRateLimitError
from app.main import app
from app.schemas.job_analysis import JobAnalysisResult


def _sample_analysis() -> JobAnalysisResult:
    return JobAnalysisResult(
        job_title="Senior Backend Engineer",
        job_summary="Build scalable FastAPI and PostgreSQL services.",
        responsibilities=["Design REST APIs", "Maintain PostgreSQL schemas"],
        required_skills=["Python", "FastAPI", "PostgreSQL"],
        preferred_skills=["Docker"],
        minimum_experience_years=4.0,
        education_requirements=["B.S. in Computer Science"],
        certifications=[],
        seniority_level="Senior",
        employment_type="Full-time",
    )


@pytest.fixture
def client(db_session):
    def _override_get_db():
        yield db_session

    app.dependency_overrides[get_db] = _override_get_db
    try:
        with TestClient(app) as test_client:
            yield test_client
    finally:
        app.dependency_overrides.clear()


def test_create_job_analyzes_once_and_persists(
    client: TestClient,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    calls: list[tuple[str, str]] = []
    expected_analysis = _sample_analysis()

    def fake_analyze_job(*, job_title: str, job_description: str, **kwargs: Any) -> JobAnalysisResult:
        calls.append((job_title, job_description))
        return expected_analysis

    monkeypatch.setattr(jobs_route, "analyze_job", fake_analyze_job)

    response = client.post(
        "/jobs",
        json={
            "title": "Senior Backend Engineer",
            "description": "4+ years Python, FastAPI, PostgreSQL. Docker nice to have.",
        },
    )

    assert response.status_code == 201
    assert len(calls) == 1
    assert calls[0][0] == "Senior Backend Engineer"

    body = response.json()
    assert body["title"] == "Senior Backend Engineer"
    assert body["required_skills"] == ["Python", "FastAPI", "PostgreSQL"]
    assert body["analysis"]["job_title"] == "Senior Backend Engineer"
    assert body["analysis"]["preferred_skills"] == ["Docker"]
    assert body["id"]
    assert body["created_at"]
    assert body["updated_at"]

    # Confirm persisted record can be fetched via GET /jobs/{job_id}.
    get_response = client.get(f"/jobs/{body['id']}")
    assert get_response.status_code == 200
    assert get_response.json()["id"] == body["id"]
    assert get_response.json()["analysis"] == expected_analysis.model_dump(mode="json")


def test_list_jobs_supports_pagination_and_validates_bounds(
    client: TestClient,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    monkeypatch.setattr(jobs_route, "analyze_job", lambda **kwargs: _sample_analysis())

    for idx in range(3):
        res = client.post(
            "/jobs",
            json={"title": f"Backend Engineer {idx}", "description": "Python FastAPI role"},
        )
        assert res.status_code == 201

    all_jobs = client.get("/jobs?skip=0&limit=10")
    assert all_jobs.status_code == 200
    assert len(all_jobs.json()) == 3

    paged = client.get("/jobs?skip=1&limit=1")
    assert paged.status_code == 200
    assert len(paged.json()) == 1

    assert client.get("/jobs?skip=-1").status_code == 422
    assert client.get("/jobs?limit=0").status_code == 422
    assert client.get("/jobs?limit=101").status_code == 422


def test_get_job_returns_404_when_not_found(client: TestClient) -> None:
    missing_id = uuid4()
    response = client.get(f"/jobs/{missing_id}")

    assert response.status_code == 404
    assert response.json()["detail"] == "Job not found."


@pytest.mark.parametrize(
    ("exc", "expected_status", "secret_marker"),
    [
        (
            GroqConfigurationError("Missing gsk_secret_config_value"),
            503,
            "gsk_secret_config_value",
        ),
        (
            GroqAPIError("Upstream failed with gsk_secret_api_value"),
            502,
            "gsk_secret_api_value",
        ),
        (
            RecruitmentPipelineError("Invalid output containing gsk_secret_pipe_value"),
            502,
            "gsk_secret_pipe_value",
        ),
    ],
)
def test_create_job_handles_llm_and_pipeline_errors_without_exposing_secrets(
    client: TestClient,
    monkeypatch: pytest.MonkeyPatch,
    exc: Exception,
    expected_status: int,
    secret_marker: str,
) -> None:
    def failing_analyze_job(**kwargs: Any) -> JobAnalysisResult:
        raise exc

    monkeypatch.setattr(jobs_route, "analyze_job", failing_analyze_job)

    response = client.post(
        "/jobs",
        json={"title": "Backend Engineer", "description": "Python FastAPI role"},
    )

    assert response.status_code == expected_status
    assert secret_marker not in response.text
    assert "groq" not in response.text.lower()
    assert "detail" in response.json()


def test_create_job_rejects_invalid_payload(client: TestClient) -> None:
    assert client.post("/jobs", json={"title": "   ", "description": "Valid"}).status_code == 422
    assert (
        client.post(
            "/jobs",
            json={"title": "Valid", "description": "Valid", "extra_field": "nope"},
        ).status_code
        == 422
    )


def test_create_job_returns_429_with_retry_after_and_does_not_persist(
    client: TestClient,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    def rate_limited_analyze_job(**kwargs: Any) -> JobAnalysisResult:
        raise GroqRateLimitError(retry_after_seconds=654)

    monkeypatch.setattr(jobs_route, "analyze_job", rate_limited_analyze_job)

    response = client.post(
        "/jobs",
        json={"title": "Backend Engineer", "description": "Python FastAPI role"},
    )

    assert response.status_code == 429
    assert response.headers.get("retry-after") == "654"
    assert "rate limit" in response.json()["detail"].lower()
    assert client.get("/jobs").json() == []
