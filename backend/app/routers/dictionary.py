from __future__ import annotations

import sqlite3

from fastapi import APIRouter, Depends, Query

from ..api_errors import ApiError
from ..database import get_db
from ..services import dictionary
from ..services.vocabulary import normalize_term

router = APIRouter(prefix="/dictionary", tags=["dictionary"])


def _existing_entry(connection: sqlite3.Connection, terms: list[str]) -> dict | None:
    for term in terms:
        key = normalize_term(term)
        if not key:
            continue
        row = connection.execute(
            """
            SELECT id, term, study_status, translation_status, next_review_at, phonetic, common_meaning
            FROM vocabulary_entries
            WHERE lower(replace(trim(term), '’', char(39))) = ?
            ORDER BY id LIMIT 1
            """,
            (key,),
        ).fetchone()
        if row is not None:
            payload = dict(row)
            payload["is_due"] = bool(
                payload.get("translation_status") == "ready"
                and payload.get("study_status") != "mastered"
                and not payload.get("next_review_at")
            )
            return payload
    return None


@router.get("/lookup")
def lookup_word(
    q: str = Query("", max_length=80),
    connection: sqlite3.Connection = Depends(get_db),
) -> dict:
    try:
        result = dictionary.lookup(q)
    except dictionary.DictionaryUnavailable as error:
        raise ApiError(
            "dictionary_unavailable",
            "The offline dictionary file is missing from this installation.",
            "当前安装缺少离线词典文件。",
            status_code=503,
        ) from error
    entry = result.get("entry") if result.get("found") else None
    candidates = []
    if entry:
        candidates.extend([str(q), str(entry.get("word") or ""), str(entry.get("lemma") or "")])
    elif str(q or "").strip():
        candidates.append(str(q))
    result["existing"] = _existing_entry(connection, candidates) if candidates else None
    return result
