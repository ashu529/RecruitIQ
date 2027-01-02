from typing import Any

from pydantic import BaseModel, ConfigDict, EmailStr, Field, field_validator


def _normalize_optional_text(value: object) -> object:
    """Trim whitespace on optional string fields and map blank strings to None."""
    if isinstance(value, str):
        stripped = value.strip()
        return stripped if stripped else None
    return value


class ResumeExtraction(BaseModel):
    """Structured candidate fields extracted by the Resume Parser LLM agent."""

    model_config = ConfigDict(
        extra="forbid",
    )

    full_name: str | None = Field(default=None, max_length=255)
    email: EmailStr | None = None
    phone: str | None = Field(default=None, max_length=50)
    skills: list[str] = Field(default_factory=list)
    education: list[str] = Field(default_factory=list)
    experience: list[str] = Field(default_factory=list)
    projects: list[str] = Field(default_factory=list)
    certifications: list[str] = Field(default_factory=list)
    total_experience_years: float | None = Field(
        default=None,
        ge=0.0,
        le=80.0,
        allow_inf_nan=False,
    )

    @field_validator("full_name", "email", "phone", mode="before")
    @classmethod
    def clean_optional_strings(cls, value: object) -> object:
        """Convert blank optional string fields to None before type validation."""
        return _normalize_optional_text(value)

    @field_validator(
        "skills",
        "education",
        "experience",
        "projects",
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

    @field_validator("total_experience_years", mode="before")
    @classmethod
    def reject_bool_experience_years(cls, value: object) -> Any:
        """Reject boolean values before numeric float validation."""
        if isinstance(value, bool):
            raise ValueError("total_experience_years must be a number, not a boolean.")
        return value


class ResumeData(ResumeExtraction):
    """Structured representation of parsed resume content and original raw text."""

    filename: str = Field(..., min_length=1, max_length=255)
    raw_text: str = Field(..., min_length=1)

    @field_validator("filename")
    @classmethod
    def validate_filename(cls, value: str) -> str:
        """Ensure filename is non-blank after stripping surrounding whitespace."""
        cleaned = value.strip()
        if not cleaned:
            raise ValueError("filename must not be blank.")
        return cleaned

    @field_validator("raw_text")
    @classmethod
    def validate_raw_text_non_blank(cls, value: str) -> str:
        """Require non-whitespace content while keeping raw_text completely intact."""
        if not value.strip():
            raise ValueError("raw_text must contain non-whitespace content.")
        return value
