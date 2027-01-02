import pytest
from pydantic import ValidationError

from app.schemas.resume import ResumeData, ResumeExtraction


def test_resume_data_valid_full_payload() -> None:
    raw = "  Jane Doe\nSenior Backend Engineer\nPython, FastAPI, PostgreSQL  \n"
    data = ResumeData(
        filename="  jane_doe_resume.pdf  ",
        full_name="  Jane Doe  ",
        email="jane.doe@example.com",
        phone=" +1 (555) 123-4567 ",
        skills=[" Python ", "FastAPI", " ", "PostgreSQL"],
        education=["B.S. Computer Science, State University"],
        experience=["Senior Backend Engineer at Acme (2021-2026)"],
        projects=["RecruitIQ – AI Recruitment Assistant"],
        certifications=["AWS Certified Developer"],
        total_experience_years=5.5,
        raw_text=raw,
    )

    assert data.filename == "jane_doe_resume.pdf"
    assert data.full_name == "Jane Doe"
    assert str(data.email) == "jane.doe@example.com"
    assert data.phone == "+1 (555) 123-4567"
    assert data.skills == ["Python", "FastAPI", "PostgreSQL"]
    assert data.education == ["B.S. Computer Science, State University"]
    assert data.experience == ["Senior Backend Engineer at Acme (2021-2026)"]
    assert data.projects == ["RecruitIQ – AI Recruitment Assistant"]
    assert data.certifications == ["AWS Certified Developer"]
    assert data.total_experience_years == 5.5
    assert data.raw_text == raw


def test_resume_data_optional_fields_and_default_lists() -> None:
    first = ResumeData(filename="resume_1.pdf", raw_text="Sample resume text")
    second = ResumeData(
        filename="resume_2.pdf",
        full_name="   ",
        email="",
        phone="  ",
        skills=None,
        raw_text="Another resume text",
    )

    assert first.full_name is None
    assert first.email is None
    assert first.phone is None
    assert first.total_experience_years is None
    assert first.skills == []
    assert first.education == []
    assert first.experience == []
    assert first.projects == []
    assert first.certifications == []

    # Default lists must not share mutable state across instances.
    first.skills.append("Python")
    assert second.skills == []
    assert second.full_name is None
    assert second.email is None
    assert second.phone is None


def test_resume_data_preserves_raw_text_intact() -> None:
    raw = "\n\t  Page 1 Header  \n\f\n  Skills: C++ / .NET \n\n  "
    data = ResumeData(filename="cv.pdf", raw_text=raw)

    assert data.raw_text == raw


@pytest.mark.parametrize(
    "invalid_kwargs",
    [
        {"filename": "", "raw_text": "Valid text"},
        {"filename": "   ", "raw_text": "Valid text"},
        {"filename": "cv.pdf", "raw_text": ""},
        {"filename": "cv.pdf", "raw_text": "   \n\t  "},
        {"filename": "cv.pdf", "raw_text": "Valid text", "email": "not-an-email"},
        {"filename": "cv.pdf", "raw_text": "Valid text", "skills": "Python"},
        {"filename": "cv.pdf", "raw_text": "Valid text", "skills": ["Python", 123]},
        {"filename": "cv.pdf", "raw_text": "Valid text", "experience": {"role": "Dev"}},
        {"filename": "cv.pdf", "raw_text": "Valid text", "total_experience_years": -0.5},
        {"filename": "cv.pdf", "raw_text": "Valid text", "total_experience_years": 95.0},
        {"filename": "cv.pdf", "raw_text": "Valid text", "total_experience_years": float("nan")},
        {"filename": "cv.pdf", "raw_text": "Valid text", "total_experience_years": True},
        {"filename": "cv.pdf", "raw_text": "Valid text", "unexpected_field": "nope"},
    ],
)
def test_resume_data_rejects_invalid_values_and_types(invalid_kwargs: dict) -> None:
    with pytest.raises(ValidationError):
        ResumeData(**invalid_kwargs)


def test_resume_extraction_valid_defaults_and_forbids_extra_fields() -> None:
    extracted = ResumeExtraction(
        full_name="  Jane Doe  ",
        email="jane.doe@example.com",
        phone=" +1-555-0100 ",
        skills=[" Python ", "FastAPI", " "],
        total_experience_years=4.5,
    )

    assert extracted.full_name == "Jane Doe"
    assert str(extracted.email) == "jane.doe@example.com"
    assert extracted.phone == "+1-555-0100"
    assert extracted.skills == ["Python", "FastAPI"]
    assert extracted.education == []
    assert extracted.experience == []
    assert extracted.projects == []
    assert extracted.certifications == []
    assert extracted.total_experience_years == 4.5

    empty_extraction = ResumeExtraction()
    assert empty_extraction.full_name is None
    assert empty_extraction.skills == []

    for forbidden_key in ("filename", "raw_text", "unexpected"):
        with pytest.raises(ValidationError):
            ResumeExtraction(**{forbidden_key: "value"})
