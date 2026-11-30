"""
AgriConnect AI - ElevenLabs Voice Assistant Routes
Provides Scribe STT, Multilingual TTS, combined low-latency voice conversation turns,
and ElevenLabs Agent signed URL generation without exposing API keys to the frontend.
"""

import base64
from typing import Optional
from fastapi import APIRouter, Depends, File, Form, HTTPException, UploadFile
from fastapi.responses import Response
from pydantic import BaseModel, Field

from app.core.security import get_current_user
from app.models.user import User
from app.services.ai.agent_service import run_agricultural_chat
from app.services.voice.elevenlabs_service import (
    get_voice_config_status,
    transcribe_audio_scribe,
    synthesize_speech_elevenlabs,
    get_elevenlabs_agent_signed_url,
)

router = APIRouter()


class SynthesizeRequest(BaseModel):
    text: str = Field(..., min_length=1, max_length=2500)
    language: str = Field(default="en", pattern="^(en|kn)$")


@router.get("/status")
async def voice_status(current_user: User = Depends(get_current_user)):
    """Check ElevenLabs configuration status safely."""
    return get_voice_config_status()


@router.post("/transcribe")
async def transcribe_voice(
    audio: UploadFile = File(...),
    language: str = Form("en"),
    current_user: User = Depends(get_current_user),
):
    """Transcribe spoken English or Kannada audio using ElevenLabs Scribe."""
    audio_bytes = await audio.read()
    if not audio_bytes:
        raise HTTPException(status_code=400, detail="Empty audio recording.")
    return await transcribe_audio_scribe(
        audio_bytes=audio_bytes,
        filename=audio.filename or "recording.webm",
        content_type=audio.content_type or "audio/webm",
        language=language if language in ("en", "kn") else "en",
    )


@router.post("/synthesize")
async def synthesize_voice(
    payload: SynthesizeRequest,
    current_user: User = Depends(get_current_user),
):
    """Generate spoken audio from text using ElevenLabs multilingual voice."""
    audio_bytes = await synthesize_speech_elevenlabs(payload.text, payload.language)
    return Response(content=audio_bytes, media_type="audio/mpeg")


@router.post("/converse")
async def voice_conversation_turn(
    audio: UploadFile = File(...),
    language: str = Form("en"),
    conversation_id: Optional[str] = Form(None),
    current_user: User = Depends(get_current_user),
):
    """
    Complete real-time voice conversation turn:
    Microphone audio -> ElevenLabs Scribe STT -> LangChain OpenRouter Agricultural AI
    -> ElevenLabs Multilingual TTS audio response.
    """
    lang = language if language in ("en", "kn") else "en"
    audio_bytes = await audio.read()
    if not audio_bytes:
        raise HTTPException(status_code=400, detail="Empty audio recording.")

    # 1. Speech-to-Text via ElevenLabs Scribe
    transcript = await transcribe_audio_scribe(
        audio_bytes=audio_bytes,
        filename=audio.filename or "recording.webm",
        content_type=audio.content_type or "audio/webm",
        language=lang,
    )
    user_text = transcript["text"]
    if not user_text:
        raise HTTPException(
            status_code=400,
            detail="Could not recognize speech from the recording. Please speak clearly and try again.",
        )

    # 2. AI Agricultural Assistant (OpenRouter + LangChain with live DB tools)
    ai_result = await run_agricultural_chat(
        user=current_user,
        message=user_text,
        language=lang,
        conversation_id=conversation_id,
        is_voice=True,
    )

    # 3. Text-to-Speech via ElevenLabs
    audio_base64 = None
    tts_error = None
    try:
        tts_bytes = await synthesize_speech_elevenlabs(ai_result["reply"], lang)
        audio_base64 = base64.b64encode(tts_bytes).decode("ascii")
    except HTTPException as exc:
        tts_error = exc.detail

    return {
        "conversation_id": ai_result["conversation_id"],
        "user_text": user_text,
        "assistant_text": ai_result["reply"],
        "language": lang,
        "audio_base64": audio_base64,
        "audio_mime_type": "audio/mpeg" if audio_base64 else None,
        "tts_error": tts_error,
    }


@router.get("/agent-signed-url")
async def get_agent_signed_url(current_user: User = Depends(get_current_user)):
    """Get a backend-signed WebSocket URL for ElevenLabs Conversational AI Agent."""
    return await get_elevenlabs_agent_signed_url()
