from typing import Any

from pydantic import BaseModel, ConfigDict, Field, field_validator


def _normalize_optional_text(value: object) -> object:
    """Trim whitespace on optional string fields and map blank strings to None."""
    if isinstance(value, str):
        stripped = value.strip()
        return stripped if stripped else None
    return value


class JobAnalysisResult(BaseModel):
    """Structured job requirements extracted from a raw job description."""

    model_config = ConfigDict(
        extra="forbid",
    )

    job_title: str = Field(
        ...,
        min_length=1,
        max_length=255,
        description="Normalized title of the target role.",
    )
    job_summary: str = Field(
        ...,
        min_length=1,
        description="Concise summary of the role's purpose and scope.",
    )
    responsibilities: list[str] = Field(
        default_factory=list,
        description="Key day-to-day duties and expectations for the role.",
    )
    required_skills: list[str] = Field(
        default_factory=list,
        description="Mandatory technical and domain skills required for the role.",
    )
    preferred_skills: list[str] = Field(
        default_factory=list,
        description="Optional or nice-to-have skills that strengthen a candidate profile.",
    )
    minimum_experience_years: float | None = Field(
        default=None,
        ge=0.0,
        le=50.0,
        allow_inf_nan=False,
        description="Minimum years of relevant experience stated in the job posting.",
    )
    education_requirements: list[str] = Field(
        default_factory=list,
        description="Required or preferred degrees and academic backgrounds.",
    )
    certifications: list[str] = Field(
        default_factory=list,
        description="Required or preferred professional certifications.",
    )
    seniority_level: str | None = Field(
        default=None,
        max_length=100,
        description="Target seniority level (for example, Junior, Mid-level, Senior, Lead).",
    )
    employment_type: str | None = Field(
        default=None,
        max_length=100,
        description="Employment arrangement (for example, Full-time, Part-time, Contract).",
    )

    @field_validator("job_title", "job_summary")
    @classmethod
    def validate_required_text(cls, value: str) -> str:
        """Strip surrounding whitespace and ensure required text fields are non-blank."""
        cleaned = value.strip()
        if not cleaned:
            raise ValueError("Field must not be blank.")
        return cleaned

    @field_validator("seniority_level", "employment_type", mode="before")
    @classmethod
    def clean_optional_strings(cls, value: object) -> object:
        """Trim optional text fields and map empty strings to None."""
        return _normalize_optional_text(value)

    @field_validator(
        "responsibilities",
        "required_skills",
        "preferred_skills",
        "education_requirements",
        "certifications",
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

    @field_validator("minimum_experience_years", mode="before")
    @classmethod
    def reject_bool_experience_years(cls, value: object) -> Any:
        """Reject boolean values before numeric float validation."""
        if isinstance(value, bool):
            raise ValueError("minimum_experience_years must be a number, not a boolean.")
        return value
