"""Stage 1: Document ingestion, validation, temporary storage, and cleanup."""

from __future__ import annotations

import logging
import mimetypes
import re
import time
import uuid
import xml.etree.ElementTree as ET
import zipfile
from dataclasses import dataclass
from io import BytesIO
from pathlib import Path

from PIL import Image, UnidentifiedImageError
from pypdf import PdfReader

from app.config import settings

try:
    import fitz  # type: ignore
except Exception:  # noqa: BLE001 - handles missing or WDAC-blocked native DLLs
    fitz = None

try:
    from docx import Document as DocxDocument  # type: ignore
except Exception:  # noqa: BLE001
    DocxDocument = None

logger = logging.getLogger("formguard.ingestion")

ALLOWED_EXTENSIONS = {".pdf", ".png", ".jpg", ".jpeg", ".webp", ".docx"}

ALLOWED_MIME_BY_EXT: dict[str, set[str]] = {
    ".pdf": {"application/pdf", "application/x-pdf"},
    ".png": {"image/png"},
    ".jpg": {"image/jpeg", "image/pjpeg"},
    ".jpeg": {"image/jpeg", "image/pjpeg"},
    ".webp": {"image/webp"},
    ".docx": {
        "application/vnd.openxmlformats-officedocument.wordprocessingml.document",
        "application/zip",
        "application/octet-stream",
    },
}


class IngestionValidationError(ValueError):
    """Raised when an uploaded file fails security or format validation."""


@dataclass
class ValidatedUpload:
    """Result of validating and temporarily persisting an uploaded file."""

    document_id: str
    filename: str
    extension: str
    mime_type: str
    file_size: int
    temp_path: Path


def _sanitize_filename(filename: str) -> str:
    base = Path(filename or "document").name
    cleaned = re.sub(r"[^A-Za-z0-9._ -]", "_", base).strip()
    return cleaned[:180] or "document"


def _infer_mime(ext: str, provided_mime: str | None) -> str:
    if provided_mime and provided_mime != "application/octet-stream":
        return provided_mime.split(";")[0].strip().lower()
    guessed, _ = mimetypes.guess_type(f"file{ext}")
    return guessed or "application/octet-stream"


def _verify_file_integrity(ext: str, content: bytes) -> None:
    """Verify magic bytes / container readability so corrupted or spoofed files are rejected."""
    if ext == ".pdf":
        if not content.lstrip().startswith(b"%PDF"):
            raise IngestionValidationError("File does not have a valid PDF header.")
        if fitz is not None:
            try:
                with fitz.open(stream=content, filetype="pdf") as pdf:
                    if pdf.is_encrypted:
                        raise IngestionValidationError(
                            "Encrypted or password-protected PDFs are not supported. Please unlock the PDF first."
                        )
                    if pdf.page_count < 1:
                        raise IngestionValidationError("PDF contains zero pages.")
                return
            except IngestionValidationError:
                raise
            except Exception as exc:
                raise IngestionValidationError(f"PDF is corrupted or unreadable: {exc}") from exc

        try:
            reader = PdfReader(BytesIO(content))
            if reader.is_encrypted:
                raise IngestionValidationError(
                    "Encrypted or password-protected PDFs are not supported. Please unlock the PDF first."
                )
            if len(reader.pages) < 1:
                raise IngestionValidationError("PDF contains zero pages.")
        except IngestionValidationError:
            raise
        except Exception as exc:
            raise IngestionValidationError(f"PDF is corrupted or unreadable: {exc}") from exc

    elif ext == ".docx":
        if not content.startswith(b"PK"):
            raise IngestionValidationError("File is not a valid DOCX archive.")
        if DocxDocument is not None:
            try:
                doc = DocxDocument(BytesIO(content))
                _ = len(doc.paragraphs)
                return
            except Exception as exc:
                raise IngestionValidationError(f"DOCX file is corrupted or unreadable: {exc}") from exc

        try:
            with zipfile.ZipFile(BytesIO(content), "r") as zf:
                if "word/document.xml" not in zf.namelist():
                    raise IngestionValidationError("DOCX archive is missing word/document.xml.")
                ET.fromstring(zf.read("word/document.xml"))
        except IngestionValidationError:
            raise
        except Exception as exc:
            raise IngestionValidationError(f"DOCX file is corrupted or unreadable: {exc}") from exc

    elif ext in {".png", ".jpg", ".jpeg", ".webp"}:
        try:
            with Image.open(BytesIO(content)) as img:
                img.verify()
        except (UnidentifiedImageError, Exception) as exc:
            raise IngestionValidationError(f"Image file is corrupted or unreadable: {exc}") from exc


def validate_and_stage_upload(
    filename: str,
    content_type: str | None,
    content: bytes,
) -> ValidatedUpload:
    """Validate an uploaded file and persist it safely to temporary storage."""
    safe_name = _sanitize_filename(filename)
    ext = Path(safe_name).suffix.lower()

    if ext not in ALLOWED_EXTENSIONS:
        raise IngestionValidationError(
            f"Unsupported file extension '{ext or 'none'}'. Allowed: PDF, PNG, JPG, WEBP, DOCX."
        )

    file_size = len(content)
    if file_size == 0:
        raise IngestionValidationError(f"'{safe_name}' is empty (0 bytes).")

    if file_size > settings.MAX_FILE_SIZE_BYTES:
        raise IngestionValidationError(
            f"'{safe_name}' exceeds maximum allowed size of {settings.MAX_FILE_SIZE_MB} MB."
        )

    mime_type = _infer_mime(ext, content_type)
    allowed_mimes = ALLOWED_MIME_BY_EXT.get(ext, set())
    if content_type and mime_type not in allowed_mimes:
        if mime_type != "application/octet-stream":
            raise IngestionValidationError(
                f"MIME type '{mime_type}' does not match extension '{ext}'."
            )

    _verify_file_integrity(ext, content)

    doc_id = str(uuid.uuid4())
    settings.TEMP_STORAGE_DIR.mkdir(parents=True, exist_ok=True)
    temp_path = settings.TEMP_STORAGE_DIR / f"{doc_id}{ext}"
    temp_path.write_bytes(content)

    return ValidatedUpload(
        document_id=doc_id,
        filename=safe_name,
        extension=ext,
        mime_type=mime_type,
        file_size=file_size,
        temp_path=temp_path,
    )


def cleanup_temp_file(temp_path: str | Path | None) -> bool:
    """Delete a temporary uploaded file if it exists."""
    if not temp_path:
        return False
    path = Path(temp_path)
    try:
        if path.exists() and path.is_file():
            path.unlink()
            return True
    except OSError as exc:
        logger.warning("Failed to remove temporary file %s: %s", path.name, exc)
    return False


def cleanup_expired_temp_files(max_age_seconds: int | None = None) -> int:
    """Sweep temporary upload directory and remove files older than retention TTL."""
    ttl = max_age_seconds if max_age_seconds is not None else settings.TEMP_RETENTION_SECONDS
    if not settings.TEMP_STORAGE_DIR.exists():
        return 0

    now = time.time()
    removed = 0
    for item in settings.TEMP_STORAGE_DIR.iterdir():
        if not item.is_file():
            continue
        try:
            age = now - item.stat().st_mtime
            if age >= ttl:
                item.unlink()
                removed += 1
        except OSError:
            continue
    return removed
