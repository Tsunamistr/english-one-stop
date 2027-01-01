"""AI extraction of whole exam papers into the unified paper-package format.

The extractor turns PDF/image exam pages into a manifest that shares the same
validation, preview and transactional import path as hand- or model-produced
packages. It never writes directly to the question bank.

Jobs and uploaded inputs are persisted so page refreshes and process restarts
can reconnect to the same job instead of spending another full recognition.
"""
from __future__ import annotations

import contextvars
import json
import re
import shutil
import threading
import time
import uuid
from concurrent.futures import ThreadPoolExecutor
from datetime import datetime, timedelta, timezone
from pathlib import Path
from typing import Any

import httpx

from .. import config, database
from ..api_errors import ApiError, choose
from ..database import connect
from . import subjective
from .paper_extract_models import (
    ALLOWED_ANSWER_SUFFIXES,
    ALLOWED_INPUT_SUFFIXES,
    ExtractionCancelled,
    ExtractionPage,
    JOB_TTL_SECONDS,
    MAX_ANSWER_BYTES,
    MAX_FILES,
    MAX_PAGES,
    MAX_UPLOAD_BYTES,
    THUMB_WIDTH,
    _TYPE_LABELS,
)
from .paper_extract_pages import (
    _build_pages,
    _docx_text,
    _extract_answer_text,
    _figure_candidate,
    _jpeg_data_url,
    _office_document_text,
    _page_full_url,
    _page_thumb_url,
    _render_pdf_page,
)
from .paper_extract_vision import (
    _call_json,
    _extract_manifest,
    _outline_text,
    _plan_outline,
    _prepare_section,
    _section_messages,
    _section_schema_instructions,
    _validate_plan,
)


_EXECUTOR = ThreadPoolExecutor(max_workers=2, thread_name_prefix="paper-extract")
_ACTIVE_JOBS: set[str] = set()
_ACTIVE_LOCK = threading.Lock()
_RUNTIME_CANCELLED: set[str] = set()

_STAGE_TEXT: dict[str, tuple[str, str]] = {
    "queued": ("Queued for recognition", "排队等待识别"),
    "resuming": ("Resuming after restart", "服务重启后继续识别"),
    "preparing_pages": ("Preparing exam pages", "正在准备试卷页面"),
    "preparing_page_file": ("Preparing page: {name}", "正在准备页面：{name}"),
    "analyzing_outline": ("Analysing paper structure ({pages} pages)", "正在分析试卷结构（{pages} 页）"),
    "extracting_section": ("Recognising {index}/{total}: {title}", "AI 正在识别 {index}/{total}：{title}"),
    "done": ("Recognition complete", "识别完成"),
    "failed": ("Recognition failed", "识别失败"),
    "cancelled": ("Recognition cancelled", "已取消"),
}


def _now() -> str:
    return datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")


def _parse_time(value: str | None) -> datetime | None:
    raw = str(value or "").strip()
    if not raw:
        return None
    try:
        return datetime.fromisoformat(raw.replace("Z", "+00:00"))
    except ValueError:
        return None


def _stage_label(code: str, params: dict[str, Any] | None = None) -> str:
    pair = _STAGE_TEXT.get(code or "")
    if not pair:
        return code or ""
    values = params if isinstance(params, dict) else {}
    try:
        return choose(pair[0].format(**values), pair[1].format(**values))
    except Exception:
        return choose(pair[0], pair[1])


def _json_load(value: Any, fallback: Any) -> Any:
    if value in (None, ""):
        return fallback
    if isinstance(value, (dict, list)):
        return value
    try:
        return json.loads(str(value))
    except Exception:
        return fallback


def _extractions_root() -> Path:
    return Path(config.DATA_DIR) / "extractions"


def _job_dir(job_id: str) -> Path:
    safe = re.sub(r"[^A-Za-z0-9_-]", "", str(job_id))
    return _extractions_root() / safe


