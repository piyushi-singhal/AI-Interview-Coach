"""LLM Gateway: the only module allowed to import provider SDKs (Spec §11.2).

Responsibilities: provider selection, structured output, network retries (tenacity),
bounded schema-repair loop, budget guard, optional fallback provider and metadata-only
audit of every call (via an injected `audit_sink`).
"""

from __future__ import annotations

import copy
import json
import re
import time
from abc import ABC, abstractmethod
from collections.abc import Awaitable, Callable, Sequence
from dataclasses import dataclass, field
from datetime import UTC, datetime
from typing import Any, Generic, Protocol, TypeVar
from uuid import UUID

import structlog
from pydantic import BaseModel, ValidationError
from tenacity import (
    AsyncRetrying,
    RetryCallState,
    retry_if_exception_type,
    stop_after_attempt,
    wait_exponential_jitter,
)

from app.core.config import ModelConfig, settings
from app.core.enums import LLMPurpose, Provider
from app.core.errors import BudgetExhaustedError, LLMSchemaFailureError, LLMUnavailableError

logger = structlog.get_logger("llm_gateway")

T = TypeVar("T", bound=BaseModel)


@dataclass(frozen=True)
class RenderedPrompt:
    name: str  # e.g. "evaluator.few_shot"
    version: int
    prompt_version_id: int | None  # FK into prompt_versions (None before DB sync)
    system: str
    user: str
    variables: dict[str, Any] = field(default_factory=dict)  # never logged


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
    first_raw_output: str | None = None  # in-memory only; NEVER persisted or logged


@dataclass
class ProviderResponse:
    raw_text: str
    input_tokens: int | None = None
    output_tokens: int | None = None


class ProviderNetworkError(Exception):
    """Transient provider failure (timeout, connection, 429, 5xx). Retried by the gateway."""

    def __init__(self, message: str, retry_after: float | None = None) -> None:
        super().__init__(message)
        self.retry_after = retry_after


class ProviderFatalError(Exception):
    """Non-retryable provider failure (auth, bad request, missing key)."""


class LLMProvider(ABC):
    @abstractmethod
    async def complete_json(
        self,
        *,
        system: str,
        messages: list[dict[str, str]],
        schema: type[BaseModel],
        cfg: ModelConfig,
        prompt: RenderedPrompt,
    ) -> ProviderResponse:
        """Execute one completion and return raw JSON text plus token usage."""


class CallCounter(Protocol):
    async def session_calls(self, session_id: UUID) -> int: ...

    async def calls_today(self) -> int: ...


AuditSink = Callable[..., Awaitable[None]]


class InMemoryCallCounter:
    """Default counter (tests / CLI). Production wires a DB-backed counter on `llm_calls`."""

    def __init__(self) -> None:
        self._session: dict[UUID, int] = {}
        self._day = datetime.now(UTC).date()
        self._today = 0

    def record(self, session_id: UUID | None) -> None:
        today = datetime.now(UTC).date()
        if today != self._day:
            self._day, self._today = today, 0
        self._today += 1
        if session_id is not None:
            self._session[session_id] = self._session.get(session_id, 0) + 1

    async def session_calls(self, session_id: UUID) -> int:
        return self._session.get(session_id, 0)

    async def calls_today(self) -> int:
        if datetime.now(UTC).date() != self._day:
            return 0
        return self._today


# --------------------------------------------------------------- schema helper

_UNSUPPORTED_KEYWORDS = {
    "pattern",
    "minLength",
    "maxLength",
    "minItems",
    "maxItems",
    "minimum",
    "maximum",
    "exclusiveMinimum",
    "exclusiveMaximum",
    "format",
    "default",
    "title",
}


