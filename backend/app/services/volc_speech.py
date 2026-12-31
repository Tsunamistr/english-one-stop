"""Volcengine Doubao speech clients for AI Tutor (streaming ASR 2.0 + Seed TTS 3.0)."""
from __future__ import annotations

import asyncio
import base64
import gzip
import json
import os
import struct
import uuid
from collections.abc import Awaitable, Callable
from typing import Any
from urllib.parse import quote

import websockets

SPEECH_KEY_ENV = "VOLC_SPEECH_API_KEY"
ASR_URL = "wss://openspeech.bytedance.com/api/v3/sauc/bigmodel"
ASR_RESOURCE_ID = "volc.seedasr.sauc.duration"
TTS_BASE_URL = "wss://voice.cn-beijing.volces.com/api/v3/text-to-speech"
TTS_MODEL = "doubao-seed-tts-3.0"


class VolcSpeechError(Exception):
    def __init__(self, message: str, code: str = "speech_error") -> None:
        super().__init__(message)
        self.message = message
        self.code = code

    def __str__(self) -> str:
        return self.message


SPEECH_CONFIG_KEY = "volc_speech_api_key"


def _stored_speech_key() -> str:
    """Read the DPAPI-encrypted speech key saved from the app settings UI."""
    try:
        from contextlib import closing
        from ..database import connect
        from ..security import unprotect_text

        with closing(connect()) as connection:
            row = connection.execute(
                "SELECT value FROM app_settings WHERE key = ?",
                (SPEECH_CONFIG_KEY,),
            ).fetchone()
        if row is None:
            return ""
        encrypted = row["value"] if hasattr(row, "keys") else row[0]
        if not encrypted:
            return ""
        return unprotect_text(str(encrypted)).strip()
    except Exception:  # noqa: BLE001 - missing/corrupt settings just mean "not configured"
        return ""


def speech_key_source() -> str:
    if _stored_speech_key():
        return "app"
    if os.environ.get(SPEECH_KEY_ENV, "").strip():
        return "env"
    return "none"


def speech_api_key() -> str:
    # A key saved in the app overrides the environment variable so users can
    # change it inside the UI without restarting; clearing it falls back to env.
    stored = _stored_speech_key()
    if stored:
        return stored
    return os.environ.get(SPEECH_KEY_ENV, "").strip()


def speech_available() -> bool:
    return bool(speech_api_key())


def save_speech_key(connection, api_key: str) -> None:
    value = str(api_key or "").strip()
    if not value:
        raise ValueError("请输入语音 API Key")
    if len(value) > 512 or any(character.isspace() for character in value):
        raise ValueError("语音 API Key 格式不正确")
    from ..security import protect_text

    encrypted = protect_text(value)
    connection.execute(
        """
        INSERT INTO app_settings(key, value) VALUES(?, ?)
        ON CONFLICT(key) DO UPDATE SET value = excluded.value
        """,
        (SPEECH_CONFIG_KEY, encrypted),
    )
    connection.commit()


def clear_speech_key(connection) -> None:
    connection.execute("DELETE FROM app_settings WHERE key = ?", (SPEECH_CONFIG_KEY,))
    connection.commit()


def _auth_headers(api_key: str, resource_id: str) -> dict[str, str]:
    request_id = str(uuid.uuid4())
    return {
        "X-Api-Key": api_key,
        "X-Api-Resource-Id": resource_id,
        "X-Api-Request-Id": request_id,
        "X-Api-Connect-Id": request_id,
        "X-Api-Sequence": "-1",
    }


