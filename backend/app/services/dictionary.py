"""Offline English–Chinese dictionary bundled from ECDICT (MIT).

The subset database ships gzip-compressed with the app and is unpacked lazily
into DATA_DIR/dictionary on first lookup. The runtime file is derived data and
not part of backups or sync.

Source: https://github.com/skywind3000/ECDICT
"""
from __future__ import annotations

import gzip
import sqlite3
import threading
from pathlib import Path
from typing import Any

from .. import config

ASSET_ARCHIVE = Path(__file__).resolve().parent.parent / "assets" / "ecdict-subset.sqlite.gz"

WORDBOOKS: dict[str, dict[str, str]] = {
    "kaoyan": {"en": "Postgraduate English", "zh": "考研英语大纲"},
    "cet4": {"en": "CET-4", "zh": "四级核心词"},
    "cet6": {"en": "CET-6", "zh": "六级核心词"},
    "gaokao": {"en": "Gaokao English", "zh": "高考英语"},
    "toefl": {"en": "TOEFL", "zh": "托福核心词"},
    "ielts": {"en": "IELTS", "zh": "雅思核心词"},
    "gre": {"en": "GRE", "zh": "GRE 核心词"},
}
WORDBOOK_ORDER = ("kaoyan", "cet4", "cet6", "gaokao", "ielts", "toefl", "gre")

TAG_LABELS: dict[str, dict[str, str]] = {
    "zk": {"en": "Middle school", "zh": "中考"},
    "gk": {"en": "Gaokao", "zh": "高考"},
    "cet4": {"en": "CET-4", "zh": "四级"},
    "cet6": {"en": "CET-6", "zh": "六级"},
    "ky": {"en": "Postgraduate", "zh": "考研"},
    "toefl": {"en": "TOEFL", "zh": "托福"},
    "ielts": {"en": "IELTS", "zh": "雅思"},
    "gre": {"en": "GRE", "zh": "GRE"},
}

EXCHANGE_LABELS: dict[str, dict[str, str]] = {
    "p": {"en": "Past", "zh": "过去式"},
    "d": {"en": "Past participle", "zh": "过去分词"},
    "i": {"en": "Present participle", "zh": "现在分词"},
    "3": {"en": "Third person", "zh": "第三人称单数"},
    "r": {"en": "Comparative", "zh": "比较级"},
    "t": {"en": "Superlative", "zh": "最高级"},
    "s": {"en": "Plural", "zh": "复数"},
}

_LOCK = threading.Lock()
_LOCAL = threading.local()
_QUERY_RE = None


class DictionaryUnavailable(RuntimeError):
    """The bundled dictionary file is missing or unreadable."""


def runtime_db_path() -> Path:
    return Path(config.DATA_DIR) / "dictionary" / "ecdict.sqlite"


def _ensure_runtime_database() -> Path:
    target = runtime_db_path()
    if target.exists() and target.stat().st_size > 0:
        return target
    with _LOCK:
        if target.exists() and target.stat().st_size > 0:
            return target
        if not ASSET_ARCHIVE.exists():
            raise DictionaryUnavailable("bundled dictionary archive is missing")
        target.parent.mkdir(parents=True, exist_ok=True)
        tmp = target.with_suffix(".sqlite.tmp")
        try:
            with gzip.open(ASSET_ARCHIVE, "rb") as source, open(tmp, "wb") as sink:
                while True:
                    chunk = source.read(1024 * 1024)
                    if not chunk:
                        break
                    sink.write(chunk)
            tmp.replace(target)
        finally:
            if tmp.exists():
                try:
                    tmp.unlink()
                except OSError:
                    pass
    return target


def _connection() -> sqlite3.Connection:
    path = _ensure_runtime_database()
    cached = getattr(_LOCAL, "connection", None)
    cached_path = getattr(_LOCAL, "path", None)
    if cached is not None and cached_path == path:
        return cached
    if cached is not None:
        try:
            cached.close()
        except sqlite3.Error:
            pass
    connection = sqlite3.connect(str(path))
    connection.row_factory = sqlite3.Row
    connection.execute("PRAGMA query_only = ON")
    _LOCAL.connection = connection
    _LOCAL.path = path
    return connection


def close_connections() -> None:
    """Close the current thread's cached dictionary connection."""
    connection = getattr(_LOCAL, "connection", None)
    if connection is not None:
        try:
            connection.close()
        except sqlite3.Error:
            pass
    _LOCAL.connection = None
    _LOCAL.path = None


def _clean_query(value: str) -> str:
    import re

    text = str(value or "").strip().replace("’", "'")
    text = re.sub(r"\s+", " ", text)
    if not text or len(text) > 64:
        return ""
    if not re.fullmatch(r"[A-Za-z][A-Za-z'.\- ]*", text):
        return ""
    return text


def _clean_phonetic(value: str) -> str:
    return str(value or "").strip().replace("ә", "ə").replace("ɡ", "g")[:80]


