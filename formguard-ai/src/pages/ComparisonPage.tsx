import { useEffect, useState } from 'react';
import { AlertTriangle, CheckCircle2, FileText, GitCompare } from 'lucide-react';
import { Link, useParams } from 'react-router-dom';
import { api } from '../api/client';
import { EmptyState } from '../components/common/EmptyState';
import { AppShell } from '../components/layout/AppShell';
import { useAppContext } from '../context/AppContext';
import type { AnalysisDetail } from '../types/formguard';

export function ComparisonPage() {
  const { id } = useParams<{ id: string }>();
  const { setActiveAnalysis } = useAppContext();
  const [analysis, setAnalysis] = useState<AnalysisDetail | null>(null);
  const [loading, setLoading] = useState(true);

  useEffect(() => {
    if (!id) return;
    api
      .getAnalysis(id)
      .then((data) => {
        setAnalysis(data);
        setActiveAnalysis(data);
      })
      .finally(() => setLoading(false));
  }, [id, setActiveAnalysis]);

  return (
    <AppShell analysisId={id} isDemo={analysis?.is_demo}>
      <div className="space-y-6">
        <div className="flex flex-col gap-3 sm:flex-row sm:items-center sm:justify-between">
          <div>
            <h1 className="text-2xl font-bold tracking-tight text-slate-900">
              Cross-Document Comparison
            </h1>
            <p className="mt-1 text-sm text-slate-600">
              Side-by-side comparison of names, birth dates, GPA, IDs, addresses, and employment/financial values with
              case & whitespace normalization.
            </p>
          </div>
          {id && (
            <Link
              to={`/analysis/${id}/workspace`}
              className="inline-flex items-center gap-1.5 rounded-lg bg-slate-900 px-4 py-2 text-xs font-semibold text-white hover:bg-slate-800"
            >
              Resolve in Workspace
            </Link>
          )}
        </div>

        {loading ? (
          <div className="fg-card p-10 text-center text-sm text-slate-500">
            Loading comparison matrix…
          </div>
        ) : !analysis || analysis.comparison_summary.length === 0 ? (
          <EmptyState
            title="No cross-document entities to compare yet"
            description="Upload at least two documents containing overlapping applicant details (such as a form and a transcript or ID) to compare values side-by-side."
            action={
              <Link to="/upload" className="rounded-lg bg-slate-900 px-4 py-2 text-sm text-white">
                Upload More Documents
              </Link>
            }
          />
        ) : (
          <div className="space-y-4">
            {analysis.comparison_summary.map((group) => {
              const isMatch = group.status === 'MATCH';
              return (
                <div key={group.entity_type} className="fg-card overflow-hidden">
                  <div className="flex flex-col gap-2 border-b border-slate-200 bg-slate-50/70 px-5 py-3.5 sm:flex-row sm:items-center sm:justify-between">
                    <div className="flex items-center gap-2.5">
                      <GitCompare className="h-4 w-4 text-blue-600" />
                      <h2 className="text-sm font-semibold text-slate-900">{group.label}</h2>
                    </div>
                    <span
                      className={`inline-flex items-center gap-1.5 self-start rounded-full border px-2.5 py-0.5 text-xs font-semibold ${
                        isMatch
                          ? 'border-emerald-200 bg-emerald-50 text-emerald-700'
                          : 'border-amber-200 bg-amber-50 text-amber-800'
                      }`}
                    >
                      {isMatch ? (
                        <CheckCircle2 className="h-3.5 w-3.5" />
                      ) : (
                        <AlertTriangle className="h-3.5 w-3.5" />
                      )}
                      {isMatch ? 'MATCH (Normalized)' : `${group.status}: Mismatch Detected`}
                    </span>
                  </div>

                  <div className="p-5 space-y-4">
                    <p className="text-sm text-slate-700">{group.summary}</p>
                    <div className="grid gap-4 md:grid-cols-2">
                      {group.values.map((ev, idx) => (
                        <div
                          key={`${ev.document_name}-${idx}`}
                          className="rounded-xl border border-slate-200 bg-white p-4"
                        >
                          <div className="flex items-center justify-between text-xs text-slate-500">
                            <span className="inline-flex items-center gap-1.5 font-semibold text-slate-800">
                              <FileText className="h-3.5 w-3.5 text-blue-600" />
                              {ev.document_name}
                            </span>
                            <span>Page {ev.page_number}</span>
                          </div>
                          <div className="mt-2 text-xs text-slate-500">
                            Field: <span className="font-medium text-slate-700">{ev.field_label}</span>
                          </div>
                          <div className="mt-2 rounded-lg bg-slate-50 px-3 py-2 font-mono text-sm font-semibold text-slate-900">
                            {ev.value}
                          </div>
                          {ev.excerpt && (
                            <p className="mt-2 font-mono text-[11px] text-slate-500">
                              Evidence: {ev.excerpt}
                            </p>
                          )}
                        </div>
                      ))}
                    </div>
                  </div>
                </div>
              );
            })}
          </div>
        )}
      </div>
    </AppShell>
  );
}
