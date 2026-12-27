import { screen, waitFor } from '@testing-library/react';
import userEvent from '@testing-library/user-event';
import { afterEach, beforeEach, describe, expect, it, vi } from 'vitest';

import { InterviewPage } from '../pages/InterviewPage';
import { NewSessionPage } from '../pages/NewSessionPage';
import { ReportPage } from '../pages/ReportPage';
import type { Report, Session, TurnOut } from '../types';
import { CONFIG, USER, json, mockFetch, renderAt } from './utils';

const baseSession: Session = {
  id: 's1',
  role: 'Backend Engineer',
  experience_level: 'mid',
  interview_type: 'mixed',
  difficulty: 'medium',
  status: 'in_progress',
  completion_reason: null,
  config: {
    num_questions: 4,
    max_follow_ups_per_question: 2,
    max_total_follow_ups: 5,
    voice_enabled: false,
    tts_enabled: false,
    evaluator_variant: 'few_shot',
    show_live_feedback: false,
  },
  state: {
    current_stage: 'warmup',
    question_index: 1,
    total_questions: 4,
    follow_up_count: 0,
    total_follow_ups: 0,
    turn_count: 1,
  },
  open_turn: {
    turn_id: 't1',
    turn_no: 1,
    message: 'Welcome! Tell me about a recent project.',
    message_type: 'opening',
    stage: 'warmup',
    question_number: 1,
    total_questions: 4,
    is_follow_up: false,
  },
  has_report: false,
  overall_score: null,
  created_at: '2026-12-01T10:00:00Z',
  started_at: '2026-12-01T10:00:00Z',
  ended_at: null,
};

const turn1: TurnOut = {
  turn_id: 't1',
  turn_no: 1,
  stage: 'warmup',
  message_type: 'opening',
  is_follow_up: false,
  question_number: 1,
  interviewer_text: 'Welcome! Tell me about a recent project.',
  candidate_text: null,
  input_mode: null,
  stt_provider: null,
  evaluation: null,
};

beforeEach(() => {
  localStorage.setItem('aic.token', 'tok');
});
afterEach(() => {
  vi.unstubAllGlobals();
  localStorage.clear();
  sessionStorage.clear();
});

function interviewRoutes(turnHandler: () => Response | Promise<Response>) {
  let answered = false;
  return mockFetch({
    'GET /auth/me': USER,
    'GET /config/public': CONFIG,
    'GET /sessions/s1': () =>
      json(
        answered
          ? {
              ...baseSession,
              open_turn: {
                ...baseSession.open_turn!,
                turn_id: 't2',
                turn_no: 2,
                message: 'What metric did you use?',
                message_type: 'follow_up',
                is_follow_up: true,
              },
            }
          : baseSession,
      ),
    'GET /sessions/s1/turns': () =>
      json({
        items: answered
          ? [
              { ...turn1, candidate_text: 'I built a search service.' },
              {
                ...turn1,
                turn_id: 't2',
                turn_no: 2,
                message_type: 'follow_up',
                is_follow_up: true,
                interviewer_text: 'What metric did you use?',
              },
            ]
          : [turn1],
      }),
    'POST /sessions/s1/turns': async () => {
      const res = await turnHandler();
      if (res.ok) answered = true;
      return res;
    },
  });
}

