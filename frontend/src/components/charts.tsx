// Charts always ship with a text table so the data is accessible (Spec §16.7).
import {
  Bar,
  BarChart,
  CartesianGrid,
  Line,
  LineChart,
  PolarAngleAxis,
  PolarGrid,
  PolarRadiusAxis,
  Radar,
  RadarChart,
  ResponsiveContainer,
  Tooltip,
  XAxis,
  YAxis,
} from 'recharts';

import { CATEGORY_LABELS } from '../types';
import type { Category, CompetencyScore } from '../types';
import { ScoreBadge } from './ui';
import { formatDate } from '../format';

const BRAND = '#4f46e5';

export function CategoryRadar({ scores }: { scores: Partial<Record<Category, number>> }) {
  const data = (Object.keys(CATEGORY_LABELS) as Category[])
    .filter((c) => scores[c] !== undefined)
    .map((c) => ({ category: CATEGORY_LABELS[c], score: scores[c] ?? 0 }));
  return (
    <figure>
      <div className="hidden h-64 sm:block" aria-hidden>
        <ResponsiveContainer>
          <RadarChart data={data} outerRadius="62%" margin={{ left: 24, right: 24 }}>
            <PolarGrid />
            <PolarAngleAxis dataKey="category" tick={{ fontSize: 11 }} />
            <PolarRadiusAxis domain={[0, 5]} tick={false} axisLine={false} />
            <Radar
              isAnimationActive={false}
              dataKey="score"
              stroke={BRAND}
              fill={BRAND}
              fillOpacity={0.3}
            />
          </RadarChart>
        </ResponsiveContainer>
      </div>
      <div className="h-48 sm:hidden" aria-hidden>
        <ResponsiveContainer>
          <BarChart data={data} layout="vertical" margin={{ left: 20 }}>
            <XAxis type="number" domain={[0, 5]} />
            <YAxis type="category" dataKey="category" width={110} tick={{ fontSize: 12 }} />
            <Bar isAnimationActive={false} dataKey="score" fill={BRAND} radius={4} />
          </BarChart>
        </ResponsiveContainer>
      </div>
      <table className="mt-2 w-full text-sm">
        <caption className="sr-only">Category scores</caption>
        <tbody>
          {data.map((d) => (
            <tr key={d.category} className="border-t border-stone-200/70 dark:border-stone-800">
              <th scope="row" className="py-1.5 text-left font-normal">
                {d.category}
              </th>
              <td className="py-1.5 text-right">
                <ScoreBadge score={d.score} />
              </td>
            </tr>
          ))}
        </tbody>
      </table>
    </figure>
  );
}

export function CompetencyBars({ items }: { items: CompetencyScore[] }) {
  const sorted = [...items].sort((a, b) => a.score - b.score);
  return (
    <table className="w-full text-sm">
      <caption className="sr-only">Competency scores, weakest first</caption>
      <thead>
        <tr className="text-left text-xs text-stone-500">
          <th className="pb-2 font-medium">Competency</th>
          <th className="pb-2 font-medium">Score</th>
          <th className="pb-2 text-right font-medium">Questions</th>
        </tr>
      </thead>
      <tbody>
        {sorted.map((c) => (
          <tr key={c.competency} className="border-t border-stone-200/70 dark:border-stone-800">
            <td className="py-2 pr-3">
              <div className="font-medium">{c.name}</div>
              <div className="text-xs text-stone-500">{CATEGORY_LABELS[c.category]}</div>
            </td>
            <td className="w-1/2 py-2">
              <div className="flex items-center gap-2">
                <div className="h-2 flex-1 rounded-full bg-stone-100 dark:bg-stone-800" aria-hidden>
                  <div
                    className="h-2 rounded-full bg-brand-600"
                    style={{ width: `${(c.score / 5) * 100}%` }}
                  />
                </div>
                <span className="w-10 text-right tabular-nums">{c.score.toFixed(2)}</span>
              </div>
            </td>
            <td className="py-2 text-right tabular-nums">{c.n_questions}</td>
          </tr>
        ))}
      </tbody>
    </table>
  );
}

export function TrendChart({
  points,
}: {
  points: { ended_at: string | null; overall_score: number; role: string }[];
}) {
  const data = points.map((p) => ({
    date: formatDate(p.ended_at),
    score: p.overall_score,
    role: p.role,
  }));
  return (
    <figure>
      <div className="h-56" aria-hidden>
        <ResponsiveContainer>
          <LineChart data={data} margin={{ top: 10, right: 10, left: -20 }}>
            <CartesianGrid strokeDasharray="3 3" stroke="#94a3b833" />
            <XAxis dataKey="date" tick={{ fontSize: 11 }} />
            <YAxis domain={[1, 5]} tickCount={5} tick={{ fontSize: 11 }} />
            <Tooltip />
            <Line
              isAnimationActive={false}
              type="monotone"
              dataKey="score"
              stroke={BRAND}
              strokeWidth={2}
              dot
            />
          </LineChart>
        </ResponsiveContainer>
      </div>
      <details className="mt-2 text-sm">
        <summary className="cursor-pointer text-stone-500">Show data table</summary>
        <table className="mt-2 w-full">
          <tbody>
            {data.map((d, i) => (
              <tr key={i} className="border-t border-stone-200/70 dark:border-stone-800">
                <td className="py-1">{d.date}</td>
                <td className="py-1">{d.role}</td>
                <td className="py-1 text-right tabular-nums">{d.score.toFixed(2)}</td>
              </tr>
            ))}
          </tbody>
        </table>
      </details>
    </figure>
  );
}
