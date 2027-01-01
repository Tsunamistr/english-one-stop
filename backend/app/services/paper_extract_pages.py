"""Page rendering, input file reading and image helpers for paper extraction."""
from __future__ import annotations

import base64
import io
import subprocess
import tempfile
from pathlib import Path
from typing import Any

from PIL import Image
from pypdf import PdfReader

from ..api_errors import ApiError
from .paper_extract_models import ExtractionPage, FULL_IMAGE_MAX_SIDE, MAX_PAGES

try:  # pypdfium2 renders PDF pages for vision models.
    import pypdfium2 as pdfium
except Exception:  # pragma: no cover - import error is reported at request time
    pdfium = None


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
        raise ApiError("extraction_renderer_missing", "The PDF page renderer (pypdfium2) is missing, so PDFs cannot be recognised.", "缺少 PDF 页面渲染组件 pypdfium2，无法识别 PDF。")
    pages: list[ExtractionPage] = []
    for name, data in files:
        suffix = Path(name).suffix.lower()
        progress("preparing_page_file", {"name": name})
        if suffix == ".pdf":
            try:
                reader = PdfReader(io.BytesIO(data))
                document = pdfium.PdfDocument(data)
            except Exception as error:
                raise ApiError("extraction_pdf_unreadable", f"Could not read PDF {name}: {error}", f"无法读取 PDF：{name}（{error}）", params={"name": name}) from error
            if len(document) > MAX_PAGES - len(pages):
                raise ApiError("extraction_page_limit", f"At most {MAX_PAGES} pages can be recognised at once ({name} exceeds the limit).", f"一次最多识别 {MAX_PAGES} 页（{name} 超出页数限制）。", params={"max_pages": MAX_PAGES, "name": name})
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
                raise ApiError("extraction_image_unreadable", f"Could not read image {name}: {error}", f"无法读取图片：{name}（{error}）", params={"name": name}) from error
            if max(image.size) > FULL_IMAGE_MAX_SIDE:
                ratio = FULL_IMAGE_MAX_SIDE / max(image.size)
                image = image.resize((round(image.width * ratio), round(image.height * ratio)), Image.LANCZOS)
            if len(pages) >= MAX_PAGES:
                raise ApiError("extraction_page_limit", f"At most {MAX_PAGES} pages can be recognised at once.", f"一次最多识别 {MAX_PAGES} 页。", params={"max_pages": MAX_PAGES})
            pages.append(ExtractionPage(number=len(pages) + 1, source=name, image=image))
    if not pages:
        raise ApiError("extraction_no_pages", "The uploaded files contain no recognisable pages.", "上传文件中没有可识别的页面。")
    return pages


def _docx_text(data: bytes) -> str:
    """Read visible paragraph text from a .docx package."""
    import zipfile

    from lxml import etree

    ns = {"w": "http://schemas.openxmlformats.org/wordprocessingml/2006/main"}
    with zipfile.ZipFile(io.BytesIO(data)) as archive:
        root = etree.fromstring(archive.read("word/document.xml"))
    lines: list[str] = []
    for paragraph in root.xpath(".//w:p", namespaces=ns):
        parts: list[str] = []
        for node in paragraph.iter():
            if not isinstance(node.tag, str):
                continue
            tag = etree.QName(node).localname
            if tag == "t" and node.text:
                parts.append(node.text)
            elif tag == "tab":
                parts.append("\t")
            elif tag == "br":
                parts.append("\n")
        line = "".join(parts).strip()
        if line:
            lines.append(line)
    return "\n".join(lines)


def _office_document_text(data: bytes, suffix: str) -> str:
    if suffix == ".docx":
        return _docx_text(data)
    # Legacy .doc needs Word COM conversion; reuse the helper shipped with the app.
    import subprocess

    script = Path(__file__).with_name("convert_word.ps1")
    with tempfile.TemporaryDirectory() as directory:
        source = Path(directory) / "answer.doc"
        destination = Path(directory) / "answer.docx"
        source.write_bytes(data)
        subprocess.run(
            [
                "powershell.exe", "-NoProfile", "-ExecutionPolicy", "Bypass",
                "-File", str(script), "-Source", str(source), "-Destination", str(destination),
            ],
            check=True,
            capture_output=True,
            text=True,
            timeout=90,
        )
        return _docx_text(destination.read_bytes())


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
                text = _office_document_text(data, suffix)
            else:
                continue
        except Exception as error:
            raise ApiError("extraction_answer_unreadable", f"Could not read answer attachment {name}: {error}", f"无法读取答案附件：{name}（{error}）", params={"name": name}) from error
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
