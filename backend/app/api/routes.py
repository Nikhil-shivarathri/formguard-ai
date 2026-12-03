"""FastAPI REST endpoints for FormGuard AI."""

from __future__ import annotations

import uuid
from datetime import datetime, timezone
from io import BytesIO
from typing import Optional

from fastapi import APIRouter, BackgroundTasks, Depends, File, Header, HTTPException, Query, UploadFile
from fastapi.responses import StreamingResponse
from reportlab.lib.pagesizes import LETTER
from reportlab.pdfgen import canvas
from sqlalchemy.orm import Session

from app.config import settings
from app.database import get_db
from app.models.db_models import Analysis, Checklist, Correction, Document, Issue, User
from app.schemas.api import (
    AnalysisDetailOut,
    AnalysisSummaryOut,
    ChecklistItemOut,
    ChecklistUpdateRequest,
    ComparisonEvidenceOut,
    ComparisonGroupOut,
    CorrectionOut,
    DashboardMetricsOut,
    DocumentOut,
    ExtractedFieldOut,
    HealthResponse,
    IssueActionRequest,
    IssueOut,
    PipelineStageOut,
    ReanalyzeRequest,
    StartAnalysisRequest,
    UploadResponse,
    ValidationResultOut,
)
from app.services.classifier import classify_document_deterministic
from app.services.extraction import extract_document, is_tesseract_available
from app.services.ingestion import (
    IngestionValidationError,
    cleanup_expired_temp_files,
    cleanup_temp_file,
    validate_and_stage_upload,
)
from app.services.pipeline import build_initial_stages, run_analysis_pipeline
from app.services.report_generator import generate_analysis_pdf
from app.services.scorer import calculate_readiness_score

router = APIRouter(prefix="/api", tags=["FormGuard AI"])


def _get_or_create_user(db: Session, session_id: Optional[str]) -> User:
    token = (session_id or "").strip() or str(uuid.uuid4())
    user = db.query(User).filter(User.session_token == token).first()
    if not user:
        user = User(session_token=token, display_label="Applicant Session")
        db.add(user)
        db.commit()
        db.refresh(user)
    return user


def _doc_to_out(doc: Document) -> DocumentOut:
    return DocumentOut(
        id=doc.id,
        analysis_id=doc.analysis_id,
        filename=doc.filename,
        mime_type=doc.mime_type,
        extension=doc.extension,
        file_size=doc.file_size,
        document_type=doc.document_type,
        document_role=doc.document_role,
        classification_confidence=doc.classification_confidence,
        page_count=doc.page_count,
        extraction_method=doc.extraction_method,
        extraction_confidence=doc.extraction_confidence,
        headings=doc.headings_json or [],
        extracted_text_preview=(doc.extracted_text or "")[:320],
        temp_cleaned=doc.temp_cleaned,
        created_at=doc.created_at,
    )


def _issue_to_out(issue: Issue) -> IssueOut:
    evidence_list = [
        ComparisonEvidenceOut(**ev) for ev in (issue.comparison_evidence_json or [])
    ]
    return IssueOut(
        id=issue.id,
        analysis_id=issue.analysis_id,
        document_id=issue.document_id,
        document_name=issue.document_name,
        title=issue.title,
        severity=issue.severity,  # type: ignore[arg-type]
        category=issue.category,
        source_engine=issue.source_engine,
        field_name=issue.field_name,
        detected_value=issue.detected_value,
        expected_value=issue.expected_value,
        explanation=issue.explanation,
        why_it_matters=issue.why_it_matters,
        suggested_correction=issue.suggested_correction,
        needs_user_verification=issue.needs_user_verification,
        confidence_score=issue.confidence_score,
        evidence_reference=issue.evidence_reference,
        comparison_evidence=evidence_list,
        review_status=issue.review_status,
        resolved_value=issue.resolved_value,
        created_at=issue.created_at,
        updated_at=issue.updated_at,
    )


