import { useState } from 'react';
import { Link, NavLink, Navigate, Outlet, useLocation } from 'react-router-dom';

import { usePublicConfig } from '../hooks/usePublicConfig';
import { useAuth } from '../services/auth';
import { Spinner } from './ui';

export function ThemeToggle() {
  const [dark, setDark] = useState(() => document.documentElement.classList.contains('dark'));
  const toggle = () => {
    const next = !dark;
    setDark(next);
    document.documentElement.classList.toggle('dark', next);
    try {
      localStorage.setItem('aic.theme', next ? 'dark' : 'light');
    } catch {
      // ignore
    }
  };
  return (
    <button
      type="button"
      className="btn-ghost px-2"
      onClick={toggle}
      aria-label={dark ? 'Switch to light theme' : 'Switch to dark theme'}
      aria-pressed={dark}
    >
      {dark ? '☀' : '☾'}
    </button>
  );
}

const NAV = [
  { to: '/', label: 'Dashboard', end: true },
  { to: '/history', label: 'History' },
  // Evaluation (/evaluation) is hidden until benchmark runs against reviewed labels exist.
  { to: '/settings', label: 'Settings' },
];

export function Header() {
  const { user, logout } = useAuth();
  const [open, setOpen] = useState(false);
  return (
    <header className="surface sticky top-0 z-30">
      <div className="mx-auto flex h-16 max-w-6xl items-center justify-between gap-3 px-4 sm:px-6">
        <Link to="/" className="flex items-baseline gap-1.5">
          <span className="font-display text-xl tracking-tight">Interview Coach</span>
          <span aria-hidden className="h-1.5 w-1.5 rounded-full bg-brand-600" />
        </Link>
        {user && (
          <nav aria-label="Main" className="hidden items-center gap-6 md:flex">
            {NAV.map((n) => (
              <NavLink
                key={n.to}
                to={n.to}
                end={n.end}
                className={({ isActive }) =>
                  `border-b py-1 text-sm transition ${isActive ? 'border-stone-900 text-stone-900 dark:border-stone-100 dark:text-stone-100' : 'border-transparent text-stone-500 hover:text-stone-900 dark:text-stone-400 dark:hover:text-stone-100'}`
                }
              >
                {n.label}
              </NavLink>
            ))}
          </nav>
        )}
        <div className="flex items-center gap-2">
          <ThemeToggle />
          {user && (
            <>
              <Link to="/new" className="btn-primary hidden px-4 py-2 sm:inline-flex">
                New interview
              </Link>
              <button type="button" className="btn-ghost hidden md:inline-flex" onClick={logout}>
                Log out
              </button>
              <button
                type="button"
                className="btn-ghost px-2 md:hidden"
                aria-expanded={open}
                aria-controls="mobile-nav"
                aria-label="Menu"
                onClick={() => setOpen((o) => !o)}
              >
                ☰
              </button>
            </>
          )}
        </div>
      </div>
      {user && open && (
        <nav id="mobile-nav" aria-label="Mobile" className="px-4 pb-4 md:hidden">
          {[...NAV, { to: '/new', label: 'New interview', end: false }].map((n) => (
            <NavLink
              key={n.to}
              to={n.to}
              end={n.end}
              onClick={() => setOpen(false)}
              className="block py-2 font-display text-lg text-stone-700 hover:text-brand-600 dark:text-stone-200"
            >
              {n.label}
            </NavLink>
          ))}
          <button
            type="button"
            className="block w-full py-2 text-left font-display text-lg text-stone-500 hover:text-brand-600"
            onClick={logout}
          >
            Log out
          </button>
        </nav>
      )}
    </header>
  );
}

// The offline provider returns scripted text; say so instead of presenting it as feedback.
export function DemoModeNotice() {
  const { data: config } = usePublicConfig();
  if (config?.llm_provider !== 'fake') return null;
  return (
    <div role="note" className="no-print mx-auto max-w-6xl px-4 pt-4 sm:px-6">
      <p className="border-l-2 border-amber-400 pl-4 text-sm text-amber-800 dark:text-amber-300">
        Demo mode: the language model is switched off. Questions, follow-ups and scores are scripted
        placeholders and do not reflect your answers.
      </p>
    </div>
  );
}

export function Layout() {
  return (
    <div className="min-h-screen">
      <a
        href="#main"
        className="sr-only focus:not-sr-only focus:absolute focus:left-2 focus:top-2 focus:z-50 focus:bg-paper focus:px-3 focus:py-2"
      >
        Skip to content
      </a>
      <Header />
      <DemoModeNotice />
      <main id="main" className="mx-auto max-w-6xl px-4 pb-24 pt-8 sm:px-6 sm:pt-12">
        <Outlet />
      </main>
    </div>
  );
}

export function ProtectedRoute() {
  const { user, loading } = useAuth();
  const location = useLocation();
  if (loading) {
    return (
      <div className="flex justify-center py-20">
        <Spinner label="Checking your session" />
      </div>
    );
  }
  if (!user) {
    return <Navigate to="/login" replace state={{ from: location.pathname + location.search }} />;
  }
  return <Outlet />;
}
