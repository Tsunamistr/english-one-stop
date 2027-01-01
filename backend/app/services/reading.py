"""Reading module: RSS/Atom feeds, article cache and local reading library.

Feeds are fetched at the user's request (or when a stale library is opened) and
stored locally. Article HTML is sanitised with a strict whitelist before it is
cached or shown. Saved articles stay local and are not packaged into bank package files.
"""
from __future__ import annotations

import concurrent.futures
import hashlib
import re
from functools import lru_cache
import sqlite3
import xml.etree.ElementTree as ET
from datetime import datetime, timezone
from html import escape
from typing import Any
from urllib.parse import urljoin, urlparse

import feedparser
import httpx
from lxml import html as lxml_html

from ..api_errors import ApiError
from . import dictionary

FEED_TIMEOUT_SECONDS = 15.0
MAX_FEED_BYTES = 6 * 1024 * 1024
MAX_CONTENT_CHARS = 400_000
MAX_ENTRIES_PER_FEED = 30
KEEP_ARTICLES_PER_FEED = 100
MAX_OPML_FEEDS = 100
FEED_USER_AGENT = "Mozilla/5.0 (Windows NT 10.0; Win64; x64) EnglishOneStop/1.0 RSS Reader"

BUILTIN_FEEDS: tuple[dict[str, Any], ...] = (
    {
        "builtin_key": "conversation-politics",
        "title": "The Conversation · Politics + Society",
        "url": "https://theconversation.com/us/politics/articles.atom",
        "site_url": "https://theconversation.com/us/politics",
        "description": "Politics, government and society explained by academics. Full-text feed under CC BY-ND 4.0.",
        "category": "society",
        "license": "CC BY-ND 4.0",
    },
    {
        "builtin_key": "conversation-economy",
        "title": "The Conversation · Economy",
        "url": "https://theconversation.com/us/business/articles.atom",
        "site_url": "https://theconversation.com/us/business",
        "description": "Economy, business, work and finance. Full-text feed under CC BY-ND 4.0.",
        "category": "economy",
        "license": "CC BY-ND 4.0",
    },
    {
        "builtin_key": "conversation-education",
        "title": "The Conversation · Education",
        "url": "https://theconversation.com/us/education/articles.atom",
        "site_url": "https://theconversation.com/us/education",
        "description": "Schools, universities, learning and education policy. Full-text feed under CC BY-ND 4.0.",
        "category": "education",
        "license": "CC BY-ND 4.0",
    },
    {
        "builtin_key": "conversation-arts",
        "title": "The Conversation · Arts + Culture",
        "url": "https://theconversation.com/us/arts/articles.atom",
        "site_url": "https://theconversation.com/us/arts",
        "description": "Books, film, art, history and culture. Full-text feed under CC BY-ND 4.0.",
        "category": "culture",
        "license": "CC BY-ND 4.0",
    },
    {
        "builtin_key": "conversation-health",
        "title": "The Conversation · Health",
        "url": "https://theconversation.com/us/health/articles.atom",
        "site_url": "https://theconversation.com/us/health",
        "description": "Medicine, public health, psychology and wellbeing. Full-text feed under CC BY-ND 4.0.",
        "category": "health",
        "license": "CC BY-ND 4.0",
    },
    {
        "builtin_key": "conversation-environment",
        "title": "The Conversation · Environment",
        "url": "https://theconversation.com/us/environment/articles.atom",
        "site_url": "https://theconversation.com/us/environment",
        "description": "Climate, energy, ecology and sustainability. Full-text feed under CC BY-ND 4.0.",
        "category": "environment",
        "license": "CC BY-ND 4.0",
    },
    {
        "builtin_key": "mit-tech-review-ai",
        "title": "MIT Technology Review · AI",
        "url": "https://www.technologyreview.com/topic/artificial-intelligence/feed/",
        "site_url": "https://www.technologyreview.com/topic/artificial-intelligence/",
        "description": "In-depth reporting and analysis on artificial intelligence, its science, economy and society. Full-text RSS feed; articles link to the original.",
        "category": "science",
        "license": "RSS feed · personal reading",
    },
    {
        "builtin_key": "cgtn-china",
        "title": "CGTN · China",
        "url": "https://www.cgtn.com/subscribe/rss/section/china.xml",
        "site_url": "https://www.cgtn.com/china",
        "description": "China news, society, technology and everyday life from CGTN, China's English-language international broadcaster. Full-text RSS feed; articles link to the original.",
        "category": "society",
        "license": "RSS feed · personal reading",
    },
    {
        "builtin_key": "cgtn-business",
        "title": "CGTN · Business",
        "url": "https://www.cgtn.com/subscribe/rss/section/business.xml",
        "site_url": "https://www.cgtn.com/business",
        "description": "China's economy, companies, markets and trade explained by CGTN. Full-text RSS feed; articles link to the original.",
        "category": "economy",
        "license": "RSS feed · personal reading",
    },
    {
        "builtin_key": "cgtn-culture",
        "title": "CGTN · Culture",
        "url": "https://www.cgtn.com/subscribe/rss/section/culture.xml",
        "site_url": "https://www.cgtn.com/culture",
        "description": "Arts, film, music, heritage and cultural trends in China and beyond from CGTN. Full-text RSS feed; articles link to the original.",
        "category": "culture",
        "license": "RSS feed · personal reading",
    },
    {
        "builtin_key": "cgtn-opinion",
        "title": "CGTN · Opinion",
        "url": "https://www.cgtn.com/subscribe/rss/section/opinion.xml",
        "site_url": "https://www.cgtn.com/opinion",
        "description": "Commentary and analysis on China, global affairs and international issues, giving Chinese perspectives. Full-text RSS feed; articles link to the original.",
        "category": "society",
        "license": "RSS feed · personal reading",
    },
    {
        "builtin_key": "pandaily-china-tech",
        "title": "Pandaily · China Tech",
        "url": "https://pandaily.com/feed/",
        "site_url": "https://pandaily.com",
        "description": "China's technology, AI, electric-vehicle and startup stories in English. Full-text RSS feed; articles link to the original.",
        "category": "science",
        "license": "RSS feed · personal reading",
    },
)

