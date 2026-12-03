import { useCallback, useEffect, useState } from 'react';
import {
  Activity,
  AlertTriangle,
  ArrowRight,
  CheckCircle2,
  FileText,
  FlaskConical,
  Gauge,
  Plus,
} from 'lucide-react';
import { Link, useNavigate } from 'react-router-dom';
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
import { AppShell } from '../components/layout/AppShell';
import { useAppContext } from '../context/AppContext';
import type { DashboardMetrics } from '../types/formguard';

export function DashboardPage() {
  const navigate = useNavigate();
  const { setActiveAnalysis, showToast } = useAppContext();
  const [metrics, setMetrics] = useState<DashboardMetrics | null>(null);
  const [loading, setLoading] = useState(true);
  const [demoModeOnly, setDemoModeOnly] = useState(false);
  const [loadingDemo, setLoadingDemo] = useState(false);

  const fetchMetrics = useCallback(async () => {
    setLoading(true);
    try {
      const data = await api.getDashboardMetrics(true);
      setMetrics(data);
    } catch (err) {
      showToast(err instanceof Error ? err.message : 'Failed to load dashboard', 'error');
    } finally {
      setLoading(false);
    }
  }, [showToast]);

  useEffect(() => {
    fetchMetrics();
  }, [fetchMetrics]);

  const handleLoadDemo = async () => {
    setLoadingDemo(true);
    try {
      const demo = await api.loadDemoSample();
      setActiveAnalysis(demo);
      showToast('Demo scholarship package analysed via backend pipeline', 'success');
      navigate(`/analysis/${demo.id}/results`);
    } catch (err) {
      showToast(err instanceof Error ? err.message : 'Could not load demo sample', 'error');
    } finally {
      setLoadingDemo(false);
    }
  };

  const visibleAnalyses = (metrics?.recent_analyses || []).filter((a) =>
    demoModeOnly ? a.is_demo : true
  );

  const chartData = visibleAnalyses
    .slice(0, 8)
    .reverse()
    .map((a) => ({
      name: a.title.length > 18 ? `${a.title.slice(0, 16)}…` : a.title,
      readiness: a.readiness_score,
      issues: a.error_count + a.warning_count,
    }));

  return (
    <AppShell>
      <div className="space-y-6">
        <div className="flex flex-col gap-4 sm:flex-row sm:items-center sm:justify-between">
          <div>
            <h1 className="text-2xl font-bold tracking-tight text-slate-900">
              Review Dashboard
            </h1>
            <p className="mt-1 text-sm text-slate-600">
              Monitor analysed application packages, detected issues, and submission readiness.
            </p>
          </div>
          <div className="flex flex-wrap items-center gap-2.5">
            <button
              type="button"
              onClick={handleLoadDemo}
              disabled={loadingDemo}
              className="inline-flex items-center gap-2 rounded-lg border border-violet-200 bg-violet-50 px-3.5 py-2 text-sm font-medium text-violet-800 hover:bg-violet-100 disabled:opacity-60"
            >
              <FlaskConical className="h-4 w-4" />
              {loadingDemo ? 'Running Demo Pipeline…' : 'Try Demo Mode Sample'}
            </button>
            <Link
              to="/upload"
              className="inline-flex items-center gap-2 rounded-lg bg-slate-900 px-4 py-2 text-sm font-medium text-white hover:bg-slate-800"
            >
              <Plus className="h-4 w-4" />
              Quick Upload
            </Link>
          </div>
        </div>

        {/* Demo Mode Explanation Banner */}
        <div className="flex flex-col justify-between gap-3 rounded-xl border border-slate-200 bg-white px-4 py-3 sm:flex-row sm:items-center">
          <div className="flex items-center gap-2.5 text-xs text-slate-600">
            <span className="rounded-md bg-violet-100 px-2 py-0.5 font-semibold text-violet-800">
              Demo Mode Transparency
            </span>
            <span>
              Sample packages are clearly badged as <strong className="text-slate-800">Demo</strong> and processed
              through the real backend engine.
            </span>
          </div>
          <label className="inline-flex cursor-pointer items-center gap-2 text-xs font-medium text-slate-700">
            <input
              type="checkbox"
              checked={demoModeOnly}
              onChange={(e) => setDemoModeOnly(e.target.checked)}
              className="rounded border-slate-300 text-blue-600"
            />
            Show Demo entries only
          </label>
        </div>

        {/* KPI Cards */}
        <div className="grid gap-4 sm:grid-cols-2 lg:grid-cols-4">
          <div className="fg-card p-5">
            <div className="flex items-center justify-between text-xs font-medium text-slate-500">
              <span>Documents Analysed</span>
              <FileText className="h-4 w-4 text-blue-600" />
            </div>
            <div className="mt-2 text-3xl font-bold text-slate-900">
              {loading ? '—' : metrics?.total_documents_analysed ?? 0}
            </div>
            <p className="mt-1 text-xs text-slate-500">
              Across {metrics?.total_analyses ?? 0} package(s)
            </p>
          </div>

          <div className="fg-card p-5">
            <div className="flex items-center justify-between text-xs font-medium text-slate-500">
              <span>Issues Detected</span>
              <AlertTriangle className="h-4 w-4 text-amber-600" />
            </div>
            <div className="mt-2 text-3xl font-bold text-slate-900">
              {loading ? '—' : metrics?.issues_detected ?? 0}
            </div>
            <p className="mt-1 text-xs text-slate-500">Errors & warnings flagged</p>
          </div>

          <div className="fg-card p-5">
            <div className="flex items-center justify-between text-xs font-medium text-slate-500">
              <span>Issues Resolved</span>
              <CheckCircle2 className="h-4 w-4 text-emerald-600" />
            </div>
            <div className="mt-2 text-3xl font-bold text-slate-900">
              {loading ? '—' : metrics?.issues_resolved ?? 0}
            </div>
            <p className="mt-1 text-xs text-slate-500">User-confirmed corrections</p>
          </div>

          <div className="fg-card p-5">
            <div className="flex items-center justify-between text-xs font-medium text-slate-500">
              <span>Avg. Readiness Score</span>
              <Gauge className="h-4 w-4 text-violet-600" />
            </div>
            <div className="mt-2 text-3xl font-bold text-slate-900">
              {loading ? '—' : `${metrics?.average_readiness_score ?? 0}%`}
            </div>
            <p className="mt-1 text-xs text-slate-500">Deterministic scoring scale</p>
          </div>
        </div>

        {loading ? (
          <div className="fg-card p-10 text-center text-sm text-slate-500">
            Loading analysis history…
          </div>
        ) : visibleAnalyses.length === 0 ? (
          <EmptyState
            title="No analysed packages yet"
            description="Upload your forms and supporting documents, or launch the Demo Mode sample scholarship package to inspect how FormGuard AI works."
            action={
              <div className="flex flex-wrap justify-center gap-3">
                <Link
                  to="/upload"
                  className="rounded-lg bg-slate-900 px-4 py-2 text-sm font-medium text-white hover:bg-slate-800"
                >
                  Upload Documents
                </Link>
                <button
                  type="button"
                  onClick={handleLoadDemo}
                  className="rounded-lg border border-violet-200 bg-violet-50 px-4 py-2 text-sm font-medium text-violet-800 hover:bg-violet-100"
                >
                  Load Demo Package
                </button>
              </div>
            }
          />
        ) : (
          <div className="grid gap-6 lg:grid-cols-3">
            {/* History + Chart */}
            <div className="space-y-6 lg:col-span-2">
              <div className="fg-card p-5">
                <h2 className="text-sm font-semibold text-slate-900">
                  Readiness Score by Analysis Package
                </h2>
                <div className="mt-4 h-56 w-full">
                  <ResponsiveContainer width="100%" height="100%">
                    <BarChart data={chartData}>
                      <CartesianGrid strokeDasharray="3 3" stroke="#e2e8f0" />
                      <XAxis dataKey="name" tick={{ fontSize: 11, fill: '#64748b' }} />
                      <YAxis domain={[0, 100]} tick={{ fontSize: 11, fill: '#64748b' }} />
                      <Tooltip />
                      <Bar dataKey="readiness" name="Readiness Score" fill="#2563eb" radius={[6, 6, 0, 0]} />
                    </BarChart>
                  </ResponsiveContainer>
                </div>
              </div>

              <div className="fg-card overflow-hidden">
                <div className="border-b border-slate-200 px-5 py-3.5">
                  <h2 className="text-sm font-semibold text-slate-900">Recent Analysis History</h2>
                </div>
                <div className="divide-y divide-slate-100">
                  {visibleAnalyses.map((item) => (
                    <div
                      key={item.id}
                      className="flex flex-col justify-between gap-3 px-5 py-4 hover:bg-slate-50/70 sm:flex-row sm:items-center"
                    >
                      <div>
                        <div className="flex flex-wrap items-center gap-2">
                          <span className="text-sm font-semibold text-slate-900">{item.title}</span>
                          {item.is_demo && (
                            <span className="rounded bg-violet-100 px-1.5 py-0.5 text-[10px] font-semibold uppercase text-violet-800">
                              Demo Mode
                            </span>
                          )}
                          <span className="rounded bg-slate-100 px-2 py-0.5 text-xs text-slate-600">
                            {item.category}
                          </span>
                        </div>
                        <p className="mt-1 text-xs text-slate-500">
                          {item.document_count} doc(s) • {item.error_count} error(s) • {item.warning_count} warning(s) •{' '}
                          {item.resolved_count} resolved
                        </p>
                      </div>
                      <div className="flex items-center gap-3">
                        <div className="text-right">
                          <div className="text-sm font-bold text-slate-900">{item.readiness_score}/100</div>
                          <div className="text-[11px] uppercase text-slate-400">{item.status}</div>
                        </div>
                        <Link
                          to={
                            item.status === 'processing'
                              ? `/analysis/${item.id}/processing`
                              : `/analysis/${item.id}/results`
                          }
                          className="inline-flex items-center gap-1 rounded-lg border border-slate-200 bg-white px-3 py-1.5 text-xs font-medium text-slate-700 hover:bg-slate-100"
                        >
                          Open <ArrowRight className="h-3.5 w-3.5" />
                        </Link>
                      </div>
                    </div>
                  ))}
                </div>
              </div>
            </div>

            {/* Recent Activity */}
            <div className="fg-card h-fit p-5">
              <div className="flex items-center gap-2 text-sm font-semibold text-slate-900">
                <Activity className="h-4 w-4 text-blue-600" />
                Recent Activity
              </div>
              <div className="mt-4 space-y-4">
                {(metrics?.recent_activity || []).map((act) => (
                  <div key={act.analysis_id} className="border-l-2 border-slate-200 pl-3">
                    <div className="flex items-center gap-2 text-xs font-semibold text-slate-800">
                      <span>{act.title}</span>
                      {act.is_demo && (
                        <span className="rounded bg-violet-50 px-1.5 py-0.5 text-[10px] text-violet-700">
                          Demo
                        </span>
                      )}
                    </div>
                    <p className="mt-0.5 text-xs text-slate-600">{act.summary}</p>
                    <p className="mt-0.5 text-[11px] text-slate-400">
                      {new Date(act.timestamp).toLocaleString()}
                    </p>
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
