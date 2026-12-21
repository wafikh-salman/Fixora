import { afterEach, describe, expect, it, vi } from 'vitest';
import { loginCustomer, logoutCustomer, registerCustomer, resendCustomerRegistrationOtp, verifyCustomerRegistration } from './customerAuthApi.js';
import { registerTokenHandlers } from '../lib/apiClient.js';
import { saveRefreshToken } from '../lib/authStorage.js';

function response(status, data) {
  return new Response(JSON.stringify(data), { status, headers: { 'Content-Type': 'application/json' } });
}

describe('customer authentication API', () => {
  afterEach(() => vi.unstubAllGlobals());

  it('posts the login contract and returns user and nested tokens', async () => {
    const user = { id: 5, email: 'customer@example.com', role: 'CUSTOMER' };
    const fetchMock = vi.fn().mockResolvedValue(response(200, {
      success: true,
      message: 'Login successful.',
      data: { user, tokens: { access: 'access-token', refresh: 'refresh-token' } },
    }));
    vi.stubGlobal('fetch', fetchMock);

    const result = await loginCustomer('customer@example.com', 'secret');

    expect(fetchMock.mock.calls[0][0]).toContain('/accounts/login/');
    expect(JSON.parse(fetchMock.mock.calls[0][1].body)).toEqual({
      email: 'customer@example.com',
      password: 'secret',
    });
    expect(result).toEqual({ user, tokens: { access: 'access-token', refresh: 'refresh-token' } });
  });

  it('posts the exact customer registration payload and returns the backend response', async () => {
    const registrationData = {
      full_name: 'Asha Kumar', email: 'asha@example.com', phone: '9876543210',
      password: 'Strong@123', confirm_password: 'Strong@123',
    };
    const body = { success: true, message: 'Registration successful.', data: { email: 'asha@example.com', is_active: false, expires_at: '2026-12-21T00:05:00Z' } };
    const fetchMock = vi.fn().mockResolvedValue(response(201, body));
    vi.stubGlobal('fetch', fetchMock);

    await expect(registerCustomer(registrationData)).resolves.toEqual(body);
    expect(fetchMock.mock.calls[0][0]).toContain('/accounts/register/');
    expect(JSON.parse(fetchMock.mock.calls[0][1].body)).toEqual(registrationData);
  });

  it('posts email and the six-digit OTP and returns the authentication response', async () => {
    const body = { success: true, message: 'Email verified successfully. You are now logged in.', data: { user: { id: 2 }, tokens: { access: 'access', refresh: 'refresh' } } };
    const fetchMock = vi.fn().mockResolvedValue(response(200, body));
    vi.stubGlobal('fetch', fetchMock);

    await expect(verifyCustomerRegistration('asha@example.com', '123456')).resolves.toEqual(body.data);
    expect(fetchMock.mock.calls[0][0]).toContain('/accounts/verify-otp/');
    expect(JSON.parse(fetchMock.mock.calls[0][1].body)).toEqual({ email: 'asha@example.com', otp: '123456' });
  });

  it('posts the registration email to the existing OTP resend endpoint', async () => {
    const body = { success: true, message: 'A new verification OTP has been sent.', data: { email: 'asha@example.com', expires_at: '2026-12-21T00:05:00Z', resend_available_at: '2026-12-21T00:01:00Z' } };
    const fetchMock = vi.fn().mockResolvedValue(response(200, body));
    vi.stubGlobal('fetch', fetchMock);

    await expect(resendCustomerRegistrationOtp('asha@example.com')).resolves.toEqual(body);
    expect(fetchMock.mock.calls[0][0]).toContain('/accounts/resend-otp/');
    expect(JSON.parse(fetchMock.mock.calls[0][1].body)).toEqual({ email: 'asha@example.com' });
  });

  it('sends the current refresh token to the verified logout endpoint with Bearer auth', async () => {
    const unregister = registerTokenHandlers({ getAccessToken: () => 'access-token' });
    const fetchMock = vi.fn().mockResolvedValue(response(200, { success: true, message: 'Logout successful.' }));
    vi.stubGlobal('fetch', fetchMock);

    try {
      await logoutCustomer('access-token', 'current-refresh');
      expect(fetchMock.mock.calls[0][0]).toContain('/accounts/logout/');
      expect(fetchMock.mock.calls[0][1].headers.get('Authorization')).toBe('Bearer access-token');
      expect(JSON.parse(fetchMock.mock.calls[0][1].body)).toEqual({ refresh: 'current-refresh' });
    } finally {
      unregister();
    }
  });

  it('does not try to refresh when logout returns 401', async () => {
    saveRefreshToken('current-refresh');
    const unregister = registerTokenHandlers({
      getAccessToken: () => 'access-token',
      setAccessToken: vi.fn(),
      clearAuthentication: vi.fn(),
    });
    const fetchMock = vi.fn().mockResolvedValue(response(401, { message: 'Invalid token.' }));
    vi.stubGlobal('fetch', fetchMock);

    try {
      await expect(logoutCustomer('access-token', 'current-refresh')).rejects.toMatchObject({ status: 401 });
      expect(fetchMock).toHaveBeenCalledTimes(1);
    } finally {
      unregister();
      window.sessionStorage.clear();
    }
  });
});
