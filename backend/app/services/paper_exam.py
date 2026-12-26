"""Thin orchestration between objective paper sessions and subjective items.

The objective practice tables/services remain the source of truth for objective
questions, timing and wrong-book statistics. Subjective items are merged only
for paper mode and are stored in the standalone subjective tables.
"""
from __future__ import annotations

import sqlite3
from typing import Any

from . import subjective
from .practice import get_session, submit_session


class PaperExamIncompleteError(ValueError):
    def __init__(self, detail: dict[str, Any]):
        self.detail = detail
        super().__init__(detail.get("message") or "还有题目未作答")


def _session_row(connection: sqlite3.Connection, session_id: int) -> sqlite3.Row:
    row = connection.execute("SELECT * FROM practice_sessions WHERE id = ?", (session_id,)).fetchone()
    if row is None:
        raise LookupError("练习记录不存在")
    return row


def _paper_questions(connection: sqlite3.Connection, paper_id: Any) -> list[sqlite3.Row]:
    if paper_id is None:
        return []
    return connection.execute(
        """
        SELECT q.*, p.title AS paper_title
        FROM subjective_questions q
        JOIN papers p ON p.id = q.paper_id
        WHERE q.paper_id = ?
        ORDER BY q.sequence, q.id
        """,
        (int(paper_id),),
    ).fetchall()


def _exam_question_payload(row: sqlite3.Row) -> dict[str, Any]:
    payload = subjective.serialize_question(row, detail=True)
    # Reference answers and rubrics must never leak into the active exam.
    payload.pop("reference_answer", None)
    payload.pop("rubric", None)
    return payload


def build_subjective_state(connection: sqlite3.Connection, session_id: int,
                           *, include_assets: bool | None = None) -> dict[str, Any]:
    session = _session_row(connection, session_id)
    include = (session["status"] == "submitted") if include_assets is None else include_assets
    questions = _paper_questions(connection, session["paper_id"]) if session["mode"] == "paper" else []
    attempts = {
        int(row["question_id"]): row
        for row in connection.execute(
            "SELECT * FROM subjective_attempts WHERE practice_session_id = ?", (session_id,)
        ).fetchall()
    }
    items = []
    for question in questions:
        attempt = attempts.get(int(question["id"]))
        items.append({
            "question": _exam_question_payload(question),
            "attempt": subjective.serialize_attempt(attempt, include_answer_assets=include),
        })
    return {
        "session_id": session_id,
        "paper_id": session["paper_id"],
        "count": len(items),
        "items": items,
    }


def get_paper_exam(connection: sqlite3.Connection, session_id: int) -> dict[str, Any]:
    objective_session = get_session(connection, session_id)
    subjective_state = build_subjective_state(connection, session_id, include_assets=False
                                              if objective_session.get("status") == "active" else None)
    return {"session": objective_session, "subjective": subjective_state}


def _require_paper_mode(connection: sqlite3.Connection, session_id: int) -> sqlite3.Row:
    session = _session_row(connection, session_id)
    if session["mode"] != "paper":
        raise ValueError("只有按年份整套试卷练习支持主观题")
    return session


def save_subjective_answer(connection: sqlite3.Connection, session_id: int, question_id: int,
                           answer: str) -> dict[str, Any]:
    _require_paper_mode(connection, session_id)
    attempt = subjective.save_subjective_draft(connection, session_id, question_id, answer)
    attempt.pop("reference_answer", None)
    attempt.pop("rubric", None)
    return {"attempt": attempt}


def submit_subjective_answer(connection: sqlite3.Connection, session_id: int, question_id: int,
                             answer: str | None = None) -> dict[str, Any]:
    _require_paper_mode(connection, session_id)
    attempt = subjective.submit_subjective_item(connection, session_id, question_id, answer)
    # Hide reference answer / rubric until the paper is submitted.
    attempt.pop("reference_answer", None)
    attempt.pop("rubric", None)
    return {"attempt": attempt}


def _objective_missing(connection: sqlite3.Connection, session_id: int) -> dict[str, Any] | None:
    row = connection.execute(
        """
        SELECT pa.question_id, q.number, q.unit_id, u.title AS unit_title
        FROM practice_answers pa
        JOIN questions q ON q.id = pa.question_id
        JOIN units u ON u.id = q.unit_id
        WHERE pa.session_id = ? AND TRIM(pa.user_answer) = ''
        ORDER BY u.sequence, q.sequence
        LIMIT 1
        """,
        (session_id,),
    ).fetchone()
    if row is None:
        return None
    return {
        "source": "objective",
        "unit_id": int(row["unit_id"]),
        "unit_title": row["unit_title"],
        "question_id": int(row["question_id"]),
        "question_number": int(row["number"]),
        "message": f"{row['unit_title']}的第 {row['number']} 题还未作答",
    }


def _subjective_missing(connection: sqlite3.Connection, session_id: int,
                        paper_id: Any) -> dict[str, Any] | None:
    questions = _paper_questions(connection, paper_id)
    attempts = {
        int(row["question_id"]): row
        for row in connection.execute(
            "SELECT * FROM subjective_attempts WHERE practice_session_id = ?", (session_id,)
        ).fetchall()
    }
    for question in questions:
        attempt = attempts.get(int(question["id"]))
        if attempt is None or not (attempt["answer"] or "").strip():
            return {
                "source": "subjective",
                "question_id": int(question["id"]),
                "question_title": question["title"],
                "message": f"主观题「{question['title']}」还未作答",
            }
    return None


def submit_paper_exam(connection: sqlite3.Connection, session_id: int, *,
                      profile_id: int | None = None, model_id: str | None = None) -> dict[str, Any]:
    """Submit objective and subjective parts as one exam.

    The caller schedules ``grade_attempt_ids`` as background tasks. Calling this
    again is safe: objective submit and subjective finalize are both idempotent.
    """
    session = _require_paper_mode(connection, session_id)
    grade_attempt_ids: list[int] = []
    if session["status"] == "active":
        missing_objective = _objective_missing(connection, session_id)
        if missing_objective is not None:
            raise PaperExamIncompleteError(missing_objective)
        missing_subjective = _subjective_missing(connection, session_id, session["paper_id"])
        if missing_subjective is not None:
            raise PaperExamIncompleteError(missing_subjective)
    if session["status"] != "submitted":
        submit_session(connection, session_id)
    finalized = subjective.finalize_subjective_attempts(
        connection, session_id, profile_id=profile_id, model_id=model_id, allow_default=True
    )
    grade_attempt_ids = list(finalized.get("grade_attempt_ids") or [])
    return {"grade_attempt_ids": grade_attempt_ids}