def _recalculate_analysis_score(db: Session, analysis: Analysis) -> None:
    issues = db.query(Issue).filter(Issue.analysis_id == analysis.id).all()
    score_info = calculate_readiness_score(issues)
    analysis.readiness_score = score_info.readiness_score
    analysis.error_count = score_info.error_count
    analysis.warning_count = score_info.warning_count
    analysis.info_count = score_info.info_count
    analysis.passed_count = score_info.passed_count
    analysis.recommended_actions_json = score_info.recommended_actions
    analysis.updated_at = datetime.now(timezone.utc)
    db.add(analysis)
    db.commit()


def _analysis_to_detail(analysis: Analysis) -> AnalysisDetailOut:
    doc_names = {d.id: d.filename for d in analysis.documents}
    stages = [PipelineStageOut(**s) for s in (analysis.stages_json or build_initial_stages())]
    comp_groups = [
        ComparisonGroupOut(
            entity_type=g["entity_type"],
            label=g["label"],
            status=g["status"],
            summary=g["summary"],
            values=[ComparisonEvidenceOut(**v) for v in g.get("values", [])],
        )
        for g in (analysis.comparison_summary_json or [])
    ]
    return AnalysisDetailOut(
        id=analysis.id,
        title=analysis.title,
        category=analysis.category,
        status=analysis.status,
        current_stage=analysis.current_stage,
        current_stage_label=analysis.current_stage_label,
        stages=stages,
        ai_consent_granted=analysis.ai_consent_granted,
        ai_used=analysis.ai_used,
        is_demo=analysis.is_demo,
        readiness_score=analysis.readiness_score,
        error_count=analysis.error_count,
        warning_count=analysis.warning_count,
        info_count=analysis.info_count,
        passed_count=analysis.passed_count,
        recommended_actions=analysis.recommended_actions_json or [],
        comparison_summary=comp_groups,
        documents=[_doc_to_out(d) for d in analysis.documents],
        extracted_fields=[
            ExtractedFieldOut(
                id=f.id,
                document_id=f.document_id,
                document_name=doc_names.get(f.document_id, ""),
                field_label=f.field_label,
                field_value=f.field_value,
                is_required=f.is_required,
                semantic_type=f.semantic_type,
                section=f.section,
                page_number=f.page_number,
                conditional_instruction=f.conditional_instruction,
                validation_requirement=f.validation_requirement,
                confidence=f.confidence,
                source_excerpt=f.source_excerpt,
            )
            for f in analysis.extracted_fields
        ],
        issues=[_issue_to_out(i) for i in analysis.issues],
        corrections=[
            CorrectionOut(
                id=c.id,
                analysis_id=c.analysis_id,
                issue_id=c.issue_id,
                field_name=c.field_name,
                original_value=c.original_value,
                new_value=c.new_value,
                action_type=c.action_type,
                previous_status=c.previous_status,
                is_active=c.is_active,
                confirmed_by_user=c.confirmed_by_user,
                created_at=c.created_at,
            )
            for c in sorted(analysis.corrections, key=lambda x: x.created_at, reverse=True)
        ],
        validation_results=[
            ValidationResultOut(
                id=vr.id,
                rule_id=vr.rule_id,
                rule_name=vr.rule_name,
                engine=vr.engine,
                status=vr.status,
                details=vr.details,
            )
            for vr in analysis.validation_results
        ],
        checklist=[
            ChecklistItemOut(
                id=ch.id,
                analysis_id=ch.analysis_id,
                title=ch.title,
                description=ch.description,
                category=ch.category,
                is_required=ch.is_required,
                is_completed=ch.is_completed,
                source=ch.source,
                sort_order=ch.sort_order,
            )
            for ch in sorted(analysis.checklists, key=lambda x: x.sort_order)
        ],
        error_message=analysis.error_message,
        created_at=analysis.created_at,
        updated_at=analysis.updated_at,
        completed_at=analysis.completed_at,
    )


