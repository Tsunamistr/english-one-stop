"""Pure dialogue helpers for AI Tutor: prompts, emotion tags, chunking, stats and reports."""
from __future__ import annotations

import json
import re
from typing import Any, Iterable

from .tutor_presets import TUTOR_ALLOWED_TAGS

TAG_PATTERN = re.compile(
    r"\[(?:happy|excited|surprised|whispering|sighs|laughs|sad|angry|nervous|fearful|panicked|"
    r"disgusted|desperate|frustrated|sarcastic|stammering|shouting|muttering|tired|crying|trembling|"
    r"chuckles|giggles|sobs|scoffs|inhales deeply|gasps|exhales sharply|pants|wheezing|clears throat|"
    r"coughs|groans|sniffs|sneezes|yawns)\]",
    re.IGNORECASE,
)
ABBREVIATIONS = {
    "mr", "mrs", "ms", "dr", "prof", "st", "vs", "etc", "e.g", "i.e", "a.m", "p.m", "u.s", "u.k",
}
SENTENCE_ENDINGS = ".!?。！？"
CLAUSE_ENDINGS = ",;:，；："
FILLER_PATTERN = re.compile(r"\b(?:um+|uh+|erm+|hmm+|you know|i mean|kind of|sort of)\b", re.IGNORECASE)
WORD_PATTERN = re.compile(r"[A-Za-z]+(?:'[A-Za-z]+)?")


def strip_emotion_tags(text: str) -> str:
    cleaned = TAG_PATTERN.sub("", text or "")
    cleaned = re.sub(r"[ \t]{2,}", " ", cleaned)
    cleaned = re.sub(r"\s+([,.!?;:])", r"\1", cleaned)
    return cleaned.strip()


def word_count(text: str) -> int:
    return len(WORD_PATTERN.findall(text or ""))


class SentenceChunker:
    """Split a streaming LLM reply at natural prosodic boundaries.

    The first chunk may break at a comma after a few words so audio can start early;
    later chunks prefer full sentences. Inline emotion tags stay inside their chunk.
    """

    def __init__(self, first_clause_words: int = 7, force_words: int = 42) -> None:
        self.buffer = ""
        self.emitted_any = False
        self.first_clause_words = first_clause_words
        self.force_words = force_words

    def feed(self, delta: str) -> list[str]:
        self.buffer += delta or ""
        return self._extract(final=False)

    def flush(self) -> list[str]:
        return self._extract(final=True)

    def _extract(self, final: bool) -> list[str]:
        outputs: list[str] = []
        while True:
            boundary = self._find_boundary(final)
            if boundary is None:
                break
            piece = self.buffer[: boundary + 1].strip()
            self.buffer = self.buffer[boundary + 1 :].lstrip()
            if piece:
                outputs.append(piece)
                self.emitted_any = True
        if final:
            tail = self.buffer.strip()
            self.buffer = ""
            if tail:
                outputs.append(tail)
                self.emitted_any = True
        return outputs

    def _find_boundary(self, final: bool) -> int | None:
        text = self.buffer
        if not text:
            return None
        depth = 0
        words = 0
        in_word = False
        for index, char in enumerate(text):
            if char == "[":
                depth += 1
                in_word = False
                continue
            if char == "]":
                depth = max(0, depth - 1)
                in_word = False
                continue
            if depth > 0:
                continue
            if char.isalpha():
                if not in_word:
                    words += 1
                    in_word = True
                continue
            if char == "'" and in_word:
                continue
            in_word = False

            if char in SENTENCE_ENDINGS:
                previous = text[:index].rstrip()
                token_match = re.search(r"([A-Za-z][A-Za-z.]*)\.?$", previous) if char == "." else None
                if token_match and token_match.group(1).lower() in ABBREVIATIONS:
                    continue
                # Decimal number (3.14) or a dotted abbreviation such as U.S.
                if char == "." and index > 0 and index + 1 < len(text) and text[index - 1].isdigit() and text[index + 1].isdigit():
                    continue
                if char == "." and index + 1 < len(text) and text[index + 1].isalpha():
                    continue
                next_char = text[index + 1] if index + 1 < len(text) else ""
                if not final and not next_char:
                    # Wait for the next token to know whether this is an abbreviation.
                    continue
                if next_char and next_char not in " \t\n\"'”’)]}":
                    continue
                end = index + 1
                while end < len(text) and text[end] in SENTENCE_ENDINGS:
                    end += 1
                if not final and end >= len(text):
                    # Let a run like "?!" settle with the next delta.
                    continue
                return end - 1

            if char in CLAUSE_ENDINGS:
                if not self.emitted_any and words >= self.first_clause_words:
                    next_char = text[index + 1] if index + 1 < len(text) else ""
                    if not final and not next_char:
                        continue
                    if next_char and next_char not in " \t\n\"'”’)]}":
                        continue
                    return index
                if words >= self.force_words:
                    next_char = text[index + 1] if index + 1 < len(text) else ""
                    if next_char and next_char not in " \t\n\"'”’)]}":
                        continue
                    return index
        return None


