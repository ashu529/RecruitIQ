from crewai import Agent, Task
from crewai.llms.base_llm import BaseLLM

from app.core.config import Settings
from app.llm.crew_llm import GroqCrewLLM
from app.schemas.job_analysis import JobAnalysisResult

JOB_ANALYZER_ROLE = "Job Description Analyst"
JOB_ANALYZER_GOAL = (
    "Extract accurate, structured recruitment requirements from a job description."
)
JOB_ANALYZER_BACKSTORY = (
    "An experienced recruitment analyst who identifies technical and "
    "non-technical requirements precisely."
)


def create_job_analyzer(
    llm: BaseLLM | None = None,
    app_settings: Settings | None = None,
) -> Agent:
    """Create the Job Analyzer CrewAI agent configured with GroqCrewLLM."""
    resolved_llm = llm if llm is not None else GroqCrewLLM(app_settings=app_settings)
    return Agent(
        role=JOB_ANALYZER_ROLE,
        goal=JOB_ANALYZER_GOAL,
        backstory=JOB_ANALYZER_BACKSTORY,
        llm=resolved_llm,
        verbose=False,
        allow_delegation=False,
        memory=False,
        max_retry_limit=0,
    )


def create_job_analysis_task(agent: Agent | None = None) -> Task:
    """Create the CrewAI task that extracts structured job requirements."""
    assigned_agent = agent if agent is not None else create_job_analyzer()
    description = (
        "Analyze the supplied job posting and extract structured recruitment requirements.\n\n"
        "Job Title:\n{job_title}\n\n"
        "Job Description:\n{job_description}\n\n"
        "Extraction instructions:\n"
        "- Extract job_title, job_summary, responsibilities, required_skills, "
        "preferred_skills, education_requirements, certifications, "
        "minimum_experience_years, seniority_level, and employment_type.\n"
        "- Rely strictly on facts supported by the supplied job title and job description.\n"
        "- Do not invent, infer, or add unstated requirements.\n"
        "- Use an empty list ([]) when a list field is not specified.\n"
        "- Use null (None) when minimum_experience_years, seniority_level, or "
        "employment_type is not specified."
    )
    expected_output = (
        "A valid JobAnalysisResult structured object containing job_title, job_summary, "
        "responsibilities, required_skills, preferred_skills, minimum_experience_years, "
        "education_requirements, certifications, seniority_level, and employment_type, "
        "populated strictly from the supplied job posting."
    )
    return Task(
        description=description,
        expected_output=expected_output,
        agent=assigned_agent,
        output_pydantic=JobAnalysisResult,
    )
