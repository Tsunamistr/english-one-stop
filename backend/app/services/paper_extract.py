"""AI extraction of whole exam papers into the unified paper-package format.

The extractor turns PDF/image exam pages into a manifest that shares the same
validation, preview and transactional import path as hand- or model-produced
packages. It never writes directly to the question bank.
"""
from __future__ import annotations

import base64
import io
import json
import re
import tempfile
import threading
import time
import uuid
from concurrent.futures import ThreadPoolExecutor
from dataclasses import dataclass
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

import httpx
from PIL import Image
from pypdf import PdfReader

from ..database import connect
from . import subjective
from .ai_client import chat_completion, parse_json_response

try:  # pypdfium2 renders PDF pages for vision models.
    import pypdfium2 as pdfium
except Exception:  # pragma: no cover - import error is reported at request time
    pdfium = None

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


_JOBS: dict[str, dict[str, Any]] = {}
_JOBS_LOCK = threading.Lock()
_EXECUTOR = ThreadPoolExecutor(max_workers=2, thread_name_prefix="paper-extract")


def _now() -> str:
    return datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")


def _public_job(job: dict[str, Any]) -> dict[str, Any]:
    payload = {key: value for key, value in job.items() if not key.startswith("_")}
    if job.get("status") == "processing" and job.get("started_monotonic"):
        payload["elapsed_seconds"] = round(time.monotonic() - float(job["started_monotonic"]), 1)
    return payload


def _snapshot(job_id: str) -> dict[str, Any] | None:
    with _JOBS_LOCK:
        job = _JOBS.get(job_id)
        return _public_job(job) if job else None


def _update_job(job_id: str, **changes: Any) -> None:
    with _JOBS_LOCK:
        job = _JOBS.get(job_id)
        if job is None:
            return
        job.update(changes)
        job["updated_at"] = _now()


def _prune_jobs() -> None:
    cutoff = time.time() - JOB_TTL_SECONDS
    with _JOBS_LOCK:
        expired = [
            job_id for job_id, job in _JOBS.items()
            if float(job.get("finished_epoch") or job.get("created_epoch") or 0) < cutoff
        ]
        for job_id in expired:
            _JOBS.pop(job_id, None)


def start_extraction(
    connection: Any,
    files: list[tuple[str, bytes]],
    answer_files: list[tuple[str, bytes]] | None = None,
    *,
    profile_id: int | None = None,
    model_id: str | None = None,
) -> dict[str, Any]:
    """Validate uploads, resolve the vision model and enqueue an extraction job."""
    if not files:
        raise ValueError("请选择需要识别的试卷 PDF 或页面图片")
    if len(files) > MAX_FILES:
        raise ValueError(f"一次最多上传 {MAX_FILES} 个文件")
    total = 0
    cleaned_files: list[tuple[str, bytes]] = []
    for filename, data in files:
        name = Path(filename or "upload").name
        suffix = Path(name).suffix.lower()
        if suffix not in ALLOWED_INPUT_SUFFIXES:
            raise ValueError(f"AI 识别仅支持 PDF、PNG、JPG、WEBP、GIF：{name}")
        if not data:
            raise ValueError(f"文件为空：{name}")
        total += len(data)
        if total > MAX_UPLOAD_BYTES:
            raise ValueError("上传文件总大小超过限制（80 MB）")
        cleaned_files.append((name, data))
    cleaned_answers: list[tuple[str, bytes]] = []
    answer_total = 0
    for filename, data in answer_files or []:
        if not data:
            continue
        name = Path(filename or "answer").name
        if Path(name).suffix.lower() not in ALLOWED_ANSWER_SUFFIXES:
            raise ValueError(f"答案附件仅支持 PDF、DOC、DOCX、TXT：{name}")
        answer_total += len(data)
        if answer_total > MAX_ANSWER_BYTES:
            raise ValueError("答案附件总大小超过限制（20 MB）")
        cleaned_answers.append((name, data))

    model = subjective.resolve_ai_model(connection, profile_id, model_id)
    _prune_jobs()
    job_id = uuid.uuid4().hex[:16]
    now = _now()
    with _JOBS_LOCK:
        _JOBS[job_id] = {
            "id": job_id,
            "status": "queued",
            "stage": "排队等待识别",
            "created_at": now,
            "updated_at": now,
            "created_epoch": time.time(),
            "started_monotonic": 0.0,
            "error": "",
            "warnings": [],
            "result": None,
            "files": [name for name, _ in cleaned_files],
            "answer_files": [name for name, _ in cleaned_answers],
            "profile_id": int(model["profile_id"]),
            "profile_name": str(model.get("profile_name") or ""),
            "model_id": str(model["model_id"]),
            "model_name": str(model.get("display_name") or model["model_id"]),
        }
    _EXECUTOR.submit(_run_job, job_id, cleaned_files, cleaned_answers)
    return _snapshot(job_id) or {}


def get_extraction(job_id: str) -> dict[str, Any] | None:
    _prune_jobs()
    return _snapshot(job_id)


