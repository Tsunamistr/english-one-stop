"""Unified whole-paper package validation and publishing.

One package may contain objective sections (cloze / reading / part_b / ...)
and subjective sections (translation / writing). Objective content is written
directly into the papers/units/questions tables; subjective content stays in
the standalone subjective tables and is bound to the new/existing paper.
"""
from __future__ import annotations

import json
import sqlite3
from typing import Any

from ..api_errors import ApiError
from ..database import get_active_profile_id
from . import subjective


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

OBJECTIVE_TYPES = {"cloze", "reading", "part_b", "listening", "word_bank", "paragraph_matching"}
SUBJECTIVE_KINDS = {"writing", "translation"}
TYPE_ALIASES = {
    "cloze": "cloze", "完形填空": "cloze", "完形": "cloze",
    "reading": "reading", "阅读理解": "reading", "阅读": "reading",
    "part_b": "part_b", "part b": "part_b", "阅读partb": "part_b",
    "listening": "listening", "听力": "listening",
    "word_bank": "word_bank", "选词填空": "word_bank",
    "paragraph_matching": "paragraph_matching", "长篇匹配": "paragraph_matching", "段落匹配": "paragraph_matching",
    "writing": "writing", "essay": "writing", "作文": "writing",
    "translation": "translation", "translate": "translation", "翻译": "translation",
}
DEFAULT_TITLES = {
    "cloze": "完形填空", "reading": "阅读理解", "part_b": "阅读 Part B",
    "listening": "听力练习", "word_bank": "选词填空", "paragraph_matching": "长篇匹配",
}
DEFAULT_SCORES = {"cloze": 0.5, "reading": 2.0, "part_b": 2.0, "listening": 1.0, "word_bank": 1.0, "paragraph_matching": 2.0}


def _text(value: Any, limit: int) -> str:
    if value is None:
        return ""
    return str(value).strip()[:limit]


def _int(value: Any, label: str, *, low: int, high: int, required: bool = False) -> int | None:
    if value in (None, ""):
        if required:
            raise ValueError(f"{label}不能为空")
        return None
    try:
        number = int(value)
    except (TypeError, ValueError) as error:
        raise ValueError(f"{label}必须是整数") from error
    if number < low or number > high:
        raise ValueError(f"{label}超出范围")
    return number


def _number(value: Any, label: str, *, low: float, high: float, required: bool = False) -> float | None:
    if value in (None, ""):
        if required:
            raise ValueError(f"{label}不能为空")
        return None
    try:
        number = float(value)
    except (TypeError, ValueError) as error:
        raise ValueError(f"{label}必须是数字") from error
    if number != number or number < low or number > high:
        raise ValueError(f"{label}超出范围")
    return number


def _normalize_type(value: Any) -> str:
    raw = _text(value, 60).lower().replace(" ", "")
    if raw in TYPE_ALIASES:
        return TYPE_ALIASES[raw]
    for alias, canonical in TYPE_ALIASES.items():
        if alias.replace(" ", "") == raw:
            return canonical
    return raw


def _kind_from_raw(raw: dict[str, Any]) -> str:
    kind = _text(raw.get("kind"), 20).lower()
    type_value = _normalize_type(raw.get("type") or raw.get("unit_type"))
    if kind in {"subjective", "主观题", "subjective_section"}:
        return "subjective"
    if kind in {"objective", "客观题", "objective_section"}:
        return "objective"
    if not kind:
        if type_value in SUBJECTIVE_KINDS:
            return "subjective"
        if type_value in OBJECTIVE_TYPES:
            return "objective"
    raise ValueError("section 需要提供 kind = objective（客观题）或 subjective（主观题），以及对应 type")


def _normalize_options(raw: Any, label: str) -> list[dict[str, str]]:
    if raw in (None, ""):
        return []
    if not isinstance(raw, list):
        raise ValueError(f"{label}必须是数组")
    options: list[dict[str, str]] = []
    seen: set[str] = set()
    for index, value in enumerate(raw):
        if isinstance(value, str):
            key = chr(ord("A") + index)
            content = value.strip()
        elif isinstance(value, dict):
            key = _text(value.get("key") or value.get("label") or value.get("stable_key") or chr(ord("A") + index), 10).upper()
            content = _text(value.get("content") or value.get("text") or "", 5000)
        else:
            raise ValueError(f"{label}第 {index + 1} 项格式无效")
        if not key:
            raise ValueError(f"{label}第 {index + 1} 项缺少选项标识")
        if key in seen:
            raise ValueError(f"{label}存在重复选项 {key}")
        if not content:
            raise ValueError(f"{label}选项 {key} 内容为空")
        seen.add(key)
        options.append({"key": key, "content": content})
    if len(options) < 2:
        raise ValueError(f"{label}至少需要两个选项")
    return options


