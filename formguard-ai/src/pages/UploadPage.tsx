import { useRef, useState } from 'react';
import {
  ArrowRight,
  Eye,
  FileText,
  Lock,
  Sparkles,
  Trash2,
  UploadCloud,
  X,
} from 'lucide-react';
import { useNavigate } from 'react-router-dom';
import { api } from '../api/client';
import { AppShell } from '../components/layout/AppShell';
import { useAppContext } from '../context/AppContext';
import type { AnalysisCategory, DocumentItem } from '../types/formguard';

const CATEGORIES: AnalysisCategory[] = [
  'Scholarship',
  'University Admission',
  'Job Application',
  'Government Application',
  'General Form',
];

const DOC_TYPES = [
  { value: 'application_form', label: 'Application Form' },
  { value: 'transcript', label: 'Transcript' },
  { value: 'identity_document', label: 'Identity Document' },
  { value: 'resume', label: 'Resume / CV' },
  { value: 'cover_letter', label: 'Cover Letter' },
  { value: 'certificate', label: 'Certificate' },
  { value: 'bank_statement', label: 'Bank Statement' },
  { value: 'recommendation_letter', label: 'Recommendation Letter' },
  { value: 'other', label: 'Other' },
];

const DOC_ROLES = [
  { value: 'filled_form', label: 'Filled Form' },
  { value: 'blank_form', label: 'Blank Form' },
  { value: 'supporting_document', label: 'Supporting Document' },
  { value: 'reference_document', label: 'Reference Document' },
];