def _friendly_error(error: Exception) -> str:
    if isinstance(error, httpx.TimeoutException) or "超时" in str(error):
        return "模型识图超时，请稍后重试，或减少页数/文件大小后再试"
    message = str(error).strip() or error.__class__.__name__
    return message[:600]


def _run_job(job_id: str, files: list[tuple[str, bytes]], answer_files: list[tuple[str, bytes]]) -> None:
    job = _snapshot(job_id)
    if not job:
        return
    _update_job(
        job_id, status="processing", stage="正在准备试卷页面", started_monotonic=time.monotonic()
    )
    connection = None
    try:
        connection = connect()
        pages = _build_pages(files, lambda stage: _update_job(job_id, stage=stage))
        answer_text = _extract_answer_text(answer_files)
        warnings: list[str] = []
        if not answer_text:
            warnings.append("未提供答案文件：客观题答案、翻译参考和作文参考由 AI 推断，请在预览中核对。")
        manifest = _extract_manifest(
            connection,
            pages,
            answer_text=answer_text,
            profile_id=int(job["profile_id"]),
            model_id=str(job["model_id"]),
            progress=lambda stage: _update_job(job_id, stage=stage),
            warnings=warnings,
        )
        result = {
            "manifest": manifest,
            "warnings": warnings,
            "recognition_notes": manifest.get("recognition_notes") or [],
            "pages": len(pages),
            "profile_id": job["profile_id"],
            "profile_name": job["profile_name"],
            "model_id": job["model_id"],
            "model_name": job["model_name"],
        }
        _update_job(
            job_id, status="ready", stage="识别完成", result=result, warnings=warnings,
            finished_epoch=time.time(), finished_at=_now(),
        )
    except Exception as error:  # noqa: BLE001 - job must persist a user-facing failure
        _update_job(
            job_id, status="failed", stage="识别失败", error=_friendly_error(error),
            finished_epoch=time.time(), finished_at=_now(),
        )
    finally:
        if connection is not None:
            try:
                connection.close()
            except Exception:
                pass


# ---- inputs -----------------------------------------------------------------

def _render_pdf_page(document: Any, index: int) -> Image.Image:
    bitmap = document[index].render(scale=PAGE_RENDER_SCALE)
    image = bitmap.to_pil().convert("RGB")
    if max(image.size) > FULL_IMAGE_MAX_SIDE:
        ratio = FULL_IMAGE_MAX_SIDE / max(image.size)
        image = image.resize((max(1, round(image.width * ratio)), max(1, round(image.height * ratio))), Image.LANCZOS)
    return image


def _figure_candidate(page: Any, rendered_size: tuple[int, int]) -> Image.Image | None:
    """Return the largest page-embedded image that looks like a figure, not a scan."""
    page_area = rendered_size[0] * rendered_size[1]
    candidates: list[tuple[int, Image.Image]] = []
    try:
        images = list(page.images)
    except Exception:
        return None
    for embedded in images:
        try:
            image = embedded.image.convert("RGB")
        except Exception:
            continue
        width, height = image.size
        if width < 360 or height < 180 or height == 0:
            continue
        ratio = (width * height) / page_area if page_area else 0
        if not (0.035 <= ratio <= 0.70) or width / height < 1.15:
            continue
        if max(image.size) > 1800:
            scale = 1800 / max(image.size)
            image = image.resize((round(width * scale), round(height * scale)), Image.LANCZOS)
        candidates.append((width * height, image))
    if not candidates:
        return None
    return max(candidates, key=lambda item: item[0])[1]


def _build_pages(files: list[tuple[str, bytes]], progress: Any) -> list[ExtractionPage]:
    if pdfium is None:
        raise ValueError("缺少 PDF 页面渲染组件 pypdfium2，无法识别 PDF")
    pages: list[ExtractionPage] = []
    for name, data in files:
        suffix = Path(name).suffix.lower()
        progress(f"正在准备页面：{name}")
        if suffix == ".pdf":
            try:
                reader = PdfReader(io.BytesIO(data))
                document = pdfium.PdfDocument(data)
            except Exception as error:
                raise ValueError(f"无法读取 PDF：{name}（{error}）") from error
            if len(document) > MAX_PAGES - len(pages):
                raise ValueError(f"一次最多识别 {MAX_PAGES} 页（{name} 超出页数限制）")
            for index in range(len(document)):
                text = ""
                try:
                    text = (reader.pages[index].extract_text() or "").strip()
                except Exception:
                    text = ""
                image = _render_pdf_page(document, index)
                candidate = None
                try:
                    candidate = _figure_candidate(reader.pages[index], image.size)
                except Exception:
                    candidate = None
                pages.append(ExtractionPage(
                    number=len(pages) + 1, source=name, image=image, text=text,
                    figure_candidate=candidate,
                ))
        else:
            try:
                image = Image.open(io.BytesIO(data))
                image.seek(0)
                image = image.convert("RGB")
            except Exception as error:
                raise ValueError(f"无法读取图片：{name}（{error}）") from error
            if max(image.size) > FULL_IMAGE_MAX_SIDE:
                ratio = FULL_IMAGE_MAX_SIDE / max(image.size)
                image = image.resize((round(image.width * ratio), round(image.height * ratio)), Image.LANCZOS)
            if len(pages) >= MAX_PAGES:
                raise ValueError(f"一次最多识别 {MAX_PAGES} 页")
            pages.append(ExtractionPage(number=len(pages) + 1, source=name, image=image))
    if not pages:
        raise ValueError("上传文件中没有可识别的页面")
    return pages


