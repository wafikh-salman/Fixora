import { fireEvent, render, screen } from '@testing-library/react';
import '@testing-library/jest-dom/vitest';
import { describe, expect, it, vi } from 'vitest';
import SignInPageUI, { SignUpPage, VerifyEmailPage } from './sign-in';

describe('sign-in form UI', () => {
  it('keeps the exact Sign in label and disables duplicate submission while loading', () => {
    const onSignIn = vi.fn();
    const { rerender } = render(<SignInPageUI onSignIn={onSignIn} />);
    const button = screen.getByRole('button', { name: 'Sign in' });

    expect(button).toBeEnabled();
    rerender(<SignInPageUI onSignIn={onSignIn} isSubmitting />);
    expect(screen.getByRole('button', { name: 'Sign in' })).toBeDisabled();
    expect(screen.getByRole('button', { name: 'Sign in' })).toHaveAttribute('aria-busy', 'true');
  });

  it('disables native validation while preserving email input semantics', () => {
    render(<SignInPageUI />);
    const form = screen.getByLabelText('Email address').closest('form');
    expect(form).toHaveAttribute('novalidate');
    expect(screen.getByLabelText('Email address')).toHaveAttribute('type', 'email');
    expect(screen.getByLabelText('Email address')).not.toHaveAttribute('required');
    expect(screen.getByLabelText('Password')).not.toHaveAttribute('required');
  });

  it('shows required field errors on submit and does not call the sign-in callback', () => {
    const onSignIn = vi.fn();
    render(<SignInPageUI onSignIn={onSignIn} />);
    fireEvent.submit(screen.getByLabelText('Email address').closest('form')!);
    expect(screen.getAllByText('This field may not be blank.')).toHaveLength(2);
    expect(screen.getByLabelText('Email address')).toHaveAttribute('aria-invalid', 'true');
    expect(onSignIn).not.toHaveBeenCalled();
  });

  it('validates email on blur and clears the error when corrected', () => {
    render(<SignInPageUI />);
    const email = screen.getByLabelText('Email address');
    fireEvent.change(email, { target: { value: 'invalid-email' } });
    fireEvent.blur(email);
    expect(screen.getByText('Enter a valid email address.')).toBeInTheDocument();

    fireEvent.change(email, { target: { value: 'customer@example.com' } });
    expect(screen.queryByText('Enter a valid email address.')).not.toBeInTheDocument();
    expect(email).toHaveAttribute('aria-invalid', 'false');
  });

  it('accepts a backend-compatible email with surrounding whitespace and does not impose password strength rules', () => {
    const onSignIn = vi.fn();
    render(<SignInPageUI onSignIn={onSignIn} />);
    fireEvent.change(screen.getByLabelText('Email address'), { target: { value: ' customer@example.com ' } });
    fireEvent.change(screen.getByLabelText('Password'), { target: { value: 'x' } });
    fireEvent.submit(screen.getByLabelText('Email address').closest('form')!);

    expect(onSignIn).toHaveBeenCalledWith({ email: 'customer@example.com', password: 'x' });
  });

  it('renders backend field errors directly below their inputs', () => {
    render(<SignInPageUI fieldErrors={{ email: 'Enter a valid email address.' }} />);
    const email = screen.getByLabelText('Email address');
    expect(screen.getByText('Enter a valid email address.')).toHaveAttribute('id', 'sign-in-email-error');
    expect(email).toHaveAttribute('aria-describedby', 'sign-in-email-error');
    expect(email.closest('.sign-in-glass-input')).toHaveClass('sign-in-glass-input--invalid');
  });
});