def _friendly_connect_error(error: BaseException, service: str) -> VolcSpeechError:
    response = getattr(error, "response", None)
    status = getattr(response, "status_code", None)
    body = b""
    if response is not None:
        raw_body = getattr(response, "body", None)
        if isinstance(raw_body, (bytes, bytearray)):
            body = bytes(raw_body)
    detail = body.decode("utf-8", "replace")[:200] if body else ""
    if status == 401:
        return VolcSpeechError(f"{service}鉴权失败：API Key 无效，请检查 VOLC_SPEECH_API_KEY", "speech_auth_failed")
    if status == 403:
        if "not granted" in detail:
            return VolcSpeechError(f"{service}未开通或当前项目未授权该模型（403），请在豆包语音控制台开通", "speech_not_granted")
        return VolcSpeechError(f"{service}拒绝访问（403）：{detail or '无权访问'}", "speech_forbidden")
    if status:
        return VolcSpeechError(f"{service}连接失败（HTTP {status}）{('：' + detail) if detail else ''}", "speech_connect_failed")
    return VolcSpeechError(f"{service}连接失败：{type(error).__name__}", "speech_connect_failed")


# ---------------------------------------------------------------------------
# Streaming ASR 2.0 (binary websocket protocol)
# ---------------------------------------------------------------------------

def _asr_full_request(request: dict[str, Any], seq: int = 1) -> bytes:
    payload = gzip.compress(json.dumps(request, ensure_ascii=False).encode("utf-8"))
    header = bytes((0x11, (0b0001 << 4) | 0b0001, (0b0001 << 4) | 0b0001, 0x00))
    return header + struct.pack(">i", seq) + struct.pack(">I", len(payload)) + payload


def _asr_audio_frame(seq: int, pcm: bytes, *, last: bool = False) -> bytes:
    flags = 0b0011 if last else 0b0001
    value = -seq if last else seq
    payload = gzip.compress(pcm)
    header = bytes((0x11, (0b0010 << 4) | flags, 0x01, 0x00))
    return header + struct.pack(">i", value) + struct.pack(">I", len(payload)) + payload


def _parse_asr_frame(message: bytes) -> dict[str, Any]:
    if len(message) < 4:
        raise VolcSpeechError("识别服务返回了无效数据", "asr_invalid_frame")
    header_size = (message[0] & 0x0F) * 4
    message_type = message[1] >> 4
    flags = message[1] & 0x0F
    compression = message[2] & 0x0F
    offset = header_size
    sequence: int | None = None
    if flags & 0x01:
        sequence = struct.unpack(">i", message[offset:offset + 4])[0]
        offset += 4
    if message_type == 0b1111:  # error response
        if len(message) < offset + 8:
            raise VolcSpeechError("识别服务返回错误", "asr_server_error")
        code = struct.unpack(">I", message[offset:offset + 4])[0]
        size = struct.unpack(">I", message[offset + 4:offset + 8])[0]
        payload = message[offset + 8:offset + 8 + size]
        if compression == 0b0001 and payload:
            payload = gzip.decompress(payload)
        raise VolcSpeechError(f"语音识别失败（{code}）：{payload.decode('utf-8', 'replace')[:160]}", "asr_server_error")
    if message_type == 0b1001:  # full server response
        if len(message) < offset + 4:
            raise VolcSpeechError("识别服务返回了不完整的数据", "asr_invalid_frame")
        size = struct.unpack(">I", message[offset:offset + 4])[0]
        payload = message[offset + 4:offset + 4 + size]
        if compression == 0b0001 and payload:
            payload = gzip.decompress(payload)
        return {"kind": "result", "sequence": sequence, "payload": json.loads(payload), "is_last": bool(flags & 0x02)}
    return {"kind": "ack", "sequence": sequence}