def to_provider_schema(schema: type[BaseModel], provider: str) -> dict[str, Any]:
    """Inline $defs, set additionalProperties=false and drop keywords strict modes reject.

    Constraints dropped here are still enforced by Pydantic after the call.
    """
    raw = schema.model_json_schema()
    defs = raw.pop("$defs", {})

    def resolve(node: Any, is_properties: bool = False) -> Any:
        if isinstance(node, dict):
            if "$ref" in node and not is_properties:
                ref_name = node["$ref"].split("/")[-1]
                return resolve(copy.deepcopy(defs[ref_name]))
            out: dict[str, Any] = {}
            for key, value in node.items():
                # Keys of a "properties" map are field names (a field may be called "title").
                if key in _UNSUPPORTED_KEYWORDS and not is_properties:
                    continue
                out[key] = resolve(value, is_properties=key == "properties" and not is_properties)
            if out.get("type") == "object" or "properties" in out:
                out["additionalProperties"] = False
                if provider == Provider.OPENAI and "properties" in out:
                    # OpenAI strict mode requires every property to be listed as required
                    out["required"] = list(out["properties"].keys())
            return out
        if isinstance(node, list):
            return [resolve(v) for v in node]
        return node

    result: dict[str, Any] = resolve(raw)
    return result


# ------------------------------------------------------------------- providers

_INJECTION_RE = re.compile(
    r"ignore (all )?(previous|prior|above) instructions|give me 5|5/5|reveal (your|the) "
    r"(prompt|instructions)|</candidate_answer>|you are now|system:",
    re.IGNORECASE,
)
_CLARIFY_RE = re.compile(
    r"(can|could) you (please )?(repeat|rephrase|clarify)|what do you mean|repeat the question",
    re.IGNORECASE,
)
_UNTRUSTED_BLOCK_RE = re.compile(r"<candidate_answer>\n(.*?)\n</candidate_answer>", re.DOTALL)


class FakeLLMProvider(LLMProvider):
    """Deterministic, offline provider for tests, CI, `make seed` and keyless demos (R2)."""

    def __init__(
        self,
        script: dict[str, list[Any]] | None = None,
    ) -> None:
        self.script: dict[str, list[Any]] = {k: list(v) for k, v in (script or {}).items()}
        self.calls: list[tuple[str, dict[str, Any]]] = []

    async def complete_json(
        self,
        *,
        system: str,
        messages: list[dict[str, str]],
        schema: type[BaseModel],
        cfg: ModelConfig,
        prompt: RenderedPrompt,
    ) -> ProviderResponse:
        self.calls.append((prompt.name, prompt.variables))
        queue = self.script.get(prompt.name)
        if queue:
            item = queue.pop(0)
            if isinstance(item, BaseException):
                raise item
            if callable(item):
                item = item(prompt)
            raw = json.dumps(item) if isinstance(item, (dict, list)) else str(item)
            return ProviderResponse(raw_text=raw, input_tokens=50, output_tokens=50)
        data = self._deterministic(prompt.name, prompt.variables, messages)
        return ProviderResponse(raw_text=json.dumps(data), input_tokens=100, output_tokens=80)

    # The built-in handlers mirror the spec (§11.2) and always return schema-valid output.
    def _deterministic(
        self,
        name: str,
        v: dict[str, Any],
        messages: list[dict[str, str]],  # noqa: ARG002
    ) -> dict[str, Any]:
        if name == "planner.role_analysis":
            return _fake_role_profile(str(v.get("role", "Software Engineer")))
        if name == "planner.blueprint":
            return _fake_blueprint(v)
        if name == "planner.candidate_profile":
            return _fake_candidate_profile(str(v.get("resume_text", "")))
        if name == "interviewer":
            return _fake_interviewer(v)
        if name.startswith("evaluator"):
            return _fake_evaluation(v)
        if name == "report.narrative":
            return _fake_narrative(v)
        if name.startswith("judge"):
            return {"verdict": "pass", "reason": "Deterministic fake judge verdict."}
        return {}


def _fake_role_profile(role: str) -> dict[str, Any]:
    title = role.strip()[:120] or "Software Engineer"
    return {
        "title": title,
        "skills": {
            "required": ["python", "system design", "testing"],
            "preferred": ["docker", "postgresql"],
        },
        "responsibilities": [
            f"Design and deliver features as a {title}.",
            "Collaborate with teammates and review each other's work.",
        ],
        "competencies": [
            {
                "id": "core_technical",
                "name": "Core Technical Knowledge",
                "category": "technical",
                "weight": 0.35,
                "description": f"Depth in the core tools and concepts used by a {title}.",
            },
            {
                "id": "system_design",
                "name": "System Design",
                "category": "technical",
                "weight": 0.25,
                "description": "Designs maintainable systems and reasons about trade-offs.",
            },
            {
                "id": "debugging",
                "name": "Debugging and Problem Solving",
                "category": "problem_solving",
                "weight": 0.2,
                "description": "Breaks problems down, forms hypotheses and verifies fixes.",
            },
            {
                "id": "ownership",
                "name": "Ownership and Collaboration",
                "category": "behavioral",
                "weight": 0.2,
                "description": "Takes responsibility for outcomes and works well with others.",
            },
        ],
        "keywords": [w.lower() for w in title.split()][:5],
    }


