"""Prompt template loading for AI whole-paper extraction."""
from __future__ import annotations

import re
from functools import lru_cache
from pathlib import Path
from typing import Any

_PROMPT_DIR = Path(__file__).with_name("prompts") / "paper_extract"
_PLACEHOLDER = re.compile(r"\{\{([a-zA-Z_][a-zA-Z0-9_]*)\}\}")


@lru_cache(maxsize=None)
def read_prompt(name: str) -> str:
    return (_PROMPT_DIR / name).read_text(encoding="utf-8").strip()


def render_prompt(name: str, values: dict[str, Any] | None = None) -> str:
    template = read_prompt(name)
    if values is None:
        return template

    def replace(match: re.Match[str]) -> str:
        key = match.group(1)
        if key not in values:
            raise KeyError(f"prompt template placeholder missing: {key}")
        return str(values[key])

    return _PLACEHOLDER.sub(replace, template)


def outline_system() -> str:
    return read_prompt("outline_system.txt")


def section_system() -> str:
    return read_prompt("section_system.txt")


def schema_template(name: str, values: dict[str, Any] | None = None) -> str:
    return render_prompt(name, values)
