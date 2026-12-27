from dataclasses import dataclass
from typing import Any

from pydantic import field_validator
from pydantic_settings import BaseSettings, SettingsConfigDict

from app.core.constants import (
    DEFAULT_MAX_FOLLOW_UPS_PER_QUESTION,
    DEFAULT_MAX_TOTAL_FOLLOW_UPS,
    DEFAULT_NUM_QUESTIONS,
    DISCLAIMER,
    EVIDENCE_FUZZY_THRESHOLD,
    FOLLOW_UP_SCORE_CEILING,
    GLOBAL_DAILY_LLM_CALL_BUDGET,
    LLM_DEFAULT_OUTPUT_TOKENS,
    LLM_MAX_NETWORK_RETRIES,
    LLM_MAX_REPAIR_ATTEMPTS,
    MAX_ANSWER_CHARS,
    MAX_AUDIO_BYTES,
    MAX_JD_CHARS,
    MAX_LLM_CALLS_PER_SESSION,
    MAX_PROFILE_ANCHORED_QUESTIONS,
    MAX_RESUME_BYTES,
    MAX_RESUME_CHARS,
    MAX_SESSIONS_PER_USER_PER_DAY,
    MIN_ANSWER_CHARS,
    MIN_ANSWER_WORDS,
    MIN_RESUME_CHARS,
    PROFILE_FUZZY_THRESHOLD,
    RATE_LIMIT_PER_MINUTE,
)
from app.core.enums import AppEnv, EvaluatorVariant, LLMPurpose, Provider


@dataclass(frozen=True)
class ModelConfig:
    provider: str
    model: str
    temperature: float
    timeout_s: float
    max_output_tokens: int


EXAMPLE_JWT_SECRET = "change-me-to-a-long-random-string-with-at-least-32-chars"


