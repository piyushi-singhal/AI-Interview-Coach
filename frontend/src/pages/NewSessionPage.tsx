import { zodResolver } from '@hookform/resolvers/zod';
import { useQuery } from '@tanstack/react-query';
import { useCallback, useEffect, useState } from 'react';
import { Controller, useForm } from 'react-hook-form';
import { useNavigate, useSearchParams } from 'react-router-dom';
import { z } from 'zod';

import { ResumeInput, ResumeReview } from '../components/resume';
import type { ResumeChoice } from '../components/resume';
import { ErrorBanner, FormField, SegmentedControl, Spinner, Stepper } from '../components/ui';
import { label } from '../format';
import { usePublicConfig } from '../hooks/usePublicConfig';
import { OTHER_ROLE, ROLE_GROUPS } from '../roles';
import { api } from '../services/api';
import { CATEGORY_LABELS, DIFFICULTIES, EXPERIENCE_LEVELS, INTERVIEW_TYPES } from '../types';
import type {
  BlueprintSummary,
  CandidateProfile,
  CandidateProfileOut,
  RoleProfile,
  SessionCreate,
} from '../types';

const schema = z
  .object({
    role: z.string().min(1, 'Choose the role you want to interview for'),
    role_other: z.string().trim().max(120, 'Use at most 120 characters'),
    experience_level: z.enum(['intern', 'junior', 'mid', 'senior', 'lead']),
    interview_type: z.enum(['technical', 'behavioral', 'situational', 'mixed']),
    difficulty: z.enum(['easy', 'medium', 'hard']),
    jd_text: z.string().max(8000, 'Job description must be at most 8000 characters'),
    num_questions: z.number().int().min(4).max(12),
    max_follow_ups_per_question: z.number().int().min(0).max(3),
    evaluator_variant: z.enum(['default', 'zero_shot', 'few_shot']),
    voice_enabled: z.boolean(),
    tts_enabled: z.boolean(),
  })
  .superRefine((v, ctx) => {
    if (v.role === OTHER_ROLE && v.role_other.length < 2)
      ctx.addIssue({
        code: z.ZodIssueCode.custom,
        path: ['role_other'],
        message: 'Type a role of at least 2 characters',
      });
  });
type FormValues = z.infer<typeof schema>;

const resolveRole = (v: FormValues) => (v.role === OTHER_ROLE ? v.role_other : v.role);

type StepState = 'pending' | 'running' | 'done' | 'error';
const STEP_LABELS = ['Creating session', 'Analysing role', 'Building interview plan'];
const STEPS = ['Setup', 'Resume', 'Preparing', 'Ready'];
const [SETUP, REVIEW, PREPARING, READY] = [0, 1, 2, 3];

