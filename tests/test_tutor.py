from __future__ import annotations

import json
import os
import tempfile
import unittest
from pathlib import Path
from tempfile import TemporaryDirectory
from unittest.mock import patch

from fastapi.testclient import TestClient

from backend.app.services.tutor_dialog import (
    SentenceChunker,
    build_system_prompt,
    compute_stats,
    normalize_report,
    strip_emotion_tags,
)
from backend.app.services.tutor_tags import (
    ALL_TAGS,
    SCENE_TAGS,
    TagStreamSanitizer,
    prefix_active_control,
    sanitize_text,
)
from backend.app.services.volc_speech import (
    _asr_audio_frame,
    _asr_full_request,
    _parse_asr_frame,
    speech_available,
)


class TutorApiTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls) -> None:
        cls.temp = TemporaryDirectory()
        database_path = Path(cls.temp.name) / "tutor-test.db"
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
        try:
            cls.temp.cleanup()
        except PermissionError:
            pass

    def _connection(self):
        from backend.app.database import connect

        return connect()

    def _bootstrap(self) -> dict:
        response = self.client.get("/api/tutor/bootstrap")
        self.assertEqual(response.status_code, 200, response.text)
        return response.json()

    def test_bootstrap_exposes_presets_voices_and_status(self) -> None:
        with patch.dict(os.environ, {"VOLC_SPEECH_API_KEY": ""}):
            data = self._bootstrap()
        self.assertGreaterEqual(len(data["roles"]), 6)
        self.assertGreaterEqual(len(data["topics"]), 20)
        self.assertEqual(len(data["scenes"]), 10)
        self.assertEqual(len(data["voices"]), 7)
        self.assertIn("immersion", [item["value"] for item in data["correction_modes"]])
        self.assertTrue(all(role["is_preset"] for role in data["roles"]))
        self.assertFalse(data["status"]["speech_available"])
        with patch.dict(os.environ, {"VOLC_SPEECH_API_KEY": "test-key"}):
            self.assertTrue(speech_available())

    def test_preset_role_is_protected_and_custom_role_crud_works(self) -> None:
        data = self._bootstrap()
        preset = data["roles"][0]
        payload = {
            "name": "Test Character",
            "identity": "desk clerk",
            "persona": "Chill and patient.",
            "voice_id": data["voices"][0]["id"],
            "speed": 1.0,
            "tone_instruction": "calm",
            "opening_line": "Hi!",
            "boundaries": "",
            "extra_prompt": "",
        }
        self.assertEqual(self.client.put(f"/api/tutor/roles/{preset['id']}", json=payload).status_code, 400)
        self.assertEqual(self.client.delete(f"/api/tutor/roles/{preset['id']}").status_code, 400)

        created = self.client.post("/api/tutor/roles", json=payload)
        self.assertEqual(created.status_code, 200, created.text)
        role = created.json()
        self.assertFalse(role["is_preset"])
        role_id = role["id"]

        payload["name"] = "Test Character 2"
        payload["speed"] = 9
        updated = self.client.put(f"/api/tutor/roles/{role_id}", json=payload)
        self.assertEqual(updated.status_code, 200, updated.text)
        self.assertEqual(updated.json()["name"], "Test Character 2")
        self.assertEqual(updated.json()["speed"], 1.2)  # clamped

        bad_voice = dict(payload, voice_id="not-a-voice")
        self.assertEqual(self.client.post("/api/tutor/roles", json=bad_voice).status_code, 400)

        self.assertEqual(self.client.delete(f"/api/tutor/roles/{role_id}").status_code, 200)
        self.assertEqual(self.client.delete(f"/api/tutor/roles/{role_id}").status_code, 404)

    def test_custom_topic_crud_and_validation(self) -> None:
        data = self._bootstrap()
        preset = data["topics"][0]
        self.assertEqual(self.client.put(f"/api/tutor/topics/{preset['id']}", json=dict(preset, key_phrases=["x"])).status_code, 400)
        self.assertEqual(self.client.delete(f"/api/tutor/topics/{preset['id']}").status_code, 400)

        topic_payload = {
            "title": "My own topic",
            "category": data["categories"][0],
            "description": "A small custom scene.",
            "learner_goal": "Say three sentences.",
            "ai_stance": "Friendly but busy.",
            "difficulty": "B1",
            "key_phrases": ["Could you help me?", "  ", "Thanks a lot!"],
            "opening_question": "Hi, what do you need?",
        }
        created = self.client.post("/api/tutor/topics", json=topic_payload)
        self.assertEqual(created.status_code, 200, created.text)
        topic = created.json()
        self.assertEqual(topic["key_phrases"], ["Could you help me?", "Thanks a lot!"])
        self.assertFalse(topic["is_preset"])

        updated = self.client.put(f"/api/tutor/topics/{topic['id']}", json=dict(topic_payload, title="Renamed topic", difficulty="C1"))
        self.assertEqual(updated.status_code, 200, updated.text)
        self.assertEqual(updated.json()["title"], "Renamed topic")
        self.assertEqual(updated.json()["difficulty"], "C1")

        bad_category = dict(topic_payload, category="Not a category")
        self.assertEqual(self.client.post("/api/tutor/topics", json=bad_category).status_code, 400)
        missing_title = dict(topic_payload, title="   ")
        self.assertEqual(self.client.post("/api/tutor/topics", json=missing_title).status_code, 400)

        self.assertEqual(self.client.delete(f"/api/tutor/topics/{topic['id']}").status_code, 200)

    def test_session_keeps_snapshot_after_role_and_topic_are_deleted(self) -> None:
        data = self._bootstrap()
        custom_role = self.client.post("/api/tutor/roles", json={
            "name": "Snapshot Role",
            "identity": "guide",
            "persona": "Friendly guide for snapshot tests.",
            "voice_id": data["voices"][0]["id"],
            "speed": 1.0,
            "tone_instruction": "",
            "opening_line": "Welcome!",
            "boundaries": "",
            "extra_prompt": "",
        }).json()
        custom_topic = self.client.post("/api/tutor/topics", json={
            "title": "Snapshot Topic",
            "category": data["categories"][1],
            "description": "Snapshot description",
            "learner_goal": "Goal",
            "ai_stance": "Stance",
            "difficulty": "B2",
            "key_phrases": ["Phrase one"],
            "opening_question": "Ready?",
        }).json()

        created = self.client.post("/api/tutor/sessions", json={
            "role_id": custom_role["id"],
            "topic_id": custom_topic["id"],
            "difficulty": "B1",
            "correction_mode": "instant",
            "target_minutes": 15,
        })
        self.assertEqual(created.status_code, 200, created.text)
        session = created.json()
        sid = session["id"]
        self.assertEqual(session["role"]["name"], "Snapshot Role")
        self.assertEqual(session["topic"]["title"], "Snapshot Topic")
        self.assertEqual(session["difficulty"], "B1")
        self.assertEqual(session["correction_mode"], "instant")
        self.assertEqual(session["target_minutes"], 15)

        self.assertEqual(self.client.delete(f"/api/tutor/roles/{custom_role['id']}").status_code, 200)
        self.assertEqual(self.client.delete(f"/api/tutor/topics/{custom_topic['id']}").status_code, 200)
        fetched = self.client.get(f"/api/tutor/sessions/{sid}")
        self.assertEqual(fetched.status_code, 200)
        self.assertEqual(fetched.json()["role"]["name"], "Snapshot Role")
        self.assertEqual(fetched.json()["topic"]["title"], "Snapshot Topic")

        repeated = self.client.post(f"/api/tutor/sessions/{sid}/repeat")
        self.assertEqual(repeated.status_code, 200, repeated.text)
        repeated_session = repeated.json()
        self.assertNotEqual(repeated_session["id"], sid)
        self.assertEqual(repeated_session["role"]["name"], "Snapshot Role")
        self.assertEqual(repeated_session["status"], "active")

        self.assertEqual(self.client.delete(f"/api/tutor/sessions/{sid}").status_code, 200)
        self.assertEqual(self.client.get(f"/api/tutor/sessions/{sid}").status_code, 404)
        self.assertEqual(self.client.delete(f"/api/tutor/sessions/{repeated_session['id']}").status_code, 200)

    def test_free_talk_session_mode_and_scene_default(self) -> None:
        data = self._bootstrap()
        role_id = data["roles"][0]["id"]
        topic_id = data["topics"][0]["id"]

        scene = self.client.post("/api/tutor/sessions", json={"role_id": role_id, "topic_id": topic_id})
        self.assertEqual(scene.status_code, 200, scene.text)
        self.assertEqual(scene.json()["mode"], "scene")
        self.assertEqual(scene.json()["topic"]["id"], topic_id)

        free = self.client.post("/api/tutor/sessions", json={"role_id": role_id, "mode": "free"})
        self.assertEqual(free.status_code, 200, free.text)
        free_session = free.json()
        self.assertEqual(free_session["mode"], "free")
        self.assertEqual(free_session["topic"], {})
        self.assertEqual(free_session["difficulty"], "B1")

        repeated = self.client.post(f"/api/tutor/sessions/{free_session['id']}/repeat")
        self.assertEqual(repeated.status_code, 200, repeated.text)
        self.assertEqual(repeated.json()["mode"], "free")
        self.assertEqual(repeated.json()["topic"], {})

        self.assertEqual(self.client.post("/api/tutor/sessions", json={"role_id": role_id, "mode": "scene"}).status_code, 400)
        self.assertEqual(self.client.post("/api/tutor/sessions", json={"role_id": role_id, "topic_id": topic_id, "mode": "weird"}).status_code, 400)

    def test_hint_and_finish_report_use_model_output(self) -> None:
        from backend.app.services import tutor as tutor_service

        data = self._bootstrap()
        role = next(item for item in data["roles"] if item["name"] == "Prof. Evans")
        topic = next(item for item in data["topics"] if item["slug"] == "grad-interview-intro")
        session = self.client.post("/api/tutor/sessions", json={"role_id": role["id"], "topic_id": topic["id"]}).json()
        sid = session["id"]
        with self._connection() as connection:
            tutor_service.append_turn(connection, sid, "assistant", "Please introduce yourself briefly.", raw_content="[happy] Please introduce yourself briefly.", duration_ms=2400)
            tutor_service.append_turn(connection, sid, "user", "I am a student. I major in computer science.", duration_ms=4200)
            tutor_service.append_turn(connection, sid, "assistant", "That's interesting. Could you tell me about a project?", duration_ms=3000)

        with patch("backend.app.services.tutor.chat_completion", return_value=json.dumps({
            "hint": "I once built a small chatbot for a class project.",
            "translation": "我曾经在课程项目里做过一个小聊天机器人。",
        })) as hint_mock:
            hint_response = self.client.post(f"/api/tutor/sessions/{sid}/hint")
        self.assertEqual(hint_response.status_code, 200, hint_response.text)
        self.assertEqual(hint_response.json()["source"], "ai")
        self.assertIn("chatbot", hint_response.json()["hint"])
        self.assertEqual(hint_mock.call_count, 1)

        report_payload = {
            "summary": "整体表达清楚，但例子还不够具体。",
            "highlights": ["能用完整句子介绍专业", "回答切题，逻辑清楚"],
            "improvements": ["补充一个具体项目例子", "注意 average 句子长度可以再扩展"],
            "upgrades": [{"original": "I am a student.", "better": "I'm currently an undergraduate student.", "note": "更具体、更自然。"}],
            "phrases": ["major in", "work on a project"],
            "next_step": "下一次准备一个 30 秒的项目介绍。",
        }
        with patch("backend.app.services.tutor.chat_completion", return_value=json.dumps(report_payload, ensure_ascii=False)) as report_mock:
            finished = self.client.post(f"/api/tutor/sessions/{sid}/finish")
            fetched = self.client.get(f"/api/tutor/sessions/{sid}")
            again = self.client.post(f"/api/tutor/sessions/{sid}/finish")
        self.assertEqual(finished.status_code, 200, finished.text)
        self.assertEqual(report_mock.call_count, 1)  # cached on the second finish
        result = finished.json()
        self.assertEqual(result["status"], "completed")
        self.assertEqual(result["report"]["source"], "ai")
        self.assertEqual(result["report"]["summary"], report_payload["summary"])
        self.assertEqual(result["report"]["upgrades"][0]["better"], "I'm currently an undergraduate student.")
        stats = result["stats"]
        self.assertEqual(stats["user_turns"], 1)
        self.assertEqual(stats["assistant_turns"], 2)
        self.assertEqual(stats["user_words"], 9)
        self.assertEqual(stats["user_speech_ms"], 4200)
        self.assertEqual(stats["duration_seconds"], 9.6)
        self.assertEqual(fetched.json()["report"]["summary"], report_payload["summary"])
        self.assertEqual(again.json()["report"]["summary"], report_payload["summary"])

    def test_finish_falls_back_to_local_report_when_model_fails(self) -> None:
        from backend.app.services import tutor as tutor_service

        data = self._bootstrap()
        session = self.client.post("/api/tutor/sessions", json={
            "role_id": data["roles"][0]["id"],
            "topic_id": data["topics"][0]["id"],
        }).json()
        sid = session["id"]
        with self._connection() as connection:
            tutor_service.append_turn(connection, sid, "user", "Good morning. I am happy to be here.", duration_ms=3000)
        with patch("backend.app.services.tutor.chat_completion", side_effect=ValueError("no model")):
            finished = self.client.post(f"/api/tutor/sessions/{sid}/finish")
        self.assertEqual(finished.status_code, 200, finished.text)
        report = finished.json()["report"]
        self.assertEqual(report["source"], "local")
        self.assertTrue(report["summary"])
        self.assertTrue(report["highlights"])
        self.assertTrue(report["improvements"])
        self.assertTrue(report["next_step"])
        self.assertTrue(report["phrases"])

    def test_hint_falls_back_to_topic_phrase_when_model_fails(self) -> None:
        data = self._bootstrap()
        session = self.client.post("/api/tutor/sessions", json={
            "role_id": data["roles"][0]["id"],
            "topic_id": data["topics"][0]["id"],
        }).json()
        with patch("backend.app.services.tutor.chat_completion", side_effect=RuntimeError("offline")):
            response = self.client.post(f"/api/tutor/sessions/{session['id']}/hint")
        self.assertEqual(response.status_code, 200, response.text)
        self.assertEqual(response.json()["source"], "template")
        self.assertTrue(response.json()["hint"])


