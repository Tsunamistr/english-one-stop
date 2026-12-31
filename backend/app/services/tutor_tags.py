"""Inline audio-tag catalog, mode policy and streaming sanitizer for AI Tutor.

The Seed TTS 3.0 bidirectional WebSocket endpoint only honours a closed set of
36 inline tags.  LLM output is therefore never forwarded verbatim: every reply
passes through :class:`TagStreamSanitizer`, which keeps only well-formed,
whitelisted tags for the active mode, enforces the per-reply budget and strips
malformed brackets before the text reaches the sentence chunker and TTS.
"""
from __future__ import annotations

import re
from dataclasses import dataclass

# ---------------------------------------------------------------------------
# Tag catalog (Seed TTS 3.0 bidirectional streaming closed set: 19 + 17 = 36)
# ---------------------------------------------------------------------------

EMOTION_TAGS: tuple[str, ...] = (
    "happy",
    "excited",
    "surprised",
    "sad",
    "angry",
    "nervous",
    "fearful",
    "panicked",
    "disgusted",
    "desperate",
    "frustrated",
    "sarcastic",
    "tired",
)
DELIVERY_TAGS: tuple[str, ...] = (
    "whispering",
    "shouting",
    "muttering",
    "stammering",
    "crying",
    "trembling",
)
CONTROL_TAGS: tuple[str, ...] = EMOTION_TAGS + DELIVERY_TAGS
VOCAL_TAGS: tuple[str, ...] = (
    "laughs",
    "chuckles",
    "giggles",
    "sobs",
    "scoffs",
    "inhales deeply",
    "gasps",
    "exhales sharply",
    "sighs",
    "pants",
    "wheezing",
    "clears throat",
    "coughs",
    "groans",
    "sniffs",
    "sneezes",
    "yawns",
)
ALL_TAGS: tuple[str, ...] = CONTROL_TAGS + VOCAL_TAGS

# Curated set for fixed-topic scene practice: the original six plus six light additions.
SCENE_EMOTION_TAGS: tuple[str, ...] = ("happy", "excited", "surprised", "sad", "nervous", "tired")
SCENE_DELIVERY_TAGS: tuple[str, ...] = ("whispering",)
SCENE_VOCAL_TAGS: tuple[str, ...] = ("laughs", "chuckles", "sighs", "gasps", "clears throat")
SCENE_TAGS: tuple[str, ...] = SCENE_EMOTION_TAGS + SCENE_DELIVERY_TAGS + SCENE_VOCAL_TAGS

TAG_SET = frozenset(ALL_TAGS)
SCENE_TAG_SET = frozenset(SCENE_TAGS)
CONTROL_TAG_SET = frozenset(CONTROL_TAGS)
VOCAL_TAG_SET = frozenset(VOCAL_TAGS)

TAG_ZH: dict[str, str] = {
    "happy": "开心", "excited": "兴奋", "surprised": "惊讶", "sad": "伤心",
    "angry": "生气", "nervous": "紧张", "fearful": "害怕", "panicked": "惊慌",
    "disgusted": "厌恶", "desperate": "急切", "frustrated": "懊恼",
    "sarcastic": "讽刺", "tired": "疲惫", "whispering": "耳语",
    "shouting": "大喊", "muttering": "嘟囔", "stammering": "结巴",
    "crying": "哭着说", "trembling": "声音发抖", "laughs": "笑声",
    "chuckles": "轻笑", "giggles": "咯咯笑", "sobs": "抽泣", "scoffs": "嗤笑",
    "inhales deeply": "深吸气", "gasps": "倒吸气", "exhales sharply": "急呼气",
    "sighs": "叹气", "pants": "急喘", "wheezing": "喘鸣声",
    "clears throat": "清嗓子", "coughs": "咳嗽声", "groans": "痛哼",
    "sniffs": "吸鼻子", "sneezes": "喷嚏声", "yawns": "打哈欠",
}

