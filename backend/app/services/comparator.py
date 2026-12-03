"""Stage 6: Cross-document consistency comparison engine."""

from __future__ import annotations

import re
from collections import defaultdict
from difflib import SequenceMatcher
from typing import Any

from app.services.field_extractor import ExtractedFieldCandidate
from app.services.rule_engine import RuleIssue, RuleRecord, parse_flexible_date

COMPARABLE_TYPES: list[tuple[str, str]] = [
    ("name", "Applicant Name"),
    ("dob", "Date of Birth"),
    ("gpa", "GPA / CGPA"),
    ("email", "Email Address"),
    ("phone", "Phone Number"),
    ("address", "Address"),
    ("id_number", "Identification Number"),
    ("education", "Education Details"),
    ("employment", "Employment Details"),
    ("financial", "Financial Values"),
]


def normalize_text(value: str) -> str:
    return re.sub(r"\s+", " ", re.sub(r"[^\w\s@.+/-]", " ", value.strip().lower())).strip()


def normalize_name(value: str) -> str:
    tokens = re.findall(r"[a-z0-9]+", value.lower())
    return " ".join(tokens)


def normalize_phone(value: str) -> str:
    digits = re.sub(r"\D", "", value)
    return digits[-10:] if len(digits) > 10 else digits


def normalize_id(value: str) -> str:
    return re.sub(r"[^a-z0-9]", "", value.lower())


def normalize_financial(value: str) -> str:
    m = re.search(r"-?\d[\d,]*(?:\.\d+)?", value)
    if not m:
        return normalize_text(value)
    try:
        return f"{float(m.group(0).replace(',', '')):.2f}"
    except ValueError:
        return normalize_text(value)


def _normalize_for_type(entity_type: str, value: str) -> str:
    if entity_type == "name":
        return normalize_name(value)
    if entity_type == "email":
        return value.strip().lower()
    if entity_type == "phone":
        return normalize_phone(value)
    if entity_type == "dob":
        dt = parse_flexible_date(value)
        return dt.strftime("%Y-%m-%d") if dt else normalize_text(value)
    if entity_type == "id_number":
        return normalize_id(value)
    if entity_type == "gpa":
        m = re.search(r"(\d+(?:\.\d+)?)", value)
        return f"{float(m.group(1)):.2f}" if m else normalize_text(value)
    if entity_type == "financial":
        return normalize_financial(value)
    return normalize_text(value)


def _similarity(a: str, b: str) -> float:
    return SequenceMatcher(None, a, b).ratio()


def _source_rank(doc_type: str) -> int:
    """Prefer authoritative supporting records (transcript, passport/ID, bank statement) as expected reference."""
    priority = {
        "transcript": 1,
        "identity_document": 1,
        "bank_statement": 1,
        "certificate": 2,
        "resume": 3,
        "application_form": 4,
    }
    return priority.get(doc_type, 5)


