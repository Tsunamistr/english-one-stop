"""Word study (背单词) sessions and dictionary-backed vocabulary entries.

Unknown words from word study and words marked unknown during practice both
land in the same vocabulary review queue (vocabulary_entries + FSRS schedule).
"""
from __future__ import annotations

import sqlite3
from datetime import datetime
from typing import Any

from . import dictionary
from .vocabulary import (
    _serialize_entry,
    normalize_term,
    review_entry,
    validate_term,
    vocabulary_key,
)

SOURCE_KINDS = {"unknown", "passage", "option", "question", "fragment", "word_study", "dictionary"}
STUDY_RESULTS = {"known", "fuzzy", "unknown"}


def _progress_known(connection: sqlite3.Connection) -> dict[str, str]:
    return {
        row["term_key"]: row["result"]
        for row in connection.execute("SELECT term_key, result FROM vocabulary_study_progress")
    }


def _vocabulary_terms(connection: sqlite3.Connection) -> set[str]:
    return {
        normalize_term(row["term"])
        for row in connection.execute("SELECT term FROM vocabulary_entries")
    }


def _due_count(connection: sqlite3.Connection) -> int:
    row = connection.execute(
        """
        SELECT COUNT(*) AS count FROM vocabulary_entries
        WHERE translation_status = 'ready' AND study_status != 'mastered'
          AND (next_review_at IS NULL OR datetime(next_review_at) <= datetime('now','localtime'))
        """
    ).fetchone()
    return int(row["count"] or 0)


def _today_values(connection: sqlite3.Connection, today: str) -> tuple[set[str], set[str]]:
    known: set[str] = set()
    added: set[str] = set()
    for row in connection.execute(
        "SELECT term_key, result FROM vocabulary_study_progress WHERE substr(updated_at, 1, 10) = ?",
        (today,),
    ):
        if row["result"] == "known":
            known.add(row["term_key"])
        elif row["result"] == "added":
            added.add(row["term_key"])
    return known, added


def _books_payload(connection: sqlite3.Connection, only: str | None = None) -> list[dict[str, Any]]:
    words_by_book = {
        book["key"]: dictionary.book_words(book["key"])
        for book in dictionary.wordbooks()
        if only is None or book["key"] == only
    }
    known_progress = _progress_known(connection)
    known_terms = {key for key, value in known_progress.items() if value == "known"}
    vocabulary_terms = _vocabulary_terms(connection)
    today = datetime.now().date().isoformat()
    today_known, today_added = _today_values(connection, today)
    result: list[dict[str, Any]] = []
    for book in dictionary.wordbooks():
        key = book["key"]
        if only is not None and key != only:
            continue
        words = words_by_book.get(key, [])
        keys = {normalize_term(word) for word in words}
        done_known = len(keys & known_terms)
        done_added = len(keys & vocabulary_terms)
        finished = keys & (known_terms | vocabulary_terms)
        result.append({
            **book,
            "known": done_known,
            "added": done_added,
            "remaining": max(0, len(keys) - len(finished)),
            "today_known": len(keys & today_known),
            "today_added": len(keys & today_added),
        })
    return result


def study_overview(connection: sqlite3.Connection) -> dict[str, Any]:
    books = _books_payload(connection)
    today = datetime.now().date().isoformat()
    known_today, added_today = _today_values(connection, today)
    return {
        "books": books,
        "review_due": _due_count(connection),
        "today": {"known": len(known_today), "added": len(added_today)},
        "total_words": sum(book["total"] for book in books),
    }


def _valid_book(book: str) -> str:
    key = str(book or "").strip().lower()
    if not dictionary.valid_wordbook(key):
        raise ValueError("未知的词书")
    return key


