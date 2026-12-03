"""Stage 2: Document text, table, heading, form widget, checkbox, and OCR extraction."""

from __future__ import annotations

import logging
import re
import shutil
import xml.etree.ElementTree as ET
import zipfile
from dataclasses import dataclass
from io import BytesIO
from pathlib import Path
from typing import Any, Callable, Optional

import pytesseract
from PIL import Image, ImageOps
from pypdf import PdfReader

from app.config import settings

try:
    import fitz  # type: ignore
except Exception:  # noqa: BLE001 - handles missing or WDAC-blocked native DLLs
    fitz = None

try:
    from docx import Document as DocxDocument  # type: ignore
except Exception:  # noqa: BLE001
    DocxDocument = None

logger = logging.getLogger("formguard.extraction")

if settings.TESSERACT_CMD:
    pytesseract.pytesseract.tesseract_cmd = settings.TESSERACT_CMD

W_NS = "{http://schemas.openxmlformats.org/wordprocessingml/2006/main}"


def is_tesseract_available() -> bool:
    """Return True if the Tesseract OCR binary is accessible."""
    if settings.TESSERACT_CMD and Path(settings.TESSERACT_CMD).exists():
        return True
    return shutil.which("tesseract") is not None


@dataclass
class ExtractionResult:
    full_text: str
    page_count: int
    extraction_method: str
    extraction_confidence: float
    pages: list[dict[str, Any]]
    tables: list[dict[str, Any]]
    headings: list[str]
    form_widgets: list[dict[str, Any]]
    checkboxes: list[dict[str, Any]]


def _detect_text_checkboxes(text: str, page_number: int) -> list[dict[str, Any]]:
    checkboxes: list[dict[str, Any]] = []
    pattern = re.compile(r"(\[[ xX✓✔]\]|☐|☑|☒)\s*([^\n]{2,100})")
    for match in pattern.finditer(text):
        marker = match.group(1)
        label = match.group(2).strip()
        checked = marker in {"[x]", "[X]", "[✓]", "[✔]", "☑", "☒"}
        checkboxes.append(
            {
                "label": label,
                "checked": checked,
                "page_number": page_number,
                "source": "text_symbol",
            }
        )
    return checkboxes


def _extract_headings_from_text(text: str) -> list[str]:
    headings: list[str] = []
    for raw_line in text.splitlines():
        line = raw_line.strip()
        if not line or len(line) > 90:
            continue
        if re.match(r"^(SECTION|PART)\s+[A-Z0-9]+[:.\s-]", line, re.IGNORECASE):
            headings.append(line)
        elif line.isupper() and 4 <= len(line) <= 60 and any(c.isalpha() for c in line):
            headings.append(line)
    return list(dict.fromkeys(headings))[:30]


def _extract_pipe_or_tab_tables(text: str, page_number: int) -> list[list[list[str]]]:
    """Detect simple pipe-delimited or multi-space tabular blocks in extracted PDF text."""
    tables: list[list[list[str]]] = []
    current_rows: list[list[str]] = []
    for line in text.splitlines():
        if "|" in line and line.count("|") >= 1:
            cells = [c.strip() for c in line.split("|") if c.strip()]
            if len(cells) >= 2:
                current_rows.append(cells)
                continue
        if len(current_rows) >= 2:
            tables.append(current_rows)
        current_rows = []
    if len(current_rows) >= 2:
        tables.append(current_rows)
    return tables


def _ocr_pil_image(
    image: Image.Image,
    mime_type: str = "image/png",
    gemini_ocr_fallback: Optional[Callable[[bytes, str], tuple[str, float]]] = None,
) -> tuple[str, str, float]:
    """Run Tesseract OCR on a PIL Image, falling back to Gemini multimodal OCR if permitted."""
    preprocessed = ImageOps.exif_transpose(image).convert("L")

    if is_tesseract_available():
        try:
            data = pytesseract.image_to_data(preprocessed, output_type=pytesseract.Output.DICT)
            words = [w.strip() for w in data.get("text", []) if w and w.strip()]
            confs = [
                float(c)
                for c, w in zip(data.get("conf", []), data.get("text", []))
                if w and w.strip() and str(c) not in {"-1", ""}
            ]
            text = pytesseract.image_to_string(preprocessed).strip()
            avg_conf = (sum(confs) / len(confs) / 100.0) if confs else (0.75 if words else 0.0)
            if len(text) >= 20 and avg_conf >= 0.35:
                return text, "tesseract_ocr", round(min(max(avg_conf, 0.0), 1.0), 2)
        except Exception as exc:
            logger.warning("Tesseract OCR failed: %s", exc)

    if gemini_ocr_fallback is not None:
        buf = BytesIO()
        image.convert("RGB").save(buf, format="PNG")
        text, conf = gemini_ocr_fallback(buf.getvalue(), "image/png")
        if text.strip():
            return text.strip(), "gemini_multimodal_ocr", round(conf, 2)

    if is_tesseract_available():
        try:
            fallback_txt = pytesseract.image_to_string(preprocessed).strip()
            return fallback_txt, "tesseract_ocr_low_conf", 0.4 if fallback_txt else 0.0
        except Exception:
            pass

    return "", "ocr_unavailable", 0.0