class TutorDialogHelperTests(unittest.TestCase):
    def test_sentence_chunker_prefers_natural_boundaries_and_keeps_tags(self) -> None:
        chunker = SentenceChunker(first_clause_words=3)
        first = chunker.feed("[happy] Great job today")
        self.assertEqual(first, [])
        pieces = chunker.feed(", you explained the idea clearly. [whispering] Now listen to this next part.")
        self.assertTrue(pieces[0].startswith("[happy] Great job today,"))
        self.assertIn("clearly.", pieces[1])
        rest = chunker.flush()
        self.assertEqual(rest, ["[whispering] Now listen to this next part."])

    def test_sentence_chunker_does_not_split_decimals_or_titles(self) -> None:
        chunker = SentenceChunker(first_clause_words=99)
        pieces = chunker.feed("Dr. Smith paid 3.14 dollars for it. Then he left.")
        self.assertEqual(pieces, ["Dr. Smith paid 3.14 dollars for it."])
        self.assertEqual(chunker.flush(), ["Then he left."])

    def test_strip_emotion_tags_removes_only_known_tags(self) -> None:
        self.assertEqual(strip_emotion_tags("[happy] Great job! [whispering] Listen."), "Great job! Listen.")
        self.assertEqual(strip_emotion_tags("Array [1] is fine."), "Array [1] is fine.")

    def test_prompt_tag_policy_scene_vs_free(self) -> None:
        role = {
            "name": "Prof. Evans",
            "identity": "考研复试考官",
            "persona": "A calm, experienced interviewer.",
            "tone_instruction": "沉稳、专业、鼓励",
            "opening_line": "Good morning.",
            "boundaries": "",
            "extra_prompt": "",
        }
        topic = {
            "title": "自我介绍",
            "category": "备考面试",
            "description": "开场环节",
            "learner_goal": "介绍背景",
            "ai_stance": "认真倾听",
            "key_phrases": ["I majored in ..."],
            "difficulty": "B1",
        }
        scene_prompt = build_system_prompt({"mode": "scene", "role": role, "topic": topic, "difficulty": "B1", "correction_mode": "immersion"})
        self.assertIn("沉稳、专业、鼓励", scene_prompt)
        self.assertIn("Current scene / topic", scene_prompt)
        self.assertIn("at most 2 tags", scene_prompt)
        for tag in SCENE_TAGS:
            self.assertIn(f"[{tag}]", scene_prompt)
        for tag in ("angry", "shouting", "sobs"):
            self.assertNotIn(f"[{tag}]", scene_prompt)
        # The old standalone six-tag rule must be gone (single source of truth).
        self.assertNotIn("only these emotion/noise tags", scene_prompt)

        free_prompt = build_system_prompt({"mode": "free", "role": role, "topic": {}, "difficulty": "B1", "correction_mode": "immersion"})
        self.assertIn("Free talk", free_prompt)
        self.assertIn("no fixed topic", free_prompt)
        self.assertIn("at most 3 tags", free_prompt)
        self.assertIn("沉稳、专业、鼓励", free_prompt)
        for tag in ALL_TAGS:
            self.assertIn(f"[{tag}]", free_prompt)

    def test_sanitizer_keeps_only_well_formed_whitelisted_tags(self) -> None:
        # Scene mode: allowed 12 only; out-of-policy tags are dropped.
        self.assertEqual(sanitize_text("[happy] Great job!", "scene"), "[happy] Great job!")
        self.assertEqual(sanitize_text("[angry] Stop it! [happy] Fine.", "scene"), "Stop it! [happy] Fine.")
        self.assertEqual(sanitize_text("[angry] Stop it! [happy] Fine.", "free"), "[angry] Stop it! [happy] Fine.")
        self.assertEqual(sanitize_text("[nervous] Um, [tired] okay [sad] sorry.", "scene"), "[nervous] Um, [tired] okay sorry.")
        # Unsupported, invented or Chinese-wrapper variants are dropped from both modes.
        self.assertEqual(sanitize_text("[serious] Hello [curious] world", "free"), "Hello world")
        self.assertEqual(sanitize_text("[开心] Hello [紧张] world", "scene"), "[happy] Hello [nervous] world")
        self.assertEqual(sanitize_text("[开心] Hello [紧张] world", "free"), "[happy] Hello [nervous] world")
        # Spelling variants, case, spacing and other bracket styles are canonicalised.
        self.assertEqual(sanitize_text("[HAPPY] hi [clear throat] there", "scene"), "[happy] hi [clears throat] there")
        self.assertEqual(sanitize_text("[Sigh] there [laughs]", "scene"), "[sighs] there [laughs]")
        self.assertEqual(sanitize_text("(happy) Hello (serious) there", "scene"), "[happy] Hello there")
        self.assertEqual(sanitize_text("Hello *smiling* there", "scene"), "Hello there")
        self.assertEqual(sanitize_text("Hi (smi", "scene"), "Hi")
        self.assertEqual(sanitize_text("Hello (smi", "scene"), "Hello")
        # Malformed brackets never leak a bracket or an unclosed tag into the TTS text.
        for raw in ("[happy Great job", "Great job [happy", "[happy", "Great [careful wording here"):
            cleaned = sanitize_text(raw, "free")
            self.assertNotIn("[", cleaned)
            self.assertNotIn("]", cleaned)
        self.assertEqual(sanitize_text("[happy Great job", "free"), "Great job")
        self.assertEqual(sanitize_text("Great [careful wording here", "free"), "Great careful wording here")
        self.assertEqual(sanitize_text("[happy][excited][laughs] Hello", "free"), "[happy] [laughs] Hello")
        self.assertEqual(sanitize_text("Hello [happy]", "scene"), "Hello")
        self.assertEqual(sanitize_text("[laughs]", "scene"), "")
        self.assertEqual(sanitize_text("Hello [laughs]", "scene"), "Hello [laughs]")
        # Budget: scene 2, free 3 tags per reply (stacked controls only count once).
        self.assertEqual(sanitize_text("[happy] A [nervous] B [sad] C [tired] D", "scene"), "[happy] A [nervous] B C D")
        self.assertEqual(sanitize_text("[happy] A [angry] B [sad] C [tired] D [excited] E", "free"), "[happy] A [angry] B [sad] C D E")
        # Numbers in brackets are ordinary text and stay intact.
        self.assertEqual(sanitize_text("Array [1] is fine [x].", "scene"), "Array [1] is fine.")

    def test_sanitizer_streaming_handles_split_deltas(self) -> None:
        cleaner = TagStreamSanitizer("scene")
        parts = ["[hap", "py] Great", " job! [whis", "pering] Listen", " now [ser", "ious] please."]
        output = "".join(cleaner.feed(part) for part in parts) + cleaner.flush()
        self.assertEqual(output, "[happy] Great job! [whispering] Listen now please.")

        # A dangling control tag without following text is dropped; trailing vocal sounds stay.
        cleaner = TagStreamSanitizer("scene")
        self.assertEqual(cleaner.feed("[happy] Great job! [sad]") + cleaner.flush(), "[happy] Great job!")
        cleaner = TagStreamSanitizer("scene")
        self.assertEqual(cleaner.feed("Great job! [laughs]") + cleaner.flush(), "Great job! [laughs]")
        # Budget is enforced across delta boundaries.
        cleaner = TagStreamSanitizer("scene")
        text = "".join(cleaner.feed(piece) for piece in ("[happy] A ", "[sad] B ", "[tired] C.")) + cleaner.flush()
        self.assertEqual(text, "[happy] A [sad] B C.")

    def test_active_control_tag_carry_over_between_tts_chunks(self) -> None:
        piece, active = prefix_active_control("[sad] I thought I missed it.", None)
        self.assertEqual(piece, "[sad] I thought I missed it.")
        self.assertEqual(active, "sad")
        piece, active = prefix_active_control("But they extended it.", active)
        self.assertEqual(piece, "[sad] But they extended it.")
        self.assertEqual(active, "sad")
        piece, active = prefix_active_control("[happy] Really? That's great!", active)
        self.assertEqual(piece, "[happy] Really? That's great!")
        self.assertEqual(active, "happy")
        piece, active = prefix_active_control("[laughs]", active)
        self.assertEqual(piece, "[laughs]")
        self.assertEqual(active, "happy")
        piece, active = prefix_active_control("Nice!", None)
        self.assertEqual((piece, active), ("Nice!", None))

    def test_compute_stats_counts_words_fillers_and_speech_time(self) -> None:
        stats = compute_stats([
            {"role": "user", "content": "Um, I think, you know, it is fine.", "duration_ms": 6000},
            {"role": "assistant", "content": "Nice answer!", "duration_ms": 1500},
            {"role": "user", "content": "Thank you.", "duration_ms": 1000},
        ])
        self.assertEqual(stats["user_turns"], 2)
        self.assertEqual(stats["assistant_turns"], 1)
        self.assertEqual(stats["user_words"], 10)
        self.assertEqual(stats["fillers"], 2)
        self.assertEqual(stats["user_speech_ms"], 7000)
        self.assertEqual(stats["avg_words"], 5.0)
        self.assertEqual(stats["duration_seconds"], 8.5)

    def test_normalize_report_sanitizes_and_fills_phrases(self) -> None:
        report = normalize_report({
            "summary": "ok",
            "highlights": "single highlight",
            "improvements": ["[happy] should not leak", "second"],
            "upgrades": [{"original": "a", "better": "b", "note": "c"}, {"better": ""}],
            "phrases": [],
            "next_step": "next",
        }, {"key_phrases": ["fallback phrase"]})
        self.assertEqual(report["highlights"], ["single highlight"])
        self.assertEqual(report["improvements"], ["second"])
        self.assertEqual(report["upgrades"], [{"original": "a", "better": "b", "note": "c"}])
        self.assertEqual(report["phrases"], ["fallback phrase"])
        self.assertEqual(report["source"], "ai")


