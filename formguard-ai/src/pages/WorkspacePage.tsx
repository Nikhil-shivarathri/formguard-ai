import { useCallback, useEffect, useMemo, useState } from 'react';
import { Check, CheckCircle2, FileText, Undo2, X } from 'lucide-react';
import { Link, useParams } from 'react-router-dom';
import { api } from '../api/client';
import { EmptyState } from '../components/common/EmptyState';
import { ReviewStatusBadge, SeverityBadge } from '../components/common/SeverityBadge';
import { AppShell } from '../components/layout/AppShell';
import { useAppContext } from '../context/AppContext';
import type { AnalysisDetail, IssueItem } from '../types/formguard';

export function WorkspacePage() {
  const { id } = useParams<{ id: string }>();
  const { setActiveAnalysis, showToast } = useAppContext();

  const [analysis, setAnalysis] = useState<AnalysisDetail | null>(null);
  const [selectedId, setSelectedId] = useState<string | null>(null);
  const [draftValue, setDraftValue] = useState('');
  const [confirmedCheck, setConfirmedCheck] = useState(false);
  const [busy, setBusy] = useState(false);

  const load = useCallback(async () => {
    if (!id) return;
    const data = await api.getAnalysis(id);
    setAnalysis(data);
    setActiveAnalysis(data);
  }, [id, setActiveAnalysis]);

  useEffect(() => {
    load();
  }, [load]);

  const actionableIssues = useMemo(
    () => (analysis?.issues || []).filter((i) => i.severity !== 'SUCCESS'),
    [analysis]
  );

  const selectedIssue: IssueItem | undefined = useMemo(
    () => actionableIssues.find((i) => i.id === selectedId) || actionableIssues[0],
    [actionableIssues, selectedId]
  );

  useEffect(() => {
    if (!selectedIssue) return;
    setDraftValue(
      selectedIssue.resolved_value ??
        (selectedIssue.suggested_correction !== 'needs_user_verification'
          ? selectedIssue.suggested_correction
          : '')
    );
    setConfirmedCheck(false);
  }, [selectedIssue?.id, selectedIssue?.resolved_value]);

  const addressedCount = actionableIssues.filter((i) => i.review_status !== 'unresolved').length;
  const progressPct = actionableIssues.length
    ? Math.round((addressedCount / actionableIssues.length) * 100)
    : 100;

  const runWithConfirmation = async (fn: () => Promise<unknown>, successMsg: string) => {
    if (!confirmedCheck) {
      showToast('Please tick the confirmation checkbox before applying a correction', 'error');
      return;
    }
    setBusy(true);
    try {
      await fn();
      showToast(successMsg, 'success');
      await load();
    } catch (err) {
      showToast(err instanceof Error ? err.message : 'Action failed', 'error');
    } finally {
      setBusy(false);
    }
  };

  const handleUndo = async (issueId: string) => {
    setBusy(true);
    try {
      await api.undoIssue(issueId);
      showToast('Undid last change', 'info');
      await load();
    } catch (err) {
      showToast(err instanceof Error ? err.message : 'Undo failed', 'error');
    } finally {
      setBusy(false);
    }
  };

  return (
    <AppShell analysisId={id} isDemo={analysis?.is_demo}>
      <div className="space-y-5">
        <div className="flex flex-col gap-3 sm:flex-row sm:items-center sm:justify-between">
          <div>
            <h1 className="text-2xl font-bold tracking-tight text-slate-900">
              Correction Workspace
            </h1>
            <p className="mt-1 text-sm text-slate-600">
              Review issues side-by-side, confirm edits manually, and track before-vs-after changes.
            </p>
          </div>
          <div className="flex items-center gap-3">
            <div className="text-right">
              <div className="text-xs font-semibold text-slate-800">
                {addressedCount} of {actionableIssues.length} issues addressed ({progressPct}%)
              </div>
              <div className="mt-1 h-1.5 w-44 overflow-hidden rounded-full bg-slate-200">
                <div
                  className="h-full rounded-full bg-violet-600 transition-all"
                  style={{ width: `${progressPct}%` }}
                />
              </div>
            </div>
            {id && (
              <Link
                to={`/analysis/${id}/report`}
                className="rounded-lg bg-slate-900 px-3.5 py-2 text-xs font-semibold text-white hover:bg-slate-800"
              >
                Final Report
              </Link>
            )}
          </div>
        </div>

        {!analysis || actionableIssues.length === 0 ? (
          <EmptyState
            title="No actionable issues remaining"
            description="Every critical error and warning in this package is clear. Proceed to the Final Report page to download your checklist PDF."
            action={
              id && (
                <Link
                  to={`/analysis/${id}/report`}
                  className="rounded-lg bg-slate-900 px-4 py-2 text-sm text-white"
                >
                  Open Final Report
                </Link>
              )
            }
          />
        ) : (
          <div className="grid gap-5 lg:grid-cols-12">
            {/* Left Pane: Issues Queue */}
            <div className="fg-card overflow-hidden lg:col-span-4">
              <div className="border-b border-slate-200 px-4 py-3 text-xs font-semibold uppercase tracking-wide text-slate-500">
                Issues Queue ({actionableIssues.length})
              </div>
              <div className="max-h-[600px] divide-y divide-slate-100 overflow-y-auto">
                {actionableIssues.map((item) => {
                  const active = selectedIssue?.id === item.id;
                  return (
                    <button
                      key={item.id}
                      type="button"
                      onClick={() => setSelectedId(item.id)}
                      className={`w-full px-4 py-3.5 text-left transition ${
                        active ? 'bg-blue-50/70' : 'hover:bg-slate-50'
                      }`}
                    >
                      <div className="flex items-center justify-between gap-2">
                        <SeverityBadge severity={item.severity} />
                        <ReviewStatusBadge status={item.review_status} />
                      </div>
                      <div className="mt-2 text-xs font-semibold text-slate-900">{item.title}</div>
                      <div className="mt-0.5 text-[11px] text-slate-500">
                        {item.document_name} {item.field_name ? `• ${item.field_name}` : ''}
                      </div>
                    </button>
                  );
                })}
              </div>
            </div>

            {/* Center Pane: Before vs After Editor */}
            {selectedIssue && (
              <div className="fg-card space-y-5 p-5 lg:col-span-5">
                <div className="space-y-1.5 border-b border-slate-100 pb-4">
                  <div className="flex flex-wrap items-center gap-2">
                    <SeverityBadge severity={selectedIssue.severity} />
                    <ReviewStatusBadge status={selectedIssue.review_status} />
                    <span className="text-xs text-slate-500">
                      Confidence: {Math.round(selectedIssue.confidence_score * 100)}%
                    </span>
                  </div>
                  <h2 className="text-base font-bold text-slate-900">{selectedIssue.title}</h2>
                  <p className="text-sm text-slate-700">{selectedIssue.explanation}</p>
                </div>

                <div className="grid gap-3 sm:grid-cols-2">
                  <div className="rounded-xl border border-red-200/70 bg-red-50/40 p-3.5">
                    <div className="text-[11px] font-semibold uppercase tracking-wide text-red-700">
                      Before (Original)
                    </div>
                    <div className="mt-1.5 font-mono text-xs text-slate-900">
                      {selectedIssue.detected_value || '[Empty]'}
                    </div>
                  </div>
                  <div className="rounded-xl border border-emerald-200/70 bg-emerald-50/40 p-3.5">
                    <div className="text-[11px] font-semibold uppercase tracking-wide text-emerald-700">
                      After (Proposed / Approved)
                    </div>
                    <div className="mt-1.5 font-mono text-xs text-slate-900">
                      {selectedIssue.resolved_value || draftValue || 'Pending user input'}
                    </div>
                  </div>
                </div>

                <div>
                  <label className="block text-xs font-semibold text-slate-700">
                    Corrected Value
                  </label>
                  <input
                    type="text"
                    value={draftValue}
                    onChange={(e) => setDraftValue(e.target.value)}
                    placeholder="Enter verified value..."
                    className="mt-1.5 w-full rounded-lg border border-slate-300 px-3 py-2 text-sm text-slate-900 focus:border-blue-500 focus:outline-none"
                  />
                  {selectedIssue.needs_user_verification && (
                    <p className="mt-1.5 text-xs text-amber-700">
                      AI flagged this item as needing user verification — enter the exact value from your official
                      records.
                    </p>
                  )}
                </div>

                {selectedIssue.review_status === 'unresolved' ? (
                  <div className="space-y-3 rounded-xl border border-slate-200 bg-slate-50 p-3.5">
                    <label className="flex cursor-pointer items-center gap-2 text-xs font-medium text-slate-800">
                      <input
                        type="checkbox"
                        checked={confirmedCheck}
                        onChange={(e) => setConfirmedCheck(e.target.checked)}
                        className="rounded border-slate-300 text-blue-600"
                      />
                      I confirm this correction is accurate (original files remain untouched)
                    </label>

                    <div className="flex flex-wrap gap-2">
                      {selectedIssue.suggested_correction &&
                        selectedIssue.suggested_correction !== 'needs_user_verification' && (
                          <button
                            type="button"
                            disabled={busy}
                            onClick={() =>
                              runWithConfirmation(
                                () => api.acceptFix(selectedIssue.id, draftValue || undefined),
                                'Accepted suggested correction'
                              )
                            }
                            className="inline-flex items-center gap-1.5 rounded-lg bg-slate-900 px-3 py-2 text-xs font-semibold text-white hover:bg-slate-800 disabled:opacity-50"
                          >
                            <Check className="h-3.5 w-3.5" />
                            Accept Recommendation
                          </button>
                        )}
                      <button
                        type="button"
                        disabled={busy || !draftValue.trim()}
                        onClick={() =>
                          runWithConfirmation(
                            () => api.resolveIssue(selectedIssue.id, draftValue.trim()),
                            'Saved verified manual correction'
                          )
                        }
                        className="inline-flex items-center gap-1.5 rounded-lg bg-blue-600 px-3 py-2 text-xs font-semibold text-white hover:bg-blue-700 disabled:opacity-50"
                      >
                        <CheckCircle2 className="h-3.5 w-3.5" />
                        Confirm & Resolve
                      </button>
                      <button
                        type="button"
                        disabled={busy}
                        onClick={() =>
                          runWithConfirmation(
                            () => api.dismissIssue(selectedIssue.id),
                            'Dismissed suggestion'
                          )
                        }
                        className="inline-flex items-center gap-1.5 rounded-lg border border-slate-300 bg-white px-3 py-2 text-xs font-medium text-slate-600 hover:bg-slate-100"
                      >
                        <X className="h-3.5 w-3.5" />
                        Reject
                      </button>
                    </div>
                  </div>
                ) : (
                  <div className="flex items-center justify-between rounded-xl border border-slate-200 bg-slate-50 p-3.5">
                    <span className="text-xs font-medium text-slate-700">
                      Status: <strong>{selectedIssue.review_status.replace('_', ' ')}</strong>
                    </span>
                    <button
                      type="button"
                      disabled={busy}
                      onClick={() => handleUndo(selectedIssue.id)}
                      className="inline-flex items-center gap-1.5 rounded-lg border border-slate-300 bg-white px-3 py-1.5 text-xs font-semibold text-slate-700 hover:bg-slate-100"
                    >
                      <Undo2 className="h-3.5 w-3.5" />
                      Undo Change
                    </button>
                  </div>
                )}
              </div>
            )}

            {/* Right Pane: Evidence & Extracted Fields */}
            <div className="fg-card space-y-4 p-5 lg:col-span-3">
              <div className="flex items-center gap-2 text-xs font-semibold uppercase tracking-wide text-slate-500">
                <FileText className="h-4 w-4 text-blue-600" />
                Source Evidence & Fields
              </div>
              {selectedIssue?.evidence_reference && (
                <div className="rounded-lg border border-slate-200 bg-slate-50 p-3 font-mono text-[11px] text-slate-700">
                  {selectedIssue.evidence_reference}
                </div>
              )}
              <div className="max-h-[420px] space-y-2 overflow-y-auto pr-1">
                {analysis.extracted_fields.slice(0, 25).map((f) => (
                  <div
                    key={f.id}
                    className="rounded-lg border border-slate-100 bg-white p-2.5 text-xs"
                  >
                    <div className="flex items-center justify-between text-[11px] text-slate-400">
                      <span>{f.document_name}</span>
                      <span>p.{f.page_number}</span>
                    </div>
                    <div className="mt-0.5 font-semibold text-slate-800">
                      {f.field_label}
                      {f.is_required && <span className="ml-1 text-red-600">*</span>}
                    </div>
                    <div className="mt-0.5 font-mono text-[11px] text-slate-600">
                      {f.field_value || '[Empty]'}
                    </div>
                  </div>
                ))}
              </div>
            </div>
          </div>
        )}
      </div>
    </AppShell>
  );
}
