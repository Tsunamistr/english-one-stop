"""AI Tutor data access, sessions, reports and hints."""
from __future__ import annotations

import json
import sqlite3
from typing import Any

import httpx

from .ai_client import chat_completion, parse_json_response
from .tutor_dialog import (
    build_report_messages,
    compute_stats,
    local_report,
    normalize_report,
)
from .tutor_presets import (
    DEFAULT_VOICE_ID,
    TUTOR_CATEGORIES,
    TUTOR_CORRECTION_MODES,
    TUTOR_DIFFICULTIES,
    TUTOR_TARGET_MINUTES,
    TUTOR_VOICES,
    VOICE_IDS,
    ensure_tutor_presets,
    preset_scenes,
)


def _text(value: Any, limit: int) -> str:
    return str(value or "").strip()[:limit]


def role_payload(row: sqlite3.Row | dict[str, Any]) -> dict[str, Any]:
    data = dict(row)
    data["speed"] = float(data.get("speed") or 1.0)
    data["is_preset"] = bool(data.get("is_preset"))
    return data


def topic_payload(row: sqlite3.Row | dict[str, Any]) -> dict[str, Any]:
    data = dict(row)
    try:
        phrases = json.loads(data.get("key_phrases") or "[]")
    except (TypeError, ValueError):
        phrases = []
    data["key_phrases"] = [str(item).strip() for item in phrases if str(item).strip()] if isinstance(phrases, list) else []
    data["is_preset"] = bool(data.get("is_preset"))
    return data


def _normalize_phrases(value: Any) -> list[str]:
    if isinstance(value, str):
        raw = value.replace("\r", "\n").split("\n")
    elif isinstance(value, list):
        raw = value
    else:
        raw = []
    phrases: list[str] = []
    for item in raw:
        text = str(item or "").strip()[:100]
        if text and text not in phrases:
            phrases.append(text)
        if len(phrases) >= 12:
            break
    return phrases


def _normalize_role_fields(payload: dict[str, Any]) -> dict[str, Any]:
    name = _text(payload.get("name"), 60)
    if not name:
        raise ValueError("请填写角色名称")
    voice_id = _text(payload.get("voice_id"), 120) or DEFAULT_VOICE_ID
    if voice_id not in VOICE_IDS:
        raise ValueError("请选择可用的角色音色")
    try:
        speed = float(payload.get("speed") if payload.get("speed") is not None else 1.0)
    except (TypeError, ValueError):
        speed = 1.0
    speed = round(max(0.8, min(1.2, speed)), 2)
    return {
        "name": name,
        "identity": _text(payload.get("identity"), 80),
        "persona": _text(payload.get("persona"), 2000),
        "voice_id": voice_id,
        "speed": speed,
        "tone_instruction": _text(payload.get("tone_instruction"), 200),
        "opening_line": _text(payload.get("opening_line"), 500),
        "boundaries": _text(payload.get("boundaries"), 500),
        "extra_prompt": _text(payload.get("extra_prompt"), 2000),
    }


def _normalize_topic_fields(payload: dict[str, Any]) -> dict[str, Any]:
    title = _text(payload.get("title"), 80)
    if not title:
        raise ValueError("请填写主题标题")
    category = _text(payload.get("category"), 40)
    if category not in TUTOR_CATEGORIES:
        raise ValueError("请选择主题分类")
    difficulty = _text(payload.get("difficulty"), 4) or "B1"
    if difficulty not in TUTOR_DIFFICULTIES:
        difficulty = "B1"
    return {
        "title": title,
        "category": category,
        "description": _text(payload.get("description"), 1200),
        "learner_goal": _text(payload.get("learner_goal"), 600),
        "ai_stance": _text(payload.get("ai_stance"), 600),
        "difficulty": difficulty,
        "key_phrases": _normalize_phrases(payload.get("key_phrases")),
        "opening_question": _text(payload.get("opening_question"), 500),
    }


