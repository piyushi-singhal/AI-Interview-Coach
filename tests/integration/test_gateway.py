"""LLM gateway: retries, Retry-After, fallbacks, schema conversion, audit (Spec §18.2 test_gateway)."""

import json
from types import SimpleNamespace
from typing import Any

import pytest
from sqlalchemy import func, select
from sqlalchemy.ext.asyncio import AsyncSession, async_sessionmaker

from app.core.config import settings
from app.core.enums import LLMPurpose, Provider
from app.core.errors import LLMUnavailableError
from app.core.llm_gateway import (
    AnthropicProvider,
    FakeLLMProvider,
    LLMGateway,
    OpenAIProvider,
    ProviderNetworkError,
    RenderedPrompt,
    _classify_sdk_error,
    _wait_with_retry_after,
    to_provider_schema,
)
from app.db.audit import DBAuditSink
from app.db.models import LLMCall
from app.evaluation.schemas import OUTPUT_SCHEMAS, JudgeVerdict

PROMPT = RenderedPrompt("judge.question_relevance", 1, None, "sys", "user", {})
OK = {"verdict": "pass", "reason": "Looks relevant."}


def _gw(fake: FakeLLMProvider, **kw: Any) -> LLMGateway:
    return LLMGateway(providers={Provider.FAKE: fake, **kw}, wait=lambda _s: 0.0)


async def test_retries_network_errors() -> None:
    fake = FakeLLMProvider(
        {PROMPT.name: [ProviderNetworkError("429"), ProviderNetworkError("503"), OK]}
    )
    result = await _gw(fake).generate(prompt=PROMPT, schema=JudgeVerdict, purpose=LLMPurpose.JUDGE)
    assert result.network_retries == 2 and result.parsed.verdict == "pass"


async def test_network_errors_exhausted_raise_502() -> None:
    fake = FakeLLMProvider({PROMPT.name: [ProviderNetworkError("timeout")] * 10})
    with pytest.raises(LLMUnavailableError):
        await _gw(fake).generate(prompt=PROMPT, schema=JudgeVerdict, purpose=LLMPurpose.JUDGE)
    assert len(fake.calls) == settings.LLM_MAX_NETWORK_RETRIES + 1


def test_retry_after_is_honoured() -> None:
    state = SimpleNamespace(
        outcome=SimpleNamespace(exception=lambda: ProviderNetworkError("429", retry_after=7))
    )
    assert _wait_with_retry_after(state) == 7.0  # type: ignore[arg-type]


def test_sdk_error_classification() -> None:
    class RateLimitError(Exception):
        status_code = 429
        response = SimpleNamespace(headers={"retry-after": "3"})

    class AuthenticationError(Exception):
        status_code = 401

    err = _classify_sdk_error(RateLimitError("slow down"))
    assert isinstance(err, ProviderNetworkError) and err.retry_after == 3.0
    assert not isinstance(_classify_sdk_error(AuthenticationError("bad key")), ProviderNetworkError)


async def test_fallback_provider(monkeypatch: pytest.MonkeyPatch) -> None:
    from app.core.llm_gateway import ProviderFatalError

    primary = FakeLLMProvider({PROMPT.name: [ProviderFatalError("auth")]})
    backup = FakeLLMProvider({PROMPT.name: [OK]})
    monkeypatch.setattr(settings, "LLM_FALLBACK_PROVIDER", Provider.ANTHROPIC)
    gw = LLMGateway(
        providers={Provider.FAKE: primary, Provider.ANTHROPIC: backup}, wait=lambda _s: 0.0
    )
    result = await gw.generate(prompt=PROMPT, schema=JudgeVerdict, purpose=LLMPurpose.JUDGE)
    assert result.provider == "anthropic" and len(backup.calls) == 1


async def test_unknown_provider_is_an_error(monkeypatch: pytest.MonkeyPatch) -> None:
    gw = LLMGateway(providers={Provider.FAKE: FakeLLMProvider()})
    monkeypatch.setattr(settings, "JUDGE_PROVIDER", Provider.OPENAI)
    with pytest.raises(LLMUnavailableError):
        await gw.generate(prompt=PROMPT, schema=JudgeVerdict, purpose=LLMPurpose.JUDGE)


