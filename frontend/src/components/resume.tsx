import { useRef, useState } from 'react';

import type { CandidateProfile, CandidateProfileOut } from '../types';

export type ResumeChoice =
  | { kind: 'none' }
  | { kind: 'saved'; profileId: string }
  | { kind: 'file'; file: File }
  | { kind: 'text'; text: string };

const ACCEPT = '.pdf,.docx,.txt,application/pdf,text/plain';

export function ResumeInput({
  value,
  onChange,
  saved,
  maxBytes,
}: {
  value: ResumeChoice;
  onChange: (v: ResumeChoice) => void;
  saved: CandidateProfileOut[];
  maxBytes: number;
}) {
  const fileRef = useRef<HTMLInputElement>(null);
  const [paste, setPaste] = useState(value.kind === 'text');
  const [error, setError] = useState<string | null>(null);

  const pick = (file: File | undefined) => {
    setError(null);
    if (!file) return;
    if (file.size > maxBytes) {
      setError(`Files must be ${Math.round(maxBytes / (1024 * 1024))} MB or smaller.`);
      return;
    }
    onChange({ kind: 'file', file });
  };

  return (
    <div className="space-y-4">
      {saved.length > 0 && (
        <label className="flex flex-col gap-1 text-sm">
          <span className="label">Saved resume</span>
          <select
            className="input"
            value={value.kind === 'saved' ? value.profileId : ''}
            onChange={(e) =>
              onChange(
                e.target.value ? { kind: 'saved', profileId: e.target.value } : { kind: 'none' },
              )
            }
          >
            <option value="">Upload or paste a new one</option>
            {saved.map((p) => (
              <option key={p.id} value={p.id}>
                {p.label}
              </option>
            ))}
          </select>
        </label>
      )}

      {value.kind !== 'saved' && (
        <div className="space-y-3">
          <div className="flex flex-wrap items-center gap-x-5 gap-y-2 text-sm">
            <button
              type="button"
              className="btn-secondary px-0"
              onClick={() => {
                setPaste(false);
                fileRef.current?.click();
              }}
            >
              {value.kind === 'file' ? 'Choose a different file' : 'Upload PDF or DOCX'}
            </button>
            <button
              type="button"
              className="btn-ghost px-0"
              aria-pressed={paste}
              onClick={() => {
                setPaste((p) => !p);
                if (value.kind === 'file') onChange({ kind: 'none' });
              }}
            >
              {paste ? 'Upload a file instead' : 'Paste text instead'}
            </button>
            {value.kind === 'file' && (
              <span className="text-stone-600 dark:text-stone-300">
                {value.file.name}{' '}
                <button
                  type="button"
                  className="btn-ghost px-1 text-xs"
                  onClick={() => onChange({ kind: 'none' })}
                  aria-label="Remove selected resume"
                >
                  ✕
                </button>
              </span>
            )}
          </div>
          <input
            ref={fileRef}
            type="file"
            accept={ACCEPT}
            className="sr-only"
            aria-label="Resume file"
            onChange={(e) => pick(e.target.files?.[0])}
          />
          {paste && (
            <textarea
              aria-label="Resume text"
              rows={6}
              className="input"
              placeholder="Paste your resume text…"
              value={value.kind === 'text' ? value.text : ''}
              onChange={(e) =>
                onChange(e.target.value ? { kind: 'text', text: e.target.value } : { kind: 'none' })
              }
            />
          )}
        </div>
      )}
      {error && (
        <p role="alert" className="text-xs text-rose-600">
          {error}
        </p>
      )}
      <p className="text-xs text-stone-500">
        Your file is read in memory and never stored; only the extracted profile is saved, and you
        can review it before the interview. Don&apos;t include confidential employer information.
      </p>
    </div>
  );
}

function Toggle({
  checked,
  onChange,
  children,
}: {
  checked: boolean;
  onChange: (v: boolean) => void;
  children: React.ReactNode;
}) {
  return (
    <label className="flex cursor-pointer items-start gap-3">
      <input
        type="checkbox"
        className="mt-1 h-4 w-4 accent-brand-600"
        checked={checked}
        onChange={(e) => onChange(e.target.checked)}
      />
      <span className={checked ? '' : 'text-stone-400 line-through'}>{children}</span>
    </label>
  );
}

