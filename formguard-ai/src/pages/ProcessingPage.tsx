import { useEffect, useState } from 'react';
import {
  AlertCircle,
  CheckCircle2,
  Clock,
  Loader2,
  SkipForward,
} from 'lucide-react';
import { Link, useNavigate, useParams } from 'react-router-dom';
import { api } from '../api/client';
import { AppShell } from '../components/layout/AppShell';
import { useAppContext } from '../context/AppContext';
import type { AnalysisDetail } from '../types/formguard';

export function ProcessingPage() {
  const { id } = useParams<{ id: string }>();
  const navigate = useNavigate();
  const { setActiveAnalysis } = useAppContext();
  const [analysis, setAnalysis] = useState<AnalysisDetail | null>(null);
  const [error, setError] = useState<string | null>(null);

  useEffect(() => {
    if (!id) return;
    let cancelled = false;
    let timerId: number | undefined;

    const poll = async () => {
      try {
        const data = await api.getAnalysis(id);
        if (cancelled) return;
        setAnalysis(data);
        setActiveAnalysis(data);

        if (data.status === 'completed') {
          timerId = window.setTimeout(() => {
            if (!cancelled) navigate(`/analysis/${id}/results`, { replace: true });
          }, 500);
          return;
        }
        if (data.status === 'failed') {
          setError(data.error_message || 'Analysis failed.');
          return;
        }
        timerId = window.setTimeout(poll, 750);
      } catch (err) {
        if (!cancelled) {
          setError(err instanceof Error ? err.message : 'Unable to fetch pipeline status');
        }
      }
    };

    poll();
    return () => {
      cancelled = true;
      if (timerId) window.clearTimeout(timerId);
    };
  }, [id, navigate, setActiveAnalysis]);

  const stages = analysis?.stages || [];
  const completedCount = stages.filter((s) => s.status === 'completed' || s.status === 'skipped').length;
  const pct = stages.length ? Math.round((completedCount / stages.length) * 100) : 12;

  return (
    <AppShell analysisId={id}>
      <div className="mx-auto max-w-2xl space-y-6 py-4">
        <div className="fg-card p-6 sm:p-8">
          <div className="flex items-center justify-between">
            <div>
              <span className="inline-flex items-center gap-1.5 rounded-full bg-blue-50 px-2.5 py-0.5 text-xs font-semibold text-blue-700">
                {analysis?.status === 'completed' ? 'Completed' : 'Live Backend Pipeline'}
              </span>
              <h1 className="mt-2 text-xl font-bold text-slate-900">
                {analysis?.title || 'Analysing Application Package'}
              </h1>
              <p className="mt-1 text-sm text-slate-600">
                {analysis?.current_stage_label || 'Initializing document pipeline…'}
              </p>
            </div>
            <div className="text-right">
              <div className="text-2xl font-bold text-slate-900">{pct}%</div>
              <div className="text-xs text-slate-500">Progress</div>
            </div>
          </div>

          <div className="mt-5 h-2 w-full overflow-hidden rounded-full bg-slate-100">
            <div
              className="h-full rounded-full bg-blue-600 transition-all duration-300"
              style={{ width: `${pct}%` }}
            />
          </div>

          {error && (
            <div className="mt-5 rounded-xl border border-red-200 bg-red-50 p-4 text-sm text-red-700">
              <p className="font-semibold">Pipeline Error</p>
              <p className="mt-1">{error}</p>
              <Link
                to="/upload"
                className="mt-3 inline-block rounded-lg bg-red-600 px-3 py-1.5 text-xs font-medium text-white"
              >
                Return to Upload
              </Link>
            </div>
          )}

          <div className="mt-6 space-y-3">
            {stages.map((st) => {
              const icon =
                st.status === 'completed' ? (
                  <CheckCircle2 className="h-4.5 w-4.5 text-emerald-600" />
                ) : st.status === 'in_progress' ? (
                  <Loader2 className="h-4.5 w-4.5 animate-spin text-blue-600" />
                ) : st.status === 'skipped' ? (
                  <SkipForward className="h-4.5 w-4.5 text-slate-400" />
                ) : st.status === 'failed' ? (
                  <AlertCircle className="h-4.5 w-4.5 text-red-600" />
                ) : (
                  <Clock className="h-4.5 w-4.5 text-slate-300" />
                );

              return (
                <div
                  key={st.stage}
                  className={`flex items-start gap-3 rounded-xl border px-4 py-3 ${
                    st.status === 'in_progress'
                      ? 'border-blue-200 bg-blue-50/50'
                      : 'border-slate-200 bg-white'
                  }`}
                >
                  <div className="mt-0.5">{icon}</div>
                  <div className="flex-1">
                    <div className="flex items-center justify-between gap-2">
                      <span className="text-sm font-medium text-slate-900">
                        {st.stage}. {st.label}
                      </span>
                      <span className="text-[11px] font-medium uppercase text-slate-400">
                        {st.status.replace('_', ' ')}
                      </span>
                    </div>
                    {st.detail && <p className="mt-0.5 text-xs text-slate-500">{st.detail}</p>}
                  </div>
                </div>
              );
            })}
          </div>
        </div>
      </div>
    </AppShell>
  );
}
