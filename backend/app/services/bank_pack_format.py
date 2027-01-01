"""Validation and loading for `.zip` bank packages (manifest.json + bank.json + assets/)."""
from __future__ import annotations

import base64
import hashlib
import json
import re
import zipfile
from pathlib import Path, PurePosixPath
from typing import Any

from . import subjective
from .pack_common import EXTERNAL_KEY_RE, SEMVER_RE, canonical_digest


PACK_FORMAT = "english-one-stop.bank-pack"
PACK_VERSION = 1
MAX_PACKAGE_BYTES = 2 * 1024 * 1024 * 1024
MAX_UNPACKED_BYTES = 4 * 1024 * 1024 * 1024
MAX_FILES = 1000
MAX_JSON_BYTES = 20 * 1024 * 1024
MAX_TEXT_LENGTH = 100_000
ALLOWED_ROOTS = {"manifest.json", "bank.json", "assets"}
ALLOWED_ASSET_TYPES = {
    "image/png",
    "image/jpeg",
    "image/webp",
    "image/gif",
    "audio/mpeg",
    "audio/mp4",
    "audio/wav",
    "audio/ogg",
}
ALLOWED_ASSET_EXTENSIONS = {
    ".png",
    ".jpg",
    ".jpeg",
    ".webp",
    ".gif",
    ".mp3",
    ".m4a",
    ".wav",
    ".ogg",
}


class BankPackError(ValueError):
    def __init__(self, details: list[dict[str, str]]) -> None:
        self.details = details
        super().__init__("题库包校验失败")


def _error(details: list[dict[str, str]], path: str, reason: str) -> None:
    details.append({"path": path, "reason": reason})


def _key(value: Any, path: str, details: list[dict[str, str]]) -> str:
    if not isinstance(value, str) or not EXTERNAL_KEY_RE.fullmatch(value):
        _error(details, path, "必须是 3-200 位安全外部标识")
        return ""
    return value


def _text(value: Any, path: str, details: list[dict[str, str]], *, required: bool = True) -> str:
    if not isinstance(value, str):
        _error(details, path, "必须是字符串")
        return ""
    if required and not value.strip():
        _error(details, path, "不能为空")
    if len(value) > MAX_TEXT_LENGTH:
        _error(details, path, f"长度不能超过 {MAX_TEXT_LENGTH}")
    return value


def _safe_member(name: str) -> str:
    path = PurePosixPath(name)
    if path.is_absolute() or any(part in {"", ".", ".."} for part in path.parts):
        raise ValueError(f"非法压缩包路径：{name}")
    normalized = str(path)
    if normalized in {"manifest.json", "bank.json"}:
        return normalized
    if not normalized.startswith("assets/"):
        raise ValueError(f"压缩包包含不允许的文件：{name}")
    if path.suffix.lower() not in ALLOWED_ASSET_EXTENSIONS:
        raise ValueError(f"资源文件类型不允许：{name}")
    return normalized


def _read_member(archive: zipfile.ZipFile, name: str, *, limit: int = MAX_JSON_BYTES) -> bytes:
    info = archive.getinfo(name)
    if info.file_size > limit:
        raise ValueError(f"文件过大：{name}")
    with archive.open(info, "r") as stream:
        data = stream.read(limit + 1)
    if len(data) > limit:
        raise ValueError(f"文件过大：{name}")
    return data


def _validate_asset_signature(media_type: str, data: bytes) -> bool:
    if media_type == "image/png":
        return data.startswith(b"\x89PNG\r\n\x1a\n")
    if media_type == "image/jpeg":
        return data.startswith(b"\xff\xd8\xff")
    if media_type == "image/webp":
        return data.startswith(b"RIFF") and data[8:12] == b"WEBP"
    if media_type == "image/gif":
        return data.startswith((b"GIF87a", b"GIF89a"))
    if media_type == "audio/mpeg":
        return data.startswith(b"ID3") or (
            len(data) >= 2 and data[0] == 0xFF and data[1] & 0xE0 == 0xE0
        )
    if media_type == "audio/mp4":
        return len(data) >= 12 and data[4:8] == b"ftyp"
    if media_type == "audio/wav":
        return data.startswith(b"RIFF") and data[8:12] == b"WAVE"
    if media_type == "audio/ogg":
        return data.startswith(b"OggS")
    return False


