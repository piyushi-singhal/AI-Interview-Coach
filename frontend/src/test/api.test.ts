import { afterEach, describe, expect, it, vi } from 'vitest';

import { ApiError, api, parseError, setUnauthorizedHandler } from '../services/api';
import { json, mockFetch } from './utils';

afterEach(() => {
  vi.unstubAllGlobals();
  localStorage.clear();
});

describe('api client', () => {
  it('parses the error envelope including request id', async () => {
    const res = json(
      {
        error: {
          code: 'conflict_state',
          message: 'This turn is no longer open.',
          details: { open_turn_id: 't2' },
          request_id: 'req-1',
        },
      },
      409,
    );
    const err = await parseError(res);
    expect(err).toBeInstanceOf(ApiError);
    expect(err.code).toBe('conflict_state');
    expect(err.status).toBe(409);
    expect(err.details).toEqual({ open_turn_id: 't2' });
    expect(err.requestId).toBe('req-1');
  });

  it('falls back for non-JSON gateway errors', async () => {
    const err = await parseError(
      new Response('<html>bad gateway</html>', { status: 502, headers: { 'X-Request-ID': 'abc' } }),
    );
    expect(err.message).toMatch(/AI service/);
    expect(err.requestId).toBe('abc');
  });

  it('attaches the bearer token and calls the 401 handler', async () => {
    localStorage.setItem('aic.token', 'tok');
    const onUnauthorized = vi.fn();
    setUnauthorizedHandler(onUnauthorized);
    const fetchMock = vi.fn(async () =>
      json({ error: { code: 'unauthorized', message: 'nope', details: {}, request_id: 'r' } }, 401),
    );
    vi.stubGlobal('fetch', fetchMock);
    await expect(api.me()).rejects.toMatchObject({ status: 401, code: 'unauthorized' });
    const init = (fetchMock.mock.calls[0] as unknown as [string, RequestInit])[1];
    expect((init.headers as Record<string, string>).Authorization).toBe('Bearer tok');
    expect(onUnauthorized).toHaveBeenCalled();
    setUnauthorizedHandler(null);
  });

  it('maps network failures to a friendly error', async () => {
    vi.stubGlobal(
      'fetch',
      vi.fn(async () => Promise.reject(new TypeError('Failed to fetch'))),
    );
    await expect(api.publicConfig()).rejects.toMatchObject({ code: 'network_error', status: 0 });
  });

  it('serialises query parameters', async () => {
    const calls = mockFetch({ 'GET /sessions': { items: [], total: 0 } });
    await api.listSessions({ status: 'completed', limit: 5 });
    expect(calls[0]?.url).toBe('/api/sessions?status=completed&limit=5');
  });
});
