const REFRESH_TOKEN_KEY = 'fixora_customer_refresh_token';

export function getRefreshToken() {
  return window.sessionStorage.getItem(REFRESH_TOKEN_KEY);
}

export function saveRefreshToken(refreshToken) {
  window.sessionStorage.setItem(REFRESH_TOKEN_KEY, refreshToken);
}

export function clearRefreshToken() {
  window.sessionStorage.removeItem(REFRESH_TOKEN_KEY);
}
