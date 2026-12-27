"""Structured API errors with a request-scoped display language.

Existing endpoints still return legacy strings in many places. New and revised
flows raise ApiError so the frontend receives a stable machine code, fallback
message and optional parameters. The message itself follows X-UI-Language.
"""
from __future__ import annotations

from contextvars import ContextVar
from typing import Any, Mapping

LANGUAGE_HEADER = "X-UI-Language"
_LANGUAGE: ContextVar[str] = ContextVar("english_one_stop_api_language", default="zh")


def normalize_language(value: str | None) -> str:
    raw = str(value or "").strip().lower()
    return "en" if raw.startswith("en") else "zh"


def set_request_language(value: str | None):
    return _LANGUAGE.set(normalize_language(value))


def reset_request_language(token) -> None:
    _LANGUAGE.reset(token)


def request_language() -> str:
    return _LANGUAGE.get()


def choose(en: str, zh: str) -> str:
    return en if request_language() == "en" else zh


class ApiError(ValueError):
    """ValueError compatible error carrying a stable code and bilingual text."""

    def __init__(
        self,
        code: str,
        english: str,
        chinese: str | None = None,
        *,
        status_code: int = 400,
        params: Mapping[str, Any] | None = None,
    ) -> None:
        self.code = str(code)
        self.english = str(english)
        self.chinese = str(chinese if chinese is not None else english)
        self.status_code = int(status_code)
        self.params = dict(params or {})
        super().__init__(self.message)

    @property
    def message(self) -> str:
        return self.english if request_language() == "en" else self.chinese

    def detail(self) -> dict[str, Any]:
        payload: dict[str, Any] = {"code": self.code, "message": self.message}
        if self.params:
            payload["params"] = self.params
        return payload