def study_session(connection: sqlite3.Connection, book: str, limit: int = 20) -> dict[str, Any]:
    book_key = _valid_book(book)
    size = max(1, min(50, int(limit or 20)))
    known_terms = {
        key for key, value in _progress_known(connection).items() if value == "known"
    }
    vocabulary_terms = _vocabulary_terms(connection)
    excluded = known_terms | vocabulary_terms
    remaining_words = [
        word for word in dictionary.book_words(book_key)
        if normalize_term(word) not in excluded
    ]
    items: list[dict[str, Any]] = []
    for word in remaining_words[:size]:
        result = dictionary.lookup(word)
        if not result.get("found"):
            continue
        entry = dict(result["entry"])
        entry["book"] = book_key
        items.append(entry)
    meta = dictionary.WORDBOOKS[book_key]
    return {
        "book": book_key,
        "label_en": meta["en"],
        "label_zh": meta["zh"],
        "items": items,
        "remaining": max(0, len(remaining_words) - len(items)),
        "total_remaining": len(remaining_words),
    }


def _dictionary_fields(term: str) -> tuple[dict[str, Any], dict[str, Any]] | None:
    result = dictionary.lookup(term)
    if not result.get("found") or not result.get("entry"):
        return None
    entry = result["entry"]
    headword = str(entry.get("word") or "")
    selected = str(term or "").strip()
    if result.get("match") == "exact":
        lemma = str(entry.get("lemma") or "")
    else:
        lemma = headword if headword and headword.lower() != selected.lower() else ""
    fields = {
        "phonetic": str(entry.get("phonetic") or ""),
        "common_meaning": str(entry.get("summary") or "")[:500],
        "part_of_speech": str(entry.get("pos_summary") or "")[:80],
        "lemma": lemma[:80],
    }
    return fields, entry


def create_from_dictionary(
    connection: sqlite3.Connection,
    term: str,
    data: dict[str, Any] | None = None,
) -> dict[str, Any] | None:
    """Add (or touch) a vocabulary entry with meanings straight from the offline
    dictionary. Returns None when the word is not covered by the dictionary."""
    data = data or {}
    raw_term = validate_term(str(term))
    lookup = _dictionary_fields(raw_term)
    if lookup is None:
        return None
    fields, dictionary_entry = lookup
    normalized = vocabulary_key(raw_term)
    source_kind = data.get("source_kind") if data.get("source_kind") in SOURCE_KINDS else "dictionary"
    row = connection.execute(
        """
        SELECT id, translation_status, user_edited, encounter_count
        FROM vocabulary_entries
        WHERE lower(replace(trim(term), '’', char(39))) = ?
        ORDER BY id LIMIT 1
        """,
        (normalized,),
    ).fetchone()
    is_new = row is None
    if is_new:
        cursor = connection.execute(
            """
            INSERT INTO vocabulary_entries
                (term, normalized_term, lemma, phonetic, part_of_speech, common_meaning, translation_status)
            VALUES (?, ?, ?, ?, ?, ?, 'ready')
            """,
            (
                raw_term,
                "surface:v1:" + normalized,
                fields["lemma"],
                fields["phonetic"],
                fields["part_of_speech"],
                fields["common_meaning"],
            ),
        )
        entry_id = int(cursor.lastrowid)
        translation_status = "ready"
    else:
        entry_id = int(row["id"])
        translation_status = (
            "ready"
            if row["translation_status"] in {"pending", "failed", "queued", "translating"} and not row["user_edited"]
            else row["translation_status"]
        )
        connection.execute(
            """
            UPDATE vocabulary_entries
            SET encounter_count = encounter_count + 1,
                study_status = 'learning',
                translation_status = ?,
                translation_error = '',
                phonetic = CASE WHEN COALESCE(trim(phonetic), '') = '' THEN ? ELSE phonetic END,
                common_meaning = CASE WHEN COALESCE(trim(common_meaning), '') = '' THEN ? ELSE common_meaning END,
                part_of_speech = CASE WHEN COALESCE(trim(part_of_speech), '') = '' THEN ? ELSE part_of_speech END,
                lemma = CASE WHEN COALESCE(trim(lemma), '') = '' THEN ? ELSE lemma END,
                last_seen_at = CURRENT_TIMESTAMP,
                updated_at = CURRENT_TIMESTAMP
            WHERE id = ?
            """,
            (
                translation_status,
                fields["phonetic"],
                fields["common_meaning"],
                fields["part_of_speech"],
                fields["lemma"],
                entry_id,
            ),
        )
    connection.execute(
        """
        INSERT INTO vocabulary_occurrences
            (entry_id, surface_form, context_sentence, context_before,
             context_after, unit_id, question_id, year, unit_title, unit_type, source_kind, selection_start)
        VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
        """,
        (
            entry_id,
            raw_term,
            str(data.get("context_sentence") or "")[:1500],
            str(data.get("context_before") or "")[:1000],
            str(data.get("context_after") or "")[:1000],
            data.get("unit_id"),
            data.get("question_id"),
            data.get("year"),
            str(data.get("unit_title") or ""),
            str(data.get("unit_type") or ""),
            source_kind,
            int(data.get("selection_start", -1)),
        ),
    )
    connection.commit()
    entry = _serialize_entry(connection, entry_id)
    return {
        "entry_id": entry_id,
        "is_new": is_new,
        "encounter_count": entry["encounter_count"],
        "is_frequent": entry["is_frequent"],
        "translation_status": entry["translation_status"],
        "phonetic": entry["phonetic"],
        "common_meaning": entry["common_meaning"],
        "part_of_speech": entry["part_of_speech"],
        "next_review_at": entry.get("next_review_at"),
        "study_status": entry.get("study_status"),
        "dictionary": dictionary_entry,
    }


