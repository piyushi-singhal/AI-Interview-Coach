// Pure formatting helpers shared by components and pages.

export function scoreTone(score: number): string {
  if (score >= 4) return 'text-emerald-700 dark:text-emerald-400';
  if (score >= 3) return 'text-amber-700 dark:text-amber-400';
  return 'text-rose-700 dark:text-rose-400';
}

export function formatDate(iso: string | null | undefined): string {
  if (!iso) return '—';
  return new Date(iso).toLocaleDateString(undefined, {
    year: 'numeric',
    month: 'short',
    day: 'numeric',
  });
}

export function label(s: string): string {
  return s.replace(/_/g, ' ');
}
