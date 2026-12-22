// Small shared UI primitives (Spec §16.4).
import { useEffect, useId, useRef } from 'react';
import type { ReactNode } from 'react';

import { scoreTone } from '../format';
import { ApiError } from '../services/api';

export function Spinner({ label = 'Loading' }: { label?: string }) {
  return (
    <span role="status" className="inline-flex items-center gap-2 text-sm text-slate-500">
      <span className="h-4 w-4 animate-spin rounded-full border-2 border-slate-300 border-t-brand-600" />
      <span className="sr-only">{label}</span>
    </span>
  );
}

export function Skeleton({ className = 'h-4 w-full' }: { className?: string }) {
  return (
    <div
      aria-hidden
      className={`animate-pulse rounded bg-slate-200 dark:bg-slate-800 ${className}`}
    />
  );
}

export function EmptyState({
  title,
  children,
  action,
}: {
  title: string;
  children?: ReactNode;
  action?: ReactNode;
}) {
  return (
    <div className="card flex flex-col items-center py-10 text-center">
      <h3 className="text-base font-semibold">{title}</h3>
      {children && <div className="muted mt-1 max-w-md">{children}</div>}
      {action && <div className="mt-4">{action}</div>}
    </div>
  );
}

export function ErrorBanner({ error, onRetry }: { error: unknown; onRetry?: () => void }) {
  if (!error) return null;
  const message = error instanceof Error ? error.message : 'Something went wrong.';
  const requestId = error instanceof ApiError ? error.requestId : null;
  return (
    <div
      role="alert"
      className="rounded-lg border border-rose-200 bg-rose-50 p-3 text-sm text-rose-800 dark:border-rose-900 dark:bg-rose-950 dark:text-rose-200"
    >
      <div className="flex flex-wrap items-center justify-between gap-2">
        <span>{message}</span>
        {onRetry && (
          <button type="button" className="btn-secondary px-3 py-1" onClick={onRetry}>
            Retry
          </button>
        )}
      </div>
      {requestId && <div className="mt-1 text-xs opacity-70">Request ID: {requestId}</div>}
    </div>
  );
}

export const DISCLAIMER_FALLBACK =
  'This score is a practice signal produced by an AI system. It is not an objective assessment of your ability and must not be used for hiring decisions.';

export function DisclaimerNote({ text }: { text?: string }) {
  return (
    <p className="text-xs text-slate-500 dark:text-slate-400">{text ?? DISCLAIMER_FALLBACK}</p>
  );
}

export function ScoreBadge({ score, max = 5 }: { score: number; max?: number }) {
  const shown = Number.isInteger(score) ? score : score.toFixed(2);
  return (
    <span
      className={`inline-flex rounded-md px-2 py-0.5 text-xs font-semibold tabular-nums ${scoreTone(score)}`}
    >
      {shown}/{max}
    </span>
  );
}

export function ScoreRing({ score, size = 120 }: { score: number; size?: number }) {
  const r = 52;
  const c = 2 * Math.PI * r;
  const pct = Math.max(0, Math.min(1, (score - 1) / 4));
  return (
    <svg
      width={size}
      height={size}
      viewBox="0 0 120 120"
      role="img"
      aria-label={`Overall practice score ${score.toFixed(2)} out of 5`}
    >
      <circle
        cx="60"
        cy="60"
        r={r}
        fill="none"
        strokeWidth="10"
        className="stroke-slate-200 dark:stroke-slate-800"
      />
      <circle
        cx="60"
        cy="60"
        r={r}
        fill="none"
        strokeWidth="10"
        strokeLinecap="round"
        className="stroke-brand-600"
        strokeDasharray={`${pct * c} ${c}`}
        transform="rotate(-90 60 60)"
      />
      <text x="60" y="58" textAnchor="middle" className="fill-current text-2xl font-bold">
        {score.toFixed(2)}
      </text>
      <text x="60" y="78" textAnchor="middle" className="fill-slate-500 text-xs">
        out of 5
      </text>
    </svg>
  );
}

export function ProgressBar({
  current,
  total,
  label,
}: {
  current: number;
  total: number;
  label: string;
}) {
  return (
    <div className="flex items-center gap-2" aria-label={label}>
      <span className="text-xs font-medium tabular-nums text-slate-600 dark:text-slate-300">
        Q {Math.min(current, total)}/{total}
      </span>
      <div className="flex gap-1" aria-hidden>
        {Array.from({ length: total }, (_, i) => (
          <span
            key={i}
            className={`h-1.5 w-4 rounded-full ${i < current ? 'bg-brand-600' : 'bg-slate-200 dark:bg-slate-700'}`}
          />
        ))}
      </div>
    </div>
  );
}

