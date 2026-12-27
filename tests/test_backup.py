from __future__ import annotations

import json
import sqlite3
from contextlib import closing
import tempfile
import unittest
import zipfile
from pathlib import Path
from unittest.mock import patch

from backend.app.api_errors import ApiError
from backend.app.security import protect_text, unprotect_text


class BackupRestoreTests(unittest.TestCase):
    def setUp(self) -> None:
        self.temp = tempfile.TemporaryDirectory()
        self.root = Path(self.temp.name)
        self.data = self.root / "data"
        self.db_path = self.data / "question_bank.db"
        for folder in ("uploads", "question_banks", "subjective_images"):
            (self.data / folder).mkdir(parents=True, exist_ok=True)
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
        from backend.app import database
        from backend.app.services import data_backup, model_keys, sync

        self.database = database
        self.backup = data_backup
        self.model_keys = model_keys
        database.initialize_database()
        with closing(database.connect()) as connection:
            sync._ensure_paired_devices_table(connection)
            connection.execute("UPDATE ai_profiles SET is_default = 0")
            profile_id = connection.execute(
                "SELECT id FROM question_bank_profiles WHERE is_default = 1 ORDER BY id LIMIT 1"
            ).fetchone()["id"]
            paper_id = connection.execute(
                "INSERT INTO papers(profile_id, year, subject, title, status) VALUES (?, 2026, '英语一', '2026 Test Paper', 'published')",
                (profile_id,),
            ).lastrowid
            unit_id = connection.execute(
                "INSERT INTO units(paper_id, unit_type, title, sequence, passage) VALUES (?, 'reading', 'Text 1', 1, 'Passage')",
                (paper_id,),
            ).lastrowid
            question_id = connection.execute(
                "INSERT INTO questions(unit_id, number, stem, answer, score, sequence) VALUES (?, 21, 'Question?', 'A', 2, 1)",
                (unit_id,),
            ).lastrowid
            connection.execute(
                "INSERT INTO options(question_id, stable_key, original_label, content, sequence) VALUES (?, 'A', 'A', 'Yes', 1), (?, 'B', 'B', 'No', 2)",
                (question_id, question_id),
            )
            connection.execute(
                "INSERT INTO vocabulary_entries(term, normalized_term, contextual_meaning) VALUES ('example', 'example', 'An example meaning.')"
            )
            ai_profile_id = connection.execute(
                "INSERT INTO ai_profiles(name, base_url, enabled, is_default, default_model) VALUES ('Test API', 'https://example.test/v1', 1, 1, 'vision')"
            ).lastrowid
            connection.execute("UPDATE ai_settings SET api_key_encrypted = ? WHERE id = 1", (protect_text("legacy-secret"),))
            model_keys.save(connection, {
                "version": 1,
                "profiles": {str(ai_profile_id): {
                    "keys": [{"id": "key-1", "name": "Default key", "value": "sidecar-secret"}],
                    "selected": "key-1",
                    "suppressed": [],
                }},
                "suppressed": {},
            })
            connection.execute(
                "INSERT INTO app_settings(key, value) VALUES ('lan_sync_passcode', 'ABC123'), ('lan_sync_enabled', '1')"
            )
            connection.execute(
                "INSERT INTO sync_paired_devices(device_id, pairing_token_hash) VALUES ('device-1', 'hash')"
            )
            connection.commit()
        (self.data / "uploads" / "source.docx").write_bytes(b"uploaded-document")
        (self.data / "question_banks" / "pkg-v1").mkdir(parents=True, exist_ok=True)
        (self.data / "question_banks" / "pkg-v1" / "audio.mp3").write_bytes(b"audio-bytes")
        (self.data / "subjective_images" / "essay.png").write_bytes(b"png-bytes")
        self.sidecar = self.db_path.with_suffix(".model-keys.dpapi")
        self.paper_id = paper_id
        self.ai_profile_id = ai_profile_id

    def tearDown(self) -> None:
        for item in reversed(self.patches):
            item.stop()
        self.temp.cleanup()

    def test_full_snapshot_restore_and_automatic_interval(self) -> None:
        first = self.backup.create_local_snapshot(kind="manual", include_keys=True)
        self.assertTrue(first["includes_api_keys"])
        self.assertEqual(first["kind"], "manual")
        overview = self.backup.overview()
        self.assertEqual(overview["counts"]["papers"], 1)
        self.assertEqual(overview["counts"]["questions"], 1)
        self.assertEqual(overview["counts"]["vocabulary"], 1)
        self.assertTrue(overview["snapshots"])

        with patch("backend.app.services.data_backup._backup_dir", return_value=self.data / "backups"):
            automatic = self.backup.ensure_automatic_snapshot(min_interval_hours=24)
            self.assertIsNotNone(automatic)
            self.assertEqual(automatic["kind"], "auto")
            # A second call inside the interval is skipped.
            count_before = len(self.backup.list_local_snapshots())
            self.assertIsNone(self.backup.ensure_automatic_snapshot(min_interval_hours=24))
            self.assertEqual(len(self.backup.list_local_snapshots()), count_before)

        # Mutate live data in every area, then restore the snapshot.
        with closing(self.database.connect()) as connection:
            connection.execute("DELETE FROM papers WHERE id = ?", (self.paper_id,))
            connection.execute("INSERT INTO papers(profile_id, year, subject, title) VALUES (1, 2025, '英语二', 'Mutated')")
            connection.commit()
        (self.data / "uploads" / "source.docx").write_bytes(b"changed-upload")
        (self.data / "subjective_images" / "essay.png").unlink()
        (self.data / "question_banks" / "pkg-v1" / "audio.mp3").write_bytes(b"changed-audio")
        self.sidecar.unlink()

        with closing(self.database.connect()) as connection:
            result = self.backup.restore_local_snapshot(first["name"], connection)
        self.assertTrue(result["restored"])
        self.assertTrue(result["keys_restored"])
        self.assertEqual(result["counts"]["papers"], 1)
        self.assertEqual(result["counts"]["questions"], 1)
        self.assertTrue(result["lan_pairing_reset"])
        self.assertTrue((self.data / "backups" / result["safety_backup"]).is_file())
        self.assertTrue(result["safety_backup"].startswith("pre-restore-"))
        safety = next(item for item in self.backup.list_local_snapshots() if item["name"] == result["safety_backup"])
        self.assertEqual(safety["kind"], "pre-restore")
        self.assertEqual((self.data / "uploads" / "source.docx").read_bytes(), b"uploaded-document")
        self.assertEqual((self.data / "subjective_images" / "essay.png").read_bytes(), b"png-bytes")
        self.assertEqual((self.data / "question_banks" / "pkg-v1" / "audio.mp3").read_bytes(), b"audio-bytes")
        self.assertEqual(unprotect_text(self.sidecar.read_text(encoding="utf-8")), json.dumps({
            "version": 1,
            "profiles": {str(self.ai_profile_id): {
                "keys": [{"id": "key-1", "name": "Default key", "value": "sidecar-secret"}],
                "selected": "key-1", "suppressed": [],
            }},
            "suppressed": {},
        }, ensure_ascii=True))
        with closing(self.database.connect()) as connection:
            self.assertEqual(connection.execute("SELECT title FROM papers").fetchone()["title"], "2026 Test Paper")
            self.assertIsNone(connection.execute("SELECT value FROM app_settings WHERE key = 'lan_sync_passcode'").fetchone())

    def test_shareable_backup_strips_keys_and_lan_pairing(self) -> None:
        snapshot = self.backup.create_local_snapshot(kind="manual", include_keys=False)
        archive_path = self.data / "backups" / snapshot["name"]
        self.assertFalse(snapshot["includes_api_keys"])
        self.assertEqual(snapshot["scope"], "no_keys")
        with zipfile.ZipFile(archive_path) as archive:
            names = set(archive.namelist())
            manifest = json.loads(archive.read("manifest.json"))
            self.assertNotIn("data/model-keys.dpapi", names)
            self.assertEqual(manifest["scope"], "no_keys")
            extracted_db = self.root / "safe.db"
            extracted_db.write_bytes(archive.read("data/question_bank.db"))
        connection = sqlite3.connect(extracted_db)
        try:
            self.assertIsNone(connection.execute("SELECT api_key_encrypted FROM ai_profiles").fetchone()[0])
            self.assertIsNone(connection.execute("SELECT api_key_encrypted FROM ai_settings").fetchone()[0])
            self.assertEqual(connection.execute("SELECT COUNT(*) FROM app_settings WHERE key LIKE 'lan_sync_%'").fetchone()[0], 0)
            self.assertEqual(connection.execute("SELECT COUNT(*) FROM sync_paired_devices").fetchone()[0], 0)
        finally:
            connection.close()

        # Restoring a safe backup removes the local key sidecar and restores data.
        with closing(self.database.connect()) as connection:
            result = self.backup.restore_archive(archive_path, connection, source_kind="upload", source_name="safe.zip")
        self.assertTrue(result["restored"])
        self.assertFalse(result["keys_restored"])
        self.assertIn("api_keys_excluded", result["warnings"])
        self.assertFalse(self.sidecar.exists())

    def test_invalid_and_tampered_archives_are_rejected_without_touching_data(self) -> None:
        snapshot = self.backup.create_local_snapshot(kind="manual", include_keys=True)
        original = self.data / "backups" / snapshot["name"]

        # Not a zip at all.
        bad = self.root / "bad.zip"
        bad.write_bytes(b"not a zip")
        with closing(self.database.connect()) as connection:
            with self.assertRaises(ApiError) as context:
                self.backup.restore_archive(bad, connection)
            self.assertEqual(context.exception.code, "backup_archive_invalid")

        # Tamper with one asset while leaving the recorded checksum unchanged.
        tampered = self.root / "tampered.zip"
        with zipfile.ZipFile(original) as source, zipfile.ZipFile(tampered, "w") as target:
            for info in source.infolist():
                data = source.read(info)
                if info.filename == "data/uploads/source.docx":
                    data = b"tampered-upload"
                target.writestr(info, data)
        with closing(self.database.connect()) as connection:
            with self.assertRaises(ApiError) as context:
                self.backup.restore_archive(tampered, connection)
            self.assertEqual(context.exception.code, "backup_hash_mismatch")
            self.assertEqual(connection.execute("SELECT COUNT(*) FROM papers WHERE id = ?", (self.paper_id,)).fetchone()[0], 1)
        self.assertEqual((self.data / "uploads" / "source.docx").read_bytes(), b"uploaded-document")

    def test_failed_restore_rolls_back_live_database_and_files(self) -> None:
        snapshot = self.backup.create_local_snapshot(kind="manual", include_keys=True)
        with closing(self.database.connect()) as connection:
            connection.execute("DELETE FROM papers WHERE id = ?", (self.paper_id,))
            connection.execute("INSERT INTO papers(profile_id, year, subject, title) VALUES (1, 2025, '英语二', 'Before Failed Restore')")
            connection.commit()
        (self.data / "uploads" / "source.docx").write_bytes(b"before-failed-restore")
        calls = {"count": 0}
        original_initialize = self.database.initialize_database

        def flaky_initialize():
            calls["count"] += 1
            if calls["count"] == 1:
                raise RuntimeError("simulated migration failure after replacing data")
            return original_initialize()

        with patch("backend.app.services.data_backup.database.initialize_database", side_effect=flaky_initialize):
            with closing(self.database.connect()) as connection:
                with self.assertRaises(ApiError) as context:
                    self.backup.restore_local_snapshot(snapshot["name"], connection)
        self.assertEqual(context.exception.code, "backup_restore_failed")
        self.assertGreaterEqual(calls["count"], 2)
        with closing(self.database.connect()) as connection:
            title = connection.execute("SELECT title FROM papers").fetchone()["title"]
        self.assertEqual(title, "Before Failed Restore")
        self.assertEqual((self.data / "uploads" / "source.docx").read_bytes(), b"before-failed-restore")
        self.assertTrue(self.sidecar.is_file())

    def test_path_traversal_members_are_rejected(self) -> None:
        """Path traversal members are rejected before extraction."""
        snapshot = self.backup.create_local_snapshot(kind="manual", include_keys=True)
        original = self.data / "backups" / snapshot["name"]
        unsafe = self.root / "unsafe.zip"
        with zipfile.ZipFile(original) as source, zipfile.ZipFile(unsafe, "w") as target:
            for info in source.infolist():
                target.writestr(info, source.read(info))
            target.writestr("../escape.txt", "escape")
        with closing(self.database.connect()) as connection:
            with self.assertRaises(ApiError) as context:
                self.backup.restore_archive(unsafe, connection)
            self.assertEqual(context.exception.code, "backup_archive_invalid")
        self.assertFalse((self.root / "escape.txt").exists())


if __name__ == "__main__":
    unittest.main()
