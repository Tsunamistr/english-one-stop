"""Transactional writers for new and updated objective paper content."""
from __future__ import annotations

import json
import sqlite3
from typing import Any

from ..api_errors import ApiError
from . import subjective
from .paper_package_format import (
    DEFAULT_SCORES,
    DEFAULT_TITLES,
    OBJECTIVE_TYPES,
    SUBJECTIVE_KINDS,
    TYPE_ALIASES,
    _int,
    _kind_from_raw,
    _normalize_objective,
    _normalize_options,
    _normalize_type,
    _number,
    _text,
)


def _publish_new_paper(
    connection: sqlite3.Connection,
    draft: dict[str, Any],
    source_file: str,
    *,
    profile_id: int = 1,
) -> int:
    """Insert a validated whole paper inside the caller's transaction."""
    year = draft.get("year")
    if not year:
        raise ValueError("试卷年份不能为空")
    subject = draft.get("subject", "英语一")
    external_key = str(
        draft.get("paper_key") or f"document:{year}:{subject}:{draft['title']}"
    ).strip()
    paper = connection.execute(
        """
        SELECT id FROM papers
        WHERE profile_id = ? AND deleted_at IS NULL
          AND (external_key = ? OR (external_key IS NULL AND year = ? AND title = ?))
        ORDER BY id LIMIT 1
        """,
        (profile_id, external_key, year, draft["title"]),
    ).fetchone()
    if paper:
        paper_id = int(paper["id"])
        connection.execute(
            """
            UPDATE papers
            SET year = ?, subject = ?, title = ?, source_file = ?,
                status = 'published', external_key = ?,
                exam_type = ?, exam_month = ?, set_number = ?, session_group_key = ?,
                updated_at = CURRENT_TIMESTAMP
            WHERE id = ?
            """,
            (
                year, subject, draft["title"], source_file, external_key,
                draft.get("exam_type", ""), draft.get("exam_month", 0),
                draft.get("set_number", 1), draft.get("session_group_key", ""),
                paper_id,
            ),
        )
    else:
        cursor = connection.execute(
            """
            INSERT INTO papers
                (profile_id, year, subject, title, source_file, status, external_key,
                 exam_type, exam_month, set_number, session_group_key)
            VALUES (?, ?, ?, ?, ?, 'published', ?, ?, ?, ?, ?)
            """,
            (
                profile_id, year, subject, draft["title"], source_file, external_key,
                draft.get("exam_type", ""), draft.get("exam_month", 0),
                draft.get("set_number", 1), draft.get("session_group_key", ""),
            ),
        )
        paper_id = int(cursor.lastrowid)
    connection.execute("DELETE FROM units WHERE paper_id = ?", (paper_id,))
    for unit in draft["units"]:
        unit_cursor = connection.execute(
            """
            INSERT INTO units
                (paper_id, unit_type, subtype, title, sequence, passage, shared_data)
            VALUES (?, ?, ?, ?, ?, ?, ?)
            """,
            (
                paper_id,
                unit["unit_type"],
                unit.get("subtype"),
                unit["title"],
                unit["sequence"],
                unit.get("passage", ""),
                json.dumps(unit.get("shared_data", {}), ensure_ascii=False),
            ),
        )
        unit_id = unit_cursor.lastrowid
        for sequence, question in enumerate(unit["questions"], 1):
            question_cursor = connection.execute(
                """
                INSERT INTO questions
                    (unit_id, number, stem, question_type, answer, score, sequence, metadata)
                VALUES (?, ?, ?, ?, ?, ?, ?, ?)
                """,
                (
                    unit_id,
                    question["number"],
                    question.get("stem", ""),
                    "single_choice",
                    question["answer"],
                    question["score"],
                    sequence,
                    json.dumps(question.get("metadata", {}), ensure_ascii=False),
                ),
            )
            question_id = question_cursor.lastrowid
            for option_sequence, option in enumerate(question.get("options", []), 1):
                connection.execute(
                    """
                    INSERT INTO options
                        (question_id, stable_key, original_label, content, sequence)
                    VALUES (?, ?, ?, ?, ?)
                    """,
                    (
                        question_id,
                        option["key"],
                        option["key"],
                        option["content"],
                        option_sequence,
                    ),
                )
    return paper_id


