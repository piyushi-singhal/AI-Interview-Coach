"""Optional server-side text-to-speech (Spec §10.6 stretch). Disabled unless TTS_PROVIDER=openai."""

from __future__ import annotations

from typing import Protocol

from app.core.config import settings
from app.core.errors import AppError


class TTSProvider(Protocol):
    async def speak(self, text: str) -> bytes: ...


class OpenAITTS:
    def __init__(self, api_key: str | None = None, model: str | None = None) -> None:
        self.api_key = api_key or settings.OPENAI_API_KEY
        self.model = model or settings.TTS_MODEL

    async def speak(self, text: str) -> bytes:
        if not self.api_key or not self.model:
            raise AppError("tts_failed", 502, "Server text-to-speech is not configured")
        from openai import AsyncOpenAI

        client = AsyncOpenAI(
            api_key=self.api_key, base_url=settings.OPENAI_BASE_URL, max_retries=1, timeout=60
        )
        try:
            response = await client.audio.speech.create(
                model=self.model, voice="alloy", input=text, response_format="mp3"
            )
        except Exception as exc:  # noqa: BLE001
            raise AppError("tts_failed", 502, "Text-to-speech failed") from exc
        data: bytes = response.content
        return data


def get_tts_provider() -> TTSProvider | None:
    if settings.TTS_PROVIDER == "openai":
        return OpenAITTS()
    return None
