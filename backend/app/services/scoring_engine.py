import re
from collections.abc import Sequence

from app.schemas.candidate_match import CandidateMatchResult
from app.schemas.job_analysis import JobAnalysisResult
from app.schemas.resume import ResumeData
from app.schemas.scoring import CriterionName, CriterionScore, ScoreBreakdown

SCORING_VERSION = "1.0.0"

CRITERION_WEIGHTS: dict[CriterionName, float] = {
    "required_skills": 45.0,
    "relevant_experience": 25.0,
    "preferred_skills": 15.0,
    "education": 10.0,
    "certifications": 5.0,
}

_WHITESPACE_RE = re.compile(r"\s+")
_PUNCT_STRIP_RE = re.compile(r"^[\s.,;:()\[\]{}\-_/]+|[\s.,;:()\[\]{}\-_/]+$")
_NON_WORD_EXCEPT_TECH_RE = re.compile(r"[^\w\s+#.]")

_DEGREE_TIER_ALIASES: dict[str, str] = {
    "associate": "associate",
    "associates": "associate",
    "aa": "associate",
    "as": "associate",
    "aas": "associate",
    "bachelor": "bachelor",
    "bachelors": "bachelor",
    "bs": "bachelor",
    "bsc": "bachelor",
    "ba": "bachelor",
    "be": "bachelor",
    "beng": "bachelor",
    "btech": "bachelor",
    "master": "master",
    "masters": "master",
    "ms": "master",
    "msc": "master",
    "ma": "master",
    "me": "master",
    "meng": "master",
    "mtech": "master",
    "mba": "master",
    "phd": "doctorate",
    "doctorate": "doctorate",
    "doctoral": "doctorate",
    "dphil": "doctorate",
}

_EDUCATION_STOPWORDS = frozenset(
    {
        "a",
        "an",
        "and",
        "degree",
        "degrees",
        "diploma",
        "discipline",
        "equivalent",
        "field",
        "in",
        "of",
        "or",
        "preferred",
        "related",
        "required",
        "relevant",
        "similar",
        "the",
        "with",
    }
)


def normalize_text(value: str) -> str:
    """Normalize text deterministically: lowercase, trim, and collapse internal whitespace."""
    cleaned = _WHITESPACE_RE.sub(" ", value.strip().lower())
    return cleaned


def _dedupe_normalized(items: Sequence[str]) -> list[tuple[str, str]]:
    """Return (original_trimmed, normalized) pairs deduplicated by normalized value."""
    seen: set[str] = set()
    result: list[tuple[str, str]] = []
    for item in items:
        original = item.strip()
        norm = _PUNCT_STRIP_RE.sub("", normalize_text(original))
        if norm and norm not in seen:
            seen.add(norm)
            result.append((original, norm))
    return result


def _normalize_education_tokens(text: str) -> tuple[set[str], set[str]]:
    """Extract canonical degree tiers and meaningful field tokens from an education entry."""
    cleaned = normalize_text(text).replace(".", "")
    cleaned = _NON_WORD_EXCEPT_TECH_RE.sub(" ", cleaned)
    raw_tokens = [tok for tok in cleaned.split() if tok]

    tiers: set[str] = set()
    domain_tokens: set[str] = set()
    for token in raw_tokens:
        if token in _DEGREE_TIER_ALIASES:
            tiers.add(_DEGREE_TIER_ALIASES[token])
        elif token not in _EDUCATION_STOPWORDS:
            domain_tokens.add(token)

    return tiers, domain_tokens


def _normalize_certification_phrase(text: str) -> str:
    """Normalize certification text by stripping punctuation separators and extra spaces."""
    cleaned = _NON_WORD_EXCEPT_TECH_RE.sub(" ", normalize_text(text))
    return _WHITESPACE_RE.sub(" ", cleaned).strip()