def _normalize_objective(raw: dict[str, Any], index: int) -> dict[str, Any]:
    unit_type = _normalize_type(raw.get("type") or raw.get("unit_type"))
    if unit_type not in OBJECTIVE_TYPES:
        raise ValueError(f"不支持的客观题类型：{raw.get('type') or raw.get('unit_type') or '未填写'}")
    title = _text(raw.get("title"), 200) or DEFAULT_TITLES.get(unit_type, unit_type)
    subtype = _text(raw.get("subtype"), 40) or None
    passage = str(raw.get("passage") or "")[:300000]
    if unit_type in {"cloze", "reading"} and not passage.strip():
        raise ValueError(f"{title} 缺少 passage（文章正文）")
    shared_data = raw.get("shared_data") if isinstance(raw.get("shared_data"), dict) else {}
    shared_data = dict(shared_data)
    directions = raw.get("directions") or shared_data.get("directions") or shared_data.get("direction")
    if directions and not shared_data.get("directions"):
        shared_data["directions"] = str(directions)[:12000]
    raw_shared_options = raw.get("options") or raw.get("shared_options") or raw.get("candidates")
    shared_allowed = unit_type in {"part_b", "word_bank", "paragraph_matching", "listening"}
    shared_options = _normalize_options(raw_shared_options, f"{title} 共享选项") if raw_shared_options and shared_allowed else []
    questions_raw = raw.get("questions")
    if not isinstance(questions_raw, list) or not questions_raw:
        raise ValueError(f"{title} 缺少 questions")
    questions: list[dict[str, Any]] = []
    seen_numbers: set[int] = set()
    for q_index, q in enumerate(questions_raw):
        if not isinstance(q, dict):
            raise ValueError(f"{title} 第 {q_index + 1} 题格式无效")
        label = f"{title} 第 {q_index + 1} 题"
        number = _int(q.get("number"), f"{label} number", low=1, high=1000, required=True)
        if number in seen_numbers:
            raise ValueError(f"{title} 题号 {number} 重复")
        seen_numbers.add(number)
        own_raw = q.get("options") or q.get("choices")
        own_options = _normalize_options(own_raw, f"{label}选项") if own_raw else []
        if shared_allowed:
            options = own_options or (shared_options if q_index == 0 else [])
        else:
            if not own_options:
                raise ValueError(f"{label}缺少选项（{unit_type} 每题都需要独立选项）")
            options = own_options
        valid_keys = {opt["key"] for opt in options} or {opt["key"] for opt in shared_options}
        if not valid_keys:
            raise ValueError(f"{label}没有可用选项")
        answer = _text(q.get("answer"), 20).upper()
        if not answer:
            raise ValueError(f"{label}缺少 answer（标准答案）")
        if answer not in valid_keys:
            raise ValueError(f"{label}答案 {answer} 不在选项 {sorted(valid_keys)} 中")
        score = _number(q.get("score"), f"{label}分值", low=0.01, high=100)
        if score is None:
            score = DEFAULT_SCORES.get(unit_type, 2.0)
        metadata = q.get("metadata") if isinstance(q.get("metadata"), dict) else {}
        questions.append({
            "number": number,
            "stem": str(q.get("stem") or q.get("text") or "")[:12000],
            "answer": answer,
            "score": float(score),
            "options": options,
            "metadata": dict(metadata),
        })
    if shared_options and unit_type in {"part_b", "word_bank", "paragraph_matching", "listening"}:
        # Questions after the first share the same candidate pool at render time
        # in the current frontend; their answer keys are validated above.
        first_keys = {opt["key"] for opt in shared_options}
        for question in questions:
            if question["answer"] not in first_keys | {opt["key"] for opt in question["options"]}:
                raise ValueError(f"{title} 第 {question['number']} 题答案不在共享候选中")
    sequence = _int(raw.get("sequence"), f"{title} sequence", low=1, high=1000)
    return {
        "unit_type": unit_type,
        "subtype": subtype,
        "title": title,
        "sequence": sequence,
        "passage": passage,
        "shared_data": shared_data,
        "questions": questions,
        "index": index,
    }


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
        return json.dumps(value, ensure_ascii=False, sort_keys=True, separators=(",", ":"))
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