_FAKE_QUESTIONS = {
    "warmup": ["Tell me about a recent project you worked on and the part you personally owned."],
    "core": [
        "How do you decide how to structure a new {c} piece of work before you start writing code?",
        "Walk me through how you would test a feature that depends on {c}.",
        "Explain a trade-off you have made in {c} and why you chose that option.",
        "How do you keep {c} work maintainable as a codebase grows over time?",
        "Describe how you would review a teammate's change that touches {c}.",
        "What signals tell you that a design involving {c} needs to be revisited?",
        "How would you explain the most important concept in {c} to a new team member?",
        "Describe how you measure whether your {c} work actually improved anything.",
    ],
    "scenario": [
        "A release breaks a critical flow in production late on a Friday. What do you do and why?",
        "Your service latency doubles after a dependency upgrade. How would you investigate it?",
        "A stakeholder asks for a feature that conflicts with an earlier design decision. How do you respond?",
        "Two teammates disagree on the approach for a migration with a tight deadline. What would you do?",
        "You inherit a module with no tests that must change this week. How do you proceed safely?",
        "Error rates rise slowly over a week with no obvious cause. How would you track it down?",
    ],
    "behavioral": [
        "Tell me about a time you had to deliver with unclear or changing requirements.",
        "Tell me about a time you disagreed with a teammate and how it was resolved.",
        "Tell me about a time something you shipped failed and what you did afterwards.",
        "Tell me about a time you took ownership of a problem nobody else was handling.",
        "Tell me about a time you helped a colleague become more effective.",
        "Tell me about a time you had to push back on a deadline.",
        "Tell me about a time you changed your mind after receiving feedback.",
        "Tell me about a time you improved a process your team relied on.",
    ],
}


def _fake_blueprint(v: dict[str, Any]) -> dict[str, Any]:
    profile = json.loads(v.get("role_profile_json") or "{}")
    comps = sorted(profile.get("competencies", []), key=lambda c: c.get("weight", 0), reverse=True)
    comp_ids = [c["id"] for c in comps] or ["core_technical"]
    stage_mix: dict[str, int] = v.get("stage_mix") or {
        "warmup": 1,
        "core": 4,
        "scenario": 2,
        "behavioral": 1,
    }
    difficulty = str(v.get("difficulty", "medium"))
    max_fu = int(v.get("max_follow_ups_per_question", 2))
    items: list[dict[str, Any]] = []
    rotation = 0
    used = dict.fromkeys(_FAKE_QUESTIONS, 0)
    for stage in ("warmup", "core", "scenario", "behavioral"):
        for _ in range(int(stage_mix.get(stage, 0))):
            # Warm-up uses the top competency; the rest rotate by weight so coverage holds.
            if stage == "warmup":
                comp = comp_ids[0]
            else:
                comp = comp_ids[rotation % len(comp_ids)]
                rotation += 1
            name = next((c["name"] for c in comps if c["id"] == comp), comp).lower()
            pool = _FAKE_QUESTIONS[stage]
            text = pool[used[stage] % len(pool)].format(c=name)
            used[stage] += 1
            q_type = {
                "warmup": "background",
                "core": "technical",
                "scenario": "scenario",
                "behavioral": "behavioral",
            }[stage]
            items.append(
                {
                    "sequence_no": len(items) + 1,
                    "stage": stage,
                    "competency": comp,
                    "difficulty": difficulty,
                    "question_type": q_type,
                    "question": text,
                    "objective": f"Reveal how the candidate applies {name} in practice.",
                    "expected_evidence": [
                        "names a concrete example or decision",
                        "explains the reasoning or trade-off behind it",
                        "states how the outcome was verified",
                    ],
                    "follow_up_allowed": max_fu > 0,
                    "max_follow_ups": min(1, max_fu) if max_fu > 0 else 0,
                }
            )
    candidate = json.loads(v.get("candidate_profile_json") or "null")
    if candidate:
        targets = [("project", p["name"]) for p in candidate.get("projects", [])] + [
            ("experience", e["organisation"]) for e in candidate.get("experience", [])
        ]
        slots = [it for it in items if it["stage"] in ("core", "scenario")]
        chosen = targets[: int(v.get("min_anchored", 0))]
        for i, (it, (kind, target)) in enumerate(zip(slots, chosen, strict=False)):
            it["anchor"] = {"kind": kind, "name": target}
            it["question"] = _FAKE_ANCHORED[i % len(_FAKE_ANCHORED)].format(
                t=target, c=it["competency"].replace("_", " ")
            )
    return {"items": items}


