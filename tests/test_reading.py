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
                "topic": "society",
                "exam_words": 48,
                "exam_coverage": 61.5,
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
                "topic": "science",
                "exam_words": 12,
                "exam_coverage": 20.0,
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
        self.assertEqual(
            [feed["builtin_key"] for feed in feeds if feed["is_builtin"]],
            ["conversation-politics", "conversation-economy", "conversation-education", "conversation-arts",
             "conversation-health", "conversation-environment", "mit-tech-review-ai",
             "cgtn-china", "cgtn-business", "cgtn-culture", "cgtn-opinion", "pandaily-china-tech"],
        )
        first_id = feeds[0]["id"]
        reading.delete_feed(self.db, first_id)
        reading.ensure_builtin_feeds(self.db)
        remaining = [feed["builtin_key"] for feed in reading.list_feeds(self.db)]
        self.assertNotIn("conversation-politics", remaining)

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

    def test_articles_can_aggregate_several_feeds(self):
        def fake_fetch(url):
            name = "Journal One" if "one" in url else "Journal Two" if "two" in url else "Journal Three"
            story = "Alpha story" if "one" in url else "Beta story" if "two" in url else "Gamma story"
            guid = "a1" if "one" in url else "b1" if "two" in url else "c1"
            feed = sample_feed(url, title=name)
            feed["entries"] = [{
                **sample_feed()["entries"][0],
                "guid": guid,
                "title": story,
                "link": f"https://example.com/{guid}",
            }]
            return feed

        with patch.object(reading, "fetch_feed", side_effect=fake_fetch):
            one = reading.add_feed(self.db, {"url": "https://one.example/feed.xml"})["feed"]
            two = reading.add_feed(self.db, {"url": "https://two.example/feed.xml"})["feed"]
            three = reading.add_feed(self.db, {"url": "https://three.example/feed.xml"})["feed"]
        combined = reading.list_articles(self.db, feed_ids=[one["id"], two["id"]])
        self.assertEqual(combined["total"], 2)
        self.assertEqual(set(combined["feed_ids"]), {one["id"], two["id"]})
        self.assertEqual(combined["counts"], {"all": 2, "unread": 2, "saved": 0})
        self.assertEqual([item["title"] for item in combined["items"]], ["Beta story", "Alpha story"])
        self.assertEqual([item["feed_title"] for item in combined["items"]], ["Journal Two", "Journal One"])
        reading.update_article(self.db, combined["items"][0]["id"], {"is_read": True, "is_saved": True})
        unread = reading.list_articles(self.db, state="unread", feed_ids=[one["id"], two["id"]])
        self.assertEqual([item["title"] for item in unread["items"]], ["Alpha story"])
        self.assertEqual(unread["counts"], {"all": 2, "unread": 1, "saved": 1})
        saved = reading.list_articles(self.db, state="saved", feed_ids=[one["id"], two["id"]])
        self.assertEqual([item["title"] for item in saved["items"]], ["Beta story"])
        self.assertEqual(saved["counts"], {"all": 2, "unread": 1, "saved": 1})
        # A single feed id still works and the third feed is excluded from the group.
        self.assertEqual(reading.list_articles(self.db, feed_ids=[three["id"]])["total"], 1)
        self.assertEqual(reading.list_articles(self.db)["total"], 3)
        from backend.app.routers.reading import _parse_feed_ids
        self.assertEqual(_parse_feed_ids("4, 5,xx,5,-1,0,7,"), [4, 5, 7])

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
            <outline type="rss" text="Conversation" xmlUrl="https://theconversation.com/us/education/articles.atom" />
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

    def test_legacy_science_feeds_are_replaced_but_saved_articles_are_kept(self):
        fresh = sqlite3.connect(":memory:")
        fresh.row_factory = sqlite3.Row
        fresh.executescript(SCHEMA)
        fresh.execute("INSERT INTO app_migrations (migration_key) VALUES ('reading-builtin-feeds-v1')")
        cursor = fresh.execute(
            "INSERT INTO reading_feeds (title, url, site_url, category, is_builtin, builtin_key, enabled, last_status) "
            "VALUES ('Old Conversation', 'https://theconversation.com/us/articles.atom', '', 'ideas', 1, 'conversation', 1, 'ok')"
        )
        old_id = int(cursor.lastrowid)
        fresh.execute(
            "INSERT INTO reading_articles (feed_id, guid, title, is_saved) VALUES (?, 'g1', 'Saved classic', 1)", (old_id,)
        )
        old_empty = fresh.execute(
            "INSERT INTO reading_feeds (title, url, site_url, category, is_builtin, builtin_key, enabled, last_status) "
            "VALUES ('NASA', 'https://www.nasa.gov/feed/', '', 'science', 1, 'nasa', 1, 'ok')"
        ).lastrowid
        fresh.execute("INSERT INTO reading_articles (feed_id, guid, title) VALUES (?, 'n1', 'Unsaved')", (int(old_empty),))
        fresh.commit()
        reading.ensure_builtin_feeds(fresh)
        legacy = fresh.execute("SELECT * FROM reading_feeds WHERE id = ?", (old_id,)).fetchone()
        self.assertEqual(legacy["builtin_key"], "legacy-conversation")
        self.assertEqual(legacy["is_builtin"], 0)
        self.assertEqual(legacy["enabled"], 0)
        self.assertEqual(fresh.execute("SELECT title FROM reading_articles WHERE feed_id = ?", (old_id,)).fetchone()[0], "Saved classic")
        self.assertIsNone(fresh.execute("SELECT 1 FROM reading_feeds WHERE id = ?", (int(old_empty),)).fetchone())
        builtin_keys = {row["builtin_key"] for row in fresh.execute("SELECT builtin_key FROM reading_feeds WHERE is_builtin = 1")}
        self.assertEqual(
            builtin_keys,
            {"conversation-politics", "conversation-economy", "conversation-education", "conversation-arts",
             "conversation-health", "conversation-environment", "mit-tech-review-ai",
             "cgtn-china", "cgtn-business", "cgtn-culture", "cgtn-opinion", "pandaily-china-tech"},
        )
        fresh.close()

    def test_v2_summary_feeds_are_removed_but_saved_articles_are_kept(self):
        fresh = sqlite3.connect(":memory:")
        fresh.row_factory = sqlite3.Row
        fresh.executescript(SCHEMA)
        fresh.execute("INSERT INTO app_migrations (migration_key) VALUES ('reading-builtin-feeds-v2')")
        fresh.execute(
            "INSERT INTO reading_feeds (title, url, category, is_builtin, builtin_key, enabled, last_status) "
            "VALUES ('The Conversation · Education', 'https://theconversation.com/us/education/articles.atom', 'education', 1, 'conversation-education', 1, 'ok')"
        )
        psyche_id = int(fresh.execute(
            "INSERT INTO reading_feeds (title, url, category, is_builtin, builtin_key, enabled, last_status) "
            "VALUES ('Psyche · Psychology', 'https://psyche.co/feed.rss', 'psychology', 1, 'psyche', 1, 'ok')"
        ).lastrowid)
        fresh.execute(
            "INSERT INTO reading_articles (feed_id, guid, title, is_saved) VALUES (?, 'p1', 'Saved essay', 1)", (psyche_id,)
        )
        npr_id = int(fresh.execute(
            "INSERT INTO reading_feeds (title, url, category, is_builtin, builtin_key, enabled, last_status) "
            "VALUES ('NPR · World News', 'https://feeds.npr.org/1001/rss.xml', 'news', 1, 'npr', 1, 'ok')"
        ).lastrowid)
        fresh.execute("INSERT INTO reading_articles (feed_id, guid, title) VALUES (?, 'n1', 'Short brief')", (npr_id,))
        fresh.execute(
            "INSERT INTO reading_feeds (title, url, category, is_builtin, builtin_key, enabled, last_status) "
            "VALUES ('Smithsonian · History & Culture', 'https://www.smithsonianmag.com/rss/latest_articles/', 'history', 1, 'smithsonian', 1, 'ok')"
        )
        fresh.commit()
        reading.ensure_builtin_feeds(fresh)
        self.assertIsNotNone(fresh.execute("SELECT 1 FROM app_migrations WHERE migration_key = 'reading-builtin-feeds-v3'").fetchone())
        legacy = fresh.execute("SELECT * FROM reading_feeds WHERE id = ?", (psyche_id,)).fetchone()
        self.assertEqual(legacy["builtin_key"], "legacy-psyche")
        self.assertEqual(legacy["is_builtin"], 0)
        self.assertEqual(legacy["enabled"], 0)
        self.assertEqual(fresh.execute("SELECT title FROM reading_articles WHERE feed_id = ?", (psyche_id,)).fetchone()[0], "Saved essay")
        self.assertIsNone(fresh.execute("SELECT 1 FROM reading_feeds WHERE id = ?", (npr_id,)).fetchone())
        self.assertEqual(fresh.execute("SELECT COUNT(*) FROM reading_articles WHERE feed_id = ?", (npr_id,)).fetchone()[0], 0)
        self.assertIsNone(fresh.execute("SELECT 1 FROM reading_feeds WHERE is_builtin = 1 AND builtin_key = 'smithsonian'").fetchone())
        builtin_keys = {row["builtin_key"] for row in fresh.execute("SELECT builtin_key FROM reading_feeds WHERE is_builtin = 1")}
        # Existing v2 topics are kept, a topic the user had deleted is not re-added,
        # and the v4 / v5 steps add the AI, CGTN and Pandaily feeds.
        self.assertEqual(builtin_keys, {
            "conversation-education", "mit-tech-review-ai",
            "cgtn-china", "cgtn-business", "cgtn-culture", "cgtn-opinion", "pandaily-china-tech",
        })
        fresh.close()

    def test_v4_adds_ai_feed_once_and_keeps_user_deletion(self):
        fresh = sqlite3.connect(":memory:")
        fresh.row_factory = sqlite3.Row
        fresh.executescript(SCHEMA)
        fresh.execute("INSERT INTO app_migrations (migration_key) VALUES ('reading-builtin-feeds-v2')")
        fresh.execute("INSERT INTO app_migrations (migration_key) VALUES ('reading-builtin-feeds-v3')")
        fresh.execute(
            "INSERT INTO reading_feeds (title, url, category, is_builtin, builtin_key, enabled, last_status) "
            "VALUES ('The Conversation · Education', 'https://theconversation.com/us/education/articles.atom', 'education', 1, 'conversation-education', 1, 'ok')"
        )
        fresh.commit()
        reading.ensure_builtin_feeds(fresh)
        ai = fresh.execute("SELECT * FROM reading_feeds WHERE builtin_key = 'mit-tech-review-ai'").fetchone()
        self.assertIsNotNone(ai)
        self.assertEqual(ai["title"], "MIT Technology Review · AI")
        self.assertEqual(ai["url"], "https://www.technologyreview.com/topic/artificial-intelligence/feed/")
        self.assertEqual(ai["is_builtin"], 1)
        self.assertEqual(ai["enabled"], 1)
        self.assertIsNotNone(fresh.execute("SELECT 1 FROM app_migrations WHERE migration_key = 'reading-builtin-feeds-v4'").fetchone())
        self.assertEqual(
            {row["builtin_key"] for row in fresh.execute("SELECT builtin_key FROM reading_feeds WHERE is_builtin = 1")},
            {"conversation-education", "mit-tech-review-ai",
             "cgtn-china", "cgtn-business", "cgtn-culture", "cgtn-opinion", "pandaily-china-tech"},
        )
        # Once the v4 migration has run, a user's deletion of the AI feed is respected.
        reading.delete_feed(fresh, int(ai["id"]))
        reading.ensure_builtin_feeds(fresh)
        self.assertIsNone(fresh.execute("SELECT 1 FROM reading_feeds WHERE builtin_key = 'mit-tech-review-ai'").fetchone())
        fresh.close()

    def test_v5_adds_mainland_english_feeds_and_keeps_user_deletion(self):
        fresh = sqlite3.connect(":memory:")
        fresh.row_factory = sqlite3.Row
        fresh.executescript(SCHEMA)
        for key in ("reading-builtin-feeds-v2", "reading-builtin-feeds-v3", "reading-builtin-feeds-v4"):
            fresh.execute("INSERT INTO app_migrations (migration_key) VALUES (?)", (key,))
        fresh.execute(
            "INSERT INTO reading_feeds (title, url, category, is_builtin, builtin_key, enabled, last_status) "
            "VALUES ('The Conversation · Education', 'https://theconversation.com/us/education/articles.atom', 'education', 1, 'conversation-education', 1, 'ok')"
        )
        fresh.execute(
            "INSERT INTO reading_feeds (title, url, category, is_builtin, builtin_key, enabled, last_status) "
            "VALUES ('MIT Technology Review · AI', 'https://www.technologyreview.com/topic/artificial-intelligence/feed/', 'science', 1, 'mit-tech-review-ai', 1, 'ok')"
        )
        fresh.commit()
        reading.ensure_builtin_feeds(fresh)
        rows = {row["builtin_key"]: row for row in fresh.execute("SELECT * FROM reading_feeds WHERE is_builtin = 1")}
        self.assertEqual(set(rows), {
            "conversation-education", "mit-tech-review-ai",
            "cgtn-china", "cgtn-business", "cgtn-culture", "cgtn-opinion", "pandaily-china-tech",
        })
        self.assertEqual(rows["cgtn-china"]["title"], "CGTN · China")
        self.assertEqual(rows["cgtn-china"]["url"], "https://www.cgtn.com/subscribe/rss/section/china.xml")
        self.assertEqual(rows["cgtn-china"]["category"], "society")
        self.assertEqual(rows["cgtn-business"]["category"], "economy")
        self.assertEqual(rows["pandaily-china-tech"]["url"], "https://pandaily.com/feed/")
        self.assertEqual(rows["pandaily-china-tech"]["category"], "science")
        for key in reading.V5_BUILTIN_KEYS:
            self.assertEqual(rows[key]["is_builtin"], 1)
            self.assertEqual(rows[key]["enabled"], 1)
            self.assertEqual(rows[key]["last_status"], "pending")
        self.assertIsNotNone(
            fresh.execute("SELECT 1 FROM app_migrations WHERE migration_key = 'reading-builtin-feeds-v5'").fetchone()
        )
        reading.delete_feed(fresh, int(rows["cgtn-china"]["id"]))
        reading.ensure_builtin_feeds(fresh)
        self.assertIsNone(fresh.execute("SELECT 1 FROM reading_feeds WHERE builtin_key = 'cgtn-china'").fetchone())
        self.assertIsNotNone(fresh.execute("SELECT 1 FROM reading_feeds WHERE builtin_key = 'pandaily-china-tech'").fetchone())
        fresh.close()

    def test_topic_classification_and_exam_word_metrics(self):
        with patch.object(reading, "_kaoyan_words", return_value=frozenset({"student", "learning", "school", "government", "health"})):
            hits, coverage = reading._exam_metrics("Student learning at school; school policy and health.")
            self.assertEqual(hits, 4)
            self.assertGreater(coverage, 40)
            self.assertEqual(reading._exam_metrics(""), (0, 0.0))
        self.assertEqual(reading.classify_topic("Students and teachers at school", "Education policy and university life"), "education")
        self.assertEqual(reading.classify_topic("Climate change and renewable energy in the ocean", ""), "environment")
        self.assertEqual(reading.classify_topic("A quiet afternoon", "", default="culture"), "culture")

    def test_exam_sort_prioritizes_articles_with_exam_vocabulary(self):
        with patch.object(reading, "fetch_feed", return_value=sample_feed()):
            added = reading.add_feed(self.db, {"url": "https://example.com/feed.xml"})
        feed_id = added["feed"]["id"]
        latest = reading.list_articles(self.db, feed_id=feed_id)
        self.assertEqual(latest["items"][0]["title"], "Second reading")
        self.assertEqual(latest["items"][0]["exam_words"], 12)
        self.assertEqual(latest["items"][1]["topic"], "society")
        by_exam = reading.list_articles(self.db, feed_id=feed_id, sort="exam")
        self.assertEqual(by_exam["sort"], "exam")
        self.assertEqual(by_exam["items"][0]["title"], "First reading")
        self.assertEqual(by_exam["items"][0]["exam_words"], 48)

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
