from enum import StrEnum


class ExperienceLevel(StrEnum):
    INTERN = "intern"
    JUNIOR = "junior"
    MID = "mid"
    SENIOR = "senior"
    LEAD = "lead"


class InterviewType(StrEnum):
    TECHNICAL = "technical"
    BEHAVIORAL = "behavioral"
    SITUATIONAL = "situational"
    MIXED = "mixed"


class Difficulty(StrEnum):
    EASY = "easy"
    MEDIUM = "medium"
    HARD = "hard"


class SessionStatus(StrEnum):
    DRAFT = "draft"  # created, role not analysed or blueprint not generated
    READY = "ready"  # blueprint generated, interview not started
    IN_PROGRESS = "in_progress"
    COMPLETED = "completed"
    ABANDONED = "abandoned"


class CompletionReason(StrEnum):
    FINISHED = "finished"  # all planned questions asked and answered
    USER_ENDED = "user_ended"
    TURN_CAP = "turn_cap"  # safety cap reached
    ERROR = "error"


class Stage(StrEnum):
    WARMUP = "warmup"
    CORE = "core"
    SCENARIO = "scenario"
    BEHAVIORAL = "behavioral"
    CLOSING = "closing"


STAGE_ORDER = [Stage.WARMUP, Stage.CORE, Stage.SCENARIO, Stage.BEHAVIORAL]


class QuestionType(StrEnum):
    BACKGROUND = "background"
    TECHNICAL = "technical"
    SCENARIO = "scenario"
    BEHAVIORAL = "behavioral"


class Category(StrEnum):
    TECHNICAL = "technical"
    PROBLEM_SOLVING = "problem_solving"
    COMMUNICATION = "communication"
    BEHAVIORAL = "behavioral"


class MessageType(StrEnum):
    OPENING = "opening"  # intro + first question (turn 1)
    QUESTION = "question"  # next primary question (with brief transition)
    FOLLOW_UP = "follow_up"
    CLOSING = "closing"


class InputMode(StrEnum):
    TEXT = "text"
    VOICE = "voice"


class STTProvider(StrEnum):
    BROWSER = "browser"
    OPENAI = "openai"


class TTSProvider(StrEnum):
    BROWSER = "browser"
    OPENAI = "openai"


class RoleSource(StrEnum):
    JD = "jd"
    ROLE_ONLY = "role_only"


class PromptStrategy(StrEnum):
    ZERO_SHOT = "zero_shot"
    FEW_SHOT = "few_shot"
    ROLE = "role"
    STRUCTURED = "structured"
    N_A = "n/a"


class EvalFlag(StrEnum):
    EMPTY = "empty"
    IRRELEVANT = "irrelevant"
    PROMPT_INJECTION_ATTEMPT = "prompt_injection_attempt"
    TOO_SHORT = "too_short"
    OFF_TOPIC_PERSONAL = "off_topic_personal"


class EvaluatorVariant(StrEnum):
    ZERO_SHOT = "zero_shot"
    FEW_SHOT = "few_shot"


class LLMPurpose(StrEnum):
    ROLE_ANALYSIS = "role_analysis"
    BLUEPRINT = "blueprint"
    INTERVIEWER = "interviewer"
    EVALUATOR = "evaluator"
    REPORT = "report"
    JUDGE = "judge"
    CANDIDATE_PROFILE = "candidate_profile"


class Provider(StrEnum):
    OPENAI = "openai"
    ANTHROPIC = "anthropic"
    FAKE = "fake"


class DecisionAction(StrEnum):
    ASK_PRIMARY = "ask_primary"
    ASK_FOLLOW_UP = "ask_follow_up"
    WRAP_UP = "wrap_up"


class AppEnv(StrEnum):
    DEVELOPMENT = "development"
    TEST = "test"
    PRODUCTION = "production"
