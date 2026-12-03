"""Tests covering all PRD/Prompt scenarios A through G plus Gemini structured output."""

from __future__ import annotations

from unittest.mock import MagicMock

from app.schemas.ai import CrossDocComparisonAI
from app.services.comparator import compare_across_documents
from app.services.field_extractor import ExtractedFieldCandidate
from app.services.gemini_service import GeminiService
from app.services.rule_engine import run_deterministic_rules
from app.services.scorer import calculate_readiness_score


def _field(doc_id: str, doc_name: str, label: str, val: str, sem: str, req: bool = False) -> ExtractedFieldCandidate:
    return ExtractedFieldCandidate(
        document_id=doc_id,
        document_name=doc_name,
        field_label=label,
        field_value=val,
        is_required=req,
        semantic_type=sem,
        section="General",
        page_number=1,
        source_excerpt=f"{label}: {val}",
    )


def test_scenario_a_gpa_mismatch_warning():
    docs = [
        {"id": "d1", "filename": "Transcript.pdf", "document_type": "transcript", "document_role": "supporting_document", "extraction_confidence": 0.95, "extraction_method": "pypdf_text", "extracted_text": "GPA: 8.4"},
        {"id": "d2", "filename": "Scholarship_Form.pdf", "document_type": "application_form", "document_role": "filled_form", "extraction_confidence": 0.95, "extraction_method": "pypdf_text", "extracted_text": "GPA: 8.2"},
    ]
    fields = [
        _field("d1", "Transcript.pdf", "GPA", "8.4", "gpa"),
        _field("d2", "Scholarship_Form.pdf", "GPA", "8.2", "gpa", req=True),
    ]
    issues, groups, _ = compare_across_documents(docs, fields)
    warnings = [i for i in issues if i.severity == "WARNING"]
    assert len(warnings) == 1
    assert "8.4" in warnings[0].explanation and "8.2" in warnings[0].explanation
    assert warnings[0].suggested_correction == "8.4"
    assert groups[0]["status"] == "WARNING"


def test_scenario_b_missing_required_email_error():
    docs = [
        {"id": "d1", "filename": "Form.pdf", "document_type": "application_form", "document_role": "filled_form", "extraction_confidence": 0.95, "extraction_method": "pypdf_text", "extracted_text": "Email *:"},
    ]
    fields = [_field("d1", "Form.pdf", "Email", "", "email", req=True)]
    issues, _ = run_deterministic_rules(docs, fields, "Scholarship")
    errors = [i for i in issues if i.severity == "ERROR"]
    assert any("Missing required field: Email" in e.title for e in errors)


def test_scenario_c_invalid_email_format_error():
    docs = [
        {"id": "d1", "filename": "Form.pdf", "document_type": "application_form", "document_role": "filled_form", "extraction_confidence": 0.95, "extraction_method": "pypdf_text", "extracted_text": "Email *: nikhil@gmail"},
    ]
    fields = [_field("d1", "Form.pdf", "Email", "nikhil@gmail", "email", req=True)]
    issues, _ = run_deterministic_rules(docs, fields, "Scholarship")
    errors = [i for i in issues if i.severity == "ERROR"]
    assert len(errors) == 1
    assert "Invalid email format" in errors[0].title
    assert errors[0].suggested_correction == "nikhil@gmail.com"


def test_scenario_d_name_formatting_matches_after_normalization():
    docs = [
        {"id": "d1", "filename": "Passport.pdf", "document_type": "identity_document", "document_role": "supporting_document", "extraction_confidence": 0.95, "extraction_method": "pypdf_text", "extracted_text": "Name: SHIVARATHRI NIKHIL"},
        {"id": "d2", "filename": "Form.pdf", "document_type": "application_form", "document_role": "filled_form", "extraction_confidence": 0.95, "extraction_method": "pypdf_text", "extracted_text": "Name: Shivarathri Nikhil"},
    ]
    fields = [
        _field("d1", "Passport.pdf", "Full Name", "SHIVARATHRI NIKHIL", "name"),
        _field("d2", "Form.pdf", "Full Name", "Shivarathri Nikhil", "name"),
    ]
    issues, groups, _ = compare_across_documents(docs, fields)
    assert all(i.severity == "SUCCESS" for i in issues)
    assert groups[0]["status"] == "MATCH"


