"""Stage 4: Structured form field and semantic type extraction."""

from __future__ import annotations

import re
from dataclasses import dataclass
from typing import Any, Optional


@dataclass
class ExtractedFieldCandidate:
    document_id: str
    document_name: str
    field_label: str
    field_value: str
    is_required: bool
    semantic_type: str
    section: str
    page_number: int
    conditional_instruction: Optional[str] = None
    validation_requirement: Optional[str] = None
    confidence: float = 0.88
    source_excerpt: str = ""


def infer_semantic_type(label: str, value: str = "") -> str:
    """Map field label and context to a semantic type."""
    low = label.lower()
    if any(k in low for k in ["email", "e-mail"]):
        return "email"
    if any(k in low for k in ["phone", "mobile", "telephone", "contact no", "cell"]):
        return "phone"
    if any(k in low for k in ["date of birth", "dob", "birth date", "birthday"]):
        return "dob"
    if any(k in low for k in ["gpa", "cgpa", "grade point"]):
        return "gpa"
    if any(
        k in low
        for k in [
            "passport",
            "ssn",
            "national id",
            "id number",
            "student id",
            "license no",
            "registration no",
            "roll no",
        ]
    ):
        return "id_number"
    if any(k in low for k in ["address", "street", "city", "postal", "zip", "country"]):
        return "address"
    if any(k in low for k in ["full name", "applicant name", "student name", "first name", "last name", "surname", "name"]):
        return "name"
    if any(k in low for k in ["date", "deadline", "issued", "expiry", "expiration", "start", "end"]):
        return "date"
    if any(k in low for k in ["essay", "statement", "personal statement", "motivation", "summary", "describe", "why"]):
        return "essay"
    if any(k in low for k in ["income", "salary", "balance", "amount", "fee", "tuition", "financial", "funding"]):
        return "financial"
    if any(k in low for k in ["degree", "university", "college", "major", "institution", "school", "graduation"]):
        return "education"
    if any(k in low for k in ["employer", "company", "job title", "position", "experience", "occupation"]):
        return "employment"
    if any(k in low for k in ["attach", "upload", "transcript", "supporting document", "enclosure"]):
        return "attachment"
    if any(k in low for k in ["age", "credits", "score", "ielts", "toefl", "gre", "sat", "percentage", "marks", "years"]):
        return "numeric"
    if value.strip().lower() in {"yes", "no", "true", "false", "checked", "unchecked"}:
        return "checkbox"
    return "text"


def _detect_required_and_constraints(raw_label: str, context_line: str) -> tuple[str, bool, Optional[str], Optional[str]]:
    is_required = False
    clean_label = raw_label.strip()

    if "*" in clean_label or re.search(r"\((required|mandatory)\)|\[required\]", clean_label, re.IGNORECASE):
        is_required = True
    if re.search(r"\b(required|mandatory)\b", context_line, re.IGNORECASE):
        is_required = True
    if re.search(r"\b(optional)\b", context_line, re.IGNORECASE):
        is_required = False

    clean_label = re.sub(r"\s*\*\s*", " ", clean_label)
    clean_label = re.sub(r"\s*[\(\[]\s*(required|mandatory|optional)\s*[\)\]]\s*", " ", clean_label, flags=re.IGNORECASE)
    clean_label = re.sub(r"\s+", " ", clean_label).strip(" :-")

    validation_req = None
    limit_match = re.search(
        r"(max(?:imum)?\s+\d+\s+(?:words?|chars?|characters?)|min(?:imum)?\s+\d+\s+(?:words?|chars?|characters?)|\d+\s*-\s*\d+\s+words?|YYYY-MM-DD|MM/DD/YYYY|DD/MM/YYYY|4\.0\s*scale|10\.0\s*scale)",
        context_line,
        re.IGNORECASE,
    )
    if limit_match:
        validation_req = limit_match.group(0).strip()

    conditional_instr = None
    cond_match = re.search(r"(if\s+(?:yes|no|applicable|other)[^.\n]{3,120})", context_line, re.IGNORECASE)
    if cond_match:
        conditional_instr = cond_match.group(1).strip()

    return clean_label, is_required, validation_req, conditional_instr


