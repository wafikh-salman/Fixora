const TOAST_HANDOFF_KEY = 'fixora_toast_handoff';
const HANDOFF_LIFETIME_MS = 10_000;

export function saveToastHandoff(toast) {
  const handoff = {
    type: toast.type,
    message: toast.message,
    expiresAt: Date.now() + HANDOFF_LIFETIME_MS,
  };

  window.sessionStorage.setItem(TOAST_HANDOFF_KEY, JSON.stringify(handoff));
}

export function takeToastHandoff() {
  const savedHandoff = window.sessionStorage.getItem(TOAST_HANDOFF_KEY);
  window.sessionStorage.removeItem(TOAST_HANDOFF_KEY);

  if (!savedHandoff) return null;

  try {
    const handoff = JSON.parse(savedHandoff);
    const validTypes = ['success', 'error', 'warning', 'info'];
    if (!validTypes.includes(handoff.type) || typeof handoff.message !== 'string') return null;
    if (typeof handoff.expiresAt !== 'number' || handoff.expiresAt < Date.now()) return null;
    return { type: handoff.type, message: handoff.message };
  } catch {
    return null;
  }
}

export function queueLoginSuccessToast() {
  saveToastHandoff({ type: 'success', message: "Welcome back! You're successfully signed in." });
}

export function queueLogoutToast(backendLogoutSucceeded) {
  if (backendLogoutSucceeded) {
    saveToastHandoff({ type: 'success', message: "You've been logged out successfully." });
  } else {
    saveToastHandoff({ type: 'info', message: "You've been signed out on this device." });
  }
}
