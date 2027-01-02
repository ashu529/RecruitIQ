import json
import logging
from typing import Any, TypeVar

from crewai import Agent, Task
from crewai.llms.base_llm import BaseLLM
from pydantic import BaseModel, ValidationError

from app.agents.candidate_evaluator import (
    create_candidate_evaluation_task,
    create_candidate_evaluator,
)
from app.agents.candidate_matcher import (
    create_candidate_matcher,
    create_candidate_matching_task,
)
from app.agents.interview_question_generator import (
    create_interview_question_generator,
    create_interview_question_task,
)
from app.agents.job_analyzer import (
    create_job_analysis_task,
    create_job_analyzer,
)
from app.agents.recruitment_report_generator import (
    create_recruitment_report_generator,
    create_recruitment_report_task,
)
from app.agents.resume_parser import (
    create_resume_parser,
    create_resume_parsing_task,
)
from app.core.config import Settings
from app.llm.crew_llm import GroqCrewLLM
from app.schemas.candidate_evaluation import CandidateEvaluation
from app.schemas.candidate_match import CandidateMatchResult
from app.schemas.interview_questions import InterviewQuestionsResult
from app.schemas.job_analysis import JobAnalysisResult
from app.schemas.pipeline import RecruitmentPipelineResult
from app.schemas.recruitment_report import RecruitmentReport
from app.schemas.resume import ResumeData, ResumeExtraction
from app.services.scoring_engine import calculate_candidate_score

logger = logging.getLogger(__name__)

ModelT = TypeVar("ModelT", bound=BaseModel)


class RecruitmentPipelineError(RuntimeError):
    """Raised when a staged recruitment pipeline step fails or returns invalid output."""


def _validate_non_blank(value: str, field_name: str) -> str:
    """Validate that a required string input is non-empty after stripping."""
    if not isinstance(value, str) or not value.strip():
        raise ValueError(f"{field_name} must be a non-empty string.")
    return value.strip()


def _compact_resume_json(resume_data: ResumeData) -> str:
    """Serialize structured ResumeData fields without repeating full raw_text."""
    compact_payload = resume_data.model_dump(mode="json", exclude={"raw_text"})
    return json.dumps(compact_payload, indent=2)


def _execute_structured_task(
    *,
    task: Task,
    agent: Agent,
    inputs: dict[str, Any],
    expected_model: type[ModelT],
    stage_name: str,
) -> ModelT:
    """Interpolate task inputs, execute synchronously, and validate Pydantic output."""
    task.interpolate_inputs_and_add_conversation_history(inputs)
    task_output = task.execute_sync(agent=agent)

    if task_output is None:
        raise RecruitmentPipelineError(
            f"{stage_name} returned no task output; expected {expected_model.__name__}."
        )

    pydantic_output = getattr(task_output, "pydantic", None)
    if pydantic_output is None:
        raise RecruitmentPipelineError(
            f"{stage_name} did not produce a structured {expected_model.__name__} output."
        )

    if not isinstance(pydantic_output, expected_model):
        raise RecruitmentPipelineError(
            f"{stage_name} returned invalid output type "
            f"{type(pydantic_output).__name__}; expected {expected_model.__name__}."
        )

    try:
        return expected_model.model_validate(pydantic_output)
    except ValidationError as exc:
        raise RecruitmentPipelineError(
            f"{stage_name} produced an invalid {expected_model.__name__}: {exc}"
        ) from exc


def analyze_job(
    job_title: str,
    job_description: str,
    llm: BaseLLM | None = None,
    app_settings: Settings | None = None,
) -> JobAnalysisResult:
    """Run Stage 1a: analyze a job posting into a structured JobAnalysisResult."""
    cleaned_title = _validate_non_blank(job_title, "job_title")
    cleaned_description = _validate_non_blank(job_description, "job_description")

    agent = create_job_analyzer(llm=llm, app_settings=app_settings)
    task = create_job_analysis_task(agent=agent)
    return _execute_structured_task(
        task=task,
        agent=agent,
        inputs={
            "job_title": cleaned_title,
            "job_description": cleaned_description,
        },
        expected_model=JobAnalysisResult,
        stage_name="Job Analyzer",
    )


def parse_resume(
    resume_filename: str,
    resume_text: str,
    llm: BaseLLM | None = None,
    app_settings: Settings | None = None,
) -> ResumeData:
    """Run Stage 1b: parse cleaned resume text into a structured ResumeData."""
    cleaned_filename = _validate_non_blank(resume_filename, "resume_filename")
    if not isinstance(resume_text, str) or not resume_text.strip():
        raise ValueError("resume_text must be a non-empty string.")

    agent = create_resume_parser(llm=llm, app_settings=app_settings)
    task = create_resume_parsing_task(agent=agent)
    extraction = _execute_structured_task(
        task=task,
        agent=agent,
        inputs={
            "resume_text": resume_text,
        },
        expected_model=ResumeExtraction,
        stage_name="Resume Parser",
    )
    return ResumeData(
        filename=cleaned_filename,
        full_name=extraction.full_name,
        email=extraction.email,
        phone=extraction.phone,
        skills=list(extraction.skills),
        education=list(extraction.education),
        experience=list(extraction.experience),
        projects=list(extraction.projects),
        certifications=list(extraction.certifications),
        total_experience_years=extraction.total_experience_years,
        raw_text=resume_text,
    )


