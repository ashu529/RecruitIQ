import logging
from dataclasses import dataclass

import pymupdf
from fastapi import UploadFile

logger = logging.getLogger(__name__)

PAGE_BREAK_DELIMITER = "\n\f\n"


class ResumeParseError(RuntimeError):
    """Base exception for PDF resume text extraction failures."""


class EmptyPDFTextError(ResumeParseError):
    """Raised when a PDF contains no meaningful extractable text and may require OCR."""


class PDFExtractionError(ResumeParseError):
    """Raised when PyMuPDF fails to read or extract text from a PDF."""


@dataclass(frozen=True, slots=True)
class ExtractedPDFText:
    """Structured result of extracting text from a PDF document."""

    text: str
    page_count: int
    pages: tuple[str, ...]


def _extract_pages_from_bytes(content: bytes) -> ExtractedPDFText:
    """Open PDF bytes with PyMuPDF and extract per-page and combined text."""
    try:
        with pymupdf.open(stream=content, filetype="pdf") as document:
            page_count = document.page_count
            pages = tuple(page.get_text("text").strip() for page in document)
    except Exception as exc:
        logger.error("PyMuPDF failed during PDF text extraction (%s).", type(exc).__name__)
        raise PDFExtractionError(
            "Failed to extract text from the uploaded PDF document."
        ) from exc

    combined_text = PAGE_BREAK_DELIMITER.join(pages).strip()
    if not any(character.isalnum() for character in combined_text):
        raise EmptyPDFTextError(
            "No meaningful extractable text was found in the PDF; OCR may be required."
        )

    return ExtractedPDFText(
        text=combined_text,
        page_count=page_count,
        pages=pages,
    )


async def extract_pdf_text(file: UploadFile) -> ExtractedPDFText:
    """Extract text across all pages of a validated UploadFile PDF and reset its pointer."""
    try:
        await file.seek(0)
        content = await file.read()
        return _extract_pages_from_bytes(content)
    finally:
        await file.seek(0)
