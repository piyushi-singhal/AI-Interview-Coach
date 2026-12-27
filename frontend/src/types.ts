// Mirrors backend enums (app/core/enums.py) and API response models (app/api/schemas.py).

export type ExperienceLevel = 'intern' | 'junior' | 'mid' | 'senior' | 'lead';
export type InterviewType = 'technical' | 'behavioral' | 'situational' | 'mixed';
export type Difficulty = 'easy' | 'medium' | 'hard';
export type SessionStatus = 'draft' | 'ready' | 'in_progress' | 'completed' | 'abandoned';
export type CompletionReason = 'finished' | 'user_ended' | 'turn_cap' | 'error';
export type Stage = 'warmup' | 'core' | 'scenario' | 'behavioral' | 'closing';
export type Category = 'technical' | 'problem_solving' | 'communication' | 'behavioral';
export type MessageType = 'opening' | 'question' | 'follow_up' | 'closing';
export type InputMode = 'text' | 'voice';
export type EvaluatorVariant = 'zero_shot' | 'few_shot';
export type SttProvider = 'browser' | 'openai';

export const EXPERIENCE_LEVELS: ExperienceLevel[] = ['intern', 'junior', 'mid', 'senior', 'lead'];
export const INTERVIEW_TYPES: InterviewType[] = ['technical', 'behavioral', 'situational', 'mixed'];
export const DIFFICULTIES: Difficulty[] = ['easy', 'medium', 'hard'];
export const CATEGORY_LABELS: Record<Category, string> = {
  technical: 'Technical',
  problem_solving: 'Problem solving',
  communication: 'Communication',
  behavioral: 'Behavioral',
};

export interface User {
  id: string;
  name: string;
  email: string;
  created_at?: string | null;
}

export interface TokenOut {
  user: User;
  access_token: string;
  token_type: 'bearer';
}

export interface SessionConfigIn {
  num_questions: number;
  max_follow_ups_per_question: number;
  max_total_follow_ups: number;
  voice_enabled: boolean;
  tts_enabled: boolean;
  evaluator_variant: EvaluatorVariant | null;
  show_live_feedback: boolean;
  candidate_profile_id?: string | null;
}

export interface SessionCreate {
  role: string;
  experience_level: ExperienceLevel;
  interview_type: InterviewType;
  difficulty: Difficulty;
  jd_text?: string | null;
  config: SessionConfigIn;
}

export interface OpenTurn {
  turn_id: string;
  turn_no: number;
  message: string;
  message_type: MessageType;
  stage: Stage;
  question_number: number | null;
  total_questions: number;
  is_follow_up: boolean;
}

export interface SessionState {
  current_stage: Stage | null;
  question_index: number;
  total_questions: number;
  follow_up_count: number;
  total_follow_ups: number;
  turn_count: number;
}

export interface Session {
  id: string;
  role: string;
  experience_level: ExperienceLevel;
  interview_type: InterviewType;
  difficulty: Difficulty;
  status: SessionStatus;
  completion_reason: CompletionReason | null;
  config: SessionConfigIn & { evaluator_variant: EvaluatorVariant };
  state: SessionState;
  open_turn: OpenTurn | null;
  has_report: boolean;
  overall_score: number | null;
  created_at: string;
  started_at: string | null;
  ended_at: string | null;
}

export interface Competency {
  id: string;
  name: string;
  category: Category;
  weight: number;
  description: string;
}

export interface RoleProfile {
  title: string;
  source: 'jd' | 'role_only';
  skills: { required: string[]; preferred: string[] };
  responsibilities: string[];
  competencies: Competency[];
  keywords: string[];
}

export interface BlueprintSummary {
  total_questions: number;
  stages: Record<'warmup' | 'core' | 'scenario' | 'behavioral', number>;
  competencies: { id: string; name: string; category: Category; n_questions: number }[];
  anchored_questions?: number;
  anchored_to?: string[];
}

export interface ProfileProject {
  name: string;
  summary: string;
  technologies: string[];
  claimed_metrics: string[];
}

export interface ProfileExperience {
  organisation: string;
  title: string;
  start: string | null;
  end: string | null;
  highlights: string[];
}

