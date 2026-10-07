from dataclasses import dataclass
from typing import Any, Literal


from pydantic import Field, field_validator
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
    MAX_SESSIONS_PER_USER_PER_DAY,
    MIN_ANSWER_CHARS,
    RATE_LIMIT_PER_MINUTE,
)
from app.core.enums import AppEnv, EvaluatorVariant, LLMPurpose, Provider


@dataclass(frozen=True)
class ModelConfig:
    provider: str
    model: str
    temperature: float
    timeout_s: int
    max_output_tokens: int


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
    JWT_SECRET: str = "change-me-to-a-long-random-string-with-at-least-32-chars"
    JWT_EXPIRE_MINUTES: int = 1440
    JWT_ALGORITHM: str = "HS256"

    # LLM Providers
    OPENAI_API_KEY: str | None = None
    ANTHROPIC_API_KEY: str | None = None

    LLM_DEFAULT_PROVIDER: Provider = Provider.FAKE
    LLM_FALLBACK_PROVIDER: Provider | None = None

    # Per-purpose Provider & Model overrides
    ROLE_ANALYSIS_PROVIDER: Provider | None = None
    ROLE_ANALYSIS_MODEL: str = "gpt-4o-mini"
    BLUEPRINT_PROVIDER: Provider | None = None
    BLUEPRINT_MODEL: str = "gpt-4o-mini"
    INTERVIEWER_PROVIDER: Provider | None = None
    INTERVIEWER_MODEL: str = "gpt-4o"
    EVALUATOR_PROVIDER: Provider | None = None
    EVALUATOR_MODEL: str = "gpt-4o"
    REPORT_PROVIDER: Provider | None = None
    REPORT_MODEL: str = "gpt-4o"
    JUDGE_PROVIDER: Provider | None = None
    JUDGE_MODEL: str = "gpt-4o"

    @field_validator(
        "LLM_FALLBACK_PROVIDER",
        "ROLE_ANALYSIS_PROVIDER",
        "BLUEPRINT_PROVIDER",
        "INTERVIEWER_PROVIDER",
        "EVALUATOR_PROVIDER",
        "REPORT_PROVIDER",
        "JUDGE_PROVIDER",
        "OPENAI_API_KEY",
        "ANTHROPIC_API_KEY",
        mode="before",
    )
    @classmethod
    def empty_str_to_none(cls, v: Any) -> Any:
        if isinstance(v, str) and not v.strip():
            return None
        return v


    # Temperatures
    ROLE_ANALYSIS_TEMPERATURE: float = 0.2
    BLUEPRINT_TEMPERATURE: float = 0.4
    INTERVIEWER_TEMPERATURE: float = 0.7
    EVALUATOR_TEMPERATURE: float = 0.0
    REPORT_TEMPERATURE: float = 0.3
    JUDGE_TEMPERATURE: float = 0.0

    # Timeouts (seconds) & retries
    LLM_TIMEOUT_ROLE_ANALYSIS: int = 60
    LLM_TIMEOUT_BLUEPRINT: int = 60
    LLM_TIMEOUT_INTERVIEWER: int = 30
    LLM_TIMEOUT_EVALUATOR: int = 45
    LLM_TIMEOUT_REPORT: int = 60
    LLM_TIMEOUT_JUDGE: int = 60
    LLM_MAX_NETWORK_RETRIES: int = LLM_MAX_NETWORK_RETRIES
    LLM_MAX_REPAIR_ATTEMPTS: int = LLM_MAX_REPAIR_ATTEMPTS
    LLM_MAX_OUTPUT_TOKENS: int = LLM_DEFAULT_OUTPUT_TOKENS

    # Voice
    STT_PROVIDER: str = "browser"
    STT_MODEL: str = "whisper-1"
    TTS_PROVIDER: str = "browser"
    TTS_MODEL: str = "tts-1"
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
    MAX_ANSWER_CHARS: int = MAX_ANSWER_CHARS
    MAX_JD_CHARS: int = MAX_JD_CHARS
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

    def model_for(self, purpose: LLMPurpose | str) -> ModelConfig:
        """Returns standard configuration for a given LLM purpose."""
        purpose_str = purpose.value if isinstance(purpose, LLMPurpose) else str(purpose)

        provider_map = {
            "role_analysis": self.ROLE_ANALYSIS_PROVIDER,
            "blueprint": self.BLUEPRINT_PROVIDER,
            "interviewer": self.INTERVIEWER_PROVIDER,
            "evaluator": self.EVALUATOR_PROVIDER,
            "report": self.REPORT_PROVIDER,
            "judge": self.JUDGE_PROVIDER,
        }
        model_map = {
            "role_analysis": self.ROLE_ANALYSIS_MODEL,
            "blueprint": self.BLUEPRINT_MODEL,
            "interviewer": self.INTERVIEWER_MODEL,
            "evaluator": self.EVALUATOR_MODEL,
            "report": self.REPORT_MODEL,
            "judge": self.JUDGE_MODEL,
        }
        temp_map = {
            "role_analysis": self.ROLE_ANALYSIS_TEMPERATURE,
            "blueprint": self.BLUEPRINT_TEMPERATURE,
            "interviewer": self.INTERVIEWER_TEMPERATURE,
            "evaluator": self.EVALUATOR_TEMPERATURE,
            "report": self.REPORT_TEMPERATURE,
            "judge": self.JUDGE_TEMPERATURE,
        }
        timeout_map = {
            "role_analysis": self.LLM_TIMEOUT_ROLE_ANALYSIS,
            "blueprint": self.LLM_TIMEOUT_BLUEPRINT,
            "interviewer": self.LLM_TIMEOUT_INTERVIEWER,
            "evaluator": self.LLM_TIMEOUT_EVALUATOR,
            "report": self.LLM_TIMEOUT_REPORT,
            "judge": self.LLM_TIMEOUT_JUDGE,
        }

        # Override max output tokens for narrative report & blueprint
        max_tokens = self.LLM_MAX_OUTPUT_TOKENS
        if purpose_str in ("report", "blueprint"):
            max_tokens = max(max_tokens, 2500)

        chosen_provider = provider_map.get(purpose_str) or self.LLM_DEFAULT_PROVIDER
        chosen_model = model_map.get(purpose_str, "gpt-4o-mini")
        chosen_temp = temp_map.get(purpose_str, 0.2)
        chosen_timeout = timeout_map.get(purpose_str, 60)

        return ModelConfig(
            provider=chosen_provider.value if hasattr(chosen_provider, "value") else str(chosen_provider),
            model=chosen_model,
            temperature=chosen_temp,
            timeout_s=chosen_timeout,
            max_output_tokens=max_tokens,
        )


settings = Settings()
