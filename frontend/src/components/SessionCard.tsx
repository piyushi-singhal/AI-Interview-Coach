import { Link } from 'react-router-dom';

import type { Session } from '../types';
import { ScoreBadge } from './ui';
import { formatDate, label } from '../format';

const STATUS_TONE: Record<Session['status'], string> = {
  draft: 'bg-stone-400',
  ready: 'bg-sky-500',
  in_progress: 'bg-amber-500',
  completed: 'bg-emerald-500',
  abandoned: 'bg-stone-300 dark:bg-stone-600',
};

export function StatusBadge({ status }: { status: Session['status'] }) {
  return (
    <span className="inline-flex items-center gap-1.5 text-xs capitalize text-stone-600 dark:text-stone-300">
      <span aria-hidden className={`h-1.5 w-1.5 rounded-full ${STATUS_TONE[status]}`} />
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
    <li className="group flex flex-wrap items-center justify-between gap-x-6 gap-y-2 py-5">
      <div className="min-w-0">
        <div className="truncate font-display text-xl">{session.role}</div>
        <div className="mt-0.5 text-xs capitalize text-stone-500">
          {session.experience_level} · {session.interview_type} · {formatDate(session.created_at)}
        </div>
      </div>
      <div className="flex items-center gap-4">
        <StatusBadge status={session.status} />
        {session.overall_score !== null && <ScoreBadge score={session.overall_score} />}
        {(session.status === 'in_progress' || session.status === 'ready') && (
          <Link to={`/interview/${session.id}`} className="btn-secondary">
            Resume
          </Link>
        )}
        {session.status === 'draft' && (
          <Link to={`/new?resume=${session.id}`} className="btn-secondary">
            Continue setup
          </Link>
        )}
        {(session.status === 'completed' || session.status === 'abandoned') && (
          <Link to={`/report/${session.id}`} className="btn-secondary">
            View report
          </Link>
        )}
        <button
          type="button"
          className="btn-ghost px-0 text-stone-400 opacity-100 hover:text-rose-600 sm:opacity-0 sm:focus-visible:opacity-100 sm:group-hover:opacity-100"
          onClick={() => onDelete(session)}
          aria-label={`Delete session ${session.role}`}
        >
          Delete
        </button>
      </div>
    </li>
  );
}
