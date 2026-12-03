"""Multi-stage FormGuard AI analysis pipeline orchestrator."""

from __future__ import annotations

import copy
import logging
from datetime import datetime, timezone
from pathlib import Path
from typing import Any, Optional

from sqlalchemy.orm import Session
from sqlalchemy.orm.attributes import flag_modified

from app.database import SessionLocal
from app.models.db_models import (
    Analysis,
    Checklist,
    Document,
    ExtractedField,
    Issue,
    ValidationResult,
)
from app.services.classifier import classify_document_deterministic
from app.services.comparator import compare_across_documents
from app.services.extraction import extract_document
from app.services.field_extractor import ExtractedFieldCandidate, extract_fields_deterministic
from app.services.gemini_service import GeminiService
from app.services.ingestion import cleanup_temp_file
from app.services.rule_engine import RuleIssue, RuleRecord, run_deterministic_rules
from app.services.scorer import calculate_readiness_score

logger = logging.getLogger("formguard.pipeline")

PIPELINE_STAGES = [
    (1, "uploading", "Uploading documents"),
    (2, "extracting", "Extracting text"),
    (3, "identifying_fields", "Identifying fields"),
    (4, "understanding", "Understanding document requirements"),
    (5, "comparing", "Comparing supporting documents"),
    (6, "validating", "Running validation rules"),
    (7, "ai_explanations", "Generating AI explanations"),
    (8, "preparing_report", "Preparing the report"),
]


def build_initial_stages(stage1_completed: bool = True) -> list[dict[str, Any]]:
    stages: list[dict[str, Any]] = []
    for num, key, label in PIPELINE_STAGES:
        stages.append(
            {
                "stage": num,
                "key": key,
                "label": label,
                "status": "completed" if (num == 1 and stage1_completed) else "pending",
                "detail": "Files validated and staged safely" if (num == 1 and stage1_completed) else "",
            }
        )
    return stages


def _set_stage(
    db: Session,
    analysis: Analysis,
    stage_num: int,
    status: str,
    detail: str = "",
) -> None:
    stages = copy.deepcopy(analysis.stages_json or build_initial_stages())
    for st in stages:
        if st["stage"] == stage_num:
            st["status"] = status
            if detail:
                st["detail"] = detail
            analysis.current_stage = stage_num
            analysis.current_stage_label = st["label"]
        elif st["stage"] < stage_num and st["status"] == "in_progress":
            st["status"] = "completed"
    analysis.stages_json = stages
    flag_modified(analysis, "stages_json")
    analysis.updated_at = datetime.now(timezone.utc)
    db.add(analysis)
    db.commit()


def _build_default_checklist(
    category: str,
    docs: list[Document],
    issues: list[RuleIssue],
) -> list[dict[str, Any]]:
    items: list[dict[str, Any]] = [
        {
            "title": "Verify applicant identity details across all files",
            "description": "Confirm legal name, date of birth, and ID numbers match your official identification.",
            "category": "Identity",
            "is_required": True,
            "source": "deterministic",
        },
        {
            "title": "Resolve all critical ERROR flags before submission",
            "description": f"Address {sum(1 for i in issues if i.severity == 'ERROR')} critical error(s) identified in your package.",
            "category": "Validation",
            "is_required": True,
            "source": "deterministic",
        },
        {
            "title": "Confirm all cross-document WARNING items",
            "description": f"Review {sum(1 for i in issues if i.severity == 'WARNING')} potential inconsistency warning(s) such as GPA or date differences.",
            "category": "Consistency",
            "is_required": True,
            "source": "deterministic",
        },
        {
            "title": f"Verify all {category} attachments are readable PDFs/scans",
            "description": f"Confirm all {len(docs)} uploaded document(s) are complete, legible, and current.",
            "category": "Attachments",
            "is_required": True,
            "source": "deterministic",
        },
        {
            "title": "Review final PDF report and personal confirmation",
            "description": "Download the FormGuard AI summary report and manually verify portal fields prior to final submission.",
            "category": "Submission",
            "is_required": False,
            "source": "deterministic",
        },
    ]
    return items