def _read_json(archive: zipfile.ZipFile, name: str) -> dict[str, Any]:
    try:
        payload = json.loads(_read_member(archive, name).decode("utf-8"))
    except (UnicodeDecodeError, json.JSONDecodeError) as error:
        raise ValueError(f"JSON 文件无效：{name}") from error
    if not isinstance(payload, dict):
        raise ValueError(f"JSON 根节点必须是对象：{name}")
    return payload


def _normalize_blocks(raw: Any, path: str, details: list[dict[str, str]]) -> list[dict[str, Any]]:
    if isinstance(raw, dict) and isinstance(raw.get("paragraphs"), list):
        raw = [
            {
                "blockKey": item.get("paragraphKey", f"p{index}"),
                "type": "paragraph",
                "text": item.get("text", ""),
            }
            for index, item in enumerate(raw["paragraphs"], 1)
            if isinstance(item, dict)
        ]
    if not isinstance(raw, list):
        _error(details, path, "必须是 blocks 数组")
        return []
    blocks: list[dict[str, Any]] = []
    allowed = {"paragraph", "quote", "image", "table", "audio", "separator"}
    for index, item in enumerate(raw):
        current_path = f"{path}[{index}]"
        if not isinstance(item, dict):
            _error(details, current_path, "内容块必须是对象")
            continue
        block_type = item.get("type")
        if block_type not in allowed:
            _error(details, f"{current_path}.type", "不支持的内容块类型")
            continue
        block = dict(item)
        block["blockKey"] = _key(item.get("blockKey"), f"{current_path}.blockKey", details)
        if block_type in {"paragraph", "quote"}:
            block["text"] = _text(item.get("text", ""), f"{current_path}.text", details)
        elif block_type == "image":
            block["assetId"] = _key(item.get("assetId"), f"{current_path}.assetId", details)
            block["alt"] = _text(item.get("alt", ""), f"{current_path}.alt", details)
        elif block_type == "audio":
            block["assetId"] = _key(item.get("assetId"), f"{current_path}.assetId", details)
            if "transcript" in item:
                block["transcript"] = _text(item.get("transcript", ""), f"{current_path}.transcript", details, required=False)
        elif block_type == "table":
            rows = item.get("rows")
            if not isinstance(rows, list) or not rows:
                _error(details, f"{current_path}.rows", "表格至少需要一行")
            else:
                normalized_rows: list[list[str]] = []
                for row_index, row in enumerate(rows):
                    if not isinstance(row, list) or not row:
                        _error(details, f"{current_path}.rows[{row_index}]", "表格行必须是非空数组")
                        continue
                    normalized_rows.append(
                        [
                            _text(cell, f"{current_path}.rows[{row_index}][{cell_index}]", details)
                            for cell_index, cell in enumerate(row)
                        ]
                    )
                block["rows"] = normalized_rows
        blocks.append(block)
    return blocks


def flatten_blocks(blocks: list[dict[str, Any]]) -> str:
    parts: list[str] = []
    for block in blocks:
        block_type = block.get("type")
        if block_type in {"paragraph", "quote"}:
            parts.append(str(block.get("text", "")))
        elif block_type == "table":
            rows = block.get("rows", [])
            parts.append("\n".join("\t".join(str(cell) for cell in row) for row in rows))
        elif block_type == "image":
            parts.append(f"[图片：{block.get('alt', '题库图片')}]")
        elif block_type == "audio":
            transcript = block.get("transcript", "")
            parts.append(f"[音频]{(': ' + transcript) if transcript else ''}")
        elif block_type == "separator":
            parts.append("---")
    return "\n\n".join(part for part in parts if part).strip()