@router.get("/health", response_model=HealthResponse)
def health_check() -> HealthResponse:
    cleanup_expired_temp_files()
    dialect = "sqlite" if settings.DATABASE_URL.startswith("sqlite") else "postgresql"
    return HealthResponse(
        status="ok",
        app=settings.APP_NAME,
        version=settings.APP_VERSION,
        gemini_configured=bool(settings.GEMINI_API_KEY),
        gemini_model=settings.GEMINI_MODEL,
        ocr_tesseract_available=is_tesseract_available(),
        database_dialect=dialect,
    )


@router.post("/documents/upload", response_model=UploadResponse)
async def upload_documents(
    files: list[UploadFile] = File(...),
    x_session_id: Optional[str] = Header(default=None),
    db: Session = Depends(get_db),
) -> UploadResponse:
    """Validate, temporarily stage, and pre-classify uploaded documents."""
    if not files:
        raise HTTPException(status_code=400, detail="Please upload at least one file.")

    cleanup_expired_temp_files()
    user = _get_or_create_user(db, x_session_id)
    saved_docs: list[Document] = []

    for upload in files:
        content = await upload.read()
        try:
            staged = validate_and_stage_upload(
                filename=upload.filename or "document",
                content_type=upload.content_type,
                content=content,
            )
        except IngestionValidationError as exc:
            for prev in saved_docs:
                cleanup_temp_file(prev.temp_path)
            raise HTTPException(status_code=400, detail=str(exc)) from exc

        # Run quick local text pre-extraction for immediate classification & preview
        quick_text = ""
        quick_pages = 1
        quick_method = "staged"
        quick_conf = 0.8
        quick_headings: list[str] = []
        try:
            ext_res = extract_document(staged.temp_path, staged.extension, staged.mime_type)
            quick_text = ext_res.full_text
            quick_pages = ext_res.page_count
            quick_method = ext_res.extraction_method
            quick_conf = ext_res.extraction_confidence
            quick_headings = ext_res.headings
        except Exception:
            pass

        cls = classify_document_deterministic(staged.filename, quick_text)

        doc = Document(
            id=staged.document_id,
            user_id=user.id,
            filename=staged.filename,
            mime_type=staged.mime_type,
            extension=staged.extension,
            file_size=staged.file_size,
            temp_path=str(staged.temp_path),
            temp_cleaned=False,
            document_type=cls.document_type,
            document_role=cls.document_role,
            classification_confidence=cls.confidence,
            page_count=quick_pages,
            extraction_method=quick_method,
            extraction_confidence=quick_conf,
            extracted_text=quick_text,
            headings_json=quick_headings,
        )
        db.add(doc)
        saved_docs.append(doc)

    db.commit()
    for doc in saved_docs:
        db.refresh(doc)

    return UploadResponse(
        session_id=user.session_token,
        documents=[_doc_to_out(d) for d in saved_docs],
        privacy_notice=(
            "Uploaded files are stored temporarily in isolated backend storage during processing and are automatically "
            "deleted after extraction completes. External Gemini AI analysis runs only if you explicitly grant consent."
        ),
    )