# ---------------------------------------------------------------------------
# Roles and topics
# ---------------------------------------------------------------------------

def list_roles(connection: sqlite3.Connection) -> list[dict[str, Any]]:
    rows = connection.execute(
        "SELECT * FROM tutor_roles ORDER BY is_preset DESC, id"
    ).fetchall()
    return [role_payload(row) for row in rows]


def _role_row(connection: sqlite3.Connection, role_id: int) -> sqlite3.Row:
    row = connection.execute("SELECT * FROM tutor_roles WHERE id = ?", (role_id,)).fetchone()
    if row is None:
        raise LookupError("角色不存在")
    return row


def create_role(connection: sqlite3.Connection, payload: dict[str, Any]) -> dict[str, Any]:
    fields = _normalize_role_fields(payload)
    cursor = connection.execute(
        """
        INSERT INTO tutor_roles
            (name, identity, persona, voice_id, speed, tone_instruction,
             opening_line, boundaries, extra_prompt, is_preset)
        VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, 0)
        """,
        (
            fields["name"], fields["identity"], fields["persona"], fields["voice_id"],
            fields["speed"], fields["tone_instruction"], fields["opening_line"],
            fields["boundaries"], fields["extra_prompt"],
        ),
    )
    connection.commit()
    return role_payload(_role_row(connection, int(cursor.lastrowid)))


def update_role(connection: sqlite3.Connection, role_id: int, payload: dict[str, Any]) -> dict[str, Any]:
    row = _role_row(connection, role_id)
    if row["is_preset"]:
        raise ValueError("预设角色不能直接修改，请复制为自定义角色")
    fields = _normalize_role_fields(payload)
    connection.execute(
        """
        UPDATE tutor_roles
        SET name = ?, identity = ?, persona = ?, voice_id = ?, speed = ?,
            tone_instruction = ?, opening_line = ?, boundaries = ?, extra_prompt = ?,
            updated_at = CURRENT_TIMESTAMP
        WHERE id = ?
        """,
        (
            fields["name"], fields["identity"], fields["persona"], fields["voice_id"],
            fields["speed"], fields["tone_instruction"], fields["opening_line"],
            fields["boundaries"], fields["extra_prompt"], role_id,
        ),
    )
    connection.commit()
    return role_payload(_role_row(connection, role_id))


def delete_role(connection: sqlite3.Connection, role_id: int) -> None:
    row = _role_row(connection, role_id)
    if row["is_preset"]:
        raise ValueError("预设角色不能删除")
    connection.execute("DELETE FROM tutor_roles WHERE id = ?", (role_id,))
    connection.commit()


def list_topics(connection: sqlite3.Connection) -> list[dict[str, Any]]:
    rows = connection.execute(
        "SELECT * FROM tutor_topics ORDER BY is_preset DESC, sort_order, id"
    ).fetchall()
    return [topic_payload(row) for row in rows]


def _topic_row(connection: sqlite3.Connection, topic_id: int) -> sqlite3.Row:
    row = connection.execute("SELECT * FROM tutor_topics WHERE id = ?", (topic_id,)).fetchone()
    if row is None:
        raise LookupError("主题不存在")
    return row


def create_topic(connection: sqlite3.Connection, payload: dict[str, Any]) -> dict[str, Any]:
    fields = _normalize_topic_fields(payload)
    cursor = connection.execute(
        """
        INSERT INTO tutor_topics
            (title, category, description, learner_goal, ai_stance, difficulty,
             key_phrases, opening_question, is_preset, sort_order)
        VALUES (?, ?, ?, ?, ?, ?, ?, ?, 0, 500)
        """,
        (
            fields["title"], fields["category"], fields["description"], fields["learner_goal"],
            fields["ai_stance"], fields["difficulty"], json.dumps(fields["key_phrases"], ensure_ascii=False),
            fields["opening_question"],
        ),
    )
    connection.commit()
    return topic_payload(_topic_row(connection, int(cursor.lastrowid)))


