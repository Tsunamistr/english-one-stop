"""Local daily check-in statistics for the home page.

A day is lit when the app is opened on that local calendar day. No account or
network service is involved; everything lives in the local SQLite database.
"""
from __future__ import annotations

import sqlite3
from datetime import date, timedelta
from typing import Any

from ..api_errors import ApiError

WINDOW_WEEKS = 4


def _invalid_day() -> ApiError:
    return ApiError(
        "activity_day_invalid",
        "The check-in date is invalid.",
        "登录日期格式无效。",
        status_code=400,
    )


def _parse_day(value: str | None) -> date:
    if value is None or not str(value).strip():
        return date.today()
    text = str(value).strip()
    if len(text) != 10:
        raise _invalid_day()
    try:
        parsed = date.fromisoformat(text)
    except ValueError as error:
        raise _invalid_day() from error
    if parsed.isoformat() != text:
        raise _invalid_day()
    return parsed


def _active_dates(connection: sqlite3.Connection, anchor: date) -> list[date]:
    rows = connection.execute(
        "SELECT day FROM activity_days WHERE day <= ? ORDER BY day",
        (anchor.isoformat(),),
    ).fetchall()
    active: list[date] = []
    for row in rows:
        try:
            active.append(date.fromisoformat(str(row["day"])))
        except ValueError:
            continue
    return active


def _streaks(active: list[date], anchor: date) -> tuple[int, int]:
    """Return (current ending at anchor, longest consecutive run in history)."""
    ordered = sorted(set(active))
    longest = 0
    run = 0
    previous: date | None = None
    for item in ordered:
        if previous is not None and (item - previous).days == 1:
            run += 1
        else:
            run = 1
        longest = max(longest, run)
        previous = item
    active_set = set(ordered)
    current = 0
    cursor = anchor
    while cursor in active_set:
        current += 1
        cursor -= timedelta(days=1)
    return current, longest


def check_in(connection: sqlite3.Connection, day: str | None = None) -> dict[str, Any]:
    target = _parse_day(day)
    connection.execute(
        "INSERT OR IGNORE INTO activity_days (day) VALUES (?)",
        (target.isoformat(),),
    )
    connection.commit()
    return summary(connection, target.isoformat())


def summary(connection: sqlite3.Connection, day: str | None = None) -> dict[str, Any]:
    anchor = _parse_day(day)
    active = _active_dates(connection, anchor)
    current_streak, longest_streak = _streaks(active, anchor)
    total_days = len(set(active))

    # Calendar columns are Monday-to-Sunday weeks ending with the current week,
    # matching the Monday-first weekday header on the home page.
    week_start = anchor - timedelta(days=anchor.weekday())
    window_start = week_start - timedelta(weeks=WINDOW_WEEKS - 1)
    window_end = week_start + timedelta(days=6)
    window_days = [item for item in sorted(set(active)) if window_start <= item <= window_end]
    month_start = anchor.replace(day=1)
    next_month = date(anchor.year + (1 if anchor.month == 12 else 0), 1 if anchor.month == 12 else anchor.month + 1, 1)
    month_days = [item for item in sorted(set(active)) if month_start <= item < next_month]
    return {
        "today": anchor.isoformat(),
        "current_streak": current_streak,
        "longest_streak": longest_streak,
        "total_days": total_days,
        "window_days": len(window_days),
        "weeks": WINDOW_WEEKS,
        "window_start": window_start.isoformat(),
        "window_end": window_end.isoformat(),
        "days": [item.isoformat() for item in window_days],
        "month_days": [item.isoformat() for item in month_days],
    }


def year_days(connection: sqlite3.Connection, year: int | None = None) -> dict[str, Any]:
    target_year = date.today().year if year is None else int(year)
    if not 1900 <= target_year <= 2999:
        raise ApiError(
            "activity_year_invalid",
            "The check-in year is invalid.",
            "登录年份格式无效。",
            status_code=400,
        )
    rows = connection.execute(
        "SELECT day FROM activity_days WHERE day >= ? AND day < ? ORDER BY day",
        (f"{target_year:04d}-01-01", f"{target_year + 1:04d}-01-01"),
    ).fetchall()
    days: set[str] = set()
    for row in rows:
        raw = str(row["day"])
        try:
            parsed = date.fromisoformat(raw)
        except ValueError:
            continue
        if parsed.year == target_year:
            days.add(parsed.isoformat())
    return {"year": target_year, "days": sorted(days)}
