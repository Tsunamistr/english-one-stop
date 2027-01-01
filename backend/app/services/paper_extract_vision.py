"""Vision model prompts, validation and per-section extraction for whole papers."""
from __future__ import annotations

import base64
import io
import re
from datetime import datetime
from pathlib import Path
from typing import Any

from ..api_errors import ApiError
from . import subjective
from .ai_client import chat_completion, parse_json_response
from .paper_extract_models import ExtractionPage, _TYPE_LABELS
from .paper_extract_pages import _page_full_url, _page_thumb_url
from .paper_extract_prompts import (
    outline_system,
    render_prompt,
    schema_template,
    section_system,
)


def _call_json(
    connection: Any,
    messages: list[dict[str, Any]],
    *,
    profile_id: int,
    model_id: str,
) -> Any:
    content = chat_completion(
        connection,
        messages,
        response_format={"type": "json_object"},
        profile_id=profile_id,
        model=model_id,
    )
    return parse_json_response(content)


def _page_text_block(pages: list[ExtractionPage], *, limit: int = 4000) -> str:
    parts: list[str] = []
    for page in pages:
        text = page.text.strip()
        if text:
            parts.append(f"【第 {page.number} 页文字层】\n{text[:limit]}")
        else:
            parts.append(f"【第 {page.number} 页文字层为空，请从页面图片识别】")
    return "\n\n".join(parts)


def _outline_text(pages: list[ExtractionPage], source_names: list[str], names: list[str]) -> str:
    subject_rule = (
        "subject 使用「英语一」或「英语二」等简洁名称；title 使用如「2026年考研英语一真题」的格式；"
        "年份优先从文件名与卷面标题判断。"
    )
    return render_prompt("outline_user.md", {
        "names": ", ".join(names),
        "page_count": len(pages),
        "subject_rule": subject_rule,
        "page_text_block": _page_text_block(pages),
    })


def _plan_outline(
    connection: Any,
    pages: list[ExtractionPage],
    names: list[str],
    *,
    profile_id: int,
    model_id: str,
) -> dict[str, Any]:
    header = _outline_text(pages, [], names)
    content: list[dict[str, Any]] = [{"type": "text", "text": header}]
    for page in pages:
        content.append({"type": "text", "text": f"【第 {page.number} 页 · {page.source}】"})
        content.append({"type": "image_url", "image_url": {"url": _page_thumb_url(page)}})
    content.append({"type": "text", "text": "请只输出上面要求的 JSON 对象。"})
    messages = [
        {"role": "system", "content": outline_system()},
        {"role": "user", "content": content},
    ]
    raw = _call_json(connection, messages, profile_id=profile_id, model_id=model_id)
    return _validate_plan(raw, pages, names)


