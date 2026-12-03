"""SQLAlchemy ORM models for FormGuard AI.

Designed with standard SQL types so SQLite can be swapped for PostgreSQL without schema rewrites.
"""

from __future__ import annotations

import uuid
from datetime import datetime, timezone
from typing import Any, Optional

from sqlalchemy import (
    JSON,
    Boolean,
    DateTime,
    Float,
    ForeignKey,
    Integer,
    String,
    Text,
)
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.database import Base


def _uuid() -> str:
    return str(uuid.uuid4())


def _utcnow() -> datetime:
    return datetime.now(timezone.utc)


class User(Base):
    """Represents a user session / workspace owner (minimal metadata only)."""

    __tablename__ = "users"

    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=_uuid)
    session_token: Mapped[str] = mapped_column(String(64), unique=True, index=True, default=_uuid)
    display_label: Mapped[str] = mapped_column(String(120), default="Guest Session")
    ai_consent_granted: Mapped[bool] = mapped_column(Boolean, default=False)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=_utcnow)

    analyses: Mapped[list["Analysis"]] = relationship(
        back_populates="user", cascade="all, delete-orphan"
    )
    documents: Mapped[list["Document"]] = relationship(
        back_populates="user", cascade="all, delete-orphan"
    )


class Analysis(Base):
    """Represents one multi-document analysis run and its pipeline state."""

    __tablename__ = "analyses"

    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=_uuid)
    user_id: Mapped[Optional[str]] = mapped_column(
        String(36), ForeignKey("users.id", ondelete="SET NULL"), nullable=True
    )
    title: Mapped[str] = mapped_column(String(200), default="Application Package Analysis")
    category: Mapped[str] = mapped_column(String(64), default="General Form")
    status: Mapped[str] = mapped_column(
        String(32), default="pending", index=True
    )  # pending | processing | completed | failed
    current_stage: Mapped[int] = mapped_column(Integer, default=0)
    current_stage_label: Mapped[str] = mapped_column(String(120), default="Queued")
    stages_json: Mapped[list[dict[str, Any]]] = mapped_column(JSON, default=list)

    ai_consent_granted: Mapped[bool] = mapped_column(Boolean, default=False)
    ai_used: Mapped[bool] = mapped_column(Boolean, default=False)
    is_demo: Mapped[bool] = mapped_column(Boolean, default=False)

    readiness_score: Mapped[int] = mapped_column(Integer, default=0)
    error_count: Mapped[int] = mapped_column(Integer, default=0)
    warning_count: Mapped[int] = mapped_column(Integer, default=0)
    info_count: Mapped[int] = mapped_column(Integer, default=0)
    passed_count: Mapped[int] = mapped_column(Integer, default=0)

    comparison_summary_json: Mapped[list[dict[str, Any]]] = mapped_column(JSON, default=list)
    recommended_actions_json: Mapped[list[str]] = mapped_column(JSON, default=list)
    error_message: Mapped[Optional[str]] = mapped_column(Text, nullable=True)

    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=_utcnow)
    updated_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), default=_utcnow, onupdate=_utcnow
    )
    completed_at: Mapped[Optional[datetime]] = mapped_column(DateTime(timezone=True), nullable=True)

    user: Mapped[Optional["User"]] = relationship(back_populates="analyses")
    documents: Mapped[list["Document"]] = relationship(
        back_populates="analysis", cascade="all, delete-orphan"
    )
    extracted_fields: Mapped[list["ExtractedField"]] = relationship(
        back_populates="analysis", cascade="all, delete-orphan"
    )
    issues: Mapped[list["Issue"]] = relationship(
        back_populates="analysis", cascade="all, delete-orphan"
    )
    corrections: Mapped[list["Correction"]] = relationship(
        back_populates="analysis", cascade="all, delete-orphan"
    )
    validation_results: Mapped[list["ValidationResult"]] = relationship(
        back_populates="analysis", cascade="all, delete-orphan"
    )
    checklists: Mapped[list["Checklist"]] = relationship(
        back_populates="analysis", cascade="all, delete-orphan"
    )