# Topic keyword groups tuned to common postgraduate / CET reading themes.
TOPIC_KEYWORDS: dict[str, tuple[str, ...]] = {
    "society": ("society", "social", "community", "family", "gender", "race", "immigra", "inequal", "urban", "city", "housing", "crime", "police", "media", "youth", "generation", "population", "rural", "poverty", "welfare"),
    "politics": ("politic", "government", "congress", "parliament", "election", "senate", "vote", "democracy", "policy", "president", "minister", "lawmaker", "court", "constitution", "war", "diploma", "republican", "democrat"),
    "economy": ("econom", "business", "market", "trade", "finance", "financial", "bank", "inflation", "tax", "company", "industry", "worker", "job", "employment", "wage", "invest", "profit", "consumer", "price", "tariff", "startup"),
    "education": ("educat", "student", "school", "university", "college", "teacher", "learning", "curriculum", "exam", "campus", "classroom", "degree", "tuition", "literacy", "academic", "scholarship"),
    "culture": ("culture", "cultural", "arts", "artist", "artists", "artwork", "artworks", "book", "books", "film", "films", "music", "museum", "museums", "literature", "literary", "history", "histor", "theatre", "theater", "novel", "novels", "author", "authors", "painting", "paintings", "festival", "festivals", "religion", "architecture", "poet", "poetry", "exhibition"),
    "health": ("health", "disease", "medical", "medicine", "doctor", "hospital", "patient", "mental", "diet", "sleep", "cancer", "virus", "vaccine", "therapy", "clinic", "drug", "nutrition", "disorder", "symptom"),
    "environment": ("climate", "environment", "energy", "carbon", "pollution", "nature", "wildlife", "species", "ocean", "forest", "sustainab", "ecolog", "biodivers", "emission", "renewable", "water", "planet", "temperature"),
    "psychology": ("psycholog", "behaviour", "behavior", "emotion", "memory", "attention", "anxiety", "depress", "happiness", "cognitive", "personality", "motivation", "stress", "loneliness", "habit", "mind", "empathy"),
    "science": ("science", "scientist", "research", "space", "nasa", "physics", "biology", "genome", "technology", "algorithm", "artificial intelligence", "robot", "quantum", "experiment", "laboratory", "discovery", "astronomy"),
}

SUPERSEDED_BUILTIN_KEYS = (
    "conversation", "nasa", "sciencedaily",   # v1: science-heavy feeds
    "psyche", "smithsonian", "npr",           # v2: summary-only feeds, removed in v3
)
# v5: mainland English-language outlets added after the first seven built-ins.
V5_BUILTIN_KEYS = (
    "cgtn-china", "cgtn-business", "cgtn-culture", "cgtn-opinion", "pandaily-china-tech",
)

DROP_TAGS = {
    "script", "style", "noscript", "iframe", "object", "embed", "form", "input",
    "button", "select", "textarea", "svg", "canvas", "video", "audio", "source",
    "link", "meta", "base", "template", "frame", "frameset", "applet",
}
ALLOWED_TAGS = {
    "p", "br", "hr", "h1", "h2", "h3", "h4", "blockquote", "ul", "ol", "li",
    "strong", "b", "em", "i", "u", "s", "a", "img", "figure", "figcaption",
    "pre", "code", "table", "thead", "tbody", "tfoot", "tr", "td", "th",
    "sup", "sub", "span", "div", "section", "article", "header", "footer",
    "dl", "dt", "dd", "mark", "del", "ins",
}


def utc_now_iso() -> str:
    return datetime.now(timezone.utc).isoformat(timespec="seconds")


def _reading_error(code: str, english: str, chinese: str, status_code: int = 400) -> ApiError:
    return ApiError(code, english, chinese, status_code=status_code)


def normalize_feed_url(url: str) -> str:
    raw = str(url or "").strip()
    if not raw or len(raw) > 2048:
        raise _reading_error("reading_feed_invalid_url", "Enter a valid http(s) feed URL.", "请输入有效的 http(s) RSS 地址。")
    parsed = urlparse(raw)
    if parsed.scheme not in {"http", "https"} or not parsed.netloc or parsed.username or parsed.password:
        raise _reading_error("reading_feed_invalid_url", "Enter a valid http(s) feed URL.", "请输入有效的 http(s) RSS 地址。")
    return raw


def clean_text(value: Any) -> str:
    return re.sub(r"\s+", " ", str(value or "")).strip()


def _plain_text_from_html(raw: str) -> str:
    raw = str(raw or "").strip()
    if not raw:
        return ""
    try:
        fragment = lxml_html.fragment_fromstring(raw, create_parent="div")
        return clean_text(fragment.text_content())
    except Exception:
        return clean_text(re.sub(r"<[^>]+>", " ", raw))