def _translation_lines(value: str, limit: int = 6) -> list[str]:
    lines: list[str] = []
    for raw in str(value or "").replace("\\n", "\n").splitlines():
        line = " ".join(raw.split()).strip()
        if not line:
            continue
        lines.append(line[:180])
        if len(lines) >= limit:
            break
    return lines


def _pos_summary(translation: str) -> str:
    import re

    labels: list[str] = []
    mapping = {
        "n": "n.", "v": "v.", "vt": "vt.", "vi": "vi.", "a": "adj.", "adj": "adj.",
        "ad": "adv.", "adv": "adv.", "prep": "prep.", "conj": "conj.", "pron": "pron.",
        "num": "num.", "art": "art.", "int": "interj.", "aux": "aux.", "abbr": "abbr.",
    }
    for line in str(translation or "").splitlines():
        match = re.match(r"\s*([a-z]+)\.\s", line)
        if not match:
            continue
        key = match.group(1)
        mapped = mapping.get(key)
        if mapped and mapped not in labels:
            labels.append(mapped)
    return " / ".join(labels[:4])


def _exchange_forms(exchange: str) -> list[dict[str, str]]:
    forms: list[dict[str, str]] = []
    seen: set[str] = set()
    for item in str(exchange or "").split("/"):
        if ":" not in item:
            continue
        code, form = item.split(":", 1)
        if code not in EXCHANGE_LABELS:
            continue
        form = form.strip()
        if not form or form.lower() in seen:
            continue
        seen.add(form.lower())
        labels = EXCHANGE_LABELS[code]
        forms.append({"code": code, "form": form[:60], "label_en": labels["en"], "label_zh": labels["zh"]})
        if len(forms) >= 8:
            break
    return forms


def _format_row(row: sqlite3.Row, query: str = "", *, resolved_from: str = "", match: str = "exact") -> dict[str, Any]:
    translation = str(row["translation"] or "")
    lines = _translation_lines(translation)
    tags = [tag for tag in str(row["tag"] or "").split() if tag in TAG_LABELS]
    headword = str(row["word"] or "")
    lemma = ""
    for item in str(row["exchange"] or "").split("/"):
        if item.startswith("0:"):
            lemma = item[2:].strip()
            break
    return {
        "word": headword,
        "query": query or headword,
        "resolved_from": resolved_from,
        "match": match,
        "lemma": lemma if lemma and lemma.lower() != headword.lower() else "",
        "phonetic": _clean_phonetic(row["phonetic"]),
        "meanings": lines,
        "summary": "；".join(lines[:4])[:400],
        "pos_summary": _pos_summary(translation),
        "tags": tags,
        "tag_labels": [{"code": tag, **TAG_LABELS[tag]} for tag in tags],
        "collins": int(row["collins"] or 0),
        "oxford": bool(int(row["oxford"] or 0)),
        "bnc": int(row["bnc"] or 0),
        "frq": int(row["frq"] or 0),
        "exchange": _exchange_forms(row["exchange"]),
    }


def _select_word(connection: sqlite3.Connection, word: str) -> sqlite3.Row | None:
    return connection.execute(
        "SELECT word, phonetic, translation, pos, collins, oxford, tag, bnc, frq, exchange "
        "FROM dictionary WHERE word = ? COLLATE NOCASE LIMIT 1",
        (word,),
    ).fetchone()


def _lemma_candidates(query: str) -> list[str]:
    import re

    q = query.lower()
    candidates: list[str] = []
    if q.endswith("ies") and len(q) > 4:
        candidates.append(q[:-3] + "y")
    if q.endswith("es") and len(q) > 3:
        candidates.append(q[:-2])
        candidates.append(q[:-1])
    if q.endswith("s") and len(q) > 3 and not q.endswith("ss"):
        candidates.append(q[:-1])
    if q.endswith("ied") and len(q) > 4:
        candidates.append(q[:-3] + "y")
    if q.endswith("ed") and len(q) > 3:
        candidates.append(q[:-2])
        candidates.append(q[:-1])
        if len(q) > 4 and q[-3] == q[-4]:
            candidates.append(q[:-3])
    if q.endswith("ing") and len(q) > 4:
        candidates.append(q[:-3])
        candidates.append(q[:-3] + "e")
        if len(q) > 5 and q[-4] == q[-5]:
            candidates.append(q[:-4])
    if q.endswith("ier") and len(q) > 4:
        candidates.append(q[:-3] + "y")
    if q.endswith("iest") and len(q) > 5:
        candidates.append(q[:-4] + "y")
    if q.endswith("er") and len(q) > 3:
        candidates.append(q[:-2])
        candidates.append(q[:-1])
    if q.endswith("est") and len(q) > 4:
        candidates.append(q[:-3])
        candidates.append(q[:-2])
    if q.endswith("ly") and len(q) > 3:
        candidates.append(q[:-2])
    if q.endswith("ily") and len(q) > 4:
        candidates.append(q[:-3] + "y")
    seen: set[str] = set()
    result: list[str] = []
    for item in candidates:
        if item and item not in seen and re.fullmatch(r"[a-z][a-z'\-]*", item):
            seen.add(item)
            result.append(item)
    return result[:10]