def _extract_pdf_pymupdf(
    file_path: Path,
    gemini_ocr_fallback: Optional[Callable[[bytes, str], tuple[str, float]]] = None,
) -> ExtractionResult:
    pages_out: list[dict[str, Any]] = []
    all_tables: list[dict[str, Any]] = []
    all_headings: list[str] = []
    all_widgets: list[dict[str, Any]] = []
    all_checkboxes: list[dict[str, Any]] = []
    methods_used: set[str] = set()
    confidences: list[float] = []
    full_chunks: list[str] = []

    with fitz.open(file_path) as pdf:
        page_count = pdf.page_count
        for idx, page in enumerate(pdf, start=1):
            text = (page.get_text("text") or "").strip()
            page_method = "pymupdf_text"
            page_conf = 0.96
            page_headings: list[str] = []
            page_widgets: list[dict[str, Any]] = []
            page_checkboxes: list[dict[str, Any]] = []
            page_tables: list[list[list[str]]] = []

            try:
                for widget in page.widgets() or []:
                    w_name = str(widget.field_name or widget.field_label or "").strip()
                    w_val = "" if widget.field_value is None else str(widget.field_value).strip()
                    w_type = str(widget.field_type_string or "Text")
                    if "CheckBox" in w_type or "Radio" in w_type:
                        checked = w_val.lower() not in {"", "off", "no", "false", "0"}
                        page_checkboxes.append(
                            {"label": w_name or "Checkbox", "checked": checked, "page_number": idx, "source": "pdf_widget"}
                        )
                    page_widgets.append({"field_name": w_name, "field_value": w_val, "field_type": w_type, "page_number": idx})
            except Exception:
                pass

            try:
                tf = page.find_tables()
                for tbl in tf.tables:
                    rows = [[("" if cell is None else str(cell).strip()) for cell in row] for row in tbl.extract()]
                    if rows:
                        page_tables.append(rows)
                        all_tables.append({"page_number": idx, "rows": rows})
            except Exception:
                pass

            if len(text) < 25:
                pix = page.get_pixmap(dpi=200)
                img = Image.open(BytesIO(pix.tobytes("png")))
                ocr_text, ocr_method, ocr_conf = _ocr_pil_image(img, "image/png", gemini_ocr_fallback)
                if ocr_text:
                    text = ocr_text
                    page_method = ocr_method
                    page_conf = ocr_conf
                elif not text:
                    page_method = ocr_method
                    page_conf = 0.15

            page_headings = list(dict.fromkeys(_extract_headings_from_text(text)))
            page_checkboxes.extend(_detect_text_checkboxes(text, idx))

            methods_used.add(page_method)
            confidences.append(page_conf)
            all_headings.extend(page_headings)
            all_widgets.extend(page_widgets)
            all_checkboxes.extend(page_checkboxes)

            widget_lines = [f"{w['field_name']}: {w['field_value']}" for w in page_widgets if w["field_name"] and w["field_name"] not in text]
            combined = (text + "\n" + "\n".join(widget_lines)).strip() if widget_lines else text
            full_chunks.append(f"--- Page {idx} ---\n{combined}")
            pages_out.append(
                {
                    "page_number": idx,
                    "text": combined,
                    "method": page_method,
                    "confidence": page_conf,
                    "headings": page_headings,
                    "table_count": len(page_tables),
                    "widget_count": len(page_widgets),
                    "checkbox_count": len(page_checkboxes),
                }
            )

    avg_conf = round(sum(confidences) / len(confidences), 2) if confidences else 0.0
    return ExtractionResult(
        full_text="\n\n".join(full_chunks).strip(),
        page_count=page_count,
        extraction_method="+".join(sorted(methods_used)) if methods_used else "pymupdf_text",
        extraction_confidence=avg_conf,
        pages=pages_out,
        tables=all_tables,
        headings=list(dict.fromkeys(all_headings)),
        form_widgets=all_widgets,
        checkboxes=all_checkboxes,
    )