def update_topic(connection: sqlite3.Connection, topic_id: int, payload: dict[str, Any]) -> dict[str, Any]:
    row = _topic_row(connection, topic_id)
    if row["is_preset"]:
        raise ValueError("预设主题不能直接修改，请复制为自定义主题")
    fields = _normalize_topic_fields(payload)
    connection.execute(
        """
        UPDATE tutor_topics
        SET title = ?, category = ?, description = ?, learner_goal = ?, ai_stance = ?,
            difficulty = ?, key_phrases = ?, opening_question = ?, updated_at = CURRENT_TIMESTAMP
        WHERE id = ?
        """,
        (
            fields["title"], fields["category"], fields["description"], fields["learner_goal"],
            fields["ai_stance"], fields["difficulty"], json.dumps(fields["key_phrases"], ensure_ascii=False),
            fields["opening_question"], topic_id,
        ),
    )
    connection.commit()
    return topic_payload(_topic_row(connection, topic_id))


def delete_topic(connection: sqlite3.Connection, topic_id: int) -> None:
    row = _topic_row(connection, topic_id)
    if row["is_preset"]:
        raise ValueError("预设主题不能删除")
    connection.execute("DELETE FROM tutor_topics WHERE id = ?", (topic_id,))
    connection.commit()


# ---------------------------------------------------------------------------
# Sessions
# ---------------------------------------------------------------------------

def _role_snapshot(row: sqlite3.Row | dict[str, Any]) -> dict[str, Any]:
    data = dict(row)
    return {
        "id": data.get("id"),
        "name": data.get("name") or "",
        "identity": data.get("identity") or "",
        "persona": data.get("persona") or "",
        "voice_id": data.get("voice_id") or DEFAULT_VOICE_ID,
        "speed": float(data.get("speed") or 1.0),
        "tone_instruction": data.get("tone_instruction") or "",
        "opening_line": data.get("opening_line") or "",
        "boundaries": data.get("boundaries") or "",
        "extra_prompt": data.get("extra_prompt") or "",
        "is_preset": bool(data.get("is_preset")),
    }


def _topic_snapshot(row: sqlite3.Row | dict[str, Any]) -> dict[str, Any]:
    data = topic_payload(row)
    return {
        "id": data.get("id"),
        "title": data.get("title") or "",
        "category": data.get("category") or "",
        "description": data.get("description") or "",
        "learner_goal": data.get("learner_goal") or "",
        "ai_stance": data.get("ai_stance") or "",
        "difficulty": data.get("difficulty") or "B1",
        "key_phrases": data.get("key_phrases") or [],
        "opening_question": data.get("opening_question") or "",
        "is_preset": bool(data.get("is_preset")),
    }


def _turn_payload(row: sqlite3.Row | dict[str, Any]) -> dict[str, Any]:
    data = dict(row)
    return {
        "id": data.get("id"),
        "seq": int(data.get("seq") or 0),
        "role": data.get("role") or "",
        "content": data.get("content") or "",
        "raw_content": data.get("raw_content") or data.get("content") or "",
        "duration_ms": int(data.get("duration_ms") or 0),
        "created_at": data.get("created_at") or "",
    }


def _session_row(connection: sqlite3.Connection, session_id: int) -> sqlite3.Row:
    row = connection.execute("SELECT * FROM tutor_sessions WHERE id = ?", (session_id,)).fetchone()
    if row is None:
        raise LookupError("对话不存在")
    return row


def _load_json(value: Any, fallback: Any) -> Any:
    if value is None or value == "":
        return fallback
    if isinstance(value, (dict, list)):
        return value
    try:
        return json.loads(value)
    except (TypeError, ValueError):
        return fallback


def _row_mode(row: sqlite3.Row | dict[str, Any]) -> str:
    keys = row.keys() if hasattr(row, "keys") else row
    value = str(row["mode"] or "scene") if "mode" in keys else "scene"
    return "free" if value == "free" else "scene"