def _validate_plan(raw: Any, pages: list[ExtractionPage], names: list[str]) -> dict[str, Any]:
    from .paper_package_format import OBJECTIVE_TYPES, SUBJECTIVE_KINDS, _kind_from_raw, _normalize_type

    if not isinstance(raw, dict):
        raise ValueError("版面分析结果不是 JSON 对象")
    sections_raw = raw.get("sections")
    if not isinstance(sections_raw, list) or not sections_raw:
        raise ValueError("版面分析没有识别出任何 section")
    if len(sections_raw) > 24:
        raise ValueError("版面分析输出的 section 数量异常")
    page_count = len(pages)
    sections: list[dict[str, Any]] = []
    for index, item in enumerate(sections_raw):
        if not isinstance(item, dict):
            raise ValueError(f"版面分析第 {index + 1} 个 section 格式无效")
        try:
            kind = _kind_from_raw(item)
        except ValueError:
            # Handle common outline shapes where type is enough or kind says "subjective".
            type_guess = _normalize_type(item.get("type"))
            if type_guess in SUBJECTIVE_KINDS:
                kind = "subjective"
            elif type_guess in OBJECTIVE_TYPES:
                kind = "objective"
            else:
                raise ValueError(f"第 {index + 1} 个 section 的题型无法判断")
        type_value = _normalize_type(item.get("type"))
        if kind == "objective" and type_value not in OBJECTIVE_TYPES:
            raise ValueError(f"第 {index + 1} 个 section 不支持的客观题类型：{item.get('type')}")
        if kind == "subjective" and type_value not in SUBJECTIVE_KINDS:
            raise ValueError(f"第 {index + 1} 个 section 不支持的主观题类型：{item.get('type')}")
        raw_pages = item.get("pages")
        if not isinstance(raw_pages, list) or not raw_pages:
            raise ValueError(f"第 {index + 1} 个 section 缺少 pages")
        page_numbers: list[int] = []
        for value in raw_pages:
            try:
                number = int(value)
            except (TypeError, ValueError):
                continue
            if 1 <= number <= page_count and number not in page_numbers:
                page_numbers.append(number)
        if not page_numbers:
            raise ValueError(f"第 {index + 1} 个 section 的页码范围无效")
        subtype = str(item.get("subtype") or "").strip().lower().replace(" ", "_")[:40]
        if kind == "objective" and type_value == "cloze":
            subtype = subtype or ""
        title = str(item.get("title") or "").strip()[:200] or _TYPE_LABELS.get(type_value, type_value)
        sections.append({
            "kind": kind,
            "type": type_value,
            "subtype": subtype,
            "title": title,
            "pages": page_numbers,
        })
    # Ensure page ordering is sensible even if the model emits interleaved pages.
    for section in sections:
        section["pages"].sort()

    paper_raw = raw.get("paper") if isinstance(raw.get("paper"), dict) else {}
    year_raw = paper_raw.get("year")
    try:
        year = int(year_raw)
    except (TypeError, ValueError):
        year = None
    if year is None or not (1990 <= year <= 2100):
        match = re.search(r"(19|20|21)\d{2}", " ".join(names))
        year = int(match.group(0)) if match else datetime.now().year
    subject = str(paper_raw.get("subject") or "").strip()[:60] or "英语一"
    if "英语二" in subject or "英语（二）" in subject:
        subject = "英语二"
    elif "英语一" in subject or "英语（一）" in subject:
        subject = "英语一"
    title = str(paper_raw.get("title") or "").strip()[:200]
    if not title:
        stem = Path(names[0]).stem if names else ""
        title = stem or f"{year}年考研{subject}真题"
    notes = raw.get("recognition_notes")
    if isinstance(notes, str):
        notes = [notes]
    if not isinstance(notes, list):
        notes = []
    notes = [str(item).strip()[:500] for item in notes if str(item).strip()][:12]
    return {
        "paper": {"year": year, "subject": subject, "title": title},
        "sections": sections,
        "notes": notes,
        "answers_in_source": bool(raw.get("answers_in_source")),
    }


def _section_schema_instructions(section: dict[str, Any], paper: dict[str, Any], *, has_answer: bool) -> str:
    type_value = section["type"]
    subtype = section.get("subtype") or ""
    title = section["title"]
    if type_value == "cloze":
        schema = schema_template("schema_cloze.md")
    elif type_value == "reading":
        schema = schema_template("schema_reading.md")
    elif type_value == "part_b" and subtype == "paragraph_reordering":
        schema = schema_template("schema_part_b_reordering.md")
    elif type_value in {"part_b", "word_bank", "paragraph_matching", "listening"}:
        schema = schema_template("schema_objective_generic.md", {
            "type": type_value,
            "subtype": subtype,
            "title": title,
        })
    elif type_value == "translation":
        schema = schema_template("schema_translation.md")
    elif type_value == "writing":
        part_a = subtype == "part_a"
        schema = schema_template("schema_writing.md", {
            "subtype": subtype or "part_b",
            "title": title,
            "max_score": 10 if part_a else 20,
            "min_words": 80 if part_a else 160,
            "max_words": 120 if part_a else 200,
        })
    else:  # pragma: no cover - guarded by _validate_plan
        raise ValueError(f"不支持的 section 类型：{type_value}")

    answer_rule = (
        "已提供答案文件：客观题 answer、翻译参考译文和作文参考范文必须优先以答案文件为准；"
        "如果答案文件与试卷不一致，在 notes 中说明，并以答案文件为准。"
        if has_answer else
        "未提供答案文件：客观题 answer 请根据你的知识给出最可能正确的单个字母；"
        "reference_answer 与 rubric 给出参考内容；在 notes 中注明「答案/参考由 AI 推断，需人工核对」。"
    )
    return render_prompt("section_user.md", {
        "index": section.get("_index", 0) + 1,
        "total": section.get("_total", 1),
        "year": paper.get("year"),
        "subject": paper.get("subject"),
        "paper_title": paper.get("title"),
        "section_title": title,
        "kind": section["kind"],
        "type": type_value,
        "subtype": subtype or "无",
        "pages": section.get("pages"),
        "answer_rule": answer_rule,
        "schema": schema,
    })


