import { useState } from 'react';

import { CATEGORY_LABELS } from '../types';
import type { AnswerRef, Category } from '../types';
import { ScoreBadge } from './ui';

export function EvidenceQuote({ text }: { text: string }) {
  return (
    <blockquote className="border-l-2 border-brand-500 py-0.5 pl-4 font-display text-base italic text-stone-700 dark:text-stone-300">
      “{text}”
    </blockquote>
  );
}

export function AnswerCard({
  answer,
  showImprovement,
}: {
  answer: AnswerRef;
  showImprovement?: boolean;
}) {
  return (
    <article className="space-y-3">
      <div className="flex items-start justify-between gap-4">
        <h4 className="text-[15px] font-medium leading-snug">
          Q{answer.question_number}. {answer.question}
        </h4>
        <ScoreBadge score={answer.score} />
      </div>
      {answer.evidence.length > 0 ? (
        answer.evidence.map((e) => <EvidenceQuote key={e} text={e} />)
      ) : (
        <p className="muted">No verifiable quotes were found for this answer.</p>
      )}
      {showImprovement && answer.suggested_improvement && (
        <p className="text-sm">
          <span className="font-medium">Try next time: </span>
          {answer.suggested_improvement}
        </p>
      )}
    </article>
  );
}

export function ActionPlanList({ items, storageKey }: { items: string[]; storageKey: string }) {
  const [done, setDone] = useState<Record<number, boolean>>(() => {
    try {
      return JSON.parse(localStorage.getItem(storageKey) ?? '{}') as Record<number, boolean>;
    } catch {
      return {};
    }
  });
  const toggle = (i: number) => {
    const next = { ...done, [i]: !done[i] };
    setDone(next);
    try {
      localStorage.setItem(storageKey, JSON.stringify(next));
    } catch {
      // ignore
    }
  };
  return (
    <ul className="space-y-2">
      {items.map((item, i) => (
        <li key={i}>
          <label className="flex cursor-pointer items-start gap-2 text-sm">
            <input
              type="checkbox"
              className="mt-0.5 h-4 w-4 accent-brand-600"
              checked={!!done[i]}
              onChange={() => toggle(i)}
            />
            <span className={done[i] ? 'text-stone-400 line-through' : ''}>{item}</span>
          </label>
        </li>
      ))}
    </ul>
  );
}

export function CompareTable({
  current,
  previous,
}: {
  current: Partial<Record<Category, number>> & { overall?: number };
  previous: Partial<Record<Category, number>> & { overall?: number };
}) {
  const rows: { key: string; label: string }[] = [
    { key: 'overall', label: 'Overall' },
    ...(Object.keys(CATEGORY_LABELS) as Category[]).map((c) => ({
      key: c,
      label: CATEGORY_LABELS[c],
    })),
  ];
  return (
    <table className="w-full text-sm">
      <thead>
        <tr className="text-left text-xs text-stone-500">
          <th className="pb-2 font-medium">Area</th>
          <th className="pb-2 text-right font-medium">Before</th>
          <th className="pb-2 text-right font-medium">Now</th>
          <th className="pb-2 text-right font-medium">Change</th>
        </tr>
      </thead>
      <tbody>
        {rows.map(({ key, label }) => {
          const a = (previous as Record<string, number | undefined>)[key];
          const b = (current as Record<string, number | undefined>)[key];
          if (a === undefined && b === undefined) return null;
          const delta = a !== undefined && b !== undefined ? b - a : null;
          return (
            <tr key={key} className="border-t border-stone-200/70 dark:border-stone-800">
              <td className="py-1.5">{label}</td>
              <td className="py-1.5 text-right tabular-nums">{a?.toFixed(2) ?? '—'}</td>
              <td className="py-1.5 text-right tabular-nums">{b?.toFixed(2) ?? '—'}</td>
              <td
                className={`py-1.5 text-right tabular-nums ${delta === null ? '' : delta > 0 ? 'text-emerald-600' : delta < 0 ? 'text-rose-600' : ''}`}
              >
                {delta === null
                  ? '—'
                  : `${delta > 0 ? '▲' : delta < 0 ? '▼' : '•'} ${Math.abs(delta).toFixed(2)}`}
              </td>
            </tr>
          );
        })}
      </tbody>
    </table>
  );
}