def extract_fields_deterministic(
    document_id: str,
    document_name: str,
    pages: list[dict[str, Any]],
    tables: list[dict[str, Any]],
    form_widgets: list[dict[str, Any]] | None = None,
) -> list[ExtractedFieldCandidate]:
    """Extract structured form fields from extracted pages, tables, and PDF widgets."""
    candidates: list[ExtractedFieldCandidate] = []
    seen_keys: set[tuple[str, int]] = set()

    # 1. PDF AcroForm widgets take priority when present
    for w in form_widgets or []:
        raw_name = str(w.get("field_name") or "").strip()
        if not raw_name:
            continue
        val = str(w.get("field_value") or "").strip()
        page_num = int(w.get("page_number") or 1)
        clean_label, is_req, val_req, cond = _detect_required_and_constraints(raw_name, raw_name)
        key = (clean_label.lower(), page_num)
        if key not in seen_keys:
            seen_keys.add(key)
            candidates.append(
                ExtractedFieldCandidate(
                    document_id=document_id,
                    document_name=document_name,
                    field_label=clean_label,
                    field_value=val,
                    is_required=is_req,
                    semantic_type=infer_semantic_type(clean_label, val),
                    section="PDF Form Fields",
                    page_number=page_num,
                    conditional_instruction=cond,
                    validation_requirement=val_req,
                    confidence=0.95,
                    source_excerpt=f"{raw_name}: {val or '[empty]'}",
                )
            )

    # 2. Line-by-line section + key-value parsing per page
    kv_pattern = re.compile(r"^([A-Za-z0-9 ()/*&#,'_-]{2,70}?)\s*:\s*(.*)$")
    for page in pages:
        page_num = int(page.get("page_number") or 1)
        text = str(page.get("text") or "")
        lines = text.splitlines()
        current_section = "General"

        i = 0
        while i < len(lines):
            line = lines[i].strip()
            if not line:
                i += 1
                continue

            if re.match(r"^(SECTION|PART)\s+[A-Z0-9]+[:.\s-]", line, re.IGNORECASE) or (
                line.isupper() and 4 <= len(line) <= 65 and ":" not in line
            ):
                current_section = line.title() if line.isupper() else line
                i += 1
                continue

            match = kv_pattern.match(line)
            if match:
                raw_label = match.group(1).strip()
                raw_value = match.group(2).strip()

                # Ignore timestamps or URLs masquerading as key:value
                if raw_label.lower() in {"http", "https", "mailto"} or re.match(r"^\d{1,2}$", raw_label):
                    i += 1
                    continue

                # Clean blank placeholders
                if raw_value in {"_", "__", "___", "____", "-----", "[blank]", "(blank)"}:
                    raw_value = ""

                clean_label, is_req, val_req, cond = _detect_required_and_constraints(raw_label, line)
                sem_type = infer_semantic_type(clean_label, raw_value)

                # Capture multi-line essay/statement blocks if next lines are continuation prose
                if sem_type == "essay" or val_req:
                    j = i + 1
                    extra_lines: list[str] = []
                    while j < len(lines):
                        nxt = lines[j].strip()
                        if not nxt or kv_pattern.match(nxt) or re.match(r"^(SECTION|PART)\s+", nxt, re.IGNORECASE):
                            break
                        extra_lines.append(nxt)
                        j += 1
                    if extra_lines:
                        raw_value = (raw_value + " " + " ".join(extra_lines)).strip()
                        i = j - 1

                key = (clean_label.lower(), page_num)
                if clean_label and key not in seen_keys:
                    seen_keys.add(key)
                    candidates.append(
                        ExtractedFieldCandidate(
                            document_id=document_id,
                            document_name=document_name,
                            field_label=clean_label,
                            field_value=raw_value,
                            is_required=is_req,
                            semantic_type=sem_type,
                            section=current_section,
                            page_number=page_num,
                            conditional_instruction=cond,
                            validation_requirement=val_req,
                            confidence=0.90,
                            source_excerpt=line[:220],
                        )
                    )
            else:
                # Detect standalone conditional prompt lines even if not formatted as Key: Value
                cond_only = re.search(r"(If\s+(?:yes|no|applicable)[^.\n]{4,140})", line, re.IGNORECASE)
                if cond_only:
                    cond_label = f"Conditional Response ({current_section})"
                    key = (cond_label.lower(), page_num)
                    if key not in seen_keys:
                        seen_keys.add(key)
                        candidates.append(
                            ExtractedFieldCandidate(
                                document_id=document_id,
                                document_name=document_name,
                                field_label=cond_label,
                                field_value="",
                                is_required=False,
                                semantic_type="text",
                                section=current_section,
                                page_number=page_num,
                                conditional_instruction=cond_only.group(1).strip(),
                                validation_requirement=None,
                                confidence=0.78,
                                source_excerpt=line[:220],
                            )
                        )
            i += 1

    # 3. Extract 2-column table key-values
    for tbl in tables:
        page_num = int(tbl.get("page_number") or 1)
        for row in tbl.get("rows", []):
            if len(row) >= 2:
                raw_label = str(row[0] or "").strip()
                raw_value = str(row[1] or "").strip()
                if not raw_label or len(raw_label) > 70 or raw_label.lower() in {"field", "item", "label"}:
                    continue
                clean_label, is_req, val_req, cond = _detect_required_and_constraints(raw_label, raw_label)
                key = (clean_label.lower(), page_num)
                if clean_label and key not in seen_keys:
                    seen_keys.add(key)
                    candidates.append(
                        ExtractedFieldCandidate(
                            document_id=document_id,
                            document_name=document_name,
                            field_label=clean_label,
                            field_value=raw_value,
                            is_required=is_req,
                            semantic_type=infer_semantic_type(clean_label, raw_value),
                            section="Table Data",
                            page_number=page_num,
                            conditional_instruction=cond,
                            validation_requirement=val_req,
                            confidence=0.86,
                            source_excerpt=f"{raw_label} | {raw_value}"[:220],
                        )
                    )

    return candidates
