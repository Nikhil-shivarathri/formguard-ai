import type { ReactNode } from 'react';
import {
  CheckSquare,
  FileCheck2,
  GitCompare,
  LayoutDashboard,
  SlidersHorizontal,
  Upload,
} from 'lucide-react';
import { Link, useLocation, useParams } from 'react-router-dom';
import { useAppContext } from '../../context/AppContext';
import { Navbar } from './Navbar';

export function AppShell({
  children,
  analysisId: propAnalysisId,
  isDemo,
}: {
  children: ReactNode;
  analysisId?: string;
  isDemo?: boolean;
}) {
  const { id } = useParams();
  const location = useLocation();
  const { activeAnalysis, toast, clearToast } = useAppContext();
  const effectiveId = propAnalysisId || id || activeAnalysis?.id;

  const subNav = effectiveId
    ? [
        { label: 'Results', to: `/analysis/${effectiveId}/results`, icon: FileCheck2 },
        { label: 'Compare Docs', to: `/analysis/${effectiveId}/compare`, icon: GitCompare },
        { label: 'Workspace', to: `/analysis/${effectiveId}/workspace`, icon: SlidersHorizontal },
        { label: 'Final Report', to: `/analysis/${effectiveId}/report`, icon: CheckSquare },
      ]
    : [];

  return (
    <div className="min-h-screen bg-slate-50 text-slate-900">
      <Navbar analysisId={effectiveId} />

      {(isDemo || activeAnalysis?.is_demo) && effectiveId && location.pathname.includes('/analysis/') && (
        <div className="border-b border-violet-200 bg-violet-50/80 px-4 py-2 text-center text-xs font-medium text-violet-900">
          Demo Mode — Viewing sample scholarship application package analysed through the real validation pipeline.
        </div>
      )}

      {subNav.length > 0 && location.pathname.includes('/analysis/') && (
        <div className="border-b border-slate-200 bg-white">
          <div className="mx-auto flex max-w-7xl items-center justify-between overflow-x-auto px-4 sm:px-6 lg:px-8">
            <div className="flex items-center gap-1 py-2">
              <Link
                to="/dashboard"
                className="mr-2 inline-flex items-center gap-1.5 rounded-md px-2.5 py-1.5 text-xs font-medium text-slate-500 hover:bg-slate-100 hover:text-slate-900"
              >
                <LayoutDashboard className="h-3.5 w-3.5" />
                Dashboard
              </Link>
              <span className="text-slate-300">/</span>
              {subNav.map((item) => {
                const Icon = item.icon;
                const active = location.pathname === item.to;
                return (
                  <Link
                    key={item.to}
                    to={item.to}
                    className={`inline-flex items-center gap-1.5 rounded-lg px-3 py-1.5 text-xs font-medium whitespace-nowrap transition ${
                      active
                        ? 'bg-slate-900 text-white'
                        : 'text-slate-600 hover:bg-slate-100 hover:text-slate-900'
                    }`}
                  >
                    <Icon className="h-3.5 w-3.5" />
                    {item.label}
                  </Link>
                );
              })}
            </div>
            <Link
              to="/upload"
              className="hidden items-center gap-1 text-xs font-medium text-blue-600 hover:text-blue-700 sm:inline-flex"
            >
              <Upload className="h-3.5 w-3.5" />
              New Package
            </Link>
          </div>
        </div>
      )}

      {toast && (
        <div className="fixed right-5 bottom-5 z-50 flex items-center gap-3 rounded-xl border border-slate-200 bg-white px-4 py-3 text-sm font-medium text-slate-800 shadow-lg">
          <span
            className={`h-2 w-2 rounded-full ${
              toast.type === 'error'
                ? 'bg-red-500'
                : toast.type === 'success'
                ? 'bg-emerald-500'
                : 'bg-blue-600'
            }`}
          />
          <span>{toast.message}</span>
          <button
            type="button"
            onClick={clearToast}
            className="ml-2 text-xs text-slate-400 hover:text-slate-700"
          >
            Dismiss
          </button>
        </div>
      )}

      <main className="mx-auto max-w-7xl px-4 py-8 sm:px-6 lg:px-8">{children}</main>
    </div>
  );
}