def _row_dict(row: Any) -> dict[str, Any]:
    return dict(row) if row is not None else {}


def _public_job(row: Any) -> dict[str, Any]:
    data = _row_dict(row)
    input_entries = _json_load(data.get("input_files"), [])
    answer_entries = _json_load(data.get("answer_files"), [])
    stage_params = _json_load(data.get("stage_params"), {})
    warnings = _json_load(data.get("warnings"), [])
    result = _json_load(data.get("result"), None)
    error_code = str(data.get("error_code") or "")
    error_en = str(data.get("error_en") or "")
    error_zh = str(data.get("error_zh") or "")
    error_text = choose(error_en, error_zh) if (error_en or error_zh) else str(data.get("error") or "")
    payload: dict[str, Any] = {
        "id": data.get("id", ""),
        "status": data.get("status", "queued"),
        "stage": _stage_label(str(data.get("stage_code") or "queued"), stage_params),
        "stage_code": data.get("stage_code") or "queued",
        "stage_params": stage_params,
        "created_at": data.get("created_at") or "",
        "updated_at": data.get("updated_at") or "",
        "started_at": data.get("started_at"),
        "finished_at": data.get("finished_at"),
        "error": error_text,
        "error_code": error_code,
        "warnings": warnings if isinstance(warnings, list) else [],
        "result": result,
        "files": [entry.get("name", "") for entry in input_entries if isinstance(entry, dict)],
        "answer_files": [entry.get("name", "") for entry in answer_entries if isinstance(entry, dict)],
        "profile_id": data.get("profile_id"),
        "profile_name": data.get("profile_name") or "",
        "model_id": data.get("model_id") or "",
        "model_name": data.get("model_name") or "",
        "cancel_requested": bool(data.get("cancel_requested")),
    }
    if payload["status"] == "processing":
        started = _parse_time(payload.get("started_at"))
        if started is not None:
            payload["elapsed_seconds"] = round(max(0.0, (datetime.now(timezone.utc) - started).total_seconds()), 1)
    elif payload["status"] in {"ready", "failed", "cancelled"}:
        started = _parse_time(payload.get("started_at"))
        finished = _parse_time(payload.get("finished_at"))
        if started is not None and finished is not None:
            payload["elapsed_seconds"] = round(max(0.0, (finished - started).total_seconds()), 1)
    return payload


def _fetch_row(job_id: str) -> dict[str, Any] | None:
    connection = database.connect()
    try:
        row = connection.execute("SELECT * FROM paper_extraction_jobs WHERE id = ?", (str(job_id),)).fetchone()
        return _row_dict(row) if row is not None else None
    finally:
        connection.close()


def _snapshot(job_id: str) -> dict[str, Any] | None:
    row = _fetch_row(job_id)
    return _public_job(row) if row else None


def _update_job(job_id: str, **changes: Any) -> None:
    if not changes:
        return
    columns: list[str] = []
    values: list[Any] = []
    json_fields = {"stage_params", "warnings", "result", "input_files", "answer_files"}
    for key, value in changes.items():
        if key not in {
            "status", "stage", "stage_code", "stage_params", "started_at", "finished_at",
            "error", "error_code", "error_en", "error_zh", "warnings", "result",
            "input_files", "answer_files", "cancel_requested",
        }:
            continue
        columns.append(f"{key} = ?")
        if key in json_fields and value is not None:
            values.append(json.dumps(value, ensure_ascii=False))
        elif key == "cancel_requested":
            values.append(1 if value else 0)
        else:
            values.append(value)
    if not columns:
        return
    columns.append("updated_at = ?")
    values.append(_now())
    connection = database.connect()
    try:
        connection.execute(
            f"UPDATE paper_extraction_jobs SET {', '.join(columns)} WHERE id = ?",
            (*values, str(job_id)),
        )
        connection.commit()
    finally:
        connection.close()