def _safe_http_url(value: str, base: str) -> str:
    url = clean_text(value)
    if not url:
        return ""
    resolved = urljoin(base, url)
    if urlparse(resolved).scheme not in {"http", "https"}:
        return ""
    return resolved[:2000]


def sanitize_article_html(raw: str, base_url: str) -> str:
    raw = str(raw or "").strip()
    if not raw:
        return ""
    if len(raw) > MAX_CONTENT_CHARS:
        raw = raw[:MAX_CONTENT_CHARS]
    try:
        root = lxml_html.fragment_fromstring(raw, create_parent="div")
    except Exception:
        text = _plain_text_from_html(raw)
        return f"<p>{escape(text)}</p>" if text else ""
    for element in list(root.iterdescendants()):
        if not isinstance(element.tag, str):
            parent = element.getparent()
            if parent is not None:
                parent.remove(element)
            continue
        if element.getparent() is None:
            continue
        tag = element.tag.lower()
        if tag in DROP_TAGS:
            element.drop_tree()
            continue
        if tag not in ALLOWED_TAGS:
            element.drop_tag()
            continue
        attributes = dict(element.attrib)
        for name in list(element.attrib):
            del element.attrib[name]
        if tag == "a":
            href = _safe_http_url(attributes.get("href", ""), base_url)
            if href:
                if href.lower().startswith(("http://", "https://")):
                    element.set("href", href)
                    element.set("target", "_blank")
                    element.set("rel", "noopener noreferrer")
                else:
                    del element.attrib["href"]
        elif tag == "img":
            src = _safe_http_url(attributes.get("src", "") or attributes.get("data-src", ""), base_url)
            if not src:
                element.drop_tag()
                continue
            element.set("src", src)
            alt = clean_text(attributes.get("alt", ""))[:200]
            element.set("alt", alt)
            element.set("loading", "lazy")
            element.set("decoding", "async")
            element.set("referrerpolicy", "no-referrer")
        elif tag in {"td", "th"}:
            for key in ("colspan", "rowspan"):
                val = str(attributes.get(key, "")).strip()
                if val.isdigit() and 1 <= int(val) <= 20:
                    element.set(key, val)
        if tag == "h1":
            element.tag = "h2"
    parts = []
    for child in root:
        try:
            parts.append(lxml_html.tostring(child, encoding="unicode", method="html"))
        except Exception:
            continue
    return "".join(parts)[:MAX_CONTENT_CHARS]


def _entry_published_at(entry: Any) -> str:
    for key in ("published_parsed", "updated_parsed", "created_parsed"):
        value = entry.get(key)
        if value:
            try:
                return datetime(*value[:6], tzinfo=timezone.utc).isoformat(timespec="seconds")
            except Exception:
                continue
    return utc_now_iso()


def _entry_content(entry: Any) -> str:
    candidates: list[str] = []
    contents = entry.get("content") or []
    if isinstance(contents, list):
        for item in contents:
            value = item.get("value") if isinstance(item, dict) else None
            if value:
                candidates.append(str(value))
    summary = entry.get("summary") or entry.get("description") or ""
    if summary:
        candidates.append(str(summary))
    if not candidates:
        return ""
    # Prefer the richest full-text body available in the feed.
    return max(candidates, key=len)


def _first_image(html_text: str) -> str:
    if not html_text:
        return ""
    match = re.search(r'<img[^>]+src="(https?://[^"]+)"', html_text)
    return match.group(1) if match else ""


_TOPIC_PATTERNS: dict[str, re.Pattern[str]] | None = None


def _topic_patterns() -> dict[str, re.Pattern[str]]:
    global _TOPIC_PATTERNS
    if _TOPIC_PATTERNS is None:
        _TOPIC_PATTERNS = {
            topic: re.compile(
                r"\b(?:" + "|".join(re.escape(word) + r"[a-z]*" for word in words) + r")\b",
                re.IGNORECASE,
            )
            for topic, words in TOPIC_KEYWORDS.items()
        }
    return _TOPIC_PATTERNS


def classify_topic(*parts: Any, default: str = "general") -> str:
    text = " ".join(clean_text(part) for part in parts if part)
    if not text:
        return default
    best_topic = default
    best_score = 0
    patterns = _topic_patterns()
    for topic, pattern in patterns.items():
        score = len(pattern.findall(text))
        if score > best_score:
            best_topic, best_score = topic, score
    return best_topic


@lru_cache(maxsize=1)
def _kaoyan_words() -> frozenset[str]:
    """Postgraduate exam wordbook used to estimate vocabulary overlap."""
    try:
        return frozenset(word.lower() for word in dictionary.book_words("kaoyan"))
    except Exception:
        return frozenset()


def _exam_metrics(text: str) -> tuple[int, float]:
    words = [word.lower().strip("'’") for word in re.findall(r"[A-Za-z][A-Za-z'’\-]*", text)]
    words = [word for word in words if len(word) > 1]
    if not words:
        return 0, 0.0
    vocabulary = _kaoyan_words()
    if not vocabulary:
        return 0, 0.0
    unique = set(words)
    hits = unique & vocabulary
    return len(hits), round(len(hits) / len(unique) * 100, 1)