@router.post("/analysis/start", response_model=AnalysisDetailOut)
def start_analysis(
    payload: StartAnalysisRequest,
    background_tasks: BackgroundTasks,
    x_session_id: Optional[str] = Header(default=None),
    db: Session = Depends(get_db),
) -> AnalysisDetailOut:
    """Create an analysis job and launch the real multi-stage background pipeline."""
    docs = db.query(Document).filter(Document.id.in_(payload.document_ids)).all()
    if not docs:
        raise HTTPException(status_code=404, detail="No matching uploaded documents found.")

    user = _get_or_create_user(db, x_session_id)
    user.ai_consent_granted = payload.ai_consent_granted

    title = (payload.title or "").strip() or f"{payload.category} Review ({len(docs)} files)"
    analysis = Analysis(
        user_id=user.id,
        title=title,
        category=payload.category,
        status="processing",
        current_stage=1,
        current_stage_label="Uploading documents",
        stages_json=build_initial_stages(stage1_completed=True),
        ai_consent_granted=payload.ai_consent_granted,
        is_demo=False,
    )
    db.add(analysis)
    db.flush()

    for doc in docs:
        doc.analysis_id = analysis.id
        overrides = payload.document_overrides.get(doc.id, {})
        if overrides.get("document_type"):
            doc.document_type = overrides["document_type"]
        if overrides.get("document_role"):
            doc.document_role = overrides["document_role"]
        db.add(doc)

    db.commit()
    db.refresh(analysis)

    background_tasks.add_task(
        run_analysis_pipeline,
        analysis.id,
        payload.document_overrides,
        False,
    )
    return _analysis_to_detail(analysis)


@router.get("/analyses", response_model=DashboardMetricsOut)
def list_analyses_and_metrics(
    include_demo: bool = Query(default=True),
    db: Session = Depends(get_db),
) -> DashboardMetricsOut:
    """Return dashboard metrics and recent analysis history."""
    query = db.query(Analysis).order_by(Analysis.created_at.desc())
    if not include_demo:
        query = query.filter(Analysis.is_demo.is_(False))
    analyses = query.all()

    total_docs = sum(len(a.documents) for a in analyses)
    issues_detected = sum(a.error_count + a.warning_count for a in analyses)
    issues_resolved = sum(
        sum(
            1
            for iss in a.issues
            if iss.severity in {"ERROR", "WARNING", "INFO"} and iss.review_status in {"resolved", "accepted_fix"}
        )
        for a in analyses
    )
    completed = [a for a in analyses if a.status == "completed"]
    avg_score = round(sum(a.readiness_score for a in completed) / len(completed), 1) if completed else 0.0

    summaries = [
        AnalysisSummaryOut(
            id=a.id,
            title=a.title,
            category=a.category,
            status=a.status,
            is_demo=a.is_demo,
            ai_used=a.ai_used,
            readiness_score=a.readiness_score,
            error_count=a.error_count,
            warning_count=a.warning_count,
            info_count=a.info_count,
            passed_count=a.passed_count,
            resolved_count=sum(
                1
                for iss in a.issues
                if iss.severity in {"ERROR", "WARNING", "INFO"}
                and iss.review_status in {"resolved", "accepted_fix", "dismissed"}
            ),
            document_count=len(a.documents),
            created_at=a.created_at,
            completed_at=a.completed_at,
        )
        for a in analyses[:20]
    ]

    recent_activity = []
    for a in analyses[:8]:
        recent_activity.append(
            {
                "analysis_id": a.id,
                "title": a.title,
                "category": a.category,
                "status": a.status,
                "is_demo": a.is_demo,
                "readiness_score": a.readiness_score,
                "timestamp": a.updated_at.isoformat(),
                "summary": f"{a.error_count} error(s), {a.warning_count} warning(s) across {len(a.documents)} document(s)",
            }
        )

    return DashboardMetricsOut(
        total_documents_analysed=total_docs,
        total_analyses=len(analyses),
        issues_detected=issues_detected,
        issues_resolved=issues_resolved,
        average_readiness_score=avg_score,
        recent_analyses=summaries,
        recent_activity=recent_activity,
    )


@router.get("/analysis/{analysis_id}", response_model=AnalysisDetailOut)
def get_analysis(analysis_id: str, db: Session = Depends(get_db)) -> AnalysisDetailOut:
    analysis = db.get(Analysis, analysis_id)
    if not analysis:
        raise HTTPException(status_code=404, detail="Analysis not found.")
    return _analysis_to_detail(analysis)


