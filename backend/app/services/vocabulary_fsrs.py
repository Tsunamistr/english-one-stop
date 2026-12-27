"""FSRS scheduling helpers for vocabulary review cards.

Uses the official py-fsrs package (FSRS-6). Wall-clock timestamps in the study
database are local naive ISO strings, while FSRS requires UTC-aware datetimes;
all conversions stay inside this module.
"""
from __future__ import annotations

from datetime import datetime, timezone
from functools import lru_cache
from typing import Any, Mapping

try:  # pragma: no cover - import error is surfaced during review, with fallback
    from fsrs import Card, Rating, Scheduler, State
except Exception:  # pragma: no cover
    Card = Rating = Scheduler = State = None  # type: ignore[assignment]

RATING_KEYS = ("again", "hard", "know", "fluent")


def available() -> bool:
    return Scheduler is not None


@lru_cache(maxsize=1)
def _scheduler():
    return Scheduler(enable_fuzzing=False, desired_retention=0.9, maximum_interval=36500)


def _rating_map() -> dict[str, Any]:
    if Rating is None:
        return {}
    return {"again": Rating.Again, "hard": Rating.Hard, "know": Rating.Good, "fluent": Rating.Easy}


def utc_now() -> datetime:
    return datetime.now(timezone.utc)


def to_local_iso(value: datetime | None) -> str:
    if value is None:
        return ""
    return value.astimezone().replace(tzinfo=None).isoformat(timespec="seconds")


def parse_stored_utc(value: Any) -> datetime | None:
    """Interpret a stored wall-clock string (local time) as UTC-aware."""
    if value in (None, ""):
        return None
    try:
        parsed = datetime.fromisoformat(str(value).strip().replace("Z", "+00:00"))
    except ValueError:
        return None
    if parsed.tzinfo is None:
        parsed = parsed.astimezone()
    return parsed.astimezone(timezone.utc)


def _field(row: Any, key: str, default: Any = None) -> Any:
    if hasattr(row, "get"):
        try:
            return row.get(key, default)
        except Exception:
            pass
    try:
        return row[key]
    except (KeyError, IndexError, TypeError):
        return default


def _number(value: Any) -> float | None:
    try:
        number = float(value)
    except (TypeError, ValueError):
        return None
    return number if number > 0 else None


def card_from_row(row: Mapping[str, Any], now: datetime | None = None):
    """Rebuild the FSRS card stored on a vocabulary entry row."""
    if Card is None or State is None:
        raise RuntimeError("fsrs is unavailable")
    entry_id = int(_field(row, "id") or 0)
    state_value = int(_field(row, "fsrs_state") or 0)
    if state_value <= 0:
        return Card(card_id=entry_id or None)
    current = now or utc_now()
    due = parse_stored_utc(_field(row, "next_review_at")) or current
    step = _field(row, "fsrs_step")
    try:
        state = State(state_value)
    except ValueError:
        state = State.Learning
    return Card(
        card_id=entry_id or None,
        state=state,
        step=int(step) if step is not None else None,
        stability=_number(_field(row, "fsrs_stability")),
        difficulty=_number(_field(row, "fsrs_difficulty")),
        due=due,
        last_review=parse_stored_utc(_field(row, "last_reviewed_at")),
    )


def schedule_review(row: Mapping[str, Any], rating: str, now: datetime | None = None) -> dict[str, Any] | None:
    """Return the FSRS column updates for one rating, or None if unavailable."""
    mapping = _rating_map()
    if not available() or rating not in mapping:
        return None
    current = now or utc_now()
    try:
        card = card_from_row(row, current)
        next_card, _log = _scheduler().review_card(card, mapping[rating], current)
    except Exception:
        return None
    return {
        "fsrs_state": int(next_card.state),
        "fsrs_step": next_card.step,
        "fsrs_stability": round(float(next_card.stability or 0), 6),
        "fsrs_difficulty": round(float(next_card.difficulty or 0), 6),
        "next_review_at": to_local_iso(next_card.due),
        "last_reviewed_at": to_local_iso(next_card.last_review),
    }


def preview_intervals(row: Mapping[str, Any], now: datetime | None = None) -> dict[str, int]:
    """Seconds until the next review for each of the four ratings."""
    mapping = _rating_map()
    if not available():
        return {}
    current = now or utc_now()
    try:
        card = card_from_row(row, current)
        scheduler = _scheduler()
        preview: dict[str, int] = {}
        for key in RATING_KEYS:
            next_card, _log = scheduler.review_card(card, mapping[key], current)
            seconds = int(round((next_card.due - current).total_seconds()))
            preview[key] = max(60, seconds)
        return preview
    except Exception:
        return {}
