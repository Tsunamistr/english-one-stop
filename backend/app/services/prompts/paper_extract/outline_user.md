请分析整套试卷的页面，列出所有 section 的顺序、题型、标题和所在页码，并提取试卷元信息。

上传文件：{{names}}（共 {{page_count}} 页）
{{subject_rule}}

输出 JSON 结构：
{
  "paper": {"year": 2026, "subject": "英语一", "title": "2026年考研英语一真题"},
  "sections": [
    {"kind": "objective", "type": "cloze", "subtype": "", "title": "完形填空", "pages": [1, 2]},
    {"kind": "objective", "type": "reading", "subtype": "reading_a", "title": "阅读 Text 1", "pages": [3, 4]},
    {"kind": "objective", "type": "part_b", "subtype": "paragraph_reordering", "title": "阅读 Part B", "pages": [8, 9]},
    {"kind": "subjective", "type": "translation", "subtype": "", "title": "翻译", "pages": [10]},
    {"kind": "subjective", "type": "writing", "subtype": "part_a", "title": "小作文", "pages": [10, 11]},
    {"kind": "subjective", "type": "writing", "subtype": "part_b", "title": "大作文", "pages": [12]}
  ],
  "recognition_notes": ["..."],
  "answers_in_source": false
}

规则：
- 按试卷原始版面顺序输出 sections，覆盖整卷的客观题和主观题；
- type 只能是 cloze / reading / part_b / word_bank / paragraph_matching / listening / translation / writing；
- 阅读每篇文章单独一个 reading section（subtype=reading_a）；完形整篇一个 cloze；作文分小作文（part_a，subtype 可为空或 part_a）与大作文（part_b）；
- pages 是展开后的全局页码（从 1 开始）；section 可以跨多页，相邻 section 可以共享同一页；
- 不要遗漏试卷中的任何题目或主观题；如果某页只是答题卡、封面或空白页，可不在 sections 中引用它；
- answers_in_source 表示试卷页面上是否有可见答案；通常在试卷正文中为 false；
- recognition_notes 只在存在无法确定之处时填写，没有就返回空数组。

{{page_text_block}}