# The remaining 46 tags of the 82-tag single-direction set: recognised so that
# stage-style wrappers such as "(serious)" are dropped instead of being spoken.
_UNSUPPORTED_ZH: dict[str, str] = {
    "bored": "无聊", "distressed": "心理痛苦", "curious": "好奇", "puzzled": "疑惑",
    "confident": "自信", "commanding": "命令", "pleading": "恳求",
    "reassuring": "安抚", "laughing": "边笑边说", "disappointed": "失望",
    "hopeless": "无望", "worried": "担心", "embarrassed": "尴尬", "guilty": "愧疚",
    "thoughtful": "若有所思", "indifferent": "冷漠", "very low pitch": "音高很低",
    "low pitch": "音高低", "high pitch": "音高高", "very high pitch": "音高很高",
    "very slow": "语速很慢", "slow": "慢速", "fast": "快速", "very fast": "语速很快",
    "very quiet": "极低音量", "quiet": "低音量", "loud": "高音量",
    "very loud": "极高音量", "soft": "轻柔发声", "weak": "无力",
    "in pain": "疼痛中说话", "panting": "边喘气边说", "sympathetic": "同情",
    "serious": "严肃", "hurried": "急促", "whimpers": "呜咽", "cries": "哭声",
    "wails": "嚎哭", "screams": "尖叫", "inhales": "吸气", "exhales": "呼气",
    "grunts": "闷哼", "smacks lips": "咂嘴", "clicks tongue": "啧舌",
    "laughing hysterically": "失控狂笑", "swallows": "吞咽",
}
UNSUPPORTED_TAGS = frozenset(_UNSUPPORTED_ZH)
_UNSUPPORTED_ZH_REVERSE: dict[str, str] = {zh: en for en, zh in _UNSUPPORTED_ZH.items()}
_ZH_REVERSE: dict[str, str] = {zh: en for en, zh in TAG_ZH.items()}

# Singular / shorthand spelling variants produced by LLMs.  Only forms whose
# meaning is unambiguous are mapped; anything else is dropped instead.
TAG_ALIASES: dict[str, str] = {
    "laugh": "laughs", "chuckle": "chuckles", "giggle": "giggles", "sob": "sobs",
    "scoff": "scoffs", "sigh": "sighs", "pant": "pants", "gasp": "gasps",
    "cough": "coughs", "groan": "groans", "sniff": "sniffs", "sneeze": "sneezes",
    "yawn": "yawns", "inhale deeply": "inhales deeply", "exhale sharply": "exhales sharply",
    "clear throat": "clears throat", "clear throats": "clears throat",
    "clears throats": "clears throat", "whisper": "whispering", "shout": "shouting",
    "mutter": "muttering", "stammer": "stammering", "tremble": "trembling",
    "cry": "crying", "snivels": "sniffs",
}

# Common stage-direction words LLMs invent; inside ( ), < > or * * they are
# treated as non-spoken direction and removed, plain text is left untouched.
_STAGE_WORDS = frozenset({
    "calm", "calmly", "gentle", "gently", "smile", "smiles", "smiling", "grin",
    "grins", "grinning", "cheerful", "cheerfully", "warm", "warmly", "soft",
    "softly", "excitedly", "sadly", "angrily", "nervously", "happily", "neutral",
    "pause", "pauses", "short pause", "beat", "nod", "nods", "nodding", "shrug",
    "shrugs", "laughs softly", "chuckles softly", "sighs softly", "slightly",
})

_MAX_SQUARE_CONTENT = 100
_MAX_OTHER_CONTENT = 40

_TAG_TOKEN_RE = re.compile(
    r"\[(?:" + "|".join(re.escape(tag) for tag in sorted(ALL_TAGS, key=len, reverse=True)) + r")\]",
    re.IGNORECASE,
)
_CONTROL_TOKEN_RE = re.compile(
    r"\[(?:" + "|".join(re.escape(tag) for tag in sorted(CONTROL_TAGS, key=len, reverse=True)) + r")\]",
    re.IGNORECASE,
)


def normalize_tag_content(raw: str) -> str:
    text = str(raw or "").replace("\u3000", " ").lower()
    text = text.replace("_", " ").replace("-", " ")
    text = re.sub(r"\s+", " ", text).strip()
    return text.strip(" \t\r\n,.;:!?\"'“”‘’")


def canonical_tag(raw: str) -> str | None:
    name = normalize_tag_content(raw)
    if name in TAG_SET:
        return name
    if name in TAG_ALIASES:
        return TAG_ALIASES[name]
    if name in _ZH_REVERSE:
        return _ZH_REVERSE[name]
    return None


def _is_stage_direction(raw: str) -> bool:
    name = normalize_tag_content(raw)
    if not name:
        return True
    if name in UNSUPPORTED_TAGS or name in _UNSUPPORTED_ZH_REVERSE or name in _STAGE_WORDS:
        return True
    words = name.split()
    return len(words) <= 5 and words[0] in _STAGE_WORDS


def _is_partial_tag_prefix(raw: str) -> bool:
    name = normalize_tag_content(raw)
    if len(name) < 2:
        return False
    vocabulary = (
        TAG_SET | frozenset(TAG_ALIASES) | frozenset(_ZH_REVERSE)
        | UNSUPPORTED_TAGS | frozenset(_UNSUPPORTED_ZH_REVERSE) | _STAGE_WORDS
    )
    return any(item.startswith(name) for item in vocabulary)


