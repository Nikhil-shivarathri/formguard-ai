"""Pydantic schemas for FormGuard AI REST API requests and responses."""

from __future__ import annotations

from datetime import datetime
from typing import Any, Literal, Optional
from pydantic import BaseModel, Field


AnalysisCategoryLiteral = Literal[
    "Scholarship",
    "University Admission",
    "Job Application",
    "Government Application",
    "General Form",
]


class HealthResponse(BaseModel):
    status: str
    app: str
    version: str
    gemini_configured: bool
    gemini_model: str
    ocr_tesseract_available: bool
    database_dialect: str


class DocumentOut(BaseModel):
    id: str
    analysis_id: Optional[str] = None
    filename: str
    mime_type: str
    extension: str
    file_size: int
    document_type: str
    document_role: str
    classification_confidence: float
    page_count: int
    extraction_method: str
    extraction_confidence: float
    headings: list[str] = Field(default_factory=list)
    extracted_text_preview: str = ""
    temp_cleaned: bool = False
    created_at: datetime


class UploadResponse(BaseModel):
    session_id: str
    documents: list[DocumentOut]
    privacy_notice: str


class StartAnalysisRequest(BaseModel):
    document_ids: list[str] = Field(..., min_length=1)
    category: AnalysisCategoryLiteral = "General Form"
    title: Optional[str] = None
    ai_consent_granted: bool = False
    document_overrides: dict[str, dict[str, str]] = Field(
        default_factory=dict,
        description="Optional user-selected document_type / document_role overrides keyed by document_id.",
    )


class ReanalyzeRequest(BaseModel):
    ai_consent_granted: Optional[bool] = None
    category: Optional[AnalysisCategoryLiteral] = None


class PipelineStageOut(BaseModel):
    stage: int
    key: str
    label: str
    status: Literal["pending", "in_progress", "completed", "skipped", "failed"]
    detail: str = ""


class ExtractedFieldOut(BaseModel):
    id: str
    document_id: str
    document_name: str = ""
    field_label: str
    field_value: str
    is_required: bool
    semantic_type: str
    section: str
    page_number: int
    conditional_instruction: Optional[str] = None
    validation_requirement: Optional[str] = None
    confidence: float
    source_excerpt: str = ""


class ComparisonEvidenceOut(BaseModel):
    document_id: Optional[str] = None
    document_name: str
    field_label: str
    value: str
    page_number: int = 1
    excerpt: str = ""


class IssueOut(BaseModel):
    id: str
    analysis_id: str
    document_id: Optional[str] = None
    document_name: str
    title: str
    severity: Literal["ERROR", "WARNING", "INFO", "SUCCESS"]
    category: str
    source_engine: str
    field_name: str
    detected_value: str
    expected_value: str
    explanation: str
    why_it_matters: str
    suggested_correction: str
    needs_user_verification: bool
    confidence_score: float
    evidence_reference: str
    comparison_evidence: list[ComparisonEvidenceOut] = Field(default_factory=list)
    review_status: str
    resolved_value: Optional[str] = None
    created_at: datetime
    updated_at: datetime


class CorrectionOut(BaseModel):
    id: str
    analysis_id: str
    issue_id: str
    field_name: str
    original_value: str
    new_value: str
    action_type: str
    previous_status: str
    is_active: bool
    confirmed_by_user: bool
    created_at: datetime


class ValidationResultOut(BaseModel):
    id: str
    rule_id: str
    rule_name: str
    engine: str
    status: str
    details: str


class ChecklistItemOut(BaseModel):
    id: str
    analysis_id: str
    title: str
    description: str
    category: str
    is_required: bool
    is_completed: bool
    source: str
    sort_order: int


class ChecklistUpdateRequest(BaseModel):
    is_completed: bool


class IssueActionRequest(BaseModel):
    corrected_value: Optional[str] = None
    confirmed: bool = True
    note: Optional[str] = None


class ComparisonGroupOut(BaseModel):
    entity_type: str
    label: str
    status: Literal["MATCH", "WARNING", "ERROR"]
    summary: str
    values: list[ComparisonEvidenceOut]


class AnalysisDetailOut(BaseModel):
    id: str
    title: str
    category: str
    status: str
    current_stage: int
    current_stage_label: str
    stages: list[PipelineStageOut]
    ai_consent_granted: bool
    ai_used: bool
    is_demo: bool
    readiness_score: int
    error_count: int
    warning_count: int
    info_count: int
    passed_count: int
    recommended_actions: list[str]
    comparison_summary: list[ComparisonGroupOut]
    documents: list[DocumentOut]
    extracted_fields: list[ExtractedFieldOut]
    issues: list[IssueOut]
    corrections: list[CorrectionOut]
    validation_results: list[ValidationResultOut]
    checklist: list[ChecklistItemOut]
    error_message: Optional[str] = None
    created_at: datetime
    updated_at: datetime
    completed_at: Optional[datetime] = None


class AnalysisSummaryOut(BaseModel):
    id: str
    title: str
    category: str
    status: str
    is_demo: bool
    ai_used: bool
    readiness_score: int
    error_count: int
    warning_count: int
    info_count: int
    passed_count: int
    resolved_count: int
    document_count: int
    created_at: datetime
    completed_at: Optional[datetime] = None


class DashboardMetricsOut(BaseModel):
    total_documents_analysed: int
    total_analyses: int
    issues_detected: int
    issues_resolved: int
    average_readiness_score: float
    recent_analyses: list[AnalysisSummaryOut]
    recent_activity: list[dict[str, Any]]
