import { clearRefreshToken, getRefreshToken, saveRefreshToken } from './authStorage.js';

const API_BASE_URL = (import.meta.env.VITE_API_BASE_URL || 'http://127.0.0.1:8000/api/v1').replace(/\/$/, '');

let tokenHandlers = null;
let refreshPromise = null;
let sessionExpirationHandler = null;

export class ApiError extends Error {
  constructor(status, message, data = null) {
    super(message);
    this.name = 'ApiError';
    this.status = status;
    this.data = data;
  }
}

export function registerTokenHandlers(handlers) {
  const registration = { handlers };
  tokenHandlers = registration;

  // Strict Mode can replay effects. Only this exact registration may clean itself up.
  return () => {
    if (tokenHandlers === registration) {
      tokenHandlers = null;
    }
  };
}

export function registerSessionExpirationHandler(handler) {
  const registration = { handler };
  sessionExpirationHandler = registration;
  return () => {
    if (sessionExpirationHandler === registration) sessionExpirationHandler = null;
  };
}

async function readResponse(response) {
  let data = null;

  try {
    data = await response.json();
  } catch {
    data = null;
  }

  if (!response.ok) {
    const message = data?.message || 'The request could not be completed.';
    throw new ApiError(response.status, message, data);
  }

  return data;
}

async function sendRequest(path, options, accessToken) {
  const headers = new Headers(options.headers || {});
  headers.set('Content-Type', 'application/json');

  if (accessToken) {
    headers.set('Authorization', `Bearer ${accessToken}`);
  }

  const response = await fetch(`${API_BASE_URL}${path}`, {
    ...options,
    headers,
  });

  return readResponse(response);
}

async function refreshAccessToken() {
  const refreshToken = getRefreshToken();
  if (!refreshToken) {
    throw new ApiError(401, 'Your session has expired. Please sign in again.');
  }

  try {
    const response = await sendRequest('/accounts/token/refresh/', {
      method: 'POST',
      body: JSON.stringify({ refresh: refreshToken }),
    });

    const tokens = response?.data;
    if (!tokens?.access || !tokens?.refresh) {
      throw new ApiError(500, 'The session response was incomplete. Please sign in again.');
    }

    // Save both rotated credentials before any waiting request is released.
    saveRefreshToken(tokens.refresh);
    tokenHandlers?.handlers.setAccessToken(tokens.access);
    return tokens.access;
  } catch (error) {
    if (error instanceof ApiError && (error.status === 400 || error.status === 401)) {
      clearRefreshToken();
      tokenHandlers?.handlers.clearAuthentication();
    }
    throw error;
  }
}

function getSharedRefresh() {
  if (!refreshPromise) {
    refreshPromise = refreshAccessToken()
      .catch((error) => {
        sessionExpirationHandler?.handler();
        throw error;
      })
      .finally(() => { refreshPromise = null; });
  }

  return refreshPromise;
}

export async function apiRequest(path, options = {}) {
  const { protectedRequest = false, ...requestOptions } = options;
  const method = requestOptions.method || 'GET';
  const initialAccessToken = protectedRequest
    ? tokenHandlers?.handlers.getAccessToken() || null
    : null;

  try {
    return await sendRequest(path, { ...requestOptions, method }, initialAccessToken);
  } catch (error) {
    const canRefresh = protectedRequest
      && error instanceof ApiError
      && error.status === 401
      && Boolean(getRefreshToken());

    if (!canRefresh) {
      throw error;
    }

    const newAccessToken = await getSharedRefresh();
    return sendRequest(path, { ...requestOptions, method }, newAccessToken);
  }
}