class Document(Base):
    """Uploaded document metadata and extracted text/structure.

    Original binaries are stored temporarily during processing and cleaned up automatically.
    """

    __tablename__ = "documents"

    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=_uuid)
    user_id: Mapped[Optional[str]] = mapped_column(
        String(36), ForeignKey("users.id", ondelete="SET NULL"), nullable=True
    )
    analysis_id: Mapped[Optional[str]] = mapped_column(
        String(36), ForeignKey("analyses.id", ondelete="CASCADE"), nullable=True, index=True
    )
    filename: Mapped[str] = mapped_column(String(255))
    mime_type: Mapped[str] = mapped_column(String(120))
    extension: Mapped[str] = mapped_column(String(20))
    file_size: Mapped[int] = mapped_column(Integer)

    temp_path: Mapped[Optional[str]] = mapped_column(String(500), nullable=True)
    temp_cleaned: Mapped[bool] = mapped_column(Boolean, default=False)

    document_type: Mapped[str] = mapped_column(String(64), default="other")
    document_role: Mapped[str] = mapped_column(
        String(64), default="supporting_document"
    )  # blank_form | filled_form | supporting_document | reference_document
    classification_confidence: Mapped[float] = mapped_column(Float, default=0.0)

    page_count: Mapped[int] = mapped_column(Integer, default=1)
    extraction_method: Mapped[str] = mapped_column(String(64), default="pending")
    extraction_confidence: Mapped[float] = mapped_column(Float, default=0.0)
    extracted_text: Mapped[str] = mapped_column(Text, default="")
    pages_json: Mapped[list[dict[str, Any]]] = mapped_column(JSON, default=list)
    tables_json: Mapped[list[dict[str, Any]]] = mapped_column(JSON, default=list)
    headings_json: Mapped[list[str]] = mapped_column(JSON, default=list)

    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=_utcnow)

    user: Mapped[Optional["User"]] = relationship(back_populates="documents")
    analysis: Mapped[Optional["Analysis"]] = relationship(back_populates="documents")
    extracted_fields: Mapped[list["ExtractedField"]] = relationship(
        back_populates="document", cascade="all, delete-orphan"
    )


class ExtractedField(Base):
    """Structured field extracted from a form or supporting document."""

    __tablename__ = "extracted_fields"

    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=_uuid)
    analysis_id: Mapped[str] = mapped_column(
        String(36), ForeignKey("analyses.id", ondelete="CASCADE"), index=True
    )
    document_id: Mapped[str] = mapped_column(
        String(36), ForeignKey("documents.id", ondelete="CASCADE"), index=True
    )
    field_label: Mapped[str] = mapped_column(String(255))
    field_value: Mapped[str] = mapped_column(Text, default="")
    is_required: Mapped[bool] = mapped_column(Boolean, default=False)
    semantic_type: Mapped[str] = mapped_column(String(64), default="text")
    section: Mapped[str] = mapped_column(String(120), default="General")
    page_number: Mapped[int] = mapped_column(Integer, default=1)
    conditional_instruction: Mapped[Optional[str]] = mapped_column(Text, nullable=True)
    validation_requirement: Mapped[Optional[str]] = mapped_column(Text, nullable=True)
    confidence: Mapped[float] = mapped_column(Float, default=0.9)
    source_excerpt: Mapped[str] = mapped_column(Text, default="")

    analysis: Mapped["Analysis"] = relationship(back_populates="extracted_fields")
    document: Mapped["Document"] = relationship(back_populates="extracted_fields")


