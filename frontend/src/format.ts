// Pure formatting helpers shared by components and pages.

export function scoreTone(score: number): string {
  if (score >= 4)
    return 'bg-emerald-100 text-emerald-800 dark:bg-emerald-950 dark:text-emerald-300';
  if (score >= 3) return 'bg-amber-100 text-amber-800 dark:bg-amber-950 dark:text-amber-300';
  return 'bg-rose-100 text-rose-800 dark:bg-rose-950 dark:text-rose-300';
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