export function NewSessionPage() {
  const navigate = useNavigate();
  const [params] = useSearchParams();
  const { data: config } = usePublicConfig();
  const maxJd = config?.max_jd_chars ?? 8000;
  const [step, setStep] = useState(SETUP);
  const [sessionId, setSessionId] = useState<string | null>(params.get('resume'));
  const [progress, setProgress] = useState<StepState[]>(['pending', 'pending', 'pending']);
  const [error, setError] = useState<unknown>(null);
  const [profile, setProfile] = useState<RoleProfile | null>(null);
  const [summary, setSummary] = useState<BlueprintSummary | null>(null);
  const [starting, setStarting] = useState(false);
  const [values, setValues] = useState<FormValues | null>(null);
  const [resume, setResume] = useState<ResumeChoice>({ kind: 'none' });
  const [draft, setDraft] = useState<CandidateProfileOut | null>(null);
  const [resumeBusy, setResumeBusy] = useState(false);
  const saved = useQuery({ queryKey: ['profiles'], queryFn: api.listProfiles });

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
      role_other: '',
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
  const selectedRole = watch('role');
  const numQuestions = watch('num_questions');

  const runPipeline = useCallback(
    async (v: FormValues | null, existingId: string | null, profileId: string | null = null) => {
      setError(null);
      let id = existingId;
      const mark = (i: number, s: StepState) =>
        setProgress((p) => p.map((x, j) => (j === i ? s : x)));
      try {
        if (!id) {
          if (!v) return;
          mark(0, 'running');
          const body: SessionCreate = {
            role: resolveRole(v),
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
              candidate_profile_id: profileId,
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
        setStep(READY);
      } catch (e) {
        setProgress((p) => p.map((x) => (x === 'running' ? 'error' : x)));
        setError(e);
      }
    },
    [],
  );

  useEffect(() => {
    const resume = params.get('resume');
    if (resume) {
      setStep(PREPARING);
      void runPipeline(null, resume);
    }
  }, [params, runPipeline]);

  const prepare = (v: FormValues, profileId: string | null) => {
    setStep(PREPARING);
    setProgress(['pending', 'pending', 'pending']);
    void runPipeline(v, null, profileId);
  };

  const onSubmit = handleSubmit(async (v) => {
    setValues(v);
    setError(null);
    if (resume.kind === 'none') return prepare(v, null);
    if (resume.kind === 'saved') {
      const found = saved.data?.items.find((p) => p.id === resume.profileId) ?? null;
      setDraft(found);
      if (found) setStep(REVIEW);
      return;
    }
    setResumeBusy(true);
    try {
      setDraft(await api.uploadResume(resume.kind === 'file' ? resume.file : resume.text));
      setStep(REVIEW);
    } catch (e) {
      setError(e);
    } finally {
      setResumeBusy(false);
    }
  });

  const confirmProfile = async (edited: CandidateProfile) => {
    if (!draft || !values) return;
    setResumeBusy(true);
    setError(null);
    try {
      if (JSON.stringify(edited) !== JSON.stringify(draft.profile)) {
        await api.updateProfile(draft.id, edited);
      }
      prepare(values, draft.id);
    } catch (e) {
      setError(e);
    } finally {
      setResumeBusy(false);
    }
  };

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
    <div className="mx-auto max-w-3xl space-y-12">
      <div>
        <p className="eyebrow mb-3">Practice session</p>
        <h1>New interview</h1>
        <div className="mt-6 overflow-x-auto">
          <Stepper steps={STEPS} current={step} />
        </div>
      </div>

      {step === SETUP && (
        <form className="space-y-9" onSubmit={onSubmit} noValidate>
          <FormField label="Target role" htmlFor="role" error={errors.role?.message}>
            <select id="role" className="input" {...register('role')}>
              <option value="" disabled>
                Which role do you want to interview for?
              </option>
              {ROLE_GROUPS.map((g) => (
                <optgroup key={g.group} label={g.group}>
                  {g.roles.map((r) => (
                    <option key={r} value={r}>
                      {r}
                    </option>
                  ))}
                </optgroup>
              ))}
            </select>
          </FormField>
          {selectedRole === OTHER_ROLE && (
            <FormField label="Your role" htmlFor="role_other" error={errors.role_other?.message}>
              <input
                id="role_other"
                className="input"
                placeholder="e.g. Embedded Systems Engineer"
                autoFocus
                {...register('role_other')}
              />
            </FormField>
          )}
          <div className="grid gap-9 sm:grid-cols-2">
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
          <div>
            <span className="label">Your resume (recommended)</span>
            <p className="mb-3 text-sm text-stone-500 dark:text-stone-400">
              Questions will be built around your own projects and experience.
            </p>
            <ResumeInput
              value={resume}
              onChange={setResume}
              saved={saved.data?.items ?? []}
              maxBytes={config?.max_resume_bytes ?? 2 * 1024 * 1024}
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

          <details>
            <summary className="cursor-pointer text-sm font-medium text-stone-600 hover:text-stone-900 dark:text-stone-300">
              Advanced options
            </summary>
            <div className="mt-6 grid gap-9 sm:grid-cols-2">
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

          {error ? <ErrorBanner error={error} /> : null}
          <div className="flex justify-end">
            <button type="submit" className="btn-primary" disabled={resumeBusy}>
              {resumeBusy ? 'Reading your resume…' : 'Prepare interview'}
            </button>
          </div>
        </form>
      )}

      {step === REVIEW && draft && (
        <>
          <ResumeReview
            profile={draft.profile}
            ungrounded={draft.ungrounded_item_count}
            onConfirm={(edited) => void confirmProfile(edited)}
            busy={resumeBusy}
          />
          {error ? <ErrorBanner error={error} /> : null}
        </>
      )}

      {step >= PREPARING && (
        <section className="space-y-8">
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
                <span className={progress[i] === 'pending' ? 'text-stone-400' : ''}>
                  {s}
                  {progress[i] === 'running' ? '…' : ''}
                </span>
              </li>
            ))}
          </ol>
          {error ? (
            <ErrorBanner
              error={error}
              onRetry={() => void runPipeline(values, sessionId, draft?.id ?? null)}
            />
          ) : null}

          {profile && (
            <div className="space-y-5 pt-2">
              <div className="flex flex-wrap items-center gap-2">
                <h2>{profile.title}</h2>
                <span className="chip">
                  {profile.source === 'jd' ? 'from job description' : 'from role title'}
                </span>
              </div>
              <div className="flex flex-wrap gap-x-4 gap-y-1.5">
                {profile.skills.required.map((s) => (
                  <span key={s} className="chip">
                    {s}
                  </span>
                ))}
              </div>
              <ul className="grid gap-x-10 gap-y-6 sm:grid-cols-2">
                {profile.competencies.map((c) => (
                  <li key={c.id} className="text-sm">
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
            <div className="pt-2">
              <h3 className="text-xl">Interview plan · {summary.total_questions} questions</h3>
              <div className="mt-3 flex flex-wrap gap-x-5 gap-y-2">
                {Object.entries(summary.stages).map(([stage, n]) => (
                  <span key={stage} className="chip capitalize">
                    {label(stage)}: {n}
                  </span>
                ))}
              </div>
              {summary.anchored_questions ? (
                <p className="mt-3 text-sm text-stone-700 dark:text-stone-200">
                  {summary.anchored_questions} of the questions are about your own work:{' '}
                  {summary.anchored_to?.join(', ')}.
                </p>
              ) : null}
              <p className="muted mt-2">Questions stay hidden until the interview starts.</p>
            </div>
          )}
        </section>
      )}

      {step === READY && (
        <div className="flex flex-wrap items-center justify-between gap-6 pt-4">
          <p className="max-w-md text-stone-600 dark:text-stone-300">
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