def validate_whole_package(connection: sqlite3.Connection, paper_id: Any = None,
                           paper: dict[str, Any] | None = None,
                           sections: list[dict[str, Any]] | None = None,
                           *, update_existing: bool = False) -> dict[str, Any]:
    paper_info = paper if isinstance(paper, dict) else {}
    raw_sections = sections if isinstance(sections, list) else []
    errors: list[str] = []
    warnings: list[str] = []
    if not raw_sections:
        errors.append("格式包中没有 sections")
    objective_sections: list[dict[str, Any]] = []
    subjective_raw: list[dict[str, Any]] = []
    subjective_normalized: list[dict[str, Any]] = []
    for index, raw in enumerate(raw_sections):
        try:
            if not isinstance(raw, dict):
                raise ValueError("section 必须是 JSON 对象")
            kind = _kind_from_raw(raw)
            if kind == "objective":
                objective_sections.append(_normalize_objective(raw, index))
            else:
                clean = _text(raw.get("type"), 40).lower()
                clean_kind = _normalize_type(clean or raw.get("kind"))
                enriched = {**raw, "kind": "subjective"}
                if clean_kind in SUBJECTIVE_KINDS:
                    enriched["type"] = clean_kind
                normalized = subjective._normalize_package_section(enriched)
                subjective_raw.append(enriched)
                subjective_normalized.append(normalized)
        except Exception as error:
            label = f"第 {index + 1} 个 section"
            if isinstance(raw, dict) and raw.get("title"):
                label += f"（{raw.get('title')}）"
            errors.append(f"{label}：{error}")

    # Validate global objective numbering and unit sequence.
    seq_seen: set[int] = set()
    number_seen: dict[int, str] = {}
    for offset, unit in enumerate(objective_sections, 1):
        if unit["sequence"] is None:
            candidate = offset
            while candidate in seq_seen:
                candidate += 1
            unit["sequence"] = candidate
        if unit["sequence"] in seq_seen:
            errors.append(f"{unit['title']}：单元顺序 {unit['sequence']} 与其他 section 重复")
        seq_seen.add(unit["sequence"])
        for question in unit["questions"]:
            number = question["number"]
            if number in number_seen:
                errors.append(f"客观题题号 {number} 重复（{number_seen[number]} 与 {unit['title']}）")
            else:
                number_seen[number] = unit["title"]
    objective_sections.sort(key=lambda item: (item["sequence"], item["index"]))

    # Validate subjective identities and collect warnings.
    subj_ext_seen: set[str] = set()
    subj_title_seen: set[tuple[str, str]] = set()
    for item, raw_subject in zip(subjective_normalized, subjective_raw):
        ext = item["external_id"]
        if ext:
            if ext in subj_ext_seen:
                errors.append(f"主观题 external_id 重复：{ext}")
            subj_ext_seen.add(ext)
        key = (item["kind"], item["title"])
        if key in subj_title_seen:
            errors.append(f"主观题标题重复：{item['title']}（如为不同题请填写不同标题或 external_id）")
        subj_title_seen.add(key)
        if not item["reference_answer"]:
            warnings.append(f"{item['title']}：尚未提供参考答案")
        if not item["rubric"]:
            warnings.append(f"{item['title']}：尚未提供评分标准（AI 将按常规标准参考给分）")
        writing_subtype = str(raw_subject.get("subtype") or "").strip().lower().replace(" ", "_")
        if (item["kind"] == "writing" and writing_subtype != "part_a"
                and not item["image_data_url"] and not item["image_note"]):
            warnings.append(f"{item['title']}：作文通常有配图，当前既无图片也无图片说明")

    # Resolve target paper / mode.
    mode = ""
    target: dict[str, Any] | None = None
    conflict: dict[str, Any] | None = None
    profile_id = get_active_profile_id(connection)
    explicit_paper_id = paper_id or paper_info.get("paper_id")
    year = _int(paper_info.get("year"), "paper.year", low=1990, high=2100)
    subject = _text(paper_info.get("subject"), 60) or "英语一"
    title = _text(paper_info.get("title"), 200)
    has_objective = bool(objective_sections)

    if explicit_paper_id not in (None, "", 0, "0"):
        try:
            row = subjective.resolve_paper(connection, explicit_paper_id)
        except Exception as error:
            errors.append(str(error))
            row = None
        if row is not None:
            target = {"id": int(row["id"]), "year": row["year"], "subject": row["subject"], "title": row["title"]}
            if has_objective:
                errors.append("指定已有试卷时不能同时导入客观题 sections；请移除客观题 sections 作为主观题补全包，或使用新试卷（不填 paper_id）")
            mode = "attach"
    elif year is not None:
        matches = _find_paper(connection, year, subject, title)
        if has_objective:
            if matches:
                existing = matches[0]
                conflict = {
                    "code": "paper_exists",
                    "existing": {
                        "id": int(existing["id"]),
                        "year": existing["year"],
                        "subject": existing["subject"],
                        "title": existing["title"],
                    },
                    "can_update": bool(update_existing or len(matches) == 1 or title),
                }
                if update_existing and (len(matches) == 1 or title):
                    mode = "update"
                    target = {
                        "id": int(existing["id"]),
                        "year": existing["year"],
                        "subject": existing["subject"],
                        "title": title or existing["title"],
                    }
                elif len(matches) > 1 and not title:
                    errors.append("匹配到多套试卷，请填写 paper.title 或 paper_id 精确绑定")
                else:
                    errors.append(f"已存在试卷「{existing['title']}」（{existing['year']} · {existing['subject']}）；如需补充主观题请移除客观题 sections 作为补全包，或为全新试卷填写不同的 paper.title")
            elif not title:
                errors.append("新建整卷时必须填写 paper.title（试卷标题）")
            else:
                mode = "new"
                target = {"id": None, "year": year, "subject": subject, "title": title}
        else:
            if len(matches) == 1:
                row = matches[0]
                mode = "attach"
                target = {"id": int(row["id"]), "year": row["year"], "subject": row["subject"], "title": row["title"]}
            elif len(matches) > 1:
                errors.append("匹配到多套试卷，请填写 paper.title 或 paper_id 精确绑定")
            else:
                errors.append(f"未找到 {year} 年 {subject} 的客观题试卷；主观题补全包需要绑定已有试卷，或加入 objective sections 创建新试卷")
    else:
        errors.append("格式包缺少 paper.year（或 paper_id）")
    if not objective_sections and not subjective_normalized and not errors:
        errors.append("格式包没有可导入的 sections")

    # Count matching existing subjective items for attach/update summaries.
    new_subjective = len(subjective_normalized)
    update_subjective = 0
    if mode in {"attach", "update"} and target and target.get("id"):
        existing_subj = connection.execute(
            "SELECT external_id, kind, title FROM subjective_questions WHERE paper_id = ?", (int(target["id"]),)
        ).fetchall()
        by_ext = {row["external_id"]: row for row in existing_subj if row["external_id"]}
        by_title = {(row["kind"], row["title"]): row for row in existing_subj}
        update_subjective = 0
        for item in subjective_normalized:
            if (item["external_id"] and item["external_id"] in by_ext) or (item["kind"], item["title"]) in by_title:
                update_subjective += 1
        new_subjective = len(subjective_normalized) - update_subjective

    diff: dict[str, Any] | None = None
    if mode == "update" and target and target.get("id"):
        diff = _build_update_diff(connection, target, paper_info, objective_sections, subjective_normalized)
        new_subjective = diff["subjective"]["new"]
        update_subjective = diff["subjective"]["updated"]

    for unit in objective_sections:
        if unit["unit_type"] in {"listening"}:
            warnings.append(f"{unit['title']}：听力题需要音频资源；格式包只导入文字与选项，音频需另行处理")

    summary = {
        "mode": mode or "invalid",
        "paper": target,
        "objective_units": len(objective_sections),
        "objective_questions": sum(len(unit["questions"]) for unit in objective_sections),
        "subjective_total": len(subjective_normalized),
        "translations": sum(1 for item in subjective_normalized if item["kind"] == "translation"),
        "writing": sum(1 for item in subjective_normalized if item["kind"] == "writing"),
        "new_subjective": new_subjective,
        "update_subjective": update_subjective,
    }
    return {
        "summary": summary,
        "warnings": warnings,
        "errors": errors,
        "conflict": conflict,
        "diff": diff,
        "objective_sections": objective_sections,
        "subjective_sections": subjective_raw,
        "subjective_item_keys": [(item["kind"], item["title"]) for item in subjective_normalized],
    }


