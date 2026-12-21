import { fireEvent, render, screen, waitFor } from '@testing-library/react';
import { afterEach, describe, expect, it, vi } from 'vitest';
import { ApiError } from '../lib/apiClient.js';
import VerifyEmailPage from './VerifyEmailPage.jsx';

const mocks = vi.hoisted(() => ({ verifyRegistration: vi.fn(), resendOtp: vi.fn(), showError: vi.fn(), showSuccess: vi.fn(), showWarning: vi.fn(), showInfo: vi.fn() }));
vi.mock('../auth/CustomerAuthContext.jsx', () => ({ useCustomerAuth: () => ({ verifyRegistration: mocks.verifyRegistration }) }));
vi.mock('../services/customerAuthApi.js', () => ({ resendCustomerRegistrationOtp: mocks.resendOtp }));
vi.mock('../toast/ToastContext.jsx', () => ({ useToast: () => ({ showError: mocks.showError, showSuccess: mocks.showSuccess, showWarning: mocks.showWarning, showInfo: mocks.showInfo }) }));

describe('email OTP verification page', () => {
  afterEach(() => {
    mocks.verifyRegistration.mockReset();
    mocks.resendOtp.mockReset();
    mocks.showError.mockReset();
    mocks.showSuccess.mockReset();
    mocks.showWarning.mockReset();
    mocks.showInfo.mockReset();
    window.sessionStorage.clear();
    window.history.replaceState({}, '', '/');
  });

  it('maps backend OTP failures inline without also showing a toast', async () => {
    mocks.verifyRegistration.mockRejectedValue(new ApiError(400, 'Invalid OTP. Please try again.', { message: 'Invalid OTP. Please try again.' }));
    render(<VerifyEmailPage signupContext={{ email: 'asha@example.com', expiresAt: '2026-12-21T00:05:00Z' }} />);
    fireEvent.paste(screen.getByLabelText('Verification code digit 1'), { clipboardData: { getData: () => '123456' } });
    fireEvent.submit(screen.getByLabelText('Verification code digit 1').closest('form'));

    expect(await screen.findByText('Invalid OTP. Please try again.')).toBeInTheDocument();
    expect(mocks.showError).not.toHaveBeenCalled();
  });

  it('calls context verification and navigates home only after success', async () => {
    mocks.verifyRegistration.mockResolvedValue({ id: 3, full_name: 'Asha Kumar' });
    render(<VerifyEmailPage signupContext={{ email: 'asha@example.com', expiresAt: '2026-12-21T00:05:00Z' }} />);
    fireEvent.paste(screen.getByLabelText('Verification code digit 1'), { clipboardData: { getData: () => '123456' } });
    fireEvent.submit(screen.getByLabelText('Verification code digit 1').closest('form'));

    await waitFor(() => expect(window.location.pathname).toBe('/'));
    expect(mocks.verifyRegistration).toHaveBeenCalledWith('asha@example.com', '123456');
    expect(mocks.showSuccess).toHaveBeenCalledWith('Your email is verified and your account is ready.');
  });

  it('stores only the non-sensitive verification context so a page refresh restores its original deadlines', () => {
    const expiry = new Date(Date.now() + 5 * 60 * 1000).toISOString();
    render(<VerifyEmailPage signupContext={{ email: 'asha@example.com', expiresAt: expiry }} />);
    const saved = JSON.parse(window.sessionStorage.getItem('fixora_signup_verification'));
    expect(saved.email).toBe('asha@example.com');
    expect(saved.expiresAt).toBe(expiry);
    expect(saved.resendAvailableAt).toBe(new Date(Date.parse(expiry) - 240 * 1000).toISOString());
    expect(saved).not.toHaveProperty('otp');
    expect(saved).not.toHaveProperty('password');
  });

  it('resends only through the existing endpoint and uses backend expiry and cooldown timestamps', async () => {
    const expiry = new Date(Date.now() + 5 * 60 * 1000).toISOString();
    const nextExpiry = new Date(Date.now() + 5 * 60 * 1000).toISOString();
    const availableAt = new Date(Date.now() + 60 * 1000).toISOString();
    mocks.resendOtp.mockResolvedValue({ data: { email: 'asha@example.com', expires_at: nextExpiry, resend_available_at: availableAt } });
    render(<VerifyEmailPage signupContext={{ email: 'asha@example.com', expiresAt: expiry, resendAvailableAt: new Date(Date.now() - 1000).toISOString() }} />);
    fireEvent.click(screen.getByRole('button', { name: 'Resend code' }));
    await waitFor(() => expect(mocks.resendOtp).toHaveBeenCalledWith('asha@example.com'));
    expect(JSON.parse(window.sessionStorage.getItem('fixora_signup_verification')).resendAvailableAt).toBe(availableAt);
    expect(screen.getByRole('button', { name: /Resend code in/ })).toBeDisabled();
  });

  it('shows expired state and respects the backend cooldown before enabling resend', () => {
    const expiredAt = new Date(Date.now() - 1000).toISOString();
    const availableAt = new Date(Date.now() + 30 * 1000).toISOString();
    render(<VerifyEmailPage signupContext={{ email: 'asha@example.com', expiresAt: expiredAt, resendAvailableAt: availableAt }} />);
    expect(screen.getByText('This verification code has expired.')).toBeInTheDocument();
    expect(screen.getByRole('button', { name: 'Verify email' })).toBeDisabled();
    expect(screen.getByRole('button', { name: /Resend code in/ })).toBeDisabled();
  });

  it('handles the backend generic resend response without losing the saved verification timing', async () => {
    const expiry = new Date(Date.now() + 4 * 60 * 1000).toISOString();
    const resendAvailableAt = new Date(Date.now() - 1000).toISOString();
    mocks.resendOtp.mockResolvedValue({ data: { expires_at: null, resend_available_at: null, can_resend: false } });
    render(<VerifyEmailPage signupContext={{ email: 'asha@example.com', expiresAt: expiry, resendAvailableAt }} />);
    fireEvent.click(screen.getByRole('button', { name: 'Resend code' }));
    await waitFor(() => expect(mocks.showInfo).toHaveBeenCalled());
    expect(JSON.parse(window.sessionStorage.getItem('fixora_signup_verification')).expiresAt).toBe(expiry);
  });
});
