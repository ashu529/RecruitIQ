import logging
from collections.abc import Sequence

from fastapi import UploadFile

from app.schemas.resume import ResumeData
from app.services.pdf_validator import validate_pdf_upload
from app.services.resume_parser import extract_pdf_text
from app.services.text_cleaner import clean_resume_text

logger = logging.getLogger(__name__)

MAX_RESUME_BATCH_SIZE = 5


class ResumeBatchError(ValueError):
    """Raised when a batch of uploaded resumes violates batch-level constraints."""


async def process_resume_upload(file: UploadFile) -> ResumeData:
    """Validate, extract, clean, and structure a single uploaded PDF resume."""
    validated = await validate_pdf_upload(file)
    extracted = await extract_pdf_text(file)
    cleaned_text = clean_resume_text(extracted.text)

    return ResumeData(
        filename=validated.filename,
        raw_text=cleaned_text,
    )


async def process_resume_batch(
    files: UploadFile | Sequence[UploadFile],
    max_batch_size: int = MAX_RESUME_BATCH_SIZE,
) -> list[ResumeData]:
    """Process one or up to max_batch_size PDF resumes atomically."""
    file_list = [files] if isinstance(files, UploadFile) else list(files)

    if not file_list:
        raise ResumeBatchError("At least one resume file must be provided.")

    if len(file_list) > max_batch_size:
        raise ResumeBatchError(
            f"A maximum of {max_batch_size} resumes can be processed per batch."
        )

    results: list[ResumeData] = []
    for index, upload in enumerate(file_list, start=1):
        try:
            resume_data = await process_resume_upload(upload)
        except Exception as exc:
            logger.warning(
                "Resume processing failed at batch index %d (%s).",
                index,
                type(exc).__name__,
            )
            raise
        results.append(resume_data)

    return results
