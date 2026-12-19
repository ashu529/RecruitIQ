from typing import Literal

from pydantic import BaseModel, ConfigDict, Field, field_validator

RecommendationLabel = Literal["Strong Match", "Potential Match", "Weak Match"]


class CandidateEvaluation(BaseModel):
    """Qualitative, evidence-based evaluation of a candidate against job requirements."""

    model_config = ConfigDict(
        extra="forbid",
    )

    overall_assessment: str = Field(
        ...,
        min_length=1,
        description="Balanced qualitative overview of candidate suitability for the role.",
    )
    strengths: list[str] = Field(
        default_factory=list,
        description="Verified candidate strengths supported by resume and matching evidence.",
    )
    weaknesses: list[str] = Field(
        default_factory=list,
        description="Identified gaps, missing criteria, or areas requiring clarification.",
    )
    experience_assessment: str = Field(
        ...,
        min_length=1,
        description="Qualitative assessment of the candidate's relevant work experience.",
    )
    technical_assessment: str = Field(
        ...,
        min_length=1,
        description="Qualitative assessment of technical and domain skill alignment.",
    )
    education_assessment: str = Field(
        ...,
        min_length=1,
        description="Qualitative assessment of academic background alignment.",
    )
    certification_assessment: str = Field(
        ...,
        min_length=1,
        description="Qualitative assessment of relevant professional certifications.",
    )
    recommendation: RecommendationLabel = Field(
        ...,
        description=(
            "Qualitative alignment tier for human review: "
            "'Strong Match', 'Potential Match', or 'Weak Match'."
        ),
    )

    @field_validator(
        "overall_assessment",
        "experience_assessment",
        "technical_assessment",
        "education_assessment",
        "certification_assessment",
    )
    @classmethod
    def validate_required_assessments(cls, value: str) -> str:
        """Strip surrounding whitespace and reject blank assessment text."""
        cleaned = value.strip()
        if not cleaned:
            raise ValueError("Assessment field must not be blank.")
        return cleaned

    @field_validator("recommendation", mode="before")
    @classmethod
    def strip_recommendation(cls, value: object) -> object:
        """Strip surrounding whitespace before Literal recommendation validation."""
        if isinstance(value, str):
            return value.strip()
        return value

    @field_validator("strengths", "weaknesses", mode="before")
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
