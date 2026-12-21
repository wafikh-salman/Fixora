import { act, fireEvent, render, screen } from '@testing-library/react';
import { readFileSync } from 'node:fs';
import { afterEach, describe, expect, it, vi } from 'vitest';
import { ToastProvider, useToast } from './ToastContext.jsx';

const globalStyles = readFileSync('src/styles/global.css', 'utf8');

function ToastActions() {
  const toast = useToast();
  return (
    <div>
      <button onClick={() => toast.showSuccess('Saved successfully.')}>Success</button>
      <button onClick={() => toast.showError('Something failed.')}>Error</button>
      <button onClick={() => toast.showWarning('Please review this.')}>Warning</button>
      <button onClick={() => toast.showInfo('A helpful update.')}>Info</button>
    </div>
  );
}

describe('ToastProvider', () => {
  afterEach(() => {
    window.sessionStorage.clear();
    vi.useRealTimers();
  });

  it('shows the four notification types with accessible roles and allows manual dismissal', () => {
    render(<ToastProvider><ToastActions /></ToastProvider>);
    fireEvent.click(screen.getByRole('button', { name: 'Success' }));
    fireEvent.click(screen.getByRole('button', { name: 'Error' }));
    fireEvent.click(screen.getByRole('button', { name: 'Warning' }));
    fireEvent.click(screen.getByRole('button', { name: 'Info' }));

    expect(screen.getByRole('status', { name: /saved successfully/i })).toBeInTheDocument();
    expect(screen.getByRole('alert', { name: /something failed/i })).toBeInTheDocument();
    expect(screen.getByRole('status', { name: /please review this/i })).toBeInTheDocument();
    expect(screen.getByRole('status', { name: /helpful update/i })).toBeInTheDocument();
    expect(screen.getAllByRole('button', { name: 'Dismiss notification' })).toHaveLength(4);

    fireEvent.click(screen.getAllByRole('button', { name: 'Dismiss notification' })[0]);
    expect(screen.queryByText('Saved successfully.')).not.toBeInTheDocument();
  });

  it('automatically dismisses a toast after its display duration', () => {
    vi.useFakeTimers();
    render(<ToastProvider><ToastActions /></ToastProvider>);
    fireEvent.click(screen.getByRole('button', { name: 'Success' }));
    expect(screen.getByText('Saved successfully.')).toBeInTheDocument();

    act(() => vi.advanceTimersByTime(5000));
    expect(screen.queryByText('Saved successfully.')).not.toBeInTheDocument();
  });

  it('shows and consumes a toast handed off through session storage', () => {
    window.sessionStorage.setItem('fixora_toast_handoff', JSON.stringify({
      type: 'success', message: "Welcome back! You're successfully signed in.", expiresAt: Date.now() + 10000,
    }));

    render(<ToastProvider><ToastActions /></ToastProvider>);

    expect(screen.getByText("Welcome back! You're successfully signed in.")).toBeInTheDocument();
    expect(window.sessionStorage.getItem('fixora_toast_handoff')).toBeNull();
  });

  it('positions the toast viewport at the top centre with responsive side spacing', () => {
    render(<ToastProvider><ToastActions /></ToastProvider>);
    const viewport = screen.getByLabelText('Notifications');
    expect(viewport).toHaveClass('toast-viewport');
    expect(globalStyles).toMatch(/\.toast-viewport\s*\{[^}]*position:\s*fixed/);
    expect(globalStyles).toMatch(/\.toast-viewport\s*\{[^}]*top:\s*20px/);
    expect(globalStyles).toMatch(/\.toast-viewport\s*\{[^}]*left:\s*50%/);
    expect(globalStyles).toMatch(/\.toast-viewport\s*\{[^}]*transform:\s*translateX\(-50%\)/);
    expect(globalStyles).toMatch(/@media\s*\(max-width:\s*600px\)[^{]*\{\s*\.toast-viewport\s*\{[^}]*width:\s*min\(390px,\s*calc\(100vw\s*-\s*24px\)\)/);
  });
});
