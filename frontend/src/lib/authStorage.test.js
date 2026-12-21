import { afterEach, describe, expect, it } from 'vitest';
import { clearRefreshToken, getRefreshToken, saveRefreshToken } from './authStorage.js';

describe('refresh token storage', () => {
  afterEach(() => window.sessionStorage.clear());

  it('stores, reads, replaces, and clears only the refresh token', () => {
    saveRefreshToken('first-refresh');
    expect(getRefreshToken()).toBe('first-refresh');

    saveRefreshToken('rotated-refresh');
    expect(getRefreshToken()).toBe('rotated-refresh');

    clearRefreshToken();
    expect(getRefreshToken()).toBeNull();
  });
});