def _db_passage(blocks: list[dict[str, Any]]) -> str:
    text = flatten_blocks(blocks)
    return re.sub(r"\{\{blank:(\d+)\}\}", r"\1 ______", text)


def _question_hash(
    unit: dict[str, Any],
    question: dict[str, Any],
    answer: dict[str, Any],
) -> str:
    canonical = {
        "passage": unit.get("passage", {}),
        "question": {
            key: question.get(key)
            for key in ("questionKey", "number", "type", "stem", "stemBlocks", "options", "score", "metadata")
        },
        "answer": answer,
    }
    return canonical_digest(canonical, normalize_numbers=True)


def _validate_paper(
    paper: dict[str, Any],
    reference: dict[str, Any],
    answers: dict[str, Any],
    labels: dict[str, Any] | None,
    assets: dict[str, dict[str, Any]],
    details: list[dict[str, str]],
) -> dict[str, Any]:
    paper_key = _key(paper.get("paperKey"), "paper.paperKey", details)
    if paper_key != reference.get("paperKey"):
        _error(details, "paper.paperKey", "必须与 manifest.papers[].paperKey 一致")
    year = paper.get("year")
    if not isinstance(year, int) or not 1900 <= year <= 2200:
        _error(details, "paper.year", "必须是 1900-2200 的整数")
    units = paper.get("units")
    if not isinstance(units, list) or not units:
        _error(details, "paper.units", "至少需要一个练习单元")
        units = []
    normalized_units: list[dict[str, Any]] = []
    unit_keys: set[str] = set()
    question_keys: set[str] = set()
    answer_map = answers.get("answers", {}) if isinstance(answers, dict) else {}
    if not isinstance(answer_map, dict):
        _error(details, f"answers[{year}].answers", "必须是对象")
        answer_map = {}
    for unit_index, raw_unit in enumerate(units):
        path = f"papers/{year}.units[{unit_index}]"
        if not isinstance(raw_unit, dict):
            _error(details, path, "单元必须是对象")
            continue
        unit = dict(raw_unit)
        unit_key = _key(unit.get("unitKey"), f"{path}.unitKey", details)
        if unit_key in unit_keys:
            _error(details, f"{path}.unitKey", "单元 ID 重复")
        unit_keys.add(unit_key)
        unit_type = unit.get("type")
        if unit_type not in {"cloze", "reading", "part_b", "listening", "word_bank", "paragraph_matching"}:
            _error(details, f"{path}.type", "不支持该题型")
        passage = unit.get("passage")
        if not isinstance(passage, dict):
            _error(details, f"{path}.passage", "必须是对象")
            passage = {"blocks": []}
        blocks = _normalize_blocks(passage.get("blocks", passage.get("paragraphs")), f"{path}.passage.blocks", details)
        unit["passage"] = {**passage, "blocks": blocks}
        unit["passageText"] = _db_passage(blocks)
        unit["contentBlocks"] = blocks
        for block in blocks:
            if block.get("type") in {"image", "audio"} and block.get("assetId") not in assets:
                _error(details, f"{path}.passage.blocks", f"引用了不存在的资源 {block.get('assetId')}")
        candidates = unit.get("candidates", [])
        if candidates and not isinstance(candidates, list):
            _error(details, f"{path}.candidates", "必须是数组")
            candidates = []
        candidate_keys: set[str] = set()
        normalized_candidates: list[dict[str, Any]] = []
        for candidate_index, candidate in enumerate(candidates):
            if not isinstance(candidate, dict):
                _error(details, f"{path}.candidates[{candidate_index}]", "候选项必须是对象")
                continue
            key = candidate.get("key")
            content = _text(candidate.get("content", ""), f"{path}.candidates[{candidate_index}].content", details)
            if not isinstance(key, str) or not re.fullmatch(r"[A-Z]", key):
                _error(details, f"{path}.candidates[{candidate_index}].key", "必须是单个大写字母")
                continue
            if key in candidate_keys:
                _error(details, f"{path}.candidates[{candidate_index}].key", "候选项键重复")
            candidate_keys.add(key)
            normalized_candidates.append({**candidate, "key": key, "content": content})
        unit["candidates"] = normalized_candidates
        questions = unit.get("questions", [])
        if not isinstance(questions, list) or not questions:
            _error(details, f"{path}.questions", "至少需要一道题")
            questions = []
        normalized_questions: list[dict[str, Any]] = []
        for question_index, raw_question in enumerate(questions):
            question_path = f"{path}.questions[{question_index}]"
            if not isinstance(raw_question, dict):
                _error(details, question_path, "题目必须是对象")
                continue
            question = dict(raw_question)
            question_key = _key(question.get("questionKey"), f"{question_path}.questionKey", details)
            if question_key in question_keys:
                _error(details, f"{question_path}.questionKey", "题目 ID 重复")
            question_keys.add(question_key)
            _text(question.get("stem", ""), f"{question_path}.stem", details, required=False)
            if question.get("stemBlocks") is not None:
                question["stemBlocks"] = _normalize_blocks(
                    question.get("stemBlocks"),
                    f"{question_path}.stemBlocks",
                    details,
                )
                for block in question["stemBlocks"]:
                    if block.get("type") in {"image", "audio"} and block.get("assetId") not in assets:
                        _error(details, f"{question_path}.stemBlocks", f"引用了不存在的资源 {block.get('assetId')}")
            if question.get("type") != "single_choice":
                _error(details, f"{question_path}.type", "v1 仅支持 single_choice")
            score = question.get("score")
            if not isinstance(score, (int, float)) or score < 0:
                _error(details, f"{question_path}.score", "分值必须是非负数字")
            options = question.get("options")
            if not options and normalized_candidates:
                options = normalized_candidates
            if not isinstance(options, list) or not options:
                _error(details, f"{question_path}.options", "必须包含选项或使用单元候选项")
                options = []
            option_keys: set[str] = set()
            normalized_options: list[dict[str, Any]] = []
            for option_index, raw_option in enumerate(options):
                option_path = f"{question_path}.options[{option_index}]"
                if not isinstance(raw_option, dict):
                    _error(details, option_path, "选项必须是对象")
                    continue
                option_key = raw_option.get("key")
                if not isinstance(option_key, str) or not re.fullmatch(r"[A-Z]", option_key):
                    _error(details, f"{option_path}.key", "必须是单个大写字母")
                    continue
                if option_key in option_keys:
                    _error(details, f"{option_path}.key", "选项键重复")
                option_keys.add(option_key)
                normalized_options.append(
                    {
                        **raw_option,
                        "key": option_key,
                        "content": _text(raw_option.get("content", ""), f"{option_path}.content", details),
                    }
                )
                if raw_option.get("contentBlocks") is not None:
                    normalized_options[-1]["contentBlocks"] = _normalize_blocks(
                        raw_option.get("contentBlocks"),
                        f"{option_path}.contentBlocks",
                        details,
                    )
                    for block in normalized_options[-1]["contentBlocks"]:
                        if block.get("type") in {"image", "audio"} and block.get("assetId") not in assets:
                            _error(details, f"{option_path}.contentBlocks", f"引用了不存在的资源 {block.get('assetId')}")
            answer = answer_map.get(question_key)
            if not isinstance(answer, dict):
                _error(details, f"answers.{question_key}", "缺少标准答案")
                answer = {}
            correct = answer.get("correctOption")
            if correct not in option_keys:
                _error(details, f"answers.{question_key}.correctOption", "答案必须对应题目选项")
            question["options"] = normalized_options
            question["answerData"] = answer
            question["contentHash"] = _question_hash(unit, question, answer)
            normalized_questions.append(question)
            if labels and isinstance(labels.get("labels"), dict) and question_key in labels["labels"]:
                label = labels["labels"][question_key]
                if isinstance(label, dict):
                    label["questionContentHash"] = label.get("questionContentHash", "")
        unit["questions"] = normalized_questions
        if 'fixed_slots' in unit or 'fixedSlots' in unit:
            slots = unit.get('fixed_slots', unit.get('fixedSlots'))
            numbers = [q['number'] for q in normalized_questions]
            valid = isinstance(slots, list)
            seen_questions, seen_fixed = [], []
            for slot in slots if isinstance(slots, list) else []:
                if not isinstance(slot, dict):
                    valid = False
                elif slot.get('type') == 'question' and type(slot.get('number')) is int and slot['number'] in numbers:
                    seen_questions.append(slot['number'])
                elif slot.get('type') == 'fixed' and slot.get('label') in candidate_keys:
                    seen_fixed.append(slot['label'])
                else:
                    valid = False
            if slots and (sorted(seen_questions) != sorted(numbers) or len(set(seen_fixed)) != len(seen_fixed)):
                valid = False
            if not valid:
                _error(details, f'{path}.fixed_slots', '固定段位置必须包含每道题且不重复，固定字母必须对应候选')
            else:
                unit['fixed_slots'] = slots
        normalized_units.append(unit)
    return {
        **paper,
        "paperKey": paper_key,
        "year": year,
        "units": normalized_units,
        "answers": answer_map,
        "labels": labels or {},
    }


