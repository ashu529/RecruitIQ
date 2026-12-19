from typing import Literal

from pydantic import BaseModel, ConfigDict, Field, field_validator


def _normalize_optional_text(value: object) -> object:
    """Trim whitespace on optional string fields and map blank strings to None."""
    if isinstance(value, str):
        stripped = value.strip()
        return stripped if stripped else None
    return value


class RecruitmentReport(BaseModel):
    """Consolidated human-review recruitment report synthesized from agent outputs."""

    model_config = ConfigDict(
        extra="forbid",
    )

    job_title: str = Field(
        ...,
        min_length=1,
        max_length=255,
        description="Target role title from the job analysis.",
    )
    candidate_name: str | None = Field(
        default=None,
        max_length=255,
        description="Candidate full name if available from the parsed resume, otherwise None.",
    )
    executive_summary: str = Field(
        ...,
        min_length=1,
        description="Concise, evidence-backed summary of candidate fit for human reviewers.",
    )
    key_strengths: list[str] = Field(
        default_factory=list,
        description="Primary verified strengths aligned with job requirements.",
    )
    identified_gaps: list[str] = Field(
        default_factory=list,
        description="Key missing requirements or experience gaps identified during evaluation.",
    )
    evaluation_recommendation: Literal[
        "Strong Match",
        "Potential Match",
        "Weak Match",
    ] = Field(
        ...,
        description=(
            "Qualitative alignment tier preserved from candidate evaluation: "
            "'Strong Match', 'Potential Match', or 'Weak Match'."
        ),
    )
    interview_focus_areas: list[str] = Field(
        default_factory=list,
        description="Priority topics for human interviewers based on gaps and tailored questions.",
    )
    recruiter_notes: list[str] = Field(
        default_factory=list,
        description="Additional factual observations or verification reminders for recruiters.",
    )

    @field_validator("job_title", "executive_summary")
    @classmethod
    def validate_required_strings(cls, value: str) -> str:
        """Strip surrounding whitespace and reject blank required strings."""
        cleaned = value.strip()
        if not cleaned:
            raise ValueError("Required string field must not be blank.")
        return cleaned

    @field_validator("candidate_name", mode="before")
    @classmethod
    def clean_optional_candidate_name(cls, value: object) -> object:
        """Trim candidate_name and convert blank strings to None."""
        return _normalize_optional_text(value)

    @field_validator("evaluation_recommendation", mode="before")
    @classmethod
    def strip_recommendation(cls, value: object) -> object:
        """Trim surrounding whitespace before Literal validation."""
        if isinstance(value, str):
            return value.strip()
        return value

    @field_validator(
        "key_strengths",
        "identified_gaps",
        "interview_focus_areas",
        "recruiter_notes",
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