def _extract_pdf_pypdf(
    file_path: Path,
    gemini_ocr_fallback: Optional[Callable[[bytes, str], tuple[str, float]]] = None,
) -> ExtractionResult:
    """Pure-Python PDF extraction via pypdf with AcroForm widgets and embedded-image OCR."""
    reader = PdfReader(str(file_path))
    page_count = len(reader.pages)
    pages_out: list[dict[str, Any]] = []
    all_tables: list[dict[str, Any]] = []
    all_headings: list[str] = []
    all_widgets: list[dict[str, Any]] = []
    all_checkboxes: list[dict[str, Any]] = []
    methods_used: set[str] = set()
    confidences: list[float] = []
    full_chunks: list[str] = []

    raw_fields = reader.get_fields() or {}
    for fname, fmeta in raw_fields.items():
        val = fmeta.get("/V", "") if isinstance(fmeta, dict) else ""
        ftype = str(fmeta.get("/FT", "/Tx")) if isinstance(fmeta, dict) else "/Tx"
        val_str = "" if val is None else str(val).lstrip("/").strip()
        if ftype == "/Btn":
            checked = val_str.lower() not in {"", "off", "no", "false", "0"}
            all_checkboxes.append({"label": str(fname), "checked": checked, "page_number": 1, "source": "pdf_widget"})
        all_widgets.append({"field_name": str(fname), "field_value": val_str, "field_type": ftype, "page_number": 1})

    for idx, page in enumerate(reader.pages, start=1):
        text = (page.extract_text() or "").strip()
        page_method = "pypdf_text"
        page_conf = 0.94

        if len(text) < 25:
            # Attempt OCR on embedded page images if present
            ocr_texts: list[str] = []
            ocr_confs: list[float] = []
            try:
                for img_obj in getattr(page, "images", []):
                    with Image.open(BytesIO(img_obj.data)) as pil_img:
                        t_txt, t_method, t_conf = _ocr_pil_image(
                            pil_img, "image/png", gemini_ocr_fallback=gemini_ocr_fallback
                        )
                        if t_txt:
                            ocr_texts.append(t_txt)
                            ocr_confs.append(t_conf)
                            page_method = t_method
            except Exception as exc:
                logger.warning("Embedded PDF image OCR failed on page %d: %s", idx, exc)

            if ocr_texts:
                text = "\n".join(ocr_texts).strip()
                page_conf = round(sum(ocr_confs) / len(ocr_confs), 2)
            elif not text:
                page_method = "ocr_unavailable"
                page_conf = 0.2

        page_tables = _extract_pipe_or_tab_tables(text, idx)
        for pt in page_tables:
            all_tables.append({"page_number": idx, "rows": pt})

        page_headings = _extract_headings_from_text(text)
        page_checkboxes = _detect_text_checkboxes(text, idx)

        methods_used.add(page_method)
        confidences.append(page_conf)
        all_headings.extend(page_headings)
        all_checkboxes.extend(page_checkboxes)

        page_widgets = all_widgets if idx == 1 else []
        widget_lines = [
            f"{w['field_name']}: {w['field_value']}"
            for w in page_widgets
            if w["field_name"] and w["field_name"] not in text
        ]
        combined = (text + "\n" + "\n".join(widget_lines)).strip() if widget_lines else text
        full_chunks.append(f"--- Page {idx} ---\n{combined}")

        pages_out.append(
            {
                "page_number": idx,
                "text": combined,
                "method": page_method,
                "confidence": page_conf,
                "headings": page_headings,
                "table_count": len(page_tables),
                "widget_count": len(page_widgets),
                "checkbox_count": len(page_checkboxes),
            }
        )

    avg_conf = round(sum(confidences) / len(confidences), 2) if confidences else 0.0
    return ExtractionResult(
        full_text="\n\n".join(full_chunks).strip(),
        page_count=page_count,
        extraction_method="+".join(sorted(methods_used)) if methods_used else "pypdf_text",
        extraction_confidence=avg_conf,
        pages=pages_out,
        tables=all_tables,
        headings=list(dict.fromkeys(all_headings)),
        form_widgets=all_widgets,
        checkboxes=all_checkboxes,
    )


