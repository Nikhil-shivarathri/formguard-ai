"""Stage 5: Deterministic Python validation rule engine (12 core rules)."""

from __future__ import annotations

import re
from collections import defaultdict
from dataclasses import dataclass, field
from datetime import datetime
from typing import Any, Optional

from app.services.field_extractor import ExtractedFieldCandidate

EMAIL_REGEX = re.compile(r"^[A-Za-z0-9._%+-]+@[A-Za-z0-9.-]+\.[A-Za-z]{2,}$")
PHONE_ALLOWED_REGEX = re.compile(r"^\+?[\d\s().-]{7,22}$")


@dataclass
class RuleIssue:
    document_id: Optional[str]
    document_name: str
    title: str
    severity: str  # ERROR | WARNING | INFO | SUCCESS
    category: str
    source_engine: str  # deterministic | cross_document | ai_gemini
    field_name: str
    detected_value: str
    expected_value: str
    explanation: str
    why_it_matters: str
    suggested_correction: str
    needs_user_verification: bool
    confidence_score: float
    evidence_reference: str
    comparison_evidence: list[dict[str, Any]] = field(default_factory=list)


@dataclass
class RuleRecord:
    rule_id: str
    rule_name: str
    engine: str
    status: str  # passed | failed | warning | info
    details: str


def parse_flexible_date(raw: str) -> Optional[datetime]:
    """Parse common application date formats safely."""
    cleaned = raw.strip()
    if not cleaned:
        return None
    for fmt in (
        "%Y-%m-%d",
        "%d/%m/%Y",
        "%m/%d/%Y",
        "%d-%m-%Y",
        "%m-%d-%Y",
        "%Y/%m/%d",
        "%B %d, %Y",
        "%b %d, %Y",
        "%d %B %Y",
        "%d %b %Y",
    ):
        try:
            return datetime.strptime(cleaned, fmt)
        except ValueError:
            continue
    return None


def _parse_gpa_value(raw: str) -> Optional[tuple[float, Optional[float]]]:
    """Extract numeric GPA and optional scale (e.g. '8.4/10' or '3.72 / 4.0')."""
    m = re.search(r"(\d+(?:\.\d+)?)\s*(?:/\s*(\d+(?:\.\d+)?))?", raw.strip())
    if not m:
        return None
    val = float(m.group(1))
    scale = float(m.group(2)) if m.group(2) else None
    return val, scale