export interface CandidateProfile {
  headline: string | null;
  skills: string[];
  projects: ProfileProject[];
  experience: ProfileExperience[];
  education: string[];
  certifications: string[];
}

export interface CandidateProfileOut {
  id: string;
  label: string;
  profile: CandidateProfile;
  ungrounded_item_count: number;
  created_at: string;
}

export interface Evaluation {
  score: number;
  communication_score: number;
  score_rationale: string;
  evidence: string[];
  strengths: string[];
  gaps: string[];
  suggested_improvement: string | null;
  follow_up_needed: boolean;
  flags: string[];
  evaluator_variant?: EvaluatorVariant;
  unsupported_evidence_count?: number;
  total_evidence_count?: number;
}

export interface TurnSubmit {
  turn_id: string;
  candidate_text: string;
  input_mode: InputMode;
  stt_provider?: SttProvider | null;
  transcript_confidence?: number | null;
  answer_duration_ms?: number | null;
}

export interface TurnResponse {
  answered_turn_id: string;
  next: OpenTurn;
  session: { status: SessionStatus; completed: boolean };
  evaluation?: Evaluation | null;
}

export interface TurnOut {
  turn_id: string;
  turn_no: number;
  stage: Stage;
  message_type: MessageType;
  is_follow_up: boolean;
  question_number: number | null;
  interviewer_text: string;
  candidate_text: string | null;
  input_mode: InputMode | null;
  stt_provider: string | null;
  evaluation: Evaluation | null;
}

export interface AnswerRef {
  question_id: string;
  question_number: number;
  question: string;
  score: number;
  evidence: string[];
  suggested_improvement?: string | null;
}

export interface CompetencyScore {
  competency: string;
  name: string;
  category: Category;
  score: number;
  n_questions: number;
}

export interface Report {
  session_id: string;
  overall_score: number;
  category_scores: Partial<Record<Category, number>>;
  competency_scores: CompetencyScore[];
  summary: string;
  strengths: string[];
  improvement_areas: string[];
  action_plan: string[];
  strongest_answers: AnswerRef[];
  weakest_answers: AnswerRef[];
  repeated_gaps: { gap: string; question_numbers: number[] }[];
  practice_questions: string[];
  coverage: { answered: number; planned: number };
  disclaimer: string;
  prompt_version_id: number | null;
  created_at: string;
}

export interface Analytics {
  sessions: {
    session_id: string;
    role: string;
    interview_type: InterviewType;
    ended_at: string | null;
    overall_score: number;
    delta_vs_previous: number | null;
  }[];
  category_trend: { month: string; category: Category; avg_score: number; n_sessions: number }[];
  weakest_competencies: {
    competency: string;
    category: Category;
    avg_score: number;
    n_questions: number;
  }[];
  repeated_gaps: { gap: string; occurrences: number }[];
  follow_up_stats: {
    session_id: string;
    follow_ups: number;
    primary_questions: number;
    follow_up_ratio: number | null;
  }[];
}

export interface PublicConfig {
  stt_server_enabled: boolean;
  tts_server_enabled: boolean;
  stt_model: string | null;
  max_audio_bytes: number;
  max_answer_chars: number;
  max_jd_chars: number;
  max_resume_bytes?: number;
  llm_provider: string;
  defaults: {
    num_questions: number;
    max_follow_ups_per_question: number;
    max_total_follow_ups: number;
    evaluator_variant: EvaluatorVariant;
  };
  disclaimer: string;
}

export interface PromptInfo {
  name: string;
  version: number;
  strategy: string;
  hash: string;
  prompt_version_id: number | null;
}

export interface EvaluationRun {
  id: string;
  run_at: string;
  dataset_version: string;
  prompt_versions: Record<string, number>;
  evaluator_variant: EvaluatorVariant | null;
  provider: string;
  model: string;
  metrics: Record<string, number | null>;
  thresholds_passed: boolean | null;
  git_sha: string | null;
  notes: string | null;
}

export interface TranscribeResult {
  text: string;
  provider: string;
  model: string;
  confidence: number | null;
  duration_ms: number | null;
}
