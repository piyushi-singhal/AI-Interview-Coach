"""Server STT fallback endpoint (Spec §18.2 test_voice)."""

import os
from pathlib import Path

import httpx
import pytest

from app.api.deps import Container
from app.core.config import settings
from app.voice.stt import TranscriptionResult
from tests.conftest import STRONG_ANSWER, register, started_session


class FakeSTT:
    def __init__(self) -> None:
        self.calls: list[tuple[int, str]] = []

    async def transcribe(
        self, audio: bytes, content_type: str, language: str | None
    ) -> TranscriptionResult:
        self.calls.append((len(audio), content_type))
        return TranscriptionResult(
            text="I measured recall at five.", provider="fake", model="fake-stt"
        )


async def _session(client: httpx.AsyncClient) -> tuple[str, dict[str, str], str]:
    h = await register(client)
    sid, first = await started_session(client, h, config={"voice_enabled": True})
    return sid, h, first["turn_id"]


async def test_stt_not_configured_501(client: httpx.AsyncClient) -> None:
    sid, h, _ = await _session(client)
    r = await client.post(
        f"/sessions/{sid}/voice/transcribe",
        files={"audio": ("a.webm", b"x" * 10, "audio/webm")},
        headers=h,
    )
    assert r.status_code == 501 and r.json()["error"]["code"] == "stt_not_configured"


async def test_stt_type_and_size_validation(
    client: httpx.AsyncClient, container: Container, monkeypatch: pytest.MonkeyPatch
) -> None:
    container.stt = FakeSTT()
    sid, h, _ = await _session(client)
    r = await client.post(
        f"/sessions/{sid}/voice/transcribe",
        files={"audio": ("a.txt", b"hello", "text/plain")},
        headers=h,
    )
    assert r.status_code == 415
    monkeypatch.setattr(settings, "MAX_AUDIO_BYTES", 100)
    r = await client.post(
        f"/sessions/{sid}/voice/transcribe",
        files={"audio": ("a.webm", b"x" * 101, "audio/webm")},
        headers=h,
    )
    assert r.status_code == 413 and r.json()["error"]["code"] == "audio_too_large"


async def test_stt_success_and_audio_never_written(
    client: httpx.AsyncClient, container: Container, tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    stt = FakeSTT()
    container.stt = stt
    sid, h, turn_id = await _session(client)
    monkeypatch.chdir(tmp_path)
    before = set(os.listdir(tmp_path))
    r = await client.post(
        f"/sessions/{sid}/voice/transcribe",
        files={"audio": ("a.webm", b"\x1a\x45\xdf\xa3" * 50, "audio/webm;codecs=opus")},
        data={"duration_ms": "3000"},
        headers=h,
    )
    assert r.status_code == 200
    assert r.json() == {
        "text": "I measured recall at five.",
        "provider": "fake",
        "model": "fake-stt",
        "confidence": None,
        "duration_ms": 3000,
    }
    assert stt.calls == [(200, "audio/webm")]
    assert set(os.listdir(tmp_path)) == before
    r = await client.post(
        f"/sessions/{sid}/turns",
        json={
            "turn_id": turn_id,
            "candidate_text": STRONG_ANSWER,
            "input_mode": "voice",
            "stt_provider": "openai",
            "transcript_confidence": 0.9,
            "answer_duration_ms": 3000,
        },
        headers=h,
    )
    assert r.status_code == 200
    items = (await client.get(f"/sessions/{sid}/turns", headers=h)).json()["items"]
    assert items[0]["input_mode"] == "voice" and items[0]["stt_provider"] == "openai"


async def test_tts_not_configured(client: httpx.AsyncClient) -> None:
    sid, h, _ = await _session(client)
    r = await client.post(f"/sessions/{sid}/voice/speak", json={"text": "hello"}, headers=h)
    assert r.status_code == 501 and r.json()["error"]["code"] == "tts_not_configured"