def _strip_leading_tag_word(raw: str) -> str:
    """For an unclosed '[' fragment, drop a leading tag word but keep the rest."""
    text = str(raw or "")
    stripped = text.lstrip()
    if not stripped:
        return ""
    name = normalize_tag_content(stripped)
    if name in TAG_SET or name in TAG_ALIASES or name in _ZH_REVERSE or name in UNSUPPORTED_TAGS or name in _UNSUPPORTED_ZH_REVERSE:
        return ""
    match = re.match(r"^([A-Za-z][A-Za-z ]{0,30}?)(?=\s|$|[,.!?;:])", stripped)
    if match:
        head = normalize_tag_content(match.group(1))
        # only drop the leading word if it is itself a known tag/alias
        if head in TAG_SET or head in TAG_ALIASES or head in _ZH_REVERSE or head in UNSUPPORTED_TAGS or head in _UNSUPPORTED_ZH_REVERSE:
            return stripped[match.end():].lstrip(" ")
    return stripped


def strip_known_tags(text: str) -> str:
    """Remove every syntactically valid known tag (used for spoken-text checks)."""
    return _TAG_TOKEN_RE.sub("", str(text or ""))


# ---------------------------------------------------------------------------
# Policy
# ---------------------------------------------------------------------------

@dataclass(frozen=True)
class TagPolicy:
    mode: str
    allowed: frozenset[str]
    max_tags: int


SCENE_TAG_BUDGET = 2
FREE_TAG_BUDGET = 3
SCENE_POLICY = TagPolicy("scene", SCENE_TAG_SET, SCENE_TAG_BUDGET)
FREE_POLICY = TagPolicy("free", TAG_SET, FREE_TAG_BUDGET)


def policy_for_mode(mode: str | None) -> TagPolicy:
    value = str(mode or "scene").strip().lower()
    return FREE_POLICY if value in {"free", "free-talk", "free_talk", "chat"} else SCENE_POLICY


def resolve_session_mode(session: dict) -> str:
    explicit = str((session or {}).get("mode") or "").strip().lower()
    if explicit in {"scene", "free"}:
        return explicit
    topic = (session or {}).get("topic") or {}
    return "scene" if str(topic.get("title") or "").strip() else "free"


# ---------------------------------------------------------------------------
# Active control-tag carry-over between TTS text events
# ---------------------------------------------------------------------------

def prefix_active_control(piece: str, active: str | None) -> tuple[str, str | None]:
    """Prepend the active control tag to a chunk because TTS resets it per text event."""
    text = str(piece or "")
    tags = [match[1:-1].lower() for match in _CONTROL_TOKEN_RE.findall(text)]
    next_active = tags[-1] if tags else active
    if active and not _CONTROL_TOKEN_RE.match(text.lstrip()):
        if strip_known_tags(text).strip():
            text = f"[{active}] {text}"
    return text, next_active


# ---------------------------------------------------------------------------
# Incremental sanitizer
# ---------------------------------------------------------------------------

_SQUARE_WRAPPERS = {"[": "]", "［": "］", "【": "】"}
_OTHER_WRAPPERS = {"(": ")", "（": "）", "<": ">", "*": "*"}
_ABORT_PUNCTUATION = set(".!?,;:\n\r")