@router.get("/analysis/{analysis_id}/issues", response_model=list[IssueOut])
def get_analysis_issues(
    analysis_id: str,
    severity: Optional[str] = Query(default=None),
    review_status: Optional[str] = Query(default=None),
    db: Session = Depends(get_db),
) -> list[IssueOut]:
    analysis = db.get(Analysis, analysis_id)
    if not analysis:
        raise HTTPException(status_code=404, detail="Analysis not found.")
    query = db.query(Issue).filter(Issue.analysis_id == analysis_id)
    if severity:
        query = query.filter(Issue.severity == severity.upper())
    if review_status:
        query = query.filter(Issue.review_status == review_status.lower())
    issues = query.order_by(Issue.created_at.asc()).all()
    return [_issue_to_out(i) for i in issues]


@router.post("/analysis/{analysis_id}/reanalyze", response_model=AnalysisDetailOut)
def reanalyze(
    analysis_id: str,
    background_tasks: BackgroundTasks,
    payload: Optional[ReanalyzeRequest] = None,
    db: Session = Depends(get_db),
) -> AnalysisDetailOut:
    analysis = db.get(Analysis, analysis_id)
    if not analysis:
        raise HTTPException(status_code=404, detail="Analysis not found.")

    if payload:
        if payload.ai_consent_granted is not None:
            analysis.ai_consent_granted = payload.ai_consent_granted
        if payload.category is not None:
            analysis.category = payload.category

    analysis.status = "processing"
    analysis.current_stage = 2
    analysis.current_stage_label = "Re-running field & rule validation"
    analysis.stages_json = build_initial_stages(stage1_completed=True)
    db.commit()
    db.refresh(analysis)

    background_tasks.add_task(run_analysis_pipeline, analysis.id, None, True)
    return _analysis_to_detail(analysis)


def _apply_issue_action(
    db: Session,
    issue_id: str,
    new_status: str,
    action_type: str,
    corrected_value: Optional[str],
    confirmed: bool,
) -> IssueOut:
    if not confirmed:
        raise HTTPException(status_code=400, detail="User confirmation is required to apply changes.")

    issue = db.get(Issue, issue_id)
    if not issue:
        raise HTTPException(status_code=404, detail="Issue not found.")

    previous_status = issue.review_status
    orig_val = issue.resolved_value if issue.resolved_value is not None else issue.detected_value

    if action_type == "accept_fix":
        chosen_val = (corrected_value if corrected_value is not None else issue.suggested_correction).strip()
        if not chosen_val or chosen_val == "needs_user_verification":
            raise HTTPException(
                status_code=400,
                detail="This item needs user verification — please enter the verified value manually.",
            )
    elif action_type == "resolve":
        chosen_val = (corrected_value if corrected_value is not None else issue.suggested_correction or "Verified by user").strip()
    else:
        chosen_val = orig_val

    correction = Correction(
        analysis_id=issue.analysis_id,
        issue_id=issue.id,
        field_name=issue.field_name or issue.title,
        original_value=orig_val,
        new_value=chosen_val,
        action_type=action_type,
        previous_status=previous_status,
        is_active=True,
        confirmed_by_user=confirmed,
    )
    db.add(correction)

    issue.review_status = new_status
    if action_type in {"accept_fix", "resolve"}:
        issue.resolved_value = chosen_val
    issue.updated_at = datetime.now(timezone.utc)
    db.add(issue)
    db.commit()
    db.refresh(issue)

    analysis = db.get(Analysis, issue.analysis_id)
    if analysis:
        _recalculate_analysis_score(db, analysis)

    return _issue_to_out(issue)


@router.post("/issues/{issue_id}/resolve", response_model=IssueOut)
def resolve_issue(
    issue_id: str,
    payload: Optional[IssueActionRequest] = None,
    db: Session = Depends(get_db),
) -> IssueOut:
    req = payload or IssueActionRequest()
    return _apply_issue_action(
        db=db,
        issue_id=issue_id,
        new_status="resolved",
        action_type="manual_edit" if req.corrected_value is not None else "resolve",
        corrected_value=req.corrected_value,
        confirmed=req.confirmed,
    )


