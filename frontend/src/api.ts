import type {
  AuthSession,
  DiagnosticsResponse,
  DuplicateLink,
  EngineConfig,
  HistoryEntry,
  InsightsOverview,
  RecordsResponse,
  SignalOverrides,
  TriageFilters,
  TriageResult,
} from './types';

const API_BASE = import.meta.env.VITE_API_BASE || '/api';

export class ApiError extends Error {
  status: number;
  constructor(status: number, message: string) {
    super(message);
    this.status = status;
  }
}

async function request<T>(path: string, token: string, init: RequestInit = {}): Promise<T> {
  const headers = new Headers(init.headers);
  if (token) {
    headers.set('Authorization', `Bearer ${token}`);
  }
  if (init.body && !headers.has('Content-Type')) {
    headers.set('Content-Type', 'application/json');
  }
  const response = await fetch(`${API_BASE}${path}`, {
    ...init,
    headers,
  });
  if (!response.ok) {
    let detail = `HTTP ${response.status}`;
    try {
      const payload = await response.json();
      if (typeof payload?.detail === 'string') {
        detail = payload.detail;
      } else if (Array.isArray(payload?.detail)) {
        detail = payload.detail.map((d: { msg?: string }) => d.msg || JSON.stringify(d)).join('; ');
      }
    } catch {
      // ignore json parse errors
    }
    throw new ApiError(response.status, detail);
  }
  return (await response.json()) as T;
}

export const api = {
  health: () => request<{ status: string }>('/health', ''),
  authMe: (token: string) => request<AuthSession>('/auth/me', token),
  config: (token: string) => request<EngineConfig>('/config', token),
  triage: (
    token: string,
    payload: {
      problem_description: string;
      version?: string | null;
      component?: string | null;
      signal_overrides?: SignalOverrides | null;
      filters?: TriageFilters;
      ai_search?: boolean;
    }
  ) =>
    request<TriageResult>('/triage', token, {
      method: 'POST',
      body: JSON.stringify(payload),
    }),
  history: (token: string) => request<HistoryEntry[]>('/history', token),
  records: (token: string) => request<RecordsResponse>('/records', token),
  getRecord: (token: string, source: 'cases' | 'bugs' | 'playbooks', recordId: string) =>
    request<{ source: string; record: Record<string, unknown> }>(
      `/records/${source}/${encodeURIComponent(recordId)}`,
      token
    ),
  upsertRecords: (token: string, source: 'cases' | 'bugs' | 'playbooks', records: Array<Record<string, unknown>>) =>
    request<{ upserted: number }>(`/records/${source}`, token, {
      method: 'PUT',
      body: JSON.stringify(records),
    }),
  feedback: (
    token: string,
    payload: {
      query: string;
      verdict: 'helpful' | 'not_helpful' | 'knowledge_gap' | 'confirmed_fix';
      record_id?: string | null;
      version?: string | null;
      component?: string | null;
      signal_overrides?: SignalOverrides | null;
      resolution_note?: string;
      applied_steps?: string[];
    }
  ) =>
    request<{ saved: boolean }>('/feedback', token, {
      method: 'POST',
      body: JSON.stringify(payload),
    }),
  insightsOverview: (token: string) => request<InsightsOverview>('/insights/overview', token),
  duplicateLinks: (token: string) => request<DuplicateLink[]>('/duplicate-links', token),
  linkDuplicates: (token: string, payload: { case_id: string; peer_id: string; note: string }) =>
    request<{ saved: boolean }>('/duplicate-links', token, {
      method: 'POST',
      body: JSON.stringify(payload),
    }),
  diagnostics: (token: string) => request<DiagnosticsResponse>('/diagnostics', token),
  train: (token: string) => request<DiagnosticsResponse['model']>('/train', token, { method: 'POST' }),
};
