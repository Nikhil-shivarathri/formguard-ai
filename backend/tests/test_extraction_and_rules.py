"""Unit tests for Stage 1-5: ingestion, extraction, classification, field extraction, and rule engine."""

from __future__ import annotations

import pytest

from app.services.classifier import classify_document_deterministic
from app.services.extraction import extract_document
from app.services.field_extractor import extract_fields_deterministic
from app.services.ingestion import (
    IngestionValidationError,
    cleanup_temp_file,
    validate_and_stage_upload,
)
from tests.fixtures_generator import make_docx_bytes, make_pdf_bytes, make_png_bytes


def test_ingestion_rejects_empty_corrupted_and_invalid_extensions():
    with pytest.raises(IngestionValidationError):
        validate_and_stage_upload("empty.pdf", "application/pdf", b"")

    with pytest.raises(IngestionValidationError):
        validate_and_stage_upload("malware.exe", "application/octet-stream", b"MZ123")

    with pytest.raises(IngestionValidationError):
        validate_and_stage_upload("bad.pdf", "application/pdf", b"not-actually-a-pdf")


def test_pdf_and_docx_extraction_and_cleanup():
    pdf_bytes = make_pdf_bytes(
        [
            "UNIVERSITY ADMISSION APPLICATION FORM",
            "SECTION A: APPLICANT INFORMATION",
            "Full Name *: Shivarathri Nikhil",
            "Email Address *: nikhil.s@example.com",
            "Cumulative GPA *: 8.4",
        ]
    )
    staged_pdf = validate_and_stage_upload("admission_form.pdf", "application/pdf", pdf_bytes)
    try:
        res = extract_document(staged_pdf.temp_path, staged_pdf.extension, staged_pdf.mime_type)
        assert res.page_count == 1
        assert "Shivarathri Nikhil" in res.full_text
        cls = classify_document_deterministic(staged_pdf.filename, res.full_text)
        assert cls.document_type == "application_form"
        assert cls.document_role == "filled_form"

        fields = extract_fields_deterministic(staged_pdf.document_id, staged_pdf.filename, res.pages, res.tables)
        labels = {f.field_label.lower(): f for f in fields}
        assert "full name" in labels
        assert labels["full name"].is_required is True
        assert labels["email address"].semantic_type == "email"
    finally:
        assert cleanup_temp_file(staged_pdf.temp_path) is True
        assert not staged_pdf.temp_path.exists()

    docx_bytes = make_docx_bytes(
        [
            "OFFICIAL ACADEMIC TRANSCRIPT",
            "Student Name: SHIVARATHRI NIKHIL",
            "Cumulative GPA: 8.4",
        ]
    )
    staged_docx = validate_and_stage_upload(
        "transcript.docx",
        "application/vnd.openxmlformats-officedocument.wordprocessingml.document",
        docx_bytes,
    )
    try:
        res = extract_document(staged_docx.temp_path, staged_docx.extension, staged_docx.mime_type)
        assert "SHIVARATHRI NIKHIL" in res.full_text
        cls = classify_document_deterministic(staged_docx.filename, res.full_text)
        assert cls.document_type == "transcript"
    finally:
        cleanup_temp_file(staged_docx.temp_path)


def test_image_extraction_handles_optional_gemini_ocr_fallback():
    png_bytes = make_png_bytes(["Applicant Name: Shivarathri Nikhil", "GPA: 8.4"])
    staged = validate_and_stage_upload("scan.png", "image/png", png_bytes)
    try:
        res = extract_document(
            staged.temp_path,
            staged.extension,
            staged.mime_type,
            gemini_ocr_fallback=lambda _b, _m: ("Applicant Name: Shivarathri Nikhil\nGPA: 8.4", 0.91),
        )
        assert "Shivarathri Nikhil" in res.full_text
        assert res.extraction_confidence >= 0.4
    finally:
        cleanup_temp_file(staged.temp_path)
