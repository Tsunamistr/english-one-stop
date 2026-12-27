from __future__ import annotations

import shutil
import sqlite3
import tempfile
from pathlib import Path

from fastapi import APIRouter, Depends, File, Query, UploadFile
from fastapi.responses import FileResponse
from starlette.background import BackgroundTask

from ..api_errors import ApiError
from ..database import get_db
from ..services import data_backup

router = APIRouter(prefix="/backup", tags=["backup"])


def _cleanup_dir(path: Path) -> None:
    shutil.rmtree(path, ignore_errors=True)


@router.get("/overview")
def backup_overview() -> dict:
    return data_backup.overview()


@router.get("/download")
def download_backup(include_keys: bool = Query(default=True)) -> FileResponse:
    path, filename = data_backup.export_download_backup(include_keys=include_keys)
    return FileResponse(
        path,
        media_type="application/zip",
        headers={
            "Content-Disposition": data_backup.content_disposition(filename),
            "Cache-Control": "no-store",
        },
        background=BackgroundTask(_cleanup_dir, path.parent),
    )


@router.post("/snapshots")
def create_snapshot(include_keys: bool = Query(default=True)) -> dict:
    return data_backup.create_local_snapshot(kind="manual", include_keys=include_keys)


@router.get("/snapshots/{name}/download")
def download_local_snapshot(name: str) -> FileResponse:
    path = data_backup.local_snapshot_path(name)
    return FileResponse(
        path,
        media_type="application/zip",
        headers={
            "Content-Disposition": data_backup.content_disposition(name),
            "Cache-Control": "no-store",
        },
    )


@router.post("/snapshots/{name}/restore")
def restore_local_snapshot(name: str, connection: sqlite3.Connection = Depends(get_db)) -> dict:
    return data_backup.restore_local_snapshot(name, connection)


@router.post("/restore")
async def restore_backup(
    file: UploadFile = File(...),
    connection: sqlite3.Connection = Depends(get_db),
) -> dict:
    upload_dir = Path(tempfile.mkdtemp(prefix="epm-upload-"))
    archive_path = upload_dir / "backup.zip"
    try:
        total = 0
        with archive_path.open("wb") as destination:
            while True:
                chunk = await file.read(1024 * 1024)
                if not chunk:
                    break
                total += len(chunk)
                if total > data_backup.MAX_ARCHIVE_BYTES:
                    raise ApiError(
                        "backup_archive_too_large",
                        "The backup file exceeds the upload size limit.",
                        "备份文件超过上传大小限制。",
                        params={"max_bytes": data_backup.MAX_ARCHIVE_BYTES},
                    )
                destination.write(chunk)
        if total == 0:
            raise ApiError(
                "backup_archive_missing",
                "Choose a backup zip file first.",
                "请先选择备份 zip 文件。",
            )
        return data_backup.restore_archive(
            archive_path,
            connection,
            source_kind="upload",
            source_name=file.filename or "backup.zip",
        )
    finally:
        shutil.rmtree(upload_dir, ignore_errors=True)
