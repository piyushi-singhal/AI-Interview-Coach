from abc import ABC, abstractmethod
from dataclasses import dataclass, field
import json
import re
import time
from typing import Any, Callable, Generic, Sequence, TypeVar
from uuid import UUID

from pydantic import BaseModel, ValidationError
import structlog
from tenacity import (
    AsyncRetrying,
    retry_if_exception_type,
    stop_after_attempt,
    wait_exponential_jitter,
)

from app.core.config import ModelConfig, settings
from app.core.enums import LLMPurpose, Provider
from app.core.errors import AppError, BudgetExhaustedError, LLMSchemaFailureError, LLMUnavailableError

logger = structlog.get_logger("llm_gateway")

T = TypeVar("T", bound=BaseModel)


@dataclass(frozen=True)
class RenderedPrompt:
    name: str  # e.g. "evaluator.few_shot"
    version: int
    prompt_version_id: int  # FK into prompt_versions
    system: str
    user: str
    variables: dict = field(default_factory=dict)


@dataclass
class LLMResult(Generic[T]):
    parsed: T
    provider: str
    model: str
    latency_ms: int
    input_tokens: int | None
    output_tokens: int | None
    schema_valid_first_try: bool
    repair_attempts: int
    network_retries: int
    first_raw_output: str | None = None


@dataclass
class ProviderResponse:
    raw_text: str
    input_tokens: int | None = None
    output_tokens: int | None = None


class LLMProvider(ABC):
    """Abstract Base Class for all LLM providers (Spec ADR-020)."""

    @abstractmethod
    async def complete_json(
        self,
        *,
        system: str,
        messages: list[dict[str, str]],
        schema: type[BaseModel],
        cfg: ModelConfig,
    ) -> ProviderResponse:
        """Executes LLM completion and returns the raw JSON string and token usage."""
        pass


