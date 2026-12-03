import type {
  AnalysisCategory,
  AnalysisDetail,
  ChecklistItem,
  DashboardMetrics,
  HealthStatus,
  IssueItem,
  UploadResponse,
} from '../types/formguard';

const SESSION_KEY = 'formguard_session_id';
const API_BASE = (import.meta.env.VITE_API_BASE_URL || '').replace(/\/$/, '');

function apiUrl(path: string): string {
  return `${API_BASE}${path}`;
}

function getSessionId(): string {
  try {
    let sid = localStorage.getItem(SESSION_KEY);
    if (!sid) {
      sid = crypto.randomUUID ? crypto.randomUUID() : `sess-${Date.now()}`;
      localStorage.setItem(SESSION_KEY, sid);
    }
    return sid;
  } catch {
    return 'guest-session';
  }
}

async function request<T>(url: string, options: RequestInit = {}): Promise<T> {
  const headers = new Headers(options.headers || {});
  headers.set('X-Session-Id', getSessionId());
  if (!(options.body instanceof FormData) && !headers.has('Content-Type')) {
    headers.set('Content-Type', 'application/json');
  }

  const response = await fetch(apiUrl(url), { ...options, headers });
  if (!response.ok) {
    let detail = `Request failed (${response.status})`;
    try {
      const errBody = await response.json();
      if (typeof errBody?.detail === 'string') {
        detail = errBody.detail;
      }
    } catch {
      // ignore json parse failure
    }
    throw new Error(detail);
  }
  return (await response.json()) as T;
}

export const api = {
  health: () => request<HealthStatus>('/api/health'),

  uploadDocuments: async (files: File[]): Promise<UploadResponse> => {
    const formData = new FormData();
    files.forEach((f) => formData.append('files', f));
    const res = await request<UploadResponse>('/api/documents/upload', {
      method: 'POST',
      body: formData,
    });
    try {
      localStorage.setItem(SESSION_KEY, res.session_id);
    } catch {
      // ignore storage errors
    }
    return res;
  },

  startAnalysis: (payload: {
    document_ids: string[];
    category: AnalysisCategory;
    title?: string;
    ai_consent_granted: boolean;
    document_overrides?: Record<string, { document_type?: string; document_role?: string }>;
  }) =>
    request<AnalysisDetail>('/api/analysis/start', {
      method: 'POST',
      body: JSON.stringify(payload),
    }),

  getDashboardMetrics: (includeDemo = true) =>
    request<DashboardMetrics>(`/api/analyses?include_demo=${includeDemo}`),

  getAnalysis: (analysisId: string) =>
    request<AnalysisDetail>(`/api/analysis/${analysisId}`),

  getAnalysisIssues: (analysisId: string, params?: { severity?: string; review_status?: string }) => {
    const qs = new URLSearchParams();
    if (params?.severity) qs.set('severity', params.severity);
    if (params?.review_status) qs.set('review_status', params.review_status);
    const suffix = qs.toString() ? `?${qs.toString()}` : '';
    return request<IssueItem[]>(`/api/analysis/${analysisId}/issues${suffix}`);
  },

  reanalyze: (analysisId: string, payload?: { ai_consent_granted?: boolean; category?: AnalysisCategory }) =>
    request<AnalysisDetail>(`/api/analysis/${analysisId}/reanalyze`, {
      method: 'POST',
      body: JSON.stringify(payload || {}),
    }),

  acceptFix: (issueId: string, correctedValue?: string) =>
    request<IssueItem>(`/api/issues/${issueId}/accept-fix`, {
      method: 'POST',
      body: JSON.stringify({ corrected_value: correctedValue, confirmed: true }),
    }),

  resolveIssue: (issueId: string, correctedValue?: string) =>
    request<IssueItem>(`/api/issues/${issueId}/resolve`, {
      method: 'POST',
      body: JSON.stringify({ corrected_value: correctedValue, confirmed: true }),
    }),

  dismissIssue: (issueId: string) =>
    request<IssueItem>(`/api/issues/${issueId}/dismiss`, {
      method: 'POST',
      body: JSON.stringify({ confirmed: true }),
    }),

  undoIssue: (issueId: string) =>
    request<IssueItem>(`/api/issues/${issueId}/undo`, {
      method: 'POST',
    }),

  getChecklist: (analysisId: string) =>
    request<ChecklistItem[]>(`/api/analysis/${analysisId}/checklist`),

  toggleChecklistItem: (analysisId: string, itemId: string, isCompleted: boolean) =>
    request<ChecklistItem>(`/api/analysis/${analysisId}/checklist/${itemId}`, {
      method: 'PATCH',
      body: JSON.stringify({ is_completed: isCompleted }),
    }),

  getReportUrl: (analysisId: string) => apiUrl(`/api/analysis/${analysisId}/report`),

  loadDemoSample: () =>
    request<AnalysisDetail>('/api/demo/load', {
      method: 'POST',
    }),
};
