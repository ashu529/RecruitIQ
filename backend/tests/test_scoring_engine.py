import pytest
from pydantic import ValidationError

from app.schemas.candidate_match import CandidateMatchResult
from app.schemas.job_analysis import JobAnalysisResult
from app.schemas.resume import ResumeData
from app.schemas.scoring import CriterionScore, ScoreBreakdown
from app.services.scoring_engine import (
    CRITERION_WEIGHTS,
    SCORING_VERSION,
    calculate_candidate_score,
)


def _job(
    *,
    required_skills: list[str] | None = None,
    preferred_skills: list[str] | None = None,
    minimum_experience_years: float | None = 3.0,
    education_requirements: list[str] | None = None,
    certifications: list[str] | None = None,
) -> JobAnalysisResult:
    return JobAnalysisResult(
        job_title="Backend Engineer",
        job_summary="Build scalable Python APIs.",
        required_skills=["Python", "FastAPI", "PostgreSQL"]
        if required_skills is None
        else required_skills,
        preferred_skills=["Docker", "Redis"]
        if preferred_skills is None
        else preferred_skills,
        minimum_experience_years=minimum_experience_years,
        education_requirements=["B.S. in Computer Science"]
        if education_requirements is None
        else education_requirements,
        certifications=["AWS Certified Developer"]
        if certifications is None
        else certifications,
    )


def _resume(
    *,
    skills: list[str] | None = None,
    total_experience_years: float | None = 4.0,
    experience: list[str] | None = None,
    education: list[str] | None = None,
    certifications: list[str] | None = None,
) -> ResumeData:
    return ResumeData(
        filename="candidate.pdf",
        skills=["  python ", "FASTAPI", "PostgreSQL", "Docker", "Redis"]
        if skills is None
        else skills,
        total_experience_years=total_experience_years,
        experience=["Backend Engineer at Acme (2022-2026)"]
        if experience is None
        else experience,
        education=["Bachelor of Science in Computer Science, State University"]
        if education is None
        else education,
        certifications=["AWS Certified Developer - Associate"]
        if certifications is None
        else certifications,
        raw_text="Sample resume raw text",
    )


def test_configured_weights_sum_to_100() -> None:
    assert sum(CRITERION_WEIGHTS.values()) == 100.0
    assert CRITERION_WEIGHTS == {
        "required_skills": 45.0,
        "relevant_experience": 25.0,
        "preferred_skills": 15.0,
        "education": 10.0,
        "certifications": 5.0,
    }


def test_full_matching_candidate_scores_100() -> None:
    result = calculate_candidate_score(_job(), _resume())

    assert isinstance(result, ScoreBreakdown)
    assert result.overall_score == 100.0
    assert result.status == "scored"
    assert result.active_weight_total == 100.0
    assert result.evaluated_weight_total == 100.0
    assert result.scoring_version == SCORING_VERSION
    assert result.missing_data_notes == []
    assert len(result.criteria) == 5
    for criterion in result.criteria:
        assert criterion.applicable is True
        assert criterion.status == "met"
        assert criterion.raw_score == 1.0
        assert criterion.weighted_score == criterion.configured_weight
        assert criterion.requires_human_review is False


def test_no_matching_skills_distinguishes_unmet_from_missing_data() -> None:
    job = _job(
        preferred_skills=[],
        minimum_experience_years=None,
        education_requirements=[],
        certifications=[],
    )
    unmatched_resume = _resume(skills=["Java", "Spring Boot"])
    missing_skills_resume = _resume(skills=[])

    unmatched_result = calculate_candidate_score(job, unmatched_resume)
    missing_result = calculate_candidate_score(job, missing_skills_resume)

    assert unmatched_result.overall_score == 0.0
    assert unmatched_result.status == "scored"
    assert unmatched_result.active_weight_total == 45.0
    assert unmatched_result.evaluated_weight_total == 45.0
    assert unmatched_result.criteria[0].status == "unmet"
    assert unmatched_result.criteria[0].raw_score == 0.0
    assert unmatched_result.criteria[0].requires_human_review is False

    assert missing_result.overall_score is None
    assert missing_result.status == "insufficient_data"
    assert missing_result.active_weight_total == 45.0
    assert missing_result.evaluated_weight_total == 0.0
    assert missing_result.criteria[0].status == "missing_candidate_data"
    assert missing_result.criteria[0].raw_score is None
    assert missing_result.criteria[0].effective_weight == 0.0
    assert missing_result.criteria[0].weighted_score == 0.0
    assert missing_result.criteria[0].requires_human_review is True
    assert len(missing_result.missing_data_notes) == 2


