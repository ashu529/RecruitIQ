from pydantic import BaseModel, ConfigDict, Field, field_validator


class CandidateMatchResult(BaseModel):
    """Structured evidence-based alignment between a job analysis and candidate resume."""

    model_config = ConfigDict(
        extra="forbid",
    )

    matching_required_skills: list[str] = Field(
        default_factory=list,
        description="Required job skills supported by evidence in the candidate resume.",
    )
    missing_required_skills: list[str] = Field(
        default_factory=list,
        description="Required job skills not evidenced in the candidate resume.",
    )
    matching_preferred_skills: list[str] = Field(
        default_factory=list,
        description="Preferred job skills supported by evidence in the candidate resume.",
    )
    relevant_experience_summary: str = Field(
        ...,
        min_length=1,
        description="Evidence-based summary of how candidate experience aligns with role requirements.",
    )
    education_match_summary: str = Field(
        ...,
        min_length=1,
        description="Evidence-based summary of candidate education alignment against job requirements.",
    )
    certification_match_summary: str = Field(
        ...,
        min_length=1,
        description="Evidence-based summary of candidate certification alignment against job requirements.",
    )
    matching_evidence: list[str] = Field(
        default_factory=list,
        description="Specific supporting quotes or facts grounded in the candidate resume.",
    )
    gaps: list[str] = Field(
        default_factory=list,
        description="Notable missing qualifications, unverified requirements, or experience gaps.",
    )

    @field_validator(
        "relevant_experience_summary",
        "education_match_summary",
        "certification_match_summary",
    )
    @classmethod
    def validate_required_summaries(cls, value: str) -> str:
        """Strip whitespace and reject blank summary fields."""
        cleaned = value.strip()
        if not cleaned:
            raise ValueError("Summary field must not be blank.")
        return cleaned

    @field_validator(
        "matching_required_skills",
        "missing_required_skills",
        "matching_preferred_skills",
        "matching_evidence",
        "gaps",
        mode="before",
    )
    @classmethod
    def validate_string_lists(cls, value: object) -> list[str]:
        """Validate list-of-strings fields, rejecting non-list or non-string entries."""
        if value is None:
            return []
        if isinstance(value, (str, bytes)) or not isinstance(value, list):
            raise ValueError("Field must be a list of strings.")

        cleaned_items: list[str] = []
        for item in value:
            if not isinstance(item, str):
                raise ValueError("All list entries must be strings.")
            stripped = item.strip()
            if stripped:
                cleaned_items.append(stripped)
        return cleaned_items
