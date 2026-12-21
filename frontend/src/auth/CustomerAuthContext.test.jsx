import { act, fireEvent, render, screen, waitFor } from '@testing-library/react';
import { afterEach, describe, expect, it, vi } from 'vitest';
import React from 'react';

const api = vi.hoisted(() => ({
  loginCustomer: vi.fn(),
  getCustomerProfile: vi.fn(),
  logoutCustomer: vi.fn(),
  verifyCustomerRegistration: vi.fn(),
}));

vi.mock('../services/customerAuthApi.js', () => api);

import { CustomerAuthProvider, useCustomerAuth } from './CustomerAuthContext.jsx';

function AuthStatus() {
  const auth = useCustomerAuth();
  return (
    <div>
      <p>{auth.isInitializing ? 'initializing' : 'ready'}</p>
      <p>{auth.customer?.email || 'no customer'}</p>
      <p>{auth.accessToken || 'no access token'}</p>
      <button onClick={() => auth.login('customer@example.com', 'secret')}>Log in</button>
      <button onClick={() => auth.verifyRegistration('customer@example.com', '123456')}>Verify</button>
    </div>
  );
}

describe('CustomerAuthProvider', () => {
  afterEach(() => {
    window.sessionStorage.clear();
    api.loginCustomer.mockReset();
    api.getCustomerProfile.mockReset();
    api.logoutCustomer.mockReset();
    api.verifyCustomerRegistration.mockReset();
  });

  it('holds the initialization state until profile restoration finishes in Strict Mode', async () => {
    window.sessionStorage.setItem('fixora_customer_refresh_token', 'saved-refresh');
    let finishProfile;
    api.getCustomerProfile.mockReturnValue(new Promise((resolve) => { finishProfile = resolve; }));

    render(
      <React.StrictMode>
        <CustomerAuthProvider><AuthStatus /></CustomerAuthProvider>
      </React.StrictMode>,
    );

    expect(screen.getByText('initializing')).toBeInTheDocument();
    await act(async () => finishProfile({ id: 4, email: 'customer@example.com', role: 'CUSTOMER' }));

    await waitFor(() => expect(screen.getByText('ready')).toBeInTheDocument());
    expect(screen.getByText('customer@example.com')).toBeInTheDocument();
    expect(api.getCustomerProfile).toHaveBeenCalled();
  });

  it('stores the refresh token and keeps the access token in context memory after login', async () => {
    api.loginCustomer.mockResolvedValue({
      user: { id: 4, email: 'customer@example.com', role: 'CUSTOMER' },
      tokens: { access: 'memory-access', refresh: 'session-refresh' },
    });

    render(<CustomerAuthProvider><AuthStatus /></CustomerAuthProvider>);
    fireEvent.click(await screen.findByRole('button', { name: 'Log in' }));

    await waitFor(() => expect(screen.getByText('memory-access')).toBeInTheDocument());
    expect(window.sessionStorage.getItem('fixora_customer_refresh_token')).toBe('session-refresh');
  });

  it('establishes the customer session only from successful OTP verification data', async () => {
    api.verifyCustomerRegistration.mockResolvedValue({
      user: { id: 7, email: 'customer@example.com', full_name: 'Asha Kumar', role: 'CUSTOMER' },
      tokens: { access: 'verified-access', refresh: 'verified-refresh' },
    });
    render(<CustomerAuthProvider><AuthStatus /></CustomerAuthProvider>);
    fireEvent.click(await screen.findByRole('button', { name: 'Verify' }));

    await waitFor(() => expect(screen.getByText('verified-access')).toBeInTheDocument());
    expect(api.verifyCustomerRegistration).toHaveBeenCalledWith('customer@example.com', '123456');
    expect(window.sessionStorage.getItem('fixora_customer_refresh_token')).toBe('verified-refresh');
    expect(screen.getByText('customer@example.com')).toBeInTheDocument();
  });
});
