import { useCallback, useEffect, useState } from 'react';
import {
  AlertTriangle,
  CheckCircle2,
  FileDown,
  ShieldAlert,
} from 'lucide-react';
import { useParams } from 'react-router-dom';
import { api } from '../api/client';
import { EmptyState } from '../components/common/EmptyState';
import { ScoreGauge } from '../components/common/ScoreGauge';
import { SeverityBadge } from '../components/common/SeverityBadge';
import { AppShell } from '../components/layout/AppShell';
import { useAppContext } from '../context/AppContext';
import type { AnalysisDetail } from '../types/formguard';

export function ReportPage() {
  const { id } = useParams<{ id: string }>();
  const { setActiveAnalysis, showToast } = useAppContext();
  const [analysis, setAnalysis] = useState<AnalysisDetail | null>(null);
  const [loading, setLoading] = useState(true);

  const load = useCallback(async () => {
    if (!id) return;
    setLoading(true);
    try {
      const data = await api.getAnalysis(id);
      setAnalysis(data);
      setActiveAnalysis(data);
    } finally {
      setLoading(false);
    }
  }, [id, setActiveAnalysis]);

  useEffect(() => {
    load();
  }, [load]);

  const handleToggleChecklist = async (itemId: string, nextVal: boolean) => {
    if (!id) return;
    try {
      const updated = await api.toggleChecklistItem(id, itemId, nextVal);
      setAnalysis((prev) =>
        prev
          ? {
              ...prev,
              checklist: prev.checklist.map((c) => (c.id === itemId ? updated : c)),
            }
          : prev
      );
    } catch {
      showToast('Could not update checklist item', 'error');
    }
  };

  if (loading) {
    return (
      <AppShell analysisId={id}>
        <div className="fg-card p-10 text-center text-sm text-slate-500">
          Preparing final submission report…
        </div>
      </AppShell>
    );
  }

  if (!analysis) {
    return (
      <AppShell analysisId={id}>
        <EmptyState
          title="Report unavailable"
          description="Analysis report could not be found."
        />
      </AppShell>
    );
  }

  const unresolved = analysis.issues.filter(
    (i) => i.severity !== 'SUCCESS' && i.review_status === 'unresolved'
  );
  const activeCorrections = analysis.corrections.filter((c) => c.is_active);

  return (
    <AppShell analysisId={analysis.id} isDemo={analysis.is_demo}>
      <div className="mx-auto max-w-5xl space-y-6">
        <div className="flex flex-col gap-4 sm:flex-row sm:items-center sm:justify-between">
          <div>
            <h1 className="text-2xl font-bold tracking-tight text-slate-900">
              Final Submission Report & Checklist
            </h1>
            <p className="mt-1 text-sm text-slate-600">
              {analysis.title} • {analysis.category}
            </p>
          </div>
          <a
            href={api.getReportUrl(analysis.id)}
            className="inline-flex items-center gap-2 rounded-lg bg-slate-900 px-5 py-2.5 text-sm font-semibold text-white shadow-sm hover:bg-slate-800"
          >
            <FileDown className="h-4 w-4" />
            Download PDF Report
          </a>
        </div>

        {/* Summary Card */}
        <div className="fg-card flex flex-col gap-6 p-6 sm:flex-row sm:items-center sm:justify-between">
          <div className="flex items-center gap-5">
            <ScoreGauge score={analysis.readiness_score} size={96} />
            <div>
              <h2 className="text-base font-bold text-slate-900">Package Readiness Summary</h2>
              <p className="mt-1 text-xs text-slate-600">
                {analysis.documents.length} documents • {analysis.error_count} error(s) •{' '}
                {analysis.warning_count} warning(s) • {analysis.passed_count} passed checks
              </p>
              <p className="mt-1 text-xs text-slate-500">
                Unresolved issues remaining: <strong>{unresolved.length}</strong>
              </p>
            </div>
          </div>
          <div className="grid grid-cols-2 gap-3 text-center sm:w-64">
            <div className="rounded-xl border border-slate-200 bg-slate-50 p-3">
              <div className="text-lg font-bold text-slate-900">{activeCorrections.length}</div>
              <div className="text-[11px] text-slate-500">Approved Fixes</div>
            </div>
            <div className="rounded-xl border border-slate-200 bg-slate-50 p-3">
              <div className="text-lg font-bold text-slate-900">
                {analysis.checklist.filter((c) => c.is_completed).length}/{analysis.checklist.length}
              </div>
              <div className="text-[11px] text-slate-500">Checklist Done</div>
            </div>
          </div>
        </div>

        {/* Interactive Submission Checklist */}
        <div className="fg-card p-6">
          <h2 className="text-base font-semibold text-slate-900">Interactive Submission Checklist</h2>
          <p className="mt-1 text-xs text-slate-500">
            Tick each item as you verify your final upload package.
          </p>
          <div className="mt-4 space-y-2.5">
            {analysis.checklist.map((item) => (
              <label
                key={item.id}
                className="flex cursor-pointer items-start gap-3 rounded-xl border border-slate-200 bg-white p-3.5 transition hover:bg-slate-50"
              >
                <input
                  type="checkbox"
                  checked={item.is_completed}
                  onChange={(e) => handleToggleChecklist(item.id, e.target.checked)}
                  className="mt-0.5 rounded border-slate-300 text-blue-600"
                />
                <div className="flex-1">
                  <div className="flex flex-wrap items-center gap-2">
                    <span
                      className={`text-sm font-medium ${
                        item.is_completed ? 'text-slate-400 line-through' : 'text-slate-900'
                      }`}
                    >
                      {item.title}
                    </span>
                    <span className="rounded bg-slate-100 px-1.5 py-0.5 text-[10px] font-medium text-slate-600">
                      {item.is_required ? 'Required' : 'Optional'}
                    </span>
                  </div>
                  <p className="mt-0.5 text-xs text-slate-600">{item.description}</p>
                </div>
              </label>
            ))}
          </div>
        </div>

        {/* Unresolved & Approved Corrections */}
        <div className="grid gap-6 md:grid-cols-2">
          <div className="fg-card p-5">
            <div className="flex items-center gap-2 text-sm font-semibold text-slate-900">
              <AlertTriangle className="h-4 w-4 text-amber-600" />
              Unresolved Issues ({unresolved.length})
            </div>
            <div className="mt-3 space-y-2.5">
              {unresolved.length === 0 ? (
                <p className="text-xs text-emerald-700">All detected issues have been addressed.</p>
              ) : (
                unresolved.map((iss) => (
                  <div key={iss.id} className="rounded-lg border border-slate-200 p-3 text-xs">
                    <div className="flex items-center justify-between gap-2">
                      <span className="font-semibold text-slate-900">{iss.title}</span>
                      <SeverityBadge severity={iss.severity} />
                    </div>
                    <p className="mt-1 text-slate-600">{iss.suggested_correction}</p>
                  </div>
                ))
              )}
            </div>
          </div>

          <div className="fg-card p-5">
            <div className="flex items-center gap-2 text-sm font-semibold text-slate-900">
              <CheckCircle2 className="h-4 w-4 text-emerald-600" />
              User-Confirmed Corrections ({activeCorrections.length})
            </div>
            <div className="mt-3 space-y-2.5">
              {activeCorrections.length === 0 ? (
                <p className="text-xs text-slate-500">No user corrections recorded yet.</p>
              ) : (
                activeCorrections.map((c) => (
                  <div key={c.id} className="rounded-lg border border-slate-200 p-3 text-xs">
                    <div className="font-semibold text-slate-900">{c.field_name}</div>
                    <div className="mt-1 font-mono text-[11px] text-slate-600">
                      {c.original_value || '[empty]'} → <strong className="text-emerald-700">{c.new_value}</strong>
                    </div>
                  </div>
                ))
              )}
            </div>
          </div>
        </div>

        {/* Mandatory Disclaimer */}
        <div className="flex items-start gap-3 rounded-xl border border-slate-200 bg-slate-100/80 p-4 text-xs leading-relaxed text-slate-600">
          <ShieldAlert className="mt-0.5 h-4 w-4 shrink-0 text-slate-700" />
          <p>
            <strong className="text-slate-900">Disclaimer:</strong> FormGuard AI assists with pre-submission document
            review, formatting checks, and cross-document consistency analysis. It does not guarantee application
            acceptance, institutional approval, or compliance, and does not replace official instructions or legal
            advice.
          </p>
        </div>
      </div>
    </AppShell>
  );
}