def run_deterministic_rules(
    documents: list[dict[str, Any]],
    fields: list[ExtractedFieldCandidate],
    analysis_category: str,
) -> tuple[list[RuleIssue], list[RuleRecord]]:
    """Run all 12 deterministic validation rules and return issues + rule audit log."""
    issues: list[RuleIssue] = []
    records: list[RuleRecord] = []

    # Group fields by document
    fields_by_doc: dict[str, list[ExtractedFieldCandidate]] = defaultdict(list)
    for f in fields:
        fields_by_doc[f.document_id].append(f)

    # Rule 1: Missing required fields
    missing_req_count = 0
    for f in fields:
        if f.is_required and not f.field_value.strip():
            missing_req_count += 1
            issues.append(
                RuleIssue(
                    document_id=f.document_id,
                    document_name=f.document_name,
                    title=f"Missing required field: {f.field_label}",
                    severity="ERROR",
                    category="Completeness",
                    source_engine="deterministic",
                    field_name=f.field_label,
                    detected_value="[Empty]",
                    expected_value="Non-empty required entry",
                    explanation=f"The required field '{f.field_label}' in {f.document_name} (Page {f.page_number}) is empty.",
                    why_it_matters="Applications with blank mandatory fields are commonly rejected or delayed automatically.",
                    suggested_correction="Provide the required value before submitting.",
                    needs_user_verification=True,
                    confidence_score=0.98,
                    evidence_reference=f"{f.document_name} • Page {f.page_number} • {f.section}: {f.source_excerpt}",
                )
            )
    records.append(
        RuleRecord(
            rule_id="RULE-01",
            rule_name="Missing required fields",
            engine="deterministic",
            status="failed" if missing_req_count else "passed",
            details=f"{missing_req_count} missing required field(s) detected." if missing_req_count else "All detected required fields are populated.",
        )
    )

    # Rule 2: Invalid email formats
    email_errors = 0
    email_checked = 0
    for f in fields:
        if f.semantic_type == "email" and f.field_value.strip():
            email_checked += 1
            val = f.field_value.strip()
            if not EMAIL_REGEX.match(val):
                email_errors += 1
                suggested = f"{val}.com" if re.match(r"^[^@\s]+@gmail$", val, re.IGNORECASE) else "Verify and enter a valid email (e.g., name@domain.com)"
                issues.append(
                    RuleIssue(
                        document_id=f.document_id,
                        document_name=f.document_name,
                        title=f"Invalid email format: {f.field_label}",
                        severity="ERROR",
                        category="Format Validation",
                        source_engine="deterministic",
                        field_name=f.field_label,
                        detected_value=val,
                        expected_value="name@domain.tld",
                        explanation=f"'{val}' in '{f.field_label}' is missing a valid top-level domain or standard email structure.",
                        why_it_matters="Confirmation receipts, interview invites, or portal status updates will bounce if your email is malformed.",
                        suggested_correction=suggested,
                        needs_user_verification=True,
                        confidence_score=0.99,
                        evidence_reference=f"{f.document_name} • Page {f.page_number}: {f.source_excerpt}",
                    )
                )
    records.append(
        RuleRecord(
            rule_id="RULE-02",
            rule_name="Email format validation",
            engine="deterministic",
            status="failed" if email_errors else "passed",
            details=f"{email_errors} invalid email(s) out of {email_checked} checked." if email_checked else "No email fields populated to check.",
        )
    )

    # Rule 3: Invalid phone number formats
    phone_errors = 0
    phone_checked = 0
    for f in fields:
        if f.semantic_type == "phone" and f.field_value.strip():
            phone_checked += 1
            val = f.field_value.strip()
            digits = re.sub(r"\D", "", val)
            if not PHONE_ALLOWED_REGEX.match(val) or not (7 <= len(digits) <= 15):
                phone_errors += 1
                issues.append(
                    RuleIssue(
                        document_id=f.document_id,
                        document_name=f.document_name,
                        title=f"Invalid phone number format: {f.field_label}",
                        severity="ERROR",
                        category="Format Validation",
                        source_engine="deterministic",
                        field_name=f.field_label,
                        detected_value=val,
                        expected_value="7–15 digits (e.g., +1-555-234-5678)",
                        explanation=f"The phone number '{val}' has {len(digits)} digits or invalid characters.",
                        why_it_matters="Automated verification and recruiter/admissions callbacks fail with malformed phone numbers.",
                        suggested_correction="Include country/area code with 7–15 digits.",
                        needs_user_verification=True,
                        confidence_score=0.95,
                        evidence_reference=f"{f.document_name} • Page {f.page_number}: {f.source_excerpt}",
                    )
                )
    records.append(
        RuleRecord(
            rule_id="RULE-03",
            rule_name="Phone number validation",
            engine="deterministic",
            status="failed" if phone_errors else "passed",
            details=f"{phone_errors} invalid phone number(s) out of {phone_checked} checked.",
        )
    )

    # Rule 4: Incorrect date formats & Rule 10: Inconsistent dates
    date_errors = 0
    inconsistent_dates = 0
    dob_dates: list[tuple[ExtractedFieldCandidate, datetime]] = []
    grad_or_edu_dates: list[tuple[ExtractedFieldCandidate, datetime]] = []
    expiry_dates: list[tuple[ExtractedFieldCandidate, datetime]] = []

    for f in fields:
        if f.semantic_type in {"date", "dob"} and f.field_value.strip():
            val = f.field_value.strip()
            # Ignore ranges like "2021 - 2025" unless clearly a single invalid date
            if re.search(r"\b(present|current)\b", val, re.IGNORECASE) or re.match(r"^\d{4}\s*[-–]\s*\d{4}$", val):
                continue
            parsed = parse_flexible_date(val)
            if parsed is None:
                date_errors += 1
                issues.append(
                    RuleIssue(
                        document_id=f.document_id,
                        document_name=f.document_name,
                        title=f"Unrecognized or invalid date format: {f.field_label}",
                        severity="ERROR",
                        category="Format Validation",
                        source_engine="deterministic",
                        field_name=f.field_label,
                        detected_value=val,
                        expected_value=f.validation_requirement or "YYYY-MM-DD",
                        explanation=f"The date '{val}' in '{f.field_label}' is not a valid calendar date in a standard format.",
                        why_it_matters="Form parsers often reject invalid dates (such as month > 12 or swapped DD/MM).",
                        suggested_correction="Use an unambiguous ISO format like YYYY-MM-DD (or the format requested on the form).",
                        needs_user_verification=True,
                        confidence_score=0.92,
                        evidence_reference=f"{f.document_name} • Page {f.page_number}: {f.source_excerpt}",
                    )
                )
            else:
                # Check explicit format requirement if specified (e.g. YYYY-MM-DD)
                if f.validation_requirement and "YYYY-MM-DD" in f.validation_requirement.upper():
                    if not re.match(r"^\d{4}-\d{2}-\d{2}$", val):
                        date_errors += 1
                        issues.append(
                            RuleIssue(
                                document_id=f.document_id,
                                document_name=f.document_name,
                                title=f"Date format does not match YYYY-MM-DD: {f.field_label}",
                                severity="WARNING",
                                category="Format Validation",
                                source_engine="deterministic",
                                field_name=f.field_label,
                                detected_value=val,
                                expected_value=parsed.strftime("%Y-%m-%d"),
                                explanation=f"The form requests YYYY-MM-DD, but '{val}' uses a different date format.",
                                why_it_matters="Strict date validators may reject non-ISO formats or misread day/month order.",
                                suggested_correction=parsed.strftime("%Y-%m-%d"),
                                needs_user_verification=False,
                                confidence_score=0.94,
                                evidence_reference=f"{f.document_name} • Page {f.page_number}: {f.source_excerpt}",
                            )
                        )
                low_lbl = f.field_label.lower()
                if f.semantic_type == "dob" or "birth" in low_lbl:
                    dob_dates.append((f, parsed))
                    if parsed > datetime.now():
                        inconsistent_dates += 1
                        issues.append(
                            RuleIssue(
                                document_id=f.document_id,
                                document_name=f.document_name,
                                title="Date of birth is in the future",
                                severity="ERROR",
                                category="Date Logic",
                                source_engine="deterministic",
                                field_name=f.field_label,
                                detected_value=val,
                                expected_value="Past date",
                                explanation=f"Date of birth '{val}' is in the future.",
                                why_it_matters="An impossible birth date causes immediate identity verification failure.",
                                suggested_correction="Verify and correct the birth year.",
                                needs_user_verification=True,
                                confidence_score=0.99,
                                evidence_reference=f"{f.document_name} • Page {f.page_number}: {f.source_excerpt}",
                            )
                        )
                if "graduat" in low_lbl or "completion" in low_lbl:
                    grad_or_edu_dates.append((f, parsed))
                if "expir" in low_lbl:
                    expiry_dates.append((f, parsed))
                    if parsed < datetime.now():
                        inconsistent_dates += 1
                        issues.append(
                            RuleIssue(
                                document_id=f.document_id,
                                document_name=f.document_name,
                                title=f"Expired document date: {f.field_label}",
                                severity="WARNING",
                                category="Date Logic",
                                source_engine="deterministic",
                                field_name=f.field_label,
                                detected_value=val,
                                expected_value="Valid future expiration date",
                                explanation=f"The date '{val}' for '{f.field_label}' is already in the past.",
                                why_it_matters="Expired identity or supporting documents are commonly rejected.",
                                suggested_correction="Upload a renewed/valid document or verify the expiration date.",
                                needs_user_verification=True,
                                confidence_score=0.93,
                                evidence_reference=f"{f.document_name} • Page {f.page_number}: {f.source_excerpt}",
                            )
                        )

    # Check DOB vs graduation date timeline consistency
    for dob_f, dob_dt in dob_dates:
        for grad_f, grad_dt in grad_or_edu_dates:
            if grad_dt <= dob_dt:
                inconsistent_dates += 1
                issues.append(
                    RuleIssue(
                        document_id=grad_f.document_id,
                        document_name=grad_f.document_name,
                        title="Inconsistent timeline: Graduation date before birth date",
                        severity="ERROR",
                        category="Date Logic",
                        source_engine="deterministic",
                        field_name=grad_f.field_label,
                        detected_value=grad_f.field_value,
                        expected_value=f"After {dob_f.field_value}",
                        explanation=f"Graduation date ({grad_f.field_value}) cannot be earlier than date of birth ({dob_f.field_value}).",
                        why_it_matters="Conflicting chronological dates signal a data entry error.",
                        suggested_correction="Verify both birth and graduation years.",
                        needs_user_verification=True,
                        confidence_score=0.99,
                        evidence_reference=f"{grad_f.document_name} • Page {grad_f.page_number}",
                    )
                )

    records.append(
        RuleRecord(
            rule_id="RULE-04",
            rule_name="Date format validation",
            engine="deterministic",
            status="failed" if date_errors else "passed",
            details=f"{date_errors} date format issue(s) found.",
        )
    )
    records.append(
        RuleRecord(
            rule_id="RULE-10",
            rule_name="Date timeline consistency",
            engine="deterministic",
            status="failed" if inconsistent_dates else "passed",
            details=f"{inconsistent_dates} chronological inconsistency(ies) found.",
        )
    )

    # Rule 5: Invalid numerical values & Rule 11: GPA/CGPA scale validation
    numeric_errors = 0
    gpa_values_in_doc: list[tuple[ExtractedFieldCandidate, float, Optional[float]]] = []
    for f in fields:
        val = f.field_value.strip()
        if not val:
            continue
        if f.semantic_type == "gpa":
            parsed_gpa = _parse_gpa_value(val)
            if parsed_gpa is None:
                numeric_errors += 1
                issues.append(
                    RuleIssue(
                        document_id=f.document_id,
                        document_name=f.document_name,
                        title=f"Non-numeric GPA value: {f.field_label}",
                        severity="ERROR",
                        category="Numeric Validation",
                        source_engine="deterministic",
                        field_name=f.field_label,
                        detected_value=val,
                        expected_value="Numeric GPA (e.g., 3.8 or 8.4/10)",
                        explanation=f"Expected a numeric GPA in '{f.field_label}', but found '{val}'.",
                        why_it_matters="Forms require numeric GPA values for automated eligibility filtering.",
                        suggested_correction="Enter a valid numeric GPA.",
                        needs_user_verification=True,
                        confidence_score=0.94,
                        evidence_reference=f"{f.document_name} • Page {f.page_number}: {f.source_excerpt}",
                    )
                )
            else:
                gpa_num, scale = parsed_gpa
                max_allowed = scale if scale else 10.0
                if gpa_num < 0 or gpa_num > max_allowed:
                    numeric_errors += 1
                    issues.append(
                        RuleIssue(
                            document_id=f.document_id,
                            document_name=f.document_name,
                            title=f"Out-of-range GPA value: {f.field_label}",
                            severity="ERROR",
                            category="Numeric Validation",
                            source_engine="deterministic",
                            field_name=f.field_label,
                            detected_value=val,
                            expected_value=f"0.0 – {max_allowed}",
                            explanation=f"GPA '{val}' exceeds the maximum scale ({max_allowed}).",
                            why_it_matters="Impossible GPA scores trigger validation errors on submission portals.",
                            suggested_correction=f"Verify GPA on a 0.0–{max_allowed} scale.",
                            needs_user_verification=True,
                            confidence_score=0.97,
                            evidence_reference=f"{f.document_name} • Page {f.page_number}: {f.source_excerpt}",
                        )
                    )
                else:
                    gpa_values_in_doc.append((f, gpa_num, scale))
        elif f.semantic_type == "numeric":
            num_m = re.search(r"-?\d+(?:\.\d+)?", val.replace(",", ""))
            if not num_m:
                numeric_errors += 1
                issues.append(
                    RuleIssue(
                        document_id=f.document_id,
                        document_name=f.document_name,
                        title=f"Invalid numerical value: {f.field_label}",
                        severity="WARNING",
                        category="Numeric Validation",
                        source_engine="deterministic",
                        field_name=f.field_label,
                        detected_value=val,
                        expected_value="Numeric value",
                        explanation=f"Field '{f.field_label}' appears to expect a number, but contains '{val}'.",
                        why_it_matters="Non-numeric text in numerical fields can break automated scoring.",
                        suggested_correction="Verify whether a plain numeric value is expected.",
                        needs_user_verification=True,
                        confidence_score=0.82,
                        evidence_reference=f"{f.document_name} • Page {f.page_number}: {f.source_excerpt}",
                    )
                )
            elif float(num_m.group(0)) < 0:
                numeric_errors += 1
                issues.append(
                    RuleIssue(
                        document_id=f.document_id,
                        document_name=f.document_name,
                        title=f"Negative number detected: {f.field_label}",
                        severity="ERROR",
                        category="Numeric Validation",
                        source_engine="deterministic",
                        field_name=f.field_label,
                        detected_value=val,
                        expected_value="Non-negative number",
                        explanation=f"'{f.field_label}' has a negative value ({val}).",
                        why_it_matters="Negative values for age, credits, scores, or years indicate a typo.",
                        suggested_correction="Enter a non-negative value.",
                        needs_user_verification=True,
                        confidence_score=0.95,
                        evidence_reference=f"{f.document_name} • Page {f.page_number}: {f.source_excerpt}",
                    )
                )

    # Rule 11 internal check: multiple differing GPA values within same analysis
    gpa_diffs = 0
    if len(gpa_values_in_doc) >= 2:
        distinct_gpas = {round(g, 3) for _, g, _ in gpa_values_in_doc}
        if len(distinct_gpas) > 1:
            gpa_diffs = len(distinct_gpas) - 1
    records.append(
        RuleRecord(
            rule_id="RULE-05",
            rule_name="Numerical value bounds",
            engine="deterministic",
            status="failed" if numeric_errors else "passed",
            details=f"{numeric_errors} numerical issue(s) detected.",
        )
    )
    records.append(
        RuleRecord(
            rule_id="RULE-11",
            rule_name="GPA/CGPA consistency pre-check",
            engine="deterministic",
            status="warning" if gpa_diffs else "passed",
            details="Multiple GPA entries detected for cross-document comparison." if gpa_diffs else "GPA entries are consistent or single-source.",
        )
    )

    # Rule 6: Word and character limits
    limit_issues = 0
    for f in fields:
        if not f.validation_requirement or not f.field_value.strip():
            continue
        req = f.validation_requirement
        words = len(f.field_value.split())
        chars = len(f.field_value)
        max_word_m = re.search(r"max(?:imum)?\s+(\d+)\s+words?", req, re.IGNORECASE)
        min_word_m = re.search(r"min(?:imum)?\s+(\d+)\s+words?", req, re.IGNORECASE)
        max_char_m = re.search(r"max(?:imum)?\s+(\d+)\s+(?:chars?|characters?)", req, re.IGNORECASE)
        if max_word_m and words > int(max_word_m.group(1)):
            limit_issues += 1
            limit = int(max_word_m.group(1))
            issues.append(
                RuleIssue(
                    document_id=f.document_id,
                    document_name=f.document_name,
                    title=f"Word limit exceeded in {f.field_label}",
                    severity="ERROR",
                    category="Length Limits",
                    source_engine="deterministic",
                    field_name=f.field_label,
                    detected_value=f"{words} words",
                    expected_value=f"<= {limit} words",
                    explanation=f"'{f.field_label}' currently has {words} words, exceeding the {limit}-word limit.",
                    why_it_matters="Portals often truncate or block submission when essays exceed the word limit.",
                    suggested_correction=f"Trim by at least {words - limit} words to stay within {limit} words.",
                    needs_user_verification=True,
                    confidence_score=0.98,
                    evidence_reference=f"{f.document_name} • Page {f.page_number}",
                )
            )
        if min_word_m and words < int(min_word_m.group(1)):
            limit_issues += 1
            limit = int(min_word_m.group(1))
            issues.append(
                RuleIssue(
                    document_id=f.document_id,
                    document_name=f.document_name,
                    title=f"Below minimum word count in {f.field_label}",
                    severity="WARNING",
                    category="Length Limits",
                    source_engine="deterministic",
                    field_name=f.field_label,
                    detected_value=f"{words} words",
                    expected_value=f">= {limit} words",
                    explanation=f"'{f.field_label}' has {words} words, below the recommended minimum of {limit} words.",
                    why_it_matters="Short responses may fail minimum review thresholds.",
                    suggested_correction=f"Expand response by at least {limit - words} words.",
                    needs_user_verification=True,
                    confidence_score=0.95,
                    evidence_reference=f"{f.document_name} • Page {f.page_number}",
                )
            )
        if max_char_m and chars > int(max_char_m.group(1)):
            limit_issues += 1
            limit = int(max_char_m.group(1))
            issues.append(
                RuleIssue(
                    document_id=f.document_id,
                    document_name=f.document_name,
                    title=f"Character limit exceeded in {f.field_label}",
                    severity="ERROR",
                    category="Length Limits",
                    source_engine="deterministic",
                    field_name=f.field_label,
                    detected_value=f"{chars} characters",
                    expected_value=f"<= {limit} characters",
                    explanation=f"'{f.field_label}' has {chars} characters, exceeding the {limit}-character cap.",
                    why_it_matters="Extra characters will be cut off on submission.",
                    suggested_correction=f"Shorten by {chars - limit} characters.",
                    needs_user_verification=True,
                    confidence_score=0.98,
                    evidence_reference=f"{f.document_name} • Page {f.page_number}",
                )
            )
    records.append(
        RuleRecord(
            rule_id="RULE-06",
            rule_name="Word and character limits",
            engine="deterministic",
            status="failed" if limit_issues else "passed",
            details=f"{limit_issues} length limit violation(s) found.",
        )
    )

    # Rule 7: Missing supporting documents
    uploaded_types = {d.get("document_type", "other") for d in documents}
    all_text_lower = "\n".join(d.get("extracted_text", "") for d in documents).lower()
    missing_docs = 0

    attachment_checks = [
        ("transcript", ["transcript", "academic record", "grade sheet"]),
        ("identity_document", ["passport", "government id", "national id", "photo id", "identity document"]),
        ("resume", ["resume", "curriculum vitae", "cv"]),
        ("recommendation_letter", ["recommendation letter", "letter of recommendation", "reference letter"]),
        ("bank_statement", ["bank statement", "financial statement", "proof of funds"]),
    ]

    # Check explicit mentions of required documents inside forms/instructions
    form_texts = [
        d.get("extracted_text", "").lower()
        for d in documents
        if d.get("document_type") == "application_form" or d.get("document_role") in {"blank_form", "filled_form", "reference_document"}
    ]
    requirement_corpus = "\n".join(form_texts) if form_texts else all_text_lower

    for expected_doc_type, keywords in attachment_checks:
        if expected_doc_type in uploaded_types:
            continue
        for kw in keywords:
            pattern = re.compile(rf"(required|attach|submit|upload|include|must provide|mandatory)[^\n.]{{0,60}}\b{re.escape(kw)}\b|\b{re.escape(kw)}\b[^\n.]{{0,40}}(required|mandatory|attached)", re.IGNORECASE)
            match = pattern.search(requirement_corpus)
            if match:
                missing_docs += 1
                is_strict_req = "required" in match.group(0).lower() or "mandatory" in match.group(0).lower() or "must" in match.group(0).lower()
                issues.append(
                    RuleIssue(
                        document_id=None,
                        document_name="Package Attachments",
                        title=f"Missing required supporting document: {expected_doc_type.replace('_', ' ').title()}",
                        severity="ERROR" if is_strict_req else "WARNING",
                        category="Missing Attachments",
                        source_engine="deterministic",
                        field_name="Supporting Documents",
                        detected_value="Not uploaded",
                        expected_value=expected_doc_type.replace("_", " ").title(),
                        explanation=f"The form instructions reference a required {expected_doc_type.replace('_', ' ')} ('{match.group(0).strip()}'), but no matching document was uploaded in this package.",
                        why_it_matters="Incomplete application packages missing mandatory attachments are often disqualified before review.",
                        suggested_correction=f"Upload your {expected_doc_type.replace('_', ' ')} and re-run analysis.",
                        needs_user_verification=True,
                        confidence_score=0.91,
                        evidence_reference=f"Requirement excerpt: \"{match.group(0).strip()}\"",
                    )
                )
                break

    records.append(
        RuleRecord(
            rule_id="RULE-07",
            rule_name="Required supporting documents",
            engine="deterministic",
            status="failed" if missing_docs else "passed",
            details=f"{missing_docs} missing attachment(s) flagged from form requirements.",
        )
    )

    # Rule 8: Duplicate information across fields in the same document
    dup_count = 0
    for doc_id, doc_fields in fields_by_doc.items():
        seen_labels: dict[str, ExtractedFieldCandidate] = {}
        for f in doc_fields:
            norm_lbl = re.sub(r"[^a-z0-9]+", "", f.field_label.lower())
            if not norm_lbl:
                continue
            if norm_lbl in seen_labels and f.field_value.strip():
                prev = seen_labels[norm_lbl]
                if prev.field_value.strip() and prev.field_value.strip().lower() == f.field_value.strip().lower():
                    dup_count += 1
                    issues.append(
                        RuleIssue(
                            document_id=doc_id,
                            document_name=f.document_name,
                            title=f"Duplicate field entry detected: {f.field_label}",
                            severity="INFO",
                            category="Duplication",
                            source_engine="deterministic",
                            field_name=f.field_label,
                            detected_value=f.field_value,
                            expected_value="Single unique entry",
                            explanation=f"'{f.field_label}' appears twice in {f.document_name} (Pages {prev.page_number} and {f.page_number}).",
                            why_it_matters="Duplicate entries can indicate copy-paste repetition or redundant form blocks.",
                            suggested_correction="Verify whether both occurrences are intentional.",
                            needs_user_verification=True,
                            confidence_score=0.82,
                            evidence_reference=f"{f.document_name} • Pages {prev.page_number} & {f.page_number}",
                        )
                    )
            else:
                seen_labels[norm_lbl] = f
    records.append(
        RuleRecord(
            rule_id="RULE-08",
            rule_name="Duplicate information check",
            engine="deterministic",
            status="info" if dup_count else "passed",
            details=f"{dup_count} duplicate field occurrence(s) detected.",
        )
    )

    # Rule 9: Invalid / low-confidence file format or extraction quality check
    fmt_warnings = 0
    for d in documents:
        conf = float(d.get("extraction_confidence", 1.0))
        method = str(d.get("extraction_method", ""))
        if conf < 0.65 or "unavailable" in method:
            fmt_warnings += 1
            issues.append(
                RuleIssue(
                    document_id=d.get("id"),
                    document_name=d.get("filename", "Document"),
                    title=f"Low text extraction quality in {d.get('filename', 'Document')}",
                    severity="WARNING",
                    category="File Quality",
                    source_engine="deterministic",
                    field_name="Document Readability",
                    detected_value=f"{int(conf * 100)}% extraction confidence ({method})",
                    expected_value=">= 75% readable text or high-res PDF/scan",
                    explanation="This file appears to be a scanned image with low OCR confidence or unavailable local Tesseract OCR.",
                    why_it_matters="Reviewers and automated systems may fail to read blurry scans accurately.",
                    suggested_correction="Upload a higher-resolution scan, native PDF, or enable AI multimodal OCR.",
                    needs_user_verification=True,
                    confidence_score=0.90,
                    evidence_reference=f"{d.get('filename')} • Extraction method: {method}",
                )
            )
    records.append(
        RuleRecord(
            rule_id="RULE-09",
            rule_name="File format & readability check",
            engine="deterministic",
            status="warning" if fmt_warnings else "passed",
            details=f"{fmt_warnings} readability warning(s).",
        )
    )

    # Rule 12: Empty mandatory sections
    section_fields: dict[tuple[str, str], list[ExtractedFieldCandidate]] = defaultdict(list)
    for f in fields:
        section_fields[(f.document_id, f.section)].append(f)

    empty_sections = 0
    for (doc_id, sec_name), sec_list in section_fields.items():
        if sec_name.lower() in {"general", "table data", "pdf form fields"}:
            continue
        if len(sec_list) >= 2 and all(not item.field_value.strip() for item in sec_list):
            empty_sections += 1
            doc_name = sec_list[0].document_name
            issues.append(
                RuleIssue(
                    document_id=doc_id,
                    document_name=doc_name,
                    title=f"Empty section: {sec_name}",
                    severity="ERROR",
                    category="Completeness",
                    source_engine="deterministic",
                    field_name=sec_name,
                    detected_value="0 of {} fields filled".format(len(sec_list)),
                    expected_value="Completed section",
                    explanation=f"All {len(sec_list)} fields under '{sec_name}' in {doc_name} are blank.",
                    why_it_matters="Leaving an entire section blank typically results in an incomplete application.",
                    suggested_correction=f"Complete all applicable fields in '{sec_name}'.",
                    needs_user_verification=True,
                    confidence_score=0.95,
                    evidence_reference=f"{doc_name} • Section: {sec_name}",
                )
            )
    records.append(
        RuleRecord(
            rule_id="RULE-12",
            rule_name="Empty mandatory sections",
            engine="deterministic",
            status="failed" if empty_sections else "passed",
            details=f"{empty_sections} completely empty multi-field section(s).",
        )
    )

    # Emit explicit SUCCESS checks for key passed rules so dashboard shows positive validations clearly
    if missing_req_count == 0 and fields:
        issues.append(
            RuleIssue(
                document_id=None,
                document_name="All Documents",
                title="All detected required fields are populated",
                severity="SUCCESS",
                category="Completeness",
                source_engine="deterministic",
                field_name="Required Fields",
                detected_value="Complete",
                expected_value="Complete",
                explanation="Every field explicitly marked as required contains a non-empty entry.",
                why_it_matters="Completeness prevents immediate automated form rejection.",
                suggested_correction="No action needed.",
                needs_user_verification=False,
                confidence_score=0.97,
                evidence_reference=f"Checked {len(fields)} extracted field(s).",
            )
        )
    if email_checked > 0 and email_errors == 0:
        issues.append(
            RuleIssue(
                document_id=None,
                document_name="All Documents",
                title="Email address format validated",
                severity="SUCCESS",
                category="Format Validation",
                source_engine="deterministic",
                field_name="Email",
                detected_value=f"{email_checked} valid email(s)",
                expected_value="RFC-compliant email format",
                explanation="All extracted email addresses match standard format requirements.",
                why_it_matters="Ensures official correspondence reaches you reliably.",
                suggested_correction="No action needed.",
                needs_user_verification=False,
                confidence_score=0.99,
                evidence_reference=f"Validated {email_checked} email field(s).",
            )
        )
    if phone_checked > 0 and phone_errors == 0:
        issues.append(
            RuleIssue(
                document_id=None,
                document_name="All Documents",
                title="Phone number format validated",
                severity="SUCCESS",
                category="Format Validation",
                source_engine="deterministic",
                field_name="Phone",
                detected_value=f"{phone_checked} valid phone(s)",
                expected_value="7–15 digits",
                explanation="All extracted phone numbers contain valid digit counts and separators.",
                why_it_matters="Supports automated contact verification.",
                suggested_correction="No action needed.",
                needs_user_verification=False,
                confidence_score=0.96,
                evidence_reference=f"Validated {phone_checked} phone field(s).",
            )
        )

    return issues, records
