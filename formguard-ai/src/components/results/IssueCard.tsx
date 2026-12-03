import { useState } from 'react';
import {
  Check,
  ChevronDown,
  ChevronUp,
  Edit3,
  HelpCircle,
  Sparkles,
  Undo2,
  X,
} from 'lucide-react';
import type { IssueItem } from '../../types/formguard';
import { ReviewStatusBadge, SeverityBadge } from '../common/SeverityBadge';

interface IssueCardProps {
  issue: IssueItem;
  onAcceptFix: (issueId: string, correctedValue?: string) => Promise<void>;
  onResolve: (issueId: string, correctedValue?: string) => Promise<void>;
  onDismiss: (issueId: string) => Promise<void>;
  onUndo?: (issueId: string) => Promise<void>;
}

export function IssueCard({
  issue,
  onAcceptFix,
  onResolve,
  onDismiss,
  onUndo,
}: IssueCardProps) {
  const [expanded, setExpanded] = useState(issue.severity === 'ERROR' || issue.severity === 'WARNING');
  const [editing, setEditing] = useState(false);
  const [manualValue, setManualValue] = useState(
    issue.resolved_value ??
      (issue.suggested_correction !== 'needs_user_verification' ? issue.suggested_correction : '')
  );
  const [busy, setBusy] = useState(false);

  const canDirectAccept =
    Boolean(issue.suggested_correction) &&
    issue.suggested_correction !== 'needs_user_verification' &&
    !issue.needs_user_verification &&
    issue.severity !== 'SUCCESS';

  const runAction = async (fn: () => Promise<void>) => {
    setBusy(true);
    try {
      await fn();
      setEditing(false);
    } finally {
      setBusy(false);
    }
  };

  return (
    <div className="fg-card overflow-hidden transition-shadow hover:shadow-sm">
      <div className="flex flex-col gap-3 p-4 sm:flex-row sm:items-start sm:justify-between">
        <div className="space-y-1.5">
          <div className="flex flex-wrap items-center gap-2">
            <SeverityBadge severity={issue.severity} />
            <ReviewStatusBadge status={issue.review_status} />
            <span className="rounded-md bg-slate-100 px-2 py-0.5 text-xs font-medium text-slate-600">
              {issue.category}
            </span>
            {issue.source_engine === 'ai_gemini' && (
              <span className="inline-flex items-center gap-1 rounded-md bg-violet-50 px-2 py-0.5 text-xs font-medium text-violet-700">
                <Sparkles className="h-3 w-3" />
                Gemini AI
              </span>
            )}
            {issue.needs_user_verification && issue.severity !== 'SUCCESS' && (
              <span className="inline-flex items-center gap-1 rounded-md bg-amber-50 px-2 py-0.5 text-xs font-medium text-amber-800">
                <HelpCircle className="h-3 w-3" />
                Needs User Verification
              </span>
            )}
          </div>

          <h4 className="text-sm font-semibold text-slate-900">{issue.title}</h4>
          <p className="text-xs text-slate-500">
            Document: <span className="font-medium text-slate-700">{issue.document_name}</span>
            {issue.field_name && (
              <>
                {' '}• Field: <span className="font-medium text-slate-700">{issue.field_name}</span>
              </>
            )}
            {' '}• Confidence:{' '}
            <span className="font-medium text-slate-700">{Math.round(issue.confidence_score * 100)}%</span>
          </p>
        </div>

        <button
          type="button"
          onClick={() => setExpanded((prev) => !prev)}
          className="inline-flex items-center gap-1 self-start rounded-lg border border-slate-200 px-2.5 py-1.5 text-xs font-medium text-slate-600 hover:bg-slate-50"
        >
          {expanded ? (
            <>
              Hide Details <ChevronUp className="h-3.5 w-3.5" />
            </>
          ) : (
            <>
              Inspect <ChevronDown className="h-3.5 w-3.5" />
            </>
          )}
        </button>
      </div>

      {expanded && (
        <div className="space-y-3 border-t border-slate-100 bg-slate-50/60 px-4 py-3.5 text-sm">
          <div className="grid gap-3 sm:grid-cols-2">
            <div className="rounded-lg border border-slate-200 bg-white p-3">
              <div className="text-[11px] font-semibold uppercase tracking-wide text-slate-400">
                Detected Value
              </div>
              <div className="mt-1 font-mono text-xs text-slate-800">
                {issue.detected_value || '—'}
              </div>
            </div>
            <div className="rounded-lg border border-slate-200 bg-white p-3">
              <div className="text-[11px] font-semibold uppercase tracking-wide text-slate-400">
                {issue.resolved_value ? 'Approved Correction' : 'Expected / Suggested'}
              </div>
              <div className="mt-1 font-mono text-xs text-slate-800">
                {issue.resolved_value || issue.expected_value || issue.suggested_correction || '—'}
              </div>
            </div>
          </div>

          <div className="space-y-1.5">
            <p className="text-sm text-slate-800">
              <span className="font-semibold text-slate-900">Explanation: </span>
              {issue.explanation}
            </p>
            {issue.why_it_matters && (
              <p className="text-xs text-slate-600">
                <span className="font-semibold text-slate-700">Why it matters: </span>
                {issue.why_it_matters}
              </p>
            )}
            <p className="text-xs text-slate-600">
              <span className="font-semibold text-slate-700">Suggested correction: </span>
              {issue.suggested_correction === 'needs_user_verification'
                ? 'Insufficient evidence to auto-suggest — please verify manually.'
                : issue.suggested_correction}
            </p>
            {issue.evidence_reference && (
              <p className="rounded-md border border-slate-200 bg-white px-2.5 py-1.5 font-mono text-[11px] text-slate-600">
                Evidence: {issue.evidence_reference}
              </p>
            )}
          </div>

          {issue.severity !== 'SUCCESS' && (
            <div className="space-y-2 pt-1">
              {editing && (
                <div className="flex flex-col gap-2 rounded-lg border border-blue-200 bg-white p-3 sm:flex-row sm:items-center">
                  <input
                    type="text"
                    value={manualValue}
                    onChange={(e) => setManualValue(e.target.value)}
                    placeholder="Enter verified corrected value..."
                    className="flex-1 rounded-md border border-slate-300 px-3 py-1.5 text-sm text-slate-900 focus:border-blue-500 focus:outline-none"
                  />
                  <div className="flex items-center gap-2">
                    <button
                      type="button"
                      disabled={busy || !manualValue.trim()}
                      onClick={() => runAction(() => onResolve(issue.id, manualValue.trim()))}
                      className="rounded-md bg-blue-600 px-3 py-1.5 text-xs font-medium text-white hover:bg-blue-700 disabled:opacity-50"
                    >
                      Confirm & Save
                    </button>
                    <button
                      type="button"
                      onClick={() => setEditing(false)}
                      className="rounded-md border border-slate-200 px-2.5 py-1.5 text-xs font-medium text-slate-600 hover:bg-slate-50"
                    >
                      Cancel
                    </button>
                  </div>
                </div>
              )}

              <div className="flex flex-wrap items-center gap-2">
                {issue.review_status === 'unresolved' ? (
                  <>
                    {canDirectAccept && (
                      <button
                        type="button"
                        disabled={busy}
                        onClick={() => runAction(() => onAcceptFix(issue.id))}
                        className="inline-flex items-center gap-1.5 rounded-lg bg-slate-900 px-3 py-1.5 text-xs font-medium text-white hover:bg-slate-800 disabled:opacity-50"
                      >
                        <Check className="h-3.5 w-3.5" />
                        Accept Suggested Fix
                      </button>
                    )}
                    <button
                      type="button"
                      disabled={busy}
                      onClick={() => setEditing((v) => !v)}
                      className="inline-flex items-center gap-1.5 rounded-lg border border-slate-300 bg-white px-3 py-1.5 text-xs font-medium text-slate-700 hover:bg-slate-50 disabled:opacity-50"
                    >
                      <Edit3 className="h-3.5 w-3.5" />
                      Edit Manually
                    </button>
                    <button
                      type="button"
                      disabled={busy}
                      onClick={() => runAction(() => onResolve(issue.id))}
                      className="inline-flex items-center gap-1.5 rounded-lg border border-emerald-200 bg-emerald-50 px-3 py-1.5 text-xs font-medium text-emerald-700 hover:bg-emerald-100 disabled:opacity-50"
                    >
                      <Check className="h-3.5 w-3.5" />
                      Mark Resolved
                    </button>
                    <button
                      type="button"
                      disabled={busy}
                      onClick={() => runAction(() => onDismiss(issue.id))}
                      className="inline-flex items-center gap-1.5 rounded-lg border border-slate-200 bg-white px-3 py-1.5 text-xs font-medium text-slate-500 hover:bg-slate-100 disabled:opacity-50"
                    >
                      <X className="h-3.5 w-3.5" />
                      Reject / Dismiss
                    </button>
                  </>
                ) : (
                  onUndo && (
                    <button
                      type="button"
                      disabled={busy}
                      onClick={() => runAction(() => onUndo(issue.id))}
                      className="inline-flex items-center gap-1.5 rounded-lg border border-slate-200 bg-white px-3 py-1.5 text-xs font-medium text-slate-700 hover:bg-slate-50"
                    >
                      <Undo2 className="h-3.5 w-3.5" />
                      Undo Change
                    </button>
                  )
                )}
              </div>
            </div>
          )}
        </div>
      )}
    </div>
  );
}