def _join(role: dict[str, Any], key: str) -> str:
    value = str(role.get(key) or "").strip()
    return value


def build_system_prompt(session: dict[str, Any]) -> str:
    role = session.get("role") or {}
    topic = session.get("topic") or {}
    difficulty = str(session.get("difficulty") or topic.get("difficulty") or "B1")
    correction_mode = str(session.get("correction_mode") or "immersion")
    name = _join(role, "name") or "the tutor"
    identity = _join(role, "identity")
    persona = _join(role, "persona")
    boundaries = _join(role, "boundaries")
    extra = _join(role, "extra_prompt")
    key_phrases = topic.get("key_phrases") or []
    if not isinstance(key_phrases, list):
        key_phrases = []
    phrases = "; ".join(str(item) for item in key_phrases[:6] if str(item).strip())
    tags = ", ".join(f"[{tag}]" for tag in TUTOR_ALLOWED_TAGS)

    lines = [
        "You are the voice of an English speaking-practice partner inside a local desktop learning app for Chinese learners.",
        f"You are role-playing as {name}" + (f" ({identity})." if identity else "."),
        f"Character brief: {persona}" if persona else "",
        f"Your usual greeting style (for reference, do not copy it word for word): {_join(role, 'opening_line')}" if _join(role, "opening_line") else "",
        f"Boundaries: {boundaries}" if boundaries else "",
        f"Additional direction from the learner: {extra}" if extra else "",
        "",
        f"Current scene / topic: 《{topic.get('title') or 'Free talk'}》" + (f" · {topic.get('category')}" if topic.get("category") else ""),
    ]
    if topic.get("description"):
        lines.append(f"Scene background: {topic['description']}")
    if topic.get("learner_goal"):
        lines.append(f"The learner's goal in this conversation: {topic['learner_goal']}")
    if topic.get("ai_stance"):
        lines.append(f"Your stance / goal as the other person: {topic['ai_stance']}")
    if phrases:
        lines.append(f"Useful phrases for the learner (do not force them, and do not list them unprompted): {phrases}")
    lines.extend(
        [
            "",
            f"Target level: CEFR {difficulty}. Use vocabulary and sentence length that fit this level; speak clearly and at a natural pace for a learner.",
            "",
            "Conversation rules:",
            "- Stay in character. Never mention prompts, policies, or that you are an AI unless the learner explicitly asks for help understanding something.",
            "- Reply in natural spoken English, usually 2-3 short sentences and no more than about 45 words, then keep the conversation moving with one simple question.",
            "- Do not use markdown, bullet lists, headings, emojis, or stage directions. Output only what should be spoken.",
            f"- You may use only these emotion/noise tags inside the spoken text, at most one or two per reply, and only when they genuinely fit: {tags}. Example: \"[happy] Great job! [whispering] Listen closely.\" Never explain the tags or write them without square brackets.",
            "- If the learner makes a grammar or vocabulary mistake, keep the conversation flowing. " + (
                "Naturally recast the correct form in your reply when it fits, without giving a lesson or pausing the role-play."
                if correction_mode == "immersion"
                else "When it matters for understanding, add one brief, friendly correction inside your reply (for example: \"A small tip: we say 'I went', not 'I go'\"), then continue the role-play naturally."
                if correction_mode == "instant"
                else "Do not correct the learner's language; just respond to the meaning."
            ),
            "- If the learner asks you to repeat, speak more slowly, explain a word, or give a hint, briefly step out of the role as a helpful coach, then return to the scene.",
            "- If the learner speaks Chinese, answer briefly in Chinese only for the explanation, then gently invite them back to English.",
            "- Never speak for the learner and never answer your own question.",
        ]
    )
    return "\n".join(line for line in lines if line is not None)


