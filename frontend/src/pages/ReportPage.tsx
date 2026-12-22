import { useMutation, useQuery, useQueryClient } from '@tanstack/react-query';
import { useState } from 'react';
import { Link, useParams } from 'react-router-dom';

import { CategoryRadar, CompetencyBars } from '../components/charts';
import { ActionPlanList, AnswerCard, CompareTable, EvidenceQuote } from '../components/report';
import { useToast } from '../components/Toast';
import {
  ConfirmDialog,
  DisclaimerNote,
  ErrorBanner,
  ScoreBadge,
  ScoreRing,
  Skeleton,
} from '../components/ui';
import { formatDate } from '../format';
import { usePublicConfig } from '../hooks/usePublicConfig';
import { ApiError, api } from '../services/api';
import type { Report } from '../types';

function Section({ title, children }: { title: string; children: React.ReactNode }) {
  return (
    <section className="card">
      <h2 className="mb-3 font-semibold">{title}</h2>
      {children}
    </section>
  );
}

async function loadOrCreate(id: string): Promise<Report> {
  try {
    return await api.getReport(id);
  } catch (e) {
    if (e instanceof ApiError && e.status === 404) return api.createReport(id);
    throw e;
  }
}

export function ReportPage() {
  const { sessionId = '' } = useParams();
  const qc = useQueryClient();
  const toast = useToast();
  const { data: config } = usePublicConfig();
  const [confirmRegen, setConfirmRegen] = useState(false);
  const session = useQuery({
    queryKey: ['session', sessionId],
    queryFn: () => api.getSession(sessionId),
  });
  const report = useQuery({
    queryKey: ['report', sessionId],
    queryFn: () => loadOrCreate(sessionId),
    retry: false,
  });
  const turns = useQuery({
    queryKey: ['turns', sessionId],
    queryFn: () => api.turns(sessionId),
    enabled: report.isSuccess,
  });
  const previous = useQuery({
    queryKey: ['report-prev', sessionId],
    queryFn: () => api.previousReport(sessionId),
    enabled: report.isSuccess,
  });
  const prompts = useQuery({ queryKey: ['prompts'], queryFn: api.prompts, staleTime: Infinity });
  const regen = useMutation({
    mutationFn: () => api.createReport(sessionId, true),
    onSuccess: (r) => {
      qc.setQueryData(['report', sessionId], r);
      toast('Report regenerated');
    },
    onError: (e) => toast(e instanceof Error ? e.message : 'Could not regenerate', 'error'),
  });

  if (report.isLoading || session.isLoading) {
    return (
      <div className="space-y-4" role="status" aria-label="Preparing your report">
        <p className="muted">Preparing your report…</p>
        <Skeleton className="h-32 w-full" />
        <Skeleton className="h-64 w-full" />
      </div>
    );
  }
  if (report.error || !report.data) {
    const noEvals = report.error instanceof ApiError && report.error.code === 'no_evaluations';
    return (
      <div className="space-y-3">
        <ErrorBanner
          error={
            noEvals
              ? new Error('No answers were evaluated in this session, so there is no report.')
              : report.error
          }
          onRetry={noEvals ? undefined : () => void report.refetch()}
        />
        <Link to="/" className="btn-secondary">
          Back to dashboard
        </Link>
      </div>
    );
  }

  const r = report.data;
  const s = session.data;
  const items = turns.data?.items ?? [];
  const sttUsed = Array.from(new Set(items.map((t) => t.stt_provider).filter(Boolean)));
  const voiceUsed = items.some((t) => t.input_mode === 'voice');
  const variant = s?.config.evaluator_variant;
  const activePrompts = prompts.data?.items.filter(
    (p) =>
      !p.name.startsWith('judge') &&
      (!p.name.startsWith('evaluator') || p.name === `evaluator.${variant}`),
  );

  return (
    <div className="mx-auto max-w-4xl space-y-5">
      <header className="card flex flex-wrap items-center gap-6">
        <ScoreRing score={r.overall_score} />
        <div className="min-w-0 flex-1 space-y-1">
          <h1 className="text-2xl font-semibold">{s?.role ?? 'Interview report'}</h1>
          <p className="text-sm capitalize text-slate-500">
            {s ? `${s.experience_level} · ${s.interview_type} · ${s.difficulty} · ` : ''}
            {formatDate(s?.ended_at ?? r.created_at)}
          </p>
          <p className="text-sm">
            {r.coverage.answered} of {r.coverage.planned} questions answered
          </p>
          <p className="text-xs text-slate-500">
            Overall score is a practice signal, not an assessment.
          </p>
        </div>
        <div className="no-print flex flex-wrap gap-2">
          <button
            type="button"
            className="btn-secondary"
            onClick={() => setConfirmRegen(true)}
            disabled={regen.isPending}
          >
            {regen.isPending ? 'Regenerating…' : 'Regenerate'}
          </button>
          <button type="button" className="btn-secondary" onClick={() => window.print()}>
            Print / Save PDF
          </button>
          <Link to="/new" className="btn-primary">
            New interview
          </Link>
        </div>
      </header>

      <div className="grid gap-5 md:grid-cols-2">
        <Section title="Category breakdown">
          <CategoryRadar scores={r.category_scores} />
        </Section>
        <Section title="Role-specific competencies">
          <CompetencyBars items={r.competency_scores} />
        </Section>
      </div>

      <Section title="Summary">
        <p className="text-sm leading-relaxed">{r.summary}</p>
      </Section>

      {r.strongest_answers.length > 0 && (
        <Section title="Strongest answers">
          <div className="grid gap-3 md:grid-cols-2">
            {r.strongest_answers.map((a) => (
              <AnswerCard key={a.question_id} answer={a} />
            ))}
          </div>
        </Section>
      )}
      {r.weakest_answers.length > 0 && (
        <Section title="Answers to work on">
          <div className="grid gap-3 md:grid-cols-2">
            {r.weakest_answers.map((a) => (
              <AnswerCard key={a.question_id} answer={a} showImprovement />
            ))}
          </div>
        </Section>
      )}

      <Section title="Repeated gaps">
        {r.repeated_gaps.length ? (
          <ul className="space-y-1 text-sm">
            {r.repeated_gaps.map((g) => (
              <li key={g.gap}>
                {g.gap}{' '}
                <span className="text-slate-500">(questions {g.question_numbers.join(', ')})</span>
              </li>
            ))}
          </ul>
        ) : (
          <p className="muted">No gap appeared in more than one question.</p>
        )}
      </Section>

      <div className="grid gap-5 md:grid-cols-2">
        <Section title="Strengths">
          <ul className="list-disc space-y-1 pl-5 text-sm">
            {r.strengths.map((x) => (
              <li key={x}>{x}</li>
            ))}
          </ul>
        </Section>
        <Section title="Improvement areas">
          <ul className="list-disc space-y-1 pl-5 text-sm">
            {r.improvement_areas.map((x) => (
              <li key={x}>{x}</li>
            ))}
          </ul>
        </Section>
      </div>

      <Section title="Action plan">
        <ActionPlanList items={r.action_plan} storageKey={`aic.plan.${sessionId}`} />
      </Section>

      <Section title="Suggested practice questions">
        <ul className="space-y-2">
          {r.practice_questions.map((q) => (
            <li key={q} className="flex items-start justify-between gap-3 text-sm">
              <span>{q}</span>
              <button
                type="button"
                className="btn-ghost no-print shrink-0 px-2 py-1 text-xs"
                onClick={() => {
                  void navigator.clipboard?.writeText(q).then(() => toast('Copied to clipboard'));
                }}
              >
                Copy
              </button>
            </li>
          ))}
        </ul>
      </Section>

      <section className="card">
        <details>
          <summary className="cursor-pointer font-semibold">Full transcript</summary>
          <ol className="mt-4 space-y-4">
            {items.map((t) => (
              <li
                key={t.turn_id}
                className="space-y-2 border-t border-slate-100 pt-3 text-sm dark:border-slate-800"
              >
                <p>
                  <span className="font-medium">
                    Interviewer{t.is_follow_up ? ' (follow-up)' : ''}:{' '}
                  </span>
                  {t.interviewer_text}
                </p>
                {t.candidate_text !== null && (
                  <p>
                    <span className="font-medium">
                      You{t.input_mode === 'voice' ? ' (voice)' : ''}:{' '}
                    </span>
                    {t.candidate_text}
                  </p>
                )}
                {t.evaluation && (
                  <div className="space-y-1 rounded-lg bg-slate-50 p-3 dark:bg-slate-800/50">
                    <div className="flex flex-wrap items-center gap-2">
                      <ScoreBadge score={t.evaluation.score} />
                      <span className="text-xs text-slate-500">
                        communication {t.evaluation.communication_score}/5
                      </span>
                      {t.evaluation.flags.map((f) => (
                        <span key={f} className="chip">
                          {f.replace(/_/g, ' ')}
                        </span>
                      ))}
                    </div>
                    {t.evaluation.evidence.map((e) => (
                      <EvidenceQuote key={e} text={e} />
                    ))}
                    {t.evaluation.gaps.length > 0 && (
                      <p className="text-xs">Gaps: {t.evaluation.gaps.join('; ')}</p>
                    )}
                  </div>
                )}
              </li>
            ))}
          </ol>
        </details>
      </section>

      {previous.data?.previous && (
        <Section title="Compare with previous attempt">
          <p className="muted mb-2">
            Previous attempt for the same role on {formatDate(previous.data.previous.created_at)}.
          </p>
          <CompareTable
            current={{ ...r.category_scores, overall: r.overall_score }}
            previous={{
              ...previous.data.previous.category_scores,
              overall: previous.data.previous.overall_score,
            }}
          />
        </Section>
      )}

      <footer className="space-y-2 border-t border-slate-200 pt-4 text-xs text-slate-500 dark:border-slate-800">
        <DisclaimerNote text={r.disclaimer} />
        {activePrompts && (
          <p>
            Prompt versions: {activePrompts.map((p) => `${p.name} v${p.version}`).join(', ')}.
            Evaluator variant: {variant?.replace('_', '-')}.
          </p>
        )}
        <p>
          Voice:{' '}
          {voiceUsed
            ? `speech-to-text via ${sttUsed.map((p) => (p === 'browser' ? 'Browser Web Speech API' : `OpenAI speech-to-text${config?.stt_model ? `, model ${config.stt_model}` : ''}`)).join(' and ') || 'unknown'}`
            : 'not used (text answers)'}
          {s?.config.tts_enabled
            ? '; questions read aloud with the browser speech synthesis API.'
            : '.'}
        </p>
      </footer>

      <ConfirmDialog
        open={confirmRegen}
        title="Regenerate this report?"
        confirmLabel="Regenerate"
        onCancel={() => setConfirmRegen(false)}
        onConfirm={() => {
          setConfirmRegen(false);
          regen.mutate();
        }}
      >
        Scores are recomputed from the stored evaluations; the narrative text is rewritten by the
        model.
      </ConfirmDialog>
    </div>
  );
}
