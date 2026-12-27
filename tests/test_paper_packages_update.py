from __future__ import annotations

import tempfile
import unittest
from contextlib import closing
from pathlib import Path
from unittest.mock import patch

from backend.app import database
from backend.app.api_errors import ApiError
from backend.app.services import paper_packages


def _options():
    return [
        {"key": "A", "content": "still"},
        {"key": "B", "content": "therefore"},
        {"key": "C", "content": "afterward"},
        {"key": "D", "content": "instead"},
    ]


def _package(*, extra_reading_question: bool = False, reading_removed: bool = False, answer: str = "A"):
    sections = [
        {
            "kind": "objective", "type": "cloze", "title": "完形填空", "sequence": 1,
            "passage": "AI is useful. {{blank:1}} it has limits. {{blank:2}}",
            "questions": [
                {"number": 1, "stem": "", "options": _options(), "answer": answer, "score": 0.5},
                {"number": 2, "stem": "", "options": _options(), "answer": "B", "score": 0.5},
            ],
        },
        {
            "kind": "subjective", "type": "translation", "title": "翻译",
            "prompt": "Translate the sentence.", "requirements": "Chinese translation.",
            "reference_answer": "参考译文", "rubric": "按句采分", "max_score": 10,
        },
    ]
    if not reading_removed:
        questions = [
            {"number": 21, "stem": "New stem?", "options": _options(), "answer": "C", "score": 2},
            {"number": 22, "stem": "Second?", "options": _options(), "answer": "D", "score": 2},
        ]
        if extra_reading_question:
            questions.append({"number": 23, "stem": "Third?", "options": _options(), "answer": "A", "score": 2})
        sections.insert(1, {
            "kind": "objective", "type": "reading", "title": "阅读 Text 1", "sequence": 2,
            "passage": "A complete passage for reading practice.",
            "questions": questions,
        })
    return {
        "paper": {"year": 2026, "subject": "英语一", "title": "2026 Update Test"},
        "sections": sections,
    }


