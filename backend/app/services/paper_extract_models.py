"""Constants and page model shared by the paper extraction modules."""
from __future__ import annotations

from dataclasses import dataclass

from PIL import Image


MAX_PAGES = 30
MAX_FILES = 40
MAX_UPLOAD_BYTES = 80 * 1024 * 1024
MAX_ANSWER_BYTES = 20 * 1024 * 1024
JOB_TTL_SECONDS = 3600
PAGE_RENDER_SCALE = 2.2
FULL_IMAGE_MAX_SIDE = 2200
THUMB_WIDTH = 480
ALLOWED_INPUT_SUFFIXES = {".pdf", ".png", ".jpg", ".jpeg", ".webp", ".gif"}
ALLOWED_ANSWER_SUFFIXES = {".pdf", ".doc", ".docx", ".txt"}

_TYPE_LABELS = {
    "cloze": "完形填空", "reading": "阅读理解", "part_b": "阅读 Part B",
    "word_bank": "选词填空", "paragraph_matching": "长篇匹配", "listening": "听力",
    "translation": "翻译", "writing": "作文",
}


@dataclass
class ExtractionPage:
    number: int
    source: str
    image: Image.Image
    text: str = ""
    figure_candidate: Image.Image | None = None
    _full_url: str = ""
    _thumb_url: str = ""


class ExtractionCancelled(Exception):
    pass