def _update_existing_paper(
    connection: sqlite3.Connection,
    checked: dict[str, Any],
    paper_info: dict[str, Any],
) -> dict[str, Any]:
    """Update an existing paper in place while preserving unit/question ids."""
    summary = checked["summary"]
    target = summary["paper"]
    paper_id = int(target["id"])
    existing_paper = connection.execute(
        "SELECT * FROM papers WHERE id = ? AND deleted_at IS NULL", (paper_id,)
    ).fetchone()
    if existing_paper is None:
        raise ApiError(
            "paper_package_target_missing",
            "The paper to update no longer exists or was moved to Trash.",
            "要更新的试卷不存在或已移入回收站。",
            status_code=404,
        )
    existing_key = str(existing_paper["external_key"] or "")
    external_key = _text(paper_info.get("external_key"), 120) or existing_key or f"package:{target['year']}:{target['subject']}:{target['title']}"
    if external_key != existing_key:
        duplicate_key = connection.execute(
            "SELECT id, title FROM papers WHERE external_key = ? AND id <> ? AND deleted_at IS NULL LIMIT 1",
            (external_key, paper_id),
        ).fetchone()
        if duplicate_key:
            raise ApiError(
                "paper_package_external_key_conflict",
                f"The paper key {external_key} is already used by “{duplicate_key['title']}”. Change paper.external_key or remove it.",
                f"试卷标识 {external_key} 已被「{duplicate_key['title']}」使用，请更改 paper.external_key 或移除该字段。",
                params={"external_key": external_key, "title": str(duplicate_key["title"])},
            )

    try:
        from . import data_backup
        safety = data_backup.create_local_snapshot(kind="pre-import", include_keys=True)
    except Exception as error:
        raise ApiError(
            "paper_package_safety_snapshot_failed",
            f"Could not create a safety snapshot before updating the paper: {error}",
            f"更新试卷前无法创建安全快照：{error}",
            status_code=500,
        ) from error
    kept_unit_ids: set[int] = set()
    try:
        connection.execute(
            """
            UPDATE papers
            SET year = ?, subject = ?, title = ?, source_file = ?, status = 'published',
                external_key = ?, updated_at = CURRENT_TIMESTAMP
            WHERE id = ?
            """,
            (
                target["year"],
                target["subject"],
                target["title"],
                "paper-package",
                external_key,
                paper_id,
            ),
        )
        existing_units = connection.execute(
            "SELECT id, sequence FROM units WHERE paper_id = ? ORDER BY sequence, id", (paper_id,)
        ).fetchall()
        unit_by_sequence = {int(row["sequence"]): row for row in existing_units}
        for unit in checked["objective_sections"]:
            sequence = int(unit["sequence"])
            shared_data = dict(unit.get("shared_data") or {})
            old_unit = unit_by_sequence.get(sequence)
            if old_unit is not None:
                unit_id = int(old_unit["id"])
                try:
                    old_shared = json.loads(
                        connection.execute(
                            "SELECT shared_data FROM units WHERE id = ?", (unit_id,)
                        ).fetchone()["shared_data"] or "{}"
                    )
                except Exception:
                    old_shared = {}
                if (
                    isinstance(old_shared, dict)
                    and "label_review_versions" in old_shared
                    and "label_review_versions" not in shared_data
                ):
                    shared_data["label_review_versions"] = old_shared["label_review_versions"]
                connection.execute(
                    """
                    UPDATE units
                    SET unit_type = ?, subtype = ?, title = ?, sequence = ?, passage = ?,
                        shared_data = ?, updated_at = CURRENT_TIMESTAMP
                    WHERE id = ?
                    """,
                    (
                        unit["unit_type"],
                        unit.get("subtype"),
                        unit["title"],
                        sequence,
                        unit.get("passage", ""),
                        json.dumps(shared_data, ensure_ascii=False),
                        unit_id,
                    ),
                )
            else:
                cursor = connection.execute(
                    """
                    INSERT INTO units
                        (paper_id, unit_type, subtype, title, sequence, passage, shared_data)
                    VALUES (?, ?, ?, ?, ?, ?, ?)
                    """,
                    (
                        paper_id,
                        unit["unit_type"],
                        unit.get("subtype"),
                        unit["title"],
                        sequence,
                        unit.get("passage", ""),
                        json.dumps(shared_data, ensure_ascii=False),
                    ),
                )
                unit_id = int(cursor.lastrowid)
            kept_unit_ids.add(unit_id)

            old_questions = connection.execute(
                "SELECT id, number FROM questions WHERE unit_id = ?", (unit_id,)
            ).fetchall()
            question_by_number = {int(row["number"]): row for row in old_questions}
            kept_question_ids: set[int] = set()
            for question_sequence, question in enumerate(unit["questions"], 1):
                old_question = question_by_number.get(int(question["number"]))
                if old_question is not None:
                    question_id = int(old_question["id"])
                    connection.execute(
                        """
                        UPDATE questions
                        SET number = ?, stem = ?, question_type = ?, answer = ?,
                            score = ?, sequence = ?, metadata = ?
                        WHERE id = ?
                        """,
                        (
                            question["number"],
                            question.get("stem", ""),
                            "single_choice",
                            question["answer"],
                            question["score"],
                            question_sequence,
                            json.dumps(question.get("metadata") or {}, ensure_ascii=False),
                            question_id,
                        ),
                    )
                else:
                    cursor = connection.execute(
                        """
                        INSERT INTO questions
                            (unit_id, number, stem, question_type, answer, score, sequence, metadata)
                        VALUES (?, ?, ?, ?, ?, ?, ?, ?)
                        """,
                        (
                            unit_id,
                            question["number"],
                            question.get("stem", ""),
                            "single_choice",
                            question["answer"],
                            question["score"],
                            question_sequence,
                            json.dumps(question.get("metadata") or {}, ensure_ascii=False),
                        ),
                    )
                    question_id = int(cursor.lastrowid)
                kept_question_ids.add(question_id)

                old_options = connection.execute(
                    "SELECT id, stable_key FROM options WHERE question_id = ?", (question_id,)
                ).fetchall()
                option_id_by_key = {str(row["stable_key"]): int(row["id"]) for row in old_options}
                incoming_keys: list[str] = []
                for option_sequence, option in enumerate(question.get("options") or [], 1):
                    key = str(option["key"])
                    incoming_keys.append(key)
                    if key in option_id_by_key:
                        connection.execute(
                            """
                            UPDATE options
                            SET original_label = ?, content = ?, sequence = ?
                            WHERE id = ?
                            """,
                            (key, option["content"], option_sequence, option_id_by_key[key]),
                        )
                    else:
                        connection.execute(
                            """
                            INSERT INTO options
                                (question_id, stable_key, original_label, content, sequence)
                            VALUES (?, ?, ?, ?, ?)
                            """,
                            (question_id, key, key, option["content"], option_sequence),
                        )
                if incoming_keys:
                    connection.execute(
                        f"DELETE FROM options WHERE question_id = ? AND stable_key NOT IN ({','.join('?' for _ in incoming_keys)})",
                        (question_id, *incoming_keys),
                    )
                else:
                    connection.execute("DELETE FROM options WHERE question_id = ?", (question_id,))

            if kept_question_ids:
                connection.execute(
                    f"DELETE FROM questions WHERE unit_id = ? AND id NOT IN ({','.join('?' for _ in kept_question_ids)})",
                    (unit_id, *kept_question_ids),
                )
            else:
                connection.execute("DELETE FROM questions WHERE unit_id = ?", (unit_id,))

        if kept_unit_ids:
            connection.execute(
                f"DELETE FROM units WHERE paper_id = ? AND id NOT IN ({','.join('?' for _ in kept_unit_ids)})",
                (paper_id, *kept_unit_ids),
            )
        else:
            connection.execute("DELETE FROM units WHERE paper_id = ?", (paper_id,))

        subj_result: dict[str, Any] = {"created": 0, "updated": 0, "warnings": []}
        if checked["subjective_sections"]:
            subj_result = subjective.import_paper_package(
                connection,
                paper_id=paper_id,
                sections=checked["subjective_sections"],
                commit=False,
            )
        connection.commit()
    except Exception:
        connection.rollback()
        raise
    return {
        "mode": "update",
        "paper": target,
        "objective_units": summary["objective_units"],
        "objective_questions": summary["objective_questions"],
        "created": subj_result.get("created", 0),
        "updated": subj_result.get("updated", 0),
        "subjective_created": subj_result.get("created", 0),
        "subjective_updated": subj_result.get("updated", 0),
        "diff": checked.get("diff"),
        "safety_backup": safety["name"],
        "warnings": checked["warnings"] + (subj_result.get("warnings") or []),
    }
