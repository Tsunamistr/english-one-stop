"""Normalization helpers for whole-paper package sections and papers."""
from __future__ import annotations

from typing import Any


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
