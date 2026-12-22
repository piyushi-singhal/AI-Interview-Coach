// Read-only benchmark results (Spec §16.3). Never shows placeholder numbers.
import { useQuery } from '@tanstack/react-query';

import { DisclaimerNote, EmptyState, ErrorBanner, Skeleton } from '../components/ui';
import { formatDate } from '../format';
import { api } from '../services/api';
import type { EvaluationRun } from '../types';

const KEY_METRICS: { key: string; label: string; pct?: boolean }[] = [
  { key: 'evaluation_agreement_strict', label: 'Agreement (strict)', pct: true },
  { key: 'evaluation_agreement_tolerant', label: 'Agreement (±1)', pct: true },
  { key: 'score_mae', label: 'Score MAE' },
  { key: 'unsupported_claim_rate', label: 'Unsupported claims', pct: true },
  { key: 'schema_validity_first_pass', label: 'Schema valid (1st try)', pct: true },
  { key: 'consistency_range_le1', label: 'Consistency (range ≤1)', pct: true },
  { key: 'latency_p95_ms', label: 'Latency p95 (ms)' },
];

function fmt(v: number | null | undefined, pct?: boolean): string {
  if (v === null || v === undefined) return 'n/a';
  return pct ? `${(v * 100).toFixed(1)}%` : v.toFixed(2);
}

function latestVariantPair(runs: EvaluationRun[]): [EvaluationRun, EvaluationRun] | null {
  for (const a of runs) {
    const b = runs.find(
      (r) =>
        r.id !== a.id &&
        r.dataset_version === a.dataset_version &&
        r.model === a.model &&
        r.evaluator_variant &&
        a.evaluator_variant &&
        r.evaluator_variant !== a.evaluator_variant,
    );
    if (b) return a.evaluator_variant === 'zero_shot' ? [a, b] : [b, a];
  }
  return null;
}

export function EvaluationPage() {
  const runs = useQuery({ queryKey: ['evaluation-runs'], queryFn: () => api.evaluationRuns(20) });
  const items = runs.data?.items ?? [];
  const pair = latestVariantPair(items);

  return (
    <div className="space-y-5">
      <div>
        <h1 className="text-2xl font-semibold">Evaluation</h1>
        <p className="muted">
          Benchmark runs of the evaluator, planner and follow-up pipelines against fixed, versioned
          datasets.
        </p>
      </div>
      {runs.isLoading && <Skeleton className="h-40 w-full" />}
      {runs.error ? <ErrorBanner error={runs.error} onRetry={() => void runs.refetch()} /> : null}
      {runs.data && items.length === 0 && (
        <EmptyState title="No benchmark runs yet">
          Run{' '}
          <code className="rounded bg-slate-100 px-1 dark:bg-slate-800">
            make benchmark ARGS="--suite evaluator --save-db"
          </code>{' '}
          to record one.
        </EmptyState>
      )}

      {pair && (
        <section className="card">
          <h2 className="mb-1 font-semibold">Zero-shot vs few-shot</h2>
          <p className="muted mb-3">
            {pair[0].dataset_version} · {pair[0].provider}/{pair[0].model}
          </p>
          <table className="w-full text-sm">
            <thead>
              <tr className="text-left text-xs text-slate-500">
                <th className="pb-2 font-medium">Metric</th>
                <th className="pb-2 text-right font-medium">Zero-shot</th>
                <th className="pb-2 text-right font-medium">Few-shot</th>
              </tr>
            </thead>
            <tbody>
              {KEY_METRICS.map((m) => (
                <tr key={m.key} className="border-t border-slate-100 dark:border-slate-800">
                  <td className="py-1.5">{m.label}</td>
                  <td className="py-1.5 text-right tabular-nums">
                    {fmt(pair[0].metrics[m.key], m.pct)}
                  </td>
                  <td className="py-1.5 text-right tabular-nums">
                    {fmt(pair[1].metrics[m.key], m.pct)}
                  </td>
                </tr>
              ))}
            </tbody>
          </table>
        </section>
      )}

      {items.length > 0 && (
        <div className="card overflow-x-auto p-0">
          <table className="w-full min-w-[800px] text-sm">
            <thead>
              <tr className="text-left text-xs text-slate-500">
                {[
                  'Date',
                  'Dataset',
                  'Provider / model',
                  'Variant',
                  'Prompts',
                  ...KEY_METRICS.slice(0, 4).map((m) => m.label),
                  'Gate',
                ].map((h) => (
                  <th key={h} scope="col" className="px-3 pb-2 pt-4 font-medium">
                    {h}
                  </th>
                ))}
              </tr>
            </thead>
            <tbody>
              {items.map((r) => (
                <tr
                  key={r.id}
                  className="border-t border-slate-100 align-top dark:border-slate-800"
                >
                  <td className="px-3 py-2">{formatDate(r.run_at)}</td>
                  <td className="px-3 py-2">{r.dataset_version}</td>
                  <td className="px-3 py-2">
                    {r.provider}/{r.model}
                    {r.provider === 'fake' && (
                      <div className="text-xs text-amber-600">
                        plumbing check, not a model result
                      </div>
                    )}
                  </td>
                  <td className="px-3 py-2">{r.evaluator_variant ?? '—'}</td>
                  <td className="px-3 py-2 text-xs">
                    {Object.entries(r.prompt_versions)
                      .filter(([n]) => n.startsWith('evaluator') || n.startsWith('planner'))
                      .map(([n, v]) => `${n}@${v}`)
                      .join(', ')}
                  </td>
                  {KEY_METRICS.slice(0, 4).map((m) => (
                    <td key={m.key} className="px-3 py-2 tabular-nums">
                      {fmt(r.metrics[m.key], m.pct)}
                    </td>
                  ))}
                  <td className="px-3 py-2">
                    {r.thresholds_passed === null
                      ? '—'
                      : r.thresholds_passed
                        ? '✔ pass'
                        : '✖ fail'}
                  </td>
                </tr>
              ))}
            </tbody>
          </table>
        </div>
      )}

      <footer className="space-y-1 text-xs text-slate-500">
        <p>
          All numbers come from stored benchmark-harness runs (see the evaluation methodology in the
          README). LLM-judged metrics are labelled as such and carry judge bias.
        </p>
        <DisclaimerNote />
      </footer>
    </div>
  );
}