def add_from_dictionary(connection: sqlite3.Connection, data: dict[str, Any]) -> dict[str, Any]:
    result = create_from_dictionary(connection, str(data.get("term") or ""), data)
    if result is None:
        raise LookupError("离线词典未收录该词")
    return result


def _record_progress(connection: sqlite3.Connection, term_key: str, result: str, book: str) -> None:
    connection.execute(
        """
        INSERT INTO vocabulary_study_progress (term_key, result, wordbook, updated_at)
        VALUES (?, ?, ?, ?)
        ON CONFLICT(term_key) DO UPDATE SET
            result = excluded.result,
            wordbook = excluded.wordbook,
            updated_at = excluded.updated_at
        """,
        (term_key, result, book, datetime.now().isoformat(timespec="seconds")),
    )
    connection.commit()


def record_study_result(
    connection: sqlite3.Connection, word: str, book: str, result: str
) -> dict[str, Any]:
    book_key = _valid_book(book)
    if result not in STUDY_RESULTS:
        raise ValueError("无效的背单词结果")
    lookup = dictionary.lookup(word)
    if not lookup.get("found") or not lookup.get("entry"):
        raise LookupError("离线词典未收录该词")
    entry_data = lookup["entry"]
    canonical = str(entry_data.get("word") or word).strip()
    term_key = normalize_term(canonical)
    if result == "known":
        _record_progress(connection, term_key, "known", book_key)
        return {
            "result": "known",
            "word": canonical,
            "added": False,
            "entry_id": None,
            "entry": None,
            "book": _books_payload(connection, only=book_key)[0],
        }
    created = create_from_dictionary(connection, canonical, {"source_kind": "word_study"})
    if created is None:
        raise LookupError("离线词典未收录该词")
    entry_id = int(created["entry_id"])
    rating = "hard" if result == "fuzzy" else "again"
    rated = review_entry(connection, entry_id, rating, mode="scheduled", response_projection="full")
    _record_progress(connection, term_key, "added", book_key)
    # Progress writes after review_entry must not reschedule; commit inside _record_progress.
    book_stats = _books_payload(connection, only=book_key)[0]
    return {
        "result": result,
        "word": canonical,
        "added": True,
        "is_new": bool(created["is_new"]),
        "entry_id": entry_id,
        "entry": {
            "id": rated["id"],
            "term": rated["term"],
            "phonetic": rated.get("phonetic", ""),
            "common_meaning": rated.get("common_meaning", ""),
            "part_of_speech": rated.get("part_of_speech", ""),
            "study_status": rated.get("study_status"),
            "translation_status": rated.get("translation_status"),
            "next_review_at": rated.get("next_review_at"),
            "review_preview": rated.get("review_preview") or {},
        },
        "book": book_stats,
    }