class Settings(BaseSettings):
    model_config = SettingsConfigDict(
        env_file=".env",
        env_file_encoding="utf-8",
        extra="ignore",
    )

    # General
    APP_ENV: AppEnv = AppEnv.DEVELOPMENT
    LOG_LEVEL: str = "INFO"
    LOG_CONTENT: bool = False
    CORS_ORIGINS: str = "http://localhost:5173,http://localhost:8080"

    # Database
    DATABASE_URL: str = "postgresql+asyncpg://coach:coach@localhost:5432/coach"
    DB_POOL_SIZE: int = 10

    # Auth
    JWT_SECRET: str = EXAMPLE_JWT_SECRET
    JWT_EXPIRE_MINUTES: int = 1440
    JWT_ALGORITHM: str = "HS256"

    # LLM Providers
    OPENAI_API_KEY: str | None = None
    # Any OpenAI-compatible endpoint (e.g. https://api.groq.com/openai/v1); unset = OpenAI.
    OPENAI_BASE_URL: str | None = None
    # Sent as reasoning_effort to reasoning models (low | medium | high); unset = provider default.
    OPENAI_REASONING_EFFORT: str | None = None
    ANTHROPIC_API_KEY: str | None = None

    LLM_DEFAULT_PROVIDER: Provider = Provider.FAKE
    LLM_FALLBACK_PROVIDER: Provider | None = None

    # Per-purpose Provider & Model overrides
    ROLE_ANALYSIS_PROVIDER: Provider | None = None
    ROLE_ANALYSIS_MODEL: str = ""
    BLUEPRINT_PROVIDER: Provider | None = None
    BLUEPRINT_MODEL: str = ""
    INTERVIEWER_PROVIDER: Provider | None = None
    INTERVIEWER_MODEL: str = ""
    EVALUATOR_PROVIDER: Provider | None = None
    EVALUATOR_MODEL: str = ""
    REPORT_PROVIDER: Provider | None = None
    REPORT_MODEL: str = ""
    JUDGE_PROVIDER: Provider | None = None
    JUDGE_MODEL: str = ""
    CANDIDATE_PROFILE_PROVIDER: Provider | None = None
    CANDIDATE_PROFILE_MODEL: str = ""

    @field_validator(
        "LLM_FALLBACK_PROVIDER",
        "ROLE_ANALYSIS_PROVIDER",
        "BLUEPRINT_PROVIDER",
        "INTERVIEWER_PROVIDER",
        "EVALUATOR_PROVIDER",
        "REPORT_PROVIDER",
        "JUDGE_PROVIDER",
        "CANDIDATE_PROFILE_PROVIDER",
        "OPENAI_API_KEY",
        "OPENAI_BASE_URL",
        "OPENAI_REASONING_EFFORT",
        "ANTHROPIC_API_KEY",
        mode="before",
    )
    @classmethod
    def empty_str_to_none(cls, v: Any) -> Any:
        if isinstance(v, str) and not v.strip():
            return None
        return v

    @field_validator("DATABASE_URL", mode="after")
    @classmethod
    def asyncpg_database_url(cls, v: str) -> str:
        # Managed Postgres hosts hand out postgres:// URLs with libpq options;
        # asyncpg needs the +asyncpg driver, spells sslmode as "ssl" and rejects
        # channel_binding (it would be sent to the server as a setting).
        for prefix in ("postgres://", "postgresql://"):
            if v.startswith(prefix):
                v = "postgresql+asyncpg://" + v[len(prefix) :]
        base, _, query = v.partition("?")
        params = [
            p.replace("sslmode=", "ssl=", 1)
            for p in query.split("&")
            if p and not p.startswith("channel_binding=")
        ]
        return base + ("?" + "&".join(params) if params else "")

    # Temperatures
    ROLE_ANALYSIS_TEMPERATURE: float = 0.2
    BLUEPRINT_TEMPERATURE: float = 0.4
    INTERVIEWER_TEMPERATURE: float = 0.7
    EVALUATOR_TEMPERATURE: float = 0.0
    REPORT_TEMPERATURE: float = 0.3
    JUDGE_TEMPERATURE: float = 0.0
    CANDIDATE_PROFILE_TEMPERATURE: float = 0.0

    # Timeouts (seconds) & retries
    LLM_TIMEOUT_ROLE_ANALYSIS: int = 60
    LLM_TIMEOUT_BLUEPRINT: int = 60
    LLM_TIMEOUT_INTERVIEWER: int = 30
    LLM_TIMEOUT_EVALUATOR: int = 45
    LLM_TIMEOUT_REPORT: int = 60
    LLM_TIMEOUT_JUDGE: int = 60
    LLM_TIMEOUT_CANDIDATE_PROFILE: int = 60
    LLM_MAX_NETWORK_RETRIES: int = LLM_MAX_NETWORK_RETRIES
    LLM_MAX_REPAIR_ATTEMPTS: int = LLM_MAX_REPAIR_ATTEMPTS
    LLM_MAX_OUTPUT_TOKENS: int = LLM_DEFAULT_OUTPUT_TOKENS

    # Voice
    STT_PROVIDER: str = "browser"
    STT_MODEL: str = ""
    TTS_PROVIDER: str = "browser"
    TTS_MODEL: str = ""
    STORE_AUDIO: bool = False
    MAX_AUDIO_BYTES: int = MAX_AUDIO_BYTES
    ALLOWED_AUDIO_TYPES: str = "audio/webm,audio/ogg,audio/wav,audio/mpeg,audio/mp4"

    # Interview defaults
    DEFAULT_NUM_QUESTIONS: int = DEFAULT_NUM_QUESTIONS
    DEFAULT_MAX_FOLLOW_UPS_PER_QUESTION: int = DEFAULT_MAX_FOLLOW_UPS_PER_QUESTION
    DEFAULT_MAX_TOTAL_FOLLOW_UPS: int = DEFAULT_MAX_TOTAL_FOLLOW_UPS
    DEFAULT_EVALUATOR_VARIANT: EvaluatorVariant = EvaluatorVariant.FEW_SHOT
    FOLLOW_UP_SCORE_CEILING: int = FOLLOW_UP_SCORE_CEILING
    MIN_ANSWER_CHARS: int = MIN_ANSWER_CHARS
    MIN_ANSWER_WORDS: int = MIN_ANSWER_WORDS
    MAX_ANSWER_CHARS: int = MAX_ANSWER_CHARS
    MAX_JD_CHARS: int = MAX_JD_CHARS
    MAX_RESUME_BYTES: int = MAX_RESUME_BYTES
    MAX_RESUME_CHARS: int = MAX_RESUME_CHARS
    MIN_RESUME_CHARS: int = MIN_RESUME_CHARS
    MAX_PROFILE_ANCHORED_QUESTIONS: int = MAX_PROFILE_ANCHORED_QUESTIONS
    PROFILE_FUZZY_THRESHOLD: int = PROFILE_FUZZY_THRESHOLD
    EVIDENCE_FUZZY_THRESHOLD: int = EVIDENCE_FUZZY_THRESHOLD
    DISCLAIMER: str = DISCLAIMER

    # Limits
    RATE_LIMIT_PER_MINUTE: int = RATE_LIMIT_PER_MINUTE
    MAX_SESSIONS_PER_USER_PER_DAY: int = MAX_SESSIONS_PER_USER_PER_DAY
    MAX_LLM_CALLS_PER_SESSION: int = MAX_LLM_CALLS_PER_SESSION
    GLOBAL_DAILY_LLM_CALL_BUDGET: int = GLOBAL_DAILY_LLM_CALL_BUDGET

    # Frontend
    VITE_API_BASE_URL: str = "/api"

    @property
    def cors_origins_list(self) -> list[str]:
        return [o.strip() for o in self.CORS_ORIGINS.split(",") if o.strip()]

    @property
    def allowed_audio_types_list(self) -> list[str]:
        return [t.strip() for t in self.ALLOWED_AUDIO_TYPES.split(",") if t.strip()]

    def model_for(
        self, purpose: LLMPurpose | str, provider_override: Provider | str | None = None
    ) -> ModelConfig:
        """Resolve provider/model/sampling for one LLM purpose (Spec §7).

        Model IDs are configuration only; the fake provider needs none.
        """
        p = purpose.value if isinstance(purpose, LLMPurpose) else str(purpose)
        key = p.upper()
        provider = (
            provider_override or getattr(self, f"{key}_PROVIDER") or self.LLM_DEFAULT_PROVIDER
        )
        provider_str = provider.value if isinstance(provider, Provider) else str(provider)
        model = getattr(self, f"{key}_MODEL") or ("fake" if provider_str == Provider.FAKE else "")
        max_tokens = self.LLM_MAX_OUTPUT_TOKENS
        if p in ("report", "blueprint"):
            max_tokens = max(max_tokens, 2500)
        return ModelConfig(
            provider=provider_str,
            model=model,
            temperature=getattr(self, f"{key}_TEMPERATURE"),
            timeout_s=getattr(self, f"LLM_TIMEOUT_{key}"),
            max_output_tokens=max_tokens,
        )

    def production_problems(self) -> list[str]:
        """Startup checks for APP_ENV=production (Spec §19.3)."""
        problems: list[str] = []
        if self.APP_ENV != AppEnv.PRODUCTION:
            return problems
        if len(self.JWT_SECRET) < 32 or self.JWT_SECRET == EXAMPLE_JWT_SECRET:
            problems.append("JWT_SECRET must be at least 32 chars and not the example value")
        if self.LOG_CONTENT:
            problems.append("LOG_CONTENT must be false in production")
        if "*" in self.cors_origins_list:
            problems.append("CORS_ORIGINS must not contain '*' in production")
        return problems

    def missing_model_ids(self) -> list[str]:
        """Purposes routed to a real provider without a configured model id."""
        return [
            p.value
            for p in LLMPurpose
            if self.model_for(p).provider != Provider.FAKE and not self.model_for(p).model
        ]


settings = Settings()
