"""Preview, asset extraction and transactional publishing for bank packages."""
from __future__ import annotations

import json
import re
import shutil
import zipfile
from pathlib import Path, PurePosixPath
from typing import Any

from ..config import QUESTION_BANK_DIR


def build_preview(
    connection: Any,
    package: dict[str, Any],
    *,
    profile_id: int = 1,
) -> dict[str, Any]:
    conflicts: list[dict[str, Any]] = []
    totals = {
        "papers": 0, "units": 0, "questions": 0, "assets": len(package.get("assets", {})),
        "subjective": 0, "translations": 0, "writing": 0,
    }
    for paper in package["papers"]:
        totals["papers"] += 1
        totals["units"] += len(paper["units"])
        totals["questions"] += sum(len(unit["questions"]) for unit in paper["units"])
        for item in paper.get("subjective", []):
            totals["subjective"] += 1
            item_type = str(item.get("type") or item.get("kind") or "")
            if item_type == "translation":
                totals["translations"] += 1
            elif item_type == "writing":
                totals["writing"] += 1
        existing = connection.execute(
            """
            SELECT id, year, title, external_key, content_version
            FROM papers
            WHERE profile_id = ? AND deleted_at IS NULL AND external_key = ?
            LIMIT 1
            """,
            (profile_id, paper["paperKey"]),
        ).fetchone()
        conflicts.append(
            {
                "paperKey": paper["paperKey"],
                "year": paper["year"],
                "title": paper.get("title", ""),
                "existing": dict(existing) if existing else None,
                "defaultAction": "replace_with_imported" if existing else "import",
            }
        )
    return {
        "packageId": package["manifest"]["packageId"],
        "contentVersion": package["manifest"]["contentVersion"],
        "title": package["manifest"]["title"],
        "publisher": package["manifest"]["publisher"],
        "hasAnswers": True,
        "hasAiLabels": any(bool(paper.get("labels")) for paper in package["papers"]),
        "hasSubjective": totals["subjective"] > 0,
        "totals": totals,
        "conflicts": conflicts,
    }


def _paper_external_key(paper: dict[str, Any]) -> str:
    return paper["paperKey"]


def _unit_external_key(paper: dict[str, Any], unit: dict[str, Any]) -> str:
    return unit["unitKey"]


def _question_external_key(question: dict[str, Any]) -> str:
    return question["questionKey"]


def _safe_package_dir(package_id: str, content_version: str) -> Path:
    safe_package = re.sub(r"[^A-Za-z0-9._-]+", "_", package_id)
    safe_version = re.sub(r"[^A-Za-z0-9._-]+", "_", content_version)
    return QUESTION_BANK_DIR / safe_package / safe_version


def _extract_assets(
    package: dict[str, Any],
    archive_path: Path,
) -> list[dict[str, Any]]:
    assets = package.get("assets", {})
    if not assets:
        return []
    target_root = _safe_package_dir(package["manifest"]["packageId"], package["manifest"]["contentVersion"])
    target_root.mkdir(parents=True, exist_ok=True)
    stored: list[dict[str, Any]] = []
    with zipfile.ZipFile(archive_path) as archive:
        for asset_id, asset in assets.items():
            relative = PurePosixPath(asset["path"])
            destination = (target_root / Path(*relative.parts)).resolve()
            if target_root.resolve() not in destination.parents:
                raise ValueError(f"资源路径越界：{asset['path']}")
            destination.parent.mkdir(parents=True, exist_ok=True)
            with archive.open(asset["path"], "r") as source, destination.open("wb") as target:
                shutil.copyfileobj(source, target)
            stored.append(
                {
                    **asset,
                    "assetId": asset_id,
                    "storedPath": str(destination),
                }
            )
    return stored