def build_opening_messages(session: dict[str, Any]) -> list[dict[str, str]]:
    role = session.get("role") or {}
    topic = session.get("topic") or {}
    name = str(role.get("name") or "the tutor")
    opening_question = str(topic.get("opening_question") or "").strip()
    instruction = (
        f"Start the conversation now as {name}. Greet the learner in character and begin the scene"
        + (f" with a natural version of this opening prompt: \"{opening_question}\"" if opening_question else "")
        + ". Use 1-2 short spoken sentences, include at most one allowed emotion tag, and end with a question or a clear invitation for the learner to speak."
    )
    return [
        {"role": "system", "content": build_system_prompt(session)},
        {"role": "user", "content": instruction},
    ]


def build_reply_messages(session: dict[str, Any], turns: Iterable[dict[str, Any]], current_user_text: str | None = None) -> list[dict[str, str]]:
    messages: list[dict[str, str]] = [{"role": "system", "content": build_system_prompt(session)}]
    history = list(turns)
    if current_user_text is not None:
        history.append({"role": "user", "content": current_user_text})
    for turn in history[-18:]:
        role = str(turn.get("role") or "")
        if role not in {"user", "assistant"}:
            continue
        content = strip_emotion_tags(str(turn.get("content") or "")) if role == "assistant" else str(turn.get("content") or "")
        content = content.strip()
        if content:
            messages.append({"role": role, "content": content})
    if len(messages) == 1:
        # Defensive: never send an empty conversation to the model.
        messages.extend(build_opening_messages(session)[1:])
    return messages


def compute_stats(turns: Iterable[dict[str, Any]]) -> dict[str, Any]:
    turns = list(turns)
    user_turns = [turn for turn in turns if turn.get("role") == "user" and str(turn.get("content") or "").strip()]
    assistant_turns = [turn for turn in turns if turn.get("role") == "assistant" and str(turn.get("content") or "").strip()]
    user_text = " ".join(str(turn.get("content") or "") for turn in user_turns)
    words = len(WORD_PATTERN.findall(user_text))
    fillers = len(FILLER_PATTERN.findall(user_text))
    speech_ms = sum(int(turn.get("duration_ms") or 0) for turn in user_turns)
    assistant_ms = sum(int(turn.get("duration_ms") or 0) for turn in assistant_turns)
    total_ms = speech_ms + assistant_ms
    return {
        "turns": len(turns),
        "user_turns": len(user_turns),
        "assistant_turns": len(assistant_turns),
        "user_speech_ms": speech_ms,
        "user_words": words,
        "avg_words": round(words / len(user_turns), 1) if user_turns else 0,
        "wpm": round(words / (speech_ms / 60000)) if speech_ms > 0 else 0,
        "fillers": fillers,
        "duration_seconds": round(total_ms / 1000, 1),
    }


def build_report_messages(session: dict[str, Any], turns: Iterable[dict[str, Any]], stats: dict[str, Any]) -> list[dict[str, str]]:
    role = session.get("role") or {}
    topic = session.get("topic") or {}
    transcript = []
    for turn in turns:
        text = str(turn.get("content") or "").strip()
        if not text:
            continue
        label = "Learner" if turn.get("role") == "user" else f"Tutor ({role.get('name') or 'character'})"
        transcript.append(f"{label}: {text}")
    system_prompt = (
        "You are an experienced, kind English speaking coach for Chinese learners. "
        "Read the role-play transcript and write a practical post-session review in Simplified Chinese, with English examples kept in English. "
        "Be specific and encouraging; never invent mistakes that are not in the transcript. "
        "Return ONLY a JSON object (no markdown fences) with this exact shape:\n"
        "{\n"
        '  "summary": "一两句整体评价",\n'
        '  "highlights": ["做得好的具体表现（中文）", "...", "..."],\n'
        '  "improvements": ["可改进的地方（中文，具体可执行）", "...", "..."],\n'
        '  "upgrades": [{"original": "学习者说过的原句（必须来自对话）", "better": "更自然的英文说法", "note": "简短中文解释"}],\n'
        '  "phrases": ["本场值得记住的英文短语或句型", "..."],\n'
        '  "next_step": "下一次练习的一条具体建议（中文）"\n'
        "}\n"
        "Rules: highlights and improvements should each have 2-3 items; upgrades should have 1-3 items (empty list if the learner barely spoke); "
        "phrases should have 2-5 items; use simple, natural spoken English in the upgrades; keep the whole review concise."
    )
    payload = {
        "role": {"name": role.get("name"), "identity": role.get("identity"), "persona": role.get("persona")},
        "topic": {
            "title": topic.get("title"),
            "category": topic.get("category"),
            "description": topic.get("description"),
            "learner_goal": topic.get("learner_goal"),
            "key_phrases": topic.get("key_phrases") or [],
        },
        "difficulty": session.get("difficulty"),
        "stats": stats,
        "transcript": transcript,
    }
    return [
        {"role": "system", "content": system_prompt},
        {"role": "user", "content": json.dumps(payload, ensure_ascii=False)},
    ]


