import { fireEvent, render, screen, waitFor } from '@testing-library/react';
import { afterEach, describe, expect, it, vi } from 'vitest';
import { ApiError } from '../lib/apiClient.js';
import SignInPage from './SignInPage.jsx';

const mocks = vi.hoisted(() => ({
  login: vi.fn(),
  showError: vi.fn(),
}));

vi.mock('../auth/CustomerAuthContext.jsx', () => ({
  useCustomerAuth: () => ({ login: mocks.login }),
}));

vi.mock('../toast/ToastContext.jsx', () => ({
  useToast: () => ({ showError: mocks.showError }),
}));

describe('sign-in backend validation mapping', () => {
  afterEach(() => {
    mocks.login.mockReset();
    mocks.showError.mockReset();
  });

  it('maps backend field errors inline without also showing a toast', async () => {
    mocks.login.mockRejectedValue(new ApiError(400, 'The request could not be completed.', {
      email: ['Enter a valid email address.'],
    }));
    render(<SignInPage />);

    fireEvent.change(screen.getByLabelText('Email address'), { target: { value: 'person@example.com' } });
    fireEvent.change(screen.getByLabelText('Password'), { target: { value: 'password' } });
    fireEvent.submit(screen.getByLabelText('Email address').closest('form'));

    expect(await screen.findByText('Enter a valid email address.')).toBeInTheDocument();
    expect(screen.getByLabelText('Email address')).toHaveAttribute('aria-invalid', 'true');
    expect(mocks.showError).not.toHaveBeenCalled();
  });

  it('keeps non-field backend failures on the existing toast path', async () => {
    mocks.login.mockRejectedValue(new ApiError(400, 'Check your email and password and try again.', {
      non_field_errors: ['Request could not be processed.'],
    }));
    render(<SignInPage />);

    fireEvent.change(screen.getByLabelText('Email address'), { target: { value: 'person@example.com' } });
    fireEvent.change(screen.getByLabelText('Password'), { target: { value: 'password' } });
    fireEvent.submit(screen.getByLabelText('Email address').closest('form'));

    await waitFor(() => expect(mocks.showError).toHaveBeenCalledWith('Check your email and password and try again.'));
    expect(screen.queryByText('Request could not be processed.')).not.toBeInTheDocument();
  });
});