def _label_rows(
    connection: Any,
    question_id: int,
    label: dict[str, Any],
) -> tuple[bool, str]:
    existing = connection.execute(
        "SELECT locked, user_edited FROM question_ai_labels WHERE question_id = ?",
        (question_id,),
    ).fetchone()
    if existing and (existing["locked"] or existing["user_edited"]):
        return False, "本地标签已锁定或人工编辑"
    if not label.get("questionContentHash"):
        return False, "标签缺少题目内容哈希"
    locked = int(label.get("reviewStatus") == "locked")
    connection.execute(
        """
        INSERT INTO question_ai_labels
            (question_id, primary_skill, secondary_skills, trap_types,
             attention_points, vocabulary_demand, context_dependency,
             grammar_dependency, confidence, locked, user_edited,
             model_name, label_version, updated_at)
        VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, 0, ?, 1, CURRENT_TIMESTAMP)
        ON CONFLICT(question_id) DO UPDATE SET
            primary_skill = excluded.primary_skill,
            secondary_skills = excluded.secondary_skills,
            trap_types = excluded.trap_types,
            attention_points = excluded.attention_points,
            vocabulary_demand = excluded.vocabulary_demand,
            context_dependency = excluded.context_dependency,
            grammar_dependency = excluded.grammar_dependency,
            confidence = excluded.confidence,
            locked = excluded.locked,
            model_name = excluded.model_name,
            label_version = question_ai_labels.label_version + 1,
            updated_at = CURRENT_TIMESTAMP
        """,
        (
            question_id,
            str(label.get("primarySkill", "")),
            json.dumps(label.get("secondarySkills", []), ensure_ascii=False),
            json.dumps(label.get("trapTypes", []), ensure_ascii=False),
            json.dumps(label.get("attentionPoints", []), ensure_ascii=False),
            label.get("vocabularyDemand", "medium"),
            label.get("contextDependency", "medium"),
            label.get("grammarDependency", "medium"),
            float(label.get("confidence", 0) or 0),
            locked,
            str(label.get("source", "bank-pack")),
        ),
    )
    return True, "已导入"