class PaperPackageUpdateTests(unittest.TestCase):
    def setUp(self) -> None:
        self.temp = tempfile.TemporaryDirectory()
        self.root = Path(self.temp.name)
        self.data = self.root / "data"
        self.data.mkdir(parents=True, exist_ok=True)
        self.db_path = self.data / "question_bank.db"
        self.patches = [
            patch("backend.app.database.DATABASE_PATH", self.db_path),
            patch("backend.app.config.DATA_DIR", self.data),
            patch("backend.app.config.DATABASE_PATH", self.db_path),
            patch("backend.app.config.UPLOAD_DIR", self.data / "uploads"),
            patch("backend.app.config.QUESTION_BANK_DIR", self.data / "question_banks"),
            patch("backend.app.config.SUBJECTIVE_IMAGE_DIR", self.data / "subjective_images"),
        ]
        for item in self.patches:
            item.start()
        database.initialize_database()
        connection = database.connect()
        try:
            package = _package()
            self.imported = paper_packages.import_whole_package(connection, None, package["paper"], package["sections"])
            self.paper_id = int(self.imported["paper"]["id"])
            self.original_cloze_q1 = connection.execute(
                "SELECT q.id FROM questions q JOIN units u ON q.unit_id = u.id WHERE u.paper_id = ? AND q.number = 1",
                (self.paper_id,),
            ).fetchone()["id"]
            self.original_reading_q21 = connection.execute(
                "SELECT q.id FROM questions q JOIN units u ON q.unit_id = u.id WHERE u.paper_id = ? AND q.number = 21",
                (self.paper_id,),
            ).fetchone()["id"]
            self.original_reading_q22 = connection.execute(
                "SELECT q.id FROM questions q JOIN units u ON q.unit_id = u.id WHERE u.paper_id = ? AND q.number = 22",
                (self.paper_id,),
            ).fetchone()["id"]
            session_id = connection.execute(
                "INSERT INTO practice_sessions(mode, paper_id, unit_ids) VALUES ('paper', ?, '[]')",
                (self.paper_id,),
            ).lastrowid
            connection.execute(
                "INSERT INTO practice_answers(session_id, question_id, user_answer, is_correct) VALUES (?, ?, 'A', 1)",
                (session_id, self.original_reading_q21),
            )
            connection.execute(
                "INSERT INTO practice_answers(session_id, question_id, user_answer, is_correct) VALUES (?, ?, 'A', 1)",
                (session_id, self.original_cloze_q1),
            )
            connection.commit()
            self.session_id = session_id
        finally:
            connection.close()

    def tearDown(self) -> None:
        for item in reversed(self.patches):
            item.stop()
        self.temp.cleanup()

    def test_conflict_requires_explicit_update_and_returns_diff(self) -> None:
        package = _package(answer="B", extra_reading_question=True)
        with closing(database.connect()) as connection:
            blocked = paper_packages.validate_whole_package(connection, None, package["paper"], package["sections"])
        self.assertTrue(any("已存在试卷" in item for item in blocked["errors"]))
        self.assertEqual(blocked["conflict"]["code"], "paper_exists")
        self.assertTrue(blocked["conflict"]["can_update"])
        self.assertEqual(blocked["conflict"]["existing"]["id"], self.paper_id)
        self.assertIsNone(blocked["diff"])

        with closing(database.connect()) as connection:
            checked = paper_packages.validate_whole_package(
                connection, None, package["paper"], package["sections"], update_existing=True
            )
        self.assertEqual(checked["errors"], [])
        self.assertEqual(checked["summary"]["mode"], "update")
        self.assertEqual(checked["summary"]["paper"]["id"], self.paper_id)
        diff = checked["diff"]
        self.assertTrue(diff["has_changes"])
        self.assertEqual(diff["summary"]["units_updated"], 2)
        self.assertEqual(diff["summary"]["questions_added"], 1)
        self.assertEqual(diff["summary"]["questions_updated"], 1)  # cloze Q1 answer
        self.assertEqual(diff["summary"]["questions_unchanged"], 3)  # cloze Q2, reading Q21 and reading Q22
        self.assertEqual(diff["summary"]["questions_removed"], 0)
        self.assertEqual(diff["subjective"]["updated"], 0)
        self.assertEqual(diff["subjective"]["unchanged"], 1)
        self.assertEqual(diff["subjective"]["kept_existing"], 0)
        reading = next(item for item in diff["units"] if item["sequence"] == 2)
        self.assertEqual(reading["change"], "updated")
        self.assertIn("questions", reading["fields"])

    def test_update_preserves_ids_and_practice_history_updates_content_and_removes_obsolete(self) -> None:
        package = _package(answer="B", extra_reading_question=True)
        with closing(database.connect()) as connection:
            result = paper_packages.import_whole_package(
                connection, None, package["paper"], package["sections"], update_existing=True
            )
        self.assertEqual(result["mode"], "update")
        self.assertEqual(int(result["paper"]["id"]), self.paper_id)
        self.assertEqual(result["diff"]["summary"]["questions_added"], 1)
        with closing(database.connect()) as connection:
            paper_count = connection.execute("SELECT COUNT(*) FROM papers WHERE deleted_at IS NULL").fetchone()[0]
            self.assertEqual(paper_count, 1)
            cloze_q1 = connection.execute(
                "SELECT id, answer FROM questions WHERE id = ?", (self.original_cloze_q1,)
            ).fetchone()
            self.assertEqual(cloze_q1["answer"], "B")
            reading_q21 = connection.execute(
                "SELECT id, stem, answer FROM questions WHERE id = ?", (self.original_reading_q21,)
            ).fetchone()
            self.assertEqual(reading_q21["stem"], "New stem?")
            self.assertEqual(reading_q21["answer"], "C")
            reading_q22 = connection.execute("SELECT id, stem FROM questions WHERE id = ?", (self.original_reading_q22,)).fetchone()
            self.assertEqual(reading_q22["stem"], "Second?")
            reading_q23 = connection.execute(
                "SELECT q.answer FROM questions q JOIN units u ON q.unit_id = u.id WHERE u.paper_id = ? AND q.number = 23",
                (self.paper_id,),
            ).fetchone()
            self.assertEqual(reading_q23["answer"], "A")
            # Practice history still points to the preserved question id.
            preserved = connection.execute(
                "SELECT COUNT(*) FROM practice_answers WHERE session_id = ? AND question_id = ?",
                (self.session_id, self.original_reading_q21),
            ).fetchone()[0]
            self.assertEqual(preserved, 1)
            # Subjective question was updated rather than duplicated.
            self.assertEqual(connection.execute("SELECT COUNT(*) FROM subjective_questions WHERE paper_id = ?", (self.paper_id,)).fetchone()[0], 1)

        # Removing the reading unit removes its questions and unit while preserving the cloze unit.
        package2 = _package(answer="B", reading_removed=True)
        with closing(database.connect()) as connection:
            checked = paper_packages.validate_whole_package(connection, None, package2["paper"], package2["sections"], update_existing=True)
            diff = checked["diff"]
            self.assertEqual(diff["summary"]["units_removed"], 1)
            self.assertEqual(diff["summary"]["questions_removed"], 3)
            result2 = paper_packages.import_whole_package(connection, None, package2["paper"], package2["sections"], update_existing=True)
        self.assertEqual(result2["mode"], "update")
        with closing(database.connect()) as connection:
            units = connection.execute("SELECT unit_type, sequence FROM units WHERE paper_id = ? ORDER BY sequence", (self.paper_id,)).fetchall()
            self.assertEqual([row["unit_type"] for row in units], ["cloze"])
            self.assertEqual(connection.execute("SELECT COUNT(*) FROM questions q JOIN units u ON q.unit_id = u.id WHERE u.paper_id = ?", (self.paper_id,)).fetchone()[0], 2)
            self.assertIsNotNone(connection.execute("SELECT 1 FROM practice_answers WHERE question_id = ?", (self.original_cloze_q1,)).fetchone())

    def test_no_change_update_is_detected(self) -> None:
        package = _package()
        with closing(database.connect()) as connection:
            checked = paper_packages.validate_whole_package(connection, None, package["paper"], package["sections"], update_existing=True)
        self.assertEqual(checked["errors"], [])
        self.assertFalse(checked["diff"]["has_changes"])
        self.assertEqual(checked["diff"]["summary"]["questions_unchanged"], 4)
        self.assertEqual(checked["diff"]["summary"]["units_unchanged"], 2)
        self.assertEqual(checked["diff"]["subjective"]["unchanged"], 1)

    def test_api_error_code_uses_ui_language_header(self) -> None:
        # Direct service call uses the request context default (Chinese), then
        # switches to English through the same helper as the HTTP middleware.
        from backend.app.api_errors import reset_request_language, set_request_language

        from backend.app.services import paper_extract
        token = set_request_language("en")
        try:
            with closing(database.connect()) as connection:
                with self.assertRaises(ApiError) as context:
                    paper_extract.start_extraction(connection, [], [])
            self.assertEqual(context.exception.code, "extraction_files_missing")
            self.assertIn("Choose a paper PDF", context.exception.message)
        finally:
            reset_request_language(token)


if __name__ == "__main__":
    unittest.main()
