"""AI Tutor speaking-practice API: roles/topics, sessions, reports and the live voice socket."""
from __future__ import annotations

import asyncio
import json
import re
import sqlite3
from typing import Any

import httpx
from fastapi import APIRouter, Depends, HTTPException, WebSocket, WebSocketDisconnect
from pydantic import BaseModel, Field

from ..database import connect, get_db
from ..services import tutor as tutor_service
from ..services.ai_client import stream_chat_completion
from ..services.tutor_dialog import (
    SentenceChunker,
    build_opening_messages,
    build_reply_messages,
    strip_emotion_tags,
)
from ..services.tutor_tags import (
    TagStreamSanitizer,
    prefix_active_control,
    resolve_session_mode,
    sanitize_text,
)
from ..services.volc_speech import (
    AsrSession,
    TtsSession,
    VolcSpeechError,
    speech_api_key,
    speech_available,
)

router = APIRouter(prefix="/tutor", tags=["tutor"])


class RoleWrite(BaseModel):
    name: str = Field(default="", max_length=120)
    identity: str = Field(default="", max_length=160)
    persona: str = Field(default="", max_length=4000)
    voice_id: str = Field(default="", max_length=160)
    speed: float = 1.0
    tone_instruction: str = Field(default="", max_length=400)
    opening_line: str = Field(default="", max_length=1000)
    boundaries: str = Field(default="", max_length=1000)
    extra_prompt: str = Field(default="", max_length=4000)


class TopicWrite(BaseModel):
    title: str = Field(default="", max_length=160)
    category: str = Field(default="", max_length=80)
    description: str = Field(default="", max_length=3000)
    learner_goal: str = Field(default="", max_length=1200)
    ai_stance: str = Field(default="", max_length=1200)
    difficulty: str = Field(default="B1", max_length=8)
    key_phrases: list[str] | str = Field(default_factory=list)
    opening_question: str = Field(default="", max_length=1000)


class SessionCreate(BaseModel):
    role_id: int
    mode: str = Field(default="scene", max_length=16)
    topic_id: int | None = None
    difficulty: str | None = Field(default=None, max_length=8)
    correction_mode: str = Field(default="immersion", max_length=24)
    target_minutes: int = 10


def _raise_http(error: Exception) -> None:
    if isinstance(error, LookupError):
        raise HTTPException(404, str(error)) from error
    if isinstance(error, ValueError):
        raise HTTPException(400, str(error)) from error
    raise error


@router.get("/bootstrap")
def bootstrap(connection: sqlite3.Connection = Depends(get_db)) -> dict[str, Any]:
    return tutor_service.bootstrap(connection)


@router.get("/roles")
def list_roles(connection: sqlite3.Connection = Depends(get_db)) -> list[dict[str, Any]]:
    return tutor_service.list_roles(connection)


@router.post("/roles")
def create_role(request: RoleWrite, connection: sqlite3.Connection = Depends(get_db)) -> dict[str, Any]:
    try:
        return tutor_service.create_role(connection, request.model_dump())
    except (ValueError, LookupError) as error:
        _raise_http(error)
        raise


@router.put("/roles/{role_id}")
def update_role(role_id: int, request: RoleWrite, connection: sqlite3.Connection = Depends(get_db)) -> dict[str, Any]:
    try:
        return tutor_service.update_role(connection, role_id, request.model_dump())
    except (ValueError, LookupError) as error:
        _raise_http(error)
        raise


@router.delete("/roles/{role_id}")
def delete_role(role_id: int, connection: sqlite3.Connection = Depends(get_db)) -> dict[str, bool]:
    try:
        tutor_service.delete_role(connection, role_id)
    except (ValueError, LookupError) as error:
        _raise_http(error)
    return {"ok": True}


@router.get("/topics")
def list_topics(connection: sqlite3.Connection = Depends(get_db)) -> list[dict[str, Any]]:
    return tutor_service.list_topics(connection)