def publish_package(
    connection: Any,
    package: dict[str, Any],
    archive_path: Path,
    resolutions: dict[str, str],
    *,
    import_ai_labels: bool = True,
    profile_id: int = 1,
) -> dict[str, Any]:
    extracted_assets = _extract_assets(package, archive_path)
    from .content_guard import CONTENT_REVISION, PROTECTED_UNIT_DIGESTS, validate_protected_units
    validate_protected_units(package)
    manifest = package["manifest"]
    package_id = manifest["packageId"]
    content_version = manifest["contentVersion"]
    paper_results: list[dict[str, Any]] = []
    imported_questions = 0
    skipped_papers = 0
    label_imported = 0
    label_skipped = 0
    subjective_created = 0
    subjective_updated = 0
    for paper in package["papers"]:
        paper_key = _paper_external_key(paper)
        existing = connection.execute(
            """
            SELECT * FROM papers
            WHERE profile_id = ? AND deleted_at IS NULL AND external_key = ?
            LIMIT 1
            """,
            (profile_id, paper_key),
        ).fetchone()
        action = resolutions.get(paper_key, "replace_with_imported" if existing else "import")
        if existing and action == "keep_existing":
            skipped_papers += 1
            paper_results.append(
                {
                    "paperKey": paper_key,
                    "paperId": int(existing["id"]),
                    "action": action,
                    "questionCount": 0,
                }
            )
            continue
        if action not in {"import", "replace_with_imported"}:
            raise ValueError(f"{paper_key} 的冲突处理动作无效：{action}")
        if existing:
            paper_id = existing["id"]
            connection.execute(
                """
                UPDATE papers
                SET profile_id = ?, subject = ?, title = ?, source_file = ?,
                    status = 'published', external_key = ?, package_id = ?,
                    content_version = ?, source_metadata = ?, updated_at = CURRENT_TIMESTAMP
                WHERE id = ?
                """,
                (
                    profile_id,
                    paper.get("subject", manifest.get("subject", "")),
                    paper["title"],
                    manifest.get("source", {}).get("description", ""),
                    paper_key,
                    package_id,
                    content_version,
                    json.dumps(manifest.get("source", {}), ensure_ascii=False),
                    paper_id,
                ),
            )
        else:
            cursor = connection.execute(
                """
                INSERT INTO papers
                    (profile_id, year, subject, title, source_file, status, external_key,
                     package_id, content_version, source_metadata)
                VALUES (?, ?, ?, ?, ?, 'published', ?, ?, ?, ?)
                """,
                (
                    profile_id,
                    paper["year"],
                    paper.get("subject", manifest.get("subject", "")),
                    paper["title"],
                    manifest.get("source", {}).get("description", ""),
                    paper_key,
                    package_id,
                    content_version,
                    json.dumps(manifest.get("source", {}), ensure_ascii=False),
                ),
            )
            paper_id = cursor.lastrowid
        question_id_by_key: dict[str, int] = {}
        question_hash_by_key: dict[str, str] = {}
        imported_unit_keys: set[str] = set()
        imported_question_keys: set[str] = set()
        for unit in paper["units"]:
            unit_key = _unit_external_key(paper, unit)
            imported_unit_keys.add(unit_key)
            unit_row = connection.execute(
                "SELECT * FROM units WHERE paper_id = ? AND (external_key = ? OR sequence = ?)",
                (paper_id, unit_key, unit["sequence"]),
            ).fetchone()
            shared_data = {
                "directions": unit.get("instructions", ""),
                "candidates": {item["key"]: item["content"] for item in unit.get("candidates", [])},
                "content_blocks": unit.get("contentBlocks", []),
                "content_package_id": package_id,
                "content_version": content_version,
            }
            previous_shared = json.loads(unit_row['shared_data'] or '{}') if unit_row else {}
            if 'label_review_versions' in previous_shared:
                shared_data['label_review_versions'] = previous_shared['label_review_versions']
            if unit_key in PROTECTED_UNIT_DIGESTS:
                shared_data['content_revision'] = CONTENT_REVISION
            if 'fixed_slots' in unit or 'fixedSlots' in unit:
                shared_data['fixed_slots'] = unit.get('fixed_slots', unit.get('fixedSlots'))
            if unit_row:
                unit_id = unit_row["id"]
                connection.execute(
                    """
                    UPDATE units
                    SET unit_type = ?, subtype = ?, title = ?, sequence = ?,
                        passage = ?, shared_data = ?, external_key = ?,
                        updated_at = CURRENT_TIMESTAMP
                    WHERE id = ?
                    """,
                    (
                        unit["type"],
                        unit.get("subtype"),
                        unit["title"],
                        unit["sequence"],
                        unit["passageText"],
                        json.dumps(shared_data, ensure_ascii=False),
                        unit_key,
                        unit_id,
                    ),
                )
            else:
                cursor = connection.execute(
                    """
                    INSERT INTO units
                        (paper_id, unit_type, subtype, title, sequence, passage,
                         shared_data, external_key)
                    VALUES (?, ?, ?, ?, ?, ?, ?, ?)
                    """,
                    (
                        paper_id,
                        unit["type"],
                        unit.get("subtype"),
                        unit["title"],
                        unit["sequence"],
                        unit["passageText"],
                        json.dumps(shared_data, ensure_ascii=False),
                        unit_key,
                    ),
                )
                unit_id = cursor.lastrowid
            for question_sequence, question in enumerate(unit["questions"], 1):
                question_key = _question_external_key(question)
                imported_question_keys.add(question_key)
                q_row = connection.execute(
                    "SELECT * FROM questions WHERE unit_id = ? AND (external_key = ? OR number = ?)",
                    (unit_id, question_key, question["number"]),
                ).fetchone()
                stem_blocks = question.get("stemBlocks", [])
                metadata = dict(question.get("metadata", {}))
                if stem_blocks:
                    metadata["content_blocks"] = stem_blocks
                answer_data = question["answerData"]
                answer = answer_data["correctOption"]
                if q_row:
                    question_id = q_row["id"]
                    connection.execute(
                        """
                        UPDATE questions
                        SET number = ?, stem = ?, question_type = ?, answer = ?,
                            score = ?, sequence = ?, metadata = ?,
                            external_key = ?, content_hash = ?
                        WHERE id = ?
                        """,
                        (
                            question["number"],
                            question.get("stem", ""),
                            question["type"],
                            answer,
                            answer_data.get("score", question.get("score", 0)),
                            question_sequence,
                            json.dumps(metadata, ensure_ascii=False),
                            question_key,
                            question["contentHash"],
                            question_id,
                        ),
                    )
                else:
                    cursor = connection.execute(
                        """
                        INSERT INTO questions
                            (unit_id, number, stem, question_type, answer, score,
                             sequence, metadata, external_key, content_hash)
                        VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
                        """,
                        (
                            unit_id,
                            question["number"],
                            question.get("stem", ""),
                            question["type"],
                            answer,
                            answer_data.get("score", question.get("score", 0)),
                            question_sequence,
                            json.dumps(metadata, ensure_ascii=False),
                            question_key,
                            question["contentHash"],
                        ),
                    )
                    question_id = cursor.lastrowid
                question_id_by_key[question_key] = question_id
                question_hash_by_key[question_key] = question["contentHash"]
                imported_option_keys = [option["key"] for option in question["options"]]
                for option_sequence, option in enumerate(question["options"], 1):
                    option_row = connection.execute(
                        "SELECT id FROM options WHERE question_id = ? AND stable_key = ?",
                        (question_id, option["key"]),
                    ).fetchone()
                    option_metadata = {}
                    if option.get("contentBlocks"):
                        option_metadata["content_blocks"] = option["contentBlocks"]
                    option_payload = (
                        json.dumps(option_metadata, ensure_ascii=False),
                        question_id,
                        option["key"],
                        option["key"],
                        option["content"],
                        option_sequence,
                    )
                    if option_row:
                        connection.execute(
                            """
                            UPDATE options
                            SET original_label = ?, content = ?, sequence = ?, metadata = ?
                            WHERE id = ?
                            """,
                            (
                                option["key"],
                                option["content"],
                                option_sequence,
                                option_payload[0],
                                option_row["id"],
                            ),
                        )
                    else:
                        connection.execute(
                            """
                            INSERT INTO options
                                (question_id, stable_key, original_label, content, sequence, metadata)
                            VALUES (?, ?, ?, ?, ?, ?)
                            """,
                            (
                                question_id,
                                option["key"],
                                option["key"],
                                option["content"],
                                option_sequence,
                                option_payload[0],
                            ),
                        )
                if imported_option_keys:
                    connection.execute(
                        f"""
                        DELETE FROM options
                        WHERE question_id = ?
                          AND stable_key NOT IN ({','.join('?' for _ in imported_option_keys)})
                        """,
                        (question_id, *imported_option_keys),
                    )
        if import_ai_labels:
            labels = paper.get("labels", {}).get("labels", {})
            if isinstance(labels, dict):
                for question_key, label in labels.items():
                    question_id = question_id_by_key.get(question_key)
                    if (
                        not question_id
                        or not isinstance(label, dict)
                        or label.get("questionContentHash") != question_hash_by_key.get(question_key)
                    ):
                        label_skipped += 1
                        continue
                    imported, _ = _label_rows(connection, question_id, label)
                    if imported:
                        label_imported += 1
                    else:
                        label_skipped += 1
        subjective_sections = paper.get("subjective", []) if isinstance(paper.get("subjective"), list) else []
        if subjective_sections:
            from . import subjective

            subjective_result = subjective.import_paper_package(
                connection, paper_id=int(paper_id), sections=subjective_sections, commit=False
            )
            subjective_created += int(subjective_result.get("created", 0) or 0)
            subjective_updated += int(subjective_result.get("updated", 0) or 0)
        revision_summary = {
            "paperKey": paper_key,
            "action": action,
            "questionCount": len(imported_question_keys),
            "preservedExistingPaper": bool(existing),
        }
        connection.execute(
            """
            INSERT INTO question_bank_revisions
                (package_id, content_version, paper_external_key, action, summary)
            VALUES (?, ?, ?, ?, ?)
            """,
            (
                package_id,
                content_version,
                paper_key,
                action,
                json.dumps(revision_summary, ensure_ascii=False),
            ),
        )
        paper_results.append(
            {
                "paperKey": paper_key,
                "paperId": int(paper_id),
                "action": action,
                "questionCount": len(imported_question_keys),
                "subjectiveCount": len(subjective_sections),
                "preservedExistingPaper": bool(existing),
            }
        )
    for asset in extracted_assets:
        connection.execute(
            """
            INSERT INTO question_bank_assets
                (package_id, content_version, asset_id, stored_path, media_type, sha256, metadata)
            VALUES (?, ?, ?, ?, ?, ?, ?)
            ON CONFLICT(package_id, content_version, asset_id) DO UPDATE SET
                stored_path = excluded.stored_path,
                media_type = excluded.media_type,
                sha256 = excluded.sha256,
                metadata = excluded.metadata
            """,
            (
                package_id,
                content_version,
                asset["assetId"],
                asset["storedPath"],
                asset["mediaType"],
                asset["sha256"],
                json.dumps(asset, ensure_ascii=False),
            ),
        )
    connection.execute(
        """
        INSERT INTO question_bank_packages
            (package_id, content_version, title, publisher, manifest_data, source_file, status)
        VALUES (?, ?, ?, ?, ?, ?, 'published')
        ON CONFLICT(package_id, content_version) DO UPDATE SET
            title = excluded.title,
            publisher = excluded.publisher,
            manifest_data = excluded.manifest_data,
            source_file = excluded.source_file,
            status = 'published',
            updated_at = CURRENT_TIMESTAMP
        """,
        (
            package_id,
            content_version,
            manifest["title"],
            manifest["publisher"],
            json.dumps(manifest, ensure_ascii=False),
            str(package["source_path"]),
        ),
    )
    return {
        "packageId": package_id,
        "contentVersion": content_version,
        "papers": paper_results,
        "skippedPapers": skipped_papers,
        "labelsImported": label_imported,
        "labelsSkipped": label_skipped,
        "assetsImported": len(extracted_assets),
        "subjectiveCreated": subjective_created,
        "subjectiveUpdated": subjective_updated,
    }
