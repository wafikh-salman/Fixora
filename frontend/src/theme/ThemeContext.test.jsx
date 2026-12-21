import { fireEvent, render, screen } from '@testing-library/react';
import { afterEach, describe, expect, it, vi } from 'vitest';
import ThemeToggle from '../components/ThemeToggle.jsx';
import { ThemeProvider, useTheme } from './ThemeContext.jsx';

function ThemeReadout() {
  const { theme } = useTheme();
  return <p>Current theme: {theme}</p>;
}

function renderTheme() {
  return render(<ThemeProvider><ThemeReadout /><ThemeToggle /></ThemeProvider>);
}

describe('theme preference', () => {
  afterEach(() => {
    window.localStorage.clear();
    document.documentElement.dataset.theme = '';
    vi.unstubAllGlobals();
  });

  it('follows the system preference when there is no saved preference', () => {
    vi.stubGlobal('matchMedia', vi.fn(() => ({ matches: true, addEventListener: vi.fn(), removeEventListener: vi.fn() })));
    renderTheme();

    expect(screen.getByText('Current theme: dark')).toBeInTheDocument();
    expect(document.documentElement).toHaveAttribute('data-theme', 'dark');
  });

  it('uses a saved preference ahead of the system preference', () => {
    window.localStorage.setItem('fixora_theme', 'light');
    vi.stubGlobal('matchMedia', vi.fn(() => ({ matches: true, addEventListener: vi.fn(), removeEventListener: vi.fn() })));
    renderTheme();

    expect(screen.getByText('Current theme: light')).toBeInTheDocument();
  });

  it('switches theme, persists the choice, and updates the accessible label', () => {
    vi.stubGlobal('matchMedia', vi.fn(() => ({ matches: false, addEventListener: vi.fn(), removeEventListener: vi.fn() })));
    renderTheme();

    fireEvent.click(screen.getByRole('button', { name: 'Switch to dark mode' }));

    expect(screen.getByText('Current theme: dark')).toBeInTheDocument();
    expect(window.localStorage.getItem('fixora_theme')).toBe('dark');
    expect(screen.getByRole('button', { name: 'Switch to light mode' })).toBeInTheDocument();
  });
});