@router.post("/issues/{issue_id}/dismiss", response_model=IssueOut)
def dismiss_issue(
    issue_id: str,
    payload: Optional[IssueActionRequest] = None,
    db: Session = Depends(get_db),
) -> IssueOut:
    req = payload or IssueActionRequest()
    return _apply_issue_action(
        db=db,
        issue_id=issue_id,
        new_status="dismissed",
        action_type="dismiss",
        corrected_value=None,
        confirmed=req.confirmed,
    )


@router.post("/issues/{issue_id}/accept-fix", response_model=IssueOut)
def accept_fix_issue(
    issue_id: str,
    payload: Optional[IssueActionRequest] = None,
    db: Session = Depends(get_db),
) -> IssueOut:
    req = payload or IssueActionRequest()
    return _apply_issue_action(
        db=db,
        issue_id=issue_id,
        new_status="accepted_fix",
        action_type="accept_fix",
        corrected_value=req.corrected_value,
        confirmed=req.confirmed,
    )


@router.post("/issues/{issue_id}/undo", response_model=IssueOut)
def undo_issue_change(issue_id: str, db: Session = Depends(get_db)) -> IssueOut:
    """Undo the most recent active user correction on an issue."""
    issue = db.get(Issue, issue_id)
    if not issue:
        raise HTTPException(status_code=404, detail="Issue not found.")

    latest = (
        db.query(Correction)
        .filter(Correction.issue_id == issue_id, Correction.is_active.is_(True))
        .order_by(Correction.created_at.desc())
        .first()
    )
    if not latest:
        raise HTTPException(status_code=400, detail="No active correction to undo for this issue.")

    latest.is_active = False
    issue.review_status = latest.previous_status
    issue.resolved_value = latest.original_value if latest.previous_status != "unresolved" else None
    issue.updated_at = datetime.now(timezone.utc)
    db.add(latest)
    db.add(issue)
    db.commit()
    db.refresh(issue)

    analysis = db.get(Analysis, issue.analysis_id)
    if analysis:
        _recalculate_analysis_score(db, analysis)

    return _issue_to_out(issue)


@router.get("/analysis/{analysis_id}/checklist", response_model=list[ChecklistItemOut])
def get_checklist(analysis_id: str, db: Session = Depends(get_db)) -> list[ChecklistItemOut]:
    analysis = db.get(Analysis, analysis_id)
    if not analysis:
        raise HTTPException(status_code=404, detail="Analysis not found.")
    return [
        ChecklistItemOut(
            id=ch.id,
            analysis_id=ch.analysis_id,
            title=ch.title,
            description=ch.description,
            category=ch.category,
            is_required=ch.is_required,
            is_completed=ch.is_completed,
            source=ch.source,
            sort_order=ch.sort_order,
        )
        for ch in sorted(analysis.checklists, key=lambda x: x.sort_order)
    ]


@router.patch("/analysis/{analysis_id}/checklist/{item_id}", response_model=ChecklistItemOut)
def update_checklist_item(
    analysis_id: str,
    item_id: str,
    payload: ChecklistUpdateRequest,
    db: Session = Depends(get_db),
) -> ChecklistItemOut:
    item = (
        db.query(Checklist)
        .filter(Checklist.id == item_id, Checklist.analysis_id == analysis_id)
        .first()
    )
    if not item:
        raise HTTPException(status_code=404, detail="Checklist item not found.")
    item.is_completed = payload.is_completed
    db.add(item)
    db.commit()
    db.refresh(item)
    return ChecklistItemOut(
        id=item.id,
        analysis_id=item.analysis_id,
        title=item.title,
        description=item.description,
        category=item.category,
        is_required=item.is_required,
        is_completed=item.is_completed,
        source=item.source,
        sort_order=item.sort_order,
    )


