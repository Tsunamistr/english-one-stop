import sqlite3
import unittest
from unittest.mock import patch

from backend.app.api_errors import ApiError
from backend.app.database import SCHEMA
from backend.app.services import reading


def sample_feed(url="https://example.com/feed.xml", *, title="Example Journal"):
    return {
        "title": title,
        "site_url": "https://example.com/",
        "description": "A sample feed",
        "entries": [
            {
                "guid": "post-1",
                "title": "First reading",
                "link": "https://example.com/first",
                "author": "Ada",
                "summary": "A short summary of the first article.",
                "content_html": reading.sanitize_article_html(
                    '<div><p>Hello <strong>world</strong>.</p><script>alert(1)</script><p><a href="/more">More</a><img src="/img/a.png" onerror="x()"></p></div>',
                    "https://example.com/first",
                ),
                "image_url": "https://example.com/img/a.png",
                "published_at": "2026-12-20T08:00:00+00:00",
                "word_count": 120,
                "reading_minutes": 1,
            },
            {
                "guid": "post-2",
                "title": "Second reading",
                "link": "https://example.com/second",
                "author": "",
                "summary": "A short summary of the second article.",
                "content_html": "<p>Second body.</p>",
                "image_url": "",
                "published_at": "2026-12-21T08:00:00+00:00",
                "word_count": 240,
                "reading_minutes": 1,
            },
        ],
    }