@router.post("/topics")
def create_topic(request: TopicWrite, connection: sqlite3.Connection = Depends(get_db)) -> dict[str, Any]:
    try:
        return tutor_service.create_topic(connection, request.model_dump())
    except (ValueError, LookupError) as error:
        _raise_http(error)
        raise


@router.put("/topics/{topic_id}")
def update_topic(topic_id: int, request: TopicWrite, connection: sqlite3.Connection = Depends(get_db)) -> dict[str, Any]:
    try:
        return tutor_service.update_topic(connection, topic_id, request.model_dump())
    except (ValueError, LookupError) as error:
        _raise_http(error)
        raise


@router.delete("/topics/{topic_id}")
def delete_topic(topic_id: int, connection: sqlite3.Connection = Depends(get_db)) -> dict[str, bool]:
    try:
        tutor_service.delete_topic(connection, topic_id)
    except (ValueError, LookupError) as error:
        _raise_http(error)
    return {"ok": True}


@router.get("/sessions")
def list_sessions(limit: int = 50, connection: sqlite3.Connection = Depends(get_db)) -> list[dict[str, Any]]:
    return tutor_service.list_sessions(connection, limit)


@router.post("/sessions")
def create_session(request: SessionCreate, connection: sqlite3.Connection = Depends(get_db)) -> dict[str, Any]:
    try:
        return tutor_service.create_session(
            connection,
            role_id=request.role_id,
            topic_id=request.topic_id,
            mode=request.mode,
            difficulty=request.difficulty,
            correction_mode=request.correction_mode,
            target_minutes=request.target_minutes,
        )
    except (ValueError, LookupError) as error:
        _raise_http(error)
        raise


@router.get("/sessions/{session_id}")
def get_session(session_id: int, connection: sqlite3.Connection = Depends(get_db)) -> dict[str, Any]:
    try:
        return tutor_service.get_session(connection, session_id)
    except (ValueError, LookupError) as error:
        _raise_http(error)
        raise


@router.delete("/sessions/{session_id}")
def delete_session(session_id: int, connection: sqlite3.Connection = Depends(get_db)) -> dict[str, bool]:
    try:
        tutor_service.delete_session(connection, session_id)
    except (ValueError, LookupError) as error:
        _raise_http(error)
    return {"ok": True}


@router.post("/sessions/{session_id}/repeat")
def repeat_session(session_id: int, connection: sqlite3.Connection = Depends(get_db)) -> dict[str, Any]:
    try:
        return tutor_service.repeat_session(connection, session_id)
    except (ValueError, LookupError) as error:
        _raise_http(error)
        raise


@router.post("/sessions/{session_id}/finish")
def finish_session(session_id: int, connection: sqlite3.Connection = Depends(get_db)) -> dict[str, Any]:
    try:
        return tutor_service.finish_session(connection, session_id)
    except (ValueError, LookupError) as error:
        _raise_http(error)
        raise


@router.post("/sessions/{session_id}/hint")
def session_hint(session_id: int, connection: sqlite3.Connection = Depends(get_db)) -> dict[str, Any]:
    try:
        return tutor_service.hint_for_session(connection, session_id)
    except (ValueError, LookupError) as error:
        _raise_http(error)
        raise


# ---------------------------------------------------------------------------
# Live voice WebSocket: browser PCM -> streaming ASR -> streaming LLM -> streaming TTS PCM
# ---------------------------------------------------------------------------

