"""Build the offline dictionary subset bundled with English One-Stop.

Source: ECDICT (https://github.com/skywind3000/ECDICT), MIT License.
Usage: python tools/build_ecdict_dict.py path/to/ecdict.csv
Output: backend/app/assets/ecdict-subset.sqlite.gz
"""
from __future__ import annotations

import csv
import gzip
import os
import shutil
import sqlite3
import sys
import tempfile
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
OUT = ROOT / "backend" / "app" / "assets" / "ecdict-subset.sqlite.gz"
csv.field_size_limit(10**9)

WORDBOOKS = {
    "kaoyan": ("ky",),
    "cet4": ("cet4",),
    "cet6": ("cet6",),
    "gaokao": ("gk",),
    "toefl": ("toefl",),
    "ielts": ("ielts",),
    "gre": ("gre",),
}

def _int(v):
    try:
        return max(0, int(str(v or "0").strip() or 0))
    except ValueError:
        return 0

def _keep(row, tags):
    if tags:
        return True
    if _int(row.get("collins")) > 0 or _int(row.get("oxford")) > 0:
        return True
    for key in ("bnc", "frq"):
        n = _int(row.get(key))
        if 0 < n <= 30000:
            return True
    return False

def main(src: str) -> None:
    workdir = Path(tempfile.mkdtemp(prefix="ecdict-"))
    db_path = workdir / "ecdict.sqlite"
    db = sqlite3.connect(db_path)
    db.executescript("""
        PRAGMA journal_mode=OFF; PRAGMA synchronous=OFF;
        CREATE TABLE dictionary (
            word TEXT PRIMARY KEY COLLATE NOCASE,
            phonetic TEXT NOT NULL DEFAULT '',
            translation TEXT NOT NULL DEFAULT '',
            pos TEXT NOT NULL DEFAULT '',
            collins INTEGER NOT NULL DEFAULT 0,
            oxford INTEGER NOT NULL DEFAULT 0,
            tag TEXT NOT NULL DEFAULT '',
            bnc INTEGER NOT NULL DEFAULT 0,
            frq INTEGER NOT NULL DEFAULT 0,
            exchange TEXT NOT NULL DEFAULT ''
        );
        CREATE TABLE inflections (form TEXT PRIMARY KEY COLLATE NOCASE, word TEXT NOT NULL COLLATE NOCASE);
        CREATE TABLE wordbook_words (wordbook TEXT NOT NULL, word TEXT NOT NULL COLLATE NOCASE, rank INTEGER NOT NULL, PRIMARY KEY (wordbook, word));
    """)
    rows = []
    inflections = []
    wordbook_rows = []
    books_keys = {name: tuple(keys) for name, keys in WORDBOOKS.items()}
    with open(src, encoding="utf-8", newline="") as fh:
        reader = csv.DictReader(fh)
        for raw in reader:
            word = (raw.get("word") or "").strip()
            if not word or len(word) > 64:
                continue
            tags = tuple(t for t in (raw.get("tag") or "").split() if t)
            if not _keep(raw, tags):
                continue
            translation = (raw.get("translation") or "").strip()
            definition = (raw.get("definition") or "").strip()
            if not translation and not definition:
                continue
            # Keep the bundled footprint small: Chinese meanings only; English
            # definitions are the bulk of ECDICT and compress poorly.
            exchange = (raw.get("exchange") or "").strip()
            rows.append((
                word,
                (raw.get("phonetic") or "").strip()[:80],
                (translation[:1600] or definition[:800]),
                (raw.get("pos") or "").strip()[:80],
                _int(raw.get("collins")),
                _int(raw.get("oxford")),
                " ".join(tags)[:80],
                _int(raw.get("bnc")),
                _int(raw.get("frq")),
                exchange[:400],
            ))
            # exchange: d:past/p:past/.../0:lemma/1:form
            lemma = ""
            forms = []
            for item in exchange.split("/"):
                if ":" not in item:
                    continue
                code, form = item.split(":", 1)
                form = form.strip().lower()
                if not form or not form.replace("-", "").replace("'", "").replace(" ", "").isalpha():
                    continue
                if code == "0":
                    lemma = form
                elif code in ("p", "d", "i", "3", "r", "t", "s"):
                    forms.append(form)
            if lemma and lemma != word.lower():
                inflections.append((word.lower(), lemma))
            for form in forms:
                if form != word.lower():
                    inflections.append((form, word))
            frq, bnc = rows[-1][8], rows[-1][7]
            for name, keys in books_keys.items():
                if any(k in tags for k in keys):
                    wordbook_rows.append((name, word, (frq or bnc or 999999, frq == 0, word.lower())))
    db.executemany("INSERT OR IGNORE INTO dictionary VALUES (?,?,?,?,?,?,?,?,?,?)", rows)
    rank = {}
    for item in sorted(wordbook_rows, key=lambda x: (x[0], x[2][0], x[2][1], x[2][2])):
        name, word, _ = item
        if (name, word) in rank:
            continue
        rank[(name, word)] = sum(1 for (n, _) in rank if n == name) + 1
    db.executemany("INSERT OR IGNORE INTO wordbook_words VALUES (?,?,?)", [(n, w, r) for (n, w), r in rank.items()])
    # Prefer lemma direction when the same form appears more than once.
    cleaned = {}
    for form, word in inflections:
        if form and word and form not in cleaned:
            cleaned[form] = word
    # keep only forms that are not themselves headwords only when the form has no entry
    db.executemany("INSERT OR IGNORE INTO inflections VALUES (?,?)", cleaned.items())
    db.commit()
    counts = {n: db.execute("SELECT COUNT(*) FROM wordbook_words WHERE wordbook=?", (n,)).fetchone()[0] for n in WORDBOOKS}
    db.execute("ANALYZE")
    db.commit()
    db.close()
    with open(db_path, "rb") as fin, gzip.open(OUT, "wb", compresslevel=9) as fout:
        shutil.copyfileobj(fin, fout, 1024 * 1024)
    print("dictionary rows", len(rows), "inflections", len(cleaned), "books", counts)
    print("wrote", OUT.relative_to(ROOT), "bytes", OUT.stat().st_size)
    shutil.rmtree(workdir, ignore_errors=True)

if __name__ == "__main__":
    main(sys.argv[1])

