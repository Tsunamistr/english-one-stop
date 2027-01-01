from __future__ import annotations

import base64
import hashlib
import io
import json
import unittest
import zipfile
from pathlib import Path
from tempfile import TemporaryDirectory
from unittest.mock import patch

from fastapi.testclient import TestClient

from backend.app.services.bank_pack import (
    PACK_FORMAT,
    PACK_VERSION,
    BankPackError,
    load_bank_pack,
)

ROOT = Path(__file__).resolve().parents[1]
PNG_1X1 = base64.b64decode(
    "iVBORw0KGgoAAAANSUhEUgAAAAEAAAABCAQAAAC1HAwCAAAAC0lEQVR42mNk"
    "YAAAAAYAAjCB0C8AAAAASUVORK5CYII="
)


def _bank_payload(package_id: str = "org.example.english.media") -> tuple[dict, dict, bytes]:
    paper_key = f"{package_id}.2030"
    asset_id = f"{paper_key}.image.01"
    image_path = "assets/images/test.png"
    paper = {
        "paperKey": paper_key,
        "year": 2030,
        "title": "Archive Bank Media Demo",
        "subject": "英语演示题",
        "units": [
            {
                "unitKey": f"{paper_key}.reading.text1",
                "type": "reading",
                "subtype": "reading_a",
                "title": "Reading Text 1",
                "sequence": 1,
                "passage": {
                    "blocks": [
                        {"blockKey": "image01", "type": "image", "assetId": asset_id, "alt": "一像素测试图片"},
                        {"blockKey": "paragraph01", "type": "paragraph", "text": "The image is used only to verify media round trips."},
                    ]
                },
                "questions": [
                    {
                        "questionKey": f"{paper_key}.q01",
                        "number": 1,
                        "type": "single_choice",
                        "stem": "Why is the image included?",
                        "options": [
                            {"key": "A", "content": "To test media export."},
                            {"key": "B", "content": "To explain grammar."},
                            {"key": "C", "content": "To provide an answer."},
                            {"key": "D", "content": "To replace the passage."},
                        ],
                        "score": 2,
                    }
                ],
            }
        ],
        "answers": {f"{paper_key}.q01": {"correctOption": "A", "score": 2}},
    }
    manifest = {
        "format": PACK_FORMAT,
        "version": PACK_VERSION,
        "packageId": package_id,
        "contentVersion": "1.0.0",
        "title": "Archive Bank Demo",
        "subject": "英语演示题",
        "publisher": "Test Publisher",
        "source": {"type": "demo", "description": "用于验证 zip 题库包"},
        "paperCount": 1,
    }
    bank = {
        "papers": [paper],
        "assets": [{
            "assetId": asset_id,
            "path": image_path,
            "mediaType": "image/png",
            "size": len(PNG_1X1),
            "sha256": hashlib.sha256(PNG_1X1).hexdigest(),
        }],
    }
    return manifest, bank, PNG_1X1


def write_bank_zip(path: Path, *, package_id: str = "org.example.english.media") -> None:
    manifest, bank, image = _bank_payload(package_id)
    with zipfile.ZipFile(path, "w", zipfile.ZIP_DEFLATED) as archive:
        archive.writestr("manifest.json", json.dumps(manifest, ensure_ascii=False))
        archive.writestr("bank.json", json.dumps(bank, ensure_ascii=False))
        archive.writestr("assets/images/test.png", image)


class BankPackApiTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls) -> None:
        cls.temp = TemporaryDirectory(ignore_cleanup_errors=True)
        cls.temp_root = Path(cls.temp.name)
        database_path = cls.temp_root / "bank-pack-test.db"
        cls.db_patch = patch("backend.app.database.DATABASE_PATH", database_path)
        cls.db_patch.start()
        from backend.app.database import initialize_database
        from backend.app.main import app
        initialize_database()
        cls.client = TestClient(app)

    @classmethod
    def tearDownClass(cls) -> None:
        cls.client.close()
        cls.db_patch.stop()
        cls.temp.cleanup()

    def test_load_bank_pack_and_reject_invalid_or_old_archives(self) -> None:
        path = self.temp_root / "media.zip"
        write_bank_zip(path)
        package = load_bank_pack(path)
        self.assertEqual(package["manifest"]["format"], PACK_FORMAT)
        self.assertEqual(len(package["papers"]), 1)
        self.assertIn("org.example.english.media.2030.image.01", package["assets"])

        old = self.temp_root / "old.esq"
        with zipfile.ZipFile(old, "w") as archive:
            archive.writestr("manifest.json", json.dumps({"format": "esq", "schemaVersion": "1.0"}))
            archive.writestr("bank.json", "{}")
        with self.assertRaises(BankPackError):
            load_bank_pack(old)

        malicious = self.temp_root / "evil.zip"
        with zipfile.ZipFile(malicious, "w") as archive:
            archive.writestr("manifest.json", "{}")
            archive.writestr("bank.json", "{}")
            archive.writestr("../outside.txt", "x")
        with self.assertRaises(BankPackError):
            load_bank_pack(malicious)

        script = self.temp_root / "script.zip"
        with zipfile.ZipFile(script, "w") as archive:
            archive.writestr("manifest.json", "{}")
            archive.writestr("bank.json", "{}")
            archive.writestr("assets/run.exe", "x")
        with self.assertRaises(BankPackError):
            load_bank_pack(script)

    def test_zip_import_publish_and_export_roundtrip(self) -> None:
        path = self.temp_root / "roundtrip.zip"
        write_bank_zip(path, package_id="org.example.english.roundtrip")
        response = self.client.post(
            "/api/question-banks/imports",
            files={"file": ("roundtrip.zip", path.read_bytes(), "application/zip")},
        )
        self.assertEqual(response.status_code, 200, response.text)
        job = response.json()
        self.assertEqual(job["format"], "bank-pack-v1")
        self.assertEqual(job["preview"]["totals"]["questions"], 1)
        self.assertEqual(job["preview"]["totals"]["assets"], 1)

        published = self.client.post(
            f"/api/question-banks/imports/{job['id']}/publish",
            json={"resolutions": []},
        )
        self.assertEqual(published.status_code, 200, published.text)
        self.assertTrue(published.json()["published"])

        exported = self.client.get("/api/question-banks/export")
        self.assertEqual(exported.status_code, 200, exported.text)
        self.assertIn("attachment", exported.headers.get("content-disposition", ""))
        exported_path = self.temp_root / "exported.zip"
        exported_path.write_bytes(exported.content)
        with zipfile.ZipFile(io.BytesIO(exported.content)) as archive:
            names = set(archive.namelist())
            self.assertIn("manifest.json", names)
            self.assertIn("bank.json", names)
            manifest = json.loads(archive.read("manifest.json"))
            bank = json.loads(archive.read("bank.json"))
            self.assertEqual(manifest["format"], PACK_FORMAT)
            self.assertEqual(manifest["version"], PACK_VERSION)
            self.assertTrue(any(name.startswith("assets/") for name in names))
            self.assertEqual(bank["papers"][0]["paperKey"], "org.example.english.roundtrip.2030")
        reloaded = load_bank_pack(exported_path)
        self.assertEqual(reloaded["papers"][0]["units"][0]["questions"][0]["answerData"]["correctOption"], "A")

    def test_esq_filename_is_no_longer_accepted(self) -> None:
        response = self.client.post(
            "/api/question-banks/imports",
            files={"file": ("legacy.esq", b"not a zip", "application/octet-stream")},
        )
        self.assertIn(response.status_code, (400, 422))


if __name__ == "__main__":
    unittest.main()