class _LiveVoice:
    def __init__(self, websocket: WebSocket, session_id: int) -> None:
        self.ws = websocket
        self.session_id = session_id
        self.db = connect()
        self.send_lock = asyncio.Lock()
        self.db_lock = asyncio.Lock()
        self.asr: AsrSession | None = None
        self.asr_finish_task: asyncio.Task[None] | None = None
        self.task: asyncio.Task[None] | None = None
        self.task_kind = ""
        self.cancel_event: asyncio.Event | None = None
        self.current_tts: TtsSession | None = None
        self.session: dict[str, Any] = {}
        self.closed = False

    async def send_json(self, payload: dict[str, Any]) -> None:
        if self.closed:
            return
        async with self.send_lock:
            try:
                await self.ws.send_json(payload)
            except Exception:  # noqa: BLE001 - the receive loop handles disconnect
                pass

    async def send_bytes(self, data: bytes) -> None:
        if self.closed:
            return
        async with self.send_lock:
            try:
                await self.ws.send_bytes(data)
            except Exception:  # noqa: BLE001
                pass

    async def send_error(self, scope: str, message: str) -> None:
        await self.send_json({"type": "error", "scope": scope, "message": message})

    def _load_session_sync(self) -> dict[str, Any]:
        return tutor_service.get_session(self.db, self.session_id)

    async def load_session(self) -> dict[str, Any]:
        async with self.db_lock:
            self.session = self._load_session_sync()
        return self.session

    async def _send_partial(self, text: str) -> None:
        await self.send_json({"type": "asr_partial", "text": text})

    async def start(self) -> None:
        await self.load_session()
        if self.session.get("status") == "completed":
            await self.send_error("session", "这场对话已经结束，请从记录里查看复盘或再练一次。")
            return
        if not speech_available():
            await self.send_error(
                "config",
                "尚未配置火山语音 Key。请设置环境变量 VOLC_SPEECH_API_KEY 后重启应用。",
            )
            return
        await self.send_json({"type": "ready", "session_id": self.session_id})

    async def _cancel_active(self, notify: bool = True) -> None:
        task = self.task
        kind = self.task_kind
        if task is not None and not task.done():
            if self.cancel_event is not None:
                self.cancel_event.set()
            task.cancel()
            try:
                await task
            except (asyncio.CancelledError, Exception):  # noqa: BLE001
                pass
            if notify:
                if kind == "replay":
                    await self.send_json({"type": "replay_done", "cancelled": True})
                else:
                    await self.send_json({"type": "assistant_cancelled"})
        self.task = None
        self.task_kind = ""
        self.cancel_event = None
        self.current_tts = None

    async def _close_asr(self) -> None:
        asr = self.asr
        self.asr = None
        if asr is not None:
            await asr.aclose()

    async def _cancel_asr_finish(self) -> None:
        task = self.asr_finish_task
        self.asr_finish_task = None
        if task is not None and not task.done():
            task.cancel()
            try:
                await task
            except (asyncio.CancelledError, Exception):  # noqa: BLE001
                pass

    async def _start_asr(self) -> None:
        await self._cancel_asr_finish()
        await self._close_asr()
        key = speech_api_key()
        if not key:
            await self.send_error("config", "尚未配置火山语音 Key。")
            return
        asr = AsrSession(key, language="en-US", on_partial=self._send_partial)
        try:
            await asr.connect()
        except VolcSpeechError as error:
            await self.send_error("asr", error.message)
            return
        self.asr = asr
        await self.send_json({"type": "listening"})

    async def _start_task(self, kind: str, factory) -> None:
        await self._cancel_active(notify=True)
        self.cancel_event = asyncio.Event()
        self.task_kind = kind
        self.task = asyncio.create_task(factory(self.cancel_event))

    async def _tts_pump(self, tts: TtsSession, done: asyncio.Event, state: dict[str, Any]) -> None:
        try:
            while True:
                kind, audio, event = await asyncio.wait_for(tts.recv(), timeout=30)
                if kind == "audio":
                    if audio:
                        state["bytes"] = int(state.get("bytes") or 0) + len(audio)
                        await self.send_bytes(audio)
                elif kind == "final":
                    reason = str(event.get("reason") or "")
                    if "CLOSED" in reason.upper() or (event.get("is_final") and "CLOSED" in reason.upper()):
                        break
                    # Flush finals are only emitted for explicit flush batches; treat them as progress.
                    if "FLUSH" in reason.upper():
                        continue
                    break
                elif kind == "error":
                    error = event.get("error") if isinstance(event.get("error"), dict) else {}
                    raise VolcSpeechError(
                        f"语音合成失败：{error.get('message') or error.get('code') or '未知错误'}",
                        "tts_error",
                    )
        except asyncio.CancelledError:
            raise
        except asyncio.TimeoutError:
            state["error"] = "语音合成超时"
        except VolcSpeechError as error:
            state["error"] = error.message
        except Exception as error:  # noqa: BLE001
            state["error"] = f"语音合成连接中断：{type(error).__name__}"
        finally:
            done.set()

    async def _new_tts(self) -> TtsSession | None:
        key = speech_api_key()
        if not key:
            return None
        role = self.session.get("role") or {}
        tts = TtsSession(
            key,
            str(role.get("voice_id") or ""),
            speed=float(role.get("speed") or 1.0),
            instructions=str(role.get("tone_instruction") or ""),
            language_code="en",
        )
        try:
            await tts.connect()
        except VolcSpeechError as error:
            await self.send_json({"type": "warning", "scope": "tts", "message": error.message})
            return None
        self.current_tts = tts
        return tts

    async def _finish_tts(self, tts: TtsSession | None, reader: asyncio.Task[None] | None, done: asyncio.Event, state: dict[str, Any]) -> None:
        if tts is not None:
            await tts.finish()
            try:
                await asyncio.wait_for(done.wait(), timeout=25)
            except asyncio.TimeoutError:
                state["error"] = state.get("error") or "语音合成超时"
        else:
            done.set()
        if state.get("error"):
            await self.send_json({"type": "warning", "scope": "tts", "message": state["error"]})
        if reader is not None and not reader.done():
            reader.cancel()
            try:
                await reader
            except (asyncio.CancelledError, Exception):  # noqa: BLE001
                pass
        if tts is not None:
            await tts.aclose()
        self.current_tts = None

    async def _respond_opening(self, cancel_event: asyncio.Event) -> None:
        await self._generate_and_speak(cancel_event, opening=True)

    async def _respond_reply(self, cancel_event: asyncio.Event) -> None:
        await self._generate_and_speak(cancel_event, opening=False)

    async def _generate_and_speak(self, cancel_event: asyncio.Event, *, opening: bool) -> None:
        tts: TtsSession | None = None
        reader: asyncio.Task[None] | None = None
        done = asyncio.Event()
        state: dict[str, Any] = {"bytes": 0, "error": ""}
        full_raw = ""
        try:
            async with self.db_lock:
                session = self._load_session_sync()
            self.session = session
            await self.send_json({"type": "assistant_start", "opening": opening})
            messages = build_opening_messages(session) if opening else build_reply_messages(session, session["turns"])

            tts = await self._new_tts()
            if tts is not None:
                reader = asyncio.create_task(self._tts_pump(tts, done, state))
            else:
                done.set()

            sanitizer = TagStreamSanitizer(resolve_session_mode(session))
            chunker = SentenceChunker()
            active_control: str | None = None

            async def forward_piece(piece: str) -> bool:
                nonlocal active_control
                if tts is None or not piece:
                    return True
                payload, active_control = prefix_active_control(piece, active_control)
                try:
                    await tts.send_text(payload)
                except Exception as error:  # noqa: BLE001
                    state["error"] = f"语音合成发送失败：{type(error).__name__}"
                    return False
                return True

            try:
                async for delta in stream_chat_completion(
                    self.db, messages, provider_session=f"ses_tutor_{self.session_id}"
                ):
                    if cancel_event.is_set():
                        break
                    if not delta:
                        continue
                    cleaned = sanitizer.feed(delta)
                    if not cleaned:
                        continue
                    full_raw += cleaned
                    await self.send_json({"type": "assistant_delta", "text": cleaned})
                    if tts is not None:
                        for piece in chunker.feed(cleaned):
                            if cancel_event.is_set() or not await forward_piece(piece):
                                break
                        if state.get("error"):
                            break
            except (ValueError, LookupError, httpx.HTTPError) as error:
                if not cancel_event.is_set():
                    await self.send_json({"type": "assistant_failed", "message": f"模型回复失败：{error}"})
                return

            if cancel_event.is_set():
                return
            if not state.get("error"):
                tail = sanitizer.flush()
                if tail:
                    full_raw += tail
                    await self.send_json({"type": "assistant_delta", "text": tail})
                    if tts is not None:
                        for piece in chunker.feed(tail):
                            if cancel_event.is_set() or not await forward_piece(piece):
                                break
            if not state.get("error") and tts is not None:
                for piece in chunker.flush():
                    if cancel_event.is_set() or not await forward_piece(piece):
                        break
            await self._finish_tts(tts, reader, done, state)
            tts = None
            reader = None
            if cancel_event.is_set():
                return

            full_raw = re.sub(r"[ \t]{2,}", " ", full_raw).strip()
            display_text = strip_emotion_tags(full_raw)
            if not display_text:
                await self.send_json({"type": "assistant_failed", "message": "模型没有返回内容，请再试一次。"})
                return
            duration_ms = int(state.get("bytes") or 0) // 48  # 24kHz 16-bit mono PCM: 48 bytes per ms
            try:
                async with self.db_lock:
                    turn = tutor_service.append_turn(
                        self.db,
                        self.session_id,
                        "assistant",
                        display_text,
                        raw_content=full_raw,
                        duration_ms=duration_ms,
                    )
            except (ValueError, LookupError, sqlite3.Error) as error:
                await self.send_error("db", f"保存对话失败：{error}")
                return
            await self.send_json(
                {
                    "type": "assistant_done",
                    "text": display_text,
                    "raw_text": full_raw,
                    "turn": turn,
                }
            )
        except asyncio.CancelledError:
            raise
        finally:
            if tts is not None:
                await tts.aclose()
            if reader is not None and not reader.done():
                reader.cancel()
                try:
                    await reader
                except (asyncio.CancelledError, Exception):  # noqa: BLE001
                    pass
            if tts is not None and self.current_tts is tts:
                self.current_tts = None

    async def _replay_last(self, cancel_event: asyncio.Event) -> None:
        async with self.db_lock:
            row = self.db.execute(
                "SELECT raw_content FROM tutor_turns WHERE session_id = ? AND role = 'assistant' ORDER BY seq DESC LIMIT 1",
                (self.session_id,),
            ).fetchone()
        if row is None:
            await self.send_json({"type": "replay_done", "cancelled": True})
            return
        raw = str(row["raw_content"] or "")
        sanitized = sanitize_text(raw, resolve_session_mode(self.session or {}))
        if not sanitized:
            await self.send_json({"type": "replay_done", "cancelled": True})
            return
        tts: TtsSession | None = None
        reader: asyncio.Task[None] | None = None
        done = asyncio.Event()
        state: dict[str, Any] = {"bytes": 0, "error": ""}
        try:
            await self.send_json({"type": "replay_start"})
            tts = await self._new_tts()
            if tts is None:
                await self.send_json({"type": "replay_done", "cancelled": True})
                return
            reader = asyncio.create_task(self._tts_pump(tts, done, state))
            await tts.send_text(sanitized)
            await self._finish_tts(tts, reader, done, state)
            tts = None
            reader = None
            if cancel_event.is_set():
                return
            await self.send_json({"type": "replay_done", "cancelled": False})
        except asyncio.CancelledError:
            raise
        finally:
            if tts is not None:
                await tts.aclose()
            if reader is not None and not reader.done():
                reader.cancel()
                try:
                    await reader
                except (asyncio.CancelledError, Exception):  # noqa: BLE001
                    pass

    async def handle_text(self, payload: dict[str, Any]) -> None:
        kind = str(payload.get("type") or "")
        if kind == "opening":
            await self._cancel_asr_finish()
            async with self.db_lock:
                session = self._load_session_sync()
            self.session = session
            if session["turns"]:
                await self.send_json({"type": "opening_skipped"})
                return
            if self.task is not None and not self.task.done():
                return
            await self._cancel_active(notify=True)
            self.cancel_event = asyncio.Event()
            self.task_kind = "reply"
            self.task = asyncio.create_task(self._respond_opening(self.cancel_event))
            return
        if kind == "audio_start":
            await self._cancel_active(notify=True)
            await self._start_asr()
            return
        if kind == "audio_end":
            asr = self.asr
            if asr is None or asr._send_closed:
                return
            self.asr = asr
            await asr.finish()

            async def finish_task() -> None:
                try:
                    result = await asr.wait_final(timeout=15)
                except asyncio.CancelledError:
                    raise
                except VolcSpeechError as error:
                    if self.asr is asr:
                        await self._close_asr()
                    if not self.closed:
                        await self.send_error("asr", error.message)
                        await self.send_json({"type": "asr_empty"})
                    return
                if self.asr is asr:
                    self.asr = None
                await asr.aclose()
                if self.closed:
                    return
                text = str(result.get("text") or "").strip()
                duration_ms = int(result.get("duration_ms") or 0)
                if not text:
                    await self.send_json({"type": "asr_empty"})
                    return
                try:
                    async with self.db_lock:
                        turn = tutor_service.append_turn(
                            self.db, self.session_id, "user", text, raw_content=text, duration_ms=duration_ms
                        )
                except (ValueError, LookupError, sqlite3.Error) as error:
                    await self.send_error("db", f"保存对话失败：{error}")
                    await self.send_json({"type": "asr_empty"})
                    return
                await self.send_json({"type": "asr_final", "text": text, "duration_ms": duration_ms, "turn": turn})
                if self.task is None or self.task.done():
                    self.cancel_event = asyncio.Event()
                    self.task_kind = "reply"
                    self.task = asyncio.create_task(self._respond_reply(self.cancel_event))

            self.asr_finish_task = asyncio.create_task(finish_task())
            return
        if kind == "interrupt":
            await self._cancel_active(notify=True)
            return
        if kind == "replay_last":
            await self._cancel_asr_finish()
            await self._cancel_active(notify=True)
            self.cancel_event = asyncio.Event()
            self.task_kind = "replay"
            self.task = asyncio.create_task(self._replay_last(self.cancel_event))
            return

    async def run(self) -> None:
        await self.ws.accept()
        try:
            await self.start()
            while True:
                message = await self.ws.receive()
                if message.get("type") == "websocket.disconnect":
                    break
                data = message.get("bytes")
                if data is not None:
                    if self.asr is not None and not self.asr._send_closed:
                        try:
                            await self.asr.send_audio(data)
                        except VolcSpeechError as error:
                            await self.send_error("asr", error.message)
                    continue
                text = message.get("text")
                if not text:
                    continue
                try:
                    payload = json.loads(text)
                except (TypeError, ValueError):
                    continue
                if isinstance(payload, dict):
                    await self.handle_text(payload)
        except WebSocketDisconnect:
            pass
        except Exception:  # noqa: BLE001 - never crash the server on a client socket
            pass
        finally:
            self.closed = True
            await self._cancel_asr_finish()
            await self._close_asr()
            await self._cancel_active(notify=False)
            try:
                await self.ws.close()
            except Exception:  # noqa: BLE001
                pass
            try:
                self.db.close()
            except Exception:  # noqa: BLE001
                pass


@router.websocket("/sessions/{session_id}/live")
async def live_session(websocket: WebSocket, session_id: int) -> None:
    live = _LiveVoice(websocket, session_id)
    await live.run()