def _section_messages(
    connection: Any,
    section: dict[str, Any],
    paper: dict[str, Any],
    pages_by_number: dict[int, ExtractionPage],
    answer_text: str,
) -> list[dict[str, Any]]:
    has_answer = bool(answer_text.strip())
    instruction = _section_schema_instructions(section, paper, has_answer=has_answer)
    header = instruction
    if has_answer:
        header += f"\n\n{answer_text}\n"
    content: list[dict[str, Any]] = [{"type": "text", "text": header}]
    content.append({"type": "text", "text": _page_text_block(
        [pages_by_number[number] for number in section["pages"] if number in pages_by_number]
    )})
    for number in section["pages"]:
        page = pages_by_number.get(number)
        if page is None:
            continue
        content.append({"type": "text", "text": f"【第 {page.number} 页 · {page.source}】"})
        content.append({"type": "image_url", "image_url": {"url": _page_full_url(page)}})
    content.append({"type": "text", "text": "请只输出当前 section 的 JSON 对象。"})
    return [
        {"role": "system", "content": section_system()},
        {"role": "user", "content": content},
    ]


def _numerical_bbox(crop: dict[str, Any], page: ExtractionPage) -> tuple[float, float, float, float] | None:
    raw = crop.get("bbox") or crop.get("box")
    if not isinstance(raw, list) or len(raw) != 4:
        return None
    try:
        values = [float(item) for item in raw]
    except (TypeError, ValueError):
        return None
    if max(values) > 1.5:
        # Be forgiving when a model returns pixel coordinates.
        width, height = page.image.size
        if values[2] > width * 1.5 or values[3] > height * 1.5:
            return None
        values = [values[0] / width, values[1] / height, values[2] / width, values[3] / height]
    x0, y0, x1, y1 = values
    x0, x1 = sorted((max(0.0, min(1.0, x0)), max(0.0, min(1.0, x1))))
    y0, y1 = sorted((max(0.0, min(1.0, y0)), max(0.0, min(1.0, y1))))
    if x1 - x0 < 0.04 or y1 - y0 < 0.03:
        return None
    return x0, y0, x1, y1


def _image_to_png_data_url(image: Image.Image) -> str:
    buffer = io.BytesIO()
    image.save(buffer, format="PNG", optimize=True)
    return "data:image/png;base64," + base64.b64encode(buffer.getvalue()).decode("ascii")


def _attach_writing_image(
    section: dict[str, Any],
    raw_section: dict[str, Any],
    plan: dict[str, Any],
    pages_by_number: dict[int, ExtractionPage],
) -> str:
    """Attach the writing figure either from an embedded PDF image or a vision crop."""
    if section.get("type") != "writing":
        return ""
    raw_title = str(section.get("title") or "作文")
    subtype = str(section.get("subtype") or plan.get("subtype") or "")
    crop = raw_section.get("image_crop") if isinstance(raw_section.get("image_crop"), dict) else None
    note = ""
    page_number: int | None = None
    if crop is not None:
        try:
            page_number = int(crop.get("page"))
        except (TypeError, ValueError):
            page_number = None
    if page_number is None or page_number not in pages_by_number:
        page_number = plan["pages"][-1] if plan.get("pages") else None

    # Prefer an exact embedded figure from the PDF when the writing page has one.
    search_numbers = [page_number] if page_number else []
    search_numbers += [number for number in plan.get("pages", []) if number != page_number]
    for number in search_numbers:
        page = pages_by_number.get(number)
        if page and page.figure_candidate is not None:
            section["image_data_url"] = _image_to_png_data_url(page.figure_candidate)
            note = f"{raw_title}：配图直接取自 PDF 内嵌图片（第 {page.number} 页）"
            return note

    if crop is not None and page_number in pages_by_number:
        page = pages_by_number[int(page_number)]
        bbox = _numerical_bbox(crop, page)
        if bbox is not None:
            x0, y0, x1, y1 = bbox
            pad_x, pad_y = 0.012, 0.012
            x0, y0 = max(0.0, x0 - pad_x), max(0.0, y0 - pad_y)
            x1, y1 = min(1.0, x1 + pad_x), min(1.0, y1 + pad_y)
            width, height = page.image.size
            box = (round(x0 * width), round(y0 * height), round(x1 * width), round(y1 * height))
            if box[2] - box[0] >= 80 and box[3] - box[1] >= 60:
                cropped = page.image.crop(box)
                section["image_data_url"] = _image_to_png_data_url(cropped)
                note = f"{raw_title}：配图由 AI 定位并从第 {page.number} 页裁切，请检查边缘"
                return note
    if subtype == "part_b":
        note = f"{raw_title}：未识别到作文配图，请检查或到「主观题」管理页补图"
    return note