def get_session(connection: sqlite3.Connection, session_id: int) -> dict[str, Any]:
    row = _session_row(connection, session_id)
    turns = connection.execute(
        "SELECT * FROM tutor_turns WHERE session_id = ? ORDER BY seq, id", (session_id,)
    ).fetchall()
    report = _load_json(row["report"], None)
    return {
        "id": int(row["id"]),
        "mode": _row_mode(row),
        "role": _load_json(row["role_snapshot"], {}),
        "topic": _load_json(row["topic_snapshot"], {}),
        "difficulty": row["difficulty"],
        "correction_mode": row["correction_mode"],
        "target_minutes": int(row["target_minutes"] or 10),
        "status": row["status"],
        "report": report if isinstance(report, dict) else None,
        "stats": _load_json(row["stats"], {}),
        "turns": [_turn_payload(turn) for turn in turns],
        "started_at": row["started_at"],
        "ended_at": row["ended_at"],
        "created_at": row["created_at"],
        "updated_at": row["updated_at"],
    }


def list_sessions(connection: sqlite3.Connection, limit: int = 50) -> list[dict[str, Any]]:
    rows = connection.execute(
        """
        SELECT s.*,
               (SELECT COUNT(*) FROM tutor_turns t WHERE t.session_id = s.id) AS turn_count
        FROM tutor_sessions s
        ORDER BY s.updated_at DESC, s.id DESC
        LIMIT ?
        """,
        (max(1, min(100, limit)),),
    ).fetchall()
    result: list[dict[str, Any]] = []
    for row in rows:
        role = _load_json(row["role_snapshot"], {})
        topic = _load_json(row["topic_snapshot"], {})
        report = _load_json(row["report"], None)
        stats = _load_json(row["stats"], {})
        result.append(
            {
                "id": int(row["id"]),
                "mode": _row_mode(row),
                "role_name": role.get("name") or "",
                "role_identity": role.get("identity") or "",
                "topic_title": topic.get("title") or "",
                "category": topic.get("category") or "",
                "difficulty": row["difficulty"],
                "status": row["status"],
                "turn_count": int(row["turn_count"] or 0),
                "summary": (report or {}).get("summary", "") if isinstance(report, dict) else "",
                "stats": stats if isinstance(stats, dict) else {},
                "started_at": row["started_at"],
                "ended_at": row["ended_at"],
                "updated_at": row["updated_at"],
            }
        )
    return result


def create_session(
    connection: sqlite3.Connection,
    *,
    role_id: int,
    topic_id: int | None = None,
    mode: str = "scene",
    difficulty: str | None = None,
    correction_mode: str = "immersion",
    target_minutes: int = 10,
) -> dict[str, Any]:
    role_row = _role_row(connection, int(role_id))
    chosen_mode = "free" if str(mode or "scene").strip().lower() == "free" else "scene"
    if str(mode or "scene").strip().lower() not in {"scene", "free"}:
        raise ValueError("无效的对话模式")
    if chosen_mode == "free":
        topic_snap: dict[str, Any] = {}
    else:
        if topic_id is None:
            raise ValueError("请选择主题")
        topic_row = _topic_row(connection, int(topic_id))
        topic_snap = _topic_snapshot(topic_row)
    role_snap = _role_snapshot(role_row)
    chosen_difficulty = str(difficulty or topic_snap.get("difficulty") or "B1")
    if chosen_difficulty not in TUTOR_DIFFICULTIES:
        chosen_difficulty = "B1"
    if correction_mode not in TUTOR_CORRECTION_MODES:
        correction_mode = "immersion"
    try:
        minutes = int(target_minutes)
    except (TypeError, ValueError):
        minutes = 10
    if minutes not in TUTOR_TARGET_MINUTES:
        minutes = 10
    cursor = connection.execute(
        """
        INSERT INTO tutor_sessions
            (role_snapshot, topic_snapshot, mode, difficulty, correction_mode, target_minutes, status)
        VALUES (?, ?, ?, ?, ?, ?, 'active')
        """,
        (
            json.dumps(role_snap, ensure_ascii=False),
            json.dumps(topic_snap, ensure_ascii=False),
            chosen_mode,
            chosen_difficulty,
            correction_mode,
            minutes,
        ),
    )
    connection.commit()
    return get_session(connection, int(cursor.lastrowid))