def fetch_feed(url: str) -> dict[str, Any]:
    """Download and parse one feed. Network failures become ApiError."""
    url = normalize_feed_url(url)
    try:
        with httpx.Client(
            timeout=FEED_TIMEOUT_SECONDS,
            follow_redirects=True,
            headers={
                "User-Agent": FEED_USER_AGENT,
                "Accept": "application/rss+xml, application/atom+xml, application/xml, text/xml, */*;q=0.8",
            },
        ) as client:
            response = client.get(url)
    except httpx.TimeoutException as error:
        raise _reading_error(
            "reading_feed_unreachable",
            "The feed timed out. Check the URL or your network connection and try again.",
            "订阅源连接超时，请检查地址或网络后重试。",
            status_code=502,
        ) from error
    except httpx.HTTPError as error:
        raise _reading_error(
            "reading_feed_unreachable",
            "The feed could not be reached. Check the URL or your network connection.",
            "无法连接该订阅源，请检查地址或网络连接。",
            status_code=502,
        ) from error
    if response.status_code >= 400:
        raise _reading_error(
            "reading_feed_unreachable",
            f"The feed server returned HTTP {response.status_code}.",
            f"订阅源服务器返回 HTTP {response.status_code}。",
            status_code=502,
        )
    if len(response.content) > MAX_FEED_BYTES:
        raise _reading_error(
            "reading_feed_invalid",
            "The feed response is too large to import.",
            "订阅源返回内容过大，无法导入。",
        )
    parsed = feedparser.parse(response.content)
    if not parsed.entries and (getattr(parsed, "bozo", 0) or not parsed.feed):
        raise _reading_error(
            "reading_feed_invalid",
            "This URL does not return a valid RSS or Atom feed.",
            "该地址没有返回有效的 RSS 或 Atom 订阅内容。",
        )
    feed = parsed.feed or {}
    site_url = _safe_http_url(feed.get("link", ""), url)
    feed_title = clean_text(feed.get("title", "")) or urlparse(url).netloc
    description = clean_text(feed.get("subtitle", "") or feed.get("description", ""))[:400]
    entries: list[dict[str, Any]] = []
    seen_guids: set[str] = set()
    for entry in parsed.entries[:MAX_ENTRIES_PER_FEED]:
        title = clean_text(entry.get("title", "")) or "Untitled"
        link = _safe_http_url(entry.get("link", ""), url)
        base = link or site_url or url
        raw_content = _entry_content(entry)
        sanitized = sanitize_article_html(raw_content, base)
        plain = _plain_text_from_html(raw_content) or _plain_text_from_html(sanitized)
        if not sanitized and plain:
            sanitized = f"<p>{escape(plain)}</p>"
        summary_source = str(entry.get("summary") or entry.get("description") or "")
        summary_plain = _plain_text_from_html(summary_source) if summary_source else ""
        if not summary_plain:
            summary_plain = plain
        summary = summary_plain[:420].rstrip()
        if len(summary_plain) > 420:
            summary = summary.rstrip(" ,.;:") + "…"
        words = len(re.findall(r"[A-Za-z][A-Za-z'’\-]*", plain))
        reading_minutes = max(1, round(words / 220)) if words else 0
        topic = classify_topic(title, summary_plain or plain)
        exam_words, exam_coverage = _exam_metrics(f"{title} {plain}")
        published_at = _entry_published_at(entry)
        guid = clean_text(entry.get("id") or entry.get("guid") or link or "")
        if not guid:
            guid = hashlib.sha1(f"{title}|{published_at}".encode("utf-8")).hexdigest()
        guid = guid[:500]
        if guid in seen_guids:
            continue
        seen_guids.add(guid)
        raw_author = entry.get("author") or ""
        author = clean_text(raw_author)[:120]
        image_url = _first_image(sanitized)
        entries.append({
            "guid": guid,
            "title": title[:500],
            "link": link,
            "author": author,
            "summary": summary,
            "content_html": sanitized,
            "image_url": image_url,
            "published_at": published_at,
            "word_count": words,
            "reading_minutes": reading_minutes,
            "topic": topic,
            "exam_words": exam_words,
            "exam_coverage": exam_coverage,
        })
    return {
        "title": feed_title[:200],
        "site_url": site_url,
        "description": description,
        "entries": entries,
    }


def _remove_superseded_feeds(connection: sqlite3.Connection, keys: tuple[str, ...]) -> None:
    """Drop old built-in feeds; keep any that still own saved articles as paused custom feeds."""
    placeholders = ", ".join("?" for _ in keys)
    rows = connection.execute(
        f"SELECT * FROM reading_feeds WHERE is_builtin = 1 AND builtin_key IN ({placeholders})",
        keys,
    ).fetchall()
    for row in rows:
        saved = connection.execute(
            "SELECT COUNT(*) FROM reading_articles WHERE feed_id = ? AND is_saved = 1", (row["id"],)
        ).fetchone()[0]
        if saved:
            connection.execute(
                "UPDATE reading_feeds SET is_builtin = 0, builtin_key = ?, enabled = 0, updated_at = CURRENT_TIMESTAMP WHERE id = ?",
                (f"legacy-{row['builtin_key']}", row["id"]),
            )
        else:
            connection.execute("DELETE FROM reading_articles WHERE feed_id = ?", (row["id"],))
            connection.execute("DELETE FROM reading_feeds WHERE id = ?", (row["id"],))


def _insert_builtin_feed(connection: sqlite3.Connection, feed: dict[str, Any]) -> None:
    connection.execute(
        """
        INSERT OR IGNORE INTO reading_feeds
            (title, url, site_url, description, category, license, is_builtin, builtin_key, enabled, last_status)
        VALUES (?, ?, ?, ?, ?, ?, 1, ?, 1, 'pending')
        """,
        (
            feed["title"], feed["url"], feed["site_url"], feed["description"],
            feed["category"], feed["license"], feed["builtin_key"],
        ),
    )