def run_candidate_evaluation_pipeline(
    job_analysis: JobAnalysisResult,
    resume_filename: str,
    resume_text: str,
    llm: BaseLLM | None = None,
    app_settings: Settings | None = None,
) -> RecruitmentPipelineResult:
    """Evaluate one resume against an existing JobAnalysisResult without re-running Job Analyzer."""
    if not isinstance(job_analysis, JobAnalysisResult):
        raise TypeError("job_analysis must be a JobAnalysisResult instance.")
    cleaned_filename = _validate_non_blank(resume_filename, "resume_filename")
    if not isinstance(resume_text, str) or not resume_text.strip():
        raise ValueError("resume_text must be a non-empty string.")

    resolved_llm = llm if llm is not None else GroqCrewLLM(app_settings=app_settings)

    # 1. Resume Parser
    logger.info("Candidate pipeline started: Resume Parser.")
    resume_data = parse_resume(
        resume_filename=cleaned_filename,
        resume_text=resume_text,
        llm=resolved_llm,
        app_settings=app_settings,
    )

    job_analysis_json = job_analysis.model_dump_json(indent=2)
    compact_resume_json = _compact_resume_json(resume_data)

    # 2. Candidate Matcher
    logger.info("Candidate pipeline Stage 2 started: Candidate Matcher.")
    matcher_agent = create_candidate_matcher(llm=resolved_llm, app_settings=app_settings)
    matcher_task = create_candidate_matching_task(agent=matcher_agent)
    candidate_match = _execute_structured_task(
        task=matcher_task,
        agent=matcher_agent,
        inputs={
            "job_analysis": job_analysis_json,
            "resume_data": compact_resume_json,
        },
        expected_model=CandidateMatchResult,
        stage_name="Candidate Matcher",
    )

    # 3. Deterministic Scoring (strictly separate from LLM agents)
    logger.info("Candidate pipeline Stage 3 started: Deterministic Python Scoring Engine.")
    score_breakdown = calculate_candidate_score(
        job_analysis=job_analysis,
        resume_data=resume_data,
        candidate_match=candidate_match,
    )

    candidate_match_json = candidate_match.model_dump_json(indent=2)

    # 4. Candidate Evaluator
    logger.info(
        "Candidate pipeline Stage 4 started: Candidate Evaluator, "
        "Interview Question Generator, and Recruitment Report Generator."
    )
    evaluator_agent = create_candidate_evaluator(
        llm=resolved_llm, app_settings=app_settings
    )
    evaluator_task = create_candidate_evaluation_task(agent=evaluator_agent)
    candidate_evaluation = _execute_structured_task(
        task=evaluator_task,
        agent=evaluator_agent,
        inputs={
            "job_analysis": job_analysis_json,
            "resume_data": compact_resume_json,
            "candidate_match": candidate_match_json,
        },
        expected_model=CandidateEvaluation,
        stage_name="Candidate Evaluator",
    )

    candidate_evaluation_json = candidate_evaluation.model_dump_json(indent=2)

    # 5. Interview Question Generator
    question_agent = create_interview_question_generator(
        llm=resolved_llm, app_settings=app_settings
    )
    question_task = create_interview_question_task(agent=question_agent)
    interview_questions = _execute_structured_task(
        task=question_task,
        agent=question_agent,
        inputs={
            "job_analysis": job_analysis_json,
            "resume_data": compact_resume_json,
            "candidate_match": candidate_match_json,
            "candidate_evaluation": candidate_evaluation_json,
        },
        expected_model=InterviewQuestionsResult,
        stage_name="Interview Question Generator",
    )

    interview_questions_json = interview_questions.model_dump_json(indent=2)

    # 6. Recruitment Report Generator
    report_agent = create_recruitment_report_generator(
        llm=resolved_llm, app_settings=app_settings
    )
    report_task = create_recruitment_report_task(agent=report_agent)
    recruitment_report = _execute_structured_task(
        task=report_task,
        agent=report_agent,
        inputs={
            "job_analysis": job_analysis_json,
            "resume_data": compact_resume_json,
            "candidate_match": candidate_match_json,
            "candidate_evaluation": candidate_evaluation_json,
            "interview_questions": interview_questions_json,
        },
        expected_model=RecruitmentReport,
        stage_name="Recruitment Report Generator",
    )

    return RecruitmentPipelineResult(
        job_analysis=job_analysis,
        resume_data=resume_data,
        candidate_match=candidate_match,
        score_breakdown=score_breakdown,
        candidate_evaluation=candidate_evaluation,
        interview_questions=interview_questions,
        recruitment_report=recruitment_report,
    )


def run_recruitment_pipeline(
    job_title: str,
    job_description: str,
    resume_filename: str,
    resume_text: str,
    llm: BaseLLM | None = None,
    app_settings: Settings | None = None,
) -> RecruitmentPipelineResult:
    """Execute the staged recruitment workflow and return a validated pipeline result."""
    cleaned_title = _validate_non_blank(job_title, "job_title")
    cleaned_description = _validate_non_blank(job_description, "job_description")
    cleaned_filename = _validate_non_blank(resume_filename, "resume_filename")
    if not isinstance(resume_text, str) or not resume_text.strip():
        raise ValueError("resume_text must be a non-empty string.")

    resolved_llm = llm if llm is not None else GroqCrewLLM(app_settings=app_settings)

    # Stage 1a: Analyze job once and reuse the structured result for candidate evaluation.
    logger.info("Pipeline Stage 1a started: Job Analyzer.")
    job_analysis = analyze_job(
        job_title=cleaned_title,
        job_description=cleaned_description,
        llm=resolved_llm,
        app_settings=app_settings,
    )

    return run_candidate_evaluation_pipeline(
        job_analysis=job_analysis,
        resume_filename=cleaned_filename,
        resume_text=resume_text,
        llm=resolved_llm,
        app_settings=app_settings,
    )
