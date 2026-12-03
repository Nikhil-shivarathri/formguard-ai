# FormGuard AI

**Catch Every Mistake Before You Submit.**

FormGuard AI is a full-stack, pre-submission document and form intelligence platform that detects missing information, formatting mistakes, conditional follow-up gaps, and cross-document inconsistencies before applicants submit high-stakes forms.

---

## Architecture Overview

- **Frontend (`formguard-ai/`)**: React 19, TypeScript, Vite, Tailwind CSS v4, Lucide React, Recharts, React Router.
- **Backend (`backend/`)**: Python, FastAPI, Pydantic, SQLAlchemy (SQLite for MVP, PostgreSQL-compatible schema), ReportLab PDF generation, deterministic rule engine, cross-document comparison engine.
- **Document Processing**:
  - PDF extraction via `pypdf` (plus optional `PyMuPDF` when supported by host OS policy) for text, AcroForm widgets, checkboxes, and embedded image OCR.
  - DOCX extraction via `python-docx` / stdlib OpenXML (`zipfile` + `xml.etree.ElementTree`).
  - Image OCR via Pillow + Tesseract (`pytesseract`) with optional consent-gated Gemini multimodal OCR fallback.
- **AI Engine**: Official Google Gen AI Python SDK (`google-genai`) using the Interactions API (`gemini-3.8-flash`), structured JSON outputs validated via Pydantic, retries/rate-limit backoff, timeouts, and strict server-side `GEMINI_API_KEY` protection.

---

## Folder Structure

```text
.
├── .env.example
├── README.md
├── backend/
│   ├── requirements.txt
│   ├── app/
│   │   ├── main.py
│   │   ├── config.py
│   │   ├── database.py
│   │   ├── models/db_models.py        # User, Document, Analysis, ExtractedField, Issue, Correction, ValidationResult, Checklist
│   │   ├── schemas/
│   │   │   ├── api.py                 # FastAPI REST schemas
│   │   │   └── ai.py                  # Gemini structured output schemas
│   │   ├── services/
│   │   │   ├── ingestion.py           # Validation, magic-byte checks, temp staging, auto-cleanup
│   │   │   ├── extraction.py          # PDF, DOCX, Image, OCR, tables, widgets, checkboxes
│   │   │   ├── classifier.py          # Document type & role (blank vs filled vs supporting)
│   │   │   ├── field_extractor.py     # Structured field & semantic type extraction
│   │   │   ├── rule_engine.py         # 12 deterministic Python validation rules
│   │   │   ├── comparator.py          # Cross-document entity normalization & comparison
│   │   │   ├── gemini_service.py      # Google Gemini Interactions API service
│   │   │   ├── scorer.py              # Transparent Python readiness score (0-100)
│   │   │   ├── pipeline.py            # 8-stage async pipeline orchestrator
│   │   │   └── report_generator.py    # ReportLab PDF report & checklist export
│   │   └── api/routes.py              # REST endpoints
│   └── tests/                         # Unit, scenario (A-G), and API integration tests
└── formguard-ai/                      # React + TypeScript + Vite + Tailwind frontend
    ├── src/
    │   ├── api/client.ts
    │   ├── context/AppContext.tsx
    │   ├── types/formguard.ts
    │   ├── components/
    │   ├── pages/                     # Landing, Dashboard, Upload, Processing, Results, Compare, Workspace, Report
    │   └── tests/
    └── vite.config.ts
```

---

## Setup & Installation

### 1. Environment Configuration

Copy `.env.example` to `.env` in the project root (or `backend/.env`) and add your backend Gemini key (optional — deterministic local validation works without a key):

```env
GEMINI_API_KEY=your_gemini_api_key_here
GEMINI_MODEL=gemini-3.8-flash
```

> **Security note:** Never place `GEMINI_API_KEY` inside `formguard-ai/.env` or any `VITE_*` variable.

### 2. Run Backend (FastAPI)

```powershell
cd backend
python -m venv .venv
.venv\Scripts\python.exe -m pip install -r requirements.txt
.venv\Scripts\python.exe -m uvicorn app.main:app --reload --host 127.0.0.1 --port 8000
```

API interactive docs: `http://127.0.0.1:8000/docs`

### 3. Run Frontend (Vite + React)

```powershell
cd formguard-ai
npm install
npm run dev
```

Open `http://localhost:5173`. Vite proxies `/api/*` requests directly to `http://127.0.0.1:8000`.

---

## Running Tests

### Backend Tests (12 tests covering Scenarios A–G, extraction, cleanup, and API endpoints)

```powershell
cd backend
.venv\Scripts\python.exe -m pytest -v
```

### Frontend Component Tests & TypeScript Build

```powershell
cd formguard-ai
npm test
npm run build
```

---

## Privacy, Security & MVP Limitations

- **Temporary File Storage**: Uploaded files are temporarily written to `backend/tmp_uploads/` for extraction and deleted automatically as soon as extraction completes (plus periodic TTL cleanup).
- **Explicit Cloud AI Consent**: Documents are never sent to Google Gemini unless the user checks the consent option on the Upload page AND `GEMINI_API_KEY` is configured on the backend.
- **OCR Availability**: Local image/scanned-PDF OCR uses Tesseract when installed on the host OS, with optional consent-gated Gemini multimodal OCR fallback. If neither is available, FormGuard flags low extraction confidence transparently rather than fabricating text.
- **No Automated Original File Mutation**: Original uploaded PDFs/DOCX/images are never altered; user-confirmed corrections are tracked in the `Corrections` audit log and exported in the final ReportLab PDF summary.
- **Disclaimer**: FormGuard AI assists with pre-submission document review and does not guarantee application acceptance or replace official/legal advice.

Devloper Name - Nikhil , Rakesh
