import json
import sqlite3
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

from backend.app import database
from backend.app.services import model_keys as keys


class ModelKeyTests(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.db = sqlite3.connect(str(Path(self.tmp.name) / 'test.db'), check_same_thread=False)
        self.db.row_factory = sqlite3.Row
        self.db.executescript(database.SCHEMA)
        database._run_migrations(self.db)
        self.db.execute('DELETE FROM ai_profiles')
        self.db.commit()

    def tearDown(self):
        self.db.close()
        self.tmp.cleanup()

    def profile(self, name='Receiver', url='https://EXAMPLE.test/v1', adapter='openai-chat', legacy=''):
        cur = self.db.execute('INSERT INTO ai_profiles(name,base_url,adapter,api_key_encrypted) VALUES (?,?,?,?)',
                              (name, url, adapter, keys.protect_text(legacy)))
        self.db.commit()
        return self.db.execute('SELECT * FROM ai_profiles WHERE id=?', (cur.lastrowid,)).fetchone()

    def test_identity_and_auth(self):
        self.assertEqual(keys.base_identity('https://[ABCD::1]:443/V1/'), 'https://[abcd::1]:443/V1/')
        for invalid in ['https://example.test:bad', 'https://example.test:99999']:
            with self.assertRaises(ValueError):
                keys.base_identity(invalid)
        self.assertEqual(keys.base_identity(' https://EXAMPLE.test/v1 '), 'https://example.test/v1')
        for url in ['http://example.test/v1', 'https://example.test/V1', 'https://example.test', 'https://example.test/v1/']:
            self.assertNotEqual(keys.base_identity(url), 'https://example.test/v1')
        for url in ['https://example.test/?token=x', 'https://u:p@example.test', 'https://example.test\\evil', 'https://exa\nmple.test']:
            with self.assertRaises(ValueError):
                keys.base_identity(url)

    def test_migration_durable_before_cleanup_and_no_plaintext(self):
        profile = self.profile(legacy='synthetic-migration-key')
        with patch.object(keys.os, 'replace', side_effect=OSError('injected')):
            with self.assertRaises(OSError):
                keys.summary(self.db, profile)
        self.assertTrue(self.db.execute('SELECT api_key_encrypted FROM ai_profiles').fetchone()[0])
        self.assertEqual(keys.selected(self.db, profile), 'synthetic-migration-key')
        self.assertIsNone(self.db.execute('SELECT api_key_encrypted FROM ai_profiles').fetchone()[0])
        self.assertNotIn('synthetic-migration-key', keys._path(self.db).read_text())
        self.assertNotIn('synthetic-migration-key', json.dumps(keys.summary(self.db, profile)))
        self.assertEqual(len(keys.summary(self.db, profile)['keys']), 1)


if __name__ == '__main__':
    unittest.main()
