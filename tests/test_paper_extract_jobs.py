from __future__ import annotations

import tempfile
import unittest
from contextlib import closing
from pathlib import Path
from unittest.mock import patch

from PIL import Image

from backend.app import database
from backend.app.api_errors import ApiError, reset_request_language, set_request_language
from backend.app.services import paper_extract


class FakeExecutor:
    def __init__(self) -> None:
        self.calls: list[tuple] = []

    def submit(self, fn, *args, **kwargs):
        self.calls.append((fn, args, kwargs))
        return None


class PaperExtractionJobTests(unittest.TestCase):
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
        self.executor = FakeExecutor()
        self.executor_patch = patch.object(paper_extract, "_EXECUTOR", self.executor)
        self.executor_patch.start()
        self.model_patch = patch.object(
            paper_extract.subjective,
            "resolve_ai_model",
            return_value={
                "profile_id": 1,
                "profile_name": "Test API",
                "model_id": "vision-model",
                "display_name": "Vision Model",
            },
        )
        self.model_patch.start()
        self.token = set_request_language("en")

    def tearDown(self) -> None:
        reset_request_language(self.token)
        self.model_patch.stop()
        self.executor_patch.stop()
        for item in reversed(self.patches):
            item.stop()
        self.temp.cleanup()

    def _start(self, filename: str = "paper.pdf", payload: bytes = b"%PDF-1.4 placeholder"):
        with closing(database.connect()) as connection:
            return paper_extract.start_extraction(
                connection,
                [(filename, payload)],
                [],
                profile_id=1,
                model_id="vision-model",
            )

    def _patch_extractors(self):
        pages = [paper_extract.ExtractionPage(number=1, source="paper.pdf", image=Image.new("RGB", (32, 32), "white"))]
        manifest = {
            "schema_version": 1,
            "paper": {"year": 2026, "subject": "英语一", "title": "2026 Test Paper"},
            "sections": [
                {"kind": "objective", "type": "cloze", "title": "完形填空", "sequence": 1, "passage": "Test", "questions": [
                    {"number": 1, "stem": "", "answer": "A", "score": 0.5, "options": [{"key": "A", "content": "x"}, {"key": "B", "content": "y"}]},
                ]},
            ],
            "recognition_notes": [],
        }

        def build(files, progress):
            progress("preparing_pages", {})
            return pages

        def extract(connection, built_pages, **kwargs):
            progress = kwargs.get("progress")
            if callable(progress):
                progress("analyzing_outline", {"pages": len(built_pages)})
                progress("extracting_section", {"index": 1, "total": 1, "title": "完形填空"})
            cancelled = kwargs.get("cancelled")
            if callable(cancelled):
                cancelled()
            return manifest

        return (
            patch.object(paper_extract, "_build_pages", side_effect=build),
            patch.object(paper_extract, "_extract_manifest", side_effect=extract),
        )

    def test_start_persists_job_and_inputs_then_worker_persists_result(self) -> None:
        started = self._start()
        job_id = started["id"]
        self.assertEqual(started["status"], "queued")
        self.assertEqual(started["files"], ["paper.pdf"])
        self.assertEqual(len(self.executor.calls), 1)
        job_dir = self.data / "extractions" / job_id
        self.assertTrue(any((job_dir / "inputs").glob("*.pdf")))
        with closing(database.connect()) as connection:
            row = connection.execute("SELECT * FROM paper_extraction_jobs WHERE id = ?", (job_id,)).fetchone()
        self.assertEqual(row["status"], "queued")
        self.assertIn("00-", row["input_files"])

        build_patch, extract_patch = self._patch_extractors()
        with build_patch, extract_patch:
            paper_extract._run_job(job_id)

        finished = paper_extract.get_extraction(job_id)
        self.assertEqual(finished["status"], "ready")
        self.assertEqual(finished["result"]["manifest"]["paper"]["title"], "2026 Test Paper")
        self.assertIn("elapsed_seconds", finished)
        self.assertTrue(any("No answer file was provided" in item for item in finished["warnings"]))
        self.assertFalse(job_dir.exists())  # inputs are cleaned once the result is persisted

        # The result stays reachable even after the in-memory job would have vanished.
        paper_extract._ACTIVE_JOBS.clear()
        again = paper_extract.get_extraction(job_id)
        self.assertEqual(again["status"], "ready")
        self.assertEqual(again["result"]["pages"], 1)

    def test_processing_job_is_recovered_after_restart(self) -> None:
        started = self._start()
        job_id = started["id"]
        paper_extract._update_job(job_id, status="processing", stage_code="extracting_section", stage_params={"index": 2, "total": 5, "title": "阅读"}, started_at=paper_extract._now())
        self.executor.calls.clear()
        recovered = paper_extract.recover_extraction_jobs()
        self.assertEqual(recovered, 1)
        self.assertEqual(len(self.executor.calls), 1)
        resumed = paper_extract.get_extraction(job_id)
        self.assertEqual(resumed["status"], "queued")
        self.assertEqual(resumed["stage_code"], "resuming")
        self.assertIsNone(resumed["started_at"])

        build_patch, extract_patch = self._patch_extractors()
        with build_patch, extract_patch:
            paper_extract._run_job(job_id)
        self.assertEqual(paper_extract.get_extraction(job_id)["status"], "ready")

    def test_failed_job_can_retry_and_queued_job_can_cancel(self) -> None:
        started = self._start()
        job_id = started["id"]
        paper_extract._set_failed(job_id, "extraction_timeout", "The vision model timed out.", "模型识图超时")
        failed = paper_extract.get_extraction(job_id)
        self.assertEqual(failed["status"], "failed")
        self.assertEqual(failed["error_code"], "extraction_timeout")
        self.assertIn("timed out", failed["error"])
        self.executor.calls.clear()
        retried = paper_extract.retry_extraction(job_id)
        self.assertEqual(retried["status"], "queued")
        self.assertEqual(retried["error"], "")
        self.assertEqual(len(self.executor.calls), 1)
        cancelled = paper_extract.cancel_extraction(job_id)
        self.assertEqual(cancelled["status"], "cancelled")
        self.assertEqual(cancelled["stage_code"], "cancelled")

    def test_running_job_cancel_flag_is_honoured(self) -> None:
        started = self._start()
        job_id = started["id"]
        paper_extract._update_job(job_id, status="processing", stage_code="analyzing_outline", started_at=paper_extract._now())
        after = paper_extract.cancel_extraction(job_id)
        self.assertTrue(after["cancel_requested"])
        self.assertEqual(after["status"], "processing")
        with self.assertRaises(paper_extract.ExtractionCancelled):
            paper_extract._check_cancelled(job_id)

    def test_missing_inputs_fail_with_stable_code(self) -> None:
        started = self._start()
        job_id = started["id"]
        import shutil
        shutil.rmtree(self.data / "extractions" / job_id)
        paper_extract._run_job(job_id)
        failed = paper_extract.get_extraction(job_id)
        self.assertEqual(failed["status"], "failed")
        self.assertEqual(failed["error_code"], "extraction_inputs_missing")
        self.assertIn("no longer available", failed["error"])

    def test_validation_errors_are_coded_and_localized(self) -> None:
        with closing(database.connect()) as connection:
            with self.assertRaises(ApiError) as context:
                paper_extract.start_extraction(connection, [], [])
        self.assertEqual(context.exception.status_code, 400)
        self.assertEqual(context.exception.code, "extraction_files_missing")
        self.assertIn("Choose a paper PDF", context.exception.message)
        english = context.exception.detail()
        token = set_request_language("zh")
        try:
            chinese = context.exception.detail()
        finally:
            reset_request_language(token)
        self.assertEqual(english["code"], "extraction_files_missing")
        self.assertNotEqual(english["message"], chinese["message"])

    def test_stage_labels_follow_request_language(self) -> None:
        token = set_request_language("en")
        try:
            self.assertEqual(
                paper_extract._stage_label("extracting_section", {"index": 2, "total": 9, "title": "阅读 Text 1"}),
                "Recognising 2/9: 阅读 Text 1",
            )
            zh_token = set_request_language("zh")
            try:
                self.assertEqual(
                    paper_extract._stage_label("extracting_section", {"index": 2, "total": 9, "title": "阅读 Text 1"}),
                    "AI 正在识别 2/9：阅读 Text 1",
                )
            finally:
                reset_request_language(zh_token)
        finally:
            reset_request_language(token)


if __name__ == "__main__":
    unittest.main()