def _extract_answer_text(answer_files: list[tuple[str, bytes]]) -> str:
    if not answer_files:
        return ""
    texts: list[str] = []
    for name, data in answer_files:
        suffix = Path(name).suffix.lower()
        try:
            if suffix == ".pdf":
                reader = PdfReader(io.BytesIO(data))
                text = "\n".join(page.extract_text() or "" for page in reader.pages)
            elif suffix == ".txt":
                try:
                    text = data.decode("utf-8")
                except UnicodeDecodeError:
                    text = data.decode("gb18030", errors="replace")
            elif suffix in {".doc", ".docx"}:
                from .import_assist import extract_attachment_text

                with tempfile.NamedTemporaryFile(suffix=suffix, delete=False) as handle:
                    handle.write(data)
                    temp_path = Path(handle.name)
                try:
                    text = extract_attachment_text(temp_path)
                finally:
                    temp_path.unlink(missing_ok=True)
            else:
                continue
        except Exception as error:
            raise ValueError(f"无法读取答案附件：{name}（{error}）") from error
        if text.strip():
            texts.append(f"===== 答案文件：{name} =====\n{text.strip()}")
    return "\n\n".join(texts)[:30000]


# ---- model helpers ----------------------------------------------------------

def _jpeg_data_url(image: Image.Image, *, max_width: int | None = None, quality: int = 86) -> str:
    target = image
    if max_width and target.width > max_width:
        ratio = max_width / target.width
        target = target.resize((max_width, max(1, round(target.height * ratio))), Image.LANCZOS)
    buffer = io.BytesIO()
    target.save(buffer, format="JPEG", quality=quality, optimize=True)
    return "data:image/jpeg;base64," + base64.b64encode(buffer.getvalue()).decode("ascii")


def _page_full_url(page: ExtractionPage) -> str:
    if not page._full_url:
        page._full_url = _jpeg_data_url(page.image, quality=86)
    return page._full_url


def _page_thumb_url(page: ExtractionPage) -> str:
    if not page._thumb_url:
        page._thumb_url = _jpeg_data_url(page.image, max_width=THUMB_WIDTH, quality=72)
    return page._thumb_url


def _call_json(
    connection: Any,
    messages: list[dict[str, Any]],
    *,
    profile_id: int,
    model_id: str,
) -> Any:
    content = chat_completion(
        connection,
        messages,
        response_format={"type": "json_object"},
        profile_id=profile_id,
        model=model_id,
    )
    return parse_json_response(content)


def _page_text_block(pages: list[ExtractionPage], *, limit: int = 4000) -> str:
    parts: list[str] = []
    for page in pages:
        text = page.text.strip()
        if text:
            parts.append(f"【第 {page.number} 页文字层】\n{text[:limit]}")
        else:
            parts.append(f"【第 {page.number} 页文字层为空，请从页面图片识别】")
    return "\n\n".join(parts)


_OUTLINE_SYSTEM = (
    "你是严谨的考研英语试卷版面分析助手。你只输出一个 JSON 对象，不要输出 Markdown 代码块或额外解释。"
)


def _outline_text(pages: list[ExtractionPage], source_names: list[str], names: list[str]) -> str:
    subject_rule = (
        "subject 使用「英语一」或「英语二」等简洁名称；title 使用如「2026年考研英语一真题」的格式；"
        "年份优先从文件名与卷面标题判断。"
    )
    return f"""请分析整套试卷的页面，列出所有 section 的顺序、题型、标题和所在页码，并提取试卷元信息。

上传文件：{', '.join(names)}（共 {len(pages)} 页）
{subject_rule}

输出 JSON 结构：
{{
  "paper": {{"year": 2026, "subject": "英语一", "title": "2026年考研英语一真题"}},
  "sections": [
    {{"kind": "objective", "type": "cloze", "subtype": "", "title": "完形填空", "pages": [1, 2]}},
    {{"kind": "objective", "type": "reading", "subtype": "reading_a", "title": "阅读 Text 1", "pages": [3, 4]}},
    {{"kind": "objective", "type": "part_b", "subtype": "paragraph_reordering", "title": "阅读 Part B", "pages": [8, 9]}},
    {{"kind": "subjective", "type": "translation", "subtype": "", "title": "翻译", "pages": [10]}},
    {{"kind": "subjective", "type": "writing", "subtype": "part_a", "title": "小作文", "pages": [10, 11]}},
    {{"kind": "subjective", "type": "writing", "subtype": "part_b", "title": "大作文", "pages": [12]}}
  ],
  "recognition_notes": ["..."],
  "answers_in_source": false
}}

规则：
- 按试卷原始版面顺序输出 sections，覆盖整卷的客观题和主观题；
- type 只能是 cloze / reading / part_b / word_bank / paragraph_matching / listening / translation / writing；
- 阅读每篇文章单独一个 reading section（subtype=reading_a）；完形整篇一个 cloze；作文分小作文（part_a，subtype 可为空或 part_a）与大作文（part_b）；
- pages 是展开后的全局页码（从 1 开始）；section 可以跨多页，相邻 section 可以共享同一页；
- 不要遗漏试卷中的任何题目或主观题；如果某页只是答题卡、封面或空白页，可不在 sections 中引用它；
- answers_in_source 表示试卷页面上是否有可见答案；通常在试卷正文中为 false；
- recognition_notes 只在存在无法确定之处时填写，没有就返回空数组。

{_page_text_block(pages)}
"""