class FakeLLMProvider(LLMProvider):
    """Deterministic, offline LLM provider for testing and Phase 1/2 development (R2)."""

    def __init__(
        self,
        script: dict[str, list[str | dict | Callable[[RenderedPrompt], str | dict]]] | None = None,
    ) -> None:
        self.script = {k: list(v) for k, v in (script or {}).items()}
        self.calls: list[tuple[str, dict]] = []
        self.active_prompt: RenderedPrompt | None = None

    def set_active_prompt(self, prompt: RenderedPrompt) -> None:
        self.active_prompt = prompt

    async def complete_json(
        self,
        *,
        system: str,
        messages: list[dict[str, str]],
        schema: type[BaseModel],
        cfg: ModelConfig,
    ) -> ProviderResponse:
        prompt_name = self.active_prompt.name if self.active_prompt else "unknown"
        prompt_vars = self.active_prompt.variables if self.active_prompt else {}
        self.calls.append((prompt_name, prompt_vars))

        # 1. Check if a scripted response exists for this prompt
        if prompt_name in self.script and self.script[prompt_name]:
            item = self.script[prompt_name].pop(0)
            if callable(item) and self.active_prompt is not None:
                val = item(self.active_prompt)
            else:
                val = item
            raw_text = json.dumps(val) if isinstance(val, dict) else str(val)
            return ProviderResponse(raw_text=raw_text, input_tokens=50, output_tokens=50)

        # 2. Built-in deterministic handlers based on prompt name
        return self._generate_deterministic_response(prompt_name, prompt_vars, schema)

    def _generate_deterministic_response(
        self,
        prompt_name: str,
        variables: dict[str, Any],
        schema: type[BaseModel],
    ) -> ProviderResponse:
        role_title = variables.get("role_title", "Software Engineer")
        stage_mix = variables.get("stage_mix", {"warmup": 1, "core": 4, "scenario": 2, "behavioral": 1})
        num_questions = variables.get("num_questions", sum(stage_mix.values()) if isinstance(stage_mix, dict) else 8)

        if "role_analysis" in prompt_name:
            data = {
                "title": role_title,
                "summary": f"Comprehensive role profile for {role_title}.",
                "skills": {
                    "required": ["Python", "System Design", "Distributed Systems", "SQL"],
                    "preferred": ["Docker", "AsyncIO", "FastAPI"],
                },
                "responsibilities": [
                    "Design, implement, and maintain scalable distributed architectures.",
                    "Collaborate with cross-functional teams to deliver production systems.",
                ],
                "competencies": [
                    {
                        "id": "system_design",
                        "name": "System Architecture & Scalability",
                        "category": "technical",
                        "weight": 0.35,
                        "description": "Ability to design scalable, reliable distributed systems with appropriate trade-offs.",
                    },
                    {
                        "id": "problem_solving",
                        "name": "Algorithmic Problem Solving",
                        "category": "problem_solving",
                        "weight": 0.25,
                        "description": "Systematic decomposition of complex problems and evaluating edge cases.",
                    },
                    {
                        "id": "communication",
                        "name": "Technical Communication",
                        "category": "communication",
                        "weight": 0.20,
                        "description": "Clarity of technical explanations and structured rationale.",
                    },
                    {
                        "id": "teamwork",
                        "name": "Ownership and Collaboration",
                        "category": "behavioral",
                        "weight": 0.20,
                        "description": "Demonstrates accountability, conflict resolution, and peer mentorship.",
                    },
                ],
                "keywords": ["distributed", "scalability", "async", "resilience"],
            }
            return ProviderResponse(raw_text=json.dumps(data), input_tokens=100, output_tokens=150)

        elif "blueprint" in prompt_name:
            items = []
            seq = 1
            # Build according to stage_mix
            for stage, count in stage_mix.items():
                for _ in range(count):
                    items.append({
                        "sequence_no": seq,
                        "stage": stage,
                        "competency": "system_design" if stage in ("core", "scenario") else "communication",
                        "difficulty": "medium",
                        "question_type": "technical" if stage in ("core", "scenario") else "background",
                        "question_text": f"Question {seq} ({stage}): Describe your approach to engineering a resilient service.",
                        "objective": f"Evaluate competency in {stage} context.",
                        "expected_evidence": [
                            "Mentions trade-offs explicitly",
                            "Names concrete architectural patterns",
                            "Considers failure modes",
                        ],
                        "follow_up_allowed": True,
                        "max_follow_ups": 2,
                    })
                    seq += 1
            data = {"items": items}
            return ProviderResponse(raw_text=json.dumps(data), input_tokens=200, output_tokens=300)

        elif "interviewer" in prompt_name:
            msg_type = variables.get("message_type", "question")
            if msg_type == "opening":
                msg = f"Hello! Welcome to your interview for {role_title}. Let's get started with a brief introduction about your recent technical work."
            elif msg_type == "closing":
                msg = "That concludes our interview session for today. Thank you for your time, and your evaluation report is now available."
            elif msg_type == "follow_up":
                msg = "Could you elaborate further on how you handled failure modes and data consistency in that scenario?"
            else:
                msg = f"Let's move on to the next topic. How do you design for scalability under high write throughput?"

            data = {"message": msg, "targets_gap": None}
            return ProviderResponse(raw_text=json.dumps(data), input_tokens=120, output_tokens=60)

        elif "evaluator" in prompt_name:
            # Deterministic scoring based on answer length/words
            answer = str(variables.get("candidate_answer", ""))
            words = answer.split()
            word_count = len(words)

            if word_count >= 50:
                score = 4
                evidence_text = " ".join(words[:15]) if words else "comprehensive explanation"
                strengths = ["Structured approach", "Identified key trade-offs"]
                gaps = ["Could elaborate on operational monitoring"]
                follow_up_needed = False
            elif word_count >= 20:
                score = 3
                evidence_text = " ".join(words[:10]) if words else "moderate explanation"
                strengths = ["Understood fundamental principles"]
                gaps = ["Lacked depth in failure mode handling"]
                follow_up_needed = True
            else:
                score = 2
                evidence_text = " ".join(words[:5]) if words else "brief response"
                strengths = ["Attempted the question"]
                gaps = ["Answer was brief and missed core requirements"]
                follow_up_needed = True

            data = {
                "score": score,
                "communication_score": min(5, score + 1),
                "score_rationale": f"Candidate demonstrated score level {score} with {word_count} words of technical detail.",
                "evidence": [evidence_text],
                "strengths": strengths,
                "gaps": gaps,
                "suggested_improvement": "Provide concrete examples with trade-off analysis.",
                "follow_up_needed": follow_up_needed,
                "follow_up_reason": "Explore edge-case handling" if follow_up_needed else None,
                "flags": [],
            }
            return ProviderResponse(raw_text=json.dumps(data), input_tokens=300, output_tokens=200)

        elif "report" in prompt_name:
            data = {
                "summary": f"Strong technical foundation demonstrated for the {role_title} role.",
                "strengths": [
                    "Solid understanding of core architectural paradigms.",
                    "Articulate communication and structured explanation.",
                ],
                "improvement_areas": [
                    "Deepen operational and monitoring observability practices.",
                    "Provide more quantitative metrics in project descriptions.",
                ],
                "action_plan": [
                    "Review failure injection and chaos engineering concepts.",
                    "Practice structured STAR methodology responses for behavioral questions.",
                ],
                "practice_questions": [
                    "How would you design a distributed rate limiter?",
                    "Describe a production outage you investigated and resolved.",
                ],
            }
            return ProviderResponse(raw_text=json.dumps(data), input_tokens=400, output_tokens=300)

        elif "judge" in prompt_name:
            data = {
                "verdict": "pass",
                "reason": "The candidate question is directly relevant to the competency and stage.",
            }
            return ProviderResponse(raw_text=json.dumps(data), input_tokens=100, output_tokens=50)

        # Fallback to schema default if possible
        try:
            sample_instance = schema.model_construct()
            return ProviderResponse(raw_text=sample_instance.model_dump_json(), input_tokens=10, output_tokens=10)
        except Exception:
            return ProviderResponse(raw_text="{}", input_tokens=5, output_tokens=5)


