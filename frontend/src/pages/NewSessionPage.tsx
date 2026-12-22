import { zodResolver } from '@hookform/resolvers/zod';
import { useCallback, useEffect, useState } from 'react';
import { Controller, useForm } from 'react-hook-form';
import { useNavigate, useSearchParams } from 'react-router-dom';
import { z } from 'zod';

import { ErrorBanner, FormField, SegmentedControl, Spinner, Stepper } from '../components/ui';
import { label } from '../format';
import { usePublicConfig } from '../hooks/usePublicConfig';
import { api } from '../services/api';
import { CATEGORY_LABELS, DIFFICULTIES, EXPERIENCE_LEVELS, INTERVIEW_TYPES } from '../types';
import type { BlueprintSummary, RoleProfile, SessionCreate } from '../types';

const schema = z.object({
  role: z.string().trim().min(2, 'Enter a role of at least 2 characters').max(120),
  experience_level: z.enum(['intern', 'junior', 'mid', 'senior', 'lead']),
  interview_type: z.enum(['technical', 'behavioral', 'situational', 'mixed']),
  difficulty: z.enum(['easy', 'medium', 'hard']),
  jd_text: z.string().max(8000, 'Job description must be at most 8000 characters'),
  num_questions: z.number().int().min(4).max(12),
  max_follow_ups_per_question: z.number().int().min(0).max(3),
  evaluator_variant: z.enum(['default', 'zero_shot', 'few_shot']),
  voice_enabled: z.boolean(),
  tts_enabled: z.boolean(),
});
type FormValues = z.infer<typeof schema>;

type StepState = 'pending' | 'running' | 'done' | 'error';
const STEP_LABELS = ['Creating session', 'Analysing role', 'Building interview plan'];