class _Completions:
    def __init__(self) -> None:
        self.calls: list[dict[str, Any]] = []

    async def create(self, **kwargs: Any) -> Any:
        self.calls.append(kwargs)
        if "temperature" in kwargs:
            raise Exception(
                "Unsupported parameter: 'temperature' is not supported with this model."
            )
        msg = SimpleNamespace(content=json.dumps(OK))
        return SimpleNamespace(
            choices=[SimpleNamespace(message=msg)],
            usage=SimpleNamespace(prompt_tokens=3, completion_tokens=4),
        )


async def test_openai_temperature_fallback_is_cached() -> None:
    provider = OpenAIProvider(api_key="test")
    completions = _Completions()
    provider._client = SimpleNamespace(chat=SimpleNamespace(completions=completions))
    cfg = settings.model_for(LLMPurpose.JUDGE, provider_override=Provider.OPENAI)
    cfg = type(cfg)(**{**cfg.__dict__, "model": "reasoning-model"})
    resp = await provider.complete_json(
        system="s", messages=[], schema=JudgeVerdict, cfg=cfg, prompt=PROMPT
    )
    assert json.loads(resp.raw_text) == OK and resp.input_tokens == 3
    assert completions.calls[0]["response_format"]["type"] == "json_schema"
    await provider.complete_json(
        system="s", messages=[], schema=JudgeVerdict, cfg=cfg, prompt=PROMPT
    )
    assert "temperature" not in completions.calls[-1] and len(completions.calls) == 3


async def test_anthropic_forced_tool_use() -> None:
    provider = AnthropicProvider(api_key="test")
    captured: dict[str, Any] = {}

    async def create(**kwargs: Any) -> Any:
        captured.update(kwargs)
        block = SimpleNamespace(type="tool_use", name="emit_result", input=OK)
        return SimpleNamespace(
            content=[block], usage=SimpleNamespace(input_tokens=1, output_tokens=2)
        )

    provider._client = SimpleNamespace(messages=SimpleNamespace(create=create))
    cfg = settings.model_for(LLMPurpose.JUDGE, provider_override=Provider.ANTHROPIC)
    resp = await provider.complete_json(
        system="s",
        messages=[{"role": "user", "content": "u"}],
        schema=JudgeVerdict,
        cfg=cfg,
        prompt=PROMPT,
    )
    assert json.loads(resp.raw_text) == OK
    assert captured["tool_choice"] == {"type": "tool", "name": "emit_result"}
    assert captured["system"] == "s" and captured["max_tokens"] > 0


@pytest.mark.parametrize("name", sorted(OUTPUT_SCHEMAS))
@pytest.mark.parametrize("provider", [Provider.OPENAI, Provider.ANTHROPIC])
def test_schema_conversion(name: str, provider: Provider) -> None:
    schema = to_provider_schema(OUTPUT_SCHEMAS[name], provider)
    # Field names must survive even when they collide with dropped keywords ("title").
    assert set(schema["properties"]) == set(OUTPUT_SCHEMAS[name].model_fields)
    blob = json.dumps(schema)
    assert "$ref" not in blob and "$defs" not in blob
    for kw in ("minLength", "maxItems", "pattern", "minimum"):
        assert f'"{kw}"' not in blob

    def walk(node: Any) -> None:
        if isinstance(node, dict):
            if "properties" in node:
                assert node["additionalProperties"] is False
                if provider == Provider.OPENAI:
                    assert set(node["required"]) == set(node["properties"])
            for v in node.values():
                walk(v)
        elif isinstance(node, list):
            for v in node:
                walk(v)

    walk(schema)


async def test_llm_calls_written_even_if_outer_transaction_rolls_back(
    sm: async_sessionmaker[AsyncSession],
) -> None:
    gw = LLMGateway(
        providers={Provider.FAKE: FakeLLMProvider({PROMPT.name: [OK]})}, audit_sink=DBAuditSink(sm)
    )
    async with sm() as db:
        await db.begin()
        await gw.generate(prompt=PROMPT, schema=JudgeVerdict, purpose=LLMPurpose.JUDGE)
        await db.rollback()
    async with sm() as db:
        rows = (await db.execute(select(LLMCall))).scalars().all()
        assert len(rows) == 1 and rows[0].status == "ok" and rows[0].purpose == "judge"
        assert (await db.execute(select(func.count()).select_from(LLMCall))).scalar() == 1