def _validate_pack_assets(
    archive: zipfile.ZipFile,
    member_names: set[str],
    raw_assets: Any,
    details: list[dict[str, str]],
) -> dict[str, dict[str, Any]]:
    assets: dict[str, dict[str, Any]] = {}
    if raw_assets is None:
        return assets
    if not isinstance(raw_assets, list):
        _error(details, "bank.assets", "必须是数组")
        return assets
    for index, item in enumerate(raw_assets):
        path = f"bank.assets[{index}]"
        if not isinstance(item, dict):
            _error(details, path, "必须是对象")
            continue
        asset_id = _key(item.get("assetId"), f"{path}.assetId", details)
        if asset_id in assets:
            _error(details, f"{path}.assetId", "资源 ID 重复")
            continue
        asset_path = item.get("path")
        if not isinstance(asset_path, str) or not asset_path:
            _error(details, f"{path}.path", "必须填写资源路径")
            continue
        try:
            asset_path = _safe_member(asset_path)
        except ValueError as error:
            _error(details, f"{path}.path", str(error))
            continue
        if not asset_path.startswith("assets/"):
            _error(details, f"{path}.path", "资源必须位于 assets/ 目录")
            continue
        if asset_path not in member_names:
            _error(details, f"{path}.path", "资源文件不存在")
            continue
        media_type = item.get("mediaType")
        if media_type not in ALLOWED_ASSET_TYPES:
            _error(details, f"{path}.mediaType", "不支持的媒体类型")
            continue
        if PurePosixPath(asset_path).suffix.lower() not in ALLOWED_ASSET_EXTENSIONS:
            _error(details, f"{path}.path", "资源扩展名不允许")
            continue
        try:
            data = _read_member(archive, asset_path, limit=100 * 1024 * 1024)
        except ValueError as error:
            _error(details, f"{path}.path", str(error))
            continue
        expected_size = item.get("size")
        if isinstance(expected_size, int) and expected_size >= 0 and expected_size != len(data):
            _error(details, f"{path}.size", "文件大小不匹配")
        actual_sha = hashlib.sha256(data).hexdigest()
        declared_sha = item.get("sha256")
        if isinstance(declared_sha, str) and declared_sha:
            if not re.fullmatch(r"[0-9a-fA-F]{64}", declared_sha):
                _error(details, f"{path}.sha256", "SHA-256 格式不正确")
            elif actual_sha.lower() != declared_sha.lower():
                _error(details, f"{path}.sha256", "文件校验和不匹配")
        if not _validate_asset_signature(media_type, data):
            _error(details, f"{path}.mediaType", "文件头与声明的媒体类型不匹配")
        assets[asset_id] = {
            "assetId": asset_id,
            "path": asset_path,
            "mediaType": media_type,
            "size": len(data),
            "sha256": actual_sha,
            "label": str(item.get("label") or ""),
            "originalName": str(item.get("originalName") or ""),
        }
    return assets