def _extract_docx(file_path: Path) -> ExtractionResult:
    if DocxDocument is not None:
        doc = DocxDocument(file_path)
        lines: list[str] = []
        headings: list[str] = []
        tables_out: list[dict[str, Any]] = []

        for para in doc.paragraphs:
            txt = para.text.strip()
            if not txt:
                continue
            style_name = (para.style.name if para.style else "") or ""
            if "Heading" in style_name or "Title" in style_name:
                headings.append(txt)
            lines.append(txt)

        for tbl in doc.tables:
            rows: list[list[str]] = []
            for row in tbl.rows:
                cells = [cell.text.strip().replace("\n", " ") for cell in row.cells]
                rows.append(cells)
                if len(cells) >= 2 and cells[0]:
                    lines.append(f"{cells[0]}: {cells[1]}")
                elif cells:
                    lines.append(" | ".join(c for c in cells if c))
            if rows:
                tables_out.append({"page_number": 1, "rows": rows})

        full_text = "\n".join(lines).strip()
        method = "python_docx"
    else:
        # Pure-stdlib DOCX XML extraction fallback
        lines = []
        headings = []
        tables_out = []
        with zipfile.ZipFile(file_path, "r") as zf:
            xml_bytes = zf.read("word/document.xml")
        root = ET.fromstring(xml_bytes)
        body = root.find(f"{W_NS}body")
        if body is not None:
            for child in body:
                if child.tag == f"{W_NS}p":
                    texts = [t.text or "" for t in child.iter(f"{W_NS}t")]
                    para_txt = "".join(texts).strip()
                    if not para_txt:
                        continue
                    p_style = child.find(f".//{W_NS}pStyle")
                    style_val = p_style.attrib.get(f"{W_NS}val", "") if p_style is not None else ""
                    if "Heading" in style_val or "Title" in style_val:
                        headings.append(para_txt)
                    lines.append(para_txt)
                elif child.tag == f"{W_NS}tbl":
                    rows = []
                    for tr in child.findall(f"{W_NS}tr"):
                        cells = []
                        for tc in tr.findall(f"{W_NS}tc"):
                            cell_txt = " ".join(
                                "".join(t.text or "" for t in p.iter(f"{W_NS}t")).strip()
                                for p in tc.findall(f"{W_NS}p")
                            ).strip()
                            cells.append(cell_txt)
                        if cells:
                            rows.append(cells)
                            if len(cells) >= 2 and cells[0]:
                                lines.append(f"{cells[0]}: {cells[1]}")
                            else:
                                lines.append(" | ".join(c for c in cells if c))
                    if rows:
                        tables_out.append({"page_number": 1, "rows": rows})
        full_text = "\n".join(lines).strip()
        method = "docx_xml_stdlib"

    headings.extend(_extract_headings_from_text(full_text))
    headings = list(dict.fromkeys(headings))
    checkboxes = _detect_text_checkboxes(full_text, 1)

    return ExtractionResult(
        full_text=full_text,
        page_count=1,
        extraction_method=method,
        extraction_confidence=0.98 if full_text else 0.2,
        pages=[
            {
                "page_number": 1,
                "text": full_text,
                "method": method,
                "confidence": 0.98 if full_text else 0.2,
                "headings": headings,
                "table_count": len(tables_out),
                "widget_count": 0,
                "checkbox_count": len(checkboxes),
            }
        ],
        tables=tables_out,
        headings=headings,
        form_widgets=[],
        checkboxes=checkboxes,
    )


def _extract_image(
    file_path: Path,
    mime_type: str,
    gemini_ocr_fallback: Optional[Callable[[bytes, str], tuple[str, float]]] = None,
) -> ExtractionResult:
    with Image.open(file_path) as img:
        text, method, conf = _ocr_pil_image(
            img, mime_type=mime_type, gemini_ocr_fallback=gemini_ocr_fallback
        )

    headings = _extract_headings_from_text(text)
    checkboxes = _detect_text_checkboxes(text, 1)
    return ExtractionResult(
        full_text=text,
        page_count=1,
        extraction_method=method,
        extraction_confidence=conf,
        pages=[
            {
                "page_number": 1,
                "text": text,
                "method": method,
                "confidence": conf,
                "headings": headings,
                "table_count": 0,
                "widget_count": 0,
                "checkbox_count": len(checkboxes),
            }
        ],
        tables=[],
        headings=headings,
        form_widgets=[],
        checkboxes=checkboxes,
    )


def extract_document(
    file_path: Path,
    extension: str,
    mime_type: str,
    gemini_ocr_fallback: Optional[Callable[[bytes, str], tuple[str, float]]] = None,
) -> ExtractionResult:
    """Extract text, tables, headings, form fields, checkboxes, and page info."""
    ext = extension.lower()
    if ext == ".pdf":
        if fitz is not None:
            return _extract_pdf_pymupdf(file_path, gemini_ocr_fallback=gemini_ocr_fallback)
        return _extract_pdf_pypdf(file_path, gemini_ocr_fallback=gemini_ocr_fallback)
    if ext == ".docx":
        return _extract_docx(file_path)
    if ext in {".png", ".jpg", ".jpeg", ".webp"}:
        return _extract_image(file_path, mime_type, gemini_ocr_fallback=gemini_ocr_fallback)
    raise ValueError(f"Unsupported extension for extraction: {ext}")