describe('shared signup and verification form UI', () => {
  it('uses no native validation and validates required signup fields in React', () => {
    const onSignUp = vi.fn();
    render(<SignUpPage onSignUp={onSignUp} />);
    const form = screen.getByLabelText('Full name').closest('form');
    expect(form).toHaveAttribute('novalidate');
    expect(screen.getByLabelText('Email address')).toHaveAttribute('type', 'email');
    expect(screen.getByLabelText('Full name')).not.toHaveAttribute('required');

    fireEvent.submit(form!);
    expect(screen.getAllByText('This field may not be blank.').length).toBeGreaterThanOrEqual(5);
    expect(onSignUp).not.toHaveBeenCalled();
  });

  it('validates full name, Indian phone, password requirements and matching confirmation', () => {
    const onSignUp = vi.fn();
    render(<SignUpPage onSignUp={onSignUp} />);
    const values = {
      'Full name': 'A', 'Email address': 'customer@example.com', 'Phone number': '1234567890',
      Password: 'short', 'Confirm password': 'different',
    };
    Object.entries(values).forEach(([label, value]) => fireEvent.change(screen.getByLabelText(label), { target: { value } }));
    fireEvent.submit(screen.getByLabelText('Full name').closest('form')!);

    expect(screen.getByText('Full name must contain at least 2 characters.')).toBeInTheDocument();
    expect(screen.getByText('Enter a valid 10-digit Indian mobile number.')).toBeInTheDocument();
    expect(screen.getByText('Password must contain at least 8 characters.')).toBeInTheDocument();
    expect(screen.getByText('Passwords do not match.')).toBeInTheDocument();
    expect(onSignUp).not.toHaveBeenCalled();
  });

  it('clears signup field errors when corrected and submits valid values', () => {
    const onSignUp = vi.fn();
    render(<SignUpPage onSignUp={onSignUp} />);
    const name = screen.getByLabelText('Full name');
    fireEvent.change(name, { target: { value: 'A' } });
    fireEvent.blur(name);
    expect(screen.getByText('Full name must contain at least 2 characters.')).toBeInTheDocument();
    fireEvent.change(name, { target: { value: 'Asha Kumar' } });
    expect(screen.queryByText('Full name must contain at least 2 characters.')).not.toBeInTheDocument();

    const values = { 'Email address': 'asha@example.com', 'Phone number': '9876543210', Password: 'Strong@123', 'Confirm password': 'Strong@123' };
    Object.entries(values).forEach(([label, value]) => fireEvent.change(screen.getByLabelText(label), { target: { value } }));
    fireEvent.submit(name.closest('form')!);
    expect(onSignUp).toHaveBeenCalledWith({ full_name: 'Asha Kumar', email: 'asha@example.com', phone: '9876543210', password: 'Strong@123', confirm_password: 'Strong@123' });
  });

  it('validates a six-digit OTP and prevents invalid verification submission', () => {
    const onVerify = vi.fn();
    render(<VerifyEmailPage email="asha@example.com" onVerify={onVerify} />);
    const input = screen.getByLabelText('Verification code digit 1');
    expect(input).toHaveAttribute('autocomplete', 'one-time-code');
    fireEvent.change(input, { target: { value: '12ab' } });
    fireEvent.submit(input.closest('form')!);
    expect(screen.getByText('Enter the 6-digit verification code.')).toBeInTheDocument();
    expect(onVerify).not.toHaveBeenCalled();
  });

  it('renders six OTP boxes, advances focus, supports backspace and distributes pasted digits', () => {
    const onVerify = vi.fn();
    render(<VerifyEmailPage email="asha@example.com" onVerify={onVerify} />);
    const first = screen.getByLabelText('Verification code digit 1');
    const second = screen.getByLabelText('Verification code digit 2');
    fireEvent.change(first, { target: { value: '1' } });
    expect(second).toHaveFocus();
    fireEvent.keyDown(second, { key: 'Backspace' });
    expect(first).toHaveFocus();
    fireEvent.paste(first, { clipboardData: { getData: () => '654321' } });
    expect(first).toHaveValue('6');
    expect(screen.getByLabelText('Verification code digit 6')).toHaveValue('1');
    expect(screen.getByRole('button', { name: 'Verify email' })).toBeEnabled();
  });

  it('keeps Signup-only compact spacing separate from the original Login layout', () => {
    const { unmount } = render(<SignInPageUI />);
    expect(screen.getByLabelText('Email address').closest('section')).not.toHaveClass('signup-compact');
    unmount();
    render(<SignUpPage />);
    expect(screen.getByLabelText('Full name').closest('section')).toHaveClass('signup-compact');
  });
});