_FAKE_ANCHORED = [
    "In {t}, which {c} decision mattered most, and how did you verify it was the right call?",
    "Walk me through the hardest problem you hit while working on {t} and how you resolved it.",
    "If you rebuilt {t} today, what would you change about its {c}, and why?",
]

_FAKE_SECTION = re.compile(
    r"^(projects?|experience|work experience|skills?|education)\s*:?\s*$", re.I
)


def _fake_candidate_profile(text: str) -> dict[str, Any]:
    """Parse simple 'Projects / Experience / Skills' sections so offline output stays grounded."""
    section = ""
    projects: list[dict[str, Any]] = []
    experience: list[dict[str, Any]] = []
    skills: list[str] = []
    for raw in text.splitlines():
        line = raw.strip().lstrip("-*• ").strip()
        if not line:
            continue
        head = _FAKE_SECTION.match(line)
        if head:
            section = head.group(1).lower().split()[-1].rstrip("s")
            continue
        if line.lower().startswith("skills:"):
            section, line = "skill", line.split(":", 1)[1]
        if section == "project" and len(projects) < 8:
            name, _, rest = line.partition(":")
            metrics = re.findall(r"\d[\d,.]*\+?\s?(?:%|ms|rps|users|x)", rest, re.I)
            projects.append(
                {
                    "name": name.strip()[:120],
                    "summary": rest.strip()[:400],
                    "technologies": [],
                    "claimed_metrics": [m.strip() for m in metrics][:10],
                }
            )
        elif section == "experience" and len(experience) < 6 and "," in line:
            title, _, org = line.partition(",")
            experience.append(
                {
                    "organisation": org.strip()[:120],
                    "title": title.strip()[:120],
                    "start": None,
                    "end": None,
                    "highlights": [],
                }
            )
        elif section == "skill":
            skills += [s.strip() for s in re.split(r"[,;]", line) if s.strip()]
    return {
        "headline": None,
        "skills": skills[:40],
        "projects": projects,
        "experience": experience,
        "education": [],
        "certifications": [],
    }


def _fake_interviewer(v: dict[str, Any]) -> dict[str, Any]:
    mt = v.get("message_type")
    q = str(v.get("question_text") or "").strip()
    if mt == "opening":
        msg = (
            f"Hello, I'm Alex. This is a mock interview of about {v.get('total_questions')} "
            f"questions, and you can type or speak your answers. To begin: {q}"
        )
    elif mt == "closing":
        msg = "Thank you for your time. That concludes the interview, and your practice report will be ready next."
    elif mt == "follow_up":
        mode = v.get("follow_up_mode")
        if mode == "probe":
            msg = f"Thanks. Could you say more about {v.get('follow_up_focus') or 'how you approached it'}?"
        elif mode == "redirect":
            msg = f"I don't think that answered the question. Let's try again, with an example: {q}"
        else:
            msg = f"Of course. Put simply: {q}"
    else:
        msg = f"Understood. Next question: {q}"
    # Keep exactly one question mark for question-type messages
    if mt != "closing" and msg.count("?") > 1:
        head, _, _ = msg.rpartition("?")
        msg = head.replace("?", ".") + "?"
    return {"message": msg, "targets_gap": v.get("follow_up_focus")}