describe('InterviewPage', () => {
  it('submits an answer and shows the follow-up without scores', async () => {
    const calls = interviewRoutes(() =>
      json({
        answered_turn_id: 't1',
        next: {
          turn_id: 't2',
          turn_no: 2,
          message: 'What metric did you use?',
          message_type: 'follow_up',
          stage: 'warmup',
          question_number: 1,
          total_questions: 4,
          is_follow_up: true,
        },
        session: { status: 'in_progress', completed: false },
      }),
    );
    renderAt('/interview/s1', [{ path: '/interview/:sessionId', element: <InterviewPage /> }]);
    expect(await screen.findByText(/Tell me about a recent project/)).toBeInTheDocument();
    await userEvent.type(screen.getByLabelText(/your answer/i), 'I built a search service.');
    await userEvent.click(screen.getByRole('button', { name: /send/i }));
    expect(await screen.findByText('What metric did you use?')).toBeInTheDocument();
    expect(screen.getByText('follow-up')).toBeInTheDocument();
    expect(screen.queryByText(/\/5/)).not.toBeInTheDocument();
    const post = calls.find((c) => c.method === 'POST');
    expect(post?.body).toMatchObject({
      turn_id: 't1',
      candidate_text: 'I built a search service.',
      input_mode: 'text',
    });
  });

  it('generates the report and opens it once the interview completes', async () => {
    const calls = mockFetch({
      'GET /auth/me': USER,
      'GET /config/public': CONFIG,
      'GET /sessions/s1': { ...baseSession, status: 'completed', open_turn: null },
      'GET /sessions/s1/turns': { items: [{ ...turn1, candidate_text: 'Done.' }] },
      'POST /sessions/s1/report': () => json({}, 201),
    });
    renderAt('/interview/s1', [
      { path: '/interview/:sessionId', element: <InterviewPage /> },
      { path: '/report/:sessionId', element: <p>report page</p> },
    ]);
    expect(
      await screen.findByText('report page', undefined, { timeout: 5000 }),
    ).toBeInTheDocument();
    expect(calls.filter((c) => c.method === 'POST' && c.url.endsWith('/report'))).toHaveLength(1);
  });

  it('keeps the answer on 502 and retries with the same turn id', async () => {
    let attempt = 0;
    const calls = interviewRoutes(() => {
      attempt += 1;
      if (attempt === 1)
        return json(
          { error: { code: 'llm_unavailable', message: 'down', details: {}, request_id: 'rq' } },
          502,
        );
      return json({
        answered_turn_id: 't1',
        next: {
          turn_id: 't2',
          turn_no: 2,
          message: 'What metric did you use?',
          message_type: 'follow_up',
          stage: 'warmup',
          question_number: 1,
          total_questions: 4,
          is_follow_up: true,
        },
        session: { status: 'in_progress', completed: false },
      });
    });
    renderAt('/interview/s1', [{ path: '/interview/:sessionId', element: <InterviewPage /> }]);
    await userEvent.type(await screen.findByLabelText(/your answer/i), 'I built a search service.');
    await userEvent.click(screen.getByRole('button', { name: /send/i }));
    expect(await screen.findByText(/Couldn't reach the AI service/)).toBeInTheDocument();
    expect(screen.getByText('I built a search service.')).toBeInTheDocument();
    expect(screen.getByText(/Request ID: rq/)).toBeInTheDocument();
    await userEvent.click(screen.getByRole('button', { name: /retry/i }));
    await waitFor(() => expect(screen.getByText('What metric did you use?')).toBeInTheDocument());
    const posts = calls.filter((c) => c.method === 'POST');
    expect(posts).toHaveLength(2);
    expect(posts[0]?.body).toEqual(posts[1]?.body);
  });
});

const report: Report = {
  session_id: 's1',
  overall_score: 3.6,
  category_scores: { technical: 3, problem_solving: 5, behavioral: 3, communication: 3.5 },
  competency_scores: [
    { competency: 'python', name: 'Python', category: 'technical', score: 3, n_questions: 2 },
  ],
  summary: 'You gave concrete answers on debugging. This is a practice signal.',
  strengths: ['Q3 clear hypothesis', 'Q1 ownership'],
  improvement_areas: ['Q2 validation', 'Q4 outcome'],
  action_plan: ['Practise STAR stories', 'Name one metric per project', 'Rehearse trade-offs'],
  strongest_answers: [
    {
      question_id: 'q3',
      question_number: 3,
      question: 'How would you debug latency?',
      score: 5,
      evidence: ['compared traces before and after'],
    },
  ],
  weakest_answers: [
    {
      question_id: 'q2',
      question_number: 2,
      question: 'How do you test?',
      score: 2,
      evidence: [],
      suggested_improvement: 'Describe a concrete test plan.',
    },
  ],
  repeated_gaps: [{ gap: 'No validation step', question_numbers: [2, 4] }],
  practice_questions: [
    'How would you prove a fix worked?',
    'Describe a rollback decision.',
    'How do you size a cache?',
  ],
  coverage: { answered: 4, planned: 4 },
  disclaimer:
    'This score is a practice signal produced by an AI system. It is not an objective assessment of your ability and must not be used for hiring decisions.',
  prompt_version_id: 7,
  created_at: '2026-12-01T11:00:00Z',
};

describe('ReportPage', () => {
  it('renders every section from a fixture', async () => {
    mockFetch({
      'GET /auth/me': USER,
      'GET /config/public': CONFIG,
      'GET /sessions/s1': {
        ...baseSession,
        status: 'completed',
        open_turn: null,
        has_report: true,
      },
      'GET /sessions/s1/report': report,
      'GET /sessions/s1/turns': {
        items: [
          { ...turn1, candidate_text: 'answer', input_mode: 'voice', stt_provider: 'browser' },
        ],
      },
      'GET /sessions/s1/report/previous': {
        previous: {
          session_id: 's0',
          overall_score: 3.1,
          category_scores: { technical: 2.5 },
          created_at: '2026-11-01T00:00:00Z',
        },
      },
      'GET /prompts': {
        items: [
          {
            name: 'evaluator.few_shot',
            version: 1,
            strategy: 'few_shot',
            hash: 'h',
            prompt_version_id: 1,
          },
        ],
      },
    });
    renderAt('/report/s1', [{ path: '/report/:sessionId', element: <ReportPage /> }]);
    expect(await screen.findByRole('img', { name: /3.60 out of 5/ })).toBeInTheDocument();
    for (const heading of [
      'Category breakdown',
      'Role-specific competencies',
      'Summary',
      'Strongest answers',
      'Answers to work on',
      'Repeated gaps',
      'Strengths',
      'Improvement areas',
      'Action plan',
      'Suggested practice questions',
    ]) {
      expect(screen.getByRole('heading', { name: heading })).toBeInTheDocument();
    }
    expect(screen.getByText('4 of 4 questions answered')).toBeInTheDocument();
    expect(screen.getByText('“compared traces before and after”')).toBeInTheDocument();
    expect(screen.getByText(/Describe a concrete test plan/)).toBeInTheDocument();
    expect(screen.getByText(/questions 2, 4/)).toBeInTheDocument();
    expect(screen.getByText(/must not be used for hiring decisions/)).toBeInTheDocument();
    expect(
      await screen.findByRole('heading', { name: 'Compare with previous attempt' }),
    ).toBeInTheDocument();
    expect(await screen.findByText(/Browser Web Speech API/)).toBeInTheDocument();
    expect(screen.getByText(/evaluator.few_shot v1/)).toBeInTheDocument();
  });
});

describe('NewSessionPage', () => {
  it('reads a pasted resume, lets the user remove a project, and anchors the session', async () => {
    const profile = {
      headline: null,
      skills: ['Go', 'PostgreSQL'],
      projects: [
        { name: 'Ledgerline', summary: 'Payments API.', technologies: [], claimed_metrics: [] },
        { name: 'Tidepool', summary: 'Job queue.', technologies: [], claimed_metrics: ['35%'] },
      ],
      experience: [],
      education: [],
      certifications: [],
    };
    const out = {
      id: 'p1',
      label: 'My resume',
      profile,
      ungrounded_item_count: 1,
      created_at: '2026-12-27T10:00:00Z',
    };
    const calls = mockFetch({
      'GET /auth/me': USER,
      'GET /config/public': CONFIG,
      'GET /profiles': { items: [] },
      'POST /profiles': () => json(out, 201),
      'PUT /profiles/p1': (_u: string, init: RequestInit) =>
        json({ ...out, profile: JSON.parse(String(init.body)).profile }),
      'POST /sessions': () => json({ ...baseSession, id: 's9', status: 'draft' }, 201),
      'POST /sessions/s9/analyze-role': {
        title: 'Backend Engineer',
        source: 'role_only',
        skills: { required: ['go'], preferred: [] },
        responsibilities: ['Build services', 'Review code'],
        competencies: [
          { id: 'api', name: 'API design', category: 'technical', weight: 1, description: 'APIs' },
        ],
        keywords: [],
      },
      'POST /sessions/s9/blueprint': {
        total_questions: 6,
        stages: { warmup: 1, core: 2, scenario: 2, behavioral: 1 },
        competencies: [],
        anchored_questions: 1,
        anchored_to: ['Ledgerline'],
      },
    });
    renderAt('/new', [{ path: '/new', element: <NewSessionPage /> }]);
    await userEvent.selectOptions(await screen.findByLabelText(/target role/i), 'Backend Engineer');
    await userEvent.click(screen.getByRole('button', { name: /paste text instead/i }));
    await userEvent.type(screen.getByLabelText(/resume text/i), 'Ledgerline and Tidepool');
    await userEvent.click(screen.getByRole('button', { name: /prepare interview/i }));

    expect(await screen.findByRole('heading', { name: /review your resume/i })).toBeInTheDocument();
    expect(screen.getByText(/1 extracted item was not found/i)).toBeInTheDocument();
    await userEvent.click(screen.getByRole('checkbox', { name: /tidepool/i }));
    await userEvent.click(screen.getByRole('button', { name: /looks right/i }));

    expect(await screen.findByText(/questions are about your own work/i)).toBeInTheDocument();
    const put = calls.find((c) => c.method === 'PUT');
    expect((put?.body as { profile: { projects: unknown[] } }).profile.projects).toHaveLength(1);
    const created = calls.find((c) => c.method === 'POST' && c.url.endsWith('/sessions'));
    expect(created?.body).toMatchObject({ config: { candidate_profile_id: 'p1' } });
  });
});

describe('NewSessionPage roles', () => {
  it('offers grouped roles and requires a typed role for Other', async () => {
    const calls = mockFetch({
      'GET /auth/me': USER,
      'GET /config/public': CONFIG,
      'GET /profiles': { items: [] },
      'POST /sessions': () => json({ ...baseSession, id: 's7', status: 'draft' }, 201),
    });
    renderAt('/new', [{ path: '/new', element: <NewSessionPage /> }]);
    const select = await screen.findByLabelText(/target role/i);
    expect(screen.getByRole('group', { name: 'AI & Data' })).toBeInTheDocument();
    expect(screen.getByRole('option', { name: 'Generative AI Engineer' })).toBeInTheDocument();

    await userEvent.click(screen.getByRole('button', { name: /prepare interview/i }));
    expect(await screen.findByText(/choose the role/i)).toBeInTheDocument();

    await userEvent.selectOptions(select, 'Other (type your role)');
    await userEvent.click(screen.getByRole('button', { name: /prepare interview/i }));
    expect(await screen.findByText(/type a role of at least 2 characters/i)).toBeInTheDocument();

    await userEvent.type(screen.getByLabelText(/your role/i), 'Embedded Systems Engineer');
    await userEvent.click(screen.getByRole('button', { name: /prepare interview/i }));
    await waitFor(() =>
      expect(
        calls.find((c) => c.method === 'POST' && c.url.endsWith('/sessions'))?.body,
      ).toMatchObject({
        role: 'Embedded Systems Engineer',
      }),
    );
  });
});