class OpenAIProvider(LLMProvider):
    """OpenAI API adapter using async client and native JSON schema structured outputs."""

    def __init__(self, api_key: str | None = None) -> None:
        self.api_key = api_key or settings.OPENAI_API_KEY
        self._client: Any = None

    def _get_client(self) -> Any:
        if self._client is None:
            if not self.api_key:
                raise LLMUnavailableError("OPENAI_API_KEY is not configured")
            from openai import AsyncOpenAI

            self._client = AsyncOpenAI(api_key=self.api_key, max_retries=0)
        return self._client

    async def complete_json(
        self,
        *,
        system: str,
        messages: list[dict[str, str]],
        schema: type[BaseModel],
        cfg: ModelConfig,
    ) -> ProviderResponse:
        client = self._get_client()
        call_messages = [{"role": "system", "content": system}] + messages

        try:
            response = await client.chat.completions.create(
                model=cfg.model,
                messages=call_messages,
                response_format={"type": "json_object"},
                temperature=cfg.temperature,
                max_tokens=cfg.max_output_tokens,
                timeout=cfg.timeout_s,
            )
            raw_text = response.choices[0].message.content or "{}"
            usage = response.usage
            return ProviderResponse(
                raw_text=raw_text,
                input_tokens=usage.prompt_tokens if usage else None,
                output_tokens=usage.completion_tokens if usage else None,
            )
        except Exception as e:
            logger.error("openai_completion_error", error=str(e))
            raise LLMUnavailableError(f"OpenAI error: {str(e)}") from e