def _plan_outline(
    connection: Any,
    pages: list[ExtractionPage],
    names: list[str],
    *,
    profile_id: int,
    model_id: str,
) -> dict[str, Any]:
    header = _outline_text(pages, [], names)
    content: list[dict[str, Any]] = [{"type": "text", "text": header}]
    for page in pages:
        content.append({"type": "text", "text": f"【第 {page.number} 页 · {page.source}】"})
        content.append({"type": "image_url", "image_url": {"url": _page_thumb_url(page)}})
    content.append({"type": "text", "text": "请只输出上面要求的 JSON 对象。"})
    messages = [
        {"role": "system", "content": _OUTLINE_SYSTEM},
        {"role": "user", "content": content},
    ]
    raw = _call_json(connection, messages, profile_id=profile_id, model_id=model_id)
    return _validate_plan(raw, pages, names)


def _validate_plan(raw: Any, pages: list[ExtractionPage], names: list[str]) -> dict[str, Any]:
    from .paper_packages import OBJECTIVE_TYPES, SUBJECTIVE_KINDS, _kind_from_raw, _normalize_type

    if not isinstance(raw, dict):
        raise ValueError("版面分析结果不是 JSON 对象")
    sections_raw = raw.get("sections")
    if not isinstance(sections_raw, list) or not sections_raw:
        raise ValueError("版面分析没有识别出任何 section")
    if len(sections_raw) > 24:
        raise ValueError("版面分析输出的 section 数量异常")
    page_count = len(pages)
    sections: list[dict[str, Any]] = []
    for index, item in enumerate(sections_raw):
        if not isinstance(item, dict):
            raise ValueError(f"版面分析第 {index + 1} 个 section 格式无效")
        try:
            kind = _kind_from_raw(item)
        except ValueError:
            # Handle common outline shapes where type is enough or kind says "subjective".
            type_guess = _normalize_type(item.get("type"))
            if type_guess in SUBJECTIVE_KINDS:
                kind = "subjective"
            elif type_guess in OBJECTIVE_TYPES:
                kind = "objective"
            else:
                raise ValueError(f"第 {index + 1} 个 section 的题型无法判断")
        type_value = _normalize_type(item.get("type"))
        if kind == "objective" and type_value not in OBJECTIVE_TYPES:
            raise ValueError(f"第 {index + 1} 个 section 不支持的客观题类型：{item.get('type')}")
        if kind == "subjective" and type_value not in SUBJECTIVE_KINDS:
            raise ValueError(f"第 {index + 1} 个 section 不支持的主观题类型：{item.get('type')}")
        raw_pages = item.get("pages")
        if not isinstance(raw_pages, list) or not raw_pages:
            raise ValueError(f"第 {index + 1} 个 section 缺少 pages")
        page_numbers: list[int] = []
        for value in raw_pages:
            try:
                number = int(value)
            except (TypeError, ValueError):
                continue
            if 1 <= number <= page_count and number not in page_numbers:
                page_numbers.append(number)
        if not page_numbers:
            raise ValueError(f"第 {index + 1} 个 section 的页码范围无效")
        subtype = str(item.get("subtype") or "").strip().lower().replace(" ", "_")[:40]
        if kind == "objective" and type_value == "cloze":
            subtype = subtype or ""
        title = str(item.get("title") or "").strip()[:200] or _TYPE_LABELS.get(type_value, type_value)
        sections.append({
            "kind": kind,
            "type": type_value,
            "subtype": subtype,
            "title": title,
            "pages": page_numbers,
        })
    # Ensure page ordering is sensible even if the model emits interleaved pages.
    for section in sections:
        section["pages"].sort()

    paper_raw = raw.get("paper") if isinstance(raw.get("paper"), dict) else {}
    year_raw = paper_raw.get("year")
    try:
        year = int(year_raw)
    except (TypeError, ValueError):
        year = None
    if year is None or not (1990 <= year <= 2100):
        match = re.search(r"(19|20|21)\d{2}", " ".join(names))
        year = int(match.group(0)) if match else datetime.now().year
    subject = str(paper_raw.get("subject") or "").strip()[:60] or "英语一"
    if "英语二" in subject or "英语（二）" in subject:
        subject = "英语二"
    elif "英语一" in subject or "英语（一）" in subject:
        subject = "英语一"
    title = str(paper_raw.get("title") or "").strip()[:200]
    if not title:
        stem = Path(names[0]).stem if names else ""
        title = stem or f"{year}年考研{subject}真题"
    notes = raw.get("recognition_notes")
    if isinstance(notes, str):
        notes = [notes]
    if not isinstance(notes, list):
        notes = []
    notes = [str(item).strip()[:500] for item in notes if str(item).strip()][:12]
    return {
        "paper": {"year": year, "subject": subject, "title": title},
        "sections": sections,
        "notes": notes,
        "answers_in_source": bool(raw.get("answers_in_source")),
    }