export function UploadPage() {
  const navigate = useNavigate();
  const fileInputRef = useRef<HTMLInputElement | null>(null);
  const { setActiveAnalysis, showToast } = useAppContext();

  const [category, setCategory] = useState<AnalysisCategory>('Scholarship');
  const [packageTitle, setPackageTitle] = useState('');
  const [aiConsent, setAiConsent] = useState(false);
  const [stagedDocs, setStagedDocs] = useState<DocumentItem[]>([]);
  const [overrides, setOverrides] = useState<
    Record<string, { document_type: string; document_role: string }>
  >({});
  const [previewDoc, setPreviewDoc] = useState<DocumentItem | null>(null);
  const [uploading, setUploading] = useState(false);
  const [starting, setStarting] = useState(false);
  const [dragOver, setDragOver] = useState(false);
  const [errorMsg, setErrorMsg] = useState<string | null>(null);

  const handleFiles = async (fileList: FileList | null) => {
    if (!fileList || fileList.length === 0) return;
    setErrorMsg(null);
    setUploading(true);
    try {
      const res = await api.uploadDocuments(Array.from(fileList));
      setStagedDocs((prev) => [...prev, ...res.documents]);
      setOverrides((prev) => {
        const next = { ...prev };
        for (const d of res.documents) {
          next[d.id] = { document_type: d.document_type, document_role: d.document_role };
        }
        return next;
      });
      showToast(`Uploaded and pre-classified ${res.documents.length} file(s)`, 'success');
    } catch (err) {
      const msg = err instanceof Error ? err.message : 'File upload failed';
      setErrorMsg(msg);
      showToast(msg, 'error');
    } finally {
      setUploading(false);
      if (fileInputRef.current) fileInputRef.current.value = '';
    }
  };

  const removeDoc = (docId: string) => {
    setStagedDocs((prev) => prev.filter((d) => d.id !== docId));
    setOverrides((prev) => {
      const next = { ...prev };
      delete next[docId];
      return next;
    });
    if (previewDoc?.id === docId) setPreviewDoc(null);
  };

  const handleStartAnalysis = async () => {
    if (stagedDocs.length === 0) {
      setErrorMsg('Please upload at least one document to begin analysis.');
      return;
    }
    setStarting(true);
    setErrorMsg(null);
    try {
      const analysis = await api.startAnalysis({
        document_ids: stagedDocs.map((d) => d.id),
        category,
        title: packageTitle.trim() || undefined,
        ai_consent_granted: aiConsent,
        document_overrides: overrides,
      });
      setActiveAnalysis(analysis);
      navigate(`/analysis/${analysis.id}/processing`);
    } catch (err) {
      const msg = err instanceof Error ? err.message : 'Failed to start analysis';
      setErrorMsg(msg);
      showToast(msg, 'error');
    } finally {
      setStarting(false);
    }
  };

  return (
    <AppShell>
      <div className="mx-auto max-w-5xl space-y-6">
        <div>
          <h1 className="text-2xl font-bold tracking-tight text-slate-900">
            Upload Application Package
          </h1>
          <p className="mt-1 text-sm text-slate-600">
            Upload your form along with supporting transcripts, IDs, resumes, or letters for cross-document review.
          </p>
        </div>

        {/* Category & Title */}
        <div className="fg-card grid gap-4 p-5 sm:grid-cols-2">
          <div>
            <label className="block text-xs font-semibold uppercase tracking-wide text-slate-500">
              Analysis Category
            </label>
            <select
              aria-label="Analysis Category"
              value={category}
              onChange={(e) => setCategory(e.target.value as AnalysisCategory)}
              className="mt-1.5 w-full rounded-lg border border-slate-300 bg-white px-3 py-2 text-sm font-medium text-slate-900 focus:border-blue-500 focus:outline-none"
            >
              {CATEGORIES.map((c) => (
                <option key={c} value={c}>
                  {c}
                </option>
              ))}
            </select>
          </div>
          <div>
            <label className="block text-xs font-semibold uppercase tracking-wide text-slate-500">
              Package Name (Optional)
            </label>
            <input
              type="text"
              value={packageTitle}
              onChange={(e) => setPackageTitle(e.target.value)}
              placeholder="e.g., Fall 2026 Merit Scholarship"
              className="mt-1.5 w-full rounded-lg border border-slate-300 bg-white px-3 py-2 text-sm text-slate-900 focus:border-blue-500 focus:outline-none"
            />
          </div>
        </div>

        {/* Dropzone */}
        <div
          onDragOver={(e) => {
            e.preventDefault();
            setDragOver(true);
          }}
          onDragLeave={() => setDragOver(false)}
          onDrop={(e) => {
            e.preventDefault();
            setDragOver(false);
            handleFiles(e.dataTransfer.files);
          }}
          onClick={() => fileInputRef.current?.click()}
          className={`flex cursor-pointer flex-col items-center justify-center rounded-2xl border-2 border-dashed p-10 text-center transition ${
            dragOver
              ? 'border-blue-500 bg-blue-50/70'
              : 'border-slate-300 bg-white hover:border-slate-400 hover:bg-slate-50/60'
          }`}
        >
          <input
            ref={fileInputRef}
            type="file"
            multiple
            accept=".pdf,.png,.jpg,.jpeg,.webp,.docx"
            onChange={(e) => handleFiles(e.target.files)}
            className="hidden"
          />
          <div className="flex h-12 w-12 items-center justify-center rounded-xl bg-blue-50 text-blue-600">
            <UploadCloud className="h-6 w-6" />
          </div>
          <p className="mt-3 text-sm font-semibold text-slate-900">
            {uploading ? 'Validating & extracting preview…' : 'Drag and drop files here, or click to browse'}
          </p>
          <p className="mt-1 text-xs text-slate-500">
            Supports multiple files: PDF, DOCX, PNG, JPG, WEBP (up to 20 MB per file)
          </p>
        </div>

        {errorMsg && (
          <div className="rounded-xl border border-red-200 bg-red-50 px-4 py-3 text-sm text-red-700">
            {errorMsg}
          </div>
        )}

        {/* Uploaded Files Classification Table */}
        {stagedDocs.length > 0 && (
          <div className="fg-card overflow-hidden">
            <div className="flex items-center justify-between border-b border-slate-200 px-5 py-3.5">
              <h2 className="text-sm font-semibold text-slate-900">
                Staged Documents ({stagedDocs.length})
              </h2>
              <span className="text-xs text-slate-500">
                Review auto-detected document type & role before analysis
              </span>
            </div>
            <div className="divide-y divide-slate-100">
              {stagedDocs.map((doc) => {
                const ov = overrides[doc.id] || {
                  document_type: doc.document_type,
                  document_role: doc.document_role,
                };
                return (
                  <div
                    key={doc.id}
                    className="flex flex-col gap-3 px-5 py-4 lg:flex-row lg:items-center lg:justify-between"
                  >
                    <div className="flex items-start gap-3">
                      <div className="flex h-9 w-9 shrink-0 items-center justify-center rounded-lg bg-slate-100 text-slate-700">
                        <FileText className="h-4 w-4" />
                      </div>
                      <div>
                        <div className="text-sm font-semibold text-slate-900">{doc.filename}</div>
                        <div className="text-xs text-slate-500">
                          {(doc.file_size / 1024).toFixed(1)} KB • {doc.page_count} page(s) •{' '}
                          {Math.round(doc.extraction_confidence * 100)}% extraction ({doc.extraction_method})
                        </div>
                      </div>
                    </div>

                    <div className="flex flex-wrap items-center gap-2.5">
                      <select
                        aria-label={`Type for ${doc.filename}`}
                        value={ov.document_type}
                        onChange={(e) =>
                          setOverrides((prev) => ({
                            ...prev,
                            [doc.id]: { ...ov, document_type: e.target.value },
                          }))
                        }
                        className="rounded-lg border border-slate-200 bg-white px-2.5 py-1.5 text-xs font-medium text-slate-700"
                      >
                        {DOC_TYPES.map((t) => (
                          <option key={t.value} value={t.value}>
                            {t.label}
                          </option>
                        ))}
                      </select>

                      <select
                        aria-label={`Role for ${doc.filename}`}
                        value={ov.document_role}
                        onChange={(e) =>
                          setOverrides((prev) => ({
                            ...prev,
                            [doc.id]: { ...ov, document_role: e.target.value },
                          }))
                        }
                        className="rounded-lg border border-slate-200 bg-white px-2.5 py-1.5 text-xs font-medium text-slate-700"
                      >
                        {DOC_ROLES.map((r) => (
                          <option key={r.value} value={r.value}>
                            {r.label}
                          </option>
                        ))}
                      </select>

                      <button
                        type="button"
                        onClick={() => setPreviewDoc(doc)}
                        className="inline-flex items-center gap-1 rounded-lg border border-slate-200 px-2.5 py-1.5 text-xs font-medium text-slate-600 hover:bg-slate-50"
                      >
                        <Eye className="h-3.5 w-3.5" />
                        Preview
                      </button>

                      <button
                        type="button"
                        aria-label={`Remove ${doc.filename}`}
                        onClick={() => removeDoc(doc.id)}
                        className="inline-flex items-center rounded-lg border border-red-200 p-1.5 text-red-600 hover:bg-red-50"
                      >
                        <Trash2 className="h-3.5 w-3.5" />
                      </button>
                    </div>
                  </div>
                );
              })}
            </div>
          </div>
        )}

        {/* Privacy & AI Consent Box */}
        <div className="fg-card space-y-3 p-5">
          <div className="flex items-start gap-3">
            <div className="flex h-8 w-8 shrink-0 items-center justify-center rounded-lg bg-slate-100 text-slate-700">
              <Lock className="h-4 w-4" />
            </div>
            <div className="flex-1">
              <h3 className="text-sm font-semibold text-slate-900">
                Privacy & Cloud AI Processing Consent
              </h3>
              <p className="mt-1 text-xs leading-relaxed text-slate-600">
                Files are staged temporarily on our backend for text extraction and deleted automatically once
                extraction finishes. Deterministic rule checks and cross-document comparisons run locally in Python.
                By checking the box below, you consent to sending extracted text excerpts to Google Gemini API (via
                server-side API key) for semantic instruction interpretation and plain-English explanations.
              </p>
              <label className="mt-3 inline-flex cursor-pointer items-center gap-2.5 rounded-lg border border-slate-200 bg-slate-50 px-3 py-2 text-xs font-medium text-slate-800">
                <input
                  type="checkbox"
                  checked={aiConsent}
                  onChange={(e) => setAiConsent(e.target.checked)}
                  className="rounded border-slate-300 text-blue-600"
                />
                <Sparkles className="h-3.5 w-3.5 text-violet-600" />
                <span>
                  I consent to cloud processing with Google Gemini AI for deeper semantic analysis (optional)
                </span>
              </label>
            </div>
          </div>
        </div>

        {/* Submit Action */}
        <div className="flex items-center justify-end gap-3">
          <button
            type="button"
            disabled={starting || uploading || stagedDocs.length === 0}
            onClick={handleStartAnalysis}
            className="inline-flex items-center gap-2 rounded-lg bg-slate-900 px-6 py-2.5 text-sm font-semibold text-white shadow-sm hover:bg-slate-800 disabled:cursor-not-allowed disabled:opacity-50"
          >
            {starting ? 'Starting Analysis…' : 'Run Full Package Analysis'}
            <ArrowRight className="h-4 w-4" />
          </button>
        </div>

        {/* File Preview Modal */}
        {previewDoc && (
          <div className="fixed inset-0 z-50 flex items-center justify-center bg-slate-900/40 p-4">
            <div className="w-full max-w-2xl rounded-2xl border border-slate-200 bg-white shadow-xl">
              <div className="flex items-center justify-between border-b border-slate-200 px-5 py-3.5">
                <div>
                  <h3 className="text-sm font-semibold text-slate-900">{previewDoc.filename}</h3>
                  <p className="text-xs text-slate-500">
                    {previewDoc.page_count} page(s) • {previewDoc.extraction_method}
                  </p>
                </div>
                <button
                  type="button"
                  onClick={() => setPreviewDoc(null)}
                  className="rounded-lg p-1.5 text-slate-400 hover:bg-slate-100 hover:text-slate-700"
                >
                  <X className="h-4 w-4" />
                </button>
              </div>
              <div className="max-h-96 overflow-y-auto p-5">
                <pre className="whitespace-pre-wrap rounded-lg border border-slate-200 bg-slate-50 p-3.5 font-mono text-xs text-slate-700">
                  {previewDoc.extracted_text_preview || 'No preview text extracted (scanned/image file will run OCR during full analysis).'}
                </pre>
              </div>
            </div>
          </div>
        )}
      </div>
    </AppShell>
  );
}