def ensure_builtin_feeds(connection: sqlite3.Connection) -> None:
    changed = False
    done_v3 = connection.execute(
        "SELECT 1 FROM app_migrations WHERE migration_key = 'reading-builtin-feeds-v3'"
    ).fetchone()
    if not done_v3:
        had_v2 = connection.execute(
            "SELECT 1 FROM app_migrations WHERE migration_key = 'reading-builtin-feeds-v2'"
        ).fetchone() is not None
        # v1 shipped science-heavy feeds and v2 added summary-only feeds. v3 keeps
        # full-text topic feeds only. Databases already on v2 may have had individual
        # topics deleted by the user, so do not re-add missing built-ins there.
        _remove_superseded_feeds(connection, SUPERSEDED_BUILTIN_KEYS)
        if not had_v2:
            for feed in BUILTIN_FEEDS:
                _insert_builtin_feed(connection, feed)
        connection.execute(
            "INSERT OR IGNORE INTO app_migrations (migration_key) VALUES ('reading-builtin-feeds-v3')"
        )
        changed = True
    done_v4 = connection.execute(
        "SELECT 1 FROM app_migrations WHERE migration_key = 'reading-builtin-feeds-v4'"
    ).fetchone()
    if not done_v4:
        # v4 adds the AI feed to databases that already ran v2/v3. Fresh databases
        # inserted it above, and INSERT OR IGNORE keeps this step idempotent.
        ai_feed = next(feed for feed in BUILTIN_FEEDS if feed["builtin_key"] == "mit-tech-review-ai")
        _insert_builtin_feed(connection, ai_feed)
        connection.execute(
            "INSERT OR IGNORE INTO app_migrations (migration_key) VALUES ('reading-builtin-feeds-v4')"
        )
        changed = True
    done_v5 = connection.execute(
        "SELECT 1 FROM app_migrations WHERE migration_key = 'reading-builtin-feeds-v5'"
    ).fetchone()
    if not done_v5:
        # v5 adds English-language reporting from mainland outlets (CGTN channels
        # and Pandaily) to databases created before they were bundled. Fresh
        # databases already inserted them above; INSERT OR IGNORE keeps this
        # step idempotent (the URL column is unique).
        for feed in BUILTIN_FEEDS:
            if feed["builtin_key"] in V5_BUILTIN_KEYS:
                _insert_builtin_feed(connection, feed)
        connection.execute(
            "INSERT OR IGNORE INTO app_migrations (migration_key) VALUES ('reading-builtin-feeds-v5')"
        )
        changed = True
    if changed:
        connection.commit()


def _feed_row(connection: sqlite3.Connection, feed_id: int) -> sqlite3.Row:
    row = connection.execute(
        """
        SELECT f.*,
               COUNT(a.id) AS total_count,
               COALESCE(SUM(CASE WHEN a.is_read = 0 THEN 1 ELSE 0 END), 0) AS unread_count,
               COALESCE(SUM(CASE WHEN a.is_saved = 1 THEN 1 ELSE 0 END), 0) AS saved_count
        FROM reading_feeds f
        LEFT JOIN reading_articles a ON a.feed_id = f.id
        WHERE f.id = ?
        GROUP BY f.id
        """,
        (feed_id,),
    ).fetchone()
    if row is None:
        raise _reading_error("reading_feed_not_found", "This feed does not exist.", "该订阅源不存在。", status_code=404)
    return row


def _serialize_feed(row: Any) -> dict[str, Any]:
    payload = dict(row)
    for field in ("is_builtin", "enabled"):
        payload[field] = bool(payload.get(field))
    for field in ("total_count", "unread_count", "saved_count"):
        payload[field] = int(payload.get(field) or 0)
    return payload


def list_feeds(connection: sqlite3.Connection) -> list[dict[str, Any]]:
    ensure_builtin_feeds(connection)
    rows = connection.execute(
        """
        SELECT f.*,
               COUNT(a.id) AS total_count,
               COALESCE(SUM(CASE WHEN a.is_read = 0 THEN 1 ELSE 0 END), 0) AS unread_count,
               COALESCE(SUM(CASE WHEN a.is_saved = 1 THEN 1 ELSE 0 END), 0) AS saved_count
        FROM reading_feeds f
        LEFT JOIN reading_articles a ON a.feed_id = f.id
        GROUP BY f.id
        ORDER BY f.is_builtin DESC, COALESCE(NULLIF(f.builtin_key, ''), '~') ASC, f.title COLLATE NOCASE ASC, f.id ASC
        """
    ).fetchall()
    # Keep built-in order deterministic (conversation, nasa, sciencedaily).
    order = {feed["builtin_key"]: index for index, feed in enumerate(BUILTIN_FEEDS)}
    feeds = [_serialize_feed(row) for row in rows]
    feeds.sort(key=lambda item: (0, order.get(item.get("builtin_key", ""), 99), "") if item.get("is_builtin") else (1, 0, item["title"].lower()))
    return feeds


