import logging
from fastapi import APIRouter, File, HTTPException, UploadFile
from fastapi.responses import Response
from pydantic import BaseModel, Field
import httpx

from app.core.config import settings

logger = logging.getLogger("agent_studio.voice")

router = APIRouter(tags=["voice"])


class TTSRequest(BaseModel):
    text: str = Field(..., min_length=1, max_length=2500)
    voice: str = Field(default="aura-asteria-en")


async def _deepgram_stt(audio_bytes: bytes, content_type: str) -> str:
    if not settings.DEEPGRAM_API_KEY:
        raise HTTPException(
            status_code=400,
            detail="DEEPGRAM_API_KEY is not configured on the server.",
        )
    headers = {
        "Authorization": f"Token {settings.DEEPGRAM_API_KEY}",
        "Content-Type": content_type or "audio/webm",
    }
    async with httpx.AsyncClient(timeout=30.0) as client:
        res = await client.post(
            "https://api.deepgram.com/v1/listen?model=nova-2&smart_format=true",
            headers=headers,
            content=audio_bytes,
        )
    if res.status_code >= 400:
        logger.error(f"Deepgram STT failed ({res.status_code}): {res.text}")
        raise HTTPException(status_code=502, detail=f"Deepgram STT error ({res.status_code})")

    data = res.json()
    transcript = (
        data.get("results", {})
        .get("channels", [{}])[0]
        .get("alternatives", [{}])[0]
        .get("transcript", "")
    )
    return transcript.strip()


async def _deepgram_tts(text: str, voice: str = "aura-asteria-en") -> bytes:
    if not settings.DEEPGRAM_API_KEY:
        raise HTTPException(
            status_code=400,
            detail="DEEPGRAM_API_KEY is not configured on the server.",
        )
    headers = {
        "Authorization": f"Token {settings.DEEPGRAM_API_KEY}",
        "Content-Type": "application/json",
    }
    async with httpx.AsyncClient(timeout=30.0) as client:
        res = await client.post(
            f"https://api.deepgram.com/v1/speak?model={voice}",
            headers=headers,
            json={"text": text},
        )
    if res.status_code >= 400:
        logger.error(f"Deepgram TTS failed ({res.status_code}): {res.text}")
        raise HTTPException(status_code=502, detail=f"Deepgram TTS error ({res.status_code})")
    return res.content


@router.post("/api/voice/stt")
@router.post("/v1/voice/stt")
async def speech_to_text(audio: UploadFile = File(...)):
    raw = await audio.read()
    if not raw:
        raise HTTPException(status_code=400, detail="Empty audio upload.")
    transcript = await _deepgram_stt(raw, audio.content_type or "audio/webm")
    return {"transcript": transcript}


@router.post("/api/voice/tts")
@router.post("/v1/voice/tts")
async def text_to_speech(req: TTSRequest):
    audio_bytes = await _deepgram_tts(req.text, voice=req.voice)
    return Response(content=audio_bytes, media_type="audio/mpeg")