def _validate_pack_manifest(manifest: Any, details: list[dict[str, str]]) -> None:
    if not isinstance(manifest, dict):
        _error(details, "manifest", "必须是对象")
        return
    if manifest.get("format") != PACK_FORMAT:
        _error(details, "manifest.format", f"必须为 {PACK_FORMAT}")
    if manifest.get("version") != PACK_VERSION:
        _error(details, "manifest.version", f"仅支持版本 {PACK_VERSION}")
    _key(manifest.get("packageId"), "manifest.packageId", details)
    content_version = manifest.get("contentVersion")
    if not isinstance(content_version, str) or not SEMVER_RE.fullmatch(content_version):
        _error(details, "manifest.contentVersion", "必须是语义化版本号")
    _text(manifest.get("title", ""), "manifest.title", details)
    _text(manifest.get("subject", ""), "manifest.subject", details, required=False)
    _text(manifest.get("publisher", ""), "manifest.publisher", details, required=False)
    if "source" in manifest and not isinstance(manifest.get("source"), dict):
        _error(details, "manifest.source", "必须是对象")


def _load_subjective_items(
    archive: zipfile.ZipFile,
    member_names: set[str],
    rows: Any,
    path_label: str,
    details: list[dict[str, str]],
) -> list[dict[str, Any]]:
    if rows is None:
        return []
    if not isinstance(rows, list):
        _error(details, path_label, "必须是数组")
        return []
    from . import subjective

    sections: list[dict[str, Any]] = []
    image_media = {".png": "image/png", ".jpg": "image/jpeg", ".jpeg": "image/jpeg", ".webp": "image/webp", ".gif": "image/gif"}
    for index, raw in enumerate(rows):
        item_path = f"{path_label}[{index}]"
        if not isinstance(raw, dict):
            _error(details, item_path, "必须是对象")
            continue
        item = dict(raw)
        image_path = str(item.pop("imagePath", "") or "").strip()
        if image_path:
            try:
                image_path = _safe_member(image_path)
            except ValueError as error:
                _error(details, f"{item_path}.imagePath", str(error))
                continue
            if image_path not in member_names:
                _error(details, f"{item_path}.imagePath", "主观题配图不存在")
                continue
            try:
                data = _read_member(archive, image_path, limit=5 * 1024 * 1024 + 1)
            except ValueError as error:
                _error(details, f"{item_path}.imagePath", str(error))
                continue
            if len(data) > 5 * 1024 * 1024:
                _error(details, f"{item_path}.imagePath", "主观题配图不能超过 5 MB")
                continue
            mime = image_media.get(PurePosixPath(image_path).suffix.lower())
            if not mime or not _validate_asset_signature(mime, data):
                _error(details, f"{item_path}.imagePath", "主观题配图格式或内容无效")
                continue
            item["image_data_url"] = f"data:{mime};base64,{base64.b64encode(data).decode('ascii')}"
        try:
            normalized = subjective._normalize_package_section(item)
        except Exception as error:  # noqa: BLE001
            _error(details, item_path, str(error))
            continue
        sections.append({
            "kind": "subjective",
            "type": normalized["kind"],
            "subtype": str(raw.get("subtype") or ""),
            "title": normalized["title"],
            "sequence": normalized["sequence"],
            "external_id": normalized["external_id"],
            "prompt": normalized["prompt"],
            "requirements": normalized["requirements"],
            "reference_answer": normalized["reference_answer"],
            "rubric": normalized["rubric"],
            "max_score": normalized["max_score"],
            "min_words": normalized["min_words"],
            "max_words": normalized["max_words"],
            "image_data_url": normalized["image_data_url"],
            "image_note": normalized["image_note"],
        })
    return sections


