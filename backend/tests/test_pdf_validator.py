from io import BytesIO

import pymupdf
import pytest
from fastapi import UploadFile
from starlette.datastructures import Headers

from app.services.pdf_validator import (
    MAX_PDF_SIZE_BYTES,
    PDFValidationError,
    validate_pdf_upload,
)


def _build_valid_pdf_bytes(text: str = "Jane Doe - Backend Engineer") -> bytes:
    """Create a valid in-memory single-page PDF document for tests."""
    document = pymupdf.open()
    try:
        page = document.new_page()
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
async def test_validate_pdf_upload_accepts_valid_pdf_and_resets_pointer() -> None:
    pdf_bytes = _build_valid_pdf_bytes()
    upload = _make_upload_file(pdf_bytes, filename="candidate_cv.PDF")
    await upload.seek(10)

    metadata = await validate_pdf_upload(upload)

    assert metadata.filename == "candidate_cv.PDF"
    assert metadata.size_bytes == len(pdf_bytes)
    assert metadata.page_count == 1

    # File pointer must be reset to 0 so downstream consumers can read full content.
    reread_bytes = await upload.read()
    assert reread_bytes == pdf_bytes


@pytest.mark.asyncio
async def test_validate_pdf_upload_accepts_missing_or_octet_stream_content_type() -> None:
    pdf_bytes = _build_valid_pdf_bytes()
    upload_no_ct = _make_upload_file(pdf_bytes, content_type=None)
    upload_octet = _make_upload_file(pdf_bytes, content_type="application/octet-stream")

    meta_no_ct = await validate_pdf_upload(upload_no_ct)
    meta_octet = await validate_pdf_upload(upload_octet)

    assert meta_no_ct.page_count == 1
    assert meta_octet.page_count == 1


@pytest.mark.asyncio
@pytest.mark.parametrize("bad_filename", ["", "   ", "resume.txt", "resume.docx", "resume"])
async def test_validate_pdf_upload_rejects_invalid_extensions(bad_filename: str) -> None:
    pdf_bytes = _build_valid_pdf_bytes()
    upload = _make_upload_file(pdf_bytes, filename=bad_filename)

    with pytest.raises(PDFValidationError):
        await validate_pdf_upload(upload)


@pytest.mark.asyncio
async def test_validate_pdf_upload_rejects_non_pdf_content_type() -> None:
    pdf_bytes = _build_valid_pdf_bytes()
    upload = _make_upload_file(pdf_bytes, filename="resume.pdf", content_type="text/plain")

    with pytest.raises(PDFValidationError, match="content type"):
        await validate_pdf_upload(upload)


@pytest.mark.asyncio
async def test_validate_pdf_upload_rejects_invalid_signature_even_with_pdf_metadata() -> None:
    spoofed_bytes = b"PK\x03\x04not actually a pdf file"
    upload = _make_upload_file(
        spoofed_bytes,
        filename="resume.pdf",
        content_type="application/pdf",
    )

    with pytest.raises(PDFValidationError, match="%PDF-"):
        await validate_pdf_upload(upload)

    assert await upload.read() == spoofed_bytes


@pytest.mark.asyncio
async def test_validate_pdf_upload_rejects_corrupted_pdf_with_valid_signature() -> None:
    corrupted_bytes = b"%PDF-1.7\ncorrupted-body-without-valid-xref-or-pages"
    upload = _make_upload_file(corrupted_bytes)

    with pytest.raises(PDFValidationError, match="corrupted"):
        await validate_pdf_upload(upload)


@pytest.mark.asyncio
async def test_validate_pdf_upload_rejects_empty_file() -> None:
    upload = _make_upload_file(b"")

    with pytest.raises(PDFValidationError, match="empty"):
        await validate_pdf_upload(upload)


@pytest.mark.asyncio
async def test_validate_pdf_upload_rejects_oversized_file() -> None:
    oversized_bytes = b"%PDF-1.4\n" + (b"0" * MAX_PDF_SIZE_BYTES)
    assert len(oversized_bytes) > MAX_PDF_SIZE_BYTES
    upload = _make_upload_file(oversized_bytes)

    with pytest.raises(PDFValidationError, match="5 MB"):
        await validate_pdf_upload(upload)
