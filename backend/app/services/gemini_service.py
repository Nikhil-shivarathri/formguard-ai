"""Stage 7: Google Gemini API service using official google-genai Interactions API.

Security & Privacy:
- GEMINI_API_KEY is read strictly from backend environment settings.
- Never called unless user explicitly granted AI consent.
- Logs operational metrics/errors without logging sensitive document text.
"""

from __future__ import annotations

import base64
import json
import logging
import time
from typing import Any, Optional, Type, TypeVar

from google import genai
from google.genai import types
from pydantic import BaseModel, ValidationError

from app.config import settings
from app.schemas.ai import (
    CrossDocComparisonAI,
    DocumentClassificationAI,
    FormFieldExtractionAI,
    FormInstructionsAI,
    IssueExplanationAI,
    MissingInfoAnalysisAI,
    SubmissionChecklistAI,
)

logger = logging.getLogger("formguard.gemini")

T = TypeVar("T", bound=BaseModel)


class GeminiServiceError(RuntimeError):
    """Raised when Gemini API calls fail after configured retries."""


class GeminiService:
    """Cost-conscious, Pydantic-validated wrapper around Google Gen AI SDK."""

    def __init__(self, api_key: Optional[str] = None, model: Optional[str] = None):
        self.api_key = (api_key if api_key is not None else settings.GEMINI_API_KEY).strip()
        self.model = (model or settings.GEMINI_MODEL).strip() or "gemini-3.8-flash"
        self._client: Optional[genai.Client] = None

    @property
    def is_configured(self) -> bool:
        return bool(self.api_key)

    def _get_client(self) -> genai.Client:
        if not self.is_configured:
            raise GeminiServiceError("GEMINI_API_KEY is not configured on the backend.")
        if self._client is None:
            timeout_ms = max(5000, int(settings.GEMINI_TIMEOUT_SECONDS * 1000))
            self._client = genai.Client(
                api_key=self.api_key,
                http_options=types.HttpOptions(
                    api_version="v1beta",
                    timeout=timeout_ms,
                    retry_options=types.HttpRetryOptions(attempts=1),
                ),
            )
        return self._client

    def _model_candidates(self) -> list[str]:
        candidates = [self.model, "gemini-3.5-flash-lite", "gemini-3.1-flash-lite"]
        return list(dict.fromkeys(m for m in candidates if m))

    @staticmethod
    def _clean_json_schema(schema: dict[str, Any]) -> dict[str, Any]:
        """Inline simple JSON Schema $defs if present so Gemini response_format accepts cleanly."""
        defs = schema.get("$defs", {})

        def resolve(node: Any) -> Any:
            if isinstance(node, dict):
                if "$ref" in node:
                    ref_name = node["$ref"].split("/")[-1]
                    if ref_name in defs:
                        return resolve(dict(defs[ref_name]))
                cleaned = {}
                for k, v in node.items():
                    if k in {"$defs", "title", "default"}:
                        continue
                    cleaned[k] = resolve(v)
                return cleaned
            if isinstance(node, list):
                return [resolve(item) for item in node]
            return node

        resolved = resolve(schema)
        if isinstance(resolved, dict):
            resolved.pop("$defs", None)
        return resolved

    @staticmethod
    def _extract_json_text(raw_text: str) -> str:
        txt = (raw_text or "").strip()
        if txt.startswith("```"):
            lines = txt.splitlines()
            if lines and lines[0].startswith("```"):
                lines = lines[1:]
            if lines and lines[-1].strip().startswith("```"):
                lines = lines[:-1]
            txt = "\n".join(lines).strip()
        return txt

    def _call_structured(
        self,
        prompt: str,
        schema_cls: Type[T],
        system_instruction: str,
        extra_media: Optional[list[dict[str, Any]]] = None,
    ) -> Optional[T]:
        """Call Gemini Interactions API with structured JSON output, retries, timeout, and Pydantic validation."""
        if not self.is_configured:
            return None

        client = self._get_client()
        json_schema = self._clean_json_schema(schema_cls.model_json_schema())

        input_payload: Any
        if extra_media:
            input_payload = [{"type": "text", "text": prompt}, *extra_media]
        else:
            input_payload = prompt

        last_err: Optional[Exception] = None
        max_attempts = max(1, settings.GEMINI_MAX_RETRIES + 1)

        for model_name in self._model_candidates():
            for attempt in range(1, max_attempts + 1):
                try:
                    interaction = client.interactions.create(
                        model=model_name,
                        input=input_payload,
                        system_instruction=system_instruction,
                        response_mime_type="application/json",
                        response_format=json_schema,
                        store=False,
                        timeout=settings.GEMINI_TIMEOUT_SECONDS,
                    )
                    raw = self._extract_json_text(interaction.output_text or "")
                    if not raw:
                        raise ValueError("Empty response text from Gemini.")
                    return schema_cls.model_validate_json(raw)
                except (ValidationError, json.JSONDecodeError) as parse_err:
                    last_err = parse_err
                    logger.warning(
                        "Gemini structured JSON validation error (model=%s, attempt %d/%d, schema=%s).",
                        model_name,
                        attempt,
                        max_attempts,
                        schema_cls.__name__,
                    )
                except Exception as exc:
                    last_err = exc
                    err_str = str(exc).lower()
                    is_unavailable = "503" in err_str or "unavailable" in err_str or "high demand" in err_str
                    is_rate_limit = "429" in err_str or "rate" in err_str or "quota" in err_str or "resource_exhausted" in err_str
                    logger.warning(
                        "Gemini API call failed (model=%s, attempt %d/%d, unavailable=%s, rate_limit=%s, type=%s).",
                        model_name,
                        attempt,
                        max_attempts,
                        is_unavailable,
                        is_rate_limit,
                        type(exc).__name__,
                    )
                    if is_unavailable or "400" in err_str or "badrequest" in type(exc).__name__.lower():
                        break  # Immediately try fallback model or stop on client 400 error
                    if attempt < max_attempts:
                        backoff = (1.5 ** attempt) if is_rate_limit else (0.5 * attempt)
                        time.sleep(min(backoff, 3.0))
                        continue
                break

        logger.error("Gemini structured call exhausted retries (%s): %s", schema_cls.__name__, type(last_err).__name__)
        return None

    def ocr_image_or_pdf_page(self, image_bytes: bytes, mime_type: str = "image/png") -> tuple[str, float]:
        """Optional multimodal OCR fallback when local Tesseract OCR is unavailable or low-confidence."""
        if not self.is_configured:
            return "", 0.0
        client = self._get_client()
        b64 = base64.b64encode(image_bytes).decode("utf-8")
        for model_name in self._model_candidates():
            try:
                interaction = client.interactions.create(
                    model=model_name,
                    input=[
                        {
                            "type": "text",
                            "text": (
                                "Transcribe all visible text, form field labels, entered values, and checkboxes "
                                "accurately from this document image. Preserve 'Label: Value' structure where visible. "
                                "Do not invent text that is not visible."
                            ),
                        },
                        {"type": "image", "data": b64, "mime_type": mime_type},
                    ],
                    store=False,
                    timeout=settings.GEMINI_TIMEOUT_SECONDS,
                )
                txt = (interaction.output_text or "").strip()
                return txt, (0.88 if txt else 0.0)
            except Exception as exc:
                logger.warning("Gemini multimodal OCR failed on %s (%s).", model_name, type(exc).__name__)
        return "", 0.0

    def classify_document(self, filename: str, text_excerpt: str) -> Optional[DocumentClassificationAI]:
        """Classify document type and role using extracted text excerpt."""
        prompt = (
            f"Filename: {filename}\n"
            f"Extracted Text Excerpt (first 3500 chars):\n{text_excerpt[:3500]}\n\n"
            "Classify this document's type and whether it is a blank_form, filled_form, supporting_document, or reference_document."
        )
        return self._call_structured(
            prompt=prompt,
            schema_cls=DocumentClassificationAI,
            system_instruction=(
                "You are FormGuard AI document classifier. Ground your classification strictly in the excerpt. "
                "Never guess facts not shown."
            ),
        )

    def extract_form_fields(self, filename: str, text_excerpt: str) -> Optional[FormFieldExtractionAI]:
        """Extract structured form fields and semantic types from a document excerpt."""
        prompt = (
            f"Filename: {filename}\n"
            f"Document Text (first 6000 chars):\n{text_excerpt[:6000]}\n\n"
            "Extract key form fields or structured profile entries with label, value (empty string if blank), "
            "required status, semantic_type, section, page_number, any conditional instructions, and short verbatim source_excerpt."
        )
        return self._call_structured(
            prompt=prompt,
            schema_cls=FormFieldExtractionAI,
            system_instruction=(
                "You extract structured fields strictly from the provided document text. "
                "Never fabricate field values that are not present."
            ),
        )

    def understand_form_instructions(
        self, filename: str, text_excerpt: str, category: str
    ) -> Optional[FormInstructionsAI]:
        """Interpret complex instructions, required attachments, and conditional logic."""
        prompt = (
            f"Analysis Category: {category}\n"
            f"Primary Form Filename: {filename}\n"
            f"Form Text Excerpt (first 6000 chars):\n{text_excerpt[:6000]}\n\n"
            "Identify explicitly stated required attachments, conditional requirements (e.g., 'If yes, provide details'), "
            "ambiguous questions, and a concise plain-English summary."
        )
        return self._call_structured(
            prompt=prompt,
            schema_cls=FormInstructionsAI,
            system_instruction=(
                "You analyze form instructions strictly grounded in the text. "
                "Do not invent institutional requirements not present in the document."
            ),
        )

    def compare_documents(
        self, document_summaries: list[dict[str, Any]], category: str
    ) -> Optional[CrossDocComparisonAI]:
        """Compare semantically similar fields across multiple documents."""
        compact = json.dumps(document_summaries, ensure_ascii=False)[:9000]
        prompt = (
            f"Analysis Category: {category}\n"
            f"Extracted Document Fields & Excerpts:\n{compact}\n\n"
            "Identify subtle semantic inconsistencies, missing cross-referenced details, or potential discrepancies across documents. "
            "Do NOT flag pure capitalization/whitespace differences as errors. "
            "If information is insufficient to determine the right value, set needs_user_verification=true and suggested_fix='needs_user_verification'."
        )
        return self._call_structured(
            prompt=prompt,
            schema_cls=CrossDocComparisonAI,
            system_instruction=(
                "You are a careful cross-document auditor. Only report grounded findings citing exact document names and excerpts. "
                "Never fabricate facts or official requirements."
            ),
        )

    def analyse_missing_information(
        self,
        category: str,
        document_summaries: list[dict[str, Any]],
        deterministic_issues_summary: list[dict[str, Any]],
    ) -> Optional[MissingInfoAnalysisAI]:
        """Identify contextually missing information or triggered conditional questions not already caught."""
        payload = json.dumps(
            {
                "category": category,
                "documents": document_summaries,
                "already_flagged": deterministic_issues_summary[:20],
            },
            ensure_ascii=False,
        )[:9000]
        prompt = (
            f"Package Summary:\n{payload}\n\n"
            "Identify additional missing contextual details, unanswered conditional follow-ups ('If yes...'), or unclear entries "
            "that were not already flagged. If uncertain, set needs_user_verification=true and suggested_fix='needs_user_verification'."
        )
        return self._call_structured(
            prompt=prompt,
            schema_cls=MissingInfoAnalysisAI,
            system_instruction=(
                "Return only new, non-duplicate, grounded issues with exact evidence. Never invent missing user facts."
            ),
        )

    def explain_validation_issue(
        self, issue_context: dict[str, Any], category: str
    ) -> Optional[IssueExplanationAI]:
        """Generate a clearer plain-English explanation and grounded fix suggestion for a rule issue."""
        prompt = (
            f"Category: {category}\n"
            f"Detected Validation Issue:\n{json.dumps(issue_context, ensure_ascii=False)[:2500]}\n\n"
            "Provide a crisp plain-English explanation, why it matters, and a grounded suggested_fix "
            "(or 'needs_user_verification' if the correct value cannot be determined from evidence)."
        )
        return self._call_structured(
            prompt=prompt,
            schema_cls=IssueExplanationAI,
            system_instruction=(
                "Explain validation findings clearly in simple English without inventing facts."
            ),
        )

    def generate_submission_checklist(
        self,
        category: str,
        documents_meta: list[dict[str, Any]],
        instructions_summary: Optional[FormInstructionsAI],
        issue_titles: list[str],
    ) -> Optional[SubmissionChecklistAI]:
        """Generate an actionable submission checklist grounded in the package."""
        payload = json.dumps(
            {
                "category": category,
                "documents": documents_meta,
                "instructions": instructions_summary.model_dump() if instructions_summary else None,
                "open_issues": issue_titles[:15],
            },
            ensure_ascii=False,
        )[:6000]
        prompt = (
            f"Application Package:\n{payload}\n\n"
            "Generate a concise, practical pre-submission checklist (5 to 10 items) tailored to this package."
        )
        return self._call_structured(
            prompt=prompt,
            schema_cls=SubmissionChecklistAI,
            system_instruction=(
                "Create actionable checklist items grounded strictly in the uploaded documents and findings. "
                "Do not guarantee acceptance."
            ),
        )
