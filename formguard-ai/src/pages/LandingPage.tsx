import {
  ArrowRight,
  CheckCircle2,
  FileCheck2,
  FileText,
  GitCompare,
  Lock,
  ShieldCheck,
  Sparkles,
  UploadCloud,
} from 'lucide-react';
import { Link } from 'react-router-dom';
import { Navbar } from '../components/layout/Navbar';

const STEPS = [
  {
    step: '01',
    title: 'Upload Your Package',
    desc: 'Drop forms, transcripts, IDs, resumes, or bank statements in PDF, DOCX, or image format.',
  },
  {
    step: '02',
    title: 'Extract & Classify',
    desc: 'Layout-aware text extraction and OCR capture fields, tables, checkboxes, and document roles.',
  },
  {
    step: '03',
    title: 'Cross-Check & Validate',
    desc: 'Deterministic Python rules and optional Gemini AI verify formats, limits, and cross-document consistency.',
  },
  {
    step: '04',
    title: 'Confirm Fixes & Export',
    desc: 'Review plain-English explanations with evidence, confirm edits, and export your readiness PDF report.',
  },
];

const FEATURES = [
  {
    icon: GitCompare,
    title: 'Cross-Document Intelligence',
    desc: 'Compare GPA, dates of birth, names, IDs, and financial figures across every file in your package.',
  },
  {
    icon: FileCheck2,
    title: 'Explainable Error Detection',
    desc: 'Every flag includes plain-English reasoning, practical impact, and verbatim source evidence.',
  },
  {
    icon: CheckCircle2,
    title: 'Smart Submission Readiness',
    desc: 'Transparent Python-computed 0–100 score and interactive pre-submission checklist.',
  },
  {
    icon: Sparkles,
    title: 'Conditional Field Detection',
    desc: 'Spots "If yes, provide details" instructions and missing required supporting attachments.',
  },
  {
    icon: FileText,
    title: 'Before vs. After Workspace',
    desc: 'Review suggested fixes side-by-side, edit manually, undo changes, and never auto-alter originals.',
  },
  {
    icon: Lock,
    title: 'Consent-Gated Privacy',
    desc: 'Server-side API key protection, temporary file auto-cleanup, and explicit opt-in for cloud AI.',
  },
];

const SUPPORTED_DOCS = [
  'Scholarship Applications',
  'University Admission Forms',
  'Job Applications & Resumes',
  'Government & Visa Forms',
  'Registration Forms',
  'Cover Letters',
  'Academic Transcripts',
  'Identity Documents & Certificates',
];

