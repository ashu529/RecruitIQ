import pytest

from app.services.resume_parser import PAGE_BREAK_DELIMITER
from app.services.text_cleaner import (
    EmptyResumeTextError,
    TextCleaningError,
    clean_resume_text,
)


def test_clean_resume_text_normalizes_whitespace_tabs_and_blank_lines() -> None:
    raw = (
        "   SUMMARY   \r\n"
        "\tSenior\t\tBackend   Engineer\t \r\n\r\n\r\n\r\n"
        "EXPERIENCE\r"
        "  • Built   FastAPI   APIs\t\tfor   hiring  workflows  \n\n\n\n"
        "  • Managed   PostgreSQL\u00a0clusters   "
    )

    cleaned = clean_resume_text(raw)

    assert cleaned == (
        "SUMMARY\n"
        "Senior Backend Engineer\n\n"
        "EXPERIENCE\n"
        "• Built FastAPI APIs for hiring workflows\n\n"
        "• Managed PostgreSQL clusters"
    )


def test_clean_resume_text_normalizes_unicode_safely() -> None:
    raw = (
        "\ufeffJosé\u00a0Müller\n"
        "Workﬂow & Proﬁle: ２０２４\n"
        "En\u00adgi\u200bneer – Full\u200cStack"
    )

    cleaned = clean_resume_text(raw)

    assert "José Müller" in cleaned
    assert "Workflow & Profile: 2024" in cleaned
    assert "Engineer – FullStack" in cleaned


def test_clean_resume_text_preserves_technical_terms_dates_emails_phones_and_headings() -> None:
    raw = (
        "  CONTACT  \n"
        "Email: jane.doe+backend@example-corp.co.uk | Phone: +1 (555) 234-5678\n\n"
        "TECHNICAL SKILLS\n"
        "C++, C#, .NET 8, Node.js, React.js, FastAPI, PostgreSQL, CI/CD, AWS (EC2/S3)\n\n"
        "WORK EXPERIENCE\n"
        "Staff Engineer | Acme Corp | Jan 2021 – Present (2021-01 - 2026-12)"
    )

    cleaned = clean_resume_text(raw)

    assert "jane.doe+backend@example-corp.co.uk" in cleaned
    assert "+1 (555) 234-5678" in cleaned
    assert "C++, C#, .NET 8, Node.js, React.js, FastAPI, PostgreSQL, CI/CD, AWS (EC2/S3)" in cleaned
    assert "Jan 2021 – Present (2021-01 - 2026-12)" in cleaned
    assert "CONTACT" in cleaned
    assert "TECHNICAL SKILLS" in cleaned
    assert "WORK EXPERIENCE" in cleaned


def test_clean_resume_text_preserves_page_boundaries() -> None:
    raw = (
        "  Page 1 Header \n\n\n\n Skills: Python\t\tFastAPI  "
        f"{PAGE_BREAK_DELIMITER}"
        "  \t  "
        f"{PAGE_BREAK_DELIMITER}"
        "  Page 3 Experience\r\n2020 - 2025  "
    )

    cleaned = clean_resume_text(raw)
    pages = cleaned.split(PAGE_BREAK_DELIMITER)

    assert len(pages) == 3
    assert pages[0] == "Page 1 Header\n\nSkills: Python FastAPI"
    assert pages[1] == ""
    assert pages[2] == "Page 3 Experience\n2020 - 2025"


def test_clean_resume_text_does_not_modify_original_input() -> None:
    raw = "  Alice\tSmith  \r\n\r\n\r\nPython  "
    snapshot = str(raw)

    cleaned = clean_resume_text(raw)

    assert raw == snapshot
    assert cleaned != raw


@pytest.mark.parametrize(
    "empty_input",
    [
        "",
        "   ",
        "\t\r\n   \n\f\n\t",
        "\ufeff\u200b\u200c\u200d\x00\x07\n\f\n   ",
        "\f\f",
    ],
)
def test_clean_resume_text_rejects_empty_or_cleaned_to_empty_input(
    empty_input: str,
) -> None:
    with pytest.raises(EmptyResumeTextError):
        clean_resume_text(empty_input)


def test_clean_resume_text_rejects_non_string_input() -> None:
    with pytest.raises(TextCleaningError, match="must be a string"):
        clean_resume_text(None)  # type: ignore[arg-type]
