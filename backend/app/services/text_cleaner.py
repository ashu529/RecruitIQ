import re
import unicodedata

from app.services.resume_parser import PAGE_BREAK_DELIMITER

_INVISIBLE_CHARS = frozenset({"\ufeff", "\u00ad", "\u200b", "\u200c", "\u200d", "\u2060"})
_HORIZONTAL_WHITESPACE_RE = re.compile(r"[^\S\n\f]+")
_EXCESSIVE_NEWLINES_RE = re.compile(r"\n{3,}")


class TextCleaningError(ValueError):
    """Base exception for resume text cleaning failures."""


class EmptyResumeTextError(TextCleaningError):
    """Raised when resume text is empty or becomes empty after cleaning."""


def _strip_control_and_invisible_chars(text: str) -> str:
    """Remove non-printable control and zero-width chars while preserving line/page breaks."""
    cleaned_chars: list[str] = []
    for char in text:
        if char in {"\n", "\t", "\f"}:
            cleaned_chars.append(char)
            continue
        if char in _INVISIBLE_CHARS:
            continue
        category = unicodedata.category(char)
        if category in {"Cc", "Cf"}:
            continue
        cleaned_chars.append(char)
    return "".join(cleaned_chars)


def _clean_page_segment(segment: str) -> str:
    """Normalize horizontal whitespace and excessive blank lines within a single page."""
    lines = segment.split("\n")
    normalized_lines = [
        _HORIZONTAL_WHITESPACE_RE.sub(" ", line).strip() for line in lines
    ]
    joined = "\n".join(normalized_lines)
    collapsed = _EXCESSIVE_NEWLINES_RE.sub("\n\n", joined)
    return collapsed.strip("\n")


def clean_resume_text(text: str) -> str:
    """Safely normalize Unicode, whitespace, and line breaks in extracted resume text."""
    if not isinstance(text, str):
        raise TextCleaningError("Resume text must be a string.")

    if not text or not text.strip():
        raise EmptyResumeTextError("Resume text is empty.")

    normalized = unicodedata.normalize("NFKC", text)
    normalized = (
        normalized.replace("\r\n", "\n")
        .replace("\r", "\n")
        .replace("\u2028", "\n")
        .replace("\u2029", "\n")
    )
    normalized = _strip_control_and_invisible_chars(normalized)

    if "\f" in normalized:
        segments = normalized.split("\f")
        cleaned_segments = [_clean_page_segment(segment) for segment in segments]
        result = PAGE_BREAK_DELIMITER.join(cleaned_segments)
    else:
        result = _clean_page_segment(normalized)

    if not result.replace("\f", "").strip():
        raise EmptyResumeTextError(
            "Resume text became empty after normalization and cleaning."
        )

    return result
