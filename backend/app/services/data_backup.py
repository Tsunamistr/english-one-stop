"""Consistent local backups, automatic snapshots and safe restore.

A backup is a single zip containing an online SQLite snapshot, writing images,
question-bank media, original uploads and an explicit manifest with SHA-256
checksums. Full backups include the Windows DPAPI-protected API-key sidecar;
shareable backups strip API keys and machine-local LAN pairing state.
"""
from __future__ import annotations

import hashlib
import json
import os
import re
import shutil
import sqlite3
import tempfile
import threading
import uuid
import zipfile
from contextlib import closing
from datetime import datetime, timedelta, timezone
from pathlib import Path, PurePosixPath
from typing import Any
from urllib.parse import quote

from .. import config, database
from ..api_errors import ApiError
from ..security import unprotect_text

ARCHIVE_FORMAT = "english-one-stop-backup"
ARCHIVE_VERSION = 1
ARCHIVE_MANIFEST = "manifest.json"
ARCHIVE_DB = "data/question_bank.db"
ARCHIVE_SIDECAR = "data/model-keys.dpapi"
CONTENT_DIRS = ("uploads", "question_banks", "subjective_images")
LOCAL_MACHINE_DIRS = ("lan-tls-v2", "lan-question-banks")
EXCLUDED_DIRS = {"backups", "updates", "content-backups", "extractions"}
MAX_ARCHIVE_BYTES = 2 * 1024 * 1024 * 1024
MAX_UNPACKED_BYTES = 6 * 1024 * 1024 * 1024
MAX_ARCHIVE_FILES = 100_000
MAX_MANIFEST_BYTES = 4 * 1024 * 1024
AUTO_KEEP = 7
MANUAL_KEEP = 10
PRE_RESTORE_KEEP = 5
PRE_IMPORT_KEEP = 5
SNAPSHOT_NAME_RE = re.compile(r"^[A-Za-z0-9][A-Za-z0-9._-]{0,180}\.zip$")
_BACKUP_LOCK = threading.RLock()
REQUIRED_TABLES = {"question_bank_profiles", "papers", "units", "questions", "options", "app_settings"}


def _app_version() -> str:
    return os.environ.get("ENGLISH_PRACTICE_VERSION", "1.0.2")


def _now_iso() -> str:
    return datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")


def _data_dir() -> Path:
    return Path(config.DATA_DIR)


def _database_path() -> Path:
    return Path(database.DATABASE_PATH)


def _sidecar_path() -> Path:
    return _database_path().with_suffix(".model-keys.dpapi")


def _backup_dir() -> Path:
    return _data_dir() / "backups"


def _sha256_stream(stream, destination=None) -> tuple[str, int]:
    digest = hashlib.sha256()
    total = 0
    while True:
        chunk = stream.read(1024 * 1024)
        if not chunk:
            break
        digest.update(chunk)
        total += len(chunk)
        if destination is not None:
            destination.write(chunk)
    return digest.hexdigest(), total


def _snapshot_database(target: Path, *, strip_keys: bool) -> None:
    source_path = _database_path()
    if not source_path.is_file():
        raise ApiError(
            "backup_database_missing",
            "The local study database could not be found.",
            "未找到本地学习数据库。",
            status_code=404,
        )
    target.unlink(missing_ok=True)
    source = sqlite3.connect(str(source_path), timeout=20)
    destination = sqlite3.connect(str(target))
    try:
        source.backup(destination)
    finally:
        source.close()
    try:
        # LAN pairing tokens/identity are machine-local and are never restored.
        destination.execute("DELETE FROM app_settings WHERE key LIKE 'lan_sync_%'")
        if destination.execute(
            "SELECT 1 FROM sqlite_master WHERE type = 'table' AND name = 'sync_paired_devices'"
        ).fetchone():
            destination.execute("DELETE FROM sync_paired_devices")
        if strip_keys:
            for table in ("ai_profiles", "ai_settings"):
                columns = {
                    row[1] for row in destination.execute(f"PRAGMA table_info({table})").fetchall()
                }
                if "api_key_encrypted" in columns:
                    destination.execute(f"UPDATE {table} SET api_key_encrypted = NULL WHERE api_key_encrypted IS NOT NULL")
        destination.commit()
        check = destination.execute("PRAGMA quick_check").fetchone()
        if not check or str(check[0]).lower() != "ok":
            raise ApiError(
                "backup_integrity_failed",
                "The database snapshot did not pass its integrity check.",
                "数据库快照未通过完整性检查。",
                status_code=500,
            )
    finally:
        destination.close()