class VolcProtocolHelperTests(unittest.TestCase):
    def test_full_request_frame_starts_with_sequence_one(self) -> None:
        frame = _asr_full_request({"user": {"uid": "test"}})
        self.assertEqual(frame[:4], bytes((0x11, 0x11, 0x11, 0x00)))
        self.assertEqual(int.from_bytes(frame[4:8], "big"), 1)
        self.assertGreater(int.from_bytes(frame[8:12], "big"), 0)

    def test_audio_frame_sequence_and_last_packet(self) -> None:
        normal = _asr_audio_frame(2, b"\x00\x01" * 100)
        self.assertEqual(normal[:4], bytes((0x11, 0x21, 0x01, 0x00)))
        self.assertEqual(int.from_bytes(normal[4:8], "big", signed=True), 2)
        last = _asr_audio_frame(7, b"\x00\x01" * 100, last=True)
        self.assertEqual(last[:4], bytes((0x11, 0x23, 0x01, 0x00)))
        self.assertEqual(int.from_bytes(last[4:8], "big", signed=True), -7)

    def test_parse_full_server_response_with_sequence(self) -> None:
        import gzip
        import struct

        payload = gzip.compress(json.dumps({"result": {"text": "hello"}, "audio_info": {"duration": 200}}).encode())
        message = bytes((0x11, 0x91, 0x11, 0x00)) + struct.pack(">i", 3) + struct.pack(">I", len(payload)) + payload
        parsed = _parse_asr_frame(message)
        self.assertEqual(parsed["kind"], "result")
        self.assertEqual(parsed["sequence"], 3)
        self.assertEqual(parsed["payload"]["result"]["text"], "hello")


class SpeechConfigApiTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls) -> None:
        cls.temp = TemporaryDirectory()
        database_path = Path(cls.temp.name) / "speech-config-test.db"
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
        try:
            cls.temp.cleanup()
        except PermissionError:
            pass

    def tearDown(self) -> None:
        with patch.dict(os.environ, {"VOLC_SPEECH_API_KEY": ""}):
            self.client.delete("/api/speech/config")

    def test_saved_key_is_encrypted_and_never_returned(self) -> None:
        secret = "11111111-2222-3333-4444-555555555555"
        with patch.dict(os.environ, {"VOLC_SPEECH_API_KEY": ""}):
            initial = self.client.get("/api/speech/config")
            self.assertEqual(initial.status_code, 200)
            self.assertFalse(initial.json()["configured"])
            self.assertEqual(initial.json()["source"], "none")

            saved = self.client.put("/api/speech/config", json={"api_key": secret})
            self.assertEqual(saved.status_code, 200, saved.text)
            self.assertTrue(saved.json()["configured"])
            self.assertEqual(saved.json()["source"], "app")
            self.assertNotIn(secret, saved.text)
            self.assertEqual(saved.json()["tts_model"], "doubao-seed-tts-3.0")

            read = self.client.get("/api/speech/config")
            self.assertEqual(read.json()["source"], "app")
            self.assertNotIn(secret, read.text)
            bootstrap = self.client.get("/api/tutor/bootstrap").json()
            self.assertTrue(bootstrap["status"]["speech_available"])
            self.assertEqual(bootstrap["status"]["speech_source"], "app")

            from backend.app.database import connect
            with connect() as connection:
                row = connection.execute("SELECT value FROM app_settings WHERE key = 'volc_speech_api_key'").fetchone()
            self.assertIsNotNone(row)
            self.assertNotEqual(row["value"], secret)
            self.assertNotIn(secret, str(row["value"]))

            cleared = self.client.delete("/api/speech/config")
            self.assertEqual(cleared.status_code, 200)
            self.assertFalse(cleared.json()["configured"])
            self.assertEqual(cleared.json()["source"], "none")

    def test_env_fallback_and_app_key_priority(self) -> None:
        secret = "aaaaaaaa-bbbb-cccc-dddd-eeeeeeeeeeee"
        with patch.dict(os.environ, {"VOLC_SPEECH_API_KEY": "env-speech-key"}):
            env_config = self.client.get("/api/speech/config").json()
            self.assertTrue(env_config["configured"])
            self.assertEqual(env_config["source"], "env")
            self.client.put("/api/speech/config", json={"api_key": secret})
            app_config = self.client.get("/api/speech/config").json()
            self.assertEqual(app_config["source"], "app")
            self.client.delete("/api/speech/config")
            fallback_config = self.client.get("/api/speech/config").json()
            self.assertEqual(fallback_config["source"], "env")

    def test_empty_key_and_missing_key_test_are_rejected(self) -> None:
        with patch.dict(os.environ, {"VOLC_SPEECH_API_KEY": ""}):
            self.assertEqual(self.client.put("/api/speech/config", json={"api_key": "   "}).status_code, 400)
            self.assertEqual(self.client.put("/api/speech/config", json={"api_key": "has space"}).status_code, 400)
            self.assertEqual(self.client.post("/api/speech/config/test").status_code, 400)


if __name__ == "__main__":
    unittest.main()