class TagStreamSanitizer:
    """Incrementally clean an LLM token stream before it reaches TTS.

    ``feed(delta)`` returns the cleaned part that is safe to forward now;
    ``flush()`` resolves a dangling wrapper and drops pending control tags that
    never received any spoken text after them.
    """

    def __init__(self, mode: str = "scene", *, max_tags: int | None = None) -> None:
        self.policy = policy_for_mode(mode)
        self.max_tags = self.policy.max_tags if max_tags is None else max(0, int(max_tags))
        self._out: list[str] = []
        self._last_char = ""
        self._text_emitted = False
        self._need_space = False
        self._pending_tags: list[str] = []
        self._accepted = 0
        # (opener, closer, buffer, is_square)
        self._wrapper: tuple[str, str, list[str], bool] | None = None

    # -- public API ---------------------------------------------------------
    def feed(self, delta: str) -> str:
        text = str(delta or "")
        index = 0
        while index < len(text):
            char = text[index]
            if self._wrapper is not None:
                if self._consume_wrapper_char(char):
                    index += 1
                # when False, the current char was not consumed and must be
                # processed again in the normal state.
                continue
            if char in _SQUARE_WRAPPERS:
                self._wrapper = (char, _SQUARE_WRAPPERS[char], [], True)
            elif char in _OTHER_WRAPPERS:
                self._wrapper = (char, _OTHER_WRAPPERS[char], [], False)
            else:
                self._process_text_char(char)
            index += 1
        result = "".join(self._out)
        self._out.clear()
        return result

    def flush(self) -> str:
        if self._wrapper is not None:
            opener, closer, buf, is_square = self._wrapper
            self._wrapper = None
            content = "".join(buf)
            tag = canonical_tag(content)
            if tag is not None:
                self._queue_tag(tag)
            elif is_square:
                remainder = _strip_leading_tag_word(content)
                for char in remainder:
                    self._process_text_char(char)
            elif _is_stage_direction(content) or _is_partial_tag_prefix(content):
                pass
            else:
                for char in opener + content:
                    self._process_text_char(char)
        # Control tags without following spoken text are dropped.  Trailing
        # vocal tags are kept only when some spoken text was already emitted.
        for tag in self._pending_tags:
            if tag in CONTROL_TAG_SET:
                continue
            if self._text_emitted:
                self._emit_tag_token(tag)
        self._pending_tags.clear()
        result = "".join(self._out)
        self._out.clear()
        return result

    # -- internals ----------------------------------------------------------
    def _consume_wrapper_char(self, char: str) -> bool:
        """Return True if char was consumed; False means reprocess in normal state."""
        assert self._wrapper is not None
        opener, closer, buf, is_square = self._wrapper
        if char == closer:
            content = "".join(buf)
            self._wrapper = None
            self._resolve_wrapper(opener, closer, content, is_square, closed=True)
            return True
        if is_square:
            if char in "\r\n":
                content = "".join(buf)
                self._wrapper = None
                self._finish_unclosed_square(content)
                return False
            buf.append(char)
            if len(buf) > _MAX_SQUARE_CONTENT:
                content = "".join(buf[:-1])
                self._wrapper = None
                self._finish_unclosed_square(content)
                # reprocess the newest char normally
                return False
            return True
        # Non-square wrapper: only accept a short alphabetic phrase.
        if not buf and not (char.isalpha() or "\u4e00" <= char <= "\u9fff"):
            self._wrapper = None
            for literal in opener + char:
                self._process_text_char(literal)
            return True
        if char in _ABORT_PUNCTUATION:
            self._wrapper = None
            for literal in opener + "".join(buf):
                self._process_text_char(literal)
            return False
        buf.append(char)
        if len(buf) > _MAX_OTHER_CONTENT:
            self._wrapper = None
            for literal in opener + "".join(buf):
                self._process_text_char(literal)
            return True
        return True

    def _resolve_wrapper(self, opener: str, closer: str, content: str, is_square: bool, *, closed: bool) -> None:
        tag = canonical_tag(content)
        if tag is not None:
            self._queue_tag(tag)
            return
        if is_square:
            if not closed:
                self._finish_unclosed_square(content)
            elif not re.search(r"[A-Za-z\u4e00-\u9fff]", content):
                # Bracketed numbers/symbols like "[1]" are left as normal text;
                # empty brackets and anything tag-like are dropped.
                if content.strip():
                    for char in opener + content + closer:
                        self._process_text_char(char)
            else:
                self._dropped_tag()
            return
        if _is_stage_direction(content):
            self._dropped_tag()
            return
        for char in opener + content + (closer if closed else ""):
            self._process_text_char(char)

    def _finish_unclosed_square(self, content: str) -> None:
        remainder = _strip_leading_tag_word(content)
        if remainder:
            for char in remainder:
                self._process_text_char(char)
        elif content.strip():
            self._dropped_tag()

    def _dropped_tag(self) -> None:
        if self._last_char:
            self._need_space = True

    def _queue_tag(self, tag: str) -> None:
        if tag not in self.policy.allowed:
            return
        if self._accepted >= self.max_tags:
            self._dropped_tag()
            return
        if tag in CONTROL_TAG_SET and any(item in CONTROL_TAG_SET for item in self._pending_tags):
            self._dropped_tag()
            return
        self._pending_tags.append(tag)
        self._accepted += 1

    def _emit_tag_token(self, tag: str) -> None:
        if self._last_char:
            self._out.append(" ")
            self._last_char = " "
        token = f"[{tag}]"
        self._out.append(token)
        self._last_char = "]"
        self._need_space = False

    def _flush_pending_before_text(self) -> None:
        for tag in self._pending_tags:
            self._emit_tag_token(tag)
        self._pending_tags.clear()
        self._need_space = bool(self._last_char)

    def _process_text_char(self, char: str) -> None:
        if char.isspace():
            if not self._pending_tags and self._last_char:
                self._need_space = True
            return
        if self._pending_tags:
            self._flush_pending_before_text()
        if self._need_space:
            self._need_space = False
            if char not in ",.;:!?%)]}":
                self._out.append(" ")
                self._last_char = " "
        self._out.append(char)
        self._last_char = char
        self._text_emitted = True


def sanitize_text(text: str, mode: str = "scene", *, max_tags: int | None = None) -> str:
    """Whole-string variant used for stored/replayed content and tests."""
    cleaner = TagStreamSanitizer(mode, max_tags=max_tags)
    result = cleaner.feed(text) + cleaner.flush()
    result = re.sub(r"[ \t]{2,}", " ", result)
    return result.strip()