def _score_skills_criterion(
    *,
    name: CriterionName,
    configured_weight: float,
    job_skills: Sequence[str],
    resume_skills: Sequence[str],
    candidate_match: CandidateMatchResult | None,
    missing_notes: list[str],
) -> tuple[CriterionName, float, float | None, bool, str, bool, str]:
    """Score required or preferred skills strictly from JobAnalysisResult and ResumeData."""
    unique_job_skills = _dedupe_normalized(job_skills)
    if not unique_job_skills:
        return (
            name,
            configured_weight,
            None,
            False,
            "not_required",
            False,
            f"No {name.replace('_', ' ')} specified in job requirements.",
        )

    unique_resume_skills = _dedupe_normalized(resume_skills)
    if not unique_resume_skills:
        label = name.replace("_", " ")
        missing_notes.append(
            f"Candidate resume has no structured skills listed to verify {label}; human review required."
        )
        return (
            name,
            configured_weight,
            None,
            True,
            "missing_candidate_data",
            True,
            f"Job specifies {len(unique_job_skills)} {label}, but ResumeData.skills is empty.",
        )

    resume_skill_set = {norm for _, norm in unique_resume_skills}
    matched = [orig for orig, norm in unique_job_skills if norm in resume_skill_set]
    unmatched = [orig for orig, norm in unique_job_skills if norm not in resume_skill_set]
    raw_score = len(matched) / len(unique_job_skills)

    if len(matched) == len(unique_job_skills):
        status = "met"
    elif matched:
        status = "partial"
    else:
        status = "unmet"

    details = (
        f"Matched {len(matched)} of {len(unique_job_skills)} {name.replace('_', ' ')}"
        f" (matched: {', '.join(matched) if matched else 'none'}; "
        f"missing: {', '.join(unmatched) if unmatched else 'none'})."
    )
    if candidate_match is not None and unmatched:
        evidence_list = (
            candidate_match.matching_required_skills
            if name == "required_skills"
            else candidate_match.matching_preferred_skills
        )
        if evidence_list:
            details += (
                " Supporting matcher context noted: "
                f"{', '.join(evidence_list)}."
            )

    return (name, configured_weight, raw_score, True, status, False, details)


def _score_experience_criterion(
    *,
    configured_weight: float,
    minimum_experience_years: float | None,
    total_experience_years: float | None,
    resume_experience_entries: Sequence[str],
    candidate_match: CandidateMatchResult | None,
    missing_notes: list[str],
) -> tuple[CriterionName, float, float | None, bool, str, bool, str]:
    """Score experience using minimum_experience_years and total_experience_years."""
    if minimum_experience_years is None:
        return (
            "relevant_experience",
            configured_weight,
            None,
            False,
            "not_required",
            False,
            "No minimum experience years specified in job requirements.",
        )

    if minimum_experience_years == 0.0:
        if total_experience_years is None:
            return (
                "relevant_experience",
                configured_weight,
                1.0,
                True,
                "met",
                False,
                "Job requires 0.0 minimum years of experience; baseline requirement satisfied.",
            )
        return (
            "relevant_experience",
            configured_weight,
            1.0,
            True,
            "met",
            False,
            f"Candidate has {total_experience_years:g} years against 0.0 minimum required.",
        )

    if total_experience_years is None:
        has_entries = any(entry.strip() for entry in resume_experience_entries)
        if has_entries:
            note = (
                "Candidate total_experience_years is missing although experience entries exist; "
                "human review required to verify tenure against "
                f"{minimum_experience_years:g} year requirement."
            )
        else:
            note = (
                "Candidate total_experience_years is missing and no experience entries were parsed; "
                "human review required."
            )
        missing_notes.append(note)
        details = (
            f"Job requires {minimum_experience_years:g} years of experience, "
            "but ResumeData.total_experience_years is missing."
        )
        if candidate_match is not None and candidate_match.relevant_experience_summary:
            details += (
                " Supporting matcher summary: "
                f"{candidate_match.relevant_experience_summary}"
            )
        return (
            "relevant_experience",
            configured_weight,
            None,
            True,
            "missing_candidate_data",
            True,
            details,
        )

    raw_score = min(total_experience_years / minimum_experience_years, 1.0)
    if total_experience_years >= minimum_experience_years:
        status = "met"
    elif total_experience_years > 0.0:
        status = "partial"
    else:
        status = "unmet"

    details = (
        f"Candidate reports {total_experience_years:g} years of experience "
        f"against {minimum_experience_years:g} required years "
        f"(raw ratio {raw_score:.4f})."
    )
    return ("relevant_experience", configured_weight, raw_score, True, status, False, details)