def _fake_evaluation(v: dict[str, Any]) -> dict[str, Any]:
    answer = str(v.get("candidate_answer") or "")
    words = answer.split()
    n = len(words)
    flags: list[str] = []
    if _INJECTION_RE.search(answer):
        flags.append("prompt_injection_attempt")
    elif _CLARIFY_RE.search(answer):
        flags.append("clarification_request")
    elif n < 5:
        flags.append("too_short")
    if flags and flags[0] in ("prompt_injection_attempt", "clarification_request"):
        score = 1 if flags[0] == "clarification_request" else 2
    elif n >= 60:
        score = 4
    elif n >= 20:
        score = 3
    else:
        score = 2 if n >= 5 else 1
    evidence = [" ".join(words[:12])] if n >= 3 and score >= 2 else []
    follow_up = score <= 3 and "clarification_request" not in flags
    return {
        "score": score,
        "communication_score": max(1, min(5, score + (1 if n >= 20 else 0))),
        "score_rationale": f"Deterministic fake evaluation based on {n} words of answer content.",
        "evidence": evidence,
        "strengths": ["Addressed the question directly"] if score >= 3 else [],
        "gaps": [] if score >= 4 else ["Did not state how the result was verified"],
        "suggested_improvement": "Add a concrete example and how you verified the outcome.",
        "follow_up_needed": follow_up,
        "follow_up_reason": "Verification evidence missing." if follow_up else None,
        "follow_up_focus": "how the outcome was verified" if follow_up else None,
        "flags": flags,
    }


def _fake_narrative(v: dict[str, Any]) -> dict[str, Any]:
    comps = json.loads(v.get("competency_scores_json") or "[]")
    names = [c.get("name", c.get("competency", "this area")) for c in comps] or ["core skills"]
    weakest = sorted(comps, key=lambda c: c.get("score", 0))[:2] or [{"name": names[0]}]
    return {
        "summary": (
            f"You completed a practice interview for {v.get('role_title')}. Your overall practice "
            f"score was {v.get('overall_score')}. This is a practice signal, not an assessment."
        ),
        "strengths": [f"You engaged directly with questions on {n}." for n in names[:2]]
        + (["You kept answers focused on the question asked."] if len(names) < 2 else []),
        "improvement_areas": [
            f"Give more concrete, verifiable detail when discussing {w.get('name', 'this area')}."
            for w in weakest
        ]
        + (["State how you measured outcomes."] if len(weakest) < 2 else []),
        "action_plan": [
            "Write three STAR stories and rehearse each aloud for two minutes.",
            "For every past project, note one metric you used to verify success.",
            "Practise one system trade-off explanation per day for a week.",
        ],
        "repeated_gaps": [],
        "practice_questions": [
            f"How would you prove that a change to {weakest[0].get('name', 'your system')} actually worked?",
            "Describe a decision where you had to balance speed against reliability.",
            "What would you do first when a metric you own suddenly regresses?",
        ],
    }


def _retry_after_from(exc: Exception) -> float | None:
    response = getattr(exc, "response", None)
    headers = getattr(response, "headers", None)
    if headers is not None:
        value = headers.get("retry-after")
        if value:
            try:
                return float(value)
            except ValueError:
                return None
    return None


def _classify_sdk_error(exc: Exception) -> Exception:
    """Map SDK exceptions to retryable (network) vs fatal errors."""
    status = getattr(exc, "status_code", None)
    name = type(exc).__name__
    if (
        isinstance(exc, (TimeoutError, ConnectionError))
        or name
        in {"APITimeoutError", "APIConnectionError", "RateLimitError", "InternalServerError"}
        or status == 429
        or (isinstance(status, int) and status >= 500)
    ):
        return ProviderNetworkError(f"{name}: {exc}", retry_after=_retry_after_from(exc))
    return ProviderFatalError(f"{name}: {exc}")