def _prepare_section(
    raw: Any,
    plan: dict[str, Any],
    paper: dict[str, Any],
    pages_by_number: dict[int, ExtractionPage],
    *,
    index: int,
) -> tuple[dict[str, Any], list[str], dict[str, Any]]:
    from .paper_package_format import DEFAULT_TITLES, _normalize_objective

    if not isinstance(raw, dict):
        raise ValueError("返回内容不是 JSON 对象")
    if isinstance(raw.get("section"), dict):
        raw = raw["section"]
    notes_raw = raw.get("notes") or raw.get("recognition_notes") or []
    if isinstance(notes_raw, str):
        notes_raw = [notes_raw]
    notes = [str(note).strip()[:500] for note in notes_raw if str(note).strip()][:8] if isinstance(notes_raw, list) else []
    inferred = bool(raw.get("ai_inferred_answers") or raw.get("inferred_answers"))

    if plan["kind"] == "objective":
        data = dict(raw)
        data["title"] = plan["title"]
        data["type"] = plan["type"]
        if plan.get("subtype"):
            data["subtype"] = plan["subtype"]
        normalized = _normalize_objective(data, index)
        shared_allowed = normalized["unit_type"] in {"part_b", "word_bank", "paragraph_matching", "listening"}
        section: dict[str, Any] = {
            "kind": "objective",
            "type": normalized["unit_type"],
            "subtype": normalized["subtype"] or plan.get("subtype") or "",
            "title": plan["title"] or normalized["title"],
            "sequence": None,
            "directions": str(normalized["shared_data"].get("directions") or ""),
            "passage": normalized["passage"],
            "shared_data": normalized["shared_data"],
            "questions": [],
        }
        if shared_allowed:
            has_section_shared = bool(
                data.get("options") or data.get("shared_options") or data.get("candidates")
            )
            shared_options = normalized["questions"][0]["options"] if (has_section_shared and normalized["questions"]) else []
            if shared_options:
                section["options"] = [{"key": item["key"], "content": item["content"]} for item in shared_options]
            for question_index, question in enumerate(normalized["questions"]):
                item = {
                    "number": question["number"], "stem": question["stem"],
                    "answer": question["answer"], "score": question["score"],
                }
                if question["options"] and (not has_section_shared or question_index > 0):
                    item["options"] = [
                        {"key": option["key"], "content": option["content"]}
                        for option in question["options"]
                    ]
                section["questions"].append(item)
        else:
            for question in normalized["questions"]:
                section["questions"].append({
                    "number": question["number"], "stem": question["stem"],
                    "answer": question["answer"], "score": question["score"],
                    "options": [{"key": item["key"], "content": item["content"]} for item in question["options"]],
                })
        extra = {"inferred": inferred}
        return section, notes, extra

    # Subjective sections
    plan_type = plan["type"]
    data = dict(raw)
    data["type"] = plan_type
    data["title"] = plan["title"] or str(data.get("title") or _TYPE_LABELS.get(plan_type, plan_type))
    if plan.get("subtype"):
        data["subtype"] = plan["subtype"]
    clean = subjective._normalize_package_section(data)
    section = {
        "kind": "subjective",
        "type": plan_type,
        "subtype": plan.get("subtype") or "",
        "title": clean["title"],
        "sequence": None,
        "prompt": clean["prompt"],
        "requirements": clean["requirements"],
        "reference_answer": clean["reference_answer"],
        "rubric": clean["rubric"],
        "max_score": clean["max_score"],
        "min_words": clean["min_words"],
        "max_words": clean["max_words"],
        "external_id": clean.get("external_id") or "",
        "image_note": clean.get("image_note") or "",
    }
    if plan_type == "writing":
        image_note = _attach_writing_image(section, raw, plan, pages_by_number)
        if image_note:
            notes.append(image_note)
    extra = {"inferred": inferred}
    return section, notes, extra