def _set_stage(job_id: str, code: str, params: dict[str, Any] | None = None) -> None:
    _update_job(job_id, stage_code=code, stage_params=dict(params or {}), stage=code)


def _set_failed(job_id: str, code: str, english: str, chinese: str) -> None:
    _update_job(
        job_id,
        status="failed",
        stage_code="failed",
        stage_params={},
        stage="failed",
        error_code=code,
        error_en=english[:800],
        error_zh=chinese[:800],
        finished_at=_now(),
    )


def _submit_job(job_id: str) -> None:
    context = contextvars.copy_context()
    _EXECUTOR.submit(context.run, _run_job, job_id)


def _cleanup_resource_dir(path: Path) -> None:
    try:
        if path.exists():
            shutil.rmtree(path, ignore_errors=True)
    except Exception:
        pass


def _prune_jobs() -> None:
    cutoff = datetime.now(timezone.utc) - timedelta(seconds=JOB_TTL_SECONDS)
    connection = database.connect()
    try:
        rows = connection.execute(
            "SELECT id, finished_at FROM paper_extraction_jobs WHERE finished_at IS NOT NULL"
        ).fetchall()
        expired = []
        for row in rows:
            finished = _parse_time(row["finished_at"])
            if finished is not None and finished < cutoff:
                expired.append(str(row["id"]))
        if expired:
            for job_id in expired:
                _cleanup_resource_dir(_job_dir(job_id))
            connection.executemany("DELETE FROM paper_extraction_jobs WHERE id = ?", [(job_id,) for job_id in expired])
            connection.commit()
    finally:
        connection.close()


def _store_upload_entries(job_id: str, files: list[tuple[str, bytes]], answers: list[tuple[str, bytes]]) -> tuple[list[dict[str, str]], list[dict[str, str]]]:
    job_dir = _job_dir(job_id)
    _cleanup_resource_dir(job_dir)
    job_dir.mkdir(parents=True, exist_ok=True)

    def store(entries: list[tuple[str, bytes]], folder: str) -> list[dict[str, str]]:
        stored: list[dict[str, str]] = []
        for index, (name, data) in enumerate(entries):
            suffix = Path(name).suffix.lower()
            relative = f"{folder}/{index:02d}-{uuid.uuid4().hex[:8]}{suffix}"
            target = job_dir / relative
            target.parent.mkdir(parents=True, exist_ok=True)
            target.write_bytes(data)
            stored.append({"name": name, "path": relative})
        return stored

    return store(files, "inputs"), store(answers, "answers")


def _read_stored_entries(job_id: str, entries: Any) -> list[tuple[str, bytes]]:
    if not isinstance(entries, list) or not entries:
        return []
    root = _job_dir(job_id).resolve()
    loaded: list[tuple[str, bytes]] = []
    for entry in entries:
        if not isinstance(entry, dict):
            continue
        relative = str(entry.get("path") or "")
        candidate = (root / relative).resolve()
        if root not in candidate.parents or not candidate.is_file():
            raise ApiError(
                "extraction_inputs_missing",
                "The uploaded files for this recognition job are no longer available. Upload them again.",
                "该识别任务的上传文件已不存在，请重新上传。",
                status_code=404,
            )
        loaded.append((str(entry.get("name") or candidate.name), candidate.read_bytes()))
    return loaded


