from __future__ import annotations

import sqlite3

from fastapi import APIRouter, Depends, Query

from ..database import get_db
from ..schemas import ActivityCheckIn
from ..services import activity as service

router = APIRouter(prefix="/activity", tags=["activity"])


@router.post("/check-in")
def activity_check_in(
    request: ActivityCheckIn | None = None,
    connection: sqlite3.Connection = Depends(get_db),
) -> dict:
    return service.check_in(connection, request.day if request is not None else None)


@router.get("/year")
def activity_year(
    year: int | None = Query(default=None, ge=1900, le=2999),
    connection: sqlite3.Connection = Depends(get_db),
) -> dict:
    return service.year_days(connection, year)
