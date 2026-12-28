from __future__ import annotations

import sqlite3
from typing import Literal

from fastapi import APIRouter, Depends, Query

from ..database import get_db
from ..schemas import (
    ReadingArticleUpdate,
    ReadingFeedCreate,
    ReadingFeedUpdate,
    ReadingOpmlImport,
    ReadingRefreshRequest,
)
from ..services import reading as service

router = APIRouter(prefix="/reading", tags=["reading"])


@router.get("/feeds")
def reading_feeds(connection: sqlite3.Connection = Depends(get_db)) -> dict:
    return {"feeds": service.list_feeds(connection)}


@router.post("/feeds")
def reading_add_feed(request: ReadingFeedCreate, connection: sqlite3.Connection = Depends(get_db)) -> dict:
    return service.add_feed(connection, request.model_dump(), fetch=True)


@router.post("/feeds/refresh")
def reading_refresh_feeds(
    request: ReadingRefreshRequest | None = None,
    connection: sqlite3.Connection = Depends(get_db),
) -> dict:
    feed_id = request.feed_id if request is not None else None
    return service.refresh_feeds(connection, feed_id)


@router.patch("/feeds/{feed_id}")
def reading_update_feed(
    feed_id: int,
    request: ReadingFeedUpdate,
    connection: sqlite3.Connection = Depends(get_db),
) -> dict:
    return service.update_feed(connection, feed_id, request.model_dump(exclude_none=True))


@router.delete("/feeds/{feed_id}")
def reading_delete_feed(feed_id: int, connection: sqlite3.Connection = Depends(get_db)) -> dict:
    return service.delete_feed(connection, feed_id)


@router.post("/opml")
def reading_import_opml(request: ReadingOpmlImport, connection: sqlite3.Connection = Depends(get_db)) -> dict:
    return service.import_opml(connection, request.opml)


def _parse_feed_ids(raw: str) -> list[int]:
    ids: list[int] = []
    for part in str(raw or "").split(","):
        try:
            value = int(part.strip())
        except ValueError:
            continue
        if value >= 1 and value not in ids:
            ids.append(value)
        if len(ids) >= 100:
            break
    return ids


@router.get("/articles")
def reading_articles(
    state: Literal["all", "unread", "saved"] = "all",
    feed_id: int | None = Query(default=None, ge=1),
    feed_ids: str = Query(default="", max_length=1200),
    search: str = Query(default="", max_length=120),
    sort: Literal["latest", "exam"] = "latest",
    limit: int = Query(default=50, ge=1, le=100),
    offset: int = Query(default=0, ge=0),
    connection: sqlite3.Connection = Depends(get_db),
) -> dict:
    return service.list_articles(
        connection, state=state, feed_id=feed_id, feed_ids=_parse_feed_ids(feed_ids),
        search=search, sort=sort, limit=limit, offset=offset,
    )


@router.get("/articles/{article_id}")
def reading_article(article_id: int, connection: sqlite3.Connection = Depends(get_db)) -> dict:
    return service.get_article(connection, article_id)


@router.patch("/articles/{article_id}")
def reading_update_article(
    article_id: int,
    request: ReadingArticleUpdate,
    connection: sqlite3.Connection = Depends(get_db),
) -> dict:
    return service.update_article(connection, article_id, request.model_dump(exclude_none=True))
