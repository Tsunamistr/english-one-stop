"""Read-only diff generation for updating an existing paper from a paper pack."""
from __future__ import annotations

import json
import sqlite3
from typing import Any

from ..database import get_active_profile_id
from .pack_common import canonical_json


def _find_paper(connection: sqlite3.Connection, year: int, subject: str, title: str = "") -> list[sqlite3.Row]:
    profile_id = get_active_profile_id(connection)
    params: list[Any] = [profile_id, year, subject]
    sql = "SELECT id, year, subject, title, profile_id FROM papers WHERE deleted_at IS NULL AND profile_id = ? AND year = ? AND subject = ?"
    if title:
        sql += " AND title = ?"
        params.append(title)
    sql += " ORDER BY id"
    rows = connection.execute(sql, params).fetchall()
    if not rows:
        # Older data may have a different active profile id; allow matching a single paper by metadata.
        params = [year, subject]
        sql = "SELECT id, year, subject, title, profile_id FROM papers WHERE deleted_at IS NULL AND year = ? AND subject = ?"
        if title:
            sql += " AND title = ?"
            params.append(title)
        sql += " ORDER BY id LIMIT 5"
        rows = connection.execute(sql, params).fetchall()
    return rows


def _canonical_json(value: Any) -> str:
    try:
        return canonical_json(value)
    except Exception:
        return str(value)


def _shared_subset_equal(existing: dict[str, Any], incoming: dict[str, Any]) -> bool:
    return all(_canonical_json(existing.get(key)) == _canonical_json(value) for key, value in incoming.items())


def _question_change_fields(
    existing_row: Any,
    existing_options: list[Any],
    incoming: dict[str, Any],
) -> list[str]:
    fields: list[str] = []
    if str(existing_row["stem"] or "") != str(incoming.get("stem") or ""):
        fields.append("stem")
    if str(existing_row["answer"] or "").upper() != str(incoming.get("answer") or "").upper():
        fields.append("answer")
    try:
        if abs(float(existing_row["score"] or 0) - float(incoming.get("score") or 0)) > 1e-9:
            fields.append("score")
    except (TypeError, ValueError):
        if existing_row["score"] != incoming.get("score"):
            fields.append("score")
    existing_pairs = [(str(row["stable_key"]), str(row["content"] or "")) for row in existing_options]
    incoming_pairs = [(str(option["key"]), str(option["content"] or "")) for option in incoming.get("options") or []]
    if existing_pairs != incoming_pairs:
        fields.append("options")
    try:
        existing_meta = json.loads(existing_row["metadata"] or "{}")
    except Exception:
        existing_meta = {}
    if _canonical_json(existing_meta) != _canonical_json(incoming.get("metadata") or {}):
        fields.append("metadata")
    return fields


