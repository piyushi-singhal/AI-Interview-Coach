import { Link } from 'react-router-dom';

import type { Session } from '../types';
import { ScoreBadge } from './ui';
import { formatDate, label } from '../format';

const STATUS_TONE: Record<Session['status'], string> = {
  draft: 'bg-slate-100 text-slate-700 dark:bg-slate-800 dark:text-slate-300',
  ready: 'bg-sky-100 text-sky-800 dark:bg-sky-950 dark:text-sky-300',
  in_progress: 'bg-amber-100 text-amber-800 dark:bg-amber-950 dark:text-amber-300',
  completed: 'bg-emerald-100 text-emerald-800 dark:bg-emerald-950 dark:text-emerald-300',
  abandoned: 'bg-slate-100 text-slate-500 dark:bg-slate-800 dark:text-slate-400',
};

export function StatusBadge({ status }: { status: Session['status'] }) {
  return (
    <span
      className={`rounded-md px-2 py-0.5 text-xs font-medium capitalize ${STATUS_TONE[status]}`}
    >
      {label(status)}
    </span>
  );
}

export function SessionCard({
  session,
  onDelete,
}: {
  session: Session;
  onDelete: (s: Session) => void;
}) {
  return (
    <li className="flex flex-wrap items-center justify-between gap-3 py-3">
      <div className="min-w-0">
        <div className="truncate font-medium">{session.role}</div>
        <div className="text-xs capitalize text-slate-500">
          {session.experience_level} · {session.interview_type} · {formatDate(session.created_at)}
        </div>
      </div>
      <div className="flex items-center gap-2">
        <StatusBadge status={session.status} />
        {session.overall_score !== null && <ScoreBadge score={session.overall_score} />}
        {(session.status === 'in_progress' || session.status === 'ready') && (
          <Link to={`/interview/${session.id}`} className="btn-secondary px-3 py-1">
            Resume
          </Link>
        )}
        {session.status === 'draft' && (
          <Link to={`/new?resume=${session.id}`} className="btn-secondary px-3 py-1">
            Continue setup
          </Link>
        )}
        {(session.status === 'completed' || session.status === 'abandoned') && (
          <Link to={`/report/${session.id}`} className="btn-secondary px-3 py-1">
            View report
          </Link>
        )}
        <button
          type="button"
          className="btn-ghost px-2 py-1 text-rose-600"
          onClick={() => onDelete(session)}
          aria-label={`Delete session ${session.role}`}
        >
          Delete
        </button>
      </div>
    </li>
  );
}
