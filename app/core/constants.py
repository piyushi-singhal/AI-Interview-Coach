"""Core constants and defaults for the AI Interview Coach platform."""

# Authoritative disclaimer (Spec §19.5)
DISCLAIMER = (
    "This score is a practice signal produced by an AI system. "
    "It is not an objective assessment of your ability and must not be used for hiring decisions."
)

# Interview limits and defaults (Spec §4.3)
DEFAULT_NUM_QUESTIONS = 8
MIN_QUESTIONS = 4
MAX_QUESTIONS = 12

DEFAULT_MAX_FOLLOW_UPS_PER_QUESTION = 2
MIN_FOLLOW_UPS_PER_QUESTION = 0
MAX_FOLLOW_UPS_PER_QUESTION = 3

DEFAULT_MAX_TOTAL_FOLLOW_UPS = 5
MIN_TOTAL_FOLLOW_UPS = 0
MAX_TOTAL_FOLLOW_UPS = 10

FOLLOW_UP_SCORE_CEILING = 4
MIN_ANSWER_CHARS = 15
MAX_ANSWER_CHARS = 4000
MAX_JD_CHARS = 8000
MIN_ANSWER_WORDS = 3

# Candidate profile (resume) extraction
MAX_RESUME_BYTES = 2 * 1024 * 1024
MAX_RESUME_CHARS = 20_000
MIN_RESUME_CHARS = 200
MAX_PROFILE_ANCHORED_QUESTIONS = 3
PROFILE_FUZZY_THRESHOLD = 85

# Scoring & weights (Spec §4.3)
SCORE_MIN = 1
SCORE_MAX = 5

CATEGORY_WEIGHTS: dict[str, float] = {
    "technical": 0.35,
    "problem_solving": 0.25,
    "communication": 0.20,
    "behavioral": 0.20,
}

# Grounding (Spec §4.3)
EVIDENCE_FUZZY_THRESHOLD = 90

# LLM limits & repair
LLM_MAX_REPAIR_ATTEMPTS = 2
LLM_MAX_NETWORK_RETRIES = 3
LLM_DEFAULT_OUTPUT_TOKENS = 1500

# Public demo guards (Spec §19.4)
RATE_LIMIT_PER_MINUTE = 60
AUTH_RATE_LIMIT_PER_MINUTE = 10
MAX_SESSIONS_PER_USER_PER_DAY = 10
MAX_LLM_CALLS_PER_SESSION = 60
GLOBAL_DAILY_LLM_CALL_BUDGET = 2000

# Audio limits
MAX_AUDIO_BYTES = 10 * 1024 * 1024  # 10 MB
ALLOWED_AUDIO_TYPES = [
    "audio/webm",
    "audio/ogg",
    "audio/wav",
    "audio/mpeg",
    "audio/mp4",
]
