import { fireEvent, render, screen } from '@testing-library/react';
import { afterEach, describe, expect, it, vi } from 'vitest';
import App from './App.jsx';
import { ThemeProvider } from './theme/ThemeContext.jsx';
import { ToastProvider } from './toast/ToastContext.jsx';
import { saveVerificationContext } from './pages/verificationContext.js';

const authState = vi.hoisted(() => ({ current: null }));

vi.mock('./auth/CustomerAuthContext.jsx', () => ({
  useCustomerAuth: () => authState.current,
}));

function renderApp() {
  return render(<ThemeProvider><ToastProvider><App /></ToastProvider></ThemeProvider>);
}

describe('application authentication initialization UI', () => {
  afterEach(() => {
    window.localStorage.clear();
    window.sessionStorage.clear();
    window.history.replaceState({}, '', '/');
  });

  it('keeps the homepage and theme toggle visible while initialization is pending', () => {
    authState.current = {
      isInitializing: true,
      isAuthenticated: false,
      customer: { full_name: 'Private Customer Name' },
    };

    renderApp();

    expect(screen.getByRole('heading', { name: /expert home services/i })).toBeInTheDocument();
    expect(screen.getByRole('button', { name: 'Switch to dark mode' })).toBeInTheDocument();
    expect(screen.queryByText('Checking your session…')).not.toBeInTheDocument();
    expect(screen.queryByRole('link', { name: 'Login' })).not.toBeInTheDocument();
    expect(screen.queryByRole('link', { name: 'Get Started' })).not.toBeInTheDocument();
    expect(screen.queryByText('Private Customer Name')).not.toBeInTheDocument();
  });

  it('routes signup and email verification through the existing pathname switch', () => {
    authState.current = { isInitializing: false, isAuthenticated: false, customer: null, verifyRegistration: vi.fn() };
    window.history.replaceState({}, '', '/signup');
    const signup = renderApp();
    expect(screen.getByRole('heading', { name: 'Create your account' })).toBeInTheDocument();
    expect(screen.getByRole('link', { name: 'Sign in' })).toHaveAttribute('href', '/login');

    signup.unmount();
    window.history.replaceState({ signupContext: { email: 'asha@example.com', expiresAt: '2026-12-21T00:05:00Z' } }, '', '/verify-email');
    renderApp();
    expect(screen.getByRole('heading', { name: 'Verify your email' })).toBeInTheDocument();
    expect(screen.getByText('asha@example.com')).toBeInTheDocument();
    expect(screen.getByLabelText('Verification code')).toBeInTheDocument();
  });

  it('prefers the refreshed session verification deadline over stale history state', () => {
    authState.current = { isInitializing: false, isAuthenticated: false, customer: null, verifyRegistration: vi.fn() };
    const staleExpiry = new Date(Date.now() + 5 * 60 * 1000).toISOString();
    const refreshedExpiry = new Date(Date.now() + 95 * 1000).toISOString();
    saveVerificationContext({ email: 'asha@example.com', expiresAt: refreshedExpiry });
    window.history.replaceState({ signupContext: { email: 'asha@example.com', expiresAt: staleExpiry } }, '', '/verify-email');

    renderApp();

    expect(screen.getByText('Code expires in 1:35.')).toBeInTheDocument();
    const verifyButton = screen.getByRole('button', { name: 'Verify email' });
    const timer = screen.getByText('Code expires in 1:35.');
    expect(verifyButton.compareDocumentPosition(timer) & Node.DOCUMENT_POSITION_FOLLOWING).toBeTruthy();
  });

  it('shows the existing guest navbar actions after unauthenticated initialization', () => {
    authState.current = { isInitializing: false, isAuthenticated: false, customer: null };

    renderApp();

    expect(screen.getByRole('link', { name: 'Login' })).toHaveAttribute('href', '/login');
    expect(screen.getByRole('link', { name: 'Get Started' })).toHaveAttribute('href', '#booking');
    expect(screen.getByRole('button', { name: 'Switch to dark mode' })).toBeInTheDocument();
  });

  it('shows the authenticated navbar with dynamic customer details and no fake notification count', () => {
    authState.current = {
      isInitializing: false,
      isAuthenticated: true,
      customer: { full_name: 'Maya Sharma', email: 'maya@example.com', phone: '+91 98765 43210' },
      logout: vi.fn(),
    };

    renderApp();

    expect(screen.queryByRole('link', { name: 'Login' })).not.toBeInTheDocument();
    expect(screen.queryByRole('link', { name: 'Get Started' })).not.toBeInTheDocument();
    expect(screen.getByRole('button', { name: 'My Bookings, coming soon' })).toBeDisabled();
    expect(screen.getByRole('button', { name: 'Notifications' })).toBeInTheDocument();
    expect(screen.getByRole('button', { name: 'Switch to dark mode' })).toBeInTheDocument();
    expect(screen.getByRole('button', { name: 'Maya Sharma profile' })).toHaveTextContent('Maya Sharma');
    expect(screen.getByRole('button', { name: 'Maya Sharma profile' })).toHaveTextContent('MS');
    expect(screen.queryByText(/\d+ new notifications/i)).not.toBeInTheDocument();
  });

  it('opens the profile disclosure and shows available customer information', () => {
    authState.current = {
      isInitializing: false,
      isAuthenticated: true,
      customer: { full_name: 'Maya Sharma', email: 'maya@example.com', phone: '+91 98765 43210' },
      logout: vi.fn(),
    };

    renderApp();
    fireEvent.click(screen.getByRole('button', { name: 'Maya Sharma profile' }));

    expect(screen.getByRole('region', { name: 'Customer profile' })).toBeInTheDocument();
    expect(screen.getByText('maya@example.com')).toBeInTheDocument();
    expect(screen.getByText('+91 98765 43210')).toBeInTheDocument();
    expect(screen.getByRole('button', { name: 'Maya Sharma profile' })).toHaveAttribute('aria-expanded', 'true');
  });

  it('explains that notifications are future scope without showing unread data', () => {
    authState.current = {
      isInitializing: false,
      isAuthenticated: true,
      customer: { full_name: 'Maya Sharma', email: 'maya@example.com' },
      logout: vi.fn(),
    };

    renderApp();
    fireEvent.click(screen.getByRole('button', { name: 'Notifications' }));

    expect(screen.getByRole('status', { name: 'Customer notifications are not available yet.' })).toBeInTheDocument();
    expect(screen.queryByText(/unread|new notifications/i)).not.toBeInTheDocument();
  });

  it('closes the profile disclosure on outside pointer and Escape, returning focus on Escape', () => {
    authState.current = {
      isInitializing: false,
      isAuthenticated: true,
      customer: { full_name: 'Maya Sharma', email: 'maya@example.com' },
      logout: vi.fn(),
    };

    renderApp();
    const profileButton = screen.getByRole('button', { name: 'Maya Sharma profile' });
    fireEvent.click(profileButton);
    fireEvent.pointerDown(document.body);
    expect(screen.queryByRole('region', { name: 'Customer profile' })).not.toBeInTheDocument();

    fireEvent.click(profileButton);
    fireEvent.keyDown(document, { key: 'Escape' });
    expect(screen.queryByRole('region', { name: 'Customer profile' })).not.toBeInTheDocument();
    expect(profileButton).toHaveFocus();
  });

  it('calls the existing logout method from the disclosure', () => {
    const logout = vi.fn();
    authState.current = {
      isInitializing: false,
      isAuthenticated: true,
      customer: { full_name: 'Maya Sharma', email: 'maya@example.com' },
      logout,
    };

    renderApp();
    fireEvent.click(screen.getByRole('button', { name: 'Maya Sharma profile' }));
    fireEvent.click(screen.getByRole('button', { name: 'Log out' }));

    expect(logout).toHaveBeenCalledTimes(1);
  });

  it('keeps bookings and profile available in the expandable mobile navigation', () => {
    authState.current = {
      isInitializing: false,
      isAuthenticated: true,
      customer: { full_name: 'Maya Sharma', email: 'maya@example.com' },
      logout: vi.fn(),
    };

    renderApp();
    const mobileNavigationButton = screen.getByRole('button', { name: 'Open navigation' });
    fireEvent.click(mobileNavigationButton);

    expect(screen.getByRole('button', { name: 'Close navigation' })).toHaveAttribute('aria-expanded', 'true');
    expect(screen.getByRole('button', { name: 'My Bookings, coming soon' })).toBeDisabled();
    expect(screen.getByRole('button', { name: 'Maya Sharma profile' })).toBeInTheDocument();

    fireEvent.keyDown(document, { key: 'Escape' });
    expect(screen.getByRole('button', { name: 'Open navigation' })).toHaveAttribute('aria-expanded', 'false');
    expect(screen.getByRole('button', { name: 'Open navigation' })).toHaveFocus();
  });
});
