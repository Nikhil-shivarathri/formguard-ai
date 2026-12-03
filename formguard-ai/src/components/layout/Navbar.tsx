import { ShieldCheck, Upload } from 'lucide-react';
import { Link, useLocation } from 'react-router-dom';

export function Navbar({ analysisId }: { analysisId?: string }) {
  const location = useLocation();
  const isActive = (path: string) => location.pathname === path;

  return (
    <header className="sticky top-0 z-30 border-b border-slate-200 bg-white/95 backdrop-blur">
      <div className="mx-auto flex h-16 max-w-7xl items-center justify-between px-4 sm:px-6 lg:px-8">
        <div className="flex items-center gap-8">
          <Link to="/" className="flex items-center gap-2.5 text-slate-900">
            <div className="flex h-8 w-8 items-center justify-center rounded-lg bg-slate-900 text-white">
              <ShieldCheck className="h-4 w-4 text-blue-400" />
            </div>
            <span className="text-base font-semibold tracking-tight">FormGuard AI</span>
          </Link>

          <nav className="hidden items-center gap-1 md:flex">
            <Link
              to="/dashboard"
              className={`rounded-lg px-3 py-1.5 text-sm font-medium transition-colors ${
                isActive('/dashboard')
                  ? 'bg-slate-100 text-slate-900'
                  : 'text-slate-600 hover:bg-slate-50 hover:text-slate-900'
              }`}
            >
              Dashboard
            </Link>
            <Link
              to="/upload"
              className={`rounded-lg px-3 py-1.5 text-sm font-medium transition-colors ${
                isActive('/upload')
                  ? 'bg-slate-100 text-slate-900'
                  : 'text-slate-600 hover:bg-slate-50 hover:text-slate-900'
              }`}
            >
              Upload
            </Link>
            {analysisId && (
              <>
                <Link
                  to={`/analysis/${analysisId}/results`}
                  className={`rounded-lg px-3 py-1.5 text-sm font-medium transition-colors ${
                    location.pathname.includes('/results')
                      ? 'bg-blue-50 text-blue-700'
                      : 'text-slate-600 hover:bg-slate-50 hover:text-slate-900'
                  }`}
                >
                  Results
                </Link>
                <Link
                  to={`/analysis/${analysisId}/compare`}
                  className={`rounded-lg px-3 py-1.5 text-sm font-medium transition-colors ${
                    location.pathname.includes('/compare')
                      ? 'bg-blue-50 text-blue-700'
                      : 'text-slate-600 hover:bg-slate-50 hover:text-slate-900'
                  }`}
                >
                  Compare
                </Link>
                <Link
                  to={`/analysis/${analysisId}/workspace`}
                  className={`rounded-lg px-3 py-1.5 text-sm font-medium transition-colors ${
                    location.pathname.includes('/workspace')
                      ? 'bg-violet-50 text-violet-700'
                      : 'text-slate-600 hover:bg-slate-50 hover:text-slate-900'
                  }`}
                >
                  Workspace
                </Link>
                <Link
                  to={`/analysis/${analysisId}/report`}
                  className={`rounded-lg px-3 py-1.5 text-sm font-medium transition-colors ${
                    location.pathname.includes('/report')
                      ? 'bg-blue-50 text-blue-700'
                      : 'text-slate-600 hover:bg-slate-50 hover:text-slate-900'
                  }`}
                >
                  Report
                </Link>
              </>
            )}
          </nav>
        </div>

        <div className="flex items-center gap-3">
          <Link
            to="/upload"
            className="inline-flex items-center gap-2 rounded-lg bg-slate-900 px-3.5 py-2 text-sm font-medium text-white shadow-xs transition hover:bg-slate-800"
          >
            <Upload className="h-4 w-4" />
            <span>Start Analysing</span>
          </Link>
        </div>
      </div>
    </header>
  );
}