def _build_update_diff(
    connection: sqlite3.Connection,
    target: dict[str, Any],
    paper_info: dict[str, Any],
    objective_sections: list[dict[str, Any]],
    subjective_normalized: list[dict[str, Any]],
) -> dict[str, Any]:
    paper_id = int(target["id"])
    existing_paper = connection.execute(
        "SELECT id, year, subject, title, profile_id FROM papers WHERE id = ?", (paper_id,)
    ).fetchone()
    paper_changes: list[str] = []
    if existing_paper is not None:
        for field, incoming in (
            ("year", target.get("year")),
            ("subject", target.get("subject")),
            ("title", target.get("title")),
        ):
            if incoming not in (None, "") and str(existing_paper[field]) != str(incoming):
                paper_changes.append(field)

    existing_units = connection.execute(
        "SELECT id, unit_type, subtype, title, sequence, passage, shared_data FROM units WHERE paper_id = ? ORDER BY sequence, id",
        (paper_id,),
    ).fetchall()
    existing_by_sequence = {int(row["sequence"]): row for row in existing_units}
    incoming_by_sequence = {int(unit["sequence"]): unit for unit in objective_sections}

    unit_diffs: list[dict[str, Any]] = []
    summary = {
        "units_added": 0, "units_updated": 0, "units_unchanged": 0, "units_removed": 0,
        "questions_added": 0, "questions_updated": 0, "questions_unchanged": 0, "questions_removed": 0,
    }

    def existing_questions(unit_id: int) -> dict[int, Any]:
        rows = connection.execute(
            "SELECT id, number, stem, answer, score, metadata FROM questions WHERE unit_id = ? ORDER BY number",
            (unit_id,),
        ).fetchall()
        return {int(row["number"]): row for row in rows}

    def options_for(question_id: int) -> list[Any]:
        return connection.execute(
            "SELECT stable_key, content FROM options WHERE question_id = ? ORDER BY sequence, id",
            (question_id,),
        ).fetchall()

    for sequence in sorted(set(existing_by_sequence) | set(incoming_by_sequence)):
        unit = incoming_by_sequence.get(sequence)
        old_unit = existing_by_sequence.get(sequence)
        if unit is None and old_unit is not None:
            old_questions = existing_questions(int(old_unit["id"]))
            removed = len(old_questions)
            summary["units_removed"] += 1
            summary["questions_removed"] += removed
            unit_diffs.append({
                "sequence": sequence,
                "title": old_unit["title"],
                "existing_title": old_unit["title"],
                "change": "removed",
                "fields": [],
                "questions": {"added": 0, "updated": 0, "unchanged": 0, "removed": removed},
            })
            continue
        if unit is not None and old_unit is None:
            q_total = len(unit["questions"])
            summary["units_added"] += 1
            summary["questions_added"] += q_total
            unit_diffs.append({
                "sequence": sequence,
                "title": unit["title"],
                "existing_title": "",
                "change": "added",
                "fields": ["unit", "questions"],
                "questions": {"added": q_total, "updated": 0, "unchanged": 0, "removed": 0},
            })
            continue

        assert unit is not None and old_unit is not None
        fields: list[str] = []
        if str(old_unit["unit_type"] or "") != str(unit["unit_type"] or ""):
            fields.append("type")
        if str(old_unit["subtype"] or "") != str(unit.get("subtype") or ""):
            fields.append("subtype")
        if str(old_unit["title"] or "") != str(unit["title"] or ""):
            fields.append("title")
        if str(old_unit["passage"] or "") != str(unit.get("passage") or ""):
            fields.append("passage")
        try:
            old_shared = json.loads(old_unit["shared_data"] or "{}")
        except Exception:
            old_shared = {}
        if not isinstance(old_shared, dict) or not _shared_subset_equal(old_shared, unit.get("shared_data") or {}):
            fields.append("shared_data")
        old_questions = existing_questions(int(old_unit["id"]))
        incoming_questions = {int(question["number"]): question for question in unit["questions"]}
        added = updated = unchanged = 0
        for number, incoming_question in incoming_questions.items():
            old_question = old_questions.get(number)
            if old_question is None:
                added += 1
                continue
            changed_fields = _question_change_fields(
                old_question,
                options_for(int(old_question["id"])),
                incoming_question,
            )
            if changed_fields:
                updated += 1
            else:
                unchanged += 1
        removed = sum(1 for number in old_questions if number not in incoming_questions)
        question_changes = {"added": added, "updated": updated, "unchanged": unchanged, "removed": removed}
        summary["questions_added"] += added
        summary["questions_updated"] += updated
        summary["questions_unchanged"] += unchanged
        summary["questions_removed"] += removed
        if added or updated or removed:
            fields.append("questions")
        changed = bool(fields)
        if changed:
            summary["units_updated"] += 1
        else:
            summary["units_unchanged"] += 1
        unit_diffs.append({
            "sequence": sequence,
            "title": unit["title"],
            "existing_title": old_unit["title"],
            "change": "updated" if changed else "unchanged",
            "fields": fields,
            "questions": question_changes,
        })

    existing_subjective = connection.execute(
        """
        SELECT id, external_id, kind, title, prompt, requirements, reference_answer,
               rubric, max_score, min_words, max_words, image_note
        FROM subjective_questions WHERE paper_id = ?
        """,
        (paper_id,),
    ).fetchall()
    existing_ext = {str(row["external_id"]): row for row in existing_subjective if row["external_id"]}
    existing_title = {(str(row["kind"]), str(row["title"])): row for row in existing_subjective}
    matched_ids: set[int] = set()
    subjective_new = subjective_updated = subjective_unchanged = 0
    for item in subjective_normalized:
        existing_row = None
        if item.get("external_id"):
            existing_row = existing_ext.get(str(item["external_id"]))
        if existing_row is None:
            existing_row = existing_title.get((str(item["kind"]), str(item["title"])))
        if existing_row is None:
            subjective_new += 1
            continue
        matched_ids.add(int(existing_row["id"]))
        changed = False
        for field in ("prompt", "requirements", "reference_answer", "rubric", "image_note"):
            if str(existing_row[field] or "") != str(item.get(field) or ""):
                changed = True
                break
        if not changed:
            try:
                if abs(float(existing_row["max_score"] or 0) - float(item.get("max_score") or 0)) > 1e-9:
                    changed = True
            except (TypeError, ValueError):
                changed = True
        if not changed:
            for field in ("min_words", "max_words"):
                old_value = existing_row[field]
                new_value = item.get(field)
                if (old_value is None) != (new_value is None) or (old_value is not None and int(old_value) != int(new_value)):
                    changed = True
                    break
        if changed:
            subjective_updated += 1
        else:
            subjective_unchanged += 1
    subjective_kept = sum(1 for row in existing_subjective if int(row["id"]) not in matched_ids)

    has_changes = (
        bool(paper_changes)
        or summary["units_added"] > 0
        or summary["units_removed"] > 0
        or summary["questions_added"] > 0
        or summary["questions_updated"] > 0
        or summary["questions_removed"] > 0
        or any(unit["change"] == "updated" for unit in unit_diffs)
        or subjective_new > 0
        or subjective_updated > 0
    )
    return {
        "paper": {
            "id": paper_id,
            "year": target.get("year"),
            "subject": target.get("subject"),
            "title": target.get("title"),
        },
        "paper_changes": paper_changes,
        "units": unit_diffs,
        "subjective": {
            "new": subjective_new,
            "updated": subjective_updated,
            "unchanged": subjective_unchanged,
            "kept_existing": subjective_kept,
        },
        "summary": {
            **summary,
            "subjective_new": subjective_new,
            "subjective_updated": subjective_updated,
            "subjective_unchanged": subjective_unchanged,
            "subjective_kept": subjective_kept,
        },
        "has_changes": has_changes,
    }