@router.get("/analysis/{analysis_id}/report")
def download_report(analysis_id: str, db: Session = Depends(get_db)) -> StreamingResponse:
    analysis = db.get(Analysis, analysis_id)
    if not analysis:
        raise HTTPException(status_code=404, detail="Analysis not found.")
    pdf_bytes = generate_analysis_pdf(analysis)
    filename = f"FormGuard-Report-{analysis.id[:8]}.pdf"
    return StreamingResponse(
        BytesIO(pdf_bytes),
        media_type="application/pdf",
        headers={"Content-Disposition": f'attachment; filename="{filename}"'},
    )


def _render_simple_pdf_bytes(lines: list[str]) -> bytes:
    buf = BytesIO()
    c = canvas.Canvas(buf, pagesize=LETTER)
    y = 745
    c.setFont("Helvetica", 10.5)
    for line in lines:
        if y < 60:
            c.showPage()
            c.setFont("Helvetica", 10.5)
            y = 745
        c.drawString(54, y, line)
        y -= 16
    c.save()
    return buf.getvalue()


@router.post("/demo/load", response_model=AnalysisDetailOut)
def load_demo_sample(
    x_session_id: Optional[str] = Header(default=None),
    db: Session = Depends(get_db),
) -> AnalysisDetailOut:
    """Create a clearly labelled Demo Mode analysis by running the real pipeline on sample PDFs."""
    user = _get_or_create_user(db, x_session_id)

    form_pdf = _render_simple_pdf_bytes(
        [
            "MERIT SCHOLARSHIP APPLICATION FORM 2026",
            "SECTION A: PERSONAL DETAILS",
            "Applicant Name *: SHIVARATHRI NIKHIL",
            "Date of Birth *: 2003-04-18",
            "Email Address *: nikhil@gmail",
            "Phone Number *: +1-555-234-5678",
            "Mailing Address *: 420 Maple Avenue, Boston, MA 02115",
            "SECTION B: ACADEMIC PROFILE",
            "University *: Massachusetts Institute of Technology",
            "Cumulative GPA *: 8.2",
            "Financial Aid Needed: Yes",
            "If yes, provide details of household income or prior awards:",
            "Required Attachments: Please attach official academic transcript and passport copy.",
        ]
    )
    transcript_pdf = _render_simple_pdf_bytes(
        [
            "OFFICIAL ACADEMIC TRANSCRIPT",
            "Student Name: Shivarathri Nikhil",
            "Date of Birth: 2003-04-18",
            "University: Massachusetts Institute of Technology",
            "Program: B.S. Computer Science",
            "Cumulative GPA: 8.4",
            "Credits Earned: 112",
        ]
    )

    staged_form = validate_and_stage_upload("Scholarship_Application_2026.pdf", "application/pdf", form_pdf)
    staged_tx = validate_and_stage_upload("Official_Transcript.pdf", "application/pdf", transcript_pdf)

    analysis = Analysis(
        user_id=user.id,
        title="Demo: Merit Scholarship Package",
        category="Scholarship",
        status="processing",
        current_stage=1,
        current_stage_label="Uploading documents",
        stages_json=build_initial_stages(stage1_completed=True),
        ai_consent_granted=False,
        is_demo=True,
    )
    db.add(analysis)
    db.flush()

    for staged in (staged_form, staged_tx):
        doc = Document(
            id=staged.document_id,
            user_id=user.id,
            analysis_id=analysis.id,
            filename=staged.filename,
            mime_type=staged.mime_type,
            extension=staged.extension,
            file_size=staged.file_size,
            temp_path=str(staged.temp_path),
            temp_cleaned=False,
        )
        db.add(doc)

    db.commit()
    run_analysis_pipeline(analysis.id, db_session=db)
    db.refresh(analysis)
    return _analysis_to_detail(analysis)