def repeat_session(connection: sqlite3.Connection, session_id: int) -> dict[str, Any]:
    row = _session_row(connection, session_id)
    cursor = connection.execute(
        """
        INSERT INTO tutor_sessions
            (role_snapshot, topic_snapshot, mode, difficulty, correction_mode, target_minutes, status)
        VALUES (?, ?, ?, ?, ?, ?, 'active')
        """,
        (
            row["role_snapshot"],
            row["topic_snapshot"],
            _row_mode(row),
            row["difficulty"],
            row["correction_mode"] if row["correction_mode"] in TUTOR_CORRECTION_MODES else "immersion",
            int(row["target_minutes"] or 10),
        ),
    )
    connection.commit()
    return get_session(connection, int(cursor.lastrowid))


def delete_session(connection: sqlite3.Connection, session_id: int) -> None:
    _session_row(connection, session_id)
    connection.execute("DELETE FROM tutor_sessions WHERE id = ?", (session_id,))
    connection.commit()


def append_turn(
    connection: sqlite3.Connection,
    session_id: int,
    role: str,
    content: str,
    *,
    raw_content: str = "",
    duration_ms: int = 0,
) -> dict[str, Any]:
    if role not in {"user", "assistant"}:
        raise ValueError("无效的对话角色")
    _session_row(connection, session_id)
    row = connection.execute(
        "SELECT COALESCE(MAX(seq), 0) AS max_seq FROM tutor_turns WHERE session_id = ?",
        (session_id,),
    ).fetchone()
    seq = int(row["max_seq"] or 0) + 1
    cursor = connection.execute(
        """
        INSERT INTO tutor_turns (session_id, seq, role, content, raw_content, duration_ms)
        VALUES (?, ?, ?, ?, ?, ?)
        """,
        (session_id, seq, role, content, raw_content or content, max(0, int(duration_ms or 0))),
    )
    connection.execute(
        "UPDATE tutor_sessions SET updated_at = CURRENT_TIMESTAMP WHERE id = ?",
        (session_id,),
    )
    connection.commit()
    turn = connection.execute("SELECT * FROM tutor_turns WHERE id = ?", (int(cursor.lastrowid),)).fetchone()
    return _turn_payload(turn)


def finish_session(connection: sqlite3.Connection, session_id: int) -> dict[str, Any]:
    row = _session_row(connection, session_id)
    if row["status"] == "completed" and row["report"]:
        return get_session(connection, session_id)
    session = get_session(connection, session_id)
    turns = session["turns"]
    stats = compute_stats(turns)
    report: dict[str, Any]
    try:
        content = chat_completion(
            connection,
            build_report_messages(session, turns, stats),
            response_format={"type": "json_object"},
            max_tokens=1600,
            provider_session=f"ses_tutor_{session_id}",
        )
        parsed = parse_json_response(content)
        report = normalize_report(parsed, session["topic"], source="ai")
        if not report["summary"]:
            report = local_report(session, turns, stats)
    except Exception:  # noqa: BLE001 - a review must still be produced when the model is down
        report = local_report(session, turns, stats)
    connection.execute(
        """
        UPDATE tutor_sessions
        SET report = ?, stats = ?, status = 'completed', ended_at = CURRENT_TIMESTAMP,
            updated_at = CURRENT_TIMESTAMP
        WHERE id = ?
        """,
        (json.dumps(report, ensure_ascii=False), json.dumps(stats, ensure_ascii=False), session_id),
    )
    connection.commit()
    return get_session(connection, session_id)