def _store_entries(connection: sqlite3.Connection, feed: sqlite3.Row, info: dict[str, Any]) -> int:
    feed_id = int(feed["id"])
    new_count = 0
    for entry in info.get("entries", []):
        topic = str(entry.get("topic") or "").strip()
        feed_category = str(feed["category"] or "").strip()
        if not topic or topic == "general":
            topic = feed_category if feed_category and feed_category != "custom" else (topic or "general")
        exam_words = int(entry.get("exam_words") or 0)
        exam_coverage = float(entry.get("exam_coverage") or 0)
        exists = connection.execute(
            "SELECT 1 FROM reading_articles WHERE feed_id = ? AND guid = ?",
            (feed_id, entry["guid"]),
        ).fetchone()
        if exists is None:
            new_count += 1
        connection.execute(
            """
            INSERT INTO reading_articles
                (feed_id, guid, title, link, author, summary, content_html, image_url,
                 published_at, word_count, reading_minutes, topic, exam_words, exam_coverage)
            VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
            ON CONFLICT(feed_id, guid) DO UPDATE SET
                title = excluded.title,
                link = excluded.link,
                author = excluded.author,
                summary = excluded.summary,
                content_html = CASE WHEN length(excluded.content_html) >= length(reading_articles.content_html)
                                    THEN excluded.content_html ELSE reading_articles.content_html END,
                image_url = CASE WHEN excluded.image_url <> '' THEN excluded.image_url ELSE reading_articles.image_url END,
                published_at = excluded.published_at,
                word_count = excluded.word_count,
                reading_minutes = excluded.reading_minutes,
                topic = excluded.topic,
                exam_words = excluded.exam_words,
                exam_coverage = excluded.exam_coverage,
                fetched_at = CURRENT_TIMESTAMP
            """,
            (
                feed_id, entry["guid"], entry["title"], entry["link"], entry["author"],
                entry["summary"], entry["content_html"], entry["image_url"],
                entry["published_at"], entry["word_count"], entry["reading_minutes"],
                topic, exam_words, exam_coverage,
            ),
        )
    now = utc_now_iso()
    site_url = clean_text(info.get("site_url", ""))
    description = clean_text(info.get("description", ""))
    if feed["is_builtin"]:
        connection.execute(
            """
            UPDATE reading_feeds
            SET last_fetched_at = ?, last_status = 'ok', last_error = '',
                site_url = CASE WHEN site_url = '' THEN ? ELSE site_url END,
                updated_at = CURRENT_TIMESTAMP
            WHERE id = ?
            """,
            (now, site_url, feed_id),
        )
    else:
        connection.execute(
            """
            UPDATE reading_feeds
            SET site_url = CASE WHEN site_url = '' THEN ? ELSE site_url END,
                description = CASE WHEN description = '' THEN ? ELSE description END,
                last_fetched_at = ?, last_status = 'ok', last_error = '',
                updated_at = CURRENT_TIMESTAMP
            WHERE id = ?
            """,
            (site_url, description, now, feed_id),
        )
    # Keep the newest non-saved articles per feed; saved items are never pruned.
    stale = connection.execute(
        """
        SELECT id FROM reading_articles
        WHERE feed_id = ? AND is_saved = 0
        ORDER BY datetime(published_at) DESC, id DESC
        LIMIT -1 OFFSET ?
        """,
        (feed_id, KEEP_ARTICLES_PER_FEED),
    ).fetchall()
    if stale:
        connection.executemany("DELETE FROM reading_articles WHERE id = ?", [(row["id"],) for row in stale])
    return new_count


def add_feed(connection: sqlite3.Connection, data: dict[str, Any], *, fetch: bool = True) -> dict[str, Any]:
    ensure_builtin_feeds(connection)
    url = normalize_feed_url(str(data.get("url") or ""))
    existing = connection.execute("SELECT id FROM reading_feeds WHERE url = ?", (url,)).fetchone()
    if existing is not None:
        raise _reading_error("reading_feed_exists", "You already follow this feed.", "已经订阅过这个 RSS 地址。", status_code=409)
    custom_title = clean_text(data.get("title", ""))[:200]
    if fetch:
        info = fetch_feed(url)
        title = custom_title or info.get("title") or urlparse(url).netloc
        cursor = connection.execute(
            """
            INSERT INTO reading_feeds (title, url, site_url, description, category, license, is_builtin, builtin_key, enabled, last_status)
            VALUES (?, ?, ?, ?, 'custom', '', 0, '', 1, 'ok')
            """,
            (title, url, info.get("site_url", ""), info.get("description", "")),
        )
        feed_id = int(cursor.lastrowid)
        connection.commit()
        feed = _feed_row(connection, feed_id)
        new_count = _store_entries(connection, feed, info)
        connection.commit()
        feed = _feed_row(connection, feed_id)
        return {"feed": _serialize_feed(feed), "new_articles": new_count}
    title = custom_title or urlparse(url).netloc
    cursor = connection.execute(
        """
        INSERT INTO reading_feeds (title, url, site_url, description, category, license, is_builtin, builtin_key, enabled, last_status)
        VALUES (?, ?, '', '', 'custom', '', 0, '', 1, 'pending')
        """,
        (title, url),
    )
    connection.commit()
    feed = _feed_row(connection, int(cursor.lastrowid))
    return {"feed": _serialize_feed(feed), "new_articles": 0}


def update_feed(connection: sqlite3.Connection, feed_id: int, data: dict[str, Any]) -> dict[str, Any]:
    _feed_row(connection, feed_id)
    assignments: list[str] = []
    values: list[Any] = []
    if data.get("enabled") is not None:
        assignments.append("enabled = ?")
        values.append(1 if data["enabled"] else 0)
    if data.get("title") is not None and clean_text(data["title"]):
        assignments.append("title = ?")
        values.append(clean_text(data["title"])[:200])
    if assignments:
        assignments.append("updated_at = CURRENT_TIMESTAMP")
        values.append(feed_id)
        connection.execute(f"UPDATE reading_feeds SET {', '.join(assignments)} WHERE id = ?", values)
        connection.commit()
    return _serialize_feed(_feed_row(connection, feed_id))


