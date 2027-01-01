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
from .paper_package_diff import (
    _build_update_diff,
    _canonical_json,
    _find_paper,
    _question_change_fields,
    _shared_subset_equal,
)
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
from .paper_package_publish import _publish_new_paper, _update_existing_paper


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