class ReadingServiceTest(unittest.TestCase):
    def setUp(self):
        self.db = sqlite3.connect(":memory:")
        self.db.row_factory = sqlite3.Row
        self.db.executescript(SCHEMA)
        self.db.commit()
        reading.ensure_builtin_feeds(self.db)

    def tearDown(self):
        self.db.close()

    def test_builtin_feeds_are_seeded_once(self):
        feeds = reading.list_feeds(self.db)
        self.assertEqual([feed["builtin_key"] for feed in feeds if feed["is_builtin"]], ["conversation", "nasa", "sciencedaily"])
        first_id = feeds[0]["id"]
        reading.delete_feed(self.db, first_id)
        reading.ensure_builtin_feeds(self.db)
        remaining = [feed["builtin_key"] for feed in reading.list_feeds(self.db)]
        self.assertNotIn("conversation", remaining)

    def test_add_feed_fetches_sanitizes_and_dedupes(self):
        with patch.object(reading, "fetch_feed", return_value=sample_feed()) as fetch:
            result = reading.add_feed(self.db, {"url": "https://example.com/feed.xml"})
        fetch.assert_called_once_with("https://example.com/feed.xml")
        self.assertEqual(result["feed"]["title"], "Example Journal")
        self.assertEqual(result["new_articles"], 2)
        self.assertFalse(result["feed"]["is_builtin"])
        articles = reading.list_articles(self.db, feed_id=result["feed"]["id"])
        self.assertEqual(articles["total"], 2)
        self.assertEqual([item["title"] for item in articles["items"]], ["Second reading", "First reading"])
        first = articles["items"][1]
        self.assertFalse(first["is_read"])
        self.assertFalse(first["is_saved"])
        detail = reading.get_article(self.db, first["id"])
        self.assertNotIn("<script", detail["content_html"])
        self.assertNotIn("onerror", detail["content_html"])
        self.assertIn('href="https://example.com/more"', detail["content_html"])
        self.assertIn('target="_blank"', detail["content_html"])
        self.assertIn('src="https://example.com/img/a.png"', detail["content_html"])
        self.assertIn('loading="lazy"', detail["content_html"])

    def test_add_duplicate_feed_is_rejected_with_code(self):
        with patch.object(reading, "fetch_feed", return_value=sample_feed()):
            reading.add_feed(self.db, {"url": "https://example.com/feed.xml"})
        with self.assertRaises(ApiError) as caught:
            reading.add_feed(self.db, {"url": "https://example.com/feed.xml"})
        self.assertEqual(caught.exception.code, "reading_feed_exists")
        with self.assertRaises(ApiError) as invalid:
            reading.add_feed(self.db, {"url": "ftp://example.com/feed"})
        self.assertEqual(invalid.exception.code, "reading_feed_invalid_url")

    def test_refresh_keeps_read_and_saved_state_and_adds_new_entries(self):
        with patch.object(reading, "fetch_feed", return_value=sample_feed()):
            result = reading.add_feed(self.db, {"url": "https://example.com/feed.xml"})
        feed_id = result["feed"]["id"]
        articles = reading.list_articles(self.db, feed_id=feed_id)["items"]
        reading.update_article(self.db, articles[0]["id"], {"is_read": True, "is_saved": True})
        updated_feed = sample_feed()
        updated_feed["entries"][0]["title"] = "First reading (updated)"
        updated_feed["entries"].append({
            **updated_feed["entries"][1],
            "guid": "post-3",
            "title": "Third reading",
            "published_at": "2026-12-22T08:00:00+00:00",
        })
        # Drop the second entry from the feed but keep it cached locally.
        updated_feed["entries"].pop(1)
        with patch.object(reading, "fetch_feed", return_value=updated_feed):
            summary = reading.refresh_feeds(self.db, feed_id)
        self.assertEqual(summary["refreshed"], 1)
        self.assertEqual(summary["new_articles"], 1)
        self.assertEqual(summary["errors"], [])
        listed = reading.list_articles(self.db, feed_id=feed_id)
        self.assertEqual(listed["total"], 3)
        second_id = articles[0]["id"]
        state = reading.update_article(self.db, second_id, {})
        self.assertTrue(state["is_read"])
        self.assertTrue(state["is_saved"])
        self.assertEqual(listed["counts"]["saved"], 1)
        self.assertEqual(listed["counts"]["unread"], 2)
        first_id = articles[1]["id"]
        self.assertIn("(updated)", reading.get_article(self.db, first_id)["title"])

    def test_refresh_records_feed_errors_without_failing_batch(self):
        with patch.object(reading, "fetch_feed", return_value=sample_feed()):
            added = reading.add_feed(self.db, {"url": "https://example.com/feed.xml"})
        error = ApiError("reading_feed_unreachable", "Feed is down", "订阅源不可用", status_code=502)
        with patch.object(reading, "fetch_feed", side_effect=error):
            summary = reading.refresh_feeds(self.db, added["feed"]["id"])
        self.assertEqual(summary["refreshed"], 0)
        self.assertEqual(len(summary["errors"]), 1)
        feed = next(item for item in reading.list_feeds(self.db) if item["id"] == added["feed"]["id"])
        self.assertEqual(feed["last_status"], "error")
        self.assertTrue(feed["last_error"])

    def test_article_filters_search_and_state_updates(self):
        with patch.object(reading, "fetch_feed", return_value=sample_feed()):
            added = reading.add_feed(self.db, {"url": "https://example.com/feed.xml"})
        feed_id = added["feed"]["id"]
        items = reading.list_articles(self.db, feed_id=feed_id)["items"]
        reading.update_article(self.db, items[0]["id"], {"is_read": True})
        reading.update_article(self.db, items[1]["id"], {"is_saved": True})
        unread = reading.list_articles(self.db, state="unread", feed_id=feed_id)
        saved = reading.list_articles(self.db, state="saved", feed_id=feed_id)
        self.assertEqual(unread["total"], 1)
        self.assertEqual(unread["items"][0]["title"], "First reading")
        self.assertEqual(saved["total"], 1)
        self.assertEqual(saved["items"][0]["title"], "First reading")
        searched = reading.list_articles(self.db, search="First")
        self.assertEqual([item["title"] for item in searched["items"]], ["First reading"])
        self.assertEqual(searched["counts"]["all"], 2)
        with self.assertRaises(ApiError) as missing:
            reading.get_article(self.db, 999999)
        self.assertEqual(missing.exception.code, "reading_article_not_found")

    def test_opml_import_skips_invalid_and_existing_urls(self):
        opml = """<?xml version="1.0"?><opml version="2.0"><body>
          <outline text="Group">
            <outline type="rss" text="Feed One" xmlUrl="https://one.example/rss.xml" />
            <outline type="rss" text="Feed Two" xmlUrl="https://two.example/atom.xml" />
            <outline type="rss" text="Bad" xmlUrl="javascript:alert(1)" />
            <outline type="rss" text="Conversation" xmlUrl="https://theconversation.com/us/articles.atom" />
            <outline text="Folder without feed" />
          </outline>
        </body></opml>"""
        result = reading.import_opml(self.db, opml)
        self.assertEqual(result["imported"], 2)
        self.assertEqual(result["skipped"], 2)
        titles = [feed["title"] for feed in result["feeds"] if not feed["is_builtin"]]
        self.assertEqual(titles, ["Feed One", "Feed Two"])
        again = reading.import_opml(self.db, opml)
        self.assertEqual(again["imported"], 0)
        with self.assertRaises(ApiError) as invalid:
            reading.import_opml(self.db, "<not-xml")
        self.assertEqual(invalid.exception.code, "reading_opml_invalid")
        # OPML feeds are imported without immediate network calls.
        self.assertTrue(all(feed["last_status"] == "pending" for feed in result["feeds"] if not feed["is_builtin"]))

    def test_feed_update_toggle_and_delete(self):
        with patch.object(reading, "fetch_feed", return_value=sample_feed()):
            added = reading.add_feed(self.db, {"url": "https://example.com/feed.xml"})
        feed_id = added["feed"]["id"]
        paused = reading.update_feed(self.db, feed_id, {"enabled": False})
        self.assertFalse(paused["enabled"])
        with patch.object(reading, "fetch_feed", return_value=sample_feed()) as fetch:
            summary = reading.refresh_feeds(self.db)
        called_urls = {call.args[0] for call in fetch.call_args_list}
        self.assertNotIn("https://example.com/feed.xml", called_urls)
        self.assertEqual(summary["refreshed"], len(called_urls))
        self.assertEqual(summary["errors"], [])
        deleted = reading.delete_feed(self.db, feed_id)
        self.assertTrue(deleted["ok"])
        self.assertEqual(reading.list_articles(self.db, feed_id=feed_id)["total"], 0)


if __name__ == "__main__":
    unittest.main()