def test_partial_skill_matching_and_matcher_evidence_never_overrides_math() -> None:
    job = _job(
        required_skills=["Python", "FastAPI", "PostgreSQL", "Kubernetes"],
        preferred_skills=["Docker", "Redis"],
        minimum_experience_years=None,
        education_requirements=[],
        certifications=[],
    )
    resume = _resume(skills=["python", "FastAPI", "Docker"])
    # Even if CandidateMatchResult claims different matching skills, ResumeData governs score.
    matcher = CandidateMatchResult(
        matching_required_skills=["Python", "FastAPI", "PostgreSQL", "Kubernetes"],
        missing_required_skills=[],
        matching_preferred_skills=["Docker", "Redis"],
        relevant_experience_summary="4 years backend.",
        education_match_summary="Degree matches.",
        certification_match_summary="None.",
    )

    result = calculate_candidate_score(job, resume, candidate_match=matcher)

    # Active weights: 45 (required) + 15 (preferred) = 60
    # Required raw = 2/4 = 0.5 -> effective 75.0 -> 37.5
    # Preferred raw = 1/2 = 0.5 -> effective 25.0 -> 12.5
    assert result.active_weight_total == 60.0
    assert result.evaluated_weight_total == 60.0
    assert result.overall_score == 50.0
    by_name = {c.name: c for c in result.criteria}
    assert by_name["required_skills"].raw_score == 0.5
    assert by_name["required_skills"].status == "partial"
    assert by_name["preferred_skills"].raw_score == 0.5
    assert by_name["preferred_skills"].status == "partial"


def test_experience_below_and_above_requirement() -> None:
    job = _job(
        required_skills=[],
        preferred_skills=[],
        minimum_experience_years=5.0,
        education_requirements=[],
        certifications=[],
    )
    below = calculate_candidate_score(job, _resume(total_experience_years=2.5))
    above = calculate_candidate_score(job, _resume(total_experience_years=9.0))

    assert below.overall_score == 50.0
    assert below.criteria[1].status == "partial"
    assert below.criteria[1].raw_score == 0.5

    # Experience above requirement is capped at 1.0 (100%).
    assert above.overall_score == 100.0
    assert above.criteria[1].status == "met"
    assert above.criteria[1].raw_score == 1.0


def test_missing_experience_data_renormalizes_verified_criteria_and_flags_review() -> None:
    job = _job(minimum_experience_years=4.0)
    resume = _resume(
        total_experience_years=None,
        experience=["Software Engineer at Acme"],
    )

    result = calculate_candidate_score(job, resume)
    by_name = {c.name: c for c in result.criteria}
    exp = by_name["relevant_experience"]

    assert exp.applicable is True
    assert exp.status == "missing_candidate_data"
    assert exp.raw_score is None
    assert exp.effective_weight == 0.0
    assert exp.weighted_score == 0.0
    assert exp.requires_human_review is True

    # Remaining 75% (45 + 15 + 10 + 5) is re-normalized to 100%, never labeled "scored".
    assert result.active_weight_total == 100.0
    assert result.evaluated_weight_total == 75.0
    assert result.status == "needs_review"
    assert result.overall_score == 100.0
    assert by_name["required_skills"].effective_weight == 60.0
    assert by_name["preferred_skills"].effective_weight == 20.0
    assert by_name["education"].effective_weight == 13.33
    assert by_name["certifications"].effective_weight == 6.67
    assert any("total_experience_years" in note for note in result.missing_data_notes)
    assert any("75% of 100%" in note for note in result.missing_data_notes)


def test_multiple_missing_criteria_renormalizes_remaining_verified_criteria() -> None:
    job = _job(minimum_experience_years=4.0)
    resume = _resume(
        skills=["Python", "FastAPI", "PostgreSQL", "Docker", "Redis"],
        total_experience_years=None,
        education=[],
        certifications=["AWS Certified Developer - Associate"],
    )

    result = calculate_candidate_score(job, resume)
    by_name = {c.name: c for c in result.criteria}

    # Applicable = 100%; missing = relevant_experience (25%) + education (10%) -> evaluated = 65%
    assert result.active_weight_total == 100.0
    assert result.evaluated_weight_total == 65.0
    assert result.status == "needs_review"
    assert result.overall_score == 100.0

    for missing_name in ("relevant_experience", "education"):
        assert by_name[missing_name].applicable is True
        assert by_name[missing_name].status == "missing_candidate_data"
        assert by_name[missing_name].raw_score is None
        assert by_name[missing_name].effective_weight == 0.0
        assert by_name[missing_name].weighted_score == 0.0
        assert by_name[missing_name].requires_human_review is True

    assert by_name["required_skills"].effective_weight == 69.23
    assert by_name["preferred_skills"].effective_weight == 23.08
    assert by_name["certifications"].effective_weight == 7.69
    assert any("65% of 100%" in note for note in result.missing_data_notes)