export function Stepper({ steps, current }: { steps: string[]; current: number }) {
  return (
    <ol className="flex items-center gap-2 text-sm" aria-label="Progress">
      {steps.map((s, i) => (
        <li
          key={s}
          className="flex items-center gap-2"
          aria-current={i === current ? 'step' : undefined}
        >
          <span
            className={`flex h-6 w-6 items-center justify-center rounded-full text-xs font-semibold ${
              i < current
                ? 'bg-brand-600 text-white'
                : i === current
                  ? 'border-2 border-brand-600 text-brand-700 dark:text-brand-100'
                  : 'bg-slate-200 text-slate-500 dark:bg-slate-800'
            }`}
          >
            {i < current ? '✓' : i + 1}
          </span>
          <span className={i === current ? 'font-medium' : 'text-slate-500'}>{s}</span>
          {i < steps.length - 1 && (
            <span className="mx-1 h-px w-6 bg-slate-300 dark:bg-slate-700" />
          )}
        </li>
      ))}
    </ol>
  );
}

export function FormField({
  label,
  error,
  hint,
  children,
  htmlFor,
}: {
  label: string;
  error?: string;
  hint?: ReactNode;
  children: ReactNode;
  htmlFor: string;
}) {
  return (
    <div>
      <label className="label" htmlFor={htmlFor}>
        {label}
      </label>
      {children}
      {hint && !error && <div className="mt-1 text-xs text-slate-500">{hint}</div>}
      {error && (
        <p role="alert" className="mt-1 text-xs text-rose-600">
          {error}
        </p>
      )}
    </div>
  );
}

export function SegmentedControl<T extends string>({
  value,
  options,
  onChange,
  label,
}: {
  value: T;
  options: { value: T; label: string }[];
  onChange: (v: T) => void;
  label: string;
}) {
  return (
    <div
      role="radiogroup"
      aria-label={label}
      className="inline-flex flex-wrap rounded-lg border border-slate-300 p-0.5 dark:border-slate-700"
    >
      {options.map((o) => (
        <button
          key={o.value}
          type="button"
          role="radio"
          aria-checked={value === o.value}
          onClick={() => onChange(o.value)}
          className={`rounded-md px-3 py-1.5 text-sm capitalize ${value === o.value ? 'bg-brand-600 text-white' : 'text-slate-700 hover:bg-slate-100 dark:text-slate-300 dark:hover:bg-slate-800'}`}
        >
          {o.label}
        </button>
      ))}
    </div>
  );
}

export function ConfirmDialog({
  open,
  title,
  children,
  confirmLabel = 'Confirm',
  danger,
  onConfirm,
  onCancel,
}: {
  open: boolean;
  title: string;
  children?: ReactNode;
  confirmLabel?: string;
  danger?: boolean;
  onConfirm: () => void;
  onCancel: () => void;
}) {
  const ref = useRef<HTMLDialogElement>(null);
  const titleId = useId();
  useEffect(() => {
    const d = ref.current;
    if (!d) return;
    if (open && !d.open) {
      if (typeof d.showModal === 'function') d.showModal();
      else d.setAttribute('open', '');
    }
    if (!open && d.open) {
      if (typeof d.close === 'function') d.close();
      else d.removeAttribute('open');
    }
  }, [open]);
  return (
    <dialog
      ref={ref}
      aria-labelledby={titleId}
      onCancel={onCancel}
      className="w-[min(28rem,calc(100vw-2rem))] rounded-xl border border-slate-200 bg-white p-0 text-slate-900 backdrop:bg-black/40 dark:border-slate-800 dark:bg-slate-900 dark:text-slate-100"
    >
      {open && (
        <div className="p-5">
          <h2 id={titleId} className="text-lg font-semibold">
            {title}
          </h2>
          <div className="muted mt-2">{children}</div>
          <div className="mt-5 flex justify-end gap-2">
            <button type="button" className="btn-secondary" onClick={onCancel}>
              Cancel
            </button>
            <button
              type="button"
              className={danger ? 'btn-danger' : 'btn-primary'}
              onClick={onConfirm}
            >
              {confirmLabel}
            </button>
          </div>
        </div>
      )}
    </dialog>
  );
}

export function TypingIndicator() {
  return (
    <div
      className="flex items-center gap-1 px-3 py-2"
      role="status"
      aria-label="Interviewer is typing"
    >
      {[0, 1, 2].map((i) => (
        <span
          key={i}
          className="h-2 w-2 animate-bounce rounded-full bg-slate-400"
          style={{ animationDelay: `${i * 120}ms` }}
        />
      ))}
    </div>
  );
}

export function RecordingIndicator({ elapsedMs, maxMs }: { elapsedMs: number; maxMs: number }) {
  const s = Math.floor(elapsedMs / 1000);
  const left = Math.max(0, Math.floor((maxMs - elapsedMs) / 1000));
  return (
    <span className="inline-flex items-center gap-2 text-sm text-rose-600" role="status">
      <span className="h-2.5 w-2.5 animate-pulse rounded-full bg-rose-600" />
      Recording {Math.floor(s / 60)}:{String(s % 60).padStart(2, '0')}
      <span className="text-xs text-slate-500">({left}s left)</span>
    </span>
  );
}

export function SpeakingIndicator() {
  return (
    <span className="inline-flex items-end gap-0.5" role="status" aria-label="Speaking">
      {[3, 5, 4].map((h, i) => (
        <span
          key={i}
          className="w-1 animate-pulse rounded bg-brand-500"
          style={{ height: `${h * 3}px`, animationDelay: `${i * 150}ms` }}
        />
      ))}
    </span>
  );
}
