from __future__ import annotations

import sqlite3

from fastapi import APIRouter, Depends, File, Form, HTTPException, UploadFile

from ..database import get_db
from ..schemas import WholePaperPackagePayload
from ..services import paper_extract, paper_packages

router = APIRouter(prefix="/paper-packages", tags=["paper-packages"])


@router.post("/validate")
def validate_package(
    request: WholePaperPackagePayload,
    connection: sqlite3.Connection = Depends(get_db),
) -> dict:
    checked = paper_packages.validate_whole_package(
        connection, request.paper_id, request.paper, request.sections
    )
    return {
        "summary": checked["summary"],
        "warnings": checked["warnings"],
        "errors": checked["errors"],
    }


@router.post("/import")
def import_package(
    request: WholePaperPackagePayload,
    connection: sqlite3.Connection = Depends(get_db),
) -> dict:
    try:
        return paper_packages.import_whole_package(
            connection, request.paper_id, request.paper, request.sections
        )
    except (ValueError, LookupError) as error:
        raise HTTPException(400, str(error)) from error


@router.post("/extractions")
async def create_extraction(
    files: list[UploadFile] = File(...),
    answer_files: list[UploadFile] | None = File(default=None),
    profile_id: int | None = Form(default=None),
    model_id: str | None = Form(default=None),
    connection: sqlite3.Connection = Depends(get_db),
) -> dict:
    file_payload: list[tuple[str, bytes]] = []
    for upload in files:
        data = await upload.read()
        file_payload.append((upload.filename or "upload", data))
    answer_payload: list[tuple[str, bytes]] = []
    for upload in answer_files or []:
        data = await upload.read()
        if data:
            answer_payload.append((upload.filename or "answer", data))
    try:
        return paper_extract.start_extraction(
            connection,
            file_payload,
            answer_payload,
            profile_id=profile_id,
            model_id=(model_id or "").strip() or None,
        )
    except (ValueError, LookupError) as error:
        raise HTTPException(400, str(error)) from error


@router.get("/extractions/{job_id}")
def read_extraction(
    job_id: str,
    connection: sqlite3.Connection = Depends(get_db),
) -> dict:
    job = paper_extract.get_extraction(job_id)
    if job is None:
        raise HTTPException(404, "AI 识别任务不存在或已过期，请重新上传")
    return job
