import sqlite3
import tempfile
import unittest
from datetime import datetime, timedelta
from pathlib import Path

from backend.app import config
from backend.app.database import SCHEMA
from backend.app.routers.dictionary import lookup_word
from backend.app.services import dictionary, vocabulary_study
from backend.app.services.vocabulary import review_entry, _serialize_entry


class DictionaryAndStudyTest(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.original_data_dir = config.DATA_DIR
        cls.temp_dir = tempfile.TemporaryDirectory(dir=str(Path(__file__).resolve().parent))
        config.DATA_DIR = Path(cls.temp_dir.name)

    @classmethod
    def tearDownClass(cls):
        dictionary.close_connections()
        config.DATA_DIR = cls.original_data_dir
        cls.temp_dir.cleanup()

    def setUp(self):
        self.db = sqlite3.connect(":memory:")
        self.db.row_factory = sqlite3.Row
        self.db.executescript(SCHEMA)
        self.db.commit()

    def tearDown(self):
        self.db.close()

    def test_dictionary_lookup_exact_case_and_inflection(self):
        result = dictionary.lookup("abandon")
        self.assertTrue(result["found"])
        entry = result["entry"]
        self.assertEqual(entry["word"].lower(), "abandon")
        self.assertIn("放弃", entry["summary"])
        self.assertTrue(entry["phonetic"])
        self.assertEqual(dictionary.lookup("ABANDON")["entry"]["word"].lower(), "abandon")
        # Inflected forms resolve to their headword (either as their own entry
        # with a lemma, or through ECDICT's inflections table).
        perceived = dictionary.lookup("perceived")
        self.assertTrue(perceived["found"])
        self.assertEqual(perceived["entry"]["lemma"].lower(), "perceive")
        inflected = dictionary.lookup("abandons")
        self.assertTrue(inflected["found"])
        self.assertEqual(inflected["entry"]["word"].lower(), "abandon")
        self.assertEqual(inflected["resolved_from"], "abandons")
        self.assertEqual(inflected["match"], "inflection")
        missing = dictionary.lookup("zzzzqqq")
        self.assertFalse(missing["found"])
        self.assertEqual(dictionary.lookup("")["found"], False)

    def test_wordbooks_cover_kaoyan_and_are_ordered_by_frequency(self):
        books = {item["key"]: item for item in dictionary.wordbooks()}
        self.assertIn("kaoyan", books)
        self.assertGreater(books["kaoyan"]["total"], 1000)
        page = dictionary.book_page("kaoyan", 0, 5)
        self.assertEqual(len(page), 5)
        self.assertNotEqual(page[0]["word"].lower(), page[1]["word"].lower())

    def test_lookup_router_attaches_vocabulary_state(self):
        result = lookup_word("abandon", connection=self.db)
        self.assertIsNone(result["existing"])
        added = vocabulary_study.add_from_dictionary(self.db, {"term": "abandon", "source_kind": "dictionary"})
        self.assertTrue(added["is_new"])
        self.assertEqual(added["translation_status"], "ready")
        refreshed = lookup_word("abandon", connection=self.db)
        self.assertEqual(refreshed["existing"]["id"], added["entry_id"])

    def test_from_dictionary_sets_ready_meaning_and_occurrence_context(self):
        result = vocabulary_study.add_from_dictionary(self.db, {
            "term": "perceived",
            "source_kind": "passage",
            "context_sentence": "She perceived a change in his tone.",
            "unit_id": None,
            "question_id": None,
            "year": 2026,
            "unit_title": "Reading A",
            "unit_type": "reading",
            "selection_start": 6,
        })
        self.assertEqual(result["translation_status"], "ready")
        self.assertTrue(result["common_meaning"])
        self.assertTrue(result["phonetic"])
        row = self.db.execute("SELECT * FROM vocabulary_entries WHERE id = ?", (result["entry_id"],)).fetchone()
        self.assertEqual(row["lemma"].lower(), "perceive")
        occurrence = self.db.execute("SELECT * FROM vocabulary_occurrences WHERE entry_id = ?", (result["entry_id"],)).fetchone()
        self.assertEqual(occurrence["source_kind"], "passage")
        self.assertIn("perceived", occurrence["context_sentence"])
        # A ready dictionary entry is immediately part of the due review queue.
        due = self.db.execute(
            "SELECT COUNT(*) FROM vocabulary_entries WHERE translation_status='ready' AND study_status != 'mastered' "
            "AND (next_review_at IS NULL OR datetime(next_review_at) <= datetime('now','localtime'))"
        ).fetchone()[0]
        self.assertEqual(due, 1)
        again = vocabulary_study.add_from_dictionary(self.db, {"term": "perceived"})
        self.assertFalse(again["is_new"])
        self.assertEqual(again["encounter_count"], 2)

    def test_unknown_rejects_missing_dictionary_word(self):
        with self.assertRaises(LookupError):
            vocabulary_study.add_from_dictionary(self.db, {"term": "zzzzqqq"})
        with self.assertRaises(ValueError):
            vocabulary_study.record_study_result(self.db, "abandon", "not-a-book", "unknown")

    def test_study_session_excludes_known_and_added_words(self):
        session = vocabulary_study.study_session(self.db, "kaoyan", 3)
        self.assertEqual(len(session["items"]), 3)
        first, second = session["items"][0]["word"], session["items"][1]["word"]
        known = vocabulary_study.record_study_result(self.db, first, "kaoyan", "known")
        self.assertFalse(known["added"])
        unknown = vocabulary_study.record_study_result(self.db, second, "kaoyan", "unknown")
        self.assertTrue(unknown["added"])
        self.assertEqual(unknown["book"]["known"], 1)
        self.assertEqual(unknown["book"]["added"], 1)
        self.assertEqual(unknown["book"]["remaining"], session["total_remaining"] - 2)
        next_session = vocabulary_study.study_session(self.db, "kaoyan", 3)
        words = [item["word"].lower() for item in next_session["items"]]
        self.assertNotIn(first.lower(), words)
        self.assertNotIn(second.lower(), words)

    def test_unknown_and_fuzzy_create_fsrs_cards_due_soon(self):
        session = vocabulary_study.study_session(self.db, "kaoyan", 2)
        first, second = session["items"][0]["word"], session["items"][1]["word"]
        unknown = vocabulary_study.record_study_result(self.db, first, "kaoyan", "unknown")
        fuzzy = vocabulary_study.record_study_result(self.db, second, "kaoyan", "fuzzy")
        now = datetime.now()
        for payload, rating in ((unknown, "again"), (fuzzy, "hard")):
            entry = self.db.execute("SELECT * FROM vocabulary_entries WHERE id = ?", (payload["entry_id"],)).fetchone()
            self.assertEqual(entry["translation_status"], "ready")
            self.assertGreater(entry["fsrs_state"], 0)
            self.assertGreater(entry["fsrs_stability"], 0)
            self.assertGreater(entry["fsrs_difficulty"], 0)
            due = datetime.fromisoformat(entry["next_review_at"])
            self.assertLess(due - now, timedelta(hours=1))
            self.assertGreater(due - now, timedelta(seconds=-30))
            self.assertEqual(entry["last_result"], rating)
        unknown_due = datetime.fromisoformat(self.db.execute("SELECT next_review_at FROM vocabulary_entries WHERE id=?", (unknown["entry_id"],)).fetchone()[0])
        fuzzy_due = datetime.fromisoformat(self.db.execute("SELECT next_review_at FROM vocabulary_entries WHERE id=?", (fuzzy["entry_id"],)).fetchone()[0])
        self.assertLessEqual(unknown_due, fuzzy_due)

    def test_fsrs_review_intervals_and_preview_order(self):
        added = vocabulary_study.add_from_dictionary(self.db, {"term": "abandon"})
        entry_id = added["entry_id"]
        entry = _serialize_entry(self.db, entry_id)
        preview = entry["review_preview"]
        self.assertEqual(set(preview), {"again", "hard", "know", "fluent"})
        self.assertLess(preview["again"], preview["hard"])
        self.assertLess(preview["hard"], preview["know"])
        self.assertLess(preview["know"], preview["fluent"])
        rated = review_entry(self.db, entry_id, "know")
        self.assertGreater(rated["fsrs_stability"], 0)
        self.assertGreater(rated["fsrs_state"], 0)
        self.assertNotEqual(rated["next_review_at"], entry["next_review_at"])
        row = self.db.execute("SELECT rating, mode, next_review_at FROM vocabulary_reviews WHERE entry_id = ? ORDER BY id DESC LIMIT 1", (entry_id,)).fetchone()
        self.assertEqual((row["rating"], row["mode"], row["next_review_at"]), ("know", "scheduled", rated["next_review_at"]))


if __name__ == "__main__":
    unittest.main()
