from __future__ import annotations

from fastapi import APIRouter, HTTPException, Query, Response

from ..schemas import SpeechSynthesisRequest
from ..services.speech import SpeechError, get_speech_service, word_audio


router = APIRouter(prefix="/speech", tags=["speech"])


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
