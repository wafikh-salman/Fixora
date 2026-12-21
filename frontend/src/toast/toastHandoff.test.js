import { afterEach, describe, expect, it } from 'vitest';
import { queueLoginSuccessToast, queueLogoutToast, saveToastHandoff, takeToastHandoff } from './toastHandoff.js';

describe('toast handoff', () => {
  afterEach(() => window.sessionStorage.clear());

  it('stores a short-lived message and removes it when read', () => {
    saveToastHandoff({ type: 'success', message: 'Welcome back!' });

    expect(takeToastHandoff()).toEqual({ type: 'success', message: 'Welcome back!' });
    expect(takeToastHandoff()).toBeNull();
  });

  it('ignores malformed and expired messages', () => {
    window.sessionStorage.setItem('fixora_toast_handoff', '{bad json');
    expect(takeToastHandoff()).toBeNull();

    window.sessionStorage.setItem('fixora_toast_handoff', JSON.stringify({
      type: 'success', message: 'Too old', expiresAt: Date.now() - 1,
    }));
    expect(takeToastHandoff()).toBeNull();
  });

  it('uses the approved login and logout messages for navigation handoffs', () => {
    queueLoginSuccessToast();
    expect(takeToastHandoff()).toEqual({ type: 'success', message: "Welcome back! You're successfully signed in." });

    queueLogoutToast(true);
    expect(takeToastHandoff()).toEqual({ type: 'success', message: "You've been logged out successfully." });

    queueLogoutToast(false);
    expect(takeToastHandoff()).toEqual({ type: 'info', message: "You've been signed out on this device." });
  });
});
