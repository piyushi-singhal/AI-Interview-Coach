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
    <div className="card">
      <div className="muted">{title}</div>
      <div className="mt-1 truncate text-2xl font-semibold capitalize">{value}</div>
      {hint && <div className="mt-0.5 text-xs text-slate-500">{hint}</div>}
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
    <div className="space-y-6">
      <div className="flex flex-wrap items-end justify-between gap-3">
        <div>
          <h1 className="text-2xl font-semibold">Hi {user?.name.split(' ')[0] ?? 'there'}</h1>
          <p className="muted">Track your practice interviews and where to focus next.</p>
        </div>
        <Link to="/new" className="btn-primary">
          New interview
        </Link>
      </div>

      {user?.name === 'Demo User' && (
        <p className="rounded-lg bg-amber-50 p-3 text-sm text-amber-900 dark:bg-amber-950 dark:text-amber-200">
          You are viewing demo data generated with a fake LLM provider. Scores are illustrative
          only.
        </p>
      )}

      <div className="grid grid-cols-2 gap-3 lg:grid-cols-4">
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
        <div className="grid gap-4 lg:grid-cols-3">
          <section className="card lg:col-span-2">
            <h2 className="mb-2 font-semibold">Overall score over time</h2>
            <TrendChart points={analytics.data!.sessions} />
          </section>
          <section className="card">
            <h2 className="mb-2 font-semibold">Latest session by category</h2>
            {latestReport.data ? (
              <CategoryRadar scores={latestReport.data.category_scores} />
            ) : (
              <Skeleton className="h-48 w-full" />
            )}
          </section>
        </div>
      )}

      <section className="card">
        <h2 className="font-semibold">Recent sessions</h2>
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
          <ul className="mt-2 divide-y divide-slate-100 dark:divide-slate-800">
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