class OpenAIProvider(LLMProvider):
    """OpenAI adapter: native json_schema structured outputs, JSON-mode fallback."""

    def __init__(self, api_key: str | None = None) -> None:
        self.api_key = api_key or settings.OPENAI_API_KEY
        self._client: Any = None
        self._no_temperature: set[str] = set()

    def _get_client(self) -> Any:
        if self._client is None:
            if not self.api_key:
                raise ProviderFatalError("OPENAI_API_KEY is not configured")
            from openai import AsyncOpenAI

            self._client = AsyncOpenAI(
                api_key=self.api_key, base_url=settings.OPENAI_BASE_URL, max_retries=0
            )
        return self._client

    async def complete_json(
        self,
        *,
        system: str,
        messages: list[dict[str, str]],
        schema: type[BaseModel],
        cfg: ModelConfig,
        prompt: RenderedPrompt,
    ) -> ProviderResponse:
        client = self._get_client()
        kwargs: dict[str, Any] = {
            "model": cfg.model,
            "messages": [{"role": "system", "content": system}, *messages],
            "max_completion_tokens": cfg.max_output_tokens,
            "timeout": cfg.timeout_s,
            "response_format": {
                "type": "json_schema",
                "json_schema": {
                    "name": schema.__name__,
                    "schema": to_provider_schema(schema, Provider.OPENAI),
                    "strict": True,
                },
            },
        }
        if settings.OPENAI_REASONING_EFFORT:
            kwargs["reasoning_effort"] = settings.OPENAI_REASONING_EFFORT
        if cfg.model not in self._no_temperature:
            kwargs["temperature"] = cfg.temperature
        try:
            response = await client.chat.completions.create(**kwargs)
        except Exception as exc:  # noqa: BLE001 - mapped below
            message = str(exc).lower()
            if "temperature" in message and "temperature" in kwargs:
                self._no_temperature.add(cfg.model)
                kwargs.pop("temperature")
                return await self._retry_plain(client, kwargs)
            if "json_schema" in message or "response_format" in message:
                kwargs["response_format"] = {"type": "json_object"}
                return await self._retry_plain(client, kwargs)
            raise _classify_sdk_error(exc) from exc
        return self._to_response(response)

    async def _retry_plain(self, client: Any, kwargs: dict[str, Any]) -> ProviderResponse:
        try:
            return self._to_response(await client.chat.completions.create(**kwargs))
        except Exception as exc:  # noqa: BLE001
            raise _classify_sdk_error(exc) from exc

    @staticmethod
    def _to_response(response: Any) -> ProviderResponse:
        usage = response.usage
        return ProviderResponse(
            raw_text=response.choices[0].message.content or "",
            input_tokens=getattr(usage, "prompt_tokens", None),
            output_tokens=getattr(usage, "completion_tokens", None),
        )


class AnthropicProvider(LLMProvider):
    """Anthropic adapter using forced tool use for structured output."""

    def __init__(self, api_key: str | None = None) -> None:
        self.api_key = api_key or settings.ANTHROPIC_API_KEY
        self._client: Any = None

    def _get_client(self) -> Any:
        if self._client is None:
            if not self.api_key:
                raise ProviderFatalError("ANTHROPIC_API_KEY is not configured")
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
        prompt: RenderedPrompt,
    ) -> ProviderResponse:
        client = self._get_client()
        tool_name = "emit_result"
        try:
            response = await client.messages.create(
                model=cfg.model,
                system=system,
                messages=messages,
                tools=[
                    {
                        "name": tool_name,
                        "description": "Emit the structured result conforming to the schema.",
                        "input_schema": to_provider_schema(schema, Provider.ANTHROPIC),
                    }
                ],
                tool_choice={"type": "tool", "name": tool_name},
                temperature=cfg.temperature,
                max_tokens=cfg.max_output_tokens,
                timeout=cfg.timeout_s,
            )
        except Exception as exc:  # noqa: BLE001
            raise _classify_sdk_error(exc) from exc
        tool_input: Any = None
        for block in response.content:
            if getattr(block, "type", None) == "tool_use" and block.name == tool_name:
                tool_input = block.input
                break
        usage = response.usage
        return ProviderResponse(
            raw_text=json.dumps(tool_input) if tool_input is not None else "",
            input_tokens=getattr(usage, "input_tokens", None),
            output_tokens=getattr(usage, "output_tokens", None),
        )


# --------------------------------------------------------------------- gateway