def load_bank_pack(path: Path) -> dict[str, Any]:
    if path.stat().st_size > MAX_PACKAGE_BYTES:
        raise BankPackError([{"path": "file", "reason": "题库包文件超过 2 GiB"}])
    if not zipfile.is_zipfile(path):
        raise BankPackError([{"path": "file", "reason": "不是有效的 zip 题库包"}])
    details: list[dict[str, str]] = []
    try:
        with zipfile.ZipFile(path) as archive:
            infos = archive.infolist()
            if len(infos) > MAX_FILES:
                _error(details, "archive", "文件数量超过 1000")
            total_size = 0
            member_names: set[str] = set()
            for info in infos:
                if info.is_dir():
                    continue
                try:
                    name = _safe_member(info.filename)
                except ValueError as error:
                    _error(details, f"archive.{info.filename}", str(error))
                    continue
                if name in member_names:
                    _error(details, f"archive.{name}", "压缩包路径重复")
                member_names.add(name)
                total_size += info.file_size
                if info.flag_bits & 0x1:
                    _error(details, f"archive.{name}", "不允许加密 ZIP")
                if info.compress_size and info.file_size / info.compress_size > 100:
                    _error(details, f"archive.{name}", "压缩比过高")
            if total_size > MAX_UNPACKED_BYTES:
                _error(details, "archive", "解压后总大小超过 4 GiB")
            if "manifest.json" not in member_names:
                _error(details, "manifest.json", "缺少 manifest.json")
            if "bank.json" not in member_names:
                _error(details, "bank.json", "缺少 bank.json")
            if details:
                raise BankPackError(details)
            manifest = _read_json(archive, "manifest.json")
            bank = _read_json(archive, "bank.json")
            _validate_pack_manifest(manifest, details)
            if not isinstance(bank, dict):
                _error(details, "bank.json", "必须是对象")
                bank = {}
            raw_papers = bank.get("papers")
            if not isinstance(raw_papers, list) or not raw_papers:
                _error(details, "bank.papers", "至少包含一套试卷")
                raw_papers = []
            assets = _validate_pack_assets(archive, member_names, bank.get("assets"), details)
            package_papers: list[dict[str, Any]] = []
            seen_paper_keys: set[str] = set()
            for index, raw_paper in enumerate(raw_papers):
                paper_path = f"bank.papers[{index}]"
                if not isinstance(raw_paper, dict):
                    _error(details, paper_path, "必须是对象")
                    continue
                paper_key = raw_paper.get("paperKey")
                if not isinstance(paper_key, str) or not paper_key.strip():
                    _error(details, f"{paper_path}.paperKey", "必须填写试卷标识")
                    continue
                if paper_key in seen_paper_keys:
                    _error(details, f"{paper_path}.paperKey", "试卷 ID 重复")
                    continue
                seen_paper_keys.add(paper_key)
                answers = raw_paper.get("answers")
                if not isinstance(answers, dict):
                    answers = {}
                labels = raw_paper.get("labels")
                paper_body = {key: value for key, value in raw_paper.items() if key not in {"answers", "labels", "subjective"}}
                normalized = _validate_paper(
                    paper_body,
                    {"paperKey": paper_key, "year": raw_paper.get("year")},
                    {"answers": answers},
                    labels if isinstance(labels, dict) else None,
                    assets,
                    details,
                )
                normalized["subjective"] = _load_subjective_items(
                    archive,
                    member_names,
                    raw_paper.get("subjective"),
                    f"{paper_path}.subjective",
                    details,
                )
                package_papers.append(normalized)
            if details:
                raise BankPackError(details)
            return {
                "manifest": manifest,
                "papers": package_papers,
                "assets": assets,
                "source_path": str(path),
            }
    except BankPackError:
        raise
    except (OSError, zipfile.BadZipFile, KeyError) as error:
        raise BankPackError([{"path": "file", "reason": f"读取题库包失败：{error}"}]) from error