class AsrSession:
    """One streaming recognition connection. Partial events are cumulative snapshots."""

    def __init__(
        self,
        api_key: str,
        *,
        language: str = "en-US",
        on_partial: Callable[[str], Awaitable[None]] | None = None,
    ) -> None:
        self.api_key = api_key
        self.language = language
        self.on_partial = on_partial
        self.ws: Any = None
        self._reader: asyncio.Task[None] | None = None
        self._final: asyncio.Future[dict[str, Any]] = asyncio.get_running_loop().create_future()
        self._seq = 2
        self._send_closed = False
        self._latest_text = ""
        self._latest_duration = 0
        self._closed = False

    async def connect(self) -> None:
        try:
            self.ws = await websockets.connect(
                ASR_URL,
                additional_headers=_auth_headers(self.api_key, ASR_RESOURCE_ID),
                open_timeout=12,
                max_size=8 * 1024 * 1024,
            )
        except Exception as error:  # noqa: BLE001 - converted to a friendly message
            raise _friendly_connect_error(error, "语音识别") from error
        request = {
            "user": {"uid": "english-one-stop-tutor"},
            "audio": {
                "format": "pcm",
                "codec": "raw",
                "rate": 16000,
                "bits": 16,
                "channel": 1,
                "language": self.language,
            },
            "request": {
                "model_name": "bigmodel",
                "enable_itn": True,
                "enable_punc": True,
                "show_utterances": True,
                "result_type": "full",
            },
        }
        try:
            await self.ws.send(_asr_full_request(request, seq=1))
        except Exception as error:  # noqa: BLE001
            await self.aclose()
            raise VolcSpeechError("语音识别启动失败", "asr_start_failed") from error
        self._reader = asyncio.create_task(self._read_loop())

    async def send_audio(self, pcm: bytes) -> None:
        if self._send_closed or self.ws is None or not pcm:
            return
        try:
            await self.ws.send(_asr_audio_frame(self._seq, pcm, last=False))
            self._seq += 1
        except Exception as error:  # noqa: BLE001
            raise VolcSpeechError("语音识别连接中断", "asr_send_failed") from error

    async def finish(self) -> None:
        if self._send_closed or self.ws is None:
            return
        self._send_closed = True
        try:
            await self.ws.send(_asr_audio_frame(self._seq, b"", last=True))
        except Exception:  # noqa: BLE001 - the reader reports the real failure
            pass

    async def _read_loop(self) -> None:
        try:
            assert self.ws is not None
            while True:
                message = await self.ws.recv()
                if isinstance(message, str):
                    continue
                parsed = _parse_asr_frame(message)
                if parsed["kind"] != "result":
                    continue
                payload = parsed["payload"]
                result = payload.get("result") or {}
                text = str(result.get("text") or "")
                duration = int((payload.get("audio_info") or {}).get("duration") or 0)
                if duration:
                    self._latest_duration = duration
                if text and text != self._latest_text:
                    self._latest_text = text
                    if self.on_partial is not None:
                        try:
                            await self.on_partial(text)
                        except Exception:  # noqa: BLE001 - client disconnect must not kill the reader
                            pass
                if payload.get("is_last_package") or parsed.get("is_last"):
                    if not self._final.done():
                        self._final.set_result({"text": text or self._latest_text, "duration_ms": self._latest_duration})
                    return
        except websockets.ConnectionClosedOK:
            if not self._final.done():
                self._final.set_result({"text": self._latest_text, "duration_ms": self._latest_duration})
        except asyncio.CancelledError:
            raise
        except VolcSpeechError as error:
            if not self._final.done():
                self._final.set_exception(error)
        except Exception as error:  # noqa: BLE001
            if not self._final.done():
                self._final.set_exception(VolcSpeechError(f"语音识别失败：{type(error).__name__}", "asr_failed"))
        finally:
            try:
                if self.ws is not None:
                    await self.ws.close()
            except Exception:  # noqa: BLE001
                pass

    async def wait_final(self, timeout: float = 15.0) -> dict[str, Any]:
        try:
            return await asyncio.wait_for(asyncio.shield(self._final), timeout=timeout)
        except asyncio.TimeoutError as error:
            raise VolcSpeechError("语音识别超时，请再试一次", "asr_timeout") from error

    async def aclose(self) -> None:
        if self._closed:
            return
        self._closed = True
        try:
            if self.ws is not None:
                await self.ws.close()
        except Exception:  # noqa: BLE001
            pass
        reader = self._reader
        if reader is not None and not reader.done() and reader is not asyncio.current_task():
            reader.cancel()
            try:
                await reader
            except (asyncio.CancelledError, Exception):  # noqa: BLE001
                pass
        if not self._final.done():
            self._final.cancel()


