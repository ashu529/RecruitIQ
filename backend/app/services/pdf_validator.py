from dataclasses import dataclass
from pathlib import Path

import pymupdf
from fastapi import UploadFile

MAX_PDF_SIZE_BYTES = 5 * 1024 * 1024  # 5 MB
PDF_SIGNATURE = b"%PDF-"
ALLOWED_PDF_CONTENT_TYPES = frozenset(
    {
        "application/pdf",
        "application/x-pdf",
        "application/octet-stream",
    }
)
_READ_CHUNK_SIZE = 64 * 1024


class PDFValidationError(ValueError):
    """Raised when an uploaded file fails PDF resume validation."""


@dataclass(frozen=True, slots=True)
class ValidatedPDFMetadata:
    """Metadata produced after validating a PDF upload."""

    filename: str
    size_bytes: int
    page_count: int


def _validate_filename(filename: str | None) -> str:
    """Validate that the uploaded filename is present and has a .pdf extension."""
    cleaned = (filename or "").strip()
    if not cleaned:
        raise PDFValidationError("Uploaded file must have a valid filename.")

    if Path(cleaned).suffix.lower() != ".pdf":
        raise PDFValidationError("Only PDF files (.pdf) are allowed.")

    return cleaned


def _validate_content_type(content_type: str | None) -> None:
    """Reject explicitly non-PDF MIME types while tolerating absent/generic streams."""
    if not content_type:
        return

    normalized = content_type.split(";", maxsplit=1)[0].strip().lower()
    if not normalized:
        return

    if normalized not in ALLOWED_PDF_CONTENT_TYPES:
        raise PDFValidationError("Invalid file content type; expected a PDF file.")


async def _read_bounded_bytes(file: UploadFile, max_size_bytes: int) -> bytes:
    """Read uploaded bytes in chunks, failing early if the size limit is exceeded."""
    chunks: list[bytes] = []
    total_bytes = 0

    await file.seek(0)
    while True:
        chunk = await file.read(_READ_CHUNK_SIZE)
        if not chunk:
            break
        total_bytes += len(chunk)
        if total_bytes > max_size_bytes:
            max_mb = max_size_bytes / (1024 * 1024)
            raise PDFValidationError(
                f"PDF file exceeds the maximum allowed size of {max_mb:g} MB."
            )
        chunks.append(chunk)

    if total_bytes == 0:
        raise PDFValidationError("Uploaded PDF file is empty.")

    return b"".join(chunks)


def _validate_pdf_structure(content: bytes) -> int:
    """Verify the %PDF- magic header and confirm PyMuPDF can parse at least one page."""
    if not content.startswith(PDF_SIGNATURE):
        raise PDFValidationError(
            "Invalid PDF file signature; file does not begin with %PDF-."
        )

    try:
        with pymupdf.open(stream=content, filetype="pdf") as document:
            if document.needs_pass:
                raise PDFValidationError(
                    "Password-protected PDF files are not supported."
                )
            page_count = document.page_count
    except PDFValidationError:
        raise
    except Exception as exc:
        raise PDFValidationError(
            "Uploaded file is corrupted or not a valid PDF document."
        ) from exc

    if page_count < 1:
        raise PDFValidationError("Uploaded PDF document contains no pages.")

    return page_count


async def validate_pdf_upload(
    file: UploadFile,
    max_size_bytes: int = MAX_PDF_SIZE_BYTES,
) -> ValidatedPDFMetadata:
    """Validate an uploaded PDF resume and reset its file pointer before returning."""
    if file is None:
        raise PDFValidationError("No file was provided.")

    filename = _validate_filename(file.filename)
    _validate_content_type(file.content_type)

    try:
        content = await _read_bounded_bytes(file, max_size_bytes=max_size_bytes)
        page_count = _validate_pdf_structure(content)
    finally:
        await file.seek(0)

    return ValidatedPDFMetadata(
        filename=filename,
        size_bytes=len(content),
        page_count=page_count,
    )
