"""Stage 3: Deterministic + AI-assisted document classification."""

from __future__ import annotations

import re
from dataclasses import dataclass


@dataclass
class ClassificationResult:
    document_type: str
    document_role: str
    confidence: float
    rationale: str


TYPE_KEYWORDS: dict[str, list[str]] = {
    "transcript": [
        "official transcript",
        "academic transcript",
        "grade report",
        "cgpa",
        "cumulative gpa",
        "semester",
        "credits earned",
        "course code",
        "dean's list",
    ],
    "identity_document": [
        "passport",
        "national id",
        "driver's license",
        "driver license",
        "date of birth",
        "nationality",
        "passport no",
        "citizenship",
        "issuing authority",
        "expiry date",
    ],
    "resume": [
        "curriculum vitae",
        "work experience",
        "professional summary",
        "technical skills",
        "education",
        "projects",
        "employment history",
        "references available",
    ],
    "cover_letter": [
        "dear hiring manager",
        "dear selection committee",
        "cover letter",
        "sincerely,",
        "i am writing to express",
        "position of",
    ],
    "bank_statement": [
        "bank statement",
        "account number",
        "opening balance",
        "closing balance",
        "available balance",
        "iban",
        "routing number",
        "transaction history",
    ],
    "recommendation_letter": [
        "letter of recommendation",
        "to whom it may concern",
        "i am pleased to recommend",
        "recommender",
        "strongly recommend",
    ],
    "certificate": [
        "certificate of",
        "hereby certifies",
        "awarded to",
        "completion",
        "certification",
        "accredited",
    ],
    "application_form": [
        "application form",
        "applicant information",
        "personal details",
        "required fields",
        "declaration",
        "signature of applicant",
        "scholarship application",
        "admission form",
        "registration form",
        "submit by",
        "if yes, please",
    ],
}


def classify_document_deterministic(filename: str, text: str) -> ClassificationResult:
    """Classify document type and role (blank form, filled form, supporting, reference)."""
    combined = f"{filename}\n{text}".lower()
    scores: dict[str, int] = {doc_type: 0 for doc_type in TYPE_KEYWORDS}

    for doc_type, keywords in TYPE_KEYWORDS.items():
        for kw in keywords:
            if kw in combined:
                scores[doc_type] += 2 if kw in filename.lower() else 1

    # Extra heuristic for form-like key:value structure
    colon_lines = len(re.findall(r"^[A-Za-z0-9 ()/*_-]{2,45}:\s*.*$", text, flags=re.MULTILINE))
    if colon_lines >= 4:
        scores["application_form"] += 2

    best_type = max(scores, key=lambda k: scores[k])
    best_score = scores[best_type]
    if best_score == 0:
        best_type = "other"
        confidence = 0.55
        rationale = "No strong domain keywords matched; classified as general document."
    else:
        confidence = round(min(0.65 + best_score * 0.05, 0.96), 2)
        rationale = f"Matched {best_score} domain indicators for '{best_type}'."

    # Determine role: blank_form vs filled_form vs supporting_document vs reference_document
    role = "supporting_document"
    if best_type == "application_form":
        # Count filled vs blank fields in Label: Value lines
        kv_matches = re.findall(r"^([A-Za-z0-9 ()/*_-]{2,50}):\s*(.*)$", text, flags=re.MULTILINE)
        if kv_matches:
            non_empty = sum(
                1
                for _, v in kv_matches
                if v.strip() and v.strip() not in {"_", "___", "____", "N/A", "[ ]", "[]"}
            )
            fill_ratio = non_empty / len(kv_matches)
            role = "blank_form" if fill_ratio < 0.25 else "filled_form"
        else:
            role = "blank_form" if ("___" in text or "[ ]" in text) else "filled_form"
    elif best_type == "other" and ("guideline" in combined or "instruction" in combined or "job description" in combined):
        role = "reference_document"

    return ClassificationResult(
        document_type=best_type,
        document_role=role,
        confidence=confidence,
        rationale=rationale,
    )
