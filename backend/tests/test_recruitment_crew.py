import json
from typing import Any

import pytest
from crewai import Task

from app.core.config import Settings
from app.crews import recruitment_crew
from app.crews.recruitment_crew import (
    RecruitmentPipelineError,
    analyze_job,
    parse_resume,
    run_candidate_evaluation_pipeline,
    run_recruitment_pipeline,
)
from app.llm import crew_llm
from app.llm.crew_llm import GroqCrewLLM
from app.schemas.candidate_evaluation import CandidateEvaluation
from app.schemas.candidate_match import CandidateMatchResult
from app.schemas.interview_questions import InterviewQuestionsResult
from app.schemas.job_analysis import JobAnalysisResult
from app.schemas.pipeline import RecruitmentPipelineResult
from app.schemas.recruitment_report import RecruitmentReport
from app.schemas.resume import ResumeData, ResumeExtraction
from app.schemas.scoring import ScoreBreakdown


def _make_settings() -> Settings:
    return Settings(
        _env_file=None,
        GROQ_API_KEY="gsk_test_fake_key",
        GROQ_MODEL="llama-3.3-70b-versatile",
    )


def _sample_outputs(raw_resume_text: str) -> dict[type, dict[str, Any]]:
    return {
        JobAnalysisResult: {
            "job_title": "Backend Engineer",
            "job_summary": "Build FastAPI and PostgreSQL services.",
            "responsibilities": ["Design REST APIs"],
            "required_skills": ["Python", "FastAPI", "PostgreSQL"],
            "preferred_skills": ["Docker"],
            "minimum_experience_years": 3.0,
            "education_requirements": ["B.S. in Computer Science"],
            "certifications": [],
            "seniority_level": "Mid-level",
            "employment_type": "Full-time",
        },
        ResumeExtraction: {
            "full_name": "Jane Doe",
            "email": "jane.doe@example.com",
            "phone": "+1-555-0100",
            "skills": ["Python", "FastAPI", "PostgreSQL", "Docker"],
            "education": ["B.S. Computer Science, State University"],
            "experience": ["Backend Engineer at Acme (2022-2026)"],
            "projects": ["Order Sync Pipeline"],
            "certifications": [],
            "total_experience_years": 4.0,
        },
        ResumeData: {
            "filename": "jane_doe.pdf",
            "full_name": "Jane Doe",
            "email": "jane.doe@example.com",
            "phone": "+1-555-0100",
            "skills": ["Python", "FastAPI", "PostgreSQL", "Docker"],
            "education": ["B.S. Computer Science, State University"],
            "experience": ["Backend Engineer at Acme (2022-2026)"],
            "projects": ["Order Sync Pipeline"],
            "certifications": [],
            "total_experience_years": 4.0,
            "raw_text": raw_resume_text,
        },
        CandidateMatchResult: {
            "matching_required_skills": ["Python", "FastAPI", "PostgreSQL"],
            "missing_required_skills": [],
            "matching_preferred_skills": ["Docker"],
            "relevant_experience_summary": "4 years backend experience meets 3-year requirement.",
            "education_match_summary": "B.S. in Computer Science meets education requirement.",
            "certification_match_summary": "No certifications required.",
            "matching_evidence": ["Backend Engineer at Acme (2022-2026)"],
            "gaps": [],
        },
        CandidateEvaluation: {
            "overall_assessment": "Strong technical and experience alignment.",
            "strengths": ["Python, FastAPI, PostgreSQL, and Docker experience"],
            "weaknesses": [],
            "experience_assessment": "4 years exceeds the 3-year baseline.",
            "technical_assessment": "All required and preferred skills matched.",
            "education_assessment": "B.S. Computer Science satisfies requirement.",
            "certification_assessment": "No certifications required.",
            "recommendation": "Strong Match",
        },
        InterviewQuestionsResult: {
            "technical_questions": ["How do you manage SQLAlchemy connection pools in FastAPI?"],
            "hr_questions": ["Tell me about mentoring teammates at Acme."],
            "project_questions": ["How did you ensure idempotency in Order Sync Pipeline?"],
        },
        RecruitmentReport: {
            "job_title": "Backend Engineer",
            "candidate_name": "Jane Doe",
            "executive_summary": "Jane Doe aligns strongly with all stated Backend Engineer criteria.",
            "key_strengths": ["Python, FastAPI, PostgreSQL, and Docker experience"],
            "identified_gaps": [],
            "evaluation_recommendation": "Strong Match",
            "interview_focus_areas": ["SQLAlchemy session management and Order Sync Pipeline"],
            "recruiter_notes": ["Verify team scale and production ownership during interview."],
        },
    }