def _section_schema_instructions(section: dict[str, Any], paper: dict[str, Any], *, has_answer: bool) -> str:
    type_value = section["type"]
    subtype = section.get("subtype") or ""
    title = section["title"]
    if type_value == "cloze":
        schema = """
{
  "kind": "objective", "type": "cloze", "subtype": "", "title": "完形填空",
  "directions": "Directions 原文（照录，不要翻译）",
  "passage": "完整文章原文；每个空改写成 {{blank:题号}}，例如 {{blank:1}}；段落之间保留换行",
  "questions": [
    {"number": 1, "stem": "", "options": [{"key": "A", "content": "..."}, {"key": "B", "content": "..."}, {"key": "C", "content": "..."}, {"key": "D", "content": "..."}], "answer": "A", "score": 0.5}
  ]
}
要求：passage 的每个空都必须对应一个 {{blank:题号}}，题号与原卷一致；questions 必须包含本 section 的全部题目，不得遗漏；选项只写文本内容，不要带 A./B. 前缀。
"""
    elif type_value == "reading":
        schema = """
{
  "kind": "objective", "type": "reading", "subtype": "reading_a", "title": "阅读 Text 1",
  "directions": "",
  "passage": "完整文章原文，段落之间空一行",
  "questions": [
    {"number": 21, "stem": "题干原文", "options": [{"key": "A", "content": "..."}, {"key": "B", "content": "..."}, {"key": "C", "content": "..."}, {"key": "D", "content": "..."}], "answer": "C", "score": 2}
  ]
}
要求：照录完整文章，不要总结、不要改动；questions 必须包含本 section 的全部题目，题号与原卷一致；每题恰好 A-D 四个选项。
"""
    elif type_value == "part_b" and subtype == "paragraph_reordering":
        schema = """
{
  "kind": "objective", "type": "part_b", "subtype": "paragraph_reordering", "title": "阅读 Part B",
  "directions": "Directions 原文",
  "options": [
    {"key": "A", "content": "候选段落 A 的完整原文"},
    {"key": "B", "content": "候选段落 B 的完整原文"}
  ],
  "shared_data": {
    "fixed_slots": [
      {"type": "fixed", "label": "F"}, {"type": "question", "number": 41},
      {"type": "question", "number": 42}, {"type": "fixed", "label": "H"},
      {"type": "question", "number": 43}, {"type": "fixed", "label": "C"},
      {"type": "question", "number": 44}, {"type": "question", "number": 45}
    ]
  },
  "questions": [
    {"number": 41, "stem": "", "answer": "B", "score": 2}
  ]
}
要求：options 必须包含全部候选段落（包括原卷已固定的段落），按字母顺序排列，content 为完整段落；fixed_slots 按原卷固定链的空位顺序输出（fixed 为原卷已给段落字母，question 为需要作答的空位题号）；每个题号恰好出现一次；questions 包含本 section 的全部空位题，answer 为正确段落字母。
"""
    elif type_value in {"part_b", "word_bank", "paragraph_matching", "listening"}:
        schema = f"""
{{
  "kind": "objective", "type": "{type_value}", "subtype": "{subtype}", "title": "{title}",
  "directions": "Directions 原文",
  "passage": "如有文章或候选材料则照录，没有留空",
  "options": [{{"key": "A", "content": "共享候选/词库/段落内容"}}],
  "questions": [
    {{"number": 41, "stem": "题干原文（如有）", "answer": "A", "score": 2}}
  ]
}}
要求：共享候选项放在 section 级 options（key 为 A/B/C…，content 为完整内容），questions 全部列出，answer 必须是候选 key 之一；如题目是每题自带选项，则把本题选项放进该题的 options 数组。
"""
    elif type_value == "translation":
        schema = f"""
{{
  "kind": "subjective", "type": "translation", "subtype": "", "title": "翻译",
  "prompt": "翻译题完整原文（保留题号与画线句标记，如 (46)，并保持全文可读）",
  "requirements": "题目作答要求与分值（中文简述）",
  "max_score": 10,
  "reference_answer": "参考译文（如提供了答案文件，优先按答案文件）",
  "rubric": "按画线句采分的评分标准说明（中文）"
}}
要求：prompt 必须照录全文，不能只留画线句；reference_answer 与 rubric 若没有答案文件可按考研英语常规给出参考内容，并在 notes 中注明是参考。
"""
    elif type_value == "writing":
        schema = f"""
{{
  "kind": "subjective", "type": "writing", "subtype": "{subtype or 'part_b'}", "title": "{title}",
  "prompt": "Directions 原文（英文照录）",
  "requirements": "作答要求中文简述与分值",
  "max_score": {10 if subtype == "part_a" else 20},
  "min_words": {80 if subtype == "part_a" else 160},
  "max_words": {120 if subtype == "part_a" else 200},
  "reference_answer": "参考范文（如提供了答案文件，优先按答案文件）",
  "rubric": "评分标准说明（中文）",
  "image_note": "若题目含图表/图画，用中文描述画面、标题、所有图表数字与标签；纯文字书信/通知类作文留空字符串",
  "image_crop": {{"page": 12, "bbox": [0.08, 0.08, 0.92, 0.62]}}
}}
要求：英语一写作通常分 part_a 小作文（书信/通知，约 100 词，10 分）和 part_b 大作文（图画/图表作文，约 160-200 词，20 分），按本 section 实际题目判断 subtype；纯文字作文不要输出 image_crop；以图画/图表命题的作文必须输出 image_crop：page 为该图所在的全局页码（从 1 开始），bbox 为 [x0,y0,x1,y1] 归一化坐标（0~1，相对于整页左上角），框住整个图表/图画（包含标题和所有标签），框稍大一些以免裁掉内容；image_note 同时写出图表标题和所有可视数据。
"""
    else:  # pragma: no cover - guarded by _validate_plan
        raise ValueError(f"不支持的 section 类型：{type_value}")

    answer_rule = (
        "已提供答案文件：客观题 answer、翻译参考译文和作文参考范文必须优先以答案文件为准；"
        "如果答案文件与试卷不一致，在 notes 中说明，并以答案文件为准。"
        if has_answer else
        "未提供答案文件：客观题 answer 请根据你的知识给出最可能正确的单个字母；"
        "reference_answer 与 rubric 给出参考内容；在 notes 中注明「答案/参考由 AI 推断，需人工核对」。"
    )
    return f"""你在提取整卷格式包中的第 {section.get('_index', 0) + 1}/{section.get('_total', 1)} 个 section。
试卷：{paper.get('year')} 年 · {paper.get('subject')} · {paper.get('title')}
当前 section：{title}（kind={section['kind']}，type={type_value}，subtype={subtype or '无'}），所在页码：{section.get('pages')}
只提取当前 section 的内容；同一页上可能还有其它 section 的题目或说明，请忽略不属于本 section 的内容，不要重复上一节内容。

{answer_rule}

请严格输出下面结构的 JSON（不要 markdown 围栏、不要额外解释）：
{schema}
notes 可为空数组；除 notes 外不要添加解释性字段。"""