def test_all_applicable_candidate_data_missing_returns_insufficient_data() -> None:
    job = _job(minimum_experience_years=3.0)
    resume = _resume(
        skills=[],
        total_experience_years=None,
        experience=[],
        education=[],
        certifications=[],
    )

    result = calculate_candidate_score(job, resume)

    assert result.overall_score is None
    assert result.status == "insufficient_data"
    assert result.active_weight_total == 100.0
    assert result.evaluated_weight_total == 0.0
    for criterion in result.criteria:
        assert criterion.applicable is True
        assert criterion.status == "missing_candidate_data"
        assert criterion.raw_score is None
        assert criterion.effective_weight == 0.0
        assert criterion.weighted_score == 0.0
        assert criterion.requires_human_review is True
    assert any("insufficient data" in note.lower() for note in result.missing_data_notes)


def test_job_criteria_not_specified_and_weight_renormalization() -> None:
    job = _job(
        required_skills=["Python", "FastAPI"],
        preferred_skills=[],
        minimum_experience_years=2.0,
        education_requirements=[],
        certifications=[],
    )
    resume = _resume(skills=["Python", "FastAPI"], total_experience_years=2.0)

    result = calculate_candidate_score(job, resume)
    by_name = {c.name: c for c in result.criteria}

    assert result.active_weight_total == 70.0
    assert result.evaluated_weight_total == 70.0
    assert result.overall_score == 100.0
    assert by_name["required_skills"].effective_weight == 64.29
    assert by_name["relevant_experience"].effective_weight == 35.71
    for omitted in ("preferred_skills", "education", "certifications"):
        assert by_name[omitted].applicable is False
        assert by_name[omitted].status == "not_required"
        assert by_name[omitted].raw_score is None
        assert by_name[omitted].effective_weight == 0.0
        assert by_name[omitted].weighted_score == 0.0


def test_education_and_certification_deterministic_matching() -> None:
    job = _job(
        required_skills=[],
        preferred_skills=[],
        minimum_experience_years=None,
        education_requirements=["B.S. in Computer Science"],
        certifications=["AWS Certified Developer"],
    )

    exact_or_abbrev = calculate_candidate_score(
        job,
        _resume(
            education=["BS Computer Science, Tech University"],
            certifications=["AWS Certified Developer - Associate"],
        ),
    )
    mismatch_no_equivalence = calculate_candidate_score(
        job,
        _resume(
            education=["B.A. in History"],
            certifications=["Google Cloud Professional Developer"],
        ),
    )

    assert exact_or_abbrev.overall_score == 100.0
    assert mismatch_no_equivalence.overall_score == 0.0
    assert mismatch_no_equivalence.status == "scored"
    by_name = {c.name: c for c in mismatch_no_equivalence.criteria}
    assert by_name["education"].status == "unmet"
    assert by_name["certifications"].status == "unmet"


def test_zero_applicable_criteria_returns_insufficient_data() -> None:
    job = _job(
        required_skills=[],
        preferred_skills=[],
        minimum_experience_years=None,
        education_requirements=[],
        certifications=[],
    )

    result = calculate_candidate_score(job, _resume())

    assert result.overall_score is None
    assert result.status == "insufficient_data"
    assert result.active_weight_total == 0.0
    assert result.evaluated_weight_total == 0.0
    assert all(c.applicable is False and c.status == "not_required" for c in result.criteria)
    assert any("No scorable criteria" in note for note in result.missing_data_notes)


def test_deterministic_repeated_execution() -> None:
    job = _job()
    resume = _resume(skills=["Python", "Docker"], total_experience_years=1.5)

    first = calculate_candidate_score(job, resume)
    second = calculate_candidate_score(job, resume)

    assert first.model_dump() == second.model_dump()


def test_schema_forbids_extra_fields_and_engine_validates_inputs() -> None:
    with pytest.raises(ValidationError):
        CriterionScore(
            name="required_skills",
            configured_weight=45.0,
            effective_weight=45.0,
            raw_score=1.0,
            weighted_score=45.0,
            applicable=True,
            status="met",
            details="Matched.",
            extra_field="nope",  # type: ignore[call-arg]
        )

    with pytest.raises(ValidationError):
        ScoreBreakdown(
            overall_score=80.0,
            status="scored",
            active_weight_total=100.0,
            evaluated_weight_total=100.0,
            scoring_version="1.0.0",
            unexpected="nope",  # type: ignore[call-arg]
        )

    with pytest.raises(TypeError):
        calculate_candidate_score("not a job", _resume())  # type: ignore[arg-type]

    with pytest.raises(TypeError):
        calculate_candidate_score(_job(), {"raw_text": "bad"})  # type: ignore[arg-type]

    with pytest.raises(TypeError):
        calculate_candidate_score(_job(), _resume(), candidate_match="bad")  # type: ignore[arg-type]
