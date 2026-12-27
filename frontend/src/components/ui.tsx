// Small shared UI primitives (Spec §16.4).
import { useEffect, useId, useRef } from 'react';
import type { ReactNode } from 'react';

import { scoreTone } from '../format';
import { ApiError } from '../services/api';

export function Spinner({ label = 'Loading' }: { label?: string }) {
  return (
    <span role="status" className="inline-flex items-center gap-2 text-sm text-stone-500">
      <span className="h-4 w-4 animate-spin rounded-full border-2 border-stone-300 border-t-brand-600" />
      <span className="sr-only">{label}</span>
    </span>
  );
}

export function Skeleton({ className = 'h-4 w-full' }: { className?: string }) {
  return (
    <div
      aria-hidden
      className={`animate-pulse rounded bg-stone-200 dark:bg-stone-800 ${className}`}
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
    <div className="flex flex-col items-center py-14 text-center">
      <h3 className="text-2xl">{title}</h3>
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
      className="border-l-2 border-rose-500 py-1 pl-4 text-sm text-rose-800 dark:text-rose-300"
    >
      <div className="flex flex-wrap items-center justify-between gap-2">
        <span>{message}</span>
        {onRetry && (
          <button type="button" className="btn-secondary py-0" onClick={onRetry}>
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
    <p className="text-xs text-stone-500 dark:text-stone-400">{text ?? DISCLAIMER_FALLBACK}</p>
  );
}

export function ScoreBadge({ score, max = 5 }: { score: number; max?: number }) {
  const shown = Number.isInteger(score) ? score : score.toFixed(2);
  return (
    <span
      className={`inline-flex items-baseline font-display text-lg tabular-nums ${scoreTone(score)}`}
    >
      {shown}
      <span className="ml-0.5 font-sans text-xs text-stone-400">/{max}</span>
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
        strokeWidth="4"
        className="stroke-stone-200 dark:stroke-stone-800"
      />
      <circle
        cx="60"
        cy="60"
        r={r}
        fill="none"
        strokeWidth="4"
        strokeLinecap="round"
        className="stroke-brand-600"
        strokeDasharray={`${pct * c} ${c}`}
        transform="rotate(-90 60 60)"
      />
      <text x="60" y="64" textAnchor="middle" className="fill-current font-display text-3xl">
        {score.toFixed(2)}
      </text>
      <text
        x="60"
        y="84"
        textAnchor="middle"
        className="fill-stone-500 text-[9px] uppercase tracking-widest"
      >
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
      <span className="text-xs font-medium tabular-nums text-stone-600 dark:text-stone-300">
        Q {Math.min(current, total)}/{total}
      </span>
      <div className="flex gap-1" aria-hidden>
        {Array.from({ length: total }, (_, i) => (
          <span
            key={i}
            className={`h-0.5 w-5 ${i < current ? 'bg-stone-900 dark:bg-stone-100' : 'bg-stone-300 dark:bg-stone-700'}`}
          />
        ))}
      </div>
    </div>
  );
}

export function Stepper({ steps, current }: { steps: string[]; current: number }) {
  return (
    <ol className="flex items-center gap-3 text-sm" aria-label="Progress">
      {steps.map((s, i) => (
        <li
          key={s}
          className="flex items-center gap-2"
          aria-current={i === current ? 'step' : undefined}
        >
          <span
            className={`font-display text-base tabular-nums ${
              i <= current ? 'text-brand-600' : 'text-stone-400'
            }`}
          >
            {i < current ? '✓' : String(i + 1).padStart(2, '0')}
          </span>
          <span className={i === current ? 'font-medium' : 'text-stone-500'}>{s}</span>
          {i < steps.length - 1 && (
            <span className="mx-1 h-px w-8 bg-stone-300 dark:bg-stone-700" />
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
      {hint && !error && <div className="mt-1 text-xs text-stone-500">{hint}</div>}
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
    <div role="radiogroup" aria-label={label} className="flex flex-wrap gap-x-5 gap-y-1">
      {options.map((o) => (
        <button
          key={o.value}
          type="button"
          role="radio"
          aria-checked={value === o.value}
          onClick={() => onChange(o.value)}
          className={`border-b-2 py-1.5 text-sm capitalize transition ${value === o.value ? 'border-brand-600 font-medium text-stone-900 dark:text-stone-100' : 'border-transparent text-stone-500 hover:text-stone-900 dark:hover:text-stone-100'}`}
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
      className="w-[min(28rem,calc(100vw-2rem))] rounded-2xl bg-paper p-0 text-stone-900 shadow-2xl backdrop:bg-stone-900/30 backdrop:backdrop-blur-sm dark:bg-stone-900 dark:text-stone-100"
    >
      {open && (
        <div className="p-7">
          <h2 id={titleId} className="text-2xl">
            {title}
          </h2>
          <div className="muted mt-2">{children}</div>
          <div className="mt-6 flex items-center justify-end gap-4">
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
          className="h-2 w-2 animate-bounce rounded-full bg-stone-400"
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
      <span className="text-xs text-stone-500">({left}s left)</span>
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
