from io import BytesIO

import pymupdf
import pytest
from fastapi import UploadFile
from starlette.datastructures import Headers

from app.schemas.resume import ResumeData
from app.services.pdf_validator import PDFValidationError
from app.services.resume_parser import PAGE_BREAK_DELIMITER, EmptyPDFTextError
from app.services.resume_processing import (
    MAX_RESUME_BATCH_SIZE,
    ResumeBatchError,
    process_resume_batch,
    process_resume_upload,
)


def _build_pdf_bytes(page_texts: list[str]) -> bytes:
    """Create a real in-memory PDF document with the supplied per-page text."""
    document = pymupdf.open()
    try:
        for text in page_texts:
            page = document.new_page()
            if text:
                page.insert_text((72, 72), text)
        return document.tobytes()
    finally:
        document.close()


def _make_upload_file(
    content: bytes,
    *,
    filename: str = "resume.pdf",
    content_type: str | None = "application/pdf",
) -> UploadFile:
    headers = Headers({"content-type": content_type}) if content_type is not None else Headers()
    return UploadFile(file=BytesIO(content), filename=filename, headers=headers)


@pytest.mark.asyncio
async def test_process_resume_upload_success_and_pointer_reset() -> None:
    pdf_bytes = _build_pdf_bytes(
        [
            "  Jane Doe   Senior Python Developer\nSkills: FastAPI, PostgreSQL  ",
            "Experience:   2021 - 2026\nBuilt recruitment APIs",
        ]
    )
    upload = _make_upload_file(pdf_bytes, filename="  jane_doe.pdf  ")
    await upload.seek(12)

    result = await process_resume_upload(upload)

    assert isinstance(result, ResumeData)
    assert result.filename == "jane_doe.pdf"
    assert result.raw_text == (
        "Jane Doe Senior Python Developer\n"
        "Skills: FastAPI, PostgreSQL"
        f"{PAGE_BREAK_DELIMITER}"
        "Experience: 2021 - 2026\n"
        "Built recruitment APIs"
    )
    # AI-derived fields remain at safe defaults.
    assert result.full_name is None
    assert result.email is None
    assert result.phone is None
    assert result.total_experience_years is None
    assert result.skills == []
    assert result.education == []
    assert result.experience == []
    assert result.projects == []
    assert result.certifications == []

    # File pointer must be reset after full pipeline.
    assert await upload.read() == pdf_bytes


@pytest.mark.asyncio
async def test_process_resume_batch_accepts_single_and_multiple_resumes() -> None:
    single_bytes = _build_pdf_bytes(["Single Candidate\nPython Developer"])
    single_upload = _make_upload_file(single_bytes, filename="single.pdf")

    single_results = await process_resume_batch(single_upload)
    assert len(single_results) == 1
    assert single_results[0].filename == "single.pdf"
    assert "Single Candidate" in single_results[0].raw_text

    uploads = [
        _make_upload_file(
            _build_pdf_bytes([f"Candidate {idx}\nSkills: FastAPI"]),
            filename=f"candidate_{idx}.pdf",
        )
        for idx in range(1, MAX_RESUME_BATCH_SIZE + 1)
    ]

    batch_results = await process_resume_batch(uploads)

    assert len(batch_results) == MAX_RESUME_BATCH_SIZE
    for idx, (upload, item) in enumerate(zip(uploads, batch_results), start=1):
        assert item.filename == f"candidate_{idx}.pdf"
        assert f"Candidate {idx}" in item.raw_text
        assert item.skills == []
        assert (await upload.read()).startswith(b"%PDF-")


@pytest.mark.asyncio
async def test_process_resume_batch_rejects_empty_and_oversized_batches() -> None:
    with pytest.raises(ResumeBatchError, match="At least one"):
        await process_resume_batch([])

    too_many = [
        _make_upload_file(
            _build_pdf_bytes([f"Candidate {idx}"]),
            filename=f"cv_{idx}.pdf",
        )
        for idx in range(MAX_RESUME_BATCH_SIZE + 1)
    ]

    with pytest.raises(ResumeBatchError, match="maximum of 5"):
        await process_resume_batch(too_many)


@pytest.mark.asyncio
async def test_process_resume_batch_fails_cleanly_on_invalid_pdf_without_partial_result() -> None:
    valid_bytes = _build_pdf_bytes(["Valid Candidate\nPython"])
    invalid_bytes = b"not a real pdf"

    valid_upload = _make_upload_file(valid_bytes, filename="valid.pdf")
    invalid_upload = _make_upload_file(invalid_bytes, filename="spoofed.pdf")

    with pytest.raises(PDFValidationError, match="%PDF-"):
        await process_resume_batch([valid_upload, invalid_upload])

    assert await valid_upload.read() == valid_bytes
    assert await invalid_upload.read() == invalid_bytes


@pytest.mark.asyncio
async def test_process_resume_upload_preserves_empty_pdf_ocr_error_and_resets_pointer() -> None:
    scanned_like_pdf = _build_pdf_bytes([""])
    upload = _make_upload_file(scanned_like_pdf, filename="scanned.pdf")

    with pytest.raises(EmptyPDFTextError, match="OCR"):
        await process_resume_upload(upload)

    assert await upload.read() == scanned_like_pdf