def delete_feed(connection: sqlite3.Connection, feed_id: int) -> dict[str, Any]:
    _feed_row(connection, feed_id)
    connection.execute("DELETE FROM reading_articles WHERE feed_id = ?", (feed_id,))
    connection.execute("DELETE FROM reading_feeds WHERE id = ?", (feed_id,))
    connection.commit()
    return {"ok": True}


def refresh_feeds(connection: sqlite3.Connection, feed_id: int | None = None) -> dict[str, Any]:
    ensure_builtin_feeds(connection)
    if feed_id is not None:
        rows = [connection.execute("SELECT * FROM reading_feeds WHERE id = ?", (feed_id,)).fetchone()]
        if rows[0] is None:
            raise _reading_error("reading_feed_not_found", "This feed does not exist.", "该订阅源不存在。", status_code=404)
    else:
        rows = connection.execute("SELECT * FROM reading_feeds WHERE enabled = 1 ORDER BY id").fetchall()
    if not rows:
        return {"refreshed": 0, "new_articles": 0, "errors": [], "feeds": list_feeds(connection)}

    results: dict[int, dict[str, Any] | Exception] = {}
    max_workers = max(1, min(4, len(rows)))
    with concurrent.futures.ThreadPoolExecutor(max_workers=max_workers) as pool:
        futures = {pool.submit(fetch_feed, row["url"]): int(row["id"]) for row in rows}
        for future in concurrent.futures.as_completed(futures):
            current_id = futures[future]
            try:
                results[current_id] = future.result()
            except Exception as error:  # per-feed error is reported without failing the batch
                results[current_id] = error
    refreshed = 0
    new_articles = 0
    errors: list[dict[str, Any]] = []
    now = utc_now_iso()
    for row in rows:
        current_id = int(row["id"])
        outcome = results.get(current_id)
        if isinstance(outcome, Exception):
            message = getattr(outcome, "message", None) or str(outcome) or "Feed fetch failed"
            connection.execute(
                "UPDATE reading_feeds SET last_fetched_at = ?, last_status = 'error', last_error = ?, updated_at = CURRENT_TIMESTAMP WHERE id = ?",
                (now, str(message)[:400], current_id),
            )
            errors.append({"feed_id": current_id, "title": row["title"], "error": str(message)[:400]})
        elif isinstance(outcome, dict):
            new_count = _store_entries(connection, row, outcome)
            new_articles += new_count
            refreshed += 1
    connection.commit()
    return {
        "refreshed": refreshed,
        "new_articles": new_articles,
        "errors": errors,
        "feeds": list_feeds(connection),
    }


def import_opml(connection: sqlite3.Connection, opml_text: str) -> dict[str, Any]:
    ensure_builtin_feeds(connection)
    text = str(opml_text or "").strip()
    if not text:
        raise _reading_error("reading_opml_invalid", "Choose an OPML file to import.", "请选择要导入的 OPML 文件。")
    try:
        root = ET.fromstring(text)
    except ET.ParseError as error:
        raise _reading_error("reading_opml_invalid", "This file is not a valid OPML subscription list.", "该文件不是有效的 OPML 订阅列表。") from error
    existing_urls = {row["url"] for row in connection.execute("SELECT url FROM reading_feeds")}
    imported = 0
    skipped = 0
    for element in root.iter():
        if imported >= MAX_OPML_FEEDS:
            break
        if not isinstance(element.tag, str) or not element.tag.lower().endswith("outline"):
            continue
        attrs = {str(key).lower(): value for key, value in element.attrib.items()}
        raw_url = str(attrs.get("xmlurl", "")).strip()
        if not raw_url:
            continue
        try:
            url = normalize_feed_url(raw_url)
        except ApiError:
            skipped += 1
            continue
        if url in existing_urls:
            skipped += 1
            continue
        title = clean_text(attrs.get("title", "") or attrs.get("text", ""))[:200] or urlparse(url).netloc
        connection.execute(
            """
            INSERT INTO reading_feeds (title, url, site_url, description, category, license, is_builtin, builtin_key, enabled, last_status)
            VALUES (?, ?, '', '', 'custom', '', 0, '', 1, 'pending')
            """,
            (title, url),
        )
        existing_urls.add(url)
        imported += 1
    connection.commit()
    return {"imported": imported, "skipped": skipped, "feeds": list_feeds(connection)}


