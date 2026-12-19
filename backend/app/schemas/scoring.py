from typing import Literal

from pydantic import BaseModel, ConfigDict, Field, field_validator

CriterionName = Literal[
    "required_skills",
    "relevant_experience",
    "preferred_skills",
    "education",
    "certifications",
]

CriterionStatus = Literal[
    "met",
    "partial",
    "unmet",
    "not_required",
    "missing_candidate_data",
]

ScoringStatus = Literal[
    "scored",
    "needs_review",
    "insufficient_data",
]


class CriterionScore(BaseModel):
    """Deterministic score and audit details for a single evaluation criterion."""

    model_config = ConfigDict(
        extra="forbid",
    )

    name: CriterionName = Field(
        ...,
        description="Identifier of the evaluated recruitment criterion.",
    )
    configured_weight: float = Field(
        ...,
        ge=0.0,
        le=100.0,
        allow_inf_nan=False,
        description="Configured percentage weight before re-normalization.",
    )
    effective_weight: float = Field(
        ...,
        ge=0.0,
        le=100.0,
        allow_inf_nan=False,
        description="Applied percentage weight after excluding non-applicable criteria.",
    )
    raw_score: float | None = Field(
        default=None,
        ge=0.0,
        le=1.0,
        allow_inf_nan=False,
        description=(
            "Normalized criterion match score in [0.0, 1.0], or None if not "
            "applicable or candidate data is missing."
        ),
    )
    weighted_score: float = Field(
        default=0.0,
        ge=0.0,
        le=100.0,
        allow_inf_nan=False,
        description="Contribution of this criterion to overall_score (0.0 to 100.0).",
    )
    applicable: bool = Field(
        ...,
        description="Whether the job description specifies requirements for this criterion.",
    )
    status: CriterionStatus = Field(
        ...,
        description="Deterministic evaluation status for this criterion.",
    )
    requires_human_review: bool = Field(
        default=False,
        description="Whether missing or unverified candidate data requires human verification.",
    )
    details: str = Field(
        ...,
        min_length=1,
        description="Human-readable explanation of how this criterion score was computed.",
    )

    @field_validator("details")
    @classmethod
    def validate_non_blank_details(cls, value: str) -> str:
        cleaned = value.strip()
        if not cleaned:
            raise ValueError("details must not be blank.")
        return cleaned


class ScoreBreakdown(BaseModel):
    """Complete deterministic scoring output and audit trail for a candidate evaluation."""

    model_config = ConfigDict(
        extra="forbid",
    )

    overall_score: float | None = Field(
        default=None,
        ge=0.0,
        le=100.0,
        allow_inf_nan=False,
        description=(
            "Deterministic weighted fit score on a 0.0–100.0 scale computed across "
            "evaluated criteria, or None when insufficient evaluable data exists."
        ),
    )
    status: ScoringStatus = Field(
        ...,
        description="Overall scoring outcome status ('scored', 'needs_review', or 'insufficient_data').",
    )
    active_weight_total: float = Field(
        ...,
        ge=0.0,
        le=100.0,
        allow_inf_nan=False,
        description="Sum of configured_weight across all applicable job criteria, including missing-data criteria.",
    )
    evaluated_weight_total: float = Field(
        ...,
        ge=0.0,
        le=100.0,
        allow_inf_nan=False,
        description="Sum of configured_weight across applicable criteria that had verifiable candidate data.",
    )
    scoring_version: str = Field(
        ...,
        min_length=1,
        description="Version identifier of the deterministic scoring ruleset.",
    )
    criteria: list[CriterionScore] = Field(
        default_factory=list,
        description="Per-criterion deterministic scores, weights, statuses, and explanations.",
    )
    missing_data_notes: list[str] = Field(
        default_factory=list,
        description="Explicit notes identifying missing or unverified candidate/job data for human review.",
    )

    @field_validator("scoring_version")
    @classmethod
    def validate_scoring_version(cls, value: str) -> str:
        cleaned = value.strip()
        if not cleaned:
            raise ValueError("scoring_version must not be blank.")
        return cleaned