class AnthropicProvider(LLMProvider):
    """Anthropic API adapter using forced tool use structured outputs."""

    def __init__(self, api_key: str | None = None) -> None:
        self.api_key = api_key or settings.ANTHROPIC_API_KEY
        self._client: Any = None

    def _get_client(self) -> Any:
        if self._client is None:
            if not self.api_key:
                raise LLMUnavailableError("ANTHROPIC_API_KEY is not configured")
            from anthropic import AsyncAnthropic

            self._client = AsyncAnthropic(api_key=self.api_key, max_retries=0)
        return self._client

    async def complete_json(
        self,
        *,
        system: str,
        messages: list[dict[str, str]],
        schema: type[BaseModel],
        cfg: ModelConfig,
    ) -> ProviderResponse:
        client = self._get_client()
        tool_name = "emit_result"
        tool_definition = {
            "name": tool_name,
            "description": "Emits the structured result conforming to schema.",
            "input_schema": schema.model_json_schema(),
        }

        try:
            response = await client.messages.create(
                model=cfg.model,
                system=system,
                messages=messages,
                tools=[tool_definition],
                tool_choice={"type": "tool", "name": tool_name},
                temperature=cfg.temperature,
                max_tokens=cfg.max_output_tokens,
                timeout=cfg.timeout_s,
            )
            # Find tool use block
            tool_input = {}
            for block in response.content:
                if block.type == "tool_use" and block.name == tool_name:
                    tool_input = block.input
                    break
            raw_text = json.dumps(tool_input)
            usage = response.usage
            return ProviderResponse(
                raw_text=raw_text,
                input_tokens=usage.input_tokens if usage else None,
                output_tokens=usage.output_tokens if usage else None,
            )
        except Exception as e:
            logger.error("anthropic_completion_error", error=str(e))
            raise LLMUnavailableError(f"Anthropic error: {str(e)}") from e


