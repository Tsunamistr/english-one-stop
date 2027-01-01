from __future__ import annotations

import unittest

from PIL import Image

from backend.app.services.paper_extract import (
    ExtractionPage,
    _prepare_section,
    _validate_plan,
)


class PaperExtractHelperTests(unittest.TestCase):
    def test_plan_normalizes_year_subject_pages_and_title(self) -> None:
        raw = {
            "paper": {"year": "2026", "subject": "考研英语（一）", "title": "2026年考研英语一真题"},
            "sections": [
                {"kind": "objective", "type": "cloze", "title": "完形填空", "pages": [2, 1, 2]},
                {"kind": "objective", "type": "reading", "subtype": "reading_a", "title": "阅读 Text 1", "pages": [3]},
                {"kind": "subjective", "type": "translation", "title": "翻译", "pages": [9]},
                {"kind": "subjective", "type": "writing", "subtype": "part_b", "title": "大作文", "pages": [10]},
            ],
            "recognition_notes": "note",
        }
        plan = _validate_plan(raw, list(range(1, 11)), ["2026考研英语一.pdf"])
        self.assertEqual(plan["paper"], {"year": 2026, "subject": "英语一", "title": "2026年考研英语一真题"})
        self.assertEqual(plan["sections"][0]["pages"], [1, 2])
        self.assertEqual(plan["sections"][3]["subtype"], "part_b")
        self.assertEqual(plan["notes"], ["note"])

    def test_plan_rejects_unknown_type_and_missing_pages(self) -> None:
        with self.assertRaises(ValueError):
            _validate_plan({"paper": {}, "sections": [{"kind": "objective", "type": "mystery", "pages": [1]}]}, [1], ["x.pdf"])
        with self.assertRaises(ValueError):
            _validate_plan({"paper": {}, "sections": [{"kind": "objective", "type": "cloze", "pages": [9]}]}, [1], ["x.pdf"])

    def test_prepare_cloze_and_part_b_sections(self) -> None:
        paper = {"year": 2026, "subject": "英语一", "title": "测试卷"}
        options = [
            {"key": "A", "content": "Still"}, {"key": "B", "content": "Therefore"},
            {"key": "C", "content": "Afterward"}, {"key": "D", "content": "Instead"},
        ]
        cloze_raw = {
            "kind": "objective", "type": "cloze", "title": "完形填空",
            "directions": "Choose the best word.", "passage": "AI is useful. {{blank:1}} it has risks.",
            "questions": [{"number": 1, "stem": "", "options": options, "answer": "B", "score": 0.5}],
        }
        cloze, notes, extra = _prepare_section(
            cloze_raw,
            {"kind": "objective", "type": "cloze", "subtype": "", "title": "完形填空", "pages": [1]},
            paper, {}, index=0,
        )
        self.assertEqual(cloze["type"], "cloze")
        self.assertEqual(cloze["questions"][0]["answer"], "B")
        self.assertEqual(len(cloze["questions"][0]["options"]), 4)
        self.assertEqual(notes, [])
        self.assertFalse(extra["inferred"])

        fixed = [
            {"type": "fixed", "label": "F"}, {"type": "question", "number": 41},
            {"type": "question", "number": 42}, {"type": "fixed", "label": "H"},
        ]
        part_b_raw = {
            "kind": "objective", "type": "part_b", "subtype": "paragraph_reordering",
            "title": "阅读 Part B", "directions": "Reorder the paragraphs.",
            "options": [{"key": "A", "content": "Paragraph A"}, {"key": "B", "content": "Paragraph B"}],
            "shared_data": {"fixed_slots": fixed},
            "questions": [{"number": 41, "answer": "A", "score": 2}, {"number": 42, "answer": "B", "score": 2}],
        }
        part_b, _, _ = _prepare_section(
            part_b_raw,
            {"kind": "objective", "type": "part_b", "subtype": "paragraph_reordering", "title": "阅读 Part B", "pages": [5]},
            paper, {}, index=1,
        )
        self.assertEqual(part_b["options"], [{"key": "A", "content": "Paragraph A"}, {"key": "B", "content": "Paragraph B"}])
        self.assertEqual(part_b["shared_data"]["fixed_slots"], fixed)
        self.assertNotIn("options", part_b["questions"][1])

    def test_prepare_part_b_keeps_per_question_options_when_present(self) -> None:
        raw = {
            "kind": "objective", "type": "part_b", "subtype": "true_false",
            "title": "阅读 Part B", "directions": "Decide true or false.",
            "questions": [
                {"number": 41, "stem": "Statement 1", "options": [{"key": "A", "content": "True"}, {"key": "B", "content": "False"}], "answer": "A", "score": 2},
                {"number": 42, "stem": "Statement 2", "options": [{"key": "A", "content": "True"}, {"key": "B", "content": "False"}], "answer": "B", "score": 2},
            ],
        }
        section, _, _ = _prepare_section(
            raw,
            {"kind": "objective", "type": "part_b", "subtype": "true_false", "title": "阅读 Part B", "pages": [5]},
            {"year": 2026, "subject": "英语一", "title": "测试卷"}, {}, index=1,
        )
        self.assertEqual(section["questions"][0]["options"][1]["content"], "False")
        self.assertEqual(section["questions"][1]["options"][0]["content"], "True")

    def test_prepare_writing_section_uses_embedded_figure(self) -> None:
        page = ExtractionPage(
            number=1, source="paper.pdf", image=Image.new("RGB", (800, 1000), "white"),
            figure_candidate=Image.new("RGB", (600, 300), "orange"),
        )
        raw = {
            "kind": "subjective", "type": "writing", "subtype": "part_b", "title": "大作文",
            "prompt": "Write an essay based on the chart.", "requirements": "160-200 words.",
            "max_score": 20, "min_words": 160, "max_words": 200,
            "reference_answer": "Sample essay.", "rubric": "Band scoring.",
            "image_note": "A chart about robots.",
            "image_crop": {"page": 1, "bbox": [0.1, 0.1, 0.9, 0.6]},
        }
        section, notes, _ = _prepare_section(
            raw,
            {"kind": "subjective", "type": "writing", "subtype": "part_b", "title": "大作文", "pages": [1]},
            {"year": 2026, "subject": "英语一", "title": "测试卷"},
            {1: page}, index=0,
        )
        self.assertTrue(section["image_data_url"].startswith("data:image/png;base64,"))
        self.assertEqual(section["subtype"], "part_b")
        self.assertTrue(any("内嵌图片" in note for note in notes))

    def test_docx_text_extracts_paragraphs_and_table_cells(self) -> None:
        import io
        import zipfile

        from backend.app.services.paper_extract import _docx_text

        document = (
            '<?xml version="1.0" encoding="UTF-8" standalone="yes"?>'
            '<w:document xmlns:w="http://schemas.openxmlformats.org/wordprocessingml/2006/main">'
            "<w:body>"
            "<w:p><w:r><w:t>1. A</w:t></w:r></w:p>"
            "<w:tbl><w:tr><w:tc><w:p><w:r><w:t>2. B</w:t></w:r></w:p></w:tc></w:tr></w:tbl>"
            "<w:p><w:r><w:t>3. C</w:t></w:r></w:p>"
            "</w:body></w:document>"
        )
        buffer = io.BytesIO()
        with zipfile.ZipFile(buffer, "w") as archive:
            archive.writestr("word/document.xml", document)
        self.assertEqual(_docx_text(buffer.getvalue()), "1. A\n2. B\n3. C")

    def test_external_prompt_templates_render_every_section_type(self) -> None:
        from backend.app.services import paper_extract_prompts as prompts
        from backend.app.services.paper_extract_vision import _section_schema_instructions

        paper = {"year": 2026, "subject": "英语一", "title": "2026年考研英语一真题"}
        sections = [
            {"kind": "objective", "type": "cloze", "subtype": "", "title": "完形填空", "pages": [1]},
            {"kind": "objective", "type": "reading", "subtype": "reading_a", "title": "阅读 Text 1", "pages": [1]},
            {"kind": "objective", "type": "part_b", "subtype": "paragraph_reordering", "title": "阅读 Part B", "pages": [1]},
            {"kind": "objective", "type": "word_bank", "subtype": "", "title": "选词填空", "pages": [1]},
            {"kind": "subjective", "type": "translation", "subtype": "", "title": "翻译", "pages": [1]},
            {"kind": "subjective", "type": "writing", "subtype": "part_a", "title": "小作文", "pages": [1]},
            {"kind": "subjective", "type": "writing", "subtype": "part_b", "title": "大作文", "pages": [1]},
        ]
        for section in sections:
            with self.subTest(section=section["type"], subtype=section["subtype"]):
                rendered = _section_schema_instructions(section, paper, has_answer=False)
                self.assertIn("JSON", rendered)
                self.assertNotIn("{{", rendered.replace("{{blank:", ""))
        self.assertIn("请分析整套试卷的页面", prompts.render_prompt("outline_user.md", {
            "names": "paper.pdf", "page_count": 1, "subject_rule": "rule", "page_text_block": "text",
        }))
        with self.assertRaises(KeyError):
            prompts.render_prompt("outline_user.md", {})


if __name__ == "__main__":
    unittest.main()