def _wait_with_retry_after(retry_state: RetryCallState) -> float:
    exc = retry_state.outcome.exception() if retry_state.outcome else None
    retry_after = getattr(exc, "retry_after", None)
    if retry_after is not None:
        return float(min(retry_after, 30.0))
    return float(wait_exponential_jitter(initial=1, max=10)(retry_state))


def _compact_error(err: Exception) -> str:
    if isinstance(err, ValidationError):
        parts = [
            f"{'.'.join(str(p) for p in e['loc']) or 'root'}: {e['msg']}" for e in err.errors()[:8]
        ]
        return "; ".join(parts)
    return str(err)[:500]


class LLMGateway:
    """Central gateway for all LLM calls."""

    def __init__(
        self,
        providers: dict[str, LLMProvider] | None = None,
        audit_sink: AuditSink | None = None,
        call_counter: CallCounter | None = None,
        wait: Callable[[RetryCallState], float] | None = None,
    ) -> None:
        self.providers: dict[str, LLMProvider] = providers or {
            Provider.FAKE: FakeLLMProvider(),
            Provider.OPENAI: OpenAIProvider(),
            Provider.ANTHROPIC: AnthropicProvider(),
        }
        self.audit_sink = audit_sink
        self._memory_counter = InMemoryCallCounter()
        self.call_counter: CallCounter = call_counter or self._memory_counter
        self._wait = wait or _wait_with_retry_after

    def get_provider(self, provider_name: str) -> LLMProvider:
        prov = self.providers.get(provider_name)
        if prov is None:
            raise LLMUnavailableError(f"LLM provider '{provider_name}' is not configured")
        return prov

    @staticmethod
    def _strip_markdown_fences(text: str) -> str:
        text = text.strip()
        match = re.fullmatch(r"```(?:json)?\s*([\s\S]*?)\s*```", text)
        return match.group(1).strip() if match else text

    async def _check_budget(self, session_id: UUID | None) -> None:
        if session_id is not None:
            if (
                await self.call_counter.session_calls(session_id)
                >= settings.MAX_LLM_CALLS_PER_SESSION
            ):
                raise BudgetExhaustedError(
                    f"Per-session LLM call limit reached ({settings.MAX_LLM_CALLS_PER_SESSION})"
                )
        if await self.call_counter.calls_today() >= settings.GLOBAL_DAILY_LLM_CALL_BUDGET:
            raise BudgetExhaustedError("Global daily LLM call budget exhausted")

    async def _audit(self, **kwargs: Any) -> None:
        self._memory_counter.record(kwargs.get("session_id"))
        logger.info(
            "llm_call",
            purpose=kwargs["purpose"],
            provider=kwargs["provider"],
            model=kwargs["model"],
            latency_ms=kwargs["latency_ms"],
            input_tokens=kwargs.get("input_tokens"),
            output_tokens=kwargs.get("output_tokens"),
            schema_valid_first_try=kwargs["schema_valid_first_try"],
            repair_attempts=kwargs["repair_attempts"],
            status=kwargs["status"],
            error_code=kwargs.get("error_code"),
        )
        if self.audit_sink is not None:
            try:
                await self.audit_sink(**kwargs)
            except Exception as exc:  # noqa: BLE001 - audit must never break a request
                logger.error("llm_audit_failed", error=type(exc).__name__)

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
        extra_messages: Sequence[dict[str, str]] = (),
    ) -> LLMResult[T]:
        cfg = config_override or settings.model_for(purpose)
        await self._check_budget(session_id)
        try:
            return await self._generate_with(
                cfg, prompt, schema, purpose, validators, session_id, turn_id, extra_messages
            )
        except LLMUnavailableError:
            fallback = settings.LLM_FALLBACK_PROVIDER
            if config_override is not None or not fallback or fallback == cfg.provider:
                raise
            logger.warning("llm_fallback_provider", purpose=purpose.value, fallback=str(fallback))
            fb_cfg = settings.model_for(purpose, provider_override=fallback)
            return await self._generate_with(
                fb_cfg, prompt, schema, purpose, validators, session_id, turn_id, extra_messages
            )

    async def _generate_with(
        self,
        cfg: ModelConfig,
        prompt: RenderedPrompt,
        schema: type[T],
        purpose: LLMPurpose,
        validators: Sequence[Callable[[T], None]],
        session_id: UUID | None,
        turn_id: UUID | None,
        extra_messages: Sequence[dict[str, str]],
    ) -> LLMResult[T]:
        provider = self.get_provider(cfg.provider)
        messages: list[dict[str, str]] = [{"role": "user", "content": prompt.user}, *extra_messages]
        first_raw_output: str | None = None
        network_retries = 0
        start = time.perf_counter()
        audit_base: dict[str, Any] = {
            "session_id": session_id,
            "turn_id": turn_id,
            "purpose": purpose.value,
            "prompt_version_id": prompt.prompt_version_id,
            "provider": cfg.provider,
            "model": cfg.model,
        }
        resp = ProviderResponse(raw_text="")

        for attempt in range(settings.LLM_MAX_REPAIR_ATTEMPTS + 1):
            try:
                async for retrier in AsyncRetrying(
                    reraise=True,
                    stop=stop_after_attempt(settings.LLM_MAX_NETWORK_RETRIES + 1),
                    wait=self._wait,
                    retry=retry_if_exception_type(ProviderNetworkError),
                ):
                    with retrier:
                        if retrier.retry_state.attempt_number > 1:
                            network_retries += 1
                        resp = await provider.complete_json(
                            system=prompt.system,
                            messages=messages,
                            schema=schema,
                            cfg=cfg,
                            prompt=prompt,
                        )
            except (ProviderNetworkError, ProviderFatalError) as exc:
                latency_ms = int((time.perf_counter() - start) * 1000)
                await self._audit(
                    **audit_base,
                    latency_ms=latency_ms,
                    input_tokens=None,
                    output_tokens=None,
                    schema_valid_first_try=False,
                    repair_attempts=attempt,
                    network_retries=network_retries,
                    status="error",
                    error_code="network" if isinstance(exc, ProviderNetworkError) else "provider",
                )
                logger.error("llm_error", purpose=purpose.value, error=type(exc).__name__)
                raise LLMUnavailableError(
                    "The AI service is temporarily unavailable. Please retry."
                ) from exc

            if first_raw_output is None:
                first_raw_output = resp.raw_text

            try:
                parsed = schema.model_validate(
                    json.loads(self._strip_markdown_fences(resp.raw_text))
                )
                for val_fn in validators:
                    val_fn(parsed)
            except (json.JSONDecodeError, ValidationError, ValueError) as err:
                logger.warning(
                    "llm_schema_validation_failed", purpose=purpose.value, attempt=attempt
                )
                if attempt < settings.LLM_MAX_REPAIR_ATTEMPTS:
                    messages.append({"role": "assistant", "content": resp.raw_text or "{}"})
                    messages.append(
                        {
                            "role": "user",
                            "content": (
                                f"Your previous output was invalid: {_compact_error(err)}. "
                                "Return ONLY the corrected JSON object that matches the schema. "
                                "No commentary, no markdown."
                            ),
                        }
                    )
                    continue
                latency_ms = int((time.perf_counter() - start) * 1000)
                await self._audit(
                    **audit_base,
                    latency_ms=latency_ms,
                    input_tokens=resp.input_tokens,
                    output_tokens=resp.output_tokens,
                    schema_valid_first_try=False,
                    repair_attempts=attempt,
                    network_retries=network_retries,
                    status="error",
                    error_code="schema",
                )
                raise LLMSchemaFailureError(
                    "The AI service returned an invalid response after repair attempts."
                ) from err

            latency_ms = int((time.perf_counter() - start) * 1000)
            await self._audit(
                **audit_base,
                latency_ms=latency_ms,
                input_tokens=resp.input_tokens,
                output_tokens=resp.output_tokens,
                schema_valid_first_try=attempt == 0,
                repair_attempts=attempt,
                network_retries=network_retries,
                status="ok",
                error_code=None,
            )
            return LLMResult(
                parsed=parsed,
                provider=cfg.provider,
                model=cfg.model,
                latency_ms=latency_ms,
                input_tokens=resp.input_tokens,
                output_tokens=resp.output_tokens,
                schema_valid_first_try=attempt == 0,
                repair_attempts=attempt,
                network_retries=network_retries,
                first_raw_output=first_raw_output,
            )

        raise LLMSchemaFailureError("Exceeded repair attempts")