def _add_file_to_archive(archive: zipfile.ZipFile, source: Path, arcname: str, files: dict[str, dict[str, Any]]) -> None:
    digest = hashlib.sha256()
    size = 0
    with source.open("rb") as src, archive.open(arcname, "w") as dst:
        while True:
            chunk = src.read(1024 * 1024)
            if not chunk:
                break
            digest.update(chunk)
            size += len(chunk)
            dst.write(chunk)
    files[arcname] = {"sha256": digest.hexdigest(), "size": size}


def _create_backup_locked(destination: Path, *, include_keys: bool) -> dict[str, Any]:
    destination.parent.mkdir(parents=True, exist_ok=True)
    temp_destination = destination.with_name(f".{destination.name}.{uuid.uuid4().hex[:8]}.tmp")
    work_dir = Path(tempfile.mkdtemp(prefix="epm-backup-"))
    snapshot_db = work_dir / "question_bank.db"
    files: dict[str, dict[str, Any]] = {}
    try:
        _snapshot_database(snapshot_db, strip_keys=not include_keys)
        with zipfile.ZipFile(temp_destination, "w", compression=zipfile.ZIP_DEFLATED, compresslevel=6, allowZip64=True) as archive:
            _add_file_to_archive(archive, snapshot_db, ARCHIVE_DB, files)
            if include_keys:
                sidecar = _sidecar_path()
                if sidecar.is_file():
                    _add_file_to_archive(archive, sidecar, ARCHIVE_SIDECAR, files)
            for folder in CONTENT_DIRS:
                root = _data_dir() / folder
                if not root.is_dir():
                    continue
                for path in sorted(root.rglob("*")):
                    if path.is_symlink() or not path.is_file():
                        continue
                    relative = path.relative_to(root).as_posix()
                    arcname = f"data/{folder}/{relative}"
                    _add_file_to_archive(archive, path, arcname, files)
            manifest = {
                "format": ARCHIVE_FORMAT,
                "format_version": ARCHIVE_VERSION,
                "created_at": _now_iso(),
                "app_version": _app_version(),
                "scope": "full" if include_keys else "no_keys",
                "includes_api_keys": bool(include_keys),
                "lan_pairing_included": False,
                "files": files,
            }
            archive.writestr(
                ARCHIVE_MANIFEST,
                json.dumps(manifest, ensure_ascii=False, indent=2),
            )
        os.replace(temp_destination, destination)
        return manifest
    finally:
        shutil.rmtree(work_dir, ignore_errors=True)
        temp_destination.unlink(missing_ok=True)


def export_download_backup(*, include_keys: bool) -> tuple[Path, str]:
    stamp = datetime.now().strftime("%Y%m%d-%H%M%S")
    suffix = "full" if include_keys else "no-keys"
    filename = f"english-one-stop-{suffix}-{stamp}.zip"
    temp_dir = Path(tempfile.mkdtemp(prefix="epm-export-"))
    path = temp_dir / filename
    with _BACKUP_LOCK:
        _create_backup_locked(path, include_keys=include_keys)
    return path, filename


def create_local_snapshot(*, kind: str = "manual", include_keys: bool = True) -> dict[str, Any]:
    if kind not in {"auto", "manual", "pre-restore", "pre-import"}:
        raise ValueError("unsupported snapshot kind")
    stamp = datetime.now().strftime("%Y%m%d-%H%M%S")
    with _BACKUP_LOCK:
        _backup_dir().mkdir(parents=True, exist_ok=True)
        base = f"{kind}-{stamp}.zip"
        destination = _backup_dir() / base
        if destination.exists():
            destination = _backup_dir() / f"{kind}-{stamp}-{uuid.uuid4().hex[:6]}.zip"
        _create_backup_locked(destination, include_keys=include_keys)
        _prune_local_snapshots()
        return _snapshot_item(destination.name, destination, read_manifest(destination) or {})


def ensure_automatic_snapshot(*, min_interval_hours: float = 24.0) -> dict[str, Any] | None:
    """Create at most one background snapshot per interval."""
    try:
        backup_dir = _backup_dir()
        if backup_dir.is_dir():
            newest = 0.0
            for path in backup_dir.glob("auto-*.zip"):
                try:
                    newest = max(newest, path.stat().st_mtime)
                except OSError:
                    continue
            if newest and (datetime.now().timestamp() - newest) < min_interval_hours * 3600:
                return None
        return create_local_snapshot(kind="auto", include_keys=True)
    except Exception:
        # Automatic snapshots must never block app startup.
        return None


