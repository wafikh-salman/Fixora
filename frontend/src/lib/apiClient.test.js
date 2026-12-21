import { afterEach, beforeEach, describe, expect, it, vi } from 'vitest';
import { apiRequest, registerSessionExpirationHandler, registerTokenHandlers } from './apiClient.js';
import { clearRefreshToken, saveRefreshToken } from './authStorage.js';

function jsonResponse(status, data) {
  return new Response(JSON.stringify(data), {
    status,
    headers: { 'Content-Type': 'application/json' },
  });
}

describe('apiRequest authentication handling', () => {
  let accessToken;
  let setAccessToken;
  let clearAuthentication;
  let unregister;

  beforeEach(() => {
    window.sessionStorage.clear();
    accessToken = 'old-access';
    setAccessToken = vi.fn((token) => { accessToken = token; });
    clearAuthentication = vi.fn(() => { accessToken = null; });
    unregister = registerTokenHandlers({
      getAccessToken: () => accessToken,
      setAccessToken,
      clearAuthentication,
    });
  });

  afterEach(() => {
    unregister?.();
    clearRefreshToken();
    vi.unstubAllGlobals();
  });

  it('sends a protected request with the Bearer access token', async () => {
    const fetchMock = vi.fn().mockResolvedValue(jsonResponse(200, { success: true }));
    vi.stubGlobal('fetch', fetchMock);

    await apiRequest('/accounts/profile/', { protectedRequest: true });

    expect(fetchMock.mock.calls[0][1].headers.get('Authorization')).toBe('Bearer old-access');
  });

  it('refreshes once, replaces both tokens, and retries a protected request', async () => {
    saveRefreshToken('old-refresh');
    const fetchMock = vi.fn()
      .mockResolvedValueOnce(jsonResponse(401, { message: 'Unauthorized' }))
      .mockResolvedValueOnce(jsonResponse(200, {
        success: true,
        data: { access: 'new-access', refresh: 'new-refresh' },
      }))
      .mockResolvedValueOnce(jsonResponse(200, { success: true, data: { id: 7 } }));
    vi.stubGlobal('fetch', fetchMock);

    const result = await apiRequest('/accounts/profile/', { protectedRequest: true });

    expect(result.data.id).toBe(7);
    expect(fetchMock).toHaveBeenCalledTimes(3);
    expect(JSON.parse(fetchMock.mock.calls[1][1].body)).toEqual({ refresh: 'old-refresh' });
    expect(fetchMock.mock.calls[2][1].headers.get('Authorization')).toBe('Bearer new-access');
    expect(accessToken).toBe('new-access');
    expect(window.sessionStorage.getItem('fixora_customer_refresh_token')).toBe('new-refresh');
  });

  it('shares a single refresh across simultaneous protected 401 responses', async () => {
    saveRefreshToken('old-refresh');
    const fetchMock = vi.fn((url, options) => {
      if (url.endsWith('/token/refresh/')) {
        return Promise.resolve(jsonResponse(200, {
          success: true,
          data: { access: 'new-access', refresh: 'new-refresh' },
        }));
      }
      if (options.headers.get('Authorization') === 'Bearer new-access') {
        return Promise.resolve(jsonResponse(200, { success: true }));
      }
      return Promise.resolve(jsonResponse(401, { message: 'Unauthorized' }));
    });
    vi.stubGlobal('fetch', fetchMock);

    await Promise.all([
      apiRequest('/accounts/one/', { protectedRequest: true }),
      apiRequest('/accounts/two/', { protectedRequest: true }),
    ]);

    expect(fetchMock.mock.calls.filter(([url]) => url.endsWith('/token/refresh/'))).toHaveLength(1);
    expect(fetchMock).toHaveBeenCalledTimes(5);
  });

  it.each([400, 401])('clears authentication once when a shared refresh fails with HTTP %i', async (refreshStatus) => {
    saveRefreshToken('bad-refresh');
    const fetchMock = vi.fn((url) => {
      if (url.endsWith('/token/refresh/')) {
        return Promise.resolve(jsonResponse(refreshStatus, { message: 'Invalid or expired refresh token.' }));
      }
      return Promise.resolve(jsonResponse(401, { message: 'Unauthorized' }));
    });
    vi.stubGlobal('fetch', fetchMock);

    const results = await Promise.allSettled([
      apiRequest('/accounts/one/', { protectedRequest: true }),
      apiRequest('/accounts/two/', { protectedRequest: true }),
    ]);

    expect(results.every((result) => result.status === 'rejected')).toBe(true);
    expect(clearAuthentication).toHaveBeenCalledTimes(1);
    expect(window.sessionStorage.getItem('fixora_customer_refresh_token')).toBeNull();
  });

  it('reports one session expiration when concurrent requests share a failed refresh', async () => {
    saveRefreshToken('bad-refresh');
    const reportExpiration = vi.fn();
    const unregisterExpiration = registerSessionExpirationHandler(reportExpiration);
    const fetchMock = vi.fn((url) => Promise.resolve(url.endsWith('/token/refresh/')
      ? jsonResponse(401, { message: 'Expired.' })
      : jsonResponse(401, { message: 'Unauthorized.' })));
    vi.stubGlobal('fetch', fetchMock);

    await Promise.allSettled([
      apiRequest('/accounts/one/', { protectedRequest: true }),
      apiRequest('/accounts/two/', { protectedRequest: true }),
    ]);

    expect(reportExpiration).toHaveBeenCalledTimes(1);
    expect(fetchMock.mock.calls.filter(([url]) => url.endsWith('/token/refresh/'))).toHaveLength(1);
    unregisterExpiration();
  });

  it('does not report session expiration when no refresh attempt occurs', async () => {
    const reportExpiration = vi.fn();
    const unregisterExpiration = registerSessionExpirationHandler(reportExpiration);
    const fetchMock = vi.fn().mockResolvedValue(jsonResponse(401, { message: 'Unauthorized.' }));
    vi.stubGlobal('fetch', fetchMock);

    await expect(apiRequest('/accounts/profile/', { protectedRequest: true })).rejects.toMatchObject({ status: 401 });

    expect(reportExpiration).not.toHaveBeenCalled();
    unregisterExpiration();
  });

  it('does not refresh public requests or retry a protected request twice', async () => {
    saveRefreshToken('old-refresh');
    const fetchMock = vi.fn().mockResolvedValue(jsonResponse(401, { message: 'Unauthorized' }));
    vi.stubGlobal('fetch', fetchMock);

    await expect(apiRequest('/accounts/login/', { method: 'POST' })).rejects.toMatchObject({ status: 401 });
    await expect(apiRequest('/accounts/profile/', { protectedRequest: true })).rejects.toMatchObject({ status: 401 });

    expect(fetchMock).toHaveBeenCalledTimes(3);
    expect(fetchMock.mock.calls.filter(([url]) => url.endsWith('/token/refresh/'))).toHaveLength(1);
  });

  it.each([400, 429])('does not refresh after HTTP %i', async (status) => {
    saveRefreshToken('old-refresh');
    const fetchMock = vi.fn().mockResolvedValue(jsonResponse(status, { message: 'Request failed.' }));
    vi.stubGlobal('fetch', fetchMock);

    await expect(apiRequest('/accounts/profile/', { protectedRequest: true })).rejects.toMatchObject({ status });
    expect(fetchMock).toHaveBeenCalledTimes(1);
  });

  it('does not refresh after a network failure', async () => {
    saveRefreshToken('old-refresh');
    const fetchMock = vi.fn().mockRejectedValue(new TypeError('Network unavailable'));
    vi.stubGlobal('fetch', fetchMock);

    await expect(apiRequest('/accounts/profile/', { protectedRequest: true })).rejects.toThrow('Network unavailable');
    expect(fetchMock).toHaveBeenCalledTimes(1);
  });

  it('does not let stale Strict Mode cleanup unregister a newer callback registration', async () => {
    const oldCleanup = registerTokenHandlers({ getAccessToken: () => 'stale' });
    const latest = registerTokenHandlers({ getAccessToken: () => 'latest' });
    oldCleanup();
    const fetchMock = vi.fn().mockResolvedValue(jsonResponse(200, { success: true }));
    vi.stubGlobal('fetch', fetchMock);

    await apiRequest('/accounts/profile/', { protectedRequest: true });

    expect(fetchMock.mock.calls[0][1].headers.get('Authorization')).toBe('Bearer latest');
    latest();
  });
});
