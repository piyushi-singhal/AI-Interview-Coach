import { QueryClient, QueryClientProvider } from '@tanstack/react-query';
import { render } from '@testing-library/react';
import type { ReactElement } from 'react';
import { MemoryRouter, Route, Routes } from 'react-router-dom';
import { vi } from 'vitest';

import { ToastProvider } from '../components/Toast';
import { AuthProvider } from '../services/auth';

export type Handler = (url: string, init: RequestInit) => Response | Promise<Response>;

export function json(body: unknown, status = 200, headers: Record<string, string> = {}): Response {
  return new Response(status === 204 ? null : JSON.stringify(body), {
    status,
    headers: { 'Content-Type': 'application/json', ...headers },
  });
}

export function mockFetch(routes: Record<string, Handler | unknown>) {
  const calls: { method: string; url: string; body: unknown }[] = [];
  const fn = vi.fn(async (input: RequestInfo | URL, init: RequestInit = {}) => {
    const url = String(input);
    const method = (init.method ?? 'GET').toUpperCase();
    calls.push({ method, url, body: init.body ? JSON.parse(String(init.body)) : undefined });
    const key = Object.keys(routes)
      .sort((a, b) => b.length - a.length)
      .find((k) => {
        const [m, path] = k.split(' ');
        return m === method && url.replace(/^\/api/, '').split('?')[0] === path;
      });
    if (!key)
      return json({ error: { code: 'not_found', message: `unmocked ${method} ${url}` } }, 404);
    const handler = routes[key];
    return typeof handler === 'function' ? (handler as Handler)(url, init) : json(handler);
  });
  vi.stubGlobal('fetch', fn);
  return calls;
}

export function renderAt(path: string, routes: { path: string; element: ReactElement }[]) {
  const qc = new QueryClient({
    defaultOptions: { queries: { retry: false }, mutations: { retry: false } },
  });
  return render(
    <QueryClientProvider client={qc}>
      <MemoryRouter initialEntries={[path]}>
        <AuthProvider>
          <ToastProvider>
            <Routes>
              {routes.map((r) => (
                <Route key={r.path} path={r.path} element={r.element} />
              ))}
            </Routes>
          </ToastProvider>
        </AuthProvider>
      </MemoryRouter>
    </QueryClientProvider>,
  );
}

export const USER = { id: 'u1', name: 'Ada Lovelace', email: 'ada@example.com', created_at: null };
export const CONFIG = {
  stt_server_enabled: false,
  tts_server_enabled: false,
  stt_model: null,
  max_audio_bytes: 10485760,
  max_answer_chars: 4000,
  max_jd_chars: 8000,
  llm_provider: 'fake',
  defaults: {
    num_questions: 8,
    max_follow_ups_per_question: 2,
    max_total_follow_ups: 5,
    evaluator_variant: 'few_shot',
  },
  disclaimer: 'This score is a practice signal produced by an AI system.',
};
