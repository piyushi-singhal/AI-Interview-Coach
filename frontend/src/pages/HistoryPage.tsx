import { useQueries, useQuery } from '@tanstack/react-query';
import { useMemo, useState } from 'react';
import { Link } from 'react-router-dom';

import { CompareTable } from '../components/report';
import { StatusBadge } from '../components/SessionCard';
import { EmptyState, ErrorBanner, ScoreBadge, Skeleton } from '../components/ui';
import { formatDate } from '../format';
import { api } from '../services/api';
import type { Session, SessionStatus } from '../types';

type SortKey = 'created_at' | 'role' | 'overall_score';

export function HistoryPage() {
  const [roleFilter, setRoleFilter] = useState('');
  const [statusFilter, setStatusFilter] = useState<SessionStatus | ''>('');
  const [sort, setSort] = useState<{ key: SortKey; dir: 1 | -1 }>({ key: 'created_at', dir: -1 });
  const [selected, setSelected] = useState<string[]>([]);
  const sessions = useQuery({
    queryKey: ['sessions', { status: statusFilter, limit: 100 }],
    queryFn: () => api.listSessions({ status: statusFilter || undefined, limit: 100 }),
  });

  const rows = useMemo(() => {
    const items = (sessions.data?.items ?? []).filter((s) =>
      s.role.toLowerCase().includes(roleFilter.toLowerCase()),
    );
    return [...items].sort((a, b) => {
      const av = a[sort.key] ?? -1;
      const bv = b[sort.key] ?? -1;
      return (av < bv ? -1 : av > bv ? 1 : 0) * sort.dir;
    });
  }, [sessions.data, roleFilter, sort]);

  const reports = useQueries({
    queries: selected.map((id) => ({ queryKey: ['report', id], queryFn: () => api.getReport(id) })),
  });
  const [older, newer] = useMemo(() => {
    const pair = selected
      .map((id, i) => ({ s: rows.find((r) => r.id === id), r: reports[i]?.data }))
      .filter((x): x is { s: Session; r: NonNullable<typeof x.r> } => !!x.s && !!x.r)
      .sort((a, b) => a.s.created_at.localeCompare(b.s.created_at));
    return [pair[0], pair[1]];
  }, [selected, rows, reports]);

  const toggle = (id: string) =>
    setSelected((prev) =>
      prev.includes(id) ? prev.filter((x) => x !== id) : [...prev.slice(-1), id],
    );
  const header = (key: SortKey, text: string) => (
    <th
      scope="col"
      className="pb-2 font-medium"
      aria-sort={sort.key === key ? (sort.dir === 1 ? 'ascending' : 'descending') : 'none'}
    >
      <button
        type="button"
        className="hover:underline"
        onClick={() => setSort((s) => ({ key, dir: s.key === key ? (-s.dir as 1 | -1) : -1 }))}
      >
        {text} {sort.key === key ? (sort.dir === 1 ? '↑' : '↓') : ''}
      </button>
    </th>
  );

  return (
    <div className="space-y-5">
      <h1 className="text-2xl font-semibold">History</h1>
      <div className="flex flex-wrap gap-3">
        <input
          className="input max-w-xs"
          placeholder="Filter by role"
          aria-label="Filter by role"
          value={roleFilter}
          onChange={(e) => setRoleFilter(e.target.value)}
        />
        <select
          className="input max-w-[12rem]"
          aria-label="Filter by status"
          value={statusFilter}
          onChange={(e) => setStatusFilter(e.target.value as SessionStatus | '')}
        >
          <option value="">All statuses</option>
          {(['draft', 'ready', 'in_progress', 'completed', 'abandoned'] as const).map((s) => (
            <option key={s} value={s}>
              {s.replace('_', ' ')}
            </option>
          ))}
        </select>
      </div>

      {sessions.isLoading && <Skeleton className="h-40 w-full" />}
      {sessions.error ? (
        <ErrorBanner error={sessions.error} onRetry={() => void sessions.refetch()} />
      ) : null}
      {sessions.data && rows.length === 0 && <EmptyState title="No sessions match these filters" />}

      {rows.length > 0 && (
        <div className="card overflow-x-auto p-0">
          <table className="w-full min-w-[640px] text-sm">
            <thead>
              <tr className="text-left text-xs text-slate-500">
                <th scope="col" className="px-4 pb-2 pt-4 font-medium">
                  <span className="sr-only">Select to compare</span>
                </th>
                {header('role', 'Role')}
                <th scope="col" className="pb-2 font-medium">
                  Type
                </th>
                {header('created_at', 'Date')}
                <th scope="col" className="pb-2 font-medium">
                  Status
                </th>
                {header('overall_score', 'Score')}
                <th scope="col" className="pb-2" />
              </tr>
            </thead>
            <tbody>
              {rows.map((s) => (
                <tr key={s.id} className="border-t border-slate-100 dark:border-slate-800">
                  <td className="px-4 py-2">
                    <input
                      type="checkbox"
                      className="h-4 w-4 accent-brand-600"
                      aria-label={`Compare ${s.role} from ${formatDate(s.created_at)}`}
                      disabled={!s.has_report}
                      checked={selected.includes(s.id)}
                      onChange={() => toggle(s.id)}
                    />
                  </td>
                  <td className="py-2 font-medium">{s.role}</td>
                  <td className="py-2 capitalize">{s.interview_type}</td>
                  <td className="py-2">{formatDate(s.created_at)}</td>
                  <td className="py-2">
                    <StatusBadge status={s.status} />
                  </td>
                  <td className="py-2">
                    {s.overall_score !== null ? <ScoreBadge score={s.overall_score} /> : '—'}
                  </td>
                  <td className="py-2 pr-4 text-right">
                    {s.has_report ? (
                      <Link className="text-brand-600 hover:underline" to={`/report/${s.id}`}>
                        Report
                      </Link>
                    ) : s.status === 'in_progress' || s.status === 'ready' ? (
                      <Link className="text-brand-600 hover:underline" to={`/interview/${s.id}`}>
                        Resume
                      </Link>
                    ) : null}
                  </td>
                </tr>
              ))}
            </tbody>
          </table>
        </div>
      )}

      <section className="card">
        <h2 className="mb-2 font-semibold">Compare two attempts</h2>
        {older && newer ? (
          <>
            <p className="muted mb-3">
              {older.s.role} ({formatDate(older.s.created_at)}) → {newer.s.role} (
              {formatDate(newer.s.created_at)})
            </p>
            <CompareTable
              previous={{ ...older.r.category_scores, overall: older.r.overall_score }}
              current={{ ...newer.r.category_scores, overall: newer.r.overall_score }}
            />
          </>
        ) : (
          <p className="muted">
            Select two sessions with reports to see category and overall deltas.
          </p>
        )}
      </section>
    </div>
  );
}