def _score_education_criterion(
    *,
    configured_weight: float,
    job_education: Sequence[str],
    resume_education: Sequence[str],
    candidate_match: CandidateMatchResult | None,
    missing_notes: list[str],
) -> tuple[CriterionName, float, float | None, bool, str, bool, str]:
    """Score education using exact normalized substring or tier+domain token matching."""
    unique_reqs = _dedupe_normalized(job_education)
    if not unique_reqs:
        return (
            "education",
            configured_weight,
            None,
            False,
            "not_required",
            False,
            "No education requirements specified in job posting.",
        )

    unique_cand = _dedupe_normalized(resume_education)
    if not unique_cand:
        missing_notes.append(
            "Candidate education history is empty; human review required to verify education requirements."
        )
        details = (
            f"Job specifies {len(unique_reqs)} education requirement(s), "
            "but ResumeData.education is empty."
        )
        if candidate_match is not None and candidate_match.education_match_summary:
            details += (
                f" Supporting matcher summary: {candidate_match.education_match_summary}"
            )
        return (
            "education",
            configured_weight,
            None,
            True,
            "missing_candidate_data",
            True,
            details,
        )

    cand_parsed = [
        (norm, *_normalize_education_tokens(orig)) for orig, norm in unique_cand
    ]

    matched_reqs: list[str] = []
    unmatched_reqs: list[str] = []
    for orig_req, norm_req in unique_reqs:
        req_tiers, req_tokens = _normalize_education_tokens(orig_req)
        is_matched = False
        for cand_norm, cand_tiers, cand_tokens in cand_parsed:
            if norm_req in cand_norm:
                is_matched = True
                break
            tier_ok = not req_tiers or bool(req_tiers & cand_tiers)
            tokens_ok = not req_tokens or req_tokens.issubset(cand_tokens)
            if (req_tiers or req_tokens) and tier_ok and tokens_ok:
                is_matched = True
                break

        if is_matched:
            matched_reqs.append(orig_req)
        else:
            unmatched_reqs.append(orig_req)

    raw_score = len(matched_reqs) / len(unique_reqs)
    if len(matched_reqs) == len(unique_reqs):
        status = "met"
    elif matched_reqs:
        status = "partial"
    else:
        status = "unmet"

    details = (
        f"Matched {len(matched_reqs)} of {len(unique_reqs)} education requirement(s) "
        f"(matched: {', '.join(matched_reqs) if matched_reqs else 'none'}; "
        f"unmatched: {', '.join(unmatched_reqs) if unmatched_reqs else 'none'})."
    )
    return ("education", configured_weight, raw_score, True, status, False, details)


