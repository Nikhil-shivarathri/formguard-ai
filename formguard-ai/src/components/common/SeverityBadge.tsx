import { AlertCircle, AlertTriangle, CheckCircle2, Info } from 'lucide-react';
import type { Severity } from '../../types/formguard';

export function SeverityBadge({ severity }: { severity: Severity | string }) {
  switch (severity) {
    case 'ERROR':
      return (
        <span className="inline-flex items-center gap-1.5 rounded-full border border-red-200 bg-red-50 px-2.5 py-0.5 text-xs font-semibold text-red-700">
          <AlertCircle className="h-3.5 w-3.5" />
          ERROR
        </span>
      );
    case 'WARNING':
      return (
        <span className="inline-flex items-center gap-1.5 rounded-full border border-amber-200 bg-amber-50 px-2.5 py-0.5 text-xs font-semibold text-amber-800">
          <AlertTriangle className="h-3.5 w-3.5" />
          WARNING
        </span>
      );
    case 'SUCCESS':
      return (
        <span className="inline-flex items-center gap-1.5 rounded-full border border-emerald-200 bg-emerald-50 px-2.5 py-0.5 text-xs font-semibold text-emerald-700">
          <CheckCircle2 className="h-3.5 w-3.5" />
          SUCCESS
        </span>
      );
    default:
      return (
        <span className="inline-flex items-center gap-1.5 rounded-full border border-blue-200 bg-blue-50 px-2.5 py-0.5 text-xs font-semibold text-blue-700">
          <Info className="h-3.5 w-3.5" />
          INFO
        </span>
      );
  }
}

export function ReviewStatusBadge({ status }: { status: string }) {
  const styles: Record<string, string> = {
    unresolved: 'border-slate-200 bg-slate-100 text-slate-700',
    resolved: 'border-emerald-200 bg-emerald-50 text-emerald-700',
    accepted_fix: 'border-violet-200 bg-violet-50 text-violet-700',
    dismissed: 'border-slate-200 bg-white text-slate-500 line-through',
  };
  const labelMap: Record<string, string> = {
    unresolved: 'Unresolved',
    resolved: 'Resolved',
    accepted_fix: 'Fix Accepted',
    dismissed: 'Dismissed',
  };
  return (
    <span
      className={`inline-flex items-center rounded-md border px-2 py-0.5 text-xs font-medium ${
        styles[status] || styles.unresolved
      }`}
    >
      {labelMap[status] || status}
    </span>
  );
}
