"""Export a published question bank into the `.zip` bank package format."""
from __future__ import annotations

import hashlib
import io
import json
import zipfile
from datetime import datetime
from pathlib import Path
from typing import Any

from ..config import SUBJECTIVE_IMAGE_DIR
from .bank_pack_format import PACK_FORMAT, PACK_VERSION


def _blocks_from_unit(row: Any) -> list[dict[str, Any]]:
    shared = {}
    try:
        shared = json.loads(row["shared_data"] or "{}")
    except json.JSONDecodeError:
        pass
    blocks = shared.get("content_blocks")
    if isinstance(blocks, list) and blocks:
        return blocks
    paragraphs = str(row["passage"] or "").split("\n\n")
    return [
        {"blockKey": f"p{index}", "type": "paragraph", "text": text}
        for index, text in enumerate(paragraphs, 1)
        if text
    ]


def _remap_asset_blocks(value: Any, mapping: dict[str, str]) -> Any:
    if isinstance(value, list):
        return [_remap_asset_blocks(item, mapping) for item in value]
    if isinstance(value, dict):
        result = {key: _remap_asset_blocks(item, mapping) for key, item in value.items()}
        if "assetId" in result and result["assetId"] in mapping:
            result["assetId"] = mapping[result["assetId"]]
        return result
    return value