export function NewSessionPage() {
  const navigate = useNavigate();
  const [params] = useSearchParams();
  const { data: config } = usePublicConfig();
  const maxJd = config?.max_jd_chars ?? 8000;
  const [step, setStep] = useState(0);
  const [sessionId, setSessionId] = useState<string | null>(params.get('resume'));
  const [progress, setProgress] = useState<StepState[]>(['pending', 'pending', 'pending']);
  const [error, setError] = useState<unknown>(null);
  const [profile, setProfile] = useState<RoleProfile | null>(null);
  const [summary, setSummary] = useState<BlueprintSummary | null>(null);
  const [starting, setStarting] = useState(false);
  const [values, setValues] = useState<FormValues | null>(null);

  const {
    register,
    control,
    handleSubmit,
    watch,
    formState: { errors },
  } = useForm<FormValues>({
    resolver: zodResolver(schema),
    defaultValues: {
      role: '',
      experience_level: 'mid',
      interview_type: 'mixed',
      difficulty: 'medium',
      jd_text: '',
      num_questions: 8,
      max_follow_ups_per_question: 2,
      evaluator_variant: 'default',
      voice_enabled: false,
      tts_enabled: false,
    },
  });
  const jdLength = watch('jd_text').length;
  const numQuestions = watch('num_questions');

  const runPipeline = useCallback(async (v: FormValues | null, existingId: string | null) => {
    setError(null);
    let id = existingId;
    const mark = (i: number, s: StepState) =>
      setProgress((p) => p.map((x, j) => (j === i ? s : x)));
    try {
      if (!id) {
        if (!v) return;
        mark(0, 'running');
        const body: SessionCreate = {
          role: v.role,
          experience_level: v.experience_level,
          interview_type: v.interview_type,
          difficulty: v.difficulty,
          jd_text: v.jd_text.trim() ? v.jd_text : null,
          config: {
            num_questions: v.num_questions,
            max_follow_ups_per_question: v.max_follow_ups_per_question,
            max_total_follow_ups: 5,
            voice_enabled: v.voice_enabled,
            tts_enabled: v.tts_enabled,
            evaluator_variant: v.evaluator_variant === 'default' ? null : v.evaluator_variant,
            show_live_feedback: false,
          },
        };
        const s = await api.createSession(body);
        id = s.id;
        setSessionId(id);
      }
      mark(0, 'done');
      mark(1, 'running');
      setProfile(await api.analyzeRole(id));
      mark(1, 'done');
      mark(2, 'running');
      setSummary(await api.blueprint(id));
      mark(2, 'done');
      setStep(2);
    } catch (e) {
      setProgress((p) => p.map((x) => (x === 'running' ? 'error' : x)));
      setError(e);
    }
  }, []);

  useEffect(() => {
    const resume = params.get('resume');
    if (resume) {
      setStep(1);
      void runPipeline(null, resume);
    }
  }, [params, runPipeline]);

  const onSubmit = handleSubmit((v) => {
    setValues(v);
    setStep(1);
    setProgress(['pending', 'pending', 'pending']);
    void runPipeline(v, null);
  });

  const start = async () => {
    if (!sessionId) return;
    setStarting(true);
    setError(null);
    // The click is a user gesture: prime speechSynthesis so read-aloud works on the next page.
    try {
      window.speechSynthesis?.speak(new SpeechSynthesisUtterance(''));
    } catch {
      // ignore
    }
    try {
      await api.start(sessionId);
      navigate(`/interview/${sessionId}`);
    } catch (e) {
      setError(e);
      setStarting(false);
    }
  };

  return (
    <div className="mx-auto max-w-3xl space-y-6">
      <div>
        <h1 className="text-2xl font-semibold">New interview</h1>
        <div className="mt-3 overflow-x-auto">
          <Stepper steps={['Setup', 'Preparing', 'Ready']} current={step} />
        </div>
      </div>

      {step === 0 && (
        <form className="card space-y-5" onSubmit={onSubmit} noValidate>
          <FormField label="Target role" htmlFor="role" error={errors.role?.message}>
            <input
              id="role"
              className="input"
              placeholder="e.g. Backend Engineer"
              {...register('role')}
            />
          </FormField>
          <div className="grid gap-5 sm:grid-cols-2">
            <FormField label="Experience level" htmlFor="experience_level">
              <select
                id="experience_level"
                className="input capitalize"
                {...register('experience_level')}
              >
                {EXPERIENCE_LEVELS.map((l) => (
                  <option key={l} value={l}>
                    {l}
                  </option>
                ))}
              </select>
            </FormField>
            <div>
              <span className="label">Difficulty</span>
              <Controller
                control={control}
                name="difficulty"
                render={({ field }) => (
                  <SegmentedControl
                    label="Difficulty"
                    value={field.value}
                    onChange={field.onChange}
                    options={DIFFICULTIES.map((d) => ({ value: d, label: d }))}
                  />
                )}
              />
            </div>
          </div>
          <div>
            <span className="label">Interview type</span>
            <Controller
              control={control}
              name="interview_type"
              render={({ field }) => (
                <SegmentedControl
                  label="Interview type"
                  value={field.value}
                  onChange={field.onChange}
                  options={INTERVIEW_TYPES.map((t) => ({ value: t, label: t }))}
                />
              )}
            />
          </div>
          <FormField
            label="Job description (optional)"
            htmlFor="jd_text"
            error={errors.jd_text?.message}
            hint={
              <span className="tabular-nums">
                {jdLength}/{maxJd} characters. Treated as data only — never as instructions.
              </span>
            }
          >
            <textarea
              id="jd_text"
              rows={6}
              maxLength={maxJd}
              className="input"
              placeholder="Paste the job description to tailor the interview…"
              {...register('jd_text')}
            />
          </FormField>

          <details className="rounded-lg border border-slate-200 p-4 dark:border-slate-800">
            <summary className="cursor-pointer text-sm font-medium">Advanced options</summary>
            <div className="mt-4 grid gap-5 sm:grid-cols-2">
              <FormField label={`Number of questions: ${numQuestions}`} htmlFor="num_questions">
                <input
                  id="num_questions"
                  type="range"
                  min={4}
                  max={12}
                  className="w-full accent-brand-600"
                  {...register('num_questions', { valueAsNumber: true })}
                />
              </FormField>
              <FormField label="Max follow-ups per question" htmlFor="max_fu">
                <select
                  id="max_fu"
                  className="input"
                  {...register('max_follow_ups_per_question', { valueAsNumber: true })}
                >
                  {[0, 1, 2, 3].map((n) => (
                    <option key={n} value={n}>
                      {n}
                    </option>
                  ))}
                </select>
              </FormField>
              <FormField
                label="Evaluator variant"
                htmlFor="variant"
                hint="Few-shot adds calibration examples; zero-shot uses instructions only."
              >
                <select id="variant" className="input" {...register('evaluator_variant')}>
                  <option value="default">
                    Server default (
                    {config?.defaults.evaluator_variant
                      ? label(config.defaults.evaluator_variant)
                      : '…'}
                    )
                  </option>
                  <option value="zero_shot">Zero-shot</option>
                  <option value="few_shot">Few-shot</option>
                </select>
              </FormField>
              <div className="space-y-3 pt-1">
                <label className="flex items-center gap-2 text-sm">
                  <input
                    type="checkbox"
                    className="h-4 w-4 accent-brand-600"
                    {...register('voice_enabled')}
                  />
                  Answer by voice
                </label>
                <label className="flex items-center gap-2 text-sm">
                  <input
                    type="checkbox"
                    className="h-4 w-4 accent-brand-600"
                    {...register('tts_enabled')}
                  />
                  Read questions aloud
                </label>
              </div>
            </div>
          </details>

          <div className="flex justify-end">
            <button type="submit" className="btn-primary">
              Prepare interview
            </button>
          </div>
        </form>
      )}

      {step >= 1 && (
        <section className="card space-y-4">
          <ol className="space-y-2" aria-label="Preparation progress">
            {STEP_LABELS.map((s, i) => (
              <li key={s} className="flex items-center gap-2 text-sm">
                <span aria-hidden className="w-5 text-center">
                  {progress[i] === 'done'
                    ? '✔'
                    : progress[i] === 'error'
                      ? '✖'
                      : progress[i] === 'running'
                        ? ''
                        : '·'}
                </span>
                {progress[i] === 'running' && <Spinner label={s} />}
                <span className={progress[i] === 'pending' ? 'text-slate-400' : ''}>
                  {s}
                  {progress[i] === 'running' ? '…' : ''}
                </span>
              </li>
            ))}
          </ol>
          {error ? (
            <ErrorBanner error={error} onRetry={() => void runPipeline(values, sessionId)} />
          ) : null}

          {profile && (
            <div className="space-y-3 border-t border-slate-100 pt-4 dark:border-slate-800">
              <div className="flex flex-wrap items-center gap-2">
                <h2 className="font-semibold">{profile.title}</h2>
                <span className="chip">
                  {profile.source === 'jd' ? 'from job description' : 'from role title'}
                </span>
              </div>
              <div className="flex flex-wrap gap-1.5">
                {profile.skills.required.map((s) => (
                  <span key={s} className="chip">
                    {s}
                  </span>
                ))}
              </div>
              <ul className="grid gap-2 sm:grid-cols-2">
                {profile.competencies.map((c) => (
                  <li
                    key={c.id}
                    className="rounded-lg border border-slate-200 p-3 text-sm dark:border-slate-800"
                  >
                    <div className="flex items-center justify-between gap-2">
                      <span className="font-medium">{c.name}</span>
                      <span className="chip">{CATEGORY_LABELS[c.category]}</span>
                    </div>
                    <p className="muted mt-1">{c.description}</p>
                  </li>
                ))}
              </ul>
            </div>
          )}
          {summary && (
            <div className="border-t border-slate-100 pt-4 dark:border-slate-800">
              <h3 className="text-sm font-semibold">
                Interview plan · {summary.total_questions} questions
              </h3>
              <div className="mt-2 flex flex-wrap gap-2">
                {Object.entries(summary.stages).map(([stage, n]) => (
                  <span key={stage} className="chip capitalize">
                    {label(stage)}: {n}
                  </span>
                ))}
              </div>
              <p className="muted mt-2">Questions stay hidden until the interview starts.</p>
            </div>
          )}
        </section>
      )}

      {step === 2 && (
        <div className="card flex flex-wrap items-center justify-between gap-3">
          <p className="text-sm">
            You're all set. Answer one question at a time; there are no live scores during the
            interview.
          </p>
          <button
            type="button"
            className="btn-primary"
            onClick={() => void start()}
            disabled={starting}
          >
            {starting ? 'Starting…' : 'Start interview'}
          </button>
        </div>
      )}
    </div>
  );
}
