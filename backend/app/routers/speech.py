from __future__ import annotations

import asyncio
import sqlite3

from fastapi import APIRouter, Depends, HTTPException, Query, Response
from pydantic import BaseModel, Field

from ..database import get_db
from ..schemas import SpeechSynthesisRequest
from ..services.speech import SpeechError, get_speech_service, word_audio
from ..services.tutor_presets import DEFAULT_VOICE_ID
from ..services.volc_speech import (
    ASR_RESOURCE_ID,
    TTS_MODEL,
    AsrSession,
    TtsSession,
    VolcSpeechError,
    clear_speech_key,
    save_speech_key,
    speech_api_key,
    speech_available,
    speech_key_source,
)


router = APIRouter(prefix="/speech", tags=["speech"])


class SpeechKeyUpdate(BaseModel):
    api_key: str = Field(default="", max_length=1024)


def _speech_config_payload() -> dict[str, object]:
    return {
        "configured": speech_available(),
        "source": speech_key_source(),
        "provider": "火山引擎豆包语音",
        "tts_model": TTS_MODEL,
        "asr_resource_id": ASR_RESOURCE_ID,
        "default_voice_id": DEFAULT_VOICE_ID,
    }


@router.get("/config")
def read_speech_config() -> dict[str, object]:
    return _speech_config_payload()


@router.put("/config")
def write_speech_config(
    payload: SpeechKeyUpdate,
    connection: sqlite3.Connection = Depends(get_db),
) -> dict[str, object]:
    try:
        save_speech_key(connection, payload.api_key)
    except ValueError as error:
        raise HTTPException(400, str(error)) from error
    return _speech_config_payload()


@router.delete("/config")
def remove_speech_config(connection: sqlite3.Connection = Depends(get_db)) -> dict[str, object]:
    clear_speech_key(connection)
    return _speech_config_payload()


@router.post("/config/test")
async def test_speech_config() -> dict[str, object]:
    key = speech_api_key()
    if not key:
        raise HTTPException(400, "尚未配置语音 API Key")
    # 1) Streaming ASR permission (handshake only; no audio is billed).
    asr = AsrSession(key, language="en-US")
    try:
        await asr.connect()
    except VolcSpeechError as error:
        await asr.aclose()
        raise HTTPException(400, error.message) from error
    await asr.aclose()
    # 2) Seed TTS 3.0: synthesize one very short word and discard it.
    tts = TtsSession(key, DEFAULT_VOICE_ID, speed=1.0, instructions="", language_code="en")
    got_audio = False
    try:
        await tts.connect()
        await tts.send_text("Hi")
        await tts.finish()
        while True:
            kind, audio, event = await asyncio.wait_for(tts.recv(), timeout=15)
            if kind == "audio" and audio:
                got_audio = True
            elif kind == "final":
                break
            elif kind == "error":
                raise VolcSpeechError("语音合成返回错误", "tts_error")
        if not got_audio:
            raise VolcSpeechError("语音合成没有返回音频", "tts_no_audio")
    except VolcSpeechError as error:
        raise HTTPException(400, error.message) from error
    except asyncio.TimeoutError as error:
        raise HTTPException(400, "语音合成超时，请稍后再试") from error
    finally:
        await tts.aclose()
    return {
        "ok": True,
        "message": "语音识别与语音合成连接成功：豆包流式 ASR 2.0 + Seed TTS 3.0",
        "config": _speech_config_payload(),
    }


@router.get("/status")
def status() -> dict[str, object]:
    return get_speech_service().status()


@router.get("/word")
def dictionary_word_audio(
    text: str = Query(min_length=1, max_length=64),
    accent: str = "us",
) -> Response:
    try:
        result = word_audio(text, accent)
    except SpeechError as exc:
        raise HTTPException(
            status_code=exc.status_code,
            detail=exc.message,
            headers={"X-Speech-Error": exc.code},
        ) from exc
    return Response(
        content=result["audio"],
        media_type=str(result["media_type"]),
        headers={
            "Cache-Control": "private, max-age=86400",
            "X-Speech-Accent": str(result["accent"]),
            "X-Speech-Source": str(result["source"]),
        },
    )


@router.post("/synthesize")
def synthesize(payload: SpeechSynthesisRequest) -> Response:
    try:
        result = get_speech_service().synthesize(payload.text, payload.accent)
    except SpeechError as exc:
        raise HTTPException(
            status_code=exc.status_code,
            detail=exc.message,
            headers={"X-Speech-Error": exc.code},
        ) from exc
    return Response(
        content=result["audio"],
        media_type="audio/wav",
        headers={
            "Cache-Control": "no-store",
            "X-Speech-Accent": str(result["accent"]),
            "X-Sample-Rate": str(result["sample_rate"]),
        },
    )
