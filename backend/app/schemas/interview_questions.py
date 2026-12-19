from pydantic import BaseModel, ConfigDict, Field, field_validator


class InterviewQuestionsResult(BaseModel):
    """Tailored technical, HR, and project interview questions for human interviewers."""

    model_config = ConfigDict(
        extra="forbid",
    )

    technical_questions: list[str] = Field(
        default_factory=list,
        description="Role-specific technical questions targeting required skills and identified gaps.",
    )
    hr_questions: list[str] = Field(
        default_factory=list,
        description="Behavioral and HR questions grounded in the candidate's career history and experience.",
    )
    project_questions: list[str] = Field(
        default_factory=list,
        description="Deep-dive questions based on concrete projects mentioned in the candidate resume.",
    )

    @field_validator(
        "technical_questions",
        "hr_questions",
        "project_questions",
        mode="before",
    )
    @classmethod
    def validate_non_empty_question_lists(cls, value: object) -> list[str]:
        """Validate that question fields are lists of non-empty strings."""
        if value is None:
            return []
        if isinstance(value, (str, bytes)) or not isinstance(value, list):
            raise ValueError("Field must be a list of non-empty strings.")

        cleaned_questions: list[str] = []
        for item in value:
            if not isinstance(item, str):
                raise ValueError("All question entries must be strings.")
            stripped = item.strip()
            if not stripped:
                raise ValueError("Question entries must be non-empty strings.")
            cleaned_questions.append(stripped)
        return cleaned_questions