def compare_across_documents(
    documents: list[dict[str, Any]],
    fields: list[ExtractedFieldCandidate],
) -> tuple[list[RuleIssue], list[dict[str, Any]], list[RuleRecord]]:
    """Compare extracted entities across uploaded documents using normalization and fuzzy/numeric matching."""
    doc_lookup = {d["id"]: d for d in documents}
    issues: list[RuleIssue] = []
    comparison_groups: list[dict[str, Any]] = []

    # Group non-empty fields by semantic type across distinct documents
    by_type: dict[str, list[ExtractedFieldCandidate]] = defaultdict(list)
    for f in fields:
        if f.field_value.strip() and f.semantic_type in {t for t, _ in COMPARABLE_TYPES}:
            by_type[f.semantic_type].append(f)

    mismatch_count = 0
    matched_groups = 0

    for entity_type, label in COMPARABLE_TYPES:
        candidates = by_type.get(entity_type, [])
        # Keep one primary entry per document (preferring exact matching label)
        per_doc: dict[str, ExtractedFieldCandidate] = {}
        for c in candidates:
            if c.document_id not in per_doc:
                per_doc[c.document_id] = c

        if len(per_doc) < 2:
            continue

        entries = list(per_doc.values())
        entries.sort(key=lambda item: _source_rank(doc_lookup.get(item.document_id, {}).get("document_type", "other")))

        evidence_items = [
            {
                "document_id": e.document_id,
                "document_name": e.document_name,
                "field_label": e.field_label,
                "value": e.field_value,
                "page_number": e.page_number,
                "excerpt": e.source_excerpt,
            }
            for e in entries
        ]

        norm_values = [_normalize_for_type(entity_type, e.field_value) for e in entries]
        distinct_norms = list(dict.fromkeys(norm_values))

        is_match = len(distinct_norms) == 1
        # Special name token-set check ("Shivarathri Nikhil" vs "Nikhil Shivarathri" or casing/punctuation)
        if not is_match and entity_type == "name":
            token_sets = [set(n.split()) for n in norm_values if n]
            if token_sets and all(ts == token_sets[0] for ts in token_sets):
                is_match = True

        # Fuzzy tolerance for address/education/employment
        if not is_match and entity_type in {"address", "education", "employment"}:
            sims = [_similarity(norm_values[0], nv) for nv in norm_values[1:]]
            if all(s >= 0.84 for s in sims):
                is_match = True

        if is_match:
            matched_groups += 1
            comparison_groups.append(
                {
                    "entity_type": entity_type,
                    "label": label,
                    "status": "MATCH",
                    "summary": f"{label} is consistent across {len(entries)} documents (after whitespace/case normalization).",
                    "values": evidence_items,
                }
            )
            issues.append(
                RuleIssue(
                    document_id=None,
                    document_name="Cross-Document Check",
                    title=f"{label} matches across uploaded documents",
                    severity="SUCCESS",
                    category="Cross-Document Consistency",
                    source_engine="cross_document",
                    field_name=label,
                    detected_value=entries[0].field_value,
                    expected_value=entries[0].field_value,
                    explanation=f"'{label}' matches across {', '.join(e.document_name for e in entries)} after standard formatting normalization.",
                    why_it_matters="Consistent identity and academic records prevent verification holds.",
                    suggested_correction="No action needed.",
                    needs_user_verification=False,
                    confidence_score=0.96,
                    evidence_reference=" | ".join(f"{e.document_name}: {e.field_value}" for e in entries),
                    comparison_evidence=evidence_items,
                )
            )
            continue

        # Mismatch detected: determine whether WARNING (default, per requirement) or ERROR (clear ID/DOB conflict)
        mismatch_count += 1
        ref_entry = entries[0]
        form_entries = [
            e for e in entries if doc_lookup.get(e.document_id, {}).get("document_type") == "application_form"
        ]
        target_entry = form_entries[0] if form_entries else entries[-1]

        if entity_type == "gpa":
            severity = "WARNING"
            title = "GPA mismatch detected across documents"
            explanation = (
                f"{ref_entry.document_name} shows a GPA of {ref_entry.field_value}, "
                f"while {target_entry.document_name} contains {target_entry.field_value}. "
                "Please verify the correct value before submission."
            )
            why = "Reviewers compare self-reported GPA against official transcripts; unexplained discrepancies can delay or jeopardize admission/scholarship review."
            suggested = ref_entry.field_value
            conf = 0.95
        elif entity_type in {"dob", "id_number"}:
            severity = "WARNING"
            title = f"{label} inconsistency detected"
            explanation = (
                f"{ref_entry.document_name} lists '{ref_entry.field_value}', "
                f"whereas {target_entry.document_name} lists '{target_entry.field_value}'."
            )
            why = "Identity numbers and birth dates must match official government or institutional records."
            suggested = ref_entry.field_value
            conf = 0.93
        else:
            severity = "WARNING"
            title = f"{label} differs across documents"
            explanation = (
                f"Detected different {label.lower()} values: {ref_entry.document_name} has '{ref_entry.field_value}' "
                f"and {target_entry.document_name} has '{target_entry.field_value}'. Verify whether this is an intentional variation."
            )
            why = "Cross-document discrepancies can trigger manual verification requests or delays."
            suggested = ref_entry.field_value if _source_rank(doc_lookup.get(ref_entry.document_id, {}).get("document_type", "")) <= 2 else "needs_user_verification"
            conf = 0.85

        comparison_groups.append(
            {
                "entity_type": entity_type,
                "label": label,
                "status": "WARNING",
                "summary": explanation,
                "values": evidence_items,
            }
        )
        issues.append(
            RuleIssue(
                document_id=target_entry.document_id,
                document_name=target_entry.document_name,
                title=title,
                severity=severity,
                category="Cross-Document Consistency",
                source_engine="cross_document",
                field_name=target_entry.field_label or label,
                detected_value=target_entry.field_value,
                expected_value=ref_entry.field_value,
                explanation=explanation,
                why_it_matters=why,
                suggested_correction=suggested,
                needs_user_verification=(suggested == "needs_user_verification" or entity_type != "gpa"),
                confidence_score=conf,
                evidence_reference=" | ".join(
                    f"{e.document_name} (p.{e.page_number}): {e.field_value}" for e in entries
                ),
                comparison_evidence=evidence_items,
            )
        )

    records = [
        RuleRecord(
            rule_id="XDOC-01",
            rule_name="Cross-document entity comparison",
            engine="cross_document",
            status="warning" if mismatch_count else "passed",
            details=f"Compared {len(comparison_groups)} entity group(s): {matched_groups} matched, {mismatch_count} differed.",
        )
    ]

    return issues, comparison_groups, records
