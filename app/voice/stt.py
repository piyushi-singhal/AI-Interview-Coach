"""Server-side speech-to-text fallback (Spec §15.3).

Audio is processed in memory only: it is never written to disk, stored or logged.
"""

from __future__ import annotations

import asyncio
from dataclasses import dataclass
from typing import Protocol

from app.core.config import settings
from app.core.errors import STTFailedError


@dataclass(frozen=True)
class TranscriptionResult:
    text: str
    provider: str
    model: str
    confidence: float | None = None


class STTProvider(Protocol):
    async def transcribe(
        self, audio: bytes, content_type: str, language: str | None
    ) -> TranscriptionResult: ...


_EXTENSIONS = {
    "audio/webm": "webm",
    "audio/ogg": "ogg",
    "audio/wav": "wav",
    "audio/mpeg": "mp3",
    "audio/mp4": "mp4",
}


class OpenAISTT:
    def __init__(self, api_key: str | None = None, model: str | None = None) -> None:
        self.api_key = api_key or settings.OPENAI_API_KEY
        self.model = model or settings.STT_MODEL
        self._client: object | None = None

    async def transcribe(
        self, audio: bytes, content_type: str, language: str | None
    ) -> TranscriptionResult:
        if not self.api_key or not self.model:
            raise STTFailedError(
                "Server transcription is not configured (API key or STT_MODEL missing)"
            )
        from openai import AsyncOpenAI

        if self._client is None:
            self._client = AsyncOpenAI(
                api_key=self.api_key, base_url=settings.OPENAI_BASE_URL, max_retries=0, timeout=60
            )
        client: AsyncOpenAI = self._client  # type: ignore[assignment]
        base_type = content_type.split(";")[0].strip()
        filename = f"answer.{_EXTENSIONS.get(base_type, 'webm')}"
        for attempt in range(2):  # one retry on 5xx / timeout
            try:
                kwargs: dict[str, object] = {
                    "model": self.model,
                    "file": (filename, audio, base_type),
                }
                if language:
                    kwargs["language"] = language.split("-")[0]
                result = await client.audio.transcriptions.create(**kwargs)  # type: ignore[call-overload]
                return TranscriptionResult(
                    text=result.text.strip(), provider="openai", model=self.model
                )
            except Exception as exc:  # noqa: BLE001
                status = getattr(exc, "status_code", None)
                transient = type(exc).__name__ in {"APITimeoutError", "APIConnectionError"} or (
                    isinstance(status, int) and status >= 500
                )
                if attempt == 0 and transient:
                    await asyncio.sleep(1)
                    continue
                raise STTFailedError() from exc
        raise STTFailedError()


def get_stt_provider() -> STTProvider | None:
    """None when STT_PROVIDER=browser (server transcription disabled)."""
    if settings.STT_PROVIDER == "openai":
        return OpenAISTT()
    return None