def run_analysis_pipeline(
    analysis_id: str,
    document_overrides: Optional[dict[str, dict[str, str]]] = None,
    reanalyze_only: bool = False,
    db_session: Optional[Session] = None,
) -> None:
    """Execute the full multi-stage FormGuard AI analysis pipeline and update DB progress."""
    owns_session = db_session is None
    db = db_session or SessionLocal()

    try:
        analysis = db.get(Analysis, analysis_id)
        if not analysis:
            logger.error("Analysis %s not found.", analysis_id)
            return

        analysis.status = "processing"
        analysis.error_message = None
        if not analysis.stages_json:
            analysis.stages_json = build_initial_stages(stage1_completed=True)
        db.commit()

        docs = db.query(Document).filter(Document.analysis_id == analysis_id).order_by(Document.created_at).all()
        if not docs:
            analysis.status = "failed"
            analysis.error_message = "No documents attached to this analysis."
            db.commit()
            return

        gemini = GeminiService()
        ai_allowed = bool(analysis.ai_consent_granted and gemini.is_configured)
        ai_used_any = False

        # Stage 2: Extract text (skip file re-read on reanalyze if text already extracted and temp cleaned)
        _set_stage(db, analysis, 2, "in_progress", f"Extracting text and structure from {len(docs)} document(s)")
        ocr_fallback = gemini.ocr_image_or_pdf_page if ai_allowed else None
        if ocr_fallback is not None and analysis.ai_consent_granted:
            pass

        doc_records_for_logic: list[dict[str, Any]] = []
        extracted_extras: dict[str, dict[str, Any]] = {}

        for doc in docs:
            needs_extract = (not reanalyze_only) or (not doc.extracted_text and doc.temp_path)
            if needs_extract and doc.temp_path and Path(doc.temp_path).exists():
                try:
                    res = extract_document(
                        Path(doc.temp_path),
                        doc.extension,
                        doc.mime_type,
                        gemini_ocr_fallback=ocr_fallback,
                    )
                    if "gemini_multimodal_ocr" in res.extraction_method:
                        ai_used_any = True
                    doc.page_count = res.page_count
                    doc.extraction_method = res.extraction_method
                    doc.extraction_confidence = res.extraction_confidence
                    doc.extracted_text = res.full_text
                    doc.pages_json = res.pages
                    doc.tables_json = res.tables
                    doc.headings_json = res.headings
                    extracted_extras[doc.id] = {
                        "form_widgets": res.form_widgets,
                        "checkboxes": res.checkboxes,
                    }
                finally:
                    # Automatic temporary file cleanup immediately after extraction
                    if cleanup_temp_file(doc.temp_path):
                        doc.temp_cleaned = True
                        doc.temp_path = None
            else:
                extracted_extras[doc.id] = {"form_widgets": [], "checkboxes": []}

            # Classification (Stage 3 prep) unless user explicitly overrode
            overrides = (document_overrides or {}).get(doc.id, {})
            if overrides.get("document_type") or overrides.get("document_role"):
                if overrides.get("document_type"):
                    doc.document_type = overrides["document_type"]
                if overrides.get("document_role"):
                    doc.document_role = overrides["document_role"]
                doc.classification_confidence = 1.0
            else:
                det_cls = classify_document_deterministic(doc.filename, doc.extracted_text)
                doc.document_type = det_cls.document_type
                doc.document_role = det_cls.document_role
                doc.classification_confidence = det_cls.confidence
                if ai_allowed and det_cls.confidence < 0.78 and doc.extracted_text.strip():
                    ai_cls = gemini.classify_document(doc.filename, doc.extracted_text)
                    if ai_cls is not None:
                        ai_used_any = True
                        doc.document_type = ai_cls.document_type
                        doc.document_role = ai_cls.document_role
                        doc.classification_confidence = ai_cls.confidence

            db.add(doc)
            doc_records_for_logic.append(
                {
                    "id": doc.id,
                    "filename": doc.filename,
                    "document_type": doc.document_type,
                    "document_role": doc.document_role,
                    "extraction_method": doc.extraction_method,
                    "extraction_confidence": doc.extraction_confidence,
                    "extracted_text": doc.extracted_text,
                }
            )
        db.commit()
        _set_stage(db, analysis, 2, "completed", f"Extracted text from {len(docs)} document(s)")

        # Stage 3: Identifying fields
        _set_stage(db, analysis, 3, "in_progress", "Extracting form fields, sections, and semantic types")
        db.query(ExtractedField).filter(ExtractedField.analysis_id == analysis_id).delete()
        all_field_candidates: list[ExtractedFieldCandidate] = []

        for doc in docs:
            extras = extracted_extras.get(doc.id, {})
            doc_fields = extract_fields_deterministic(
                document_id=doc.id,
                document_name=doc.filename,
                pages=doc.pages_json or [{"page_number": 1, "text": doc.extracted_text}],
                tables=doc.tables_json or [],
                form_widgets=extras.get("form_widgets", []),
            )
            # Optional AI field enrichment if very few fields found deterministically and AI consented
            if ai_allowed and len(doc_fields) < 3 and len(doc.extracted_text.strip()) > 60:
                ai_fields = gemini.extract_form_fields(doc.filename, doc.extracted_text)
                if ai_fields and ai_fields.fields:
                    ai_used_any = True
                    existing_lbls = {f.field_label.lower() for f in doc_fields}
                    for af in ai_fields.fields:
                        if af.field_label.lower() not in existing_lbls:
                            doc_fields.append(
                                ExtractedFieldCandidate(
                                    document_id=doc.id,
                                    document_name=doc.filename,
                                    field_label=af.field_label,
                                    field_value=af.field_value,
                                    is_required=af.is_required,
                                    semantic_type=af.semantic_type,
                                    section=af.section,
                                    page_number=af.page_number,
                                    conditional_instruction=af.conditional_instruction,
                                    validation_requirement=af.validation_requirement,
                                    confidence=af.confidence,
                                    source_excerpt=af.source_excerpt,
                                )
                            )
            all_field_candidates.extend(doc_fields)

        for fc in all_field_candidates:
            db.add(
                ExtractedField(
                    analysis_id=analysis_id,
                    document_id=fc.document_id,
                    field_label=fc.field_label,
                    field_value=fc.field_value,
                    is_required=fc.is_required,
                    semantic_type=fc.semantic_type,
                    section=fc.section,
                    page_number=fc.page_number,
                    conditional_instruction=fc.conditional_instruction,
                    validation_requirement=fc.validation_requirement,
                    confidence=fc.confidence,
                    source_excerpt=fc.source_excerpt,
                )
            )
        db.commit()
        _set_stage(db, analysis, 3, "completed", f"Identified {len(all_field_candidates)} structured field(s)")

        # Stage 4: Understanding document requirements
        _set_stage(db, analysis, 4, "in_progress", "Analyzing form instructions and conditional requirements")
        instructions_summary = None
        conditional_issues: list[RuleIssue] = []

        # Deterministic conditional requirement checks ("If yes, provide details")
        for fc in all_field_candidates:
            if fc.conditional_instruction:
                val_low = fc.field_value.strip().lower()
                if val_low in {"yes", "y", "true"} or not fc.field_value.strip():
                    # Check if follow-up details appear missing
                    conditional_issues.append(
                        RuleIssue(
                            document_id=fc.document_id,
                            document_name=fc.document_name,
                            title=f"Conditional requirement needs check: {fc.field_label}",
                            severity="WARNING" if val_low in {"yes", "y", "true"} else "INFO",
                            category="Conditional Logic",
                            source_engine="deterministic",
                            field_name=fc.field_label,
                            detected_value=fc.field_value or "[Empty]",
                            expected_value="Follow-up details if condition applies",
                            explanation=(
                                f"Conditional instruction detected ('{fc.conditional_instruction}'). "
                                "Verify that all required follow-up details are provided."
                            ),
                            why_it_matters="Missing conditional explanations frequently cause requests for evidence or delays.",
                            suggested_correction="needs_user_verification",
                            needs_user_verification=True,
                            confidence_score=0.84,
                            evidence_reference=f"{fc.document_name} • Page {fc.page_number}: {fc.source_excerpt}",
                        )
                    )

        primary_forms = [d for d in docs if d.document_type == "application_form"] or docs[:1]
        if ai_allowed and primary_forms and primary_forms[0].extracted_text.strip():
            instructions_summary = gemini.understand_form_instructions(
                primary_forms[0].filename, primary_forms[0].extracted_text, analysis.category
            )
            if instructions_summary is not None:
                ai_used_any = True
                for cond in instructions_summary.conditional_requirements:
                    if cond.triggered and cond.missing_detail:
                        conditional_issues.append(
                            RuleIssue(
                                document_id=primary_forms[0].id,
                                document_name=primary_forms[0].filename,
                                title="Triggered conditional requirement may lack details",
                                severity="WARNING",
                                category="Conditional Logic",
                                source_engine="ai_gemini",
                                field_name="Conditional Section",
                                detected_value="Condition triggered",
                                expected_value=cond.missing_detail,
                                explanation=f"Based on '{cond.condition_text}', {cond.missing_detail}",
                                why_it_matters="Conditional follow-ups are mandatory when the trigger condition is true.",
                                suggested_correction="needs_user_verification",
                                needs_user_verification=True,
                                confidence_score=cond.confidence,
                                evidence_reference=f"{primary_forms[0].filename} • Page {cond.page_number}",
                            )
                        )

        _set_stage(db, analysis, 4, "completed", "Document requirements and conditional logic evaluated")

        # Stage 5: Comparing supporting documents
        _set_stage(db, analysis, 5, "in_progress", "Comparing entities across uploaded documents")
        xdoc_issues, comparison_groups, xdoc_records = compare_across_documents(
            doc_records_for_logic, all_field_candidates
        )
        analysis.comparison_summary_json = comparison_groups
        db.commit()
        _set_stage(db, analysis, 5, "completed", f"Compared {len(comparison_groups)} cross-document entity group(s)")

        # Stage 6: Running validation rules
        _set_stage(db, analysis, 6, "in_progress", "Running deterministic validation rules")
        rule_issues, rule_records = run_deterministic_rules(
            doc_records_for_logic, all_field_candidates, analysis.category
        )
        all_issues: list[RuleIssue] = [*rule_issues, *conditional_issues, *xdoc_issues]
        all_rule_records: list[RuleRecord] = [*rule_records, *xdoc_records]
        _set_stage(db, analysis, 6, "completed", f"Executed {len(all_rule_records)} deterministic validation rules")

        # Stage 7: Generating AI explanations & semantic checks (strictly consent-gated)
        if ai_allowed:
            _set_stage(db, analysis, 7, "in_progress", "Running Gemini AI semantic checks and explanations")
            doc_summaries = [
                {
                    "filename": d.filename,
                    "document_type": d.document_type,
                    "document_role": d.document_role,
                    "fields": [
                        {"label": fc.field_label, "value": fc.field_value, "type": fc.semantic_type}
                        for fc in all_field_candidates
                        if fc.document_id == d.id
                    ][:30],
                    "excerpt": d.extracted_text[:1500],
                }
                for d in docs
            ]
            ai_cmp = gemini.compare_documents(doc_summaries, analysis.category)
            if ai_cmp is not None:
                ai_used_any = True
                existing_titles = {i.title.lower() for i in all_issues}
                for ai_item in ai_cmp.issues:
                    if ai_item.title.lower() in existing_titles:
                        continue
                    all_issues.append(
                        RuleIssue(
                            document_id=None,
                            document_name=ai_item.document_name or "Cross-Document AI Review",
                            title=ai_item.title,
                            severity=ai_item.severity,
                            category=ai_item.issue_category,
                            source_engine="ai_gemini",
                            field_name=ai_item.field_name,
                            detected_value=ai_item.detected_value,
                            expected_value=ai_item.expected_value,
                            explanation=ai_item.explanation,
                            why_it_matters=ai_item.why_it_matters,
                            suggested_correction=ai_item.suggested_fix,
                            needs_user_verification=ai_item.needs_user_verification
                            or ai_item.suggested_fix == "needs_user_verification",
                            confidence_score=ai_item.confidence_score,
                            evidence_reference=ai_item.evidence,
                        )
                    )

            missing_ai = gemini.analyse_missing_information(
                analysis.category,
                doc_summaries,
                [{"title": i.title, "field": i.field_name, "severity": i.severity} for i in all_issues],
            )
            if missing_ai is not None:
                ai_used_any = True
                existing_titles = {i.title.lower() for i in all_issues}
                for ai_item in missing_ai.issues:
                    if ai_item.title.lower() in existing_titles:
                        continue
                    all_issues.append(
                        RuleIssue(
                            document_id=None,
                            document_name=ai_item.document_name or "AI Context Review",
                            title=ai_item.title,
                            severity=ai_item.severity,
                            category=ai_item.issue_category,
                            source_engine="ai_gemini",
                            field_name=ai_item.field_name,
                            detected_value=ai_item.detected_value,
                            expected_value=ai_item.expected_value,
                            explanation=ai_item.explanation,
                            why_it_matters=ai_item.why_it_matters,
                            suggested_correction=ai_item.suggested_fix,
                            needs_user_verification=ai_item.needs_user_verification
                            or ai_item.suggested_fix == "needs_user_verification",
                            confidence_score=ai_item.confidence_score,
                            evidence_reference=ai_item.evidence,
                        )
                    )
            if ai_used_any:
                _set_stage(db, analysis, 7, "completed", "AI semantic checks and explanations generated")
            else:
                _set_stage(
                    db,
                    analysis,
                    7,
                    "completed",
                    "AI service temporarily busy — deterministic rules and comparisons completed",
                )
        else:
            reason = (
                "Skipped (cloud AI consent not granted — processed locally)"
                if not analysis.ai_consent_granted
                else "Skipped (GEMINI_API_KEY not configured — deterministic mode)"
            )
            _set_stage(db, analysis, 7, "skipped", reason)

        # Stage 8: Persist issues, validation records, checklist, and compute readiness score
        _set_stage(db, analysis, 8, "in_progress", "Computing readiness score and preparing checklist")

        # Clear prior generated issues/validation/checklists on re-run
        db.query(Issue).filter(Issue.analysis_id == analysis_id).delete()
        db.query(ValidationResult).filter(ValidationResult.analysis_id == analysis_id).delete()
        db.query(Checklist).filter(Checklist.analysis_id == analysis_id).delete()
        db.flush()

        persisted_issues: list[Issue] = []
        for item in all_issues:
            iss = Issue(
                analysis_id=analysis_id,
                document_id=item.document_id,
                document_name=item.document_name,
                title=item.title,
                severity=item.severity,
                category=item.category,
                source_engine=item.source_engine,
                field_name=item.field_name,
                detected_value=item.detected_value,
                expected_value=item.expected_value,
                explanation=item.explanation,
                why_it_matters=item.why_it_matters,
                suggested_correction=item.suggested_correction,
                needs_user_verification=item.needs_user_verification,
                confidence_score=item.confidence_score,
                evidence_reference=item.evidence_reference,
                comparison_evidence_json=item.comparison_evidence,
                review_status="resolved" if item.severity == "SUCCESS" else "unresolved",
            )
            db.add(iss)
            persisted_issues.append(iss)

        for rec in all_rule_records:
            db.add(
                ValidationResult(
                    analysis_id=analysis_id,
                    rule_id=rec.rule_id,
                    rule_name=rec.rule_name,
                    engine=rec.engine,
                    status=rec.status,
                    details=rec.details,
                )
            )

        checklist_items = _build_default_checklist(analysis.category, docs, all_issues)
        if ai_allowed:
            ai_chk = gemini.generate_submission_checklist(
                analysis.category,
                [{"filename": d.filename, "type": d.document_type, "role": d.document_role} for d in docs],
                instructions_summary,
                [i.title for i in all_issues if i.severity in {"ERROR", "WARNING"}],
            )
            if ai_chk and ai_chk.items:
                ai_used_any = True
                checklist_items = [
                    {
                        "title": ci.title,
                        "description": ci.description,
                        "category": ci.category,
                        "is_required": ci.is_required,
                        "source": "ai_gemini",
                    }
                    for ci in ai_chk.items
                ]

        for idx, chk in enumerate(checklist_items):
            db.add(
                Checklist(
                    analysis_id=analysis_id,
                    title=chk["title"],
                    description=chk["description"],
                    category=chk["category"],
                    is_required=chk["is_required"],
                    is_completed=False,
                    source=chk["source"],
                    sort_order=idx,
                )
            )

        score_info = calculate_readiness_score(persisted_issues)
        analysis.readiness_score = score_info.readiness_score
        analysis.error_count = score_info.error_count
        analysis.warning_count = score_info.warning_count
        analysis.info_count = score_info.info_count
        analysis.passed_count = score_info.passed_count
        analysis.recommended_actions_json = score_info.recommended_actions
        analysis.ai_used = ai_used_any
        analysis.status = "completed"
        analysis.completed_at = datetime.now(timezone.utc)

        _set_stage(db, analysis, 8, "completed", f"Report ready • Readiness score: {score_info.readiness_score}/100")
        db.commit()

    except Exception as exc:
        logger.exception("Pipeline error for analysis %s: %s", analysis_id, type(exc).__name__)
        analysis = db.get(Analysis, analysis_id)
        if analysis:
            analysis.status = "failed"
            analysis.error_message = f"Analysis encountered an internal error: {type(exc).__name__}"
            db.commit()
    finally:
        # Ensure no orphaned temporary files remain for this analysis
        docs_left = db.query(Document).filter(Document.analysis_id == analysis_id).all()
        for doc in docs_left:
            if doc.temp_path and cleanup_temp_file(doc.temp_path):
                doc.temp_cleaned = True
                doc.temp_path = None
        db.commit()
        if owns_session:
            db.close()