def _extract_section(
    connection: Any,
    plan: dict[str, Any],
    paper: dict[str, Any],
    pages_by_number: dict[int, ExtractionPage],
    answer_text: str,
    *,
    profile_id: int,
    model_id: str,
) -> tuple[dict[str, Any], list[str], dict[str, Any]]:
    messages = _section_messages(connection, plan, paper, pages_by_number, answer_text)
    last_error = ""
    for attempt in range(2):
        content = chat_completion(
            connection,
            messages,
            response_format={"type": "json_object"},
            profile_id=profile_id,
            model=model_id,
        )
        try:
            raw = parse_json_response(content)
            return _prepare_section(raw, plan, paper, pages_by_number, index=int(plan.get("_index", 0)))
        except Exception as error:  # validation or JSON errors -> one retry with the error text
            last_error = str(error).strip()[:400]
            if attempt == 0:
                messages = messages + [{
                    "role": "user",
                    "content": (
                        f"上一次输出无法通过格式校验：{last_error}。"
                        "请重新输出当前 section 的完整 JSON，严格符合上面的结构和要求，只输出 JSON。"
                    ),
                }]
    raise ValueError(f"「{plan['title']}」识别结果无法通过格式校验：{last_error}")


def _extract_manifest(
    connection: Any,
    pages: list[ExtractionPage],
    *,
    answer_text: str,
    profile_id: int,
    model_id: str,
    progress: Any,
    warnings: list[str],
    cancelled: Any = None,
) -> dict[str, Any]:
    progress("analyzing_outline", {"pages": len(pages)})
    names = list(dict.fromkeys(page.source for page in pages))
    plan = _plan_outline(connection, pages, names, profile_id=profile_id, model_id=model_id)
    paper = plan["paper"]
    sections_plan: list[dict[str, Any]] = plan["sections"]
    pages_by_number = {page.number: page for page in pages}
    all_notes: list[str] = list(plan.get("notes") or [])
    manifest_sections: list[dict[str, Any]] = []
    objective_seq = 0
    subjective_seq = 0
    any_inferred = False
    for index, section_plan in enumerate(sections_plan):
        if callable(cancelled):
            cancelled()
        section_plan["_index"] = index
        section_plan["_total"] = len(sections_plan)
        progress("extracting_section", {"index": index + 1, "total": len(sections_plan), "title": section_plan["title"]})
        section, notes, extra = _extract_section(
            connection, section_plan, paper, pages_by_number, answer_text,
            profile_id=profile_id, model_id=model_id,
        )
        if callable(cancelled):
            cancelled()
        if section["kind"] == "objective":
            objective_seq += 1
            section["sequence"] = objective_seq
        else:
            subjective_seq += 1
            section["sequence"] = subjective_seq
        if section.get("type") == "writing" and section.get("image_data_url"):
            # Image data URL is consumed by the preview/import layer; image is not
            # also referenced by zip path in an AI extraction result.
            section.pop("image", None)
        for note in notes:
            all_notes.append(f"{section_plan['title']}：{note}" if note and not note.startswith(section_plan["title"]) else str(note))
        if extra.get("inferred"):
            any_inferred = True
        manifest_sections.append(section)
    if any_inferred:
        warnings.append("部分客观题答案被标记为 AI 推断，请在预览中核对。")
    world_notes = [note for note in dict.fromkeys(all_notes) if note]
    # "答案/参考由 AI 推断" is already summarized once in the job warnings;
    # keep the preview focused on additional reliability notes.
    generic_note = re.compile(r"(答案|参考).*(AI|推断|核对)")
    important_notes = [note for note in world_notes if not generic_note.search(note)]
    warnings.extend(important_notes[:8])
    return {
        "schema_version": 1,
        "paper": paper,
        "sections": manifest_sections,
        "recognition_notes": world_notes[:20],
    }