def _prune_local_snapshots() -> None:
    for prefix, keep in (("auto-", AUTO_KEEP), ("manual-", MANUAL_KEEP), ("pre-restore-", PRE_RESTORE_KEEP), ("pre-import-", PRE_IMPORT_KEEP)):
        candidates = []
        for path in _backup_dir().glob(f"{prefix}*.zip"):
            try:
                candidates.append((path.stat().st_mtime, path))
            except OSError:
                continue
        candidates.sort(reverse=True)
        for _, path in candidates[keep:]:
            try:
                path.unlink()
            except OSError:
                pass


def read_manifest(path: Path) -> dict[str, Any] | None:
    try:
        with zipfile.ZipFile(path) as archive:
            info = archive.getinfo(ARCHIVE_MANIFEST)
            if info.file_size > MAX_MANIFEST_BYTES:
                return None
            data = json.loads(archive.read(info).decode("utf-8"))
            return data if isinstance(data, dict) else None
    except Exception:
        return None


def _snapshot_item(name: str, path: Path, manifest: dict[str, Any]) -> dict[str, Any]:
    stat = path.stat()
    if name.startswith("pre-restore-"):
        kind = "pre-restore"
    elif name.startswith("pre-import-"):
        kind = "pre-import"
    elif name.startswith("auto-"):
        kind = "auto"
    elif name.startswith("manual-"):
        kind = "manual"
    else:
        kind = "snapshot"
    files = manifest.get("files") if isinstance(manifest.get("files"), dict) else {}
    db_entry = files.get(ARCHIVE_DB) if isinstance(files.get(ARCHIVE_DB), dict) else {}
    created_at = manifest.get("created_at") or datetime.fromtimestamp(stat.st_mtime, timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")
    return {
        "name": name,
        "kind": kind,
        "size": stat.st_size,
        "created_at": created_at,
        "scope": manifest.get("scope") or ("full" if manifest.get("includes_api_keys") else "no_keys"),
        "includes_api_keys": bool(manifest.get("includes_api_keys")),
        "app_version": manifest.get("app_version") or "",
        "database_bytes": int(db_entry.get("size") or 0),
        "asset_files": max(0, len(files) - 1) if files else 0,
    }


def list_local_snapshots() -> list[dict[str, Any]]:
    backup_dir = _backup_dir()
    if not backup_dir.is_dir():
        return []
    items: list[dict[str, Any]] = []
    for path in backup_dir.glob("*.zip"):
        if not SNAPSHOT_NAME_RE.fullmatch(path.name):
            continue
        manifest = read_manifest(path)
        if manifest is None or manifest.get("format") != ARCHIVE_FORMAT:
            continue
        try:
            items.append(_snapshot_item(path.name, path, manifest))
        except OSError:
            continue
    items.sort(key=lambda item: str(item.get("created_at") or ""), reverse=True)
    return items


def _directory_stats() -> tuple[int, int]:
    total_bytes = 0
    total_files = 0
    for folder in CONTENT_DIRS:
        root = _data_dir() / folder
        if not root.is_dir():
            continue
        for path in root.rglob("*"):
            if path.is_file() and not path.is_symlink():
                total_files += 1
                try:
                    total_bytes += path.stat().st_size
                except OSError:
                    pass
    try:
        total_bytes += _database_path().stat().st_size
        sidecar = _sidecar_path()
        if sidecar.is_file():
            total_bytes += sidecar.stat().st_size
    except OSError:
        pass
    return total_bytes, total_files


def overview() -> dict[str, Any]:
    snapshots = list_local_snapshots()
    data_bytes, asset_files = _directory_stats()
    counts = {
        "papers": 0,
        "units": 0,
        "questions": 0,
        "vocabulary": 0,
        "subjective": 0,
        "conversations": 0,
        "ai_profiles": 0,
    }
    try:
        with closing(database.connect()) as connection:
            connection.row_factory = sqlite3.Row
            def scalar(sql: str) -> int:
                row = connection.execute(sql).fetchone()
                return int(row[0] or 0) if row is not None else 0
            counts["papers"] = scalar("SELECT COUNT(*) FROM papers WHERE deleted_at IS NULL")
            counts["units"] = scalar("SELECT COUNT(*) FROM units")
            counts["questions"] = scalar("SELECT COUNT(*) FROM questions")
            counts["vocabulary"] = scalar("SELECT COUNT(*) FROM vocabulary_entries")
            counts["subjective"] = scalar("SELECT COUNT(*) FROM subjective_questions")
            counts["conversations"] = scalar("SELECT COUNT(*) FROM ai_conversations")
            counts["ai_profiles"] = scalar("SELECT COUNT(*) FROM ai_profiles")
    except Exception:
        pass
    latest = snapshots[0] if snapshots else None
    return {
        "database_path": str(_database_path()),
        "data_bytes": data_bytes,
        "asset_files": asset_files,
        "counts": counts,
        "snapshots": snapshots,
        "latest_snapshot_at": latest.get("created_at") if latest else None,
        "snapshot_limits": {"auto": AUTO_KEEP, "manual": MANUAL_KEEP, "pre_restore": PRE_RESTORE_KEEP, "pre_import": PRE_IMPORT_KEEP},
        "lan_pairing_reset_on_restore": True,
    }


def _safe_archive_name(name: str) -> str:
    path = PurePosixPath(name)
    if path.is_absolute() or any(part in {"", ".", ".."} for part in path.parts) or "\\" in name:
        raise ApiError(
            "backup_archive_invalid",
            "The backup archive contains an unsafe path.",
            "备份压缩包包含不安全的路径。",
            params={"path": name},
        )
    normalized = str(path)
    if normalized == ARCHIVE_MANIFEST:
        return normalized
    if normalized in {ARCHIVE_DB, ARCHIVE_SIDECAR}:
        return normalized
    for folder in CONTENT_DIRS:
        prefix = f"data/{folder}/"
        if normalized.startswith(prefix) and len(normalized) > len(prefix):
            return normalized
    raise ApiError(
        "backup_archive_invalid",
        f"The backup archive contains an unexpected entry: {normalized}",
        f"备份压缩包包含未预期的文件：{normalized}",
        params={"path": normalized},
    )


def _validate_staged_database(path: Path) -> None:
    if not path.is_file():
        raise ApiError(
            "backup_database_invalid",
            "The backup does not contain a study database.",
            "备份中没有学习数据库。",
        )
    try:
        connection = sqlite3.connect(f"file:{path.as_posix()}?mode=ro", uri=True)
    except Exception as error:
        raise ApiError(
            "backup_database_invalid",
            f"The backup database could not be opened: {error}",
            f"无法打开备份数据库：{error}",
        ) from error
    try:
        check = connection.execute("PRAGMA integrity_check").fetchone()
        if not check or str(check[0]).lower() != "ok":
            raise ApiError(
                "backup_integrity_failed",
                "The backup database did not pass its integrity check.",
                "备份数据库未通过完整性检查。",
            )
        tables = {row[0] for row in connection.execute("SELECT name FROM sqlite_master WHERE type = 'table'").fetchall()}
        missing = sorted(REQUIRED_TABLES - tables)
        if missing:
            raise ApiError(
                "backup_database_invalid",
                f"The backup database is missing required tables: {', '.join(missing)}",
                f"备份数据库缺少必要的数据表：{', '.join(missing)}",
                params={"tables": missing},
            )
    except ApiError:
        raise
    except Exception as error:
        raise ApiError(
            "backup_database_invalid",
            f"The backup database is invalid: {error}",
            f"备份数据库无效：{error}",
        ) from error
    finally:
        connection.close()


def _prepare_archive(archive_path: Path, stage_dir: Path) -> dict[str, Any]:
    try:
        size = archive_path.stat().st_size
    except OSError as error:
        raise ApiError(
            "backup_archive_missing",
            "The backup file could not be read.",
            "无法读取备份文件。",
            status_code=404,
        ) from error
    if size <= 0 or size > MAX_ARCHIVE_BYTES:
        raise ApiError(
            "backup_archive_too_large",
            "The backup file is empty or exceeds the size limit.",
            "备份文件为空或超过大小限制。",
            params={"max_bytes": MAX_ARCHIVE_BYTES},
        )
    try:
        archive = zipfile.ZipFile(archive_path)
    except Exception as error:
        raise ApiError(
            "backup_archive_invalid",
            "This file is not a valid backup archive.",
            "该文件不是有效的备份压缩包。",
        ) from error
    with archive:
        try:
            manifest_info = archive.getinfo(ARCHIVE_MANIFEST)
        except KeyError as error:
            raise ApiError(
                "backup_manifest_missing",
                "The backup is missing its manifest.json.",
                "备份中缺少 manifest.json。",
            ) from error
        if manifest_info.file_size > MAX_MANIFEST_BYTES:
            raise ApiError(
                "backup_archive_invalid",
                "The backup manifest is too large.",
                "备份清单文件过大。",
            )
        try:
            manifest = json.loads(archive.read(manifest_info).decode("utf-8"))
        except Exception as error:
            raise ApiError(
                "backup_archive_invalid",
                "The backup manifest could not be parsed.",
                "无法解析备份清单。",
            ) from error
        if not isinstance(manifest, dict) or manifest.get("format") != ARCHIVE_FORMAT:
            raise ApiError(
                "backup_format_unsupported",
                "This file is not an English One-Stop backup.",
                "该文件不是英语一站式备份。",
            )
        if int(manifest.get("format_version") or 0) != ARCHIVE_VERSION:
            raise ApiError(
                "backup_format_unsupported",
                "This backup format version is not supported by the current app.",
                "当前程序不支持该备份格式版本。",
            )
        listed_files = manifest.get("files")
        if not listed_files or not isinstance(listed_files, dict):
            raise ApiError(
                "backup_archive_invalid",
                "The backup manifest does not list any files.",
                "备份清单中没有文件列表。",
            )
        infos = [info for info in archive.infolist() if not info.is_dir()]
        if len(infos) > MAX_ARCHIVE_FILES:
            raise ApiError(
                "backup_archive_too_large",
                "The backup contains too many files.",
                "备份包含的文件数量过多。",
            )
        if sum(info.file_size for info in infos) > MAX_UNPACKED_BYTES:
            raise ApiError(
                "backup_archive_too_large",
                "The uncompressed backup size exceeds the limit.",
                "备份解压后的总大小超过限制。",
            )
        extracted: set[str] = set()
        expected_entries = {ARCHIVE_MANIFEST, *listed_files.keys()}
        for info in infos:
            member = _safe_archive_name(info.filename)
            if member == ARCHIVE_MANIFEST:
                continue
            if member not in listed_files:
                raise ApiError(
                    "backup_archive_invalid",
                    f"The backup contains an unlisted entry: {member}",
                    f"备份包含未在清单中登记的文件：{member}",
                    params={"path": member},
                )
            if archive_path and info.flag_bits & 0x1:
                raise ApiError(
                    "backup_archive_invalid",
                    "Encrypted backup entries are not supported.",
                    "不支持加密的备份压缩包。",
                )
            destination = stage_dir / member
            destination.parent.mkdir(parents=True, exist_ok=True)
            expected = listed_files.get(member) if isinstance(listed_files.get(member), dict) else {}
            digest = hashlib.sha256()
            size_written = 0
            with archive.open(info) as src, destination.open("wb") as dst:
                while True:
                    chunk = src.read(1024 * 1024)
                    if not chunk:
                        break
                    digest.update(chunk)
                    size_written += len(chunk)
                    if size_written > MAX_UNPACKED_BYTES:
                        raise ApiError(
                            "backup_archive_too_large",
                            "The uncompressed backup size exceeds the limit.",
                            "备份解压后的总大小超过限制。",
                        )
                    dst.write(chunk)
            if digest.hexdigest() != expected.get("sha256") or size_written != int(expected.get("size") or 0):
                raise ApiError(
                    "backup_hash_mismatch",
                    f"Checksum mismatch for {member}. The backup may be damaged.",
                    f"文件 {member} 的校验和不匹配，备份可能已损坏。",
                    params={"path": member},
                )
            extracted.add(member)
        missing_files = expected_entries - {ARCHIVE_MANIFEST} - extracted
        if missing_files:
            first = sorted(missing_files)[0]
            raise ApiError(
                "backup_file_missing",
                f"The backup is incomplete. Missing {first}.",
                f"备份不完整，缺少 {first}。",
                params={"path": first},
            )
        includes_keys = bool(manifest.get("includes_api_keys"))
        sidecar_path = stage_dir / ARCHIVE_SIDECAR
        if not includes_keys and sidecar_path.exists():
            raise ApiError(
                "backup_keys_mismatch",
                "The backup manifest says it excludes API keys but contains a key file.",
                "备份清单声明不含 API Key，但压缩包中存在密钥文件。",
            )
        database_path = stage_dir / ARCHIVE_DB
        _validate_staged_database(database_path)
        return {
            "manifest": manifest,
            "includes_api_keys": includes_keys,
            "database_path": database_path,
            "sidecar_path": sidecar_path if sidecar_path.is_file() else None,
        }


def _write_atomic(path: Path, payload: bytes) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    temporary = path.with_name(f"{path.name}.{uuid.uuid4().hex}.tmp")
    try:
        with temporary.open("xb") as stream:
            stream.write(payload)
            stream.flush()
            os.fsync(stream.fileno())
        os.replace(temporary, path)
    finally:
        temporary.unlink(missing_ok=True)


def _copy_database_into_live(source_path: Path, connection: sqlite3.Connection) -> None:
    source = sqlite3.connect(f"file:{source_path.as_posix()}?mode=ro", uri=True)
    try:
        connection.commit()
        source.backup(connection)
        connection.commit()
    finally:
        source.close()


def _clear_runtime_state() -> None:
    try:
        from . import paper_extract
        paper_extract.reset_runtime_after_restore()
    except Exception:
        pass
    try:
        from . import sync
        reset = getattr(sync, "reset_runtime_state", None)
        if callable(reset):
            reset()
    except Exception:
        pass


def _restore_archive_locked(archive_path: Path, connection: sqlite3.Connection, *, source_kind: str, source_name: str) -> dict[str, Any]:
    temp_stage = Path(tempfile.mkdtemp(prefix="epm-restore-"))
    rollback_dir: Path | None = None
    try:
        prepared = _prepare_archive(archive_path, temp_stage)
        manifest = prepared["manifest"]
        includes_keys = bool(prepared["includes_api_keys"])
        sidecar_bytes: bytes | None = None
        keys_restored = False
        warnings: list[str] = []
        if includes_keys:
            sidecar = prepared["sidecar_path"]
            if sidecar is not None:
                candidate = sidecar.read_bytes()
                try:
                    unprotect_text(candidate.decode("utf-8"))
                    sidecar_bytes = candidate
                    keys_restored = True
                except Exception:
                    warnings.append("keys_not_restorable")
            else:
                warnings.append("keys_missing_from_backup")
        else:
            warnings.append("api_keys_excluded")

        _backup_dir().mkdir(parents=True, exist_ok=True)
        stamp = datetime.now().strftime("%Y%m%d-%H%M%S")
        safety_name = f"pre-restore-{stamp}.zip"
        safety_path = _backup_dir() / safety_name
        if safety_path.exists():
            safety_name = f"pre-restore-{stamp}-{uuid.uuid4().hex[:6]}.zip"
            safety_path = _backup_dir() / safety_name
        try:
            _create_backup_locked(safety_path, include_keys=True)
            _prune_local_snapshots()
        except Exception as error:
            raise ApiError(
                "backup_safety_snapshot_failed",
                f"Could not create a safety snapshot before restoring: {error}",
                f"恢复前无法创建安全快照：{error}",
                status_code=500,
            ) from error

        rollback_dir = Path(tempfile.mkdtemp(prefix="rollback-", dir=str(_backup_dir())))
        rollback_db = rollback_dir / "question_bank.db"
        try:
            with closing(sqlite3.connect(str(_database_path()), timeout=20)) as current_conn:
                with closing(sqlite3.connect(str(rollback_db))) as rollback_conn:
                    current_conn.backup(rollback_conn)
        except Exception as error:
            raise ApiError(
                "backup_restore_failed",
                f"Could not read the current database before restoring: {error}",
                f"恢复前无法读取当前数据库：{error}",
                status_code=500,
            ) from error
        current_sidecar = _sidecar_path().read_bytes() if _sidecar_path().is_file() else None
        existing_dirs = {folder: (_data_dir() / folder).is_dir() for folder in CONTENT_DIRS}
        try:
            for folder in CONTENT_DIRS:
                target = _data_dir() / folder
                if existing_dirs[folder]:
                    shutil.move(str(target), str(rollback_dir / folder))
            _copy_database_into_live(prepared["database_path"], connection)
            if sidecar_bytes is not None:
                _write_atomic(_sidecar_path(), sidecar_bytes)
            else:
                _sidecar_path().unlink(missing_ok=True)
            for folder in CONTENT_DIRS:
                target = _data_dir() / folder
                source = temp_stage / "data" / folder
                if source.is_dir():
                    shutil.move(str(source), str(target))
                else:
                    target.mkdir(parents=True, exist_ok=True)
            for folder in LOCAL_MACHINE_DIRS:
                shutil.rmtree(_data_dir() / folder, ignore_errors=True)
            database.initialize_database()
            with closing(database.connect()) as restored:
                restored.execute("DELETE FROM paper_extraction_jobs")
                restored.commit()
            shutil.rmtree(_data_dir() / "extractions", ignore_errors=True)
            _clear_runtime_state()
        except Exception as error:
            # Best-effort rollback of the database, sidecar and content folders.
            try:
                _copy_database_into_live(rollback_db, connection)
                if current_sidecar is not None:
                    _write_atomic(_sidecar_path(), current_sidecar)
                else:
                    _sidecar_path().unlink(missing_ok=True)
                for folder in CONTENT_DIRS:
                    target = _data_dir() / folder
                    saved = rollback_dir / folder
                    if target.exists():
                        shutil.rmtree(target, ignore_errors=True)
                    if saved.exists():
                        shutil.move(str(saved), str(target))
                    else:
                        target.mkdir(parents=True, exist_ok=True)
                database.initialize_database()
                _clear_runtime_state()
            except Exception:
                pass
            if isinstance(error, ApiError):
                raise
            raise ApiError(
                "backup_restore_failed",
                f"Restoring the backup failed: {error}. Your previous data was kept.",
                f"恢复备份失败：{error}。已尽量保留原数据。",
                status_code=500,
            ) from error

        try:
            with closing(database.connect()) as restored_conn:
                papers = int(restored_conn.execute("SELECT COUNT(*) FROM papers WHERE deleted_at IS NULL").fetchone()[0] or 0)
                questions = int(restored_conn.execute("SELECT COUNT(*) FROM questions").fetchone()[0] or 0)
                vocabulary = int(restored_conn.execute("SELECT COUNT(*) FROM vocabulary_entries").fetchone()[0] or 0)
        except Exception:
            papers = questions = vocabulary = 0
        return {
            "restored": True,
            "source": source_kind,
            "source_name": source_name,
            "backup_created_at": manifest.get("created_at"),
            "backup_app_version": manifest.get("app_version"),
            "includes_api_keys": includes_keys,
            "keys_restored": keys_restored,
            "warnings": warnings,
            "lan_pairing_reset": True,
            "safety_backup": safety_name,
            "reload_required": True,
            "counts": {"papers": papers, "questions": questions, "vocabulary": vocabulary},
        }
    finally:
        shutil.rmtree(temp_stage, ignore_errors=True)
        if rollback_dir is not None:
            shutil.rmtree(rollback_dir, ignore_errors=True)


def restore_archive(archive_path: Path, connection: sqlite3.Connection, *, source_kind: str = "upload", source_name: str = "") -> dict[str, Any]:
    with _BACKUP_LOCK:
        return _restore_archive_locked(archive_path, connection, source_kind=source_kind, source_name=source_name)


def local_snapshot_path(name: str) -> Path:
    if not SNAPSHOT_NAME_RE.fullmatch(name or ""):
        raise ApiError(
            "backup_snapshot_name_invalid",
            "Invalid snapshot name.",
            "快照名称无效。",
            params={"name": name},
        )
    path = _backup_dir() / name
    if not path.is_file() or path.resolve().parent != _backup_dir().resolve():
        raise ApiError(
            "backup_snapshot_not_found",
            "The local snapshot does not exist.",
            "本地快照不存在。",
            status_code=404,
            params={"name": name},
        )
    return path


def restore_local_snapshot(name: str, connection: sqlite3.Connection) -> dict[str, Any]:
    path = local_snapshot_path(name)
    snapshot_name = name
    with _BACKUP_LOCK:
        # Keep the archive readable while the restore creates its own safety zip.
        return _restore_archive_locked(path, connection, source_kind="snapshot", source_name=snapshot_name)


def content_disposition(filename: str) -> str:
    ascii_name = re.sub(r"[^A-Za-z0-9._-]", "_", filename) or "english-one-stop-backup.zip"
    return f'attachment; filename="{ascii_name}"; filename*=UTF-8\'\'{quote(filename)}'