class LLMGateway:
    """Central gateway for all LLM calls: structured outputs, repair loop, retries, audit logging."""

    def __init__(
        self,
        providers: dict[str, LLMProvider] | None = None,
        db_audit_callback: Callable[..., Any] | None = None,
    ) -> None:
        self.providers: dict[str, LLMProvider] = providers or {
            "fake": FakeLLMProvider(),
            "openai": OpenAIProvider(),
            "anthropic": AnthropicProvider(),
        }
        self.db_audit_callback = db_audit_callback
        self.session_call_counts: dict[str, int] = {}
        self.daily_call_count: int = 0

    def get_provider(self, provider_name: str) -> LLMProvider:
        prov = self.providers.get(provider_name.lower())
        if not prov:
            logger.warning("provider_not_found_fallback_fake", requested=provider_name)
            return self.providers["fake"]
        return prov

    def _strip_markdown_fences(self, text: str) -> str:
        """Strips markdown code fences like ```json ... ``` defensively."""
        text = text.strip()
        match = re.search(r"```(?:json)?\s*([\s\S]*?)\s*```", text)
        if match:
            return match.group(1).strip()
        return text

    async def generate(
        self,
        *,
        prompt: RenderedPrompt,
        schema: type[T],
        purpose: LLMPurpose,
        validators: Sequence[Callable[[T], None]] = (),
        session_id: UUID | None = None,
        turn_id: UUID | None = None,
        config_override: ModelConfig | None = None,
    ) -> LLMResult[T]:
        """Executes LLM generation with automatic retries, schema repair, and audit logging."""
        cfg = config_override or settings.model_for(purpose)

        # 1. Budget guard (Spec §11.2, §19.4)
        if session_id:
            sess_str = str(session_id)
            curr = self.session_call_counts.get(sess_str, 0)
            if curr >= settings.MAX_LLM_CALLS_PER_SESSION:
                raise BudgetExhaustedError(f"Per-session LLM call limit reached ({settings.MAX_LLM_CALLS_PER_SESSION})")
            self.session_call_counts[sess_str] = curr + 1

        if self.daily_call_count >= settings.GLOBAL_DAILY_LLM_CALL_BUDGET:
            raise BudgetExhaustedError("Global daily LLM call budget exhausted")
        self.daily_call_count += 1

        provider = self.get_provider(cfg.provider)
        if isinstance(provider, FakeLLMProvider):
            provider.set_active_prompt(prompt)

        messages = [{"role": "user", "content": prompt.user}]
        system = prompt.system

        first_raw_output: str | None = None
        network_retries = 0
        repair_attempts = 0
        start_time = time.perf_counter()

        # 2. Bounded repair loop (Spec §11.2 step 4)
        for attempt in range(settings.LLM_MAX_REPAIR_ATTEMPTS + 1):
            repair_attempts = attempt
            call_start = time.perf_counter()

            # Network retry wrapper via tenacity
            async for attempt_retrier in AsyncRetrying(
                reraise=True,
                stop=stop_after_attempt(settings.LLM_MAX_NETWORK_RETRIES + 1),
                wait=wait_exponential_jitter(initial=1, max=10),
                retry=retry_if_exception_type((TimeoutError, ConnectionError)),
            ):
                with attempt_retrier:
                    if attempt_retrier.retry_state.attempt_number > 1:
                        network_retries += 1
                    resp = await provider.complete_json(
                        system=system,
                        messages=messages,
                        schema=schema,
                        cfg=cfg,
                    )

            if first_raw_output is None:
                first_raw_output = resp.raw_text

            clean_text = self._strip_markdown_fences(resp.raw_text)

            # Validate output
            try:
                data = json.loads(clean_text)
                parsed = schema.model_validate(data)

                # Run custom semantic validators (raises ValueError on failure)
                for val_fn in validators:
                    val_fn(parsed)

                # Validation succeeded!
                latency_ms = int((time.perf_counter() - start_time) * 1000)
                schema_valid_first_try = (attempt == 0)

                result = LLMResult(
                    parsed=parsed,
                    provider=cfg.provider,
                    model=cfg.model,
                    latency_ms=latency_ms,
                    input_tokens=resp.input_tokens,
                    output_tokens=resp.output_tokens,
                    schema_valid_first_try=schema_valid_first_try,
                    repair_attempts=repair_attempts,
                    network_retries=network_retries,
                    first_raw_output=first_raw_output,
                )

                if self.db_audit_callback:
                    await self.db_audit_callback(
                        session_id=session_id,
                        turn_id=turn_id,
                        purpose=purpose.value,
                        prompt_version_id=prompt.prompt_version_id,
                        provider=cfg.provider,
                        model=cfg.model,
                        latency_ms=latency_ms,
                        input_tokens=resp.input_tokens,
                        output_tokens=resp.output_tokens,
                        schema_valid_first_try=schema_valid_first_try,
                        repair_attempts=repair_attempts,
                        network_retries=network_retries,
                        status="ok",
                        error_code=None,
                    )

                return result

            except (json.JSONDecodeError, ValidationError, ValueError) as err:
                logger.warning(
                    "llm_schema_validation_failed",
                    attempt=attempt,
                    max_attempts=settings.LLM_MAX_REPAIR_ATTEMPTS,
                    error=str(err),
                )
                if attempt < settings.LLM_MAX_REPAIR_ATTEMPTS:
                    messages.append({"role": "assistant", "content": resp.raw_text})
                    messages.append({
                        "role": "user",
                        "content": (
                            f"Your previous output was invalid: {str(err)}. "
                            "Return ONLY the corrected JSON object matching the schema. "
                            "No commentary, no markdown."
                        ),
                    })
                else:
                    latency_ms = int((time.perf_counter() - start_time) * 1000)
                    if self.db_audit_callback:
                        await self.db_audit_callback(
                            session_id=session_id,
                            turn_id=turn_id,
                            purpose=purpose.value,
                            prompt_version_id=prompt.prompt_version_id,
                            provider=cfg.provider,
                            model=cfg.model,
                            latency_ms=latency_ms,
                            input_tokens=resp.input_tokens,
                            output_tokens=resp.output_tokens,
                            schema_valid_first_try=False,
                            repair_attempts=repair_attempts,
                            network_retries=network_retries,
                            status="error",
                            error_code="llm_schema_failure",
                        )
                    raise LLMSchemaFailureError(
                        f"LLM output failed schema validation after {settings.LLM_MAX_REPAIR_ATTEMPTS} repairs: {str(err)}"
                    )

        raise LLMSchemaFailureError("Exceeded repair attempts")
