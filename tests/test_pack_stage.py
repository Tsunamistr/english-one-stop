import asyncio
import io
import sqlite3
import tempfile
import unittest
from pathlib import Path

from fastapi import HTTPException, UploadFile

from backend.app import database
from backend.app.services import pack_stage


class PackStageTests(unittest.TestCase):
    def setUp(self):
        self.temporary = tempfile.TemporaryDirectory()
        self.root = Path(self.temporary.name)
        self.path = self.root / "synthetic.db"
        self.db = sqlite3.connect(self.path)
        self.db.row_factory = sqlite3.Row
        self.db.executescript(database.SCHEMA)
        database._run_migrations(self.db)
        self.db.commit()
        self.archive = Path(__file__).resolve().parents[1] / "examples" / "demo-bank.zip"

    def tearDown(self):
        self.db.close()
        self.temporary.cleanup()

    def upload(self, data=None, filename="synthetic.zip"):
        return asyncio.run(
            pack_stage.upload(
                self.db,
                self.root,
                UploadFile(io.BytesIO(self.archive.read_bytes() if data is None else data), filename=filename),
            )
        )

    def test_complete_upload_survives_restart_and_resume_is_idempotent(self):
        stage = self.upload()
        self.assertEqual(self.db.execute("SELECT COUNT(*) FROM import_jobs").fetchone()[0], 0)
        self.db.close()
        self.db = sqlite3.connect(self.path)
        self.db.row_factory = sqlite3.Row
        database._run_migrations(self.db)
        self.db.commit()
        self.assertEqual(pack_stage.pending(self.db, self.root)[0]["stage_id"], stage)
        result = pack_stage.resume(self.db, self.root, stage)
        self.assertEqual(result["id"], pack_stage.resume(self.db, self.root, stage)["id"])
        self.assertEqual(self.db.execute("SELECT COUNT(*) FROM import_jobs").fetchone()[0], 1)
        self.assertEqual(pack_stage.pending(self.db, self.root), [])
        with self.assertRaises(HTTPException):
            pack_stage.discard(self.db, self.root, stage)

    def test_rejects_non_zip_filename(self):
        with self.assertRaises(HTTPException) as caught:
            self.upload(filename="legacy.esq")
        self.assertEqual(caught.exception.status_code, 422)

    def test_bad_archive_is_preserved_without_half_draft(self):
        stage = self.upload(b"invalid archive")
        with self.assertRaises(HTTPException):
            pack_stage.resume(self.db, self.root, stage)
        self.assertEqual(self.db.execute("SELECT COUNT(*) FROM import_jobs").fetchone()[0], 0)
        self.assertTrue((pack_stage.stage_path(self.root, stage) / "archive.zip").exists())

    def test_discard_only_deletes_selected_stage(self):
        one, two = self.upload(), self.upload()
        self.assertEqual(pack_stage.discard(self.db, self.root, one), {"discarded": True})
        self.assertFalse(pack_stage.stage_path(self.root, one).exists())
        self.assertTrue(pack_stage.stage_path(self.root, two).exists())


if __name__ == "__main__":
    unittest.main()
