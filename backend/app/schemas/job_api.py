from datetime import datetime
from uuid import UUID

from pydantic import BaseModel, ConfigDict, Field, field_validator

from app.schemas.job_analysis import JobAnalysisResult


class JobCreateRequest(BaseModel):
    """Request payload for creating and analyzing a new job posting."""

    model_config = ConfigDict(
        extra="forbid",
    )

    title: str = Field(
        ...,
        min_length=1,
        max_length=255,
        description="Title of the job posting.",
    )
    description: str = Field(
        ...,
        min_length=1,
        description="Full text description of the job posting.",
    )

    @field_validator("title", "description")
    @classmethod
    def validate_non_blank(cls, value: str) -> str:
        cleaned = value.strip()
        if not cleaned:
            raise ValueError("Field must not be blank.")
        return cleaned


class JobResponse(BaseModel):
    """API response schema representing a persisted job posting."""

    model_config = ConfigDict(
        from_attributes=True,
    )

    id: UUID = Field(..., description="Unique identifier of the job posting.")
    title: str = Field(..., description="Title of the job posting.")
    description: str = Field(..., description="Full job description text.")
    required_skills: list[str] = Field(
        default_factory=list,
        description="Required skills extracted or stored for the job posting.",
    )
    analysis: JobAnalysisResult | None = Field(
        default=None,
        description="Structured job analysis produced by Agent 1, if available.",
    )
    created_at: datetime = Field(..., description="Timestamp when the job was created.")
    updated_at: datetime = Field(..., description="Timestamp when the job was last updated.")
