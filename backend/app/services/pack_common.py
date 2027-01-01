"""Shared canonicalization helpers for bank packages and whole-paper packages."""
from __future__ import annotations

import hashlib
import json
import re
from typing import Any

EXTERNAL_KEY_RE = re.compile(r"^[A-Za-z0-9][A-Za-z0-9._:-]{2,199}$")
SEMVER_RE = re.compile(r"^\d+\.\d+\.\d+(?:-[0-9A-Za-z.-]+)?$")


def normalize_json_numbers(value: Any) -> Any:
    """Match JSON.stringify and the other platforms: 1.0 and 1 are the same number."""
    if isinstance(value, float) and value.is_integer():
        return int(value)
    if isinstance(value, list):
        return [normalize_json_numbers(item) for item in value]
    if isinstance(value, dict):
        return {key: normalize_json_numbers(item) for key, item in value.items()}
    return value


def canonical_json(value: Any, *, normalize_numbers: bool = False) -> str:
    payload = normalize_json_numbers(value) if normalize_numbers else value
    return json.dumps(payload, ensure_ascii=False, sort_keys=True, separators=(",", ":"))


def canonical_digest(value: Any, *, normalize_numbers: bool = False) -> str:
    return hashlib.sha256(
        canonical_json(value, normalize_numbers=normalize_numbers).encode("utf-8")
    ).hexdigest()