def _section_messages(
    connection: Any,
    section: dict[str, Any],
    paper: dict[str, Any],
    pages_by_number: dict[int, ExtractionPage],
    answer_text: str,
) -> list[dict[str, Any]]:
    has_answer = bool(answer_text.strip())
    instruction = _section_schema_instructions(section, paper, has_answer=has_answer)
    header = instruction
    if has_answer:
        header += f"\n\n{answer_text}\n"
    content: list[dict[str, Any]] = [{"type": "text", "text": header}]
    content.append({"type": "text", "text": _page_text_block(
        [pages_by_number[number] for number in section["pages"] if number in pages_by_number]
    )})
    for number in section["pages"]:
        page = pages_by_number.get(number)
        if page is None:
            continue
        content.append({"type": "text", "text": f"【第 {page.number} 页 · {page.source}】"})
        content.append({"type": "image_url", "image_url": {"url": _page_full_url(page)}})
    content.append({"type": "text", "text": "请只输出当前 section 的 JSON 对象。"})
    return [
        {"role": "system", "content": "你是严谨的考研英语试卷数字化助手。只输出一个 JSON 对象，原文照录，不编造缺失内容。"},
        {"role": "user", "content": content},
    ]


def _numerical_bbox(crop: dict[str, Any], page: ExtractionPage) -> tuple[float, float, float, float] | None:
    raw = crop.get("bbox") or crop.get("box")
    if not isinstance(raw, list) or len(raw) != 4:
        return None
    try:
        values = [float(item) for item in raw]
    except (TypeError, ValueError):
        return None
    if max(values) > 1.5:
        # Be forgiving when a model returns pixel coordinates.
        width, height = page.image.size
        if values[2] > width * 1.5 or values[3] > height * 1.5:
            return None
        values = [values[0] / width, values[1] / height, values[2] / width, values[3] / height]
    x0, y0, x1, y1 = values
    x0, x1 = sorted((max(0.0, min(1.0, x0)), max(0.0, min(1.0, x1))))
    y0, y1 = sorted((max(0.0, min(1.0, y0)), max(0.0, min(1.0, y1))))
    if x1 - x0 < 0.04 or y1 - y0 < 0.03:
        return None
    return x0, y0, x1, y1


