import { useMutation, useQuery, useQueryClient } from '@tanstack/react-query';
import { useState } from 'react';
import { Link } from 'react-router-dom';

import { CategoryRadar, TrendChart } from '../components/charts';
import { SessionCard } from '../components/SessionCard';
import { useToast } from '../components/Toast';
import { ConfirmDialog, EmptyState, ErrorBanner, Skeleton } from '../components/ui';
import { label } from '../format';
import { api } from '../services/api';
import { useAuth } from '../services/auth';
import { CATEGORY_LABELS } from '../types';
import type { Category, Session } from '../types';

function StatCard({ title, value, hint }: { title: string; value: string; hint?: string }) {
  return (
    <div className="min-w-0 border-t border-stone-300 pt-4 dark:border-stone-700">
      <div className="eyebrow">{title}</div>
      <div className="mt-2 break-words font-display text-xl capitalize leading-tight sm:text-3xl">
        {value}
      </div>
      {hint && <div className="mt-1 text-xs text-stone-500">{hint}</div>}
    </div>
  );
}

export function DashboardPage() {
  const { user } = useAuth();
  const qc = useQueryClient();
  const toast = useToast();
  const sessions = useQuery({
    queryKey: ['sessions', { limit: 50 }],
    queryFn: () => api.listSessions({ limit: 50 }),
  });
  const analytics = useQuery({ queryKey: ['analytics'], queryFn: () => api.analytics() });
  const latest = analytics.data?.sessions.at(-1);
  const latestReport = useQuery({
    queryKey: ['report', latest?.session_id],
    queryFn: () => api.getReport(latest!.session_id),
    enabled: !!latest,
  });
  const [toDelete, setToDelete] = useState<Session | null>(null);
  const del = useMutation({
    mutationFn: (id: string) => api.deleteSession(id),
    onSuccess: () => {
      toast('Session deleted');
      void qc.invalidateQueries({ queryKey: ['sessions'] });
      void qc.invalidateQueries({ queryKey: ['analytics'] });
    },
    onError: (e) => toast(e instanceof Error ? e.message : 'Delete failed', 'error'),
  });

  const completed = sessions.data?.items.filter((s) => s.status === 'completed').length ?? 0;
  const cats = latestReport.data?.category_scores ?? {};
  const best = (Object.entries(cats) as [Category, number][]).sort((a, b) => b[1] - a[1])[0];
  const weakest = analytics.data?.weakest_competencies[0];

  return (
    <div className="space-y-16">
      <div className="flex flex-wrap items-end justify-between gap-6">
        <div>
          <p className="eyebrow mb-3">Dashboard</p>
          <h1>Hi {user?.name.split(' ')[0] ?? 'there'}.</h1>
          <p className="mt-2 max-w-md text-stone-500 dark:text-stone-400">
            Track your practice interviews and where to focus next.
          </p>
        </div>
        <Link to="/new" className="btn-primary">
          New interview
        </Link>
      </div>

      {user?.name === 'Demo User' && (
        <p className="-mt-8 border-l-2 border-amber-400 pl-4 text-sm text-amber-800 dark:text-amber-300">
          You are viewing demo data generated with a fake LLM provider. Scores are illustrative
          only.
        </p>
      )}

      <div className="grid grid-cols-2 gap-x-8 gap-y-10 lg:grid-cols-4">
        <StatCard title="Sessions completed" value={String(completed)} />
        <StatCard
          title="Latest overall score"
          value={latest ? latest.overall_score.toFixed(2) : '—'}
          hint={
            latest?.delta_vs_previous != null
              ? `${latest.delta_vs_previous >= 0 ? '+' : ''}${latest.delta_vs_previous.toFixed(2)} vs previous`
              : undefined
          }
        />
        <StatCard title="Best category (latest)" value={best ? CATEGORY_LABELS[best[0]] : '—'} />
        <StatCard
          title="Weakest competency"
          value={weakest ? label(weakest.competency) : '—'}
          hint={
            weakest
              ? `avg ${weakest.avg_score} over ${weakest.n_questions} questions`
              : 'Needs 2+ answers per competency'
          }
        />
      </div>

      {analytics.error ? (
        <ErrorBanner error={analytics.error} onRetry={() => void analytics.refetch()} />
      ) : null}

      {(analytics.data?.sessions.length ?? 0) > 0 && (
        <div className="grid gap-16 lg:grid-cols-3 lg:gap-12">
          <section className="lg:col-span-2">
            <h2 className="mb-5">Overall score over time</h2>
            <TrendChart points={analytics.data!.sessions} />
          </section>
          <section>
            <h2 className="mb-5">Latest session by category</h2>
            {latestReport.data ? (
              <CategoryRadar scores={latestReport.data.category_scores} />
            ) : (
              <Skeleton className="h-48 w-full" />
            )}
          </section>
        </div>
      )}

      <section>
        <h2>Recent sessions</h2>
        {sessions.isLoading && (
          <div className="mt-3 space-y-2">
            <Skeleton />
            <Skeleton />
            <Skeleton />
          </div>
        )}
        {sessions.error ? (
          <ErrorBanner error={sessions.error} onRetry={() => void sessions.refetch()} />
        ) : null}
        {sessions.data && sessions.data.items.length === 0 && (
          <div className="mt-3">
            <EmptyState
              title="No interviews yet"
              action={
                <Link to="/new" className="btn-primary">
                  Start your first interview
                </Link>
              }
            >
              Pick a role (and optionally paste a job description). You'll get a structured
              interview and an evidence-based report at the end.
            </EmptyState>
          </div>
        )}
        {sessions.data && sessions.data.items.length > 0 && (
          <ul className="mt-2 divide-y divide-stone-200/70 dark:divide-stone-800">
            {sessions.data.items.slice(0, 10).map((s) => (
              <SessionCard key={s.id} session={s} onDelete={setToDelete} />
            ))}
          </ul>
        )}
      </section>

      <ConfirmDialog
        open={toDelete !== null}
        title="Delete this session?"
        danger
        confirmLabel="Delete"
        onCancel={() => setToDelete(null)}
        onConfirm={() => {
          if (toDelete) del.mutate(toDelete.id);
          setToDelete(null);
        }}
      >
        The transcript, evaluations and report for “{toDelete?.role}” will be permanently deleted.
      </ConfirmDialog>
    </div>
  );
}