def list_articles(
    connection: sqlite3.Connection,
    *,
    state: str = "all",
    feed_id: int | None = None,
    feed_ids: list[int] | None = None,
    search: str = "",
    sort: str = "latest",
    limit: int = 50,
    offset: int = 0,
) -> dict[str, Any]:
    if state not in {"all", "unread", "saved"}:
        state = "all"
    sort_mode = "exam" if sort == "exam" else "latest"
    # A publisher group (e.g. all CGTN channels) is stored as separate feeds and
    # filtered through feed_ids; feed_id stays supported for a single channel.
    selected_feed_ids: list[int] = []
    if feed_id is not None:
        selected_feed_ids.append(int(feed_id))
    for value in feed_ids or []:
        try:
            feed_value = int(value)
        except (TypeError, ValueError):
            continue
        if feed_value > 0 and feed_value not in selected_feed_ids:
            selected_feed_ids.append(feed_value)
    selected_feed_ids = selected_feed_ids[:100]
    conditions = ["1 = 1"]
    params: list[Any] = []
    feed_placeholders = ", ".join("?" for _ in selected_feed_ids)
    if selected_feed_ids:
        conditions.append(f"a.feed_id IN ({feed_placeholders})")
        params.extend(selected_feed_ids)
    if state == "unread":
        conditions.append("a.is_read = 0")
    elif state == "saved":
        conditions.append("a.is_saved = 1")
    search_text = clean_text(search)[:120]
    search_sql = ""
    search_params: list[Any] = []
    if search_text:
        search_sql = " AND (a.title LIKE ? OR a.summary LIKE ? OR a.author LIKE ?)"
        needle = f"%{search_text}%"
        search_params = [needle, needle, needle]
    order_sql = (
        "a.exam_words DESC, a.exam_coverage DESC, datetime(a.published_at) DESC, a.id DESC"
        if sort_mode == "exam"
        else "datetime(a.published_at) DESC, a.id DESC"
    )
    size = max(1, min(100, int(limit or 50)))
    start = max(0, int(offset or 0))
    count_row = connection.execute(
        f"SELECT COUNT(*) AS total FROM reading_articles a WHERE {' AND '.join(conditions)}", params
    ).fetchone()
    total = int(count_row["total"] or 0)
    rows = connection.execute(
        f"""
        SELECT a.id, a.feed_id, a.title, a.link, a.author, a.summary, a.published_at,
               a.fetched_at, a.is_read, a.is_saved, a.word_count, a.reading_minutes, a.image_url,
               a.topic, a.exam_words, a.exam_coverage,
               f.title AS feed_title, f.site_url AS feed_site_url, f.license AS feed_license,
               f.is_builtin AS feed_is_builtin, f.builtin_key AS feed_builtin_key
        FROM reading_articles a
        JOIN reading_feeds f ON f.id = a.feed_id
        WHERE {' AND '.join(conditions)}{search_sql}
        ORDER BY {order_sql}
        LIMIT ? OFFSET ?
        """,
        [*params, *search_params, size, start],
    ).fetchall()
    items = []
    for row in rows:
        item = dict(row)
        item["is_read"] = bool(item.get("is_read"))
        item["is_saved"] = bool(item.get("is_saved"))
        item["feed_is_builtin"] = bool(item.get("feed_is_builtin"))
        items.append(item)
    count_conditions = ["1 = 1"]
    count_params: list[Any] = []
    if selected_feed_ids:
        count_conditions.append(f"feed_id IN ({feed_placeholders})")
        count_params.extend(selected_feed_ids)
    counts_row = connection.execute(
        f"""
        SELECT COUNT(*) AS all_count,
               COALESCE(SUM(CASE WHEN is_read = 0 THEN 1 ELSE 0 END), 0) AS unread_count,
               COALESCE(SUM(CASE WHEN is_saved = 1 THEN 1 ELSE 0 END), 0) AS saved_count
        FROM reading_articles WHERE {' AND '.join(count_conditions)}
        """,
        count_params,
    ).fetchone()
    return {
        "items": items,
        "total": total,
        "state": state,
        "sort": sort_mode,
        "feed_id": feed_id,
        "feed_ids": selected_feed_ids,
        "search": search_text,
        "counts": {
            "all": int(counts_row["all_count"] or 0),
            "unread": int(counts_row["unread_count"] or 0),
            "saved": int(counts_row["saved_count"] or 0),
        },
    }


def get_article(connection: sqlite3.Connection, article_id: int) -> dict[str, Any]:
    row = connection.execute(
        """
        SELECT a.*, f.title AS feed_title, f.site_url AS feed_site_url, f.license AS feed_license,
               f.is_builtin AS feed_is_builtin, f.builtin_key AS feed_builtin_key, f.description AS feed_description
        FROM reading_articles a JOIN reading_feeds f ON f.id = a.feed_id
        WHERE a.id = ?
        """,
        (article_id,),
    ).fetchone()
    if row is None:
        raise _reading_error("reading_article_not_found", "This article no longer exists.", "这篇文章已不存在。", status_code=404)
    payload = dict(row)
    payload["is_read"] = bool(payload.get("is_read"))
    payload["is_saved"] = bool(payload.get("is_saved"))
    payload["feed_is_builtin"] = bool(payload.get("feed_is_builtin"))
    return payload


def update_article(connection: sqlite3.Connection, article_id: int, data: dict[str, Any]) -> dict[str, Any]:
    get_article(connection, article_id)
    assignments: list[str] = []
    values: list[Any] = []
    if data.get("is_read") is not None:
        assignments.append("is_read = ?")
        values.append(1 if data["is_read"] else 0)
    if data.get("is_saved") is not None:
        assignments.append("is_saved = ?")
        values.append(1 if data["is_saved"] else 0)
    if assignments:
        values.append(article_id)
        connection.execute(f"UPDATE reading_articles SET {', '.join(assignments)} WHERE id = ?", values)
        connection.commit()
    row = connection.execute(
        "SELECT id, feed_id, is_read, is_saved FROM reading_articles WHERE id = ?", (article_id,)
    ).fetchone()
    return {"id": row["id"], "feed_id": row["feed_id"], "is_read": bool(row["is_read"]), "is_saved": bool(row["is_saved"])}
