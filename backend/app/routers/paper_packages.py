from __future__ import annotations

import sqlite3

from fastapi import APIRouter, Depends, HTTPException

from ..database import get_db
from ..schemas import WholePaperPackagePayload
from ..services import paper_packages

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