def test_scenario_e_missing_required_transcript_flagged():
    docs = [
        {
            "id": "d1",
            "filename": "Scholarship_Form.pdf",
            "document_type": "application_form",
            "document_role": "filled_form",
            "extraction_confidence": 0.95,
            "extraction_method": "pypdf_text",
            "extracted_text": "Required Attachments: Applicants must attach official academic transcript.",
        }
    ]
    fields = [_field("d1", "Scholarship_Form.pdf", "Full Name", "Shivarathri Nikhil", "name", req=True)]
    issues, _ = run_deterministic_rules(docs, fields, "Scholarship")
    assert any(
        i.category == "Missing Attachments" and "Transcript" in i.title and i.severity in {"ERROR", "WARNING"}
        for i in issues
    )


def test_scenario_f_valid_application_has_zero_errors_and_high_score():
    docs = [
        {"id": "d1", "filename": "Form.pdf", "document_type": "application_form", "document_role": "filled_form", "extraction_confidence": 0.96, "extraction_method": "pypdf_text", "extracted_text": "Applicant Name *: Shivarathri Nikhil\nEmail *: nikhil@example.com\nPhone *: +1-555-234-5678\nGPA *: 8.4"},
        {"id": "d2", "filename": "Transcript.pdf", "document_type": "transcript", "document_role": "supporting_document", "extraction_confidence": 0.96, "extraction_method": "pypdf_text", "extracted_text": "Student Name: Shivarathri Nikhil\nGPA: 8.4"},
    ]
    fields = [
        _field("d1", "Form.pdf", "Applicant Name", "Shivarathri Nikhil", "name", req=True),
        _field("d1", "Form.pdf", "Email", "nikhil@example.com", "email", req=True),
        _field("d1", "Form.pdf", "Phone", "+1-555-234-5678", "phone", req=True),
        _field("d1", "Form.pdf", "GPA", "8.4", "gpa", req=True),
        _field("d2", "Transcript.pdf", "Student Name", "Shivarathri Nikhil", "name"),
        _field("d2", "Transcript.pdf", "GPA", "8.4", "gpa"),
    ]
    det_issues, _ = run_deterministic_rules(docs, fields, "Scholarship")
    cmp_issues, _, _ = compare_across_documents(docs, fields)
    all_issues = det_issues + cmp_issues
    assert all(i.severity in {"SUCCESS", "INFO"} for i in all_issues)
    score = calculate_readiness_score(all_issues)
    assert score.readiness_score >= 95
    assert score.error_count == 0


def test_scenario_g_gemini_ambiguous_info_returns_needs_user_verification():
    service = GeminiService(api_key="test-key", model="gemini-3.8-flash")
    mock_client = MagicMock()
    mock_interaction = MagicMock()
    mock_interaction.output_text = """
    {
      "issues": [
        {
          "issue_category": "Ambiguous Data",
          "severity": "WARNING",
          "title": "Ambiguous mailing address apartment number",
          "document_name": "Application.pdf",
          "field_name": "Mailing Address",
          "detected_value": "420 Maple Ave",
          "expected_value": "",
          "explanation": "No supporting address document was provided to verify whether an apartment number is missing.",
          "why_it_matters": "Official mail may not be delivered without complete unit details.",
          "evidence": "Application.pdf Page 1: Mailing Address: 420 Maple Ave",
          "suggested_fix": "needs_user_verification",
          "needs_user_verification": true,
          "confidence_score": 0.62
        }
      ]
    }
    """
    mock_client.interactions.create.return_value = mock_interaction
    service._client = mock_client

    res = service.compare_documents([{"filename": "Application.pdf"}], "General Form")
    assert isinstance(res, CrossDocComparisonAI)
    assert len(res.issues) == 1
    assert res.issues[0].needs_user_verification is True
    assert res.issues[0].suggested_fix == "needs_user_verification"