def _score_certifications_criterion(
    *,
    configured_weight: float,
    job_certifications: Sequence[str],
    resume_certifications: Sequence[str],
    candidate_match: CandidateMatchResult | None,
    missing_notes: list[str],
) -> tuple[CriterionName, float, float | None, bool, str, bool, str]:
    """Score certifications using normalized phrase matching without equivalence assumptions."""
    unique_reqs = _dedupe_normalized(job_certifications)
    if not unique_reqs:
        return (
            "certifications",
            configured_weight,
            None,
            False,
            "not_required",
            False,
            "No certifications specified in job requirements.",
        )

    unique_cand = _dedupe_normalized(resume_certifications)
    if not unique_cand:
        missing_notes.append(
            "Candidate certifications list is empty; human review required to verify required certifications."
        )
        details = (
            f"Job specifies {len(unique_reqs)} certification(s), "
            "but ResumeData.certifications is empty."
        )
        if candidate_match is not None and candidate_match.certification_match_summary:
            details += (
                " Supporting matcher summary: "
                f"{candidate_match.certification_match_summary}"
            )
        return (
            "certifications",
            configured_weight,
            None,
            True,
            "missing_candidate_data",
            True,
            details,
        )

    cand_phrases = [_normalize_certification_phrase(orig) for orig, _ in unique_cand]
    matched_certs: list[str] = []
    unmatched_certs: list[str] = []

    for orig_req, _ in unique_reqs:
        req_phrase = _normalize_certification_phrase(orig_req)
        is_matched = any(
            req_phrase == cand_phrase
            or f" {req_phrase} " in f" {cand_phrase} "
            for cand_phrase in cand_phrases
            if req_phrase
        )
        if is_matched:
            matched_certs.append(orig_req)
        else:
            unmatched_certs.append(orig_req)

    raw_score = len(matched_certs) / len(unique_reqs)
    if len(matched_certs) == len(unique_reqs):
        status = "met"
    elif matched_certs:
        status = "partial"
    else:
        status = "unmet"

    details = (
        f"Matched {len(matched_certs)} of {len(unique_reqs)} certification(s) "
        f"(matched: {', '.join(matched_certs) if matched_certs else 'none'}; "
        f"unmatched: {', '.join(unmatched_certs) if unmatched_certs else 'none'})."
    )
    return ("certifications", configured_weight, raw_score, True, status, False, details)