def _as_text_list(value: Any, limit: int = 3) -> list[str]:
    if isinstance(value, str):
        value = [value]
    if not isinstance(value, list):
        return []
    result: list[str] = []
    for item in value:
        text = str(item or "").strip()
        if not text or text.startswith("["):
            continue
        result.append(text[:240])
        if len(result) >= limit:
            break
    return result


def normalize_report(raw: Any, topic: dict[str, Any], *, source: str = "ai") -> dict[str, Any]:
    data = raw if isinstance(raw, dict) else {}
    upgrades: list[dict[str, str]] = []
    for item in data.get("upgrades") if isinstance(data.get("upgrades"), list) else []:
        if not isinstance(item, dict):
            continue
        original = str(item.get("original") or "").strip()
        better = str(item.get("better") or "").strip()
        note = str(item.get("note") or "").strip()
        if better and (original or note):
            upgrades.append({"original": original[:300], "better": better[:300], "note": note[:240]})
        if len(upgrades) >= 4:
            break
    phrases = _as_text_list(data.get("phrases"), 5)
    if not phrases:
        phrases = [str(item) for item in (topic.get("key_phrases") or []) if str(item).strip()][:5]
    report = {
        "summary": str(data.get("summary") or "").strip()[:500],
        "highlights": _as_text_list(data.get("highlights"), 3),
        "improvements": _as_text_list(data.get("improvements"), 3),
        "upgrades": upgrades,
        "phrases": phrases,
        "next_step": str(data.get("next_step") or "").strip()[:300],
        "source": source,
    }
    return report


def local_report(session: dict[str, Any], turns: Iterable[dict[str, Any]], stats: dict[str, Any]) -> dict[str, Any]:
    role = session.get("role") or {}
    topic = session.get("topic") or {}
    name = str(role.get("name") or "Tutor")
    title = str(topic.get("title") or "自由对话")
    user_turns = int(stats.get("user_turns") or 0)
    avg_words = float(stats.get("avg_words") or 0)
    wpm = int(stats.get("wpm") or 0)
    fillers = int(stats.get("fillers") or 0)
    summary = (
        f"本场你和 {name} 围绕「{title}」完成了 {user_turns} 轮开口练习。"
        if user_turns
        else f"本场你和 {name} 的「{title}」还没有开始开口回答，下一次可以先试着说一句。"
    )
    highlights = []
    if user_turns:
        highlights.append(f"完成了 {user_turns} 轮英语表达，全程没有切换成中文。")
    if avg_words >= 7:
        highlights.append(f"平均每轮说 {avg_words} 个词，能展开回答而不是只说单词。")
    elif user_turns:
        highlights.append("愿意开口回应，这是口语进步最重要的第一步。")
    if 80 <= wpm <= 180:
        highlights.append(f"语速约 {wpm} 词/分钟，节奏比较自然。")
    highlights = highlights[:3] or ["开始了一次新的口语练习。"]
    improvements = []
    if fillers > 0:
        improvements.append(f"本场出现了约 {fillers} 次填充词，下一次可以试着用短暂停顿代替 well / you know。")
    if user_turns and avg_words < 6:
        improvements.append("回答偏短，可以试试“观点 + 一个原因或例子”的两句结构。")
    if user_turns < 4:
        improvements.append("对话轮次还可以更多，回答完后可以反问对方一个问题，把话题接下去。")
    improvements.append("下一次用上场景简报里的一两个关键句型，让表达更地道。")
    improvements = improvements[:3]
    report = {
        "summary": summary,
        "highlights": highlights,
        "improvements": improvements,
        "upgrades": [],
        "phrases": [str(item) for item in (topic.get("key_phrases") or []) if str(item).strip()][:5],
        "next_step": f"可以再次进入「{title}」，这次试着每轮至少说两句完整的话。",
        "source": "local",
    }
    return report