# ---------------------------------------------------------------------------
# Seed TTS 3.0 (bidirectional websocket, JSON events, PCM audio)
# ---------------------------------------------------------------------------

class TtsSession:
    """One streaming synthesis session: send text events, receive PCM audio events."""

    def __init__(
        self,
        api_key: str,
        voice_id: str,
        *,
        speed: float = 1.0,
        instructions: str = "",
        language_code: str = "en",
        sample_rate: int = 24000,
    ) -> None:
        self.api_key = api_key
        self.voice_id = voice_id
        self.speed = max(0.5, min(2.0, float(speed)))
        self.instructions = instructions.strip()
        self.language_code = language_code
        self.sample_rate = sample_rate
        self.ws: Any = None
        self.session_id = str(uuid.uuid4())

    async def connect(self) -> None:
        url = f"{TTS_BASE_URL}/{quote(self.voice_id, safe='')}/streaming-input"
        try:
            self.ws = await websockets.connect(
                url,
                additional_headers={"X-Api-Key": self.api_key},
                open_timeout=12,
                max_size=16 * 1024 * 1024,
            )
        except Exception as error:  # noqa: BLE001
            raise _friendly_connect_error(error, "语音合成") from error
        init: dict[str, Any] = {
            "event": "init",
            "session_id": self.session_id,
            "model_id": TTS_MODEL,
            "language_code": self.language_code,
            "output_format": {"format": "pcm", "sample_rate": self.sample_rate},
            "voice_settings": {
                "speed": self.speed,
                **({"instructions": [self.instructions]} if self.instructions else {}),
            },
            "text_normalization": True,
            "enable_markdown_filter": True,
            "enable_inline_tag": True,
            "enable_subtitle": False,
        }
        try:
            await self.ws.send(json.dumps(init, ensure_ascii=False))
            while True:
                raw = await asyncio.wait_for(self.ws.recv(), timeout=12)
                if isinstance(raw, bytes):
                    continue
                event = json.loads(raw)
                kind = event.get("event")
                if kind == "ready":
                    return
                if kind == "error":
                    raise VolcSpeechError(f"语音合成失败：{_tts_error_message(event)}", "tts_error")
        except VolcSpeechError:
            await self.aclose()
            raise
        except Exception as error:  # noqa: BLE001
            await self.aclose()
            raise VolcSpeechError(f"语音合成启动失败：{type(error).__name__}", "tts_start_failed") from error

    async def send_text(self, text: str) -> None:
        if not text or self.ws is None:
            return
        await self.ws.send(json.dumps({"event": "text", "content": text}, ensure_ascii=False))

    async def finish(self) -> None:
        if self.ws is None:
            return
        try:
            await self.ws.send(json.dumps({"event": "close"}, ensure_ascii=False))
        except Exception:  # noqa: BLE001
            pass

    async def recv(self) -> tuple[str, bytes | None, dict[str, Any]]:
        if self.ws is None:
            raise VolcSpeechError("语音合成尚未连接", "tts_not_connected")
        raw = await self.ws.recv()
        if isinstance(raw, bytes):
            return ("binary", raw, {})
        event = json.loads(raw)
        kind = event.get("event")
        if kind == "audio":
            try:
                audio = base64.b64decode(str(event.get("audio") or ""))
            except Exception:  # noqa: BLE001
                audio = b""
            return ("audio", audio, event)
        if kind == "final":
            return ("final", None, event)
        if kind == "error":
            return ("error", None, event)
        return ("other", None, event)

    async def aclose(self) -> None:
        try:
            if self.ws is not None:
                await self.ws.close()
        except Exception:  # noqa: BLE001
            pass
        self.ws = None


def _tts_error_message(event: dict[str, Any]) -> str:
    error = event.get("error")
    if isinstance(error, dict):
        return str(error.get("message") or error.get("code") or "未知错误")[:200]
    return str(error or event.get("message") or "未知错误")[:200]