def import_whole_package(connection: sqlite3.Connection, paper_id: Any = None,
                         paper: dict[str, Any] | None = None,
                         sections: list[dict[str, Any]] | None = None,
                         *, update_existing: bool = False) -> dict[str, Any]:
    checked = validate_whole_package(connection, paper_id, paper, sections, update_existing=update_existing)
    if checked["errors"]:
        raise ValueError("；".join(checked["errors"][:6]))
    summary = checked["summary"]
    target = summary["paper"]
    if summary["mode"] == "attach":
        result = subjective.import_paper_package(
            connection, paper_id=target["id"], sections=checked["subjective_sections"]
        )
        return {
            "mode": "attach",
            "paper": target,
            "objective_units": 0,
            "objective_questions": 0,
            "created": result.get("created", 0),
            "updated": result.get("updated", 0),
            "subjective_created": result.get("created", 0),
            "subjective_updated": result.get("updated", 0),
            "warnings": checked["warnings"] + (result.get("warnings") or []),
        }
    if summary["mode"] == "update":
        return _update_existing_paper(connection, checked, paper if isinstance(paper, dict) else {})
    if summary["mode"] != "new":
        raise ValueError("无法确定整卷导入模式")
    paper_info = paper if isinstance(paper, dict) else {}
    profile_id = get_active_profile_id(connection)
    external_key = _text(paper_info.get("external_key"), 120) or f"package:{target['year']}:{target['subject']}:{target['title']}"
    duplicate_key = connection.execute(
        "SELECT id, title FROM papers WHERE external_key = ? AND deleted_at IS NULL LIMIT 1", (external_key,)
    ).fetchone()
    if duplicate_key:
        raise ApiError(
            "paper_package_external_key_conflict",
            f"The paper key {external_key} is already used by “{duplicate_key['title']}”. Change paper.external_key or remove it.",
            f"试卷标识 {external_key} 已被「{duplicate_key['title']}」使用，请更改 paper.external_key 或移除该字段。",
            params={"external_key": external_key, "title": str(duplicate_key["title"])},
        )
    draft_units = []
    answers: dict[str, str] = {}
    for unit in checked["objective_sections"]:
        draft_questions = []
        for question in unit["questions"]:
            draft_questions.append({
                "number": question["number"],
                "stem": question["stem"],
                "answer": question["answer"],
                "score": question["score"],
                "options": [{"key": option["key"], "content": option["content"]} for option in question["options"]],
                "metadata": question["metadata"],
            })
            answers[str(question["number"])] = question["answer"]
        draft_units.append({
            "unit_type": unit["unit_type"],
            "subtype": unit["subtype"],
            "title": unit["title"],
            "sequence": unit["sequence"],
            "passage": unit["passage"],
            "shared_data": unit["shared_data"],
            "questions": draft_questions,
        })
    draft = {
        "year": target["year"],
        "subject": target["subject"],
        "title": target["title"],
        "paper_key": external_key,
        "exam_type": _text(paper_info.get("exam_type"), 60),
        "exam_month": _int(paper_info.get("exam_month"), "paper.exam_month", low=0, high=12) or 0,
        "set_number": _int(paper_info.get("set_number"), "paper.set_number", low=1, high=99) or 1,
        "session_group_key": _text(paper_info.get("session_group_key"), 120),
        "units": draft_units,
        "answers": answers,
    }
    try:
        new_paper_id = _publish_new_paper(
            connection, draft, "paper-package", profile_id=profile_id
        )
        subj_result: dict[str, Any] = {"created": 0, "updated": 0, "warnings": []}
        if checked["subjective_sections"]:
            # Reuse the standalone subjective package importer inside the same
            # transaction. It resolves the just-inserted paper by id.
            subj_result = subjective.import_paper_package(
                connection, paper_id=int(new_paper_id), sections=checked["subjective_sections"], commit=False
            )
        connection.commit()
    except Exception:
        connection.rollback()
        raise
    target = {**target, "id": int(new_paper_id)}
    return {
        "mode": "new",
        "paper": target,
        "objective_units": summary["objective_units"],
        "objective_questions": summary["objective_questions"],
        "created": subj_result.get("created", 0),
        "updated": subj_result.get("updated", 0),
        "subjective_created": subj_result.get("created", 0),
        "subjective_updated": subj_result.get("updated", 0),
        "warnings": checked["warnings"] + (subj_result.get("warnings") or []),
    }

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
