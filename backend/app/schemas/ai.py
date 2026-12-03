"""Pydantic schemas for structured JSON outputs from Google Gemini API."""

from __future__ import annotations

from typing import Literal, Optional
from pydantic import BaseModel, Field


DocumentTypeLiteral = Literal[
    "application_form",
    "transcript",
    "identity_document",
    "resume",
    "cover_letter",
    "certificate",
    "bank_statement",
    "recommendation_letter",
    "other",
]

DocumentRoleLiteral = Literal[
    "blank_form",
    "filled_form",
    "supporting_document",
    "reference_document",
]

SeverityLiteral = Literal["ERROR", "WARNING", "INFO", "SUCCESS"]


class DocumentClassificationAI(BaseModel):
    """Structured classification of an uploaded document."""

    document_type: DocumentTypeLiteral = Field(
        description="Primary category of the document."
    )
    document_role: DocumentRoleLiteral = Field(
        description="Whether the document is a blank form, filled form, supporting document, or reference document."
    )
    confidence: float = Field(
        ge=0.0, le=1.0, description="Confidence score between 0.0 and 1.0."
    )
    rationale: str = Field(
        description="Brief grounded reason based on the document text."
    )


class ExtractedFormFieldAI(BaseModel):
    """Structured representation of a single form or document field."""

    field_label: str = Field(description="Exact or normalized field label.")
    field_value: str = Field(default="", description="Extracted value; empty string if blank.")
    is_required: bool = Field(
        default=False, description="Whether the field is marked required or mandatory."
    )
    semantic_type: str = Field(
        default="text",
        description="Semantic type: name, email, phone, date, dob, address, gpa, id_number, numeric, essay, checkbox, attachment, education, employment, financial, text.",
    )
    section: str = Field(default="General", description="Section or heading name.")
    page_number: int = Field(default=1, ge=1, description="1-indexed page number.")
    conditional_instruction: Optional[str] = Field(
        default=None,
        description="Conditional prompt such as 'If yes, provide details', if present.",
    )
    validation_requirement: Optional[str] = Field(
        default=None,
        description="Explicit format or limit requirement found on the form.",
    )
    confidence: float = Field(default=0.85, ge=0.0, le=1.0)
    source_excerpt: str = Field(
        default="", description="Short verbatim excerpt from the document supporting this field."
    )


class FormFieldExtractionAI(BaseModel):
    """Collection of extracted fields from a document."""

    fields: list[ExtractedFormFieldAI] = Field(default_factory=list)


class ConditionalRequirementAI(BaseModel):
    """A conditional or implicit requirement discovered in form instructions."""

    condition_text: str = Field(description="Instruction text describing the condition.")
    triggered: bool = Field(description="Whether the user's entries appear to trigger it.")
    missing_detail: Optional[str] = Field(
        default=None, description="What detail appears missing if triggered."
    )
    page_number: int = Field(default=1, ge=1)
    confidence: float = Field(default=0.8, ge=0.0, le=1.0)


class FormInstructionsAI(BaseModel):
    """Understanding of form instructions, required attachments, and conditional requirements."""

    required_attachments: list[str] = Field(
        default_factory=list,
        description="Supporting documents explicitly required by the form instructions.",
    )
    conditional_requirements: list[ConditionalRequirementAI] = Field(default_factory=list)
    ambiguous_questions: list[str] = Field(
        default_factory=list,
        description="Questions or instructions that may confuse applicants.",
    )
    plain_summary: str = Field(
        default="",
        description="Plain-English summary of what this form is asking the applicant to complete.",
    )


class AIIssueItem(BaseModel):
    """Grounded AI-detected issue or observation."""

    issue_category: str = Field(description="Category such as Consistency, Missing Info, Conditional Logic, Clarity.")
    severity: Literal["ERROR", "WARNING", "INFO"] = Field(description="Issue severity.")
    title: str = Field(description="Short clear issue title.")
    document_name: str = Field(default="", description="Affected document filename.")
    field_name: str = Field(default="", description="Affected field name if applicable.")
    detected_value: str = Field(default="", description="Observed value in the document.")
    expected_value: str = Field(default="", description="Expected value if explicitly grounded.")
    explanation: str = Field(description="Simple English explanation grounded in the uploaded documents.")
    why_it_matters: str = Field(default="", description="Why this matters before submission.")
    evidence: str = Field(description="Verbatim excerpt or page reference supporting the finding.")
    suggested_fix: str = Field(
        description="Suggested correction, or 'needs_user_verification' if insufficient information."
    )
    needs_user_verification: bool = Field(
        default=False,
        description="True when information is insufficient or ambiguous and must not be fabricated.",
    )
    confidence_score: float = Field(ge=0.0, le=1.0, description="Confidence between 0 and 1.")


class CrossDocComparisonAI(BaseModel):
    """AI comparison findings across multiple documents."""

    issues: list[AIIssueItem] = Field(default_factory=list)


class MissingInfoAnalysisAI(BaseModel):
    """AI analysis of missing or conditional information."""

    issues: list[AIIssueItem] = Field(default_factory=list)


class IssueExplanationAI(BaseModel):
    """Plain-English explanation and grounded fix suggestion for a validation issue."""

    explanation: str = Field(description="Simple English explanation for the applicant.")
    why_it_matters: str = Field(description="Practical impact if submitted uncorrected.")
    suggested_fix: str = Field(
        description="Actionable fix or 'needs_user_verification' if uncertain."
    )
    needs_user_verification: bool = Field(default=False)
    confidence_score: float = Field(default=0.85, ge=0.0, le=1.0)


class ChecklistItemAI(BaseModel):
    """Single item in the generated submission checklist."""

    title: str = Field(description="Short actionable checklist item.")
    description: str = Field(description="Grounded guidance for completing this item.")
    category: str = Field(default="Submission")
    is_required: bool = Field(default=True)


class SubmissionChecklistAI(BaseModel):
    """AI-generated submission checklist."""

    items: list[ChecklistItemAI] = Field(default_factory=list)