def _image_to_png_data_url(image: Image.Image) -> str:
    buffer = io.BytesIO()
    image.save(buffer, format="PNG", optimize=True)
    return "data:image/png;base64," + base64.b64encode(buffer.getvalue()).decode("ascii")


def _attach_writing_image(
    section: dict[str, Any],
    raw_section: dict[str, Any],
    plan: dict[str, Any],
    pages_by_number: dict[int, ExtractionPage],
) -> str:
    """Attach the writing figure either from an embedded PDF image or a vision crop."""
    if section.get("type") != "writing":
        return ""
    raw_title = str(section.get("title") or "作文")
    subtype = str(section.get("subtype") or plan.get("subtype") or "")
    crop = raw_section.get("image_crop") if isinstance(raw_section.get("image_crop"), dict) else None
    note = ""
    page_number: int | None = None
    if crop is not None:
        try:
            page_number = int(crop.get("page"))
        except (TypeError, ValueError):
            page_number = None
    if page_number is None or page_number not in pages_by_number:
        page_number = plan["pages"][-1] if plan.get("pages") else None

    # Prefer an exact embedded figure from the PDF when the writing page has one.
    search_numbers = [page_number] if page_number else []
    search_numbers += [number for number in plan.get("pages", []) if number != page_number]
    for number in search_numbers:
        page = pages_by_number.get(number)
        if page and page.figure_candidate is not None:
            section["image_data_url"] = _image_to_png_data_url(page.figure_candidate)
            note = f"{raw_title}：配图直接取自 PDF 内嵌图片（第 {page.number} 页）"
            return note

    if crop is not None and page_number in pages_by_number:
        page = pages_by_number[int(page_number)]
        bbox = _numerical_bbox(crop, page)
        if bbox is not None:
            x0, y0, x1, y1 = bbox
            pad_x, pad_y = 0.012, 0.012
            x0, y0 = max(0.0, x0 - pad_x), max(0.0, y0 - pad_y)
            x1, y1 = min(1.0, x1 + pad_x), min(1.0, y1 + pad_y)
            width, height = page.image.size
            box = (round(x0 * width), round(y0 * height), round(x1 * width), round(y1 * height))
            if box[2] - box[0] >= 80 and box[3] - box[1] >= 60:
                cropped = page.image.crop(box)
                section["image_data_url"] = _image_to_png_data_url(cropped)
                note = f"{raw_title}：配图由 AI 定位并从第 {page.number} 页裁切，请检查边缘"
                return note
    if subtype == "part_b":
        note = f"{raw_title}：未识别到作文配图，请检查或到「主观题」管理页补图"
    return note


def _prepare_section(
    raw: Any,
    plan: dict[str, Any],
    paper: dict[str, Any],
    pages_by_number: dict[int, ExtractionPage],
    *,
    index: int,
) -> tuple[dict[str, Any], list[str], dict[str, Any]]:
    from .paper_packages import DEFAULT_TITLES, _normalize_objective

    if not isinstance(raw, dict):
        raise ValueError("返回内容不是 JSON 对象")
    if isinstance(raw.get("section"), dict):
        raw = raw["section"]
    notes_raw = raw.get("notes") or raw.get("recognition_notes") or []
    if isinstance(notes_raw, str):
        notes_raw = [notes_raw]
    notes = [str(note).strip()[:500] for note in notes_raw if str(note).strip()][:8] if isinstance(notes_raw, list) else []
    inferred = bool(raw.get("ai_inferred_answers") or raw.get("inferred_answers"))

    if plan["kind"] == "objective":
        data = dict(raw)
        data["title"] = plan["title"]
        data["type"] = plan["type"]
        if plan.get("subtype"):
            data["subtype"] = plan["subtype"]
        normalized = _normalize_objective(data, index)
        shared_allowed = normalized["unit_type"] in {"part_b", "word_bank", "paragraph_matching", "listening"}
        section: dict[str, Any] = {
            "kind": "objective",
            "type": normalized["unit_type"],
            "subtype": normalized["subtype"] or plan.get("subtype") or "",
            "title": plan["title"] or normalized["title"],
            "sequence": None,
            "directions": str(normalized["shared_data"].get("directions") or ""),
            "passage": normalized["passage"],
            "shared_data": normalized["shared_data"],
            "questions": [],
        }
        if shared_allowed:
            has_section_shared = bool(
                data.get("options") or data.get("shared_options") or data.get("candidates")
            )
            shared_options = normalized["questions"][0]["options"] if (has_section_shared and normalized["questions"]) else []
            if shared_options:
                section["options"] = [{"key": item["key"], "content": item["content"]} for item in shared_options]
            for question_index, question in enumerate(normalized["questions"]):
                item = {
                    "number": question["number"], "stem": question["stem"],
                    "answer": question["answer"], "score": question["score"],
                }
                if question["options"] and (not has_section_shared or question_index > 0):
                    item["options"] = [
                        {"key": option["key"], "content": option["content"]}
                        for option in question["options"]
                    ]
                section["questions"].append(item)
        else:
            for question in normalized["questions"]:
                section["questions"].append({
                    "number": question["number"], "stem": question["stem"],
                    "answer": question["answer"], "score": question["score"],
                    "options": [{"key": item["key"], "content": item["content"]} for item in question["options"]],
                })
        extra = {"inferred": inferred}
        return section, notes, extra

    # Subjective sections
    plan_type = plan["type"]
    data = dict(raw)
    data["type"] = plan_type
    data["title"] = plan["title"] or str(data.get("title") or _TYPE_LABELS.get(plan_type, plan_type))
    if plan.get("subtype"):
        data["subtype"] = plan["subtype"]
    clean = subjective._normalize_package_section(data)
    section = {
        "kind": "subjective",
        "type": plan_type,
        "subtype": plan.get("subtype") or "",
        "title": clean["title"],
        "sequence": None,
        "prompt": clean["prompt"],
        "requirements": clean["requirements"],
        "reference_answer": clean["reference_answer"],
        "rubric": clean["rubric"],
        "max_score": clean["max_score"],
        "min_words": clean["min_words"],
        "max_words": clean["max_words"],
        "external_id": clean.get("external_id") or "",
        "image_note": clean.get("image_note") or "",
    }
    if plan_type == "writing":
        image_note = _attach_writing_image(section, raw, plan, pages_by_number)
        if image_note:
            notes.append(image_note)
    extra = {"inferred": inferred}
    return section, notes, extra