def test_run_recruitment_pipeline_executes_stages_in_order_and_isolates_scoring(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    raw_resume_text = "UNIQUE_RAW_RESUME_MARKER_DO_NOT_REPEAT\nJane Doe\nPython, FastAPI"
    outputs_by_schema = _sample_outputs(raw_resume_text)
    execution_trace: list[str] = []
    prompts_by_schema: dict[type, str] = {}

    def fake_generate_groq_completion(**kwargs: Any) -> str:
        raise AssertionError("Real or unmocked Groq completion should not be called directly here")

    monkeypatch.setattr(crew_llm, "generate_groq_completion", fake_generate_groq_completion)

    original_execute_sync = Task.execute_sync

    def spy_execute_sync(
        self: Task,
        agent: Any = None,
        context: str | None = None,
        tools: list[Any] | None = None,
    ) -> Any:
        schema = self.output_pydantic
        assert schema is not None
        execution_trace.append(schema.__name__)
        prompts_by_schema[schema] = self.description

        # Simulate CrewAI's output_pydantic result via mocked Groq completion.
        def _fake_call(**kwargs: Any) -> str:
            return json.dumps(outputs_by_schema[schema])

        monkeypatch.setattr(crew_llm, "generate_groq_completion", _fake_call)
        return original_execute_sync(self, agent=agent, context=context, tools=tools)

    monkeypatch.setattr(Task, "execute_sync", spy_execute_sync)

    real_scorer = recruitment_crew.calculate_candidate_score

    def spy_calculate_candidate_score(
        job_analysis: JobAnalysisResult,
        resume_data: ResumeData,
        candidate_match: CandidateMatchResult | None = None,
    ) -> ScoreBreakdown:
        execution_trace.append("DeterministicScoringEngine")
        assert isinstance(job_analysis, JobAnalysisResult)
        assert isinstance(resume_data, ResumeData)
        assert resume_data.raw_text == raw_resume_text
        assert isinstance(candidate_match, CandidateMatchResult)
        return real_scorer(
            job_analysis=job_analysis,
            resume_data=resume_data,
            candidate_match=candidate_match,
        )

    monkeypatch.setattr(
        recruitment_crew,
        "calculate_candidate_score",
        spy_calculate_candidate_score,
    )

    test_settings = _make_settings()
    custom_llm = GroqCrewLLM(app_settings=test_settings)

    result = run_recruitment_pipeline(
        job_title="Backend Engineer",
        job_description="3+ years Python, FastAPI, PostgreSQL. Docker preferred. BS CS.",
        resume_filename="jane_doe.pdf",
        resume_text=raw_resume_text,
        llm=custom_llm,
        app_settings=test_settings,
    )

    # 1. Exact stage execution order with deterministic scoring strictly between Matcher and Evaluator.
    assert execution_trace == [
        "JobAnalysisResult",
        "ResumeExtraction",
        "CandidateMatchResult",
        "DeterministicScoringEngine",
        "CandidateEvaluation",
        "InterviewQuestionsResult",
        "RecruitmentReport",
    ]

    # 2. Combined result is validated and preserves complete ResumeData + deterministic ScoreBreakdown.
    assert isinstance(result, RecruitmentPipelineResult)
    assert result.job_analysis.job_title == "Backend Engineer"
    assert result.resume_data.raw_text == raw_resume_text
    assert result.candidate_match.matching_required_skills == [
        "Python",
        "FastAPI",
        "PostgreSQL",
    ]
    assert result.score_breakdown.overall_score == 100.0
    assert result.score_breakdown.status == "scored"
    assert result.candidate_evaluation.recommendation == "Strong Match"
    assert len(result.interview_questions.technical_questions) == 1
    assert result.recruitment_report.candidate_name == "Jane Doe"

    # 3. Verify upstream data flows cleanly and raw_text is NOT repeated in downstream prompts.
    assert "UNIQUE_RAW_RESUME_MARKER_DO_NOT_REPEAT" in prompts_by_schema[ResumeExtraction]
    for downstream_schema in (
        CandidateMatchResult,
        CandidateEvaluation,
        InterviewQuestionsResult,
        RecruitmentReport,
    ):
        prompt = prompts_by_schema[downstream_schema]
        assert "UNIQUE_RAW_RESUME_MARKER_DO_NOT_REPEAT" not in prompt
        assert "Order Sync Pipeline" in prompt
        assert "Backend Engineer" in prompt

    assert "matching_required_skills" in prompts_by_schema[CandidateEvaluation]
    assert "Strong Match" in prompts_by_schema[InterviewQuestionsResult]
    assert "Order Sync Pipeline" in prompts_by_schema[RecruitmentReport]


def test_independent_stage_helpers_analyze_job_and_parse_resume(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    raw_text = "Jane Doe\nPython Developer"
    outputs = _sample_outputs(raw_text)

    def fake_job_completion(**kwargs: Any) -> str:
        return json.dumps(outputs[JobAnalysisResult])

    monkeypatch.setattr(crew_llm, "generate_groq_completion", fake_job_completion)
    job_result = analyze_job(
        job_title="Backend Engineer",
        job_description="Python and FastAPI",
        app_settings=_make_settings(),
    )
    assert isinstance(job_result, JobAnalysisResult)
    assert job_result.job_title == "Backend Engineer"

    def fake_resume_completion(**kwargs: Any) -> str:
        return json.dumps(outputs[ResumeExtraction])

    monkeypatch.setattr(crew_llm, "generate_groq_completion", fake_resume_completion)
    resume_result = parse_resume(
        resume_filename="jane_doe.pdf",
        resume_text=raw_text,
        app_settings=_make_settings(),
    )
    assert isinstance(resume_result, ResumeData)
    assert resume_result.filename == "jane_doe.pdf"
    assert resume_result.raw_text == raw_text


def test_parse_resume_preserves_exact_raw_text_and_handles_invalid_extraction(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    raw_text = "  Jane Doe\n\tSkills: Python\n\f\n--- PAGE 2 ---\nFastAPI  \n"

    def fake_valid_extraction(**kwargs: Any) -> str:
        return json.dumps(
            {
                "full_name": "Jane Doe",
                "email": None,
                "phone": None,
                "skills": ["Python", "FastAPI"],
                "education": [],
                "experience": [],
                "projects": [],
                "certifications": [],
                "total_experience_years": 3.0,
            }
        )

    monkeypatch.setattr(crew_llm, "generate_groq_completion", fake_valid_extraction)
    result = parse_resume(
        resume_filename="  custom_cv.pdf  ",
        resume_text=raw_text,
        app_settings=_make_settings(),
    )
    assert isinstance(result, ResumeData)
    assert result.filename == "custom_cv.pdf"
    assert result.raw_text == raw_text
    assert result.skills == ["Python", "FastAPI"]

    class FakeInvalidOutput:
        pydantic = "not-a-resume-extraction"

    monkeypatch.setattr(
        Task,
        "execute_sync",
        lambda self, agent=None, context=None, tools=None: FakeInvalidOutput(),
    )
    with pytest.raises(
        RecruitmentPipelineError,
        match="Resume Parser returned invalid output type str; expected ResumeExtraction",
    ):
        parse_resume(
            resume_filename="custom_cv.pdf",
            resume_text=raw_text,
            app_settings=_make_settings(),
        )


def test_run_recruitment_pipeline_raises_clear_error_on_missing_or_invalid_agent_output(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    class FakeOutputMissingPydantic:
        pydantic = None

    monkeypatch.setattr(
        Task,
        "execute_sync",
        lambda self, agent=None, context=None, tools=None: FakeOutputMissingPydantic(),
    )

    with pytest.raises(
        RecruitmentPipelineError,
        match="Job Analyzer did not produce a structured JobAnalysisResult output",
    ):
        run_recruitment_pipeline(
            job_title="Backend Engineer",
            job_description="Python APIs",
            resume_filename="cv.pdf",
            resume_text="Jane Doe",
            app_settings=_make_settings(),
        )

    class FakeOutputWrongType:
        pydantic = ResumeData(filename="cv.pdf", raw_text="Jane Doe")

    monkeypatch.setattr(
        Task,
        "execute_sync",
        lambda self, agent=None, context=None, tools=None: FakeOutputWrongType(),
    )

    with pytest.raises(
        RecruitmentPipelineError,
        match="Job Analyzer returned invalid output type ResumeData; expected JobAnalysisResult",
    ):
        run_recruitment_pipeline(
            job_title="Backend Engineer",
            job_description="Python APIs",
            resume_filename="cv.pdf",
            resume_text="Jane Doe",
            app_settings=_make_settings(),
        )


@pytest.mark.parametrize(
    "bad_kwargs",
    [
        {
            "job_title": "   ",
            "job_description": "Valid description",
            "resume_filename": "cv.pdf",
            "resume_text": "Jane Doe",
        },
        {
            "job_title": "Backend Engineer",
            "job_description": "",
            "resume_filename": "cv.pdf",
            "resume_text": "Jane Doe",
        },
        {
            "job_title": "Backend Engineer",
            "job_description": "Valid description",
            "resume_filename": "   ",
            "resume_text": "Jane Doe",
        },
        {
            "job_title": "Backend Engineer",
            "job_description": "Valid description",
            "resume_filename": "cv.pdf",
            "resume_text": "  \n\t ",
        },
    ],
)
def test_run_recruitment_pipeline_rejects_blank_inputs(
    bad_kwargs: dict[str, str],
) -> None:
    with pytest.raises(ValueError):
        run_recruitment_pipeline(**bad_kwargs, app_settings=_make_settings())


def test_run_candidate_evaluation_pipeline_skips_job_analysis_and_reuses_llm(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    raw_resume_text = "Jane Doe\nPython, FastAPI, PostgreSQL"
    outputs_by_schema = _sample_outputs(raw_resume_text)
    existing_job_analysis = JobAnalysisResult(**outputs_by_schema[JobAnalysisResult])
    execution_trace: list[str] = []
    seen_llms: list[Any] = []

    original_execute_sync = Task.execute_sync

    def spy_execute_sync(
        self: Task,
        agent: Any = None,
        context: str | None = None,
        tools: list[Any] | None = None,
    ) -> Any:
        schema = self.output_pydantic
        assert schema is not None
        assert schema is not JobAnalysisResult, "Job Analyzer must not run for pre-analyzed job"
        execution_trace.append(schema.__name__)
        seen_llms.append(agent.llm)

        def _fake_call(**kwargs: Any) -> str:
            return json.dumps(outputs_by_schema[schema])

        monkeypatch.setattr(crew_llm, "generate_groq_completion", _fake_call)
        return original_execute_sync(self, agent=agent, context=context, tools=tools)

    monkeypatch.setattr(Task, "execute_sync", spy_execute_sync)

    real_scorer = recruitment_crew.calculate_candidate_score

    def spy_scorer(
        job_analysis: JobAnalysisResult,
        resume_data: ResumeData,
        candidate_match: CandidateMatchResult | None = None,
    ) -> ScoreBreakdown:
        execution_trace.append("DeterministicScoringEngine")
        return real_scorer(
            job_analysis=job_analysis,
            resume_data=resume_data,
            candidate_match=candidate_match,
        )

    monkeypatch.setattr(recruitment_crew, "calculate_candidate_score", spy_scorer)

    def forbid_analyze_job(*args: Any, **kwargs: Any) -> JobAnalysisResult:
        raise AssertionError("analyze_job should not be called by run_candidate_evaluation_pipeline")

    monkeypatch.setattr(recruitment_crew, "analyze_job", forbid_analyze_job)

    test_settings = _make_settings()
    shared_llm = GroqCrewLLM(app_settings=test_settings)

    # Evaluate two candidates against the same existing JobAnalysisResult.
    first_result = run_candidate_evaluation_pipeline(
        job_analysis=existing_job_analysis,
        resume_filename="jane_doe.pdf",
        resume_text=raw_resume_text,
        llm=shared_llm,
        app_settings=test_settings,
    )
    second_result = run_candidate_evaluation_pipeline(
        job_analysis=existing_job_analysis,
        resume_filename="jane_doe_2.pdf",
        resume_text=raw_resume_text,
        llm=shared_llm,
        app_settings=test_settings,
    )

    expected_single_trace = [
        "ResumeExtraction",
        "CandidateMatchResult",
        "DeterministicScoringEngine",
        "CandidateEvaluation",
        "InterviewQuestionsResult",
        "RecruitmentReport",
    ]
    assert execution_trace == expected_single_trace * 2
    assert all(instance is shared_llm for instance in seen_llms)
    assert isinstance(first_result, RecruitmentPipelineResult)
    assert isinstance(second_result, RecruitmentPipelineResult)
    assert first_result.job_analysis == existing_job_analysis
    assert second_result.job_analysis == existing_job_analysis
    assert first_result.score_breakdown.overall_score == 100.0


def test_run_candidate_evaluation_pipeline_validates_inputs_and_errors(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    test_settings = _make_settings()
    valid_job = JobAnalysisResult(
        job_title="Backend Engineer",
        job_summary="Build APIs.",
    )

    with pytest.raises(TypeError, match="JobAnalysisResult"):
        run_candidate_evaluation_pipeline(
            job_analysis="not a job analysis",  # type: ignore[arg-type]
            resume_filename="cv.pdf",
            resume_text="Jane Doe",
            app_settings=test_settings,
        )

    with pytest.raises(ValueError, match="resume_filename"):
        run_candidate_evaluation_pipeline(
            job_analysis=valid_job,
            resume_filename="   ",
            resume_text="Jane Doe",
            app_settings=test_settings,
        )

    with pytest.raises(ValueError, match="resume_text"):
        run_candidate_evaluation_pipeline(
            job_analysis=valid_job,
            resume_filename="cv.pdf",
            resume_text="  \n ",
            app_settings=test_settings,
        )

    class FakeMissingOutput:
        pydantic = None

    monkeypatch.setattr(
        Task,
        "execute_sync",
        lambda self, agent=None, context=None, tools=None: FakeMissingOutput(),
    )

    with pytest.raises(
        RecruitmentPipelineError,
        match="Resume Parser did not produce a structured ResumeExtraction output",
    ):
        run_candidate_evaluation_pipeline(
            job_analysis=valid_job,
            resume_filename="cv.pdf",
            resume_text="Jane Doe",
            app_settings=test_settings,
        )


def test_run_recruitment_pipeline_delegates_to_candidate_pipeline_and_reuses_llm(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    raw_resume_text = "Jane Doe\nPython"
    outputs = _sample_outputs(raw_resume_text)
    expected_job = JobAnalysisResult(**outputs[JobAnalysisResult])
    expected_result = RecruitmentPipelineResult(
        job_analysis=expected_job,
        resume_data=ResumeData(**outputs[ResumeData]),
        candidate_match=CandidateMatchResult(**outputs[CandidateMatchResult]),
        score_breakdown=recruitment_crew.calculate_candidate_score(
            expected_job, ResumeData(**outputs[ResumeData])
        ),
        candidate_evaluation=CandidateEvaluation(**outputs[CandidateEvaluation]),
        interview_questions=InterviewQuestionsResult(**outputs[InterviewQuestionsResult]),
        recruitment_report=RecruitmentReport(**outputs[RecruitmentReport]),
    )
    analyze_calls: list[Any] = []
    delegate_calls: list[dict[str, Any]] = []

    def fake_analyze_job(
        job_title: str,
        job_description: str,
        llm: Any = None,
        app_settings: Any = None,
    ) -> JobAnalysisResult:
        analyze_calls.append(llm)
        return expected_job

    def fake_candidate_pipeline(
        job_analysis: JobAnalysisResult,
        resume_filename: str,
        resume_text: str,
        llm: Any = None,
        app_settings: Any = None,
    ) -> RecruitmentPipelineResult:
        delegate_calls.append(
            {
                "job_analysis": job_analysis,
                "resume_filename": resume_filename,
                "resume_text": resume_text,
                "llm": llm,
                "app_settings": app_settings,
            }
        )
        return expected_result

    monkeypatch.setattr(recruitment_crew, "analyze_job", fake_analyze_job)
    monkeypatch.setattr(
        recruitment_crew,
        "run_candidate_evaluation_pipeline",
        fake_candidate_pipeline,
    )

    test_settings = _make_settings()
    shared_llm = GroqCrewLLM(app_settings=test_settings)
    result = run_recruitment_pipeline(
        job_title="Backend Engineer",
        job_description="Build FastAPI APIs",
        resume_filename="jane_doe.pdf",
        resume_text=raw_resume_text,
        llm=shared_llm,
        app_settings=test_settings,
    )

    assert result is expected_result
    assert analyze_calls == [shared_llm]
    assert len(delegate_calls) == 1
    assert delegate_calls[0]["job_analysis"] is expected_job
    assert delegate_calls[0]["llm"] is shared_llm
    assert delegate_calls[0]["resume_filename"] == "jane_doe.pdf"
    assert delegate_calls[0]["resume_text"] == raw_resume_text


def test_pipeline_stops_immediately_on_rate_limit_without_retries_or_downstream_calls(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    from app.llm.groq_service import GroqRateLimitError

    raw_resume_text = "Jane Doe\nPython, FastAPI"
    outputs_by_schema = _sample_outputs(raw_resume_text)
    existing_job_analysis = JobAnalysisResult(**outputs_by_schema[JobAnalysisResult])
    llm_call_count = 0

    def fake_completion(**kwargs: Any) -> str:
        nonlocal llm_call_count
        llm_call_count += 1
        if llm_call_count == 1:
            return json.dumps(outputs_by_schema[ResumeExtraction])
        raise GroqRateLimitError(retry_after_seconds=654)

    monkeypatch.setattr(crew_llm, "generate_groq_completion", fake_completion)

    with pytest.raises(GroqRateLimitError) as exc_info:
        run_candidate_evaluation_pipeline(
            job_analysis=existing_job_analysis,
            resume_filename="jane_doe.pdf",
            resume_text=raw_resume_text,
            app_settings=_make_settings(),
        )

    assert exc_info.value.retry_after_seconds == 654
    # 1 call for Resume Parser + 1 call for Candidate Matcher (no retries, no Stage 4 calls).
    assert llm_call_count == 2
