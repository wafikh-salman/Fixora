import { fireEvent, render, screen, waitFor } from '@testing-library/react';
import { afterEach, describe, expect, it, vi } from 'vitest';
import { ApiError } from '../lib/apiClient.js';
import SignUpPage from './SignUpPage.jsx';

const mocks = vi.hoisted(() => ({ registerCustomer: vi.fn(), showError: vi.fn() }));

vi.mock('../services/customerAuthApi.js', () => ({ registerCustomer: mocks.registerCustomer }));
vi.mock('../toast/ToastContext.jsx', () => ({ useToast: () => ({ showError: mocks.showError }) }));

describe('customer signup page', () => {
  afterEach(() => {
    mocks.registerCustomer.mockReset();
    mocks.showError.mockReset();
    window.sessionStorage.clear();
    window.history.replaceState({}, '', '/');
  });

  async function fillValidForm() {
    const values = {
      'Full name': 'Asha Kumar', 'Email address': 'asha@example.com', 'Phone number': '9876543210',
      Password: 'Strong@123', 'Confirm password': 'Strong@123',
    };
    Object.entries(values).forEach(([label, value]) => fireEvent.change(screen.getByLabelText(label), { target: { value } }));
    fireEvent.submit(screen.getByLabelText('Full name').closest('form'));
  }

  it('maps backend field errors under the inputs without duplicating them in a toast', async () => {
    mocks.registerCustomer.mockRejectedValue(new ApiError(400, 'Invalid details.', { phone: ['An account with this phone number already exists.'] }));
    render(<SignUpPage />);
    await fillValidForm();

    expect(await screen.findByText('An account with this phone number already exists.')).toBeInTheDocument();
    expect(screen.getByLabelText('Phone number')).toHaveAttribute('aria-invalid', 'true');
    expect(mocks.showError).not.toHaveBeenCalled();
  });

  it('shows unexpected network failures through the existing toast system', async () => {
    mocks.registerCustomer.mockRejectedValue(new TypeError('Network unavailable'));
    render(<SignUpPage />);
    await fillValidForm();
    await waitFor(() => expect(mocks.showError).toHaveBeenCalledWith('Unable to connect right now. Check your connection and try again.'));
  });

  it('prevents repeated submission while the registration request is pending', async () => {
    let finishRequest;
    mocks.registerCustomer.mockReturnValue(new Promise((resolve) => { finishRequest = resolve; }));
    render(<SignUpPage />);
    await fillValidForm();
    expect(mocks.registerCustomer).toHaveBeenCalledTimes(1);
    expect(screen.getByRole('button', { name: 'Create account' })).toBeDisabled();
    finishRequest({ success: true, data: { email: 'asha@example.com', is_active: false, expires_at: '2026-12-21T00:05:00Z' } });
    await waitFor(() => expect(window.location.pathname).toBe('/verify-email'));
    expect(window.history.state.signupContext).toMatchObject({ email: 'asha@example.com', expiresAt: '2026-12-21T00:05:00Z', resendAvailableAt: expect.any(String) });
    expect(window.sessionStorage.getItem('fixora_signup_verification')).toContain('asha@example.com');
  });
});