def _extract_section(
    connection: Any,
    plan: dict[str, Any],
    paper: dict[str, Any],
    pages_by_number: dict[int, ExtractionPage],
    answer_text: str,
    *,
    profile_id: int,
    model_id: str,
) -> tuple[dict[str, Any], list[str], dict[str, Any]]:
    messages = _section_messages(connection, plan, paper, pages_by_number, answer_text)
    last_error = ""
    for attempt in range(2):
        content = chat_completion(
            connection,
            messages,
            response_format={"type": "json_object"},
            profile_id=profile_id,
            model=model_id,
        )
        try:
            raw = parse_json_response(content)
            return _prepare_section(raw, plan, paper, pages_by_number, index=int(plan.get("_index", 0)))
        except Exception as error:  # validation or JSON errors -> one retry with the error text
            last_error = str(error).strip()[:400]
            if attempt == 0:
                messages = messages + [{
                    "role": "user",
                    "content": (
                        f"上一次输出无法通过格式校验：{last_error}。"
                        "请重新输出当前 section 的完整 JSON，严格符合上面的结构和要求，只输出 JSON。"
                    ),
                }]
    raise ValueError(f"「{plan['title']}」识别结果无法通过格式校验：{last_error}")


def _extract_manifest(
    connection: Any,
    pages: list[ExtractionPage],
    *,
    answer_text: str,
    profile_id: int,
    model_id: str,
    progress: Any,
    warnings: list[str],
) -> dict[str, Any]:
    progress(f"正在分析试卷结构（{len(pages)} 页）")
    names = list(dict.fromkeys(page.source for page in pages))
    plan = _plan_outline(connection, pages, names, profile_id=profile_id, model_id=model_id)
    paper = plan["paper"]
    sections_plan: list[dict[str, Any]] = plan["sections"]
    pages_by_number = {page.number: page for page in pages}
    all_notes: list[str] = list(plan.get("notes") or [])
    manifest_sections: list[dict[str, Any]] = []
    objective_seq = 0
    subjective_seq = 0
    any_inferred = False
    for index, section_plan in enumerate(sections_plan):
        section_plan["_index"] = index
        section_plan["_total"] = len(sections_plan)
        progress(f"AI 正在识别 {index + 1}/{len(sections_plan)}：{section_plan['title']}")
        section, notes, extra = _extract_section(
            connection, section_plan, paper, pages_by_number, answer_text,
            profile_id=profile_id, model_id=model_id,
        )
        if section["kind"] == "objective":
            objective_seq += 1
            section["sequence"] = objective_seq
        else:
            subjective_seq += 1
            section["sequence"] = subjective_seq
        if section.get("type") == "writing" and section.get("image_data_url"):
            # Image data URL is consumed by the preview/import layer; image is not
            # also referenced by zip path in an AI extraction result.
            section.pop("image", None)
        for note in notes:
            all_notes.append(f"{section_plan['title']}：{note}" if note and not note.startswith(section_plan["title"]) else str(note))
        if extra.get("inferred"):
            any_inferred = True
        manifest_sections.append(section)
    if any_inferred:
        warnings.append("部分客观题答案被标记为 AI 推断，请在预览中核对。")
    world_notes = [note for note in dict.fromkeys(all_notes) if note]
    # "答案/参考由 AI 推断" is already summarized once in the job warnings;
    # keep the preview focused on additional reliability notes.
    generic_note = re.compile(r"(答案|参考).*(AI|推断|核对)")
    important_notes = [note for note in world_notes if not generic_note.search(note)]
    warnings.extend(important_notes[:8])
    return {
        "schema_version": 1,
        "paper": paper,
        "sections": manifest_sections,
        "recognition_notes": world_notes[:20],
    }
