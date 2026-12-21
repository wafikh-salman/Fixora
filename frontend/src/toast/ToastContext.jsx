import { createContext, useCallback, useContext, useEffect, useMemo, useRef, useState } from 'react';
import { registerSessionExpirationHandler } from '../lib/apiClient.js';
import { takeToastHandoff } from './toastHandoff.js';

const ToastContext = createContext(null);
const TOAST_DURATION_MS = 5000;

export function ToastProvider({ children }) {
  const [toasts, setToasts] = useState([]);
  const nextId = useRef(1);

  const dismissToast = useCallback((id) => {
    setToasts((currentToasts) => currentToasts.filter((toast) => toast.id !== id));
  }, []);

  const showToast = useCallback((type, message) => {
    const id = nextId.current;
    nextId.current += 1;
    setToasts((currentToasts) => [...currentToasts, { id, type, message }]);
    window.setTimeout(() => dismissToast(id), TOAST_DURATION_MS);
    return id;
  }, [dismissToast]);

  useEffect(() => {
    const handoff = takeToastHandoff();
    if (handoff) showToast(handoff.type, handoff.message);
  }, [showToast]);

  useEffect(() => registerSessionExpirationHandler(() => {
    showToast('warning', 'Your session has expired. Please sign in again.');
  }), [showToast]);

  const value = useMemo(() => ({
    showSuccess: (message) => showToast('success', message),
    showError: (message) => showToast('error', message),
    showWarning: (message) => showToast('warning', message),
    showInfo: (message) => showToast('info', message),
  }), [showToast]);

  return (
    <ToastContext.Provider value={value}>
      {children}
      <ToastViewport toasts={toasts} onDismiss={dismissToast} />
    </ToastContext.Provider>
  );
}

export function useToast() {
  const context = useContext(ToastContext);
  if (!context) throw new Error('useToast must be used inside ToastProvider.');
  return context;
}

function ToastViewport({ toasts, onDismiss }) {
  return (
    <div className="toast-viewport" aria-label="Notifications">
      {toasts.map((toast) => (
        <article
          className={`toast toast--${toast.type}`}
          key={toast.id}
          aria-label={toast.message}
          role={toast.type === 'error' ? 'alert' : 'status'}
          aria-live={toast.type === 'error' ? 'assertive' : 'polite'}
        >
          <span className="toast__mark" aria-hidden="true">{toastIcon[toast.type]}</span>
          <p className="toast__message">{toast.message}</p>
          <button
            className="toast__dismiss"
            type="button"
            aria-label="Dismiss notification"
            onClick={() => onDismiss(toast.id)}
          >
            <span aria-hidden="true">×</span>
          </button>
        </article>
      ))}
    </div>
  );
}

const toastIcon = {
  success: '✓',
  error: '!',
  warning: '⚠',
  info: 'i',
};