def hint_for_session(connection: sqlite3.Connection, session_id: int) -> dict[str, Any]:
    session = get_session(connection, session_id)
    topic = session["topic"]
    role = session["role"]
    turns = session["turns"][-10:]
    fallback_phrase = next(
        (str(item) for item in (topic.get("key_phrases") or []) if str(item).strip()),
        "Could you say that again, please?",
    )
    transcript = "\n".join(
        f"{'Learner' if turn['role'] == 'user' else role.get('name', 'Tutor')}: {turn['content']}"
        for turn in turns
        if str(turn.get("content") or "").strip()
    ) or "(No dialogue yet.)"
    is_free_talk = str(session.get("mode") or "scene") == "free"
    system_prompt = (
        "You help a Chinese learner during an English speaking role-play. "
        "Suggest ONE natural English sentence the learner could say next, fitting the role"
        + (" and the conversation so far. " if is_free_talk else " and topic. ")
        + "Keep it simple and speakable (no more than 25 words), with no emotion tags or markdown. "
        "Return ONLY JSON: {\"hint\": \"English sentence\", \"translation\": \"简短中文意思\"}."
    )
    user_prompt = json.dumps(
        {
            "role": {"name": role.get("name"), "identity": role.get("identity")},
            "topic": {
                "title": topic.get("title"),
                "description": topic.get("description"),
                "learner_goal": topic.get("learner_goal"),
                "key_phrases": topic.get("key_phrases") or [],
            },
            "recent_transcript": transcript,
        },
        ensure_ascii=False,
    )
    try:
        content = chat_completion(
            connection,
            [{"role": "system", "content": system_prompt}, {"role": "user", "content": user_prompt}],
            response_format={"type": "json_object"},
            max_tokens=260,
            provider_session=f"ses_tutor_{session_id}",
        )
        parsed = parse_json_response(content)
        hint = str(parsed.get("hint") or "").strip()[:240] if isinstance(parsed, dict) else ""
        translation = str(parsed.get("translation") or "").strip()[:240] if isinstance(parsed, dict) else ""
        if hint:
            return {"hint": hint, "translation": translation, "source": "ai"}
    except Exception:  # noqa: BLE001 - hints are best-effort; fall back to a topic phrase
        pass
    return {
        "hint": fallback_phrase,
        "translation": "可以用这个句型开头，再补上你自己的内容。",
        "source": "template",
    }


def tutor_status(connection: sqlite3.Connection) -> dict[str, Any]:
    from .ai_client import get_ai_profile
    from .volc_speech import speech_available, speech_key_source

    try:
        profile = get_ai_profile(connection)
        ai_available = bool(profile.get("enabled") and profile.get("base_url") and profile.get("default_model"))
        ai_model = str(profile.get("default_model") or "")
    except (LookupError, ValueError):
        ai_available = False
        ai_model = ""
    return {
        "speech_available": speech_available(),
        "speech_source": speech_key_source(),
        "ai_available": ai_available,
        "ai_model": ai_model,
    }


def bootstrap(connection: sqlite3.Connection) -> dict[str, Any]:
    ensure_tutor_presets(connection)
    return {
        "roles": list_roles(connection),
        "topics": list_topics(connection),
        "scenes": preset_scenes(connection),
        "sessions": list_sessions(connection),
        "voices": TUTOR_VOICES,
        "difficulties": list(TUTOR_DIFFICULTIES),
        "categories": list(TUTOR_CATEGORIES),
        "correction_modes": [
            {"value": "immersion", "label": "沉浸式", "description": "AI 自然复述，不打断；结束后集中复盘"},
            {"value": "instant", "label": "即时轻提示", "description": "AI 会在回复里用一句简短的话纠正关键错误，再继续对话"},
            {"value": "off", "label": "关闭", "description": "只陪练，不纠错"},
        ],
        "target_minutes": list(TUTOR_TARGET_MINUTES),
        "status": tutor_status(connection),
    }
