"""Voice endpoints: server STT fallback and optional TTS (Spec §10.6, §15.3).

Audio is read into memory, size/type-checked, transcribed and discarded. There is no
code path that stores audio (Spec §19.6).
"""

from fastapi import APIRouter, Depends, File, Form, Request, Response, UploadFile

from app.api.deps import VOICE_LIMIT, Container, get_container, get_session_for_user, limiter
from app.api.schemas import SpeakIn
from app.core.config import settings
from app.core.errors import AudioTooLargeError, NotConfiguredError, UnsupportedAudioTypeError
from app.db.models import Session

router = APIRouter(prefix="/sessions/{session_id}/voice", tags=["voice"])


@router.post("/transcribe")
@limiter.limit(VOICE_LIMIT)
async def transcribe(
    request: Request,
    response: Response,
    audio: UploadFile = File(...),
    duration_ms: int | None = Form(default=None),
    language: str | None = Form(default=None),
    sess: Session = Depends(get_session_for_user),
    container: Container = Depends(get_container),
) -> dict[str, object]:
    if container.stt is None:
        raise NotConfiguredError(
            "stt_not_configured", "Server transcription is disabled (STT_PROVIDER=browser)"
        )
    content_type = (audio.content_type or "").split(";")[0].strip().lower()
    if content_type not in settings.allowed_audio_types_list:
        raise UnsupportedAudioTypeError(f"Unsupported audio type '{content_type or 'unknown'}'")
    declared = request.headers.get("content-length")
    if declared and declared.isdigit() and int(declared) > settings.MAX_AUDIO_BYTES + 64_000:
        raise AudioTooLargeError()
    data = await audio.read(settings.MAX_AUDIO_BYTES + 1)
    if len(data) > settings.MAX_AUDIO_BYTES:
        raise AudioTooLargeError()
    result = await container.stt.transcribe(data, content_type, language)
    del data
    return {
        "text": result.text,
        "provider": result.provider,
        "model": result.model,
        "confidence": result.confidence,
        "duration_ms": duration_ms,
    }


@router.post("/speak")
async def speak(
    body: SpeakIn,
    sess: Session = Depends(get_session_for_user),
    container: Container = Depends(get_container),
) -> Response:
    if container.tts is None:
        raise NotConfiguredError(
            "tts_not_configured", "Server text-to-speech is disabled (TTS_PROVIDER=browser)"
        )
    audio = await container.tts.speak(body.text)
    return Response(content=audio, media_type="audio/mpeg")