/** Lets the candidate remove (never add) items before the plan is built. */
export function ResumeReview({
  profile,
  ungrounded,
  onConfirm,
  busy,
}: {
  profile: CandidateProfile;
  ungrounded: number;
  onConfirm: (edited: CandidateProfile) => void;
  busy: boolean;
}) {
  const [projects, setProjects] = useState(() => profile.projects.map(() => true));
  const [experience, setExperience] = useState(() => profile.experience.map(() => true));
  const [skills, setSkills] = useState(() => profile.skills.map(() => true));
  const flip = (set: typeof setProjects, i: number) => (v: boolean) =>
    set((prev) => prev.map((x, j) => (j === i ? v : x)));
  const empty = profile.projects.length === 0 && profile.experience.length === 0;

  const confirm = () =>
    onConfirm({
      ...profile,
      projects: profile.projects.filter((_, i) => projects[i]),
      experience: profile.experience.filter((_, i) => experience[i]),
      skills: profile.skills.filter((_, i) => skills[i]),
    });

  return (
    <section className="space-y-10" aria-label="Review your resume">
      <div>
        <h2>Review your resume</h2>
        <p className="mt-2 max-w-xl text-stone-500 dark:text-stone-400">
          Questions will be built around the items you keep. Untick anything you don&apos;t want to
          be asked about.
        </p>
        {ungrounded > 0 && (
          <p className="mt-3 border-l-2 border-amber-400 pl-4 text-sm text-amber-800 dark:text-amber-300">
            {ungrounded} extracted {ungrounded === 1 ? 'item was' : 'items were'} not found in your
            resume text and {ungrounded === 1 ? 'was' : 'were'} removed.
          </p>
        )}
      </div>

      {empty && (
        <p className="text-sm text-stone-600 dark:text-stone-300">
          No projects or roles were found. The interview will use your target role only.
        </p>
      )}

      {profile.projects.length > 0 && (
        <div className="space-y-4">
          <p className="eyebrow">Projects</p>
          <ul className="space-y-5">
            {profile.projects.map((p, i) => (
              <li key={p.name}>
                <Toggle checked={projects[i] ?? true} onChange={flip(setProjects, i)}>
                  <span className="font-display text-lg">{p.name}</span>
                  {p.summary && (
                    <span className="mt-0.5 block text-sm text-stone-600 dark:text-stone-300">
                      {p.summary}
                    </span>
                  )}
                  {p.claimed_metrics.length > 0 && (
                    <span className="mt-1 block text-xs text-stone-500">
                      Stated results: {p.claimed_metrics.join(' · ')}
                    </span>
                  )}
                </Toggle>
              </li>
            ))}
          </ul>
        </div>
      )}

      {profile.experience.length > 0 && (
        <div className="space-y-4">
          <p className="eyebrow">Experience</p>
          <ul className="space-y-3">
            {profile.experience.map((e, i) => (
              <li key={`${e.organisation}-${e.title}`}>
                <Toggle checked={experience[i] ?? true} onChange={flip(setExperience, i)}>
                  <span className="font-medium">{e.title}</span>{' '}
                  <span className="text-stone-500">· {e.organisation}</span>
                </Toggle>
              </li>
            ))}
          </ul>
        </div>
      )}

      {profile.skills.length > 0 && (
        <div className="space-y-3">
          <p className="eyebrow">Skills</p>
          <ul className="flex flex-wrap gap-x-6 gap-y-2 text-sm">
            {profile.skills.map((s, i) => (
              <li key={s}>
                <Toggle checked={skills[i] ?? true} onChange={flip(setSkills, i)}>
                  {s}
                </Toggle>
              </li>
            ))}
          </ul>
        </div>
      )}

      <button type="button" className="btn-primary" onClick={confirm} disabled={busy}>
        {busy ? 'Saving…' : 'Looks right, build my interview'}
      </button>
    </section>
  );
}