def start_extraction(
    connection: Any,
    files: list[tuple[str, bytes]],
    answer_files: list[tuple[str, bytes]] | None = None,
    *,
    profile_id: int | None = None,
    model_id: str | None = None,
) -> dict[str, Any]:
    """Validate uploads, resolve the vision model and persist an extraction job."""
    if not files:
        raise ApiError(
            "extraction_files_missing",
            "Choose a paper PDF or page images to recognise.",
            "请选择需要识别的试卷 PDF 或页面图片。",
        )
    if len(files) > MAX_FILES:
        raise ApiError(
            "extraction_too_many_files",
            f"You can upload at most {MAX_FILES} files at a time.",
            f"一次最多上传 {MAX_FILES} 个文件。",
            params={"max": MAX_FILES},
        )
    total = 0
    cleaned_files: list[tuple[str, bytes]] = []
    for filename, data in files:
        name = Path(filename or "upload").name
        suffix = Path(name).suffix.lower()
        if suffix not in ALLOWED_INPUT_SUFFIXES:
            raise ApiError(
                "extraction_unsupported_file",
                f"AI recognition supports PDF, PNG, JPG, WEBP and GIF: {name}",
                f"AI 识别仅支持 PDF、PNG、JPG、WEBP、GIF：{name}",
                params={"name": name},
            )
        if not data:
            raise ApiError(
                "extraction_file_empty",
                f"The file is empty: {name}",
                f"文件为空：{name}",
                params={"name": name},
            )
        total += len(data)
        if total > MAX_UPLOAD_BYTES:
            raise ApiError(
                "extraction_too_large",
                "The uploaded files exceed the 80 MB limit.",
                "上传文件总大小超过限制（80 MB）。",
                params={"max_mb": MAX_UPLOAD_BYTES // (1024 * 1024)},
            )
        cleaned_files.append((name, data))
    cleaned_answers: list[tuple[str, bytes]] = []
    answer_total = 0
    for filename, data in answer_files or []:
        if not data:
            continue
        name = Path(filename or "answer").name
        if Path(name).suffix.lower() not in ALLOWED_ANSWER_SUFFIXES:
            raise ApiError(
                "extraction_answer_unsupported",
                f"Answer attachments support PDF, DOC, DOCX and TXT: {name}",
                f"答案附件仅支持 PDF、DOC、DOCX、TXT：{name}",
                params={"name": name},
            )
        answer_total += len(data)
        if answer_total > MAX_ANSWER_BYTES:
            raise ApiError(
                "extraction_answer_too_large",
                "The answer attachments exceed the 20 MB limit.",
                "答案附件总大小超过限制（20 MB）。",
                params={"max_mb": MAX_ANSWER_BYTES // (1024 * 1024)},
            )
        cleaned_answers.append((name, data))

    try:
        model = subjective.resolve_ai_model(connection, profile_id, model_id)
    except Exception as error:
        detail_en = getattr(error, "english", None) or str(error)
        detail_zh = getattr(error, "chinese", None) or str(error)
        raise ApiError(
            "extraction_model_unavailable",
            f"Could not choose a model for recognition: {detail_en}",
            f"无法选择识别模型：{detail_zh}",
        ) from error

    _prune_jobs()
    job_id = uuid.uuid4().hex[:16]
    now = _now()
    input_entries, answer_entries = _store_upload_entries(job_id, cleaned_files, cleaned_answers)
    try:
        connection.execute(
            """
            INSERT INTO paper_extraction_jobs
                (id, status, stage, stage_code, stage_params, created_at, updated_at,
                 input_files, answer_files, profile_id, profile_name, model_id, model_name)
            VALUES (?, 'queued', 'queued', 'queued', '{}', ?, ?, ?, ?, ?, ?, ?, ?)
            """,
            (
                job_id,
                now,
                now,
                json.dumps(input_entries, ensure_ascii=False),
                json.dumps(answer_entries, ensure_ascii=False),
                int(model["profile_id"]),
                str(model.get("profile_name") or ""),
                str(model["model_id"]),
                str(model.get("display_name") or model["model_id"]),
            ),
        )
        connection.commit()
    except Exception:
        _cleanup_resource_dir(_job_dir(job_id))
        raise
    try:
        _submit_job(job_id)
    except Exception as error:
        _set_failed(
            job_id,
            "extraction_schedule_failed",
            f"Could not start the recognition worker: {error}",
            f"无法启动识别任务：{error}",
        )
    return _snapshot(job_id) or {}


def get_extraction(job_id: str) -> dict[str, Any] | None:
    _prune_jobs()
    return _snapshot(job_id)


def list_extractions(limit: int = 8) -> list[dict[str, Any]]:
    """Return recent persisted jobs so the UI can reconnect after a refresh."""
    _prune_jobs()
    connection = database.connect()
    try:
        rows = connection.execute(
            "SELECT * FROM paper_extraction_jobs ORDER BY updated_at DESC, created_at DESC LIMIT ?",
            (max(1, min(int(limit or 8), 20)),),
        ).fetchall()
        return [_public_job(row) for row in rows]
    finally:
        connection.close()


def retry_extraction(job_id: str) -> dict[str, Any]:
    row = _fetch_row(job_id)
    if not row:
        raise ApiError(
            "extraction_not_found",
            "The AI recognition job does not exist or has expired. Upload the files again.",
            "AI 识别任务不存在或已过期，请重新上传。",
            status_code=404,
        )
    if row.get("status") in {"queued", "processing"}:
        return _public_job(row)
    if row.get("status") == "ready":
        raise ApiError(
            "extraction_not_retryable",
            "This recognition job already has a result.",
            "该识别任务已有结果，无需重试。",
            status_code=409,
        )
    job_id_value = str(row["id"])
    if not _job_dir(job_id_value).is_dir():
        raise ApiError(
            "extraction_inputs_missing",
            "The uploaded files for this job are no longer available. Upload them again.",
            "该任务的上传文件已不存在，请重新上传。",
            status_code=404,
        )
    _update_job(
        job_id_value,
        status="queued",
        stage_code="resuming",
        stage_params={},
        stage="resuming",
        error_code="",
        error_en="",
        error_zh="",
        finished_at=None,
        started_at=None,
        cancel_requested=0,
    )
    with _ACTIVE_LOCK:
        _RUNTIME_CANCELLED.discard(job_id_value)
    _submit_job(job_id_value)
    return _snapshot(job_id_value) or {}


def cancel_extraction(job_id: str) -> dict[str, Any]:
    row = _fetch_row(job_id)
    if not row:
        raise ApiError(
            "extraction_not_found",
            "The AI recognition job does not exist or has expired.",
            "AI 识别任务不存在或已过期。",
            status_code=404,
        )
    if row.get("status") in {"ready", "failed", "cancelled"}:
        return _public_job(row)
    job_id_value = str(row["id"])
    _update_job(job_id_value, cancel_requested=1)
    if row.get("status") == "queued":
        _update_job(
            job_id_value,
            status="cancelled",
            stage_code="cancelled",
            stage_params={},
            stage="cancelled",
            finished_at=_now(),
        )
    return _snapshot(job_id_value) or {}


def recover_extraction_jobs() -> int:
    """Requeue queued/processing jobs left behind by a previous process."""
    connection = database.connect()
    try:
        rows = connection.execute(
            "SELECT * FROM paper_extraction_jobs WHERE status IN ('queued', 'processing') ORDER BY created_at"
        ).fetchall()
        recovered: list[str] = []
        for row in rows:
            job_id = str(row["id"])
            if row["cancel_requested"]:
                _update_job(
                    job_id,
                    status="cancelled",
                    stage_code="cancelled",
                    stage_params={},
                    stage="cancelled",
                    finished_at=_now(),
                )
                continue
            _update_job(
                job_id,
                status="queued",
                stage_code="resuming",
                stage_params={},
                stage="resuming",
                started_at=None,
                finished_at=None,
                error_code="",
                error_en="",
                error_zh="",
            )
            recovered.append(job_id)
    finally:
        connection.close()
    for job_id in recovered:
        _submit_job(job_id)
    return len(recovered)


def reset_runtime_after_restore() -> None:
    """Stop old in-memory workers from reporting into a freshly restored DB."""
    with _ACTIVE_LOCK:
        _RUNTIME_CANCELLED.update(_ACTIVE_JOBS)


def _cancel_requested(job_id: str) -> bool:
    with _ACTIVE_LOCK:
        if job_id in _RUNTIME_CANCELLED:
            return True
    row = _fetch_row(job_id)
    return bool(row and row.get("cancel_requested"))


def _check_cancelled(job_id: str) -> None:
    if _cancel_requested(job_id):
        raise ExtractionCancelled()


def _friendly_error(error: Exception) -> tuple[str, str, str]:
    if isinstance(error, ApiError):
        return error.code, error.english, error.chinese
    if isinstance(error, httpx.TimeoutException) or "超时" in str(error):
        return (
            "extraction_timeout",
            "The vision model timed out. Try again later, or reduce the page count or file size.",
            "模型识图超时，请稍后重试，或减少页数/文件大小后再试。",
        )
    message = (str(error).strip() or error.__class__.__name__)[:600]
    return "extraction_failed", message, message


def _run_job(job_id: str) -> None:
    row = _fetch_row(job_id)
    if not row or row.get("status") in {"ready", "failed", "cancelled"}:
        return
    with _ACTIVE_LOCK:
        _ACTIVE_JOBS.add(job_id)
    connection = None
    ready_dir = _job_dir(job_id)
    try:
        _update_job(
            job_id,
            status="processing",
            stage_code="preparing_pages",
            stage_params={},
            stage="preparing_pages",
            started_at=_now(),
            finished_at=None,
            error_code="",
            error_en="",
            error_zh="",
        )
        _check_cancelled(job_id)
        files = _read_stored_entries(job_id, _json_load(row.get("input_files"), []))
        answers = _read_stored_entries(job_id, _json_load(row.get("answer_files"), []))
        if not files:
            raise ApiError(
                "extraction_inputs_missing",
                "The uploaded exam pages are missing. Upload them again.",
                "识别所需的试卷页面文件缺失，请重新上传。",
                status_code=404,
            )
        connection = connect()
        pages = _build_pages(files, lambda code, params=None: _set_stage(job_id, code, params))
        _check_cancelled(job_id)
        answer_text = _extract_answer_text(answers)
        warnings: list[str] = []
        if not answer_text:
            warnings.append(choose(
                "No answer file was provided: objective answers, translation references and writing samples were inferred by AI. Review them in the preview.",
                "未提供答案文件：客观题答案、翻译参考和作文参考由 AI 推断，请在预览中核对。",
            ))
        manifest = _extract_manifest(
            connection,
            pages,
            answer_text=answer_text,
            profile_id=int(row["profile_id"]),
            model_id=str(row["model_id"]),
            progress=lambda code, params=None: _set_stage(job_id, code, params),
            warnings=warnings,
            cancelled=lambda: _check_cancelled(job_id),
        )
        _check_cancelled(job_id)
        result = {
            "manifest": manifest,
            "warnings": warnings,
            "recognition_notes": manifest.get("recognition_notes") or [],
            "pages": len(pages),
            "profile_id": row["profile_id"],
            "profile_name": row["profile_name"],
            "model_id": row["model_id"],
            "model_name": row["model_name"],
        }
        _update_job(
            job_id,
            status="ready",
            stage_code="done",
            stage_params={},
            stage="done",
            result=result,
            warnings=warnings,
            finished_at=_now(),
        )
        _cleanup_resource_dir(ready_dir)
    except ExtractionCancelled:
        _update_job(
            job_id,
            status="cancelled",
            stage_code="cancelled",
            stage_params={},
            stage="cancelled",
            finished_at=_now(),
        )
    except Exception as error:  # noqa: BLE001 - job must persist a user-facing failure
        code, english, chinese = _friendly_error(error)
        _set_failed(job_id, code, english, chinese)
    finally:
        if connection is not None:
            try:
                connection.close()
            except Exception:
                pass
        with _ACTIVE_LOCK:
            _ACTIVE_JOBS.discard(job_id)