class Issue(Base):
    """Detected validation error, warning, informational suggestion, or passed check."""

    __tablename__ = "issues"

    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=_uuid)
    analysis_id: Mapped[str] = mapped_column(
        String(36), ForeignKey("analyses.id", ondelete="CASCADE"), index=True
    )
    document_id: Mapped[Optional[str]] = mapped_column(
        String(36), ForeignKey("documents.id", ondelete="SET NULL"), nullable=True
    )
    document_name: Mapped[str] = mapped_column(String(255), default="")
    title: Mapped[str] = mapped_column(String(255))
    severity: Mapped[str] = mapped_column(
        String(20), index=True
    )  # ERROR | WARNING | INFO | SUCCESS
    category: Mapped[str] = mapped_column(String(80), default="Validation")
    source_engine: Mapped[str] = mapped_column(
        String(32), default="deterministic"
    )  # deterministic | cross_document | ai_gemini

    field_name: Mapped[str] = mapped_column(String(255), default="")
    detected_value: Mapped[str] = mapped_column(Text, default="")
    expected_value: Mapped[str] = mapped_column(Text, default="")

    explanation: Mapped[str] = mapped_column(Text)
    why_it_matters: Mapped[str] = mapped_column(Text, default="")
    suggested_correction: Mapped[str] = mapped_column(Text, default="")
    needs_user_verification: Mapped[bool] = mapped_column(Boolean, default=False)

    confidence_score: Mapped[float] = mapped_column(Float, default=1.0)
    evidence_reference: Mapped[str] = mapped_column(Text, default="")
    comparison_evidence_json: Mapped[list[dict[str, Any]]] = mapped_column(JSON, default=list)

    review_status: Mapped[str] = mapped_column(
        String(32), default="unresolved", index=True
    )  # unresolved | resolved | dismissed | accepted_fix
    resolved_value: Mapped[Optional[str]] = mapped_column(Text, nullable=True)

    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=_utcnow)
    updated_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), default=_utcnow, onupdate=_utcnow
    )

    analysis: Mapped["Analysis"] = relationship(back_populates="issues")
    corrections: Mapped[list["Correction"]] = relationship(
        back_populates="issue", cascade="all, delete-orphan"
    )


class Correction(Base):
    """Audit trail of user-confirmed corrections (supports Undo in Workspace)."""

    __tablename__ = "corrections"

    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=_uuid)
    analysis_id: Mapped[str] = mapped_column(
        String(36), ForeignKey("analyses.id", ondelete="CASCADE"), index=True
    )
    issue_id: Mapped[str] = mapped_column(
        String(36), ForeignKey("issues.id", ondelete="CASCADE"), index=True
    )
    field_name: Mapped[str] = mapped_column(String(255))
    original_value: Mapped[str] = mapped_column(Text, default="")
    new_value: Mapped[str] = mapped_column(Text, default="")
    action_type: Mapped[str] = mapped_column(
        String(32)
    )  # accept_fix | manual_edit | resolve | dismiss | undo
    previous_status: Mapped[str] = mapped_column(String(32), default="unresolved")
    is_active: Mapped[bool] = mapped_column(Boolean, default=True)
    confirmed_by_user: Mapped[bool] = mapped_column(Boolean, default=True)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=_utcnow)

    analysis: Mapped["Analysis"] = relationship(back_populates="corrections")
    issue: Mapped["Issue"] = relationship(back_populates="corrections")


class ValidationResult(Base):
    """Summary record of deterministic and AI validation passes per analysis."""

    __tablename__ = "validation_results"

    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=_uuid)
    analysis_id: Mapped[str] = mapped_column(
        String(36), ForeignKey("analyses.id", ondelete="CASCADE"), index=True
    )
    rule_id: Mapped[str] = mapped_column(String(80))
    rule_name: Mapped[str] = mapped_column(String(200))
    engine: Mapped[str] = mapped_column(String(40), default="deterministic")
    status: Mapped[str] = mapped_column(String(20))  # passed | failed | warning | info
    details: Mapped[str] = mapped_column(Text, default="")
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=_utcnow)

    analysis: Mapped["Analysis"] = relationship(back_populates="validation_results")


class Checklist(Base):
    """Submission readiness checklist items generated for an analysis."""

    __tablename__ = "checklists"

    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=_uuid)
    analysis_id: Mapped[str] = mapped_column(
        String(36), ForeignKey("analyses.id", ondelete="CASCADE"), index=True
    )
    title: Mapped[str] = mapped_column(String(255))
    description: Mapped[str] = mapped_column(Text, default="")
    category: Mapped[str] = mapped_column(String(64), default="Submission")
    is_required: Mapped[bool] = mapped_column(Boolean, default=True)
    is_completed: Mapped[bool] = mapped_column(Boolean, default=False)
    source: Mapped[str] = mapped_column(String(32), default="deterministic")
    sort_order: Mapped[int] = mapped_column(Integer, default=0)

    analysis: Mapped["Analysis"] = relationship(back_populates="checklists")
