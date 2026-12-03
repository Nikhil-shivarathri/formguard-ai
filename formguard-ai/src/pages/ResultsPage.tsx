import { useCallback, useEffect, useMemo, useState } from 'react';
import {
  AlertCircle,
  AlertTriangle,
  ArrowRight,
  CheckCircle2,
  FileDown,
  GitCompare,
  Info,
  RefreshCw,
  SlidersHorizontal,
} from 'lucide-react';
import { Link, useNavigate, useParams } from 'react-router-dom';
import {
  Bar,
  BarChart,
  CartesianGrid,
  ResponsiveContainer,
  Tooltip,
  XAxis,
  YAxis,
} from 'recharts';
import { api } from '../api/client';
import { EmptyState } from '../components/common/EmptyState';
import { ScoreGauge } from '../components/common/ScoreGauge';
import { AppShell } from '../components/layout/AppShell';
import { IssueCard } from '../components/results/IssueCard';
import { useAppContext } from '../context/AppContext';
import type { AnalysisDetail } from '../types/formguard';

type FilterTab =
  | 'ALL'
  | 'ERROR'
  | 'WARNING'
  | 'INFO'
  | 'SUCCESS'
  | 'RESOLVED'
  | 'UNRESOLVED';

export function ResultsPage() {
  const { id } = useParams<{ id: string }>();
  const navigate = useNavigate();
  const { setActiveAnalysis, showToast } = useAppContext();

  const [analysis, setAnalysis] = useState<AnalysisDetail | null>(null);
  const [loading, setLoading] = useState(true);
  const [rerunning, setRerunning] = useState(false);
  const [filter, setFilter] = useState<FilterTab>('ALL');

  const load = useCallback(async () => {
    if (!id) return;
    setLoading(true);
    try {
      const data = await api.getAnalysis(id);
      setAnalysis(data);
      setActiveAnalysis(data);
    } catch (err) {
      showToast(err instanceof Error ? err.message : 'Failed to load analysis results', 'error');
    } finally {
      setLoading(false);
    }
  }, [id, setActiveAnalysis, showToast]);

  useEffect(() => {
    load();
  }, [load]);

  const handleAcceptFix = async (issueId: string, val?: string) => {
    await api.acceptFix(issueId, val);
    showToast('Suggested fix confirmed and applied', 'success');
    await load();
  };

  const handleResolve = async (issueId: string, val?: string) => {
    await api.resolveIssue(issueId, val);
    showToast('Issue marked as resolved', 'success');
    await load();
  };

  const handleDismiss = async (issueId: string) => {
    await api.dismissIssue(issueId);
    showToast('Issue dismissed', 'info');
    await load();
  };

  const handleUndo = async (issueId: string) => {
    await api.undoIssue(issueId);
    showToast('Reverted recent correction', 'info');
    await load();
  };

  const handleReanalyze = async () => {
    if (!id) return;
    setRerunning(true);
    try {
      await api.reanalyze(id);
      navigate(`/analysis/${id}/processing`);
    } catch (err) {
      showToast(err instanceof Error ? err.message : 'Re-analysis failed', 'error');
    } finally {
      setRerunning(false);
    }
  };

  const filteredIssues = useMemo(() => {
    const items = analysis?.issues || [];
    switch (filter) {
      case 'ERROR':
      case 'WARNING':
      case 'INFO':
      case 'SUCCESS':
        return items.filter((i) => i.severity === filter);
      case 'RESOLVED':
        return items.filter((i) => i.review_status !== 'unresolved' && i.severity !== 'SUCCESS');
      case 'UNRESOLVED':
        return items.filter((i) => i.review_status === 'unresolved' && i.severity !== 'SUCCESS');
      default:
        return items;
    }
  }, [analysis, filter]);

  const categoryChartData = useMemo(() => {
    const counts: Record<string, { category: string; errors: number; warnings: number; info: number }> = {};
    for (const iss of analysis?.issues || []) {
      if (iss.severity === 'SUCCESS') continue;
      if (!counts[iss.category]) {
        counts[iss.category] = { category: iss.category, errors: 0, warnings: 0, info: 0 };
      }
      if (iss.severity === 'ERROR') counts[iss.category].errors += 1;
      if (iss.severity === 'WARNING') counts[iss.category].warnings += 1;
      if (iss.severity === 'INFO') counts[iss.category].info += 1;
    }
    return Object.values(counts);
  }, [analysis]);

  if (loading) {
    return (
      <AppShell analysisId={id}>
        <div className="fg-card p-12 text-center text-sm text-slate-500">
          Loading analysis results…
        </div>
      </AppShell>
    );
  }

  if (!analysis) {
    return (
      <AppShell analysisId={id}>
        <EmptyState
          title="Analysis not found"
          description="This analysis session could not be located. Upload documents to start a new review."
          action={
            <Link to="/upload" className="rounded-lg bg-slate-900 px-4 py-2 text-sm text-white">
              Upload Documents
            </Link>
          }
        />
      </AppShell>
    );
  }

  return (
    <AppShell analysisId={analysis.id} isDemo={analysis.is_demo}>
      <div className="space-y-6">
        {/* Header */}
        <div className="flex flex-col gap-4 lg:flex-row lg:items-center lg:justify-between">
          <div>
            <div className="flex flex-wrap items-center gap-2">
              <h1 className="text-2xl font-bold tracking-tight text-slate-900">
                {analysis.title}
              </h1>
              <span className="rounded-md bg-slate-100 px-2.5 py-0.5 text-xs font-medium text-slate-700">
                {analysis.category}
              </span>
              <span className="rounded-md bg-blue-50 px-2.5 py-0.5 text-xs font-medium text-blue-700">
                {analysis.ai_used ? 'Deterministic + Gemini AI' : 'Local Deterministic Engine'}
              </span>
            </div>
            <p className="mt-1 text-xs text-slate-500">
              {analysis.documents.length} document(s) analysed • Original uploaded files are never modified; temporary
              files cleaned: {analysis.documents.every((d) => d.temp_cleaned) ? 'Yes' : 'Pending'}
            </p>
          </div>

          <div className="flex flex-wrap items-center gap-2.5">
            <button
              type="button"
              disabled={rerunning}
              onClick={handleReanalyze}
              className="inline-flex items-center gap-1.5 rounded-lg border border-slate-200 bg-white px-3.5 py-2 text-xs font-semibold text-slate-700 hover:bg-slate-50"
            >
              <RefreshCw className={`h-3.5 w-3.5 ${rerunning ? 'animate-spin' : ''}`} />
              Re-run Analysis
            </button>
            <Link
              to={`/analysis/${analysis.id}/workspace`}
              className="inline-flex items-center gap-1.5 rounded-lg bg-violet-600 px-3.5 py-2 text-xs font-semibold text-white hover:bg-violet-700"
            >
              <SlidersHorizontal className="h-3.5 w-3.5" />
              Correction Workspace
            </Link>
            <a
              href={api.getReportUrl(analysis.id)}
              className="inline-flex items-center gap-1.5 rounded-lg bg-slate-900 px-3.5 py-2 text-xs font-semibold text-white hover:bg-slate-800"
            >
              <FileDown className="h-3.5 w-3.5" />
              Download PDF Report
            </a>
          </div>
        </div>

        {/* Score + KPI Row */}
        <div className="grid gap-4 lg:grid-cols-5">
          <div className="fg-card flex items-center gap-4 p-5 lg:col-span-2">
            <ScoreGauge score={analysis.readiness_score} />
            <div>
              <div className="text-xs font-semibold uppercase tracking-wide text-slate-500">
                Submission Readiness
              </div>
              <div className="mt-1 text-base font-bold text-slate-900">
                {analysis.readiness_score >= 85
                  ? 'Strong Package Readiness'
                  : analysis.readiness_score >= 60
                  ? 'Needs Review Before Submit'
                  : 'Critical Issues Detected'}
              </div>
              <p className="mt-1 text-[11px] leading-snug text-slate-500">
                Calculated transparently in Python from unresolved findings. A high score assists review and does not
                guarantee acceptance.
              </p>
            </div>
          </div>

          <div className="grid grid-cols-2 gap-3 sm:grid-cols-4 lg:col-span-3">
            <div className="fg-card p-4">
              <div className="flex items-center justify-between text-xs font-medium text-red-700">
                <span>Errors</span>
                <AlertCircle className="h-4 w-4" />
              </div>
              <div className="mt-2 text-2xl font-bold text-slate-900">{analysis.error_count}</div>
              <div className="mt-0.5 text-[11px] text-slate-500">Critical fixes</div>
            </div>

            <div className="fg-card p-4">
              <div className="flex items-center justify-between text-xs font-medium text-amber-700">
                <span>Warnings</span>
                <AlertTriangle className="h-4 w-4" />
              </div>
              <div className="mt-2 text-2xl font-bold text-slate-900">{analysis.warning_count}</div>
              <div className="mt-0.5 text-[11px] text-slate-500">Verify values</div>
            </div>

            <div className="fg-card p-4">
              <div className="flex items-center justify-between text-xs font-medium text-blue-700">
                <span>Info</span>
                <Info className="h-4 w-4" />
              </div>
              <div className="mt-2 text-2xl font-bold text-slate-900">{analysis.info_count}</div>
              <div className="mt-0.5 text-[11px] text-slate-500">Suggestions</div>
            </div>

            <div className="fg-card p-4">
              <div className="flex items-center justify-between text-xs font-medium text-emerald-700">
                <span>Passed</span>
                <CheckCircle2 className="h-4 w-4" />
              </div>
              <div className="mt-2 text-2xl font-bold text-slate-900">{analysis.passed_count}</div>
              <div className="mt-0.5 text-[11px] text-slate-500">Checks passed</div>
            </div>
          </div>
        </div>

        {/* Analytics, Cross-Doc Summary & Recommended Actions */}
        <div className="grid gap-6 lg:grid-cols-3">
          <div className="fg-card p-5">
            <h2 className="text-sm font-semibold text-slate-900">Issues by Category</h2>
            {categoryChartData.length === 0 ? (
              <p className="mt-6 text-xs text-slate-500">No errors or warnings across categories.</p>
            ) : (
              <div className="mt-3 h-48 w-full">
                <ResponsiveContainer width="100%" height="100%">
                  <BarChart data={categoryChartData}>
                    <CartesianGrid strokeDasharray="3 3" stroke="#e2e8f0" />
                    <XAxis dataKey="category" tick={{ fontSize: 10, fill: '#64748b' }} />
                    <YAxis allowDecimals={false} tick={{ fontSize: 10, fill: '#64748b' }} />
                    <Tooltip />
                    <Bar dataKey="errors" name="Errors" stackId="a" fill="#dc2626" />
                    <Bar dataKey="warnings" name="Warnings" stackId="a" fill="#d97706" />
                    <Bar dataKey="info" name="Info" stackId="a" fill="#2563eb" />
                  </BarChart>
                </ResponsiveContainer>
              </div>
            )}
          </div>

          <div className="fg-card flex flex-col justify-between p-5">
            <div>
              <div className="flex items-center justify-between">
                <h2 className="text-sm font-semibold text-slate-900">Document Comparison Summary</h2>
                <GitCompare className="h-4 w-4 text-blue-600" />
              </div>
              <div className="mt-3 space-y-2">
                {analysis.comparison_summary.length === 0 ? (
                  <p className="text-xs text-slate-500">
                    Upload 2+ documents with shared entities to compare values side-by-side.
                  </p>
                ) : (
                  analysis.comparison_summary.slice(0, 4).map((grp) => (
                    <div
                      key={grp.entity_type}
                      className="flex items-center justify-between rounded-lg border border-slate-100 bg-slate-50 px-3 py-2 text-xs"
                    >
                      <span className="font-medium text-slate-800">{grp.label}</span>
                      <span
                        className={`rounded px-1.5 py-0.5 text-[10px] font-semibold ${
                          grp.status === 'MATCH'
                            ? 'bg-emerald-100 text-emerald-700'
                            : 'bg-amber-100 text-amber-800'
                        }`}
                      >
                        {grp.status}
                      </span>
                    </div>
                  ))
                )}
              </div>
            </div>
            <Link
              to={`/analysis/${analysis.id}/compare`}
              className="mt-4 inline-flex items-center gap-1 text-xs font-semibold text-blue-600 hover:text-blue-700"
            >
              Open Full Comparison View <ArrowRight className="h-3.5 w-3.5" />
            </Link>
          </div>

          <div className="fg-card p-5">
            <h2 className="text-sm font-semibold text-slate-900">Recommended Actions</h2>
            <ul className="mt-3 space-y-2.5 text-xs text-slate-700">
              {analysis.recommended_actions.map((act, idx) => (
                <li key={idx} className="flex items-start gap-2 rounded-lg bg-slate-50 p-2.5">
                  <span className="mt-0.5 flex h-4 w-4 shrink-0 items-center justify-center rounded-full bg-slate-900 text-[10px] font-bold text-white">
                    {idx + 1}
                  </span>
                  <span>{act}</span>
                </li>
              ))}
            </ul>
          </div>
        </div>

        {/* Filter Bar + Issues List */}
        <div className="space-y-4">
          <div className="flex flex-wrap items-center justify-between gap-3">
            <h2 className="text-base font-semibold text-slate-900">
              Findings & Validation Checks ({filteredIssues.length})
            </h2>
            <div className="flex flex-wrap gap-1.5">
              {(
                [
                  ['ALL', 'All Issues'],
                  ['ERROR', 'Errors'],
                  ['WARNING', 'Warnings'],
                  ['INFO', 'Information'],
                  ['SUCCESS', 'Passed'],
                  ['UNRESOLVED', 'Unresolved'],
                  ['RESOLVED', 'Resolved'],
                ] as Array<[FilterTab, string]>
              ).map(([key, label]) => (
                <button
                  key={key}
                  type="button"
                  onClick={() => setFilter(key)}
                  className={`rounded-lg px-3 py-1.5 text-xs font-medium transition ${
                    filter === key
                      ? 'bg-slate-900 text-white'
                      : 'border border-slate-200 bg-white text-slate-600 hover:bg-slate-50'
                  }`}
                >
                  {label}
                </button>
              ))}
            </div>
          </div>

          {filteredIssues.length === 0 ? (
            <EmptyState
              title="No issues match this filter"
              description="Try switching to 'All Issues' to inspect every validation check."
            />
          ) : (
            <div className="space-y-3">
              {filteredIssues.map((issue) => (
                <IssueCard
                  key={issue.id}
                  issue={issue}
                  onAcceptFix={handleAcceptFix}
                  onResolve={handleResolve}
                  onDismiss={handleDismiss}
                  onUndo={handleUndo}
                />
              ))}
            </div>
          )}
        </div>
      </div>
    </AppShell>
  );
}