def lookup(term: str) -> dict[str, Any]:
    """Look up a word or short phrase, resolving inflections when possible."""
    query = _clean_query(term)
    empty: dict[str, Any] = {
        "query": str(term or "").strip(),
        "found": False,
        "entry": None,
        "resolved_from": "",
        "match": "",
        "suggestions": [],
    }
    if not query:
        return empty
    connection = _connection()
    row = _select_word(connection, query)
    if row is not None:
        return {**empty, "found": True, "entry": _format_row(row, query), "match": "exact"}
    inflection = connection.execute(
        "SELECT word FROM inflections WHERE form = ? COLLATE NOCASE LIMIT 1", (query.lower(),)
    ).fetchone()
    if inflection is not None:
        base = inflection["word"]
        row = _select_word(connection, base)
        if row is not None:
            entry = _format_row(row, query, resolved_from=query, match="inflection")
            return {**empty, "found": True, "entry": entry, "resolved_from": query, "match": "inflection"}
    for candidate in _lemma_candidates(query):
        row = _select_word(connection, candidate)
        if row is not None:
            entry = _format_row(row, query, resolved_from=query, match="lemma")
            return {**empty, "found": True, "entry": entry, "resolved_from": query, "match": "lemma"}
    prefix = query.replace("'", "").lower()
    suggestions = []
    for item in connection.execute(
        "SELECT word, phonetic, translation FROM dictionary "
        "WHERE word >= ? COLLATE NOCASE AND word < ? COLLATE NOCASE "
        "ORDER BY collins DESC, CASE WHEN frq > 0 THEN frq ELSE 999999 END, length(word) LIMIT 6",
        (prefix, prefix + "\uffff"),
    ).fetchall():
        suggestions.append({
            "word": item["word"],
            "phonetic": _clean_phonetic(item["phonetic"]),
            "summary": "；".join(_translation_lines(item["translation"] or "", 2))[:120],
        })
    return {**empty, "suggestions": suggestions}


def compare_forms(term: str) -> list[dict[str, str]]:
    """Return close spelling suggestions for a word not found in the dictionary."""
    query = _clean_query(term)
    if not query:
        return []
    connection = _connection()
    prefix = query.lower()
    rows = connection.execute(
        "SELECT word, phonetic, translation FROM dictionary "
        "WHERE word >= ? COLLATE NOCASE AND word < ? COLLATE NOCASE "
        "ORDER BY collins DESC, length(word) LIMIT 6",
        (prefix, prefix + "\uffff"),
    ).fetchall()
    return [{
        "word": row["word"],
        "phonetic": _clean_phonetic(row["phonetic"]),
        "summary": "；".join(_translation_lines(row["translation"] or "", 2))[:120],
    } for row in rows]


def wordbooks() -> list[dict[str, Any]]:
    connection = _connection()
    totals = {row["wordbook"]: int(row["total"]) for row in connection.execute(
        "SELECT wordbook, COUNT(*) AS total FROM wordbook_words GROUP BY wordbook"
    )}
    result: list[dict[str, Any]] = []
    for key in WORDBOOK_ORDER:
        if key not in totals:
            continue
        result.append({
            "key": key,
            "label_en": WORDBOOKS[key]["en"],
            "label_zh": WORDBOOKS[key]["zh"],
            "total": totals.get(key, 0),
        })
    return result


def valid_wordbook(book: str) -> bool:
    return book in WORDBOOKS


def book_words(book: str) -> list[str]:
    if book not in WORDBOOKS:
        return []
    connection = _connection()
    return [row["word"] for row in connection.execute(
        "SELECT word FROM wordbook_words WHERE wordbook = ? ORDER BY rank", (book,)
    )]


def book_total(book: str) -> int:
    if book not in WORDBOOKS:
        return 0
    connection = _connection()
    row = connection.execute(
        "SELECT COUNT(*) AS total FROM wordbook_words WHERE wordbook = ?", (book,)
    ).fetchone()
    return int(row["total"] if row else 0)


def book_page(book: str, offset: int, limit: int) -> list[dict[str, Any]]:
    """Return formatted dictionary entries from a wordbook page (by frequency rank)."""
    if book not in WORDBOOKS:
        return []
    connection = _connection()
    rows = connection.execute(
        "SELECT d.word, d.phonetic, d.translation, d.pos, d.collins, d.oxford, d.tag, d.bnc, d.frq, d.exchange "
        "FROM wordbook_words w JOIN dictionary d ON d.word = w.word COLLATE NOCASE "
        "WHERE w.wordbook = ? ORDER BY w.rank LIMIT ? OFFSET ?",
        (book, max(1, min(100, int(limit))), max(0, int(offset))),
    ).fetchall()
    return [_format_row(row) for row in rows]


def word_rank(book: str, word: str) -> int | None:
    connection = _connection()
    row = connection.execute(
        "SELECT rank FROM wordbook_words WHERE wordbook = ? AND word = ? COLLATE NOCASE LIMIT 1",
        (book, word),
    ).fetchone()
    return int(row["rank"]) if row else None