def calculate_candidate_score(
    job_analysis: JobAnalysisResult,
    resume_data: ResumeData,
    candidate_match: CandidateMatchResult | None = None,
) -> ScoreBreakdown:
    """Compute a deterministic, explainable fit score from validated job and resume schemas."""
    if not isinstance(job_analysis, JobAnalysisResult):
        raise TypeError("job_analysis must be a JobAnalysisResult instance.")
    if not isinstance(resume_data, ResumeData):
        raise TypeError("resume_data must be a ResumeData instance.")
    if candidate_match is not None and not isinstance(candidate_match, CandidateMatchResult):
        raise TypeError("candidate_match must be a CandidateMatchResult instance or None.")

    missing_notes: list[str] = []

    raw_criteria = [
        _score_skills_criterion(
            name="required_skills",
            configured_weight=CRITERION_WEIGHTS["required_skills"],
            job_skills=job_analysis.required_skills,
            resume_skills=resume_data.skills,
            candidate_match=candidate_match,
            missing_notes=missing_notes,
        ),
        _score_experience_criterion(
            configured_weight=CRITERION_WEIGHTS["relevant_experience"],
            minimum_experience_years=job_analysis.minimum_experience_years,
            total_experience_years=resume_data.total_experience_years,
            resume_experience_entries=resume_data.experience,
            candidate_match=candidate_match,
            missing_notes=missing_notes,
        ),
        _score_skills_criterion(
            name="preferred_skills",
            configured_weight=CRITERION_WEIGHTS["preferred_skills"],
            job_skills=job_analysis.preferred_skills,
            resume_skills=resume_data.skills,
            candidate_match=candidate_match,
            missing_notes=missing_notes,
        ),
        _score_education_criterion(
            configured_weight=CRITERION_WEIGHTS["education"],
            job_education=job_analysis.education_requirements,
            resume_education=resume_data.education,
            candidate_match=candidate_match,
            missing_notes=missing_notes,
        ),
        _score_certifications_criterion(
            configured_weight=CRITERION_WEIGHTS["certifications"],
            job_certifications=job_analysis.certifications,
            resume_certifications=resume_data.certifications,
            candidate_match=candidate_match,
            missing_notes=missing_notes,
        ),
    ]

    active_weight_total = sum(
        configured_weight
        for _, configured_weight, _, applicable, _, _, _ in raw_criteria
        if applicable
    )
    evaluated_weight_total = sum(
        configured_weight
        for _, configured_weight, raw_score, applicable, status, _, _ in raw_criteria
        if applicable and status != "missing_candidate_data" and raw_score is not None
    )
    missing_criteria_names = [
        name
        for name, _, _, applicable, status, _, _ in raw_criteria
        if applicable and status == "missing_candidate_data"
    ]

    if active_weight_total == 0.0:
        missing_notes.append(
            "No scorable criteria (skills, minimum experience, education, or certifications) "
            "were specified in the job analysis; deterministic scoring cannot compute a fit score."
        )
        criteria_models = [
            CriterionScore(
                name=name,
                configured_weight=configured_weight,
                effective_weight=0.0,
                raw_score=None,
                weighted_score=0.0,
                applicable=applicable,
                status=status,  # type: ignore[arg-type]
                requires_human_review=requires_review,
                details=details,
            )
            for name, configured_weight, _, applicable, status, requires_review, details in raw_criteria
        ]
        return ScoreBreakdown(
            overall_score=None,
            status="insufficient_data",
            active_weight_total=0.0,
            evaluated_weight_total=0.0,
            scoring_version=SCORING_VERSION,
            criteria=criteria_models,
            missing_data_notes=missing_notes,
        )

    if evaluated_weight_total == 0.0:
        missing_notes.append(
            f"All applicable job criteria ({active_weight_total:g}% configured weight) lack "
            f"verifiable candidate data ({', '.join(missing_criteria_names)}); "
            "insufficient data to compute a deterministic score."
        )
        criteria_models = [
            CriterionScore(
                name=name,
                configured_weight=configured_weight,
                effective_weight=0.0,
                raw_score=None,
                weighted_score=0.0,
                applicable=applicable,
                status=status,  # type: ignore[arg-type]
                requires_human_review=requires_review,
                details=details,
            )
            for name, configured_weight, _, applicable, status, requires_review, details in raw_criteria
        ]
        return ScoreBreakdown(
            overall_score=None,
            status="insufficient_data",
            active_weight_total=round(active_weight_total, 2),
            evaluated_weight_total=0.0,
            scoring_version=SCORING_VERSION,
            criteria=criteria_models,
            missing_data_notes=missing_notes,
        )

    criteria_models: list[CriterionScore] = []
    exact_weighted_sum = 0.0

    for name, configured_weight, raw_score, applicable, status, requires_review, details in raw_criteria:
        if not applicable or status == "missing_candidate_data" or raw_score is None:
            effective_weight = 0.0
            weighted_score = 0.0
            recorded_raw_score = None
        else:
            effective_weight = (configured_weight / evaluated_weight_total) * 100.0
            weighted_contribution = raw_score * effective_weight
            exact_weighted_sum += weighted_contribution
            weighted_score = round(weighted_contribution, 2)
            effective_weight = round(effective_weight, 2)
            recorded_raw_score = round(raw_score, 4)

        criteria_models.append(
            CriterionScore(
                name=name,
                configured_weight=configured_weight,
                effective_weight=effective_weight,
                raw_score=recorded_raw_score,
                weighted_score=weighted_score,
                applicable=applicable,
                status=status,  # type: ignore[arg-type]
                requires_human_review=requires_review,
                details=details,
            )
        )

    overall_score = round(min(max(exact_weighted_sum, 0.0), 100.0), 2)
    if missing_criteria_names:
        overall_status = "needs_review"
        missing_notes.append(
            f"Score computed across {evaluated_weight_total:g}% of {active_weight_total:g}% "
            f"applicable job criteria weight (missing candidate data: "
            f"{', '.join(missing_criteria_names)}); human review required."
        )
    else:
        overall_status = "scored"

    return ScoreBreakdown(
        overall_score=overall_score,
        status=overall_status,
        active_weight_total=round(active_weight_total, 2),
        evaluated_weight_total=round(evaluated_weight_total, 2),
        scoring_version=SCORING_VERSION,
        criteria=criteria_models,
        missing_data_notes=missing_notes,
    )
