"""Interviewer engine: persona-driven message generation with post-validators (Spec §11.6)."""

from __future__ import annotations

import re
from collections.abc import Callable
from dataclasses import asdict, dataclass
from uuid import UUID

from app.core.enums import LLMPurpose, MessageType
from app.core.llm_gateway import LLMGateway
from app.evaluation.schemas import InterviewerMessage
from app.interview.context import InterviewerContext
from app.interview.state import FollowUpMode
from app.prompts.registry import PromptRegistry

LEAK_GUARD = re.compile(
    r"\brubric\b|\bevaluator\b|expected evidence|\b[1-5]\s*(/|out of)\s*5\b|\byour score\b|\bscored\b",
    re.IGNORECASE,
)


@dataclass(frozen=True)
class InterviewerResult:
    text: str
    prompt_version_id: int | None
    latency_ms: int


def word_limit(message_type: MessageType, voice_mode: bool) -> int:
    if voice_mode:
        return 120 if message_type == MessageType.OPENING else 90
    return 200 if message_type == MessageType.OPENING else 160


def interviewer_rules(
    message_type: MessageType, voice_mode: bool
) -> Callable[[InterviewerMessage], None]:
    def check(msg: InterviewerMessage) -> None:
        text = msg.message
        if message_type == MessageType.CLOSING:
            if "?" in text:
                raise ValueError("closing message must not contain a question mark")
        elif text.count("?") > 1:
            raise ValueError("ask exactly one question: the message contains more than one '?'")
        limit = word_limit(message_type, voice_mode)
        if len(text.split()) > limit:
            raise ValueError(f"message too long: at most {limit} words")
        if LEAK_GUARD.search(text):
            raise ValueError("message must not mention scores, rubrics or evaluation")

    return check


class InterviewerEngine:
    def __init__(self, gateway: LLMGateway, registry: PromptRegistry) -> None:
        self.gateway = gateway
        self.registry = registry

    async def generate_message(
        self,
        ctx: InterviewerContext,
        message_type: MessageType,
        follow_up_mode: FollowUpMode | None = None,
        follow_up_focus: str | None = None,
        *,
        session_id: UUID | None = None,
        turn_id: UUID | None = None,
    ) -> InterviewerResult:
        variables = asdict(ctx)
        variables["history"] = [dict(h) for h in variables["history"]]
        variables.update(
            {
                "message_type": message_type.value,
                "follow_up_mode": follow_up_mode.value if follow_up_mode else None,
                "follow_up_focus": follow_up_focus,
            }
        )
        prompt = self.registry.render("interviewer", variables)
        result = await self.gateway.generate(
            prompt=prompt,
            schema=InterviewerMessage,
            purpose=LLMPurpose.INTERVIEWER,
            validators=[interviewer_rules(message_type, ctx.voice_mode)],
            session_id=session_id,
            turn_id=turn_id,
        )
        return InterviewerResult(
            text=result.parsed.message,
            prompt_version_id=prompt.prompt_version_id,
            latency_ms=result.latency_ms,
        )