export function LandingPage() {
  return (
    <div className="min-h-screen bg-white text-slate-900">
      <Navbar />

      {/* Hero */}
      <section className="border-b border-slate-200 bg-slate-50/70">
        <div className="mx-auto max-w-6xl px-4 py-20 sm:px-6 lg:px-8">
          <div className="mx-auto max-w-3xl text-center">
            <div className="mb-5 inline-flex items-center gap-2 rounded-full border border-blue-200 bg-blue-50 px-3.5 py-1 text-xs font-semibold text-blue-700">
              <ShieldCheck className="h-3.5 w-3.5" />
              Pre-Submission Document & Form Intelligence
            </div>
            <h1 className="text-4xl font-bold tracking-tight text-slate-950 sm:text-5xl">
              Catch Every Mistake Before You Submit.
            </h1>
            <p className="mt-5 text-lg leading-relaxed text-slate-600">
              Your intelligent AI assistant for analysing forms, applications, and supporting documents.
            </p>
            <div className="mt-8 flex flex-wrap items-center justify-center gap-3.5">
              <Link
                to="/upload"
                className="inline-flex items-center gap-2 rounded-lg bg-slate-900 px-6 py-3 text-sm font-semibold text-white shadow-sm transition hover:bg-slate-800"
              >
                <UploadCloud className="h-4 w-4" />
                Start Analysing
                <ArrowRight className="h-4 w-4" />
              </Link>
              <Link
                to="/dashboard"
                className="inline-flex items-center gap-2 rounded-lg border border-slate-300 bg-white px-5 py-3 text-sm font-semibold text-slate-700 transition hover:bg-slate-50"
              >
                Open Dashboard
              </Link>
            </div>
          </div>

          {/* Product Explanation Card */}
          <div className="mx-auto mt-14 max-w-4xl rounded-2xl border border-slate-200 bg-white p-6 shadow-sm sm:p-8">
            <div className="grid gap-6 md:grid-cols-3">
              <div>
                <div className="text-xs font-semibold uppercase tracking-wider text-blue-600">
                  The Problem
                </div>
                <p className="mt-2 text-sm leading-relaxed text-slate-600">
                  High-stakes applications fail over avoidable errors: mismatched GPAs between transcripts and forms,
                  blank conditional sections, or malformed dates and emails.
                </p>
              </div>
              <div>
                <div className="text-xs font-semibold uppercase tracking-wider text-violet-600">
                  How FormGuard Helps
                </div>
                <p className="mt-2 text-sm leading-relaxed text-slate-600">
                  FormGuard AI pairs deterministic Python validation rules with Google Gemini reasoning to audit your
                  entire document package side-by-side.
                </p>
              </div>
              <div>
                <div className="text-xs font-semibold uppercase tracking-wider text-emerald-600">
                  Human-in-the-Loop
                </div>
                <p className="mt-2 text-sm leading-relaxed text-slate-600">
                  Every fix requires your confirmation. Original files are never altered, and uncertain findings ask for
                  your verification instead of guessing.
                </p>
              </div>
            </div>
          </div>
        </div>
      </section>

      {/* How It Works */}
      <section className="mx-auto max-w-6xl px-4 py-16 sm:px-6 lg:px-8">
        <div className="max-w-2xl">
          <h2 className="text-2xl font-bold tracking-tight text-slate-950">How It Works</h2>
          <p className="mt-2 text-sm text-slate-600">
            Four transparent stages from raw upload to verified submission checklist.
          </p>
        </div>
        <div className="mt-8 grid gap-5 sm:grid-cols-2 lg:grid-cols-4">
          {STEPS.map((item) => (
            <div key={item.step} className="fg-card p-5">
              <span className="inline-block rounded-md bg-slate-100 px-2 py-0.5 font-mono text-xs font-semibold text-blue-700">
                STEP {item.step}
              </span>
              <h3 className="mt-3 text-base font-semibold text-slate-900">{item.title}</h3>
              <p className="mt-1.5 text-sm leading-relaxed text-slate-600">{item.desc}</p>
            </div>
          ))}
        </div>
      </section>

      {/* Main Features */}
      <section className="border-y border-slate-200 bg-slate-50/50">
        <div className="mx-auto max-w-6xl px-4 py-16 sm:px-6 lg:px-8">
          <div className="max-w-2xl">
            <h2 className="text-2xl font-bold tracking-tight text-slate-950">Built for High-Stakes Accuracy</h2>
            <p className="mt-2 text-sm text-slate-600">
              Deterministic validation separated cleanly from grounded AI explanations.
            </p>
          </div>
          <div className="mt-8 grid gap-5 sm:grid-cols-2 lg:grid-cols-3">
            {FEATURES.map((feat) => {
              const Icon = feat.icon;
              return (
                <div key={feat.title} className="fg-card p-5">
                  <div className="flex h-9 w-9 items-center justify-center rounded-lg bg-blue-50 text-blue-700">
                    <Icon className="h-4.5 w-4.5" />
                  </div>
                  <h3 className="mt-3.5 text-base font-semibold text-slate-900">{feat.title}</h3>
                  <p className="mt-1.5 text-sm leading-relaxed text-slate-600">{feat.desc}</p>
                </div>
              );
            })}
          </div>
        </div>
      </section>

      {/* Supported Document Types */}
      <section className="mx-auto max-w-6xl px-4 py-16 sm:px-6 lg:px-8">
        <div className="grid gap-10 lg:grid-cols-2 lg:items-center">
          <div>
            <h2 className="text-2xl font-bold tracking-tight text-slate-950">Supported Document Types</h2>
            <p className="mt-2 text-sm leading-relaxed text-slate-600">
              Upload multi-file packages in PDF, DOCX, PNG, JPG, or WEBP. FormGuard automatically distinguishes blank
              forms, completed forms, supporting evidence, and reference guidelines.
            </p>
          </div>
          <div className="grid grid-cols-2 gap-3">
            {SUPPORTED_DOCS.map((doc) => (
              <div
                key={doc}
                className="flex items-center gap-2.5 rounded-xl border border-slate-200 bg-white px-3.5 py-2.5 text-sm font-medium text-slate-800"
              >
                <CheckCircle2 className="h-4 w-4 shrink-0 text-blue-600" />
                <span>{doc}</span>
              </div>
            ))}
          </div>
        </div>
      </section>

      {/* Privacy & Security */}
      <section className="border-t border-slate-200 bg-slate-900 text-white">
        <div className="mx-auto max-w-6xl px-4 py-14 sm:px-6 lg:px-8">
          <div className="grid gap-8 lg:grid-cols-2 lg:items-center">
            <div>
              <div className="inline-flex items-center gap-2 rounded-full bg-white/10 px-3 py-1 text-xs font-medium text-blue-300">
                <Lock className="h-3.5 w-3.5" />
                Privacy & Security Architecture
              </div>
              <h2 className="mt-3 text-2xl font-bold tracking-tight">
                Transparent Processing. Zero Hidden Data Sharing.
              </h2>
              <p className="mt-2.5 text-sm leading-relaxed text-slate-300">
                Uploaded binaries are temporarily staged on the backend strictly for text extraction and deleted
                automatically as soon as extraction finishes. External Gemini AI reasoning only runs when you
                explicitly grant consent, and API keys never leave the server.
              </p>
            </div>
            <div className="grid gap-3 sm:grid-cols-2">
              <div className="rounded-xl border border-white/10 bg-white/5 p-4">
                <div className="text-sm font-semibold">Automatic Temp Cleanup</div>
                <p className="mt-1 text-xs text-slate-300">
                  Original uploaded files are purged immediately after extraction and via TTL sweeps.
                </p>
              </div>
              <div className="rounded-xl border border-white/10 bg-white/5 p-4">
                <div className="text-sm font-semibold">Explicit AI Consent</div>
                <p className="mt-1 text-xs text-slate-300">
                  Run 100% deterministic local rules, or opt in to Gemini cloud explanations per package.
                </p>
              </div>
            </div>
          </div>
        </div>
      </section>

      {/* CTA */}
      <section className="mx-auto max-w-4xl px-4 py-16 text-center sm:px-6">
        <h2 className="text-2xl font-bold tracking-tight text-slate-950">
          Ready to verify your next application package?
        </h2>
        <p className="mt-2 text-sm text-slate-600">
          Upload your forms and supporting documents to detect errors in seconds.
        </p>
        <div className="mt-6 flex justify-center gap-3">
          <Link
            to="/upload"
            className="inline-flex items-center gap-2 rounded-lg bg-blue-600 px-6 py-3 text-sm font-semibold text-white shadow-sm hover:bg-blue-700"
          >
            Start Analysing
            <ArrowRight className="h-4 w-4" />
          </Link>
        </div>
      </section>

      {/* Footer */}
      <footer className="border-t border-slate-200 bg-white py-8">
        <div className="mx-auto flex max-w-6xl flex-col items-center justify-between gap-4 px-4 text-xs text-slate-500 sm:flex-row sm:px-6 lg:px-8">
          <div className="flex items-center gap-2 font-medium text-slate-700">
            <ShieldCheck className="h-4 w-4 text-blue-600" />
            FormGuard AI — Pre-Submission Document Review Assistant
          </div>
          <p>
            FormGuard AI assists with review and does not guarantee application acceptance or replace legal advice.
          </p>
        </div>
      </footer>
    </div>
  );
}