def export_package(
    connection: Any,
    *,
    years: list[int] | None = None,
    include_answers: bool = True,
    include_labels: bool = False,
    profile_id: int | None = None,
) -> tuple[bytes, str]:
    query = "SELECT * FROM papers WHERE status = 'published' AND deleted_at IS NULL"
    params: list[Any] = []
    if profile_id is not None:
        query += " AND profile_id = ?"
        params.append(profile_id)
    if years:
        query += f" AND year IN ({','.join('?' for _ in years)})"
        params.extend(years)
    papers = connection.execute(query + " ORDER BY year", params).fetchall()
    if not papers:
        raise ValueError("没有可导出的正式题库")
    package_suffix = "-".join(str(row["year"]) for row in papers)
    package_id = f"local.english-practice.export.{datetime.now().strftime('%Y%m%d%H%M%S')}"
    bank_papers: list[dict[str, Any]] = []
    subjective_files: dict[str, bytes] = {}
    has_subjective = False
    asset_payloads: dict[str, tuple[dict[str, Any], bytes]] = {}

    def register_assets(value: Any, package_id_hint: str, version_hint: str, paper_key: str, mapping: dict[str, str]) -> None:
        if isinstance(value, list):
            for item in value:
                register_assets(item, package_id_hint, version_hint, paper_key, mapping)
            return
        if not isinstance(value, dict):
            return
        asset_id = value.get("assetId")
        if isinstance(asset_id, str) and asset_id not in mapping:
            asset_row = connection.execute(
                """
                SELECT asset_id, stored_path, media_type, sha256, metadata
                FROM question_bank_assets
                WHERE asset_id = ?
                  AND (? = '' OR package_id = ?)
                  AND (? = '' OR content_version = ?)
                ORDER BY id DESC LIMIT 1
                """,
                (asset_id, package_id_hint, package_id_hint, version_hint, version_hint),
            ).fetchone()
            if asset_row and Path(asset_row["stored_path"]).is_file():
                new_id = f"{paper_key}.{asset_id}"
                if len(new_id) > 190:
                    new_id = f"{paper_key[:120]}.asset.{hashlib.sha256(new_id.encode()).hexdigest()[:24]}"
                mapping[asset_id] = new_id
                original_path = Path(asset_row["stored_path"])
                extension = original_path.suffix.lower() or ".bin"
                file_token = hashlib.sha256(new_id.encode()).hexdigest()[:24]
                asset_path = f"assets/{'audio' if asset_row['media_type'].startswith('audio/') else 'images'}/{file_token}{extension}"
                asset_metadata = json.loads(asset_row["metadata"] or "{}")
                asset_data = original_path.read_bytes()
                asset_payloads[new_id] = (
                    {
                        **asset_metadata,
                        "assetId": new_id,
                        "path": asset_path,
                        "mediaType": asset_row["media_type"],
                        "sha256": asset_row["sha256"],
                        "size": len(asset_data),
                    },
                    asset_data,
                )
        for child in value.values():
            register_assets(child, package_id_hint, version_hint, paper_key, mapping)

    for paper_row in papers:
        paper_key = paper_row["external_key"] or f"local.english-practice.{paper_row['year']}"
        paper_data = {
            "paperKey": paper_key,
            "year": paper_row["year"],
            "title": paper_row["title"],
            "subject": paper_row["subject"],
            "examType": paper_row["exam_type"] if "exam_type" in paper_row.keys() else "",
            "examMonth": paper_row["exam_month"] if "exam_month" in paper_row.keys() else 0,
            "setNumber": paper_row["set_number"] if "set_number" in paper_row.keys() else 1,
            "units": [],
        }
        answers: dict[str, Any] = {}
        labels: dict[str, Any] = {}
        paper_asset_mapping: dict[str, str] = {}
        units = connection.execute(
            "SELECT * FROM units WHERE paper_id = ? ORDER BY sequence",
            (paper_row["id"],),
        ).fetchall()
        for unit_row in units:
            unit_key = unit_row["external_key"] or f"{paper_key}.unit{unit_row['sequence']}"
            unit_data = {
                "unitKey": unit_key,
                "type": unit_row["unit_type"],
                "subtype": unit_row["subtype"],
                "title": unit_row["title"],
                "sequence": unit_row["sequence"],
                "passage": {"blocks": _blocks_from_unit(unit_row)},
                "questions": [],
            }
            try:
                shared = json.loads(unit_row["shared_data"] or "{}")
            except json.JSONDecodeError:
                shared = {}
            if shared.get("directions"):
                unit_data["instructions"] = shared["directions"]
            if 'fixed_slots' in shared or 'fixedSlots' in shared:
                unit_data['fixed_slots'] = shared.get('fixed_slots', shared.get('fixedSlots'))
            candidates = shared.get("candidates")
            if isinstance(candidates, dict):
                unit_data["candidates"] = [
                    {"key": key, "content": value}
                    for key, value in sorted(candidates.items())
                ]
            question_rows = connection.execute(
                "SELECT * FROM questions WHERE unit_id = ? ORDER BY sequence",
                (unit_row["id"],),
            ).fetchall()
            for question_row in question_rows:
                question_key = question_row["external_key"] or f"{paper_key}.q{question_row['number']:02d}"
                try:
                    metadata = json.loads(question_row["metadata"] or "{}")
                except json.JSONDecodeError:
                    metadata = {}
                question_data = {
                    "questionKey": question_key,
                    "number": question_row["number"],
                    "type": question_row["question_type"],
                    "stem": question_row["stem"],
                    "score": question_row["score"],
                    "options": [],
                }
                if metadata.get("content_blocks"):
                    question_data["stemBlocks"] = metadata["content_blocks"]
                option_rows = connection.execute(
                    "SELECT * FROM options WHERE question_id = ? ORDER BY sequence",
                    (question_row["id"],),
                ).fetchall()
                for option_row in option_rows:
                    option_data = {
                        "key": option_row["stable_key"],
                        "content": option_row["content"],
                    }
                    try:
                        option_metadata = json.loads(option_row["metadata"] or "{}")
                    except (KeyError, json.JSONDecodeError):
                        option_metadata = {}
                    if option_metadata.get("content_blocks"):
                        option_data["contentBlocks"] = option_metadata["content_blocks"]
                    question_data["options"].append(option_data)
                unit_data["questions"].append(question_data)
                if include_answers:
                    answers[question_key] = {
                        "correctOption": question_row["answer"],
                        "score": question_row["score"],
                    }
                if include_labels:
                    label_row = connection.execute(
                        "SELECT * FROM question_ai_labels WHERE question_id = ?",
                        (question_row["id"],),
                    ).fetchone()
                    if label_row:
                        labels[question_key] = {
                            "questionContentHash": question_row["content_hash"] or "",
                            "primarySkill": label_row["primary_skill"],
                            "secondarySkills": json.loads(label_row["secondary_skills"] or "[]"),
                            "trapTypes": json.loads(label_row["trap_types"] or "[]"),
                            "attentionPoints": json.loads(label_row["attention_points"] or "[]"),
                            "vocabularyDemand": label_row["vocabulary_demand"],
                            "contextDependency": label_row["context_dependency"],
                            "grammarDependency": label_row["grammar_dependency"],
                            "confidence": label_row["confidence"],
                            "source": label_row["model_name"] or "local",
                            "reviewStatus": "locked" if label_row["locked"] else "unreviewed",
                        }
            register_assets(
                unit_data,
                shared.get("content_package_id", ""),
                shared.get("content_version", ""),
                paper_key,
                paper_asset_mapping,
            )
            unit_data = _remap_asset_blocks(unit_data, paper_asset_mapping)
            paper_data["units"].append(unit_data)
        subjective_rows = connection.execute(
            "SELECT * FROM subjective_questions WHERE paper_id = ? ORDER BY sequence, id",
            (paper_row["id"],),
        ).fetchall()
        subjective_items: list[dict[str, Any]] = []
        for subjective_row in subjective_rows:
            item = {
                "kind": subjective_row["kind"],
                "type": subjective_row["kind"],
                "subtype": "",
                "title": subjective_row["title"],
                "sequence": subjective_row["sequence"],
                "external_id": subjective_row["external_id"] or "",
                "prompt": subjective_row["prompt"] or "",
                "requirements": subjective_row["requirements"] or "",
                "reference_answer": (subjective_row["reference_answer"] or "") if include_answers else "",
                "rubric": (subjective_row["rubric"] or "") if include_answers else "",
                "max_score": subjective_row["max_score"],
                "min_words": subjective_row["min_words"],
                "max_words": subjective_row["max_words"],
                "image_note": subjective_row["image_note"] or "",
                "imagePath": "",
            }
            image_filename = subjective_row["image_filename"] or ""
            if image_filename:
                image_file = SUBJECTIVE_IMAGE_DIR / image_filename
                if image_file.is_file():
                    suffix = Path(image_filename).suffix.lower() or ".png"
                    token = hashlib.sha256(f"{paper_key}:{image_filename}".encode("utf-8")).hexdigest()[:16]
                    image_path = f"assets/subjective/{token}{suffix}"
                    item["imagePath"] = image_path
                    subjective_files[image_path] = image_file.read_bytes()
            subjective_items.append(item)
        has_subjective = has_subjective or bool(subjective_items)
        paper_record = {
            **paper_data,
            "answers": answers,
            "subjective": subjective_items,
        }
        if "session_group_key" in paper_row.keys() and paper_row["session_group_key"]:
            paper_record["sessionGroupKey"] = paper_row["session_group_key"]
        if include_labels and labels:
            paper_record["labels"] = {
                "paperKey": paper_key,
                "labelVersion": "1.0",
                "labels": labels,
            }
        bank_papers.append(paper_record)
    manifest = {
        "format": PACK_FORMAT,
        "version": PACK_VERSION,
        "packageId": package_id,
        "contentVersion": "1.0.0",
        "title": f"英语一站式题库 {package_suffix}",
        "subject": "考研英语（一）",
        "publisher": "英语一站式用户",
        "source": {
            "type": "local_export",
            "description": "从英语一站式本地题库导出",
        },
        "paperCount": len(bank_papers),
        "createdAt": datetime.now().isoformat(timespec="seconds"),
    }
    bank = {
        "papers": bank_papers,
        "assets": [metadata for metadata, _ in asset_payloads.values()],
    }
    buffer = io.BytesIO()
    with zipfile.ZipFile(buffer, "w", zipfile.ZIP_DEFLATED) as archive:
        archive.writestr("manifest.json", json.dumps(manifest, ensure_ascii=False, indent=2))
        archive.writestr("bank.json", json.dumps(bank, ensure_ascii=False, indent=2))
        for metadata, data in asset_payloads.values():
            archive.writestr(metadata["path"], data)
        for name, data in subjective_files.items():
            archive.writestr(name, data)
    return buffer.getvalue(), f"english-practice-{package_suffix}.zip"
