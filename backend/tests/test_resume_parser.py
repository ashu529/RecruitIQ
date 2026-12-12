from io import BytesIO
from typing import Any

import pymupdf
import pytest
from fastapi import UploadFile
from starlette.datastructures import Headers

from app.services import resume_parser
from app.services.resume_parser import (
    PAGE_BREAK_DELIMITER,
    EmptyPDFTextError,
    PDFExtractionError,
    extract_pdf_text,
)


def _build_pdf_bytes(page_texts: list[str]) -> bytes:
    """Create an in-memory multi-page PDF containing the supplied page text."""
    document = pymupdf.open()
    try:
        for text in page_texts:
            page = document.new_page()
            if text:
                page.insert_text((72, 72), text)
        return document.tobytes()
    finally:
        document.close()


def _make_upload_file(content: bytes, filename: str = "resume.pdf") -> UploadFile:
    return UploadFile(
        file=BytesIO(content),
        filename=filename,
        headers=Headers({"content-type": "application/pdf"}),
    )


@pytest.mark.asyncio
async def test_extract_pdf_text_multipage_preserves_boundaries_and_resets_pointer() -> None:
    pdf_bytes = _build_pdf_bytes(
        [
            "Alice Smith\nSenior Python Engineer",
            "Experience: FastAPI, PostgreSQL, CrewAI",
            "Education: B.S. Computer Science",
        ]
    )
    upload = _make_upload_file(pdf_bytes)
    await upload.seek(15)

    result = await extract_pdf_text(upload)

    assert result.page_count == 3
    assert len(result.pages) == 3
    assert "Alice Smith" in result.pages[0]
    assert "Senior Python Engineer" in result.pages[0]
    assert "FastAPI, PostgreSQL, CrewAI" in result.pages[1]
    assert "B.S. Computer Science" in result.pages[2]

    # Page boundaries are preserved in combined extracted text.
    segments = result.text.split(PAGE_BREAK_DELIMITER)
    assert len(segments) == 3
    assert segments == list(result.pages)

    # Pointer must be reset to 0 after extraction.
    assert await upload.read() == pdf_bytes


@pytest.mark.asyncio
async def test_extract_pdf_text_preserves_blank_page_boundaries() -> None:
    pdf_bytes = _build_pdf_bytes(["Page one skills", "", "Page three summary"])
    upload = _make_upload_file(pdf_bytes)

    result = await extract_pdf_text(upload)

    assert result.page_count == 3
    assert result.pages[0] == "Page one skills"
    assert result.pages[1] == ""
    assert result.pages[2] == "Page three summary"
    assert result.text == f"Page one skills{PAGE_BREAK_DELIMITER}{PAGE_BREAK_DELIMITER}Page three summary"


@pytest.mark.asyncio
@pytest.mark.parametrize(
    "page_texts",
    [
        [""],
        ["   \n\t   "],
        ["--- ... ---"],
    ],
)
async def test_extract_pdf_text_raises_ocr_error_when_no_meaningful_text(
    page_texts: list[str],
) -> None:
    pdf_bytes = _build_pdf_bytes(page_texts)
    upload = _make_upload_file(pdf_bytes)

    with pytest.raises(EmptyPDFTextError, match="OCR"):
        await extract_pdf_text(upload)

    # Pointer must still be reset on EmptyPDFTextError.
    assert await upload.read() == pdf_bytes


@pytest.mark.asyncio
async def test_extract_pdf_text_handles_pymupdf_errors_and_resets_pointer(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    pdf_bytes = _build_pdf_bytes(["Valid content"])
    upload = _make_upload_file(pdf_bytes)

    def broken_open(*args: Any, **kwargs: Any) -> Any:
        raise RuntimeError("Simulated MuPDF failure")

    monkeypatch.setattr(resume_parser.pymupdf, "open", broken_open)

    with pytest.raises(PDFExtractionError, match="Failed to extract text"):
        await extract_pdf_text(upload)

    # Pointer must still be reset when PyMuPDF fails.
    assert await upload.read() == pdf_bytes
