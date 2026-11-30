"""
AgriConnect AI - ElevenLabs Voice Service
Provides Speech-to-Text (ElevenLabs Scribe), Multilingual Text-to-Speech
(eleven_multilingual_v2), and ElevenLabs Conversational AI signed URL generation.
Does NOT use Whisper or any separate STT/TTS models.
"""

import httpx
from fastapi import HTTPException, status
from app.core.config import settings

ELEVENLABS_BASE_URL = "https://api.elevenlabs.io/v1"


def _require_elevenlabs_key() -> str:
    key = settings.ELEVENLABS_API_KEY.strip()
    if not key or "your-elevenlabs" in key:
        raise HTTPException(
            status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
            detail="ElevenLabs API key is not configured. Set ELEVENLABS_API_KEY in backend/.env.",
        )
    return key


def get_voice_config_status() -> dict:
    """Return safe configuration status without exposing secret keys."""
    key = settings.ELEVENLABS_API_KEY.strip()
    voice_id = settings.ELEVENLABS_VOICE_ID.strip()
    agent_id = settings.ELEVENLABS_AGENT_ID.strip()
    return {
        "elevenlabs_configured": bool(key and "your-elevenlabs" not in key),
        "voice_id_configured": bool(voice_id and "your-voice-id" not in voice_id),
        "external_chat_configured": bool(settings.VOICE_CHAT_API_URL.strip()),
        "agent_configured": bool(agent_id),
        "stt_model": settings.ELEVENLABS_STT_MODEL_ID,
        "tts_model": settings.ELEVENLABS_MODEL_ID,
        "supported_languages": ["en", "kn"],
    }


async def transcribe_audio_scribe(
    audio_bytes: bytes,
    filename: str = "audio.webm",
    content_type: str = "audio/webm",
    language: str = "auto",
) -> dict:
    """Transcribe speech with ElevenLabs Scribe, optionally auto-detecting language."""
    api_key = _require_elevenlabs_key()
    # ISO 639-3 codes used by ElevenLabs Scribe: 'kan' for Kannada, 'eng' for English
    lang_code = {"kn": "kan", "en": "eng"}.get(language)
    form_data = {"model_id": settings.ELEVENLABS_STT_MODEL_ID}
    if lang_code:
        form_data["language_code"] = lang_code

    async with httpx.AsyncClient(timeout=45.0) as client:
        resp = await client.post(
            f"{ELEVENLABS_BASE_URL}/speech-to-text",
            headers={"xi-api-key": api_key},
            data=form_data,
            files={"file": (filename, audio_bytes, content_type)},
        )

    if resp.status_code >= 400:
        raise HTTPException(
            status_code=status.HTTP_502_BAD_GATEWAY,
            detail=f"ElevenLabs Scribe transcription failed ({resp.status_code}): {resp.text}",
        )

    data = resp.json()
    return {
        "text": (data.get("text") or "").strip(),
        "language_code": data.get("language_code") or lang_code,
        "language_probability": data.get("language_probability"),
    }


async def synthesize_speech_elevenlabs(text: str, language: str = "en") -> bytes:
    """Convert text to natural speech using ElevenLabs multilingual TTS."""
    api_key = _require_elevenlabs_key()
    voice_id = settings.ELEVENLABS_VOICE_ID.strip()
    if not voice_id or "your-voice-id" in voice_id:
        raise HTTPException(
            status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
            detail="ELEVENLABS_VOICE_ID is not configured in backend/.env.",
        )

    payload = {
        "text": text[:2500],
        "model_id": settings.ELEVENLABS_MODEL_ID,
        "voice_settings": {
            "stability": 0.5,
            "similarity_boost": 0.75,
        },
    }

    async with httpx.AsyncClient(timeout=45.0) as client:
        resp = await client.post(
            f"{ELEVENLABS_BASE_URL}/text-to-speech/{voice_id}",
            headers={
                "xi-api-key": api_key,
                "Accept": "audio/mpeg",
                "Content-Type": "application/json",
            },
            json=payload,
        )

    if resp.status_code >= 400:
        raise HTTPException(
            status_code=status.HTTP_502_BAD_GATEWAY,
            detail=f"ElevenLabs TTS generation failed ({resp.status_code}): {resp.text}",
        )
    return resp.content


async def get_elevenlabs_agent_signed_url() -> dict:
    """Generate a signed WebSocket URL for ElevenLabs Conversational AI Agent."""
    api_key = _require_elevenlabs_key()
    agent_id = settings.ELEVENLABS_AGENT_ID.strip()
    if not agent_id:
        raise HTTPException(
            status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
            detail="ELEVENLABS_AGENT_ID is not configured. Using Scribe STT + OpenRouter + ElevenLabs TTS conversational pipeline instead.",
        )

    async with httpx.AsyncClient(timeout=20.0) as client:
        resp = await client.get(
            f"{ELEVENLABS_BASE_URL}/convai/conversation/get-signed-url",
            params={"agent_id": agent_id},
            headers={"xi-api-key": api_key},
        )

    if resp.status_code >= 400:
        raise HTTPException(
            status_code=status.HTTP_502_BAD_GATEWAY,
            detail=f"Failed to obtain ElevenLabs Agent signed URL: {resp.text}",
        )
    return resp.json()
