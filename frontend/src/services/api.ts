// Typed API client: the only place that calls fetch (Spec §16.1, §16.5).
import type {
  CandidateProfile,
  CandidateProfileOut,
  Analytics,
  BlueprintSummary,
  EvaluationRun,
  PromptInfo,
  PublicConfig,
  Report,
  RoleProfile,
  Session,
  SessionCreate,
  SessionStatus,
  TokenOut,
  TranscribeResult,
  TurnOut,
  TurnResponse,
  TurnSubmit,
  User,
} from '../types';

export const API_BASE = (
  (import.meta.env.VITE_API_BASE_URL as string | undefined) || '/api'
).replace(/\/+$/, '');
export const TOKEN_KEY = 'aic.token';

export class ApiError extends Error {
  constructor(
    public status: number,
    public code: string,
    message: string,
    public details: unknown = {},
    public requestId: string | null = null,
  ) {
    super(message);
    this.name = 'ApiError';
  }
}

type UnauthorizedListener = () => void;
let onUnauthorized: UnauthorizedListener | null = null;
export function setUnauthorizedHandler(fn: UnauthorizedListener | null): void {
  onUnauthorized = fn;
}

export function getToken(): string | null {
  try {
    return localStorage.getItem(TOKEN_KEY);
  } catch {
    return null;
  }
}

export async function parseError(res: Response): Promise<ApiError> {
  const requestId = res.headers.get('X-Request-ID');
  try {
    const body = (await res.json()) as {
      error?: { code?: string; message?: string; details?: unknown; request_id?: string };
    };
    if (body?.error) {
      return new ApiError(
        res.status,
        body.error.code ?? 'http_error',
        body.error.message ?? res.statusText,
        body.error.details ?? {},
        body.error.request_id ?? requestId,
      );
    }
  } catch {
    // non-JSON error body (e.g. proxy timeout page)
  }
  const fallback =
    res.status === 502 || res.status === 504
      ? "Couldn't reach the AI service. Please retry."
      : res.statusText || 'Request failed';
  return new ApiError(res.status, 'http_error', fallback, {}, requestId);
}

export async function request<T>(
  method: string,
  path: string,
  body?: unknown,
  init: { form?: FormData; raw?: boolean } = {},
): Promise<T> {
  const headers: Record<string, string> = {};
  const token = getToken();
  if (token) headers.Authorization = `Bearer ${token}`;
  let payload: BodyInit | undefined;
  if (init.form) payload = init.form;
  else if (body !== undefined) {
    headers['Content-Type'] = 'application/json';
    payload = JSON.stringify(body);
  }
  let res: Response;
  try {
    res = await fetch(`${API_BASE}${path}`, { method, headers, body: payload });
  } catch {
    throw new ApiError(0, 'network_error', 'Network error. Check your connection and retry.');
  }
  if (!res.ok) {
    const err = await parseError(res);
    if (res.status === 401 && onUnauthorized) onUnauthorized();
    throw err;
  }
  if (init.raw) return (await res.blob()) as T;
  if (res.status === 204) return undefined as T;
  return (await res.json()) as T;
}

const q = (params: Record<string, string | number | undefined | null>) => {
  const s = new URLSearchParams();
  for (const [k, v] of Object.entries(params))
    if (v !== undefined && v !== null && v !== '') s.set(k, String(v));
  const str = s.toString();
  return str ? `?${str}` : '';
};

export const api = {
  register: (name: string, email: string, password: string) =>
    request<TokenOut>('POST', '/auth/register', { name, email, password }),
  login: (email: string, password: string) =>
    request<TokenOut>('POST', '/auth/login', { email, password }),
  me: () => request<User>('GET', '/auth/me'),
  deleteAccount: () => request<void>('DELETE', '/auth/me'),

  createSession: (body: SessionCreate) => request<Session>('POST', '/sessions', body),
  listSessions: (params: { status?: SessionStatus; limit?: number; offset?: number } = {}) =>
    request<{ items: Session[]; total: number }>('GET', `/sessions${q(params)}`),
  getSession: (id: string) => request<Session>('GET', `/sessions/${id}`),
  deleteSession: (id: string) => request<void>('DELETE', `/sessions/${id}`),
  setStatus: (id: string, status: 'completed' | 'abandoned') =>
    request<Session>('PATCH', `/sessions/${id}/status`, { status }),

  analyzeRole: (id: string, jd_text?: string | null) =>
    request<RoleProfile>('POST', `/sessions/${id}/analyze-role`, jd_text ? { jd_text } : {}),
  blueprint: (id: string) => request<BlueprintSummary>('POST', `/sessions/${id}/blueprint`, {}),
  start: (id: string) => request<TurnResponse['next']>('POST', `/sessions/${id}/start`),

  submitTurn: (id: string, body: TurnSubmit) =>
    request<TurnResponse>('POST', `/sessions/${id}/turns`, body),
  turns: (id: string) => request<{ items: TurnOut[] }>('GET', `/sessions/${id}/turns`),

  createReport: (id: string, regenerate = false) =>
    request<Report>(
      'POST',
      `/sessions/${id}/report${q({ regenerate: regenerate ? 'true' : undefined })}`,
    ),
  getReport: (id: string) => request<Report>('GET', `/sessions/${id}/report`),
  previousReport: (id: string) =>
    request<{
      previous: {
        session_id: string;
        overall_score: number;
        category_scores: Report['category_scores'];
        created_at: string;
      } | null;
    }>('GET', `/sessions/${id}/report/previous`),
  analytics: (params: { role?: string; from?: string; to?: string } = {}) =>
    request<Analytics>('GET', `/analytics/sessions${q(params)}`),

  transcribe: (id: string, audio: Blob, durationMs: number, language?: string) => {
    const form = new FormData();
    const ext = audio.type.includes('ogg') ? 'ogg' : audio.type.includes('mp4') ? 'mp4' : 'webm';
    form.append('audio', audio, `answer.${ext}`);
    form.append('duration_ms', String(Math.round(durationMs)));
    if (language) form.append('language', language);
    return request<TranscribeResult>('POST', `/sessions/${id}/voice/transcribe`, undefined, {
      form,
    });
  },

  uploadResume: (resume: File | string, label?: string) => {
    if (typeof resume === 'string')
      return request<CandidateProfileOut>('POST', '/profiles', { text: resume, label });
    const form = new FormData();
    form.append('file', resume, resume.name);
    if (label) form.append('label', label);
    return request<CandidateProfileOut>('POST', '/profiles', undefined, { form });
  },
  listProfiles: () => request<{ items: CandidateProfileOut[] }>('GET', '/profiles'),
  updateProfile: (id: string, profile: CandidateProfile) =>
    request<CandidateProfileOut>('PUT', `/profiles/${id}`, { profile }),

  publicConfig: () => request<PublicConfig>('GET', '/config/public'),
  prompts: () => request<{ items: PromptInfo[] }>('GET', '/prompts'),
  evaluationRuns: (limit = 20) =>
    request<{ items: EvaluationRun[] }>('GET', `/evaluation-runs${q({ limit })}`),
};
