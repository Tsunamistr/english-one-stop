import os
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

import httpx
from fastapi import FastAPI
from fastapi.testclient import TestClient

from backend.app.routers import speech as speech_router
from backend.app.services import speech

FAKE_MP3 = b"ID3\x04\x00\x00\x00\x00\x00\x00" + b"\x00" * 700


def _handler(request: httpx.Request) -> httpx.Response:
    audio = request.url.params.get("audio", "")
    if audio == "community":
        return httpx.Response(200, headers={"content-type": "audio/mpeg"}, content=FAKE_MP3)
    if audio == "broken":
        return httpx.Response(200, headers={"content-type": "text/html"}, content=b"<html>oops</html>" * 60)
    return httpx.Response(404)


class WordAudioTests(unittest.TestCase):
    def setUp(self):
        self.temporary = tempfile.TemporaryDirectory()
        self.cache = Path(self.temporary.name)
        speech._online_fail_until = 0.0

    def tearDown(self):
        speech._online_fail_until = 0.0
        self.temporary.cleanup()

    def test_downloads_then_serves_from_cache_without_network(self):
        calls = []

        def handler(request: httpx.Request) -> httpx.Response:
            calls.append(str(request.url))
            return httpx.Response(200, headers={"content-type": "audio/mpeg"}, content=FAKE_MP3)

        first = speech.word_audio("Community", "us", cache_dir=self.cache, transport=httpx.MockTransport(handler))
        self.assertEqual(first["source"], "online")
        self.assertEqual(first["media_type"], "audio/mpeg")
        self.assertEqual(first["audio"], FAKE_MP3)
        self.assertEqual(len(calls), 1)
        self.assertIn("audio=Community", calls[0])
        self.assertIn("type=2", calls[0])
        self.assertEqual(len(list(self.cache.iterdir())), 1)

        second = speech.word_audio("community", "us", cache_dir=self.cache, transport=httpx.MockTransport(_handler))
        self.assertEqual(second["source"], "cache")
        self.assertEqual(second["audio"], FAKE_MP3)

    def test_network_failure_raises_and_enters_cooldown(self):
        def fail(request: httpx.Request) -> httpx.Response:
            raise httpx.ConnectError("offline", request=request)

        transport = httpx.MockTransport(fail)
        with self.assertRaises(speech.WordAudioUnavailable) as caught:
            speech.word_audio("hello", "us", cache_dir=self.cache, transport=transport)
        self.assertEqual(caught.exception.status_code, 503)
        self.assertEqual(caught.exception.code, "speech_word_audio_unavailable")
        # During the cooldown the next lookup fails fast without another request.
        with self.assertRaises(speech.WordAudioUnavailable):
            speech.word_audio("world", "us", cache_dir=self.cache, transport=transport)
        self.assertEqual(list(self.cache.iterdir()), [])

    def test_invalid_payload_or_http_error_is_rejected(self):
        transport = httpx.MockTransport(_handler)
        for word in ("broken", "missing"):
            speech._online_fail_until = 0.0
            with self.assertRaises(speech.WordAudioUnavailable):
                speech.word_audio(word, "us", cache_dir=self.cache, transport=transport)

    def test_only_single_english_words_are_accepted(self):
        transport = httpx.MockTransport(_handler)
        for text in ("two words", "<speak>hi</speak>", "a" * 60, "", "你好"):
            with self.assertRaises(speech.SpeechError) as caught:
                speech.word_audio(text, "us", cache_dir=self.cache, transport=transport)
            self.assertEqual(caught.exception.status_code, 400)

    def test_can_disable_online_lookup(self):
        with patch.dict(os.environ, {speech.ONLINE_WORD_AUDIO_ENV: "0"}):
            with self.assertRaises(speech.WordAudioUnavailable):
                speech.word_audio("community", "us", cache_dir=self.cache, transport=httpx.MockTransport(_handler))

    def test_route_serves_mp3_and_reports_errors(self):
        app = FastAPI()
        app.include_router(speech_router.router, prefix="/api")
        transport = httpx.MockTransport(_handler)

        def fake_word_audio(text: str, accent: str = "us") -> dict:
            return speech.word_audio(text, accent, cache_dir=self.cache, transport=transport)

        with patch.object(speech_router, "word_audio", side_effect=fake_word_audio), TestClient(app) as client:
            response = client.get("/api/speech/word", params={"text": "community"})
            self.assertEqual(response.status_code, 200)
            self.assertEqual(response.headers["content-type"], "audio/mpeg")
            self.assertEqual(response.headers["x-speech-source"], "online")
            self.assertEqual(response.content, FAKE_MP3)
            cached = client.get("/api/speech/word", params={"text": "community"})
            self.assertEqual(cached.status_code, 200)
            self.assertEqual(cached.headers["x-speech-source"], "cache")
            bad = client.get("/api/speech/word", params={"text": "two words"})
            self.assertEqual(bad.status_code, 400)
            self.assertEqual(bad.headers["x-speech-error"], "speech_not_single_word")


if __name__ == "__main__":
    unittest.main()
