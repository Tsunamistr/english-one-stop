# 视觉模型识别整卷格式包的 prompt 模板

把下面的 prompt 连同试卷图片/扫描页一起发给支持视觉的模型（要求一次输出完整 JSON，不要 markdown 围栏）。实际导入所需的格式规范见 [paper-package-format.md](./paper-package-format.md)。

> 说明：模型只能输出文字 JSON，不能替你保存原图文件。输出里的 `image` 字段写目标文件名（如 `images/2025-writing-b.png`），你需要把对应的原始漫画/图表裁好保存到同名文件；如果让模型返回了 `image_bbox`，可用来辅助裁图。没有视觉模型时，也可以人工按该格式整理。

```text
你是一名严谨的试卷数字化助手。下面附上的是【年份 + 科目】的一整套试卷图片/扫描页。
请把整卷内容识别并转换成**唯一一个 JSON 对象**（不要 markdown 代码块、不要解释文字），用于我的本地刷题软件导入。

【总体要求】
1. 严格按试卷版面顺序输出 sections。每个 section 必须标明 kind：
   - "objective"：完形填空、阅读理解、Part B 等有选项和唯一答案的题；
   - "subjective"：翻译、小作文、大作文等主观题。
2. 逐字转写英文原文、题干和选项，不要改写、不要翻译、不要补写不存在的内容。看不清或不确定的地方，宁可在对应字段或少量的警告中说明，也不要编造。答案不确定时不要猜测，留空让程序校验报错。
3. 客观题：
   - type 只能是 "cloze" | "reading" | "part_b" | "word_bank" | "paragraph_matching"；
   - 每个单元包含 title、sequence、passage、directions、questions；
   - 每道题给出 number、stem（完形可空）、options（[{key, content}]）、answer（单个大写字母）、score（按卷面或常见分值：完形每题 0.5，阅读每题 2，Part B 每题 2）；
   - 题号按试卷原始题号；同一单元内不要重复；
   - 阅读的每篇文章单独成为一个 reading section；完形填空整篇为一个 cloze section；
   - Part B 排序/匹配的候选段落放置在 section 级 options 数组里（key 为 A/B/C…，content 为完整段落文本），各题 answer 填对应字母。如果原题已经固定了部分段落的位置（例如 F → 41 → 42 → H → 43 → C → 44 → 45），在 section 的 shared_data.fixed_slots 中按原顺序输出（固定段写 {"type":"fixed","label":"F"}，空位写 {"type":"question","number":41}），否则练习页不显示固定段落链；
   - Part B 排序题若原文按正确顺序给出了固定段落（如首段 F、末段 D），整段正文仍按原卷候选段落完整转写，不要改写顺序；候选段落 options 要包含全部字母（含固定段）。
4. 主观题：
   - type 只能是 "translation"（翻译）或 "writing"（作文）；
   - 给出 title、prompt（题目材料/要求原文）、requirements（字数、格式等要求）、max_score（英语一：翻译 10、小作文 10、大作文 20；英语二按卷面）、min_words/max_words（有明确词数要求时填）、reference_answer（有参考答案才填，否则留空字符串）、rubric（评分标准，没有就留空字符串）；
   - 作文如果基于漫画/图表，image 填 "images/试卷标识-题目名称.png"（文件名可自拟但保持唯一），image_note 用中文描述画面/图表以便核对；你在返回的 "image_bbox" 里尽量给出该图所在页码和大致外接框（不是给程序直接使用，只供裁图参考）；若为不配图的书信/通知类小作文，subtype 填 "part_a"，大作文填 "part_b"；
   - translation 的 prompt 保留完整原文，画线部分可用【1】…【5】标记。
5. 顶层结构必须严格如下：
{
  "schema_version": 1,
  "paper": {"year": 整数, "subject": "英语一", "title": "XXXX年考研英语一真题"},
  "sections": [
    {"kind": "objective", "type": "cloze", "subtype": "", "title": "完形填空", "sequence": 1, "directions": "...", "passage": "...", "questions": [{"number": 1, "stem": "", "options": [{"key": "A", "content": "..."}], "answer": "A", "score": 0.5}]},
    {"kind": "objective", "type": "reading", "subtype": "reading_a", "title": "阅读 Text 1", "sequence": 2, "passage": "...", "questions": [{"number": 21, "stem": "...", "options": [{"key": "A", "content": "..."}], "answer": "C", "score": 2}]},
    {"kind": "objective", "type": "part_b", "subtype": "paragraph_reordering", "title": "阅读 Part B", "sequence": 3, "directions": "...", "options": [{"key": "A", "content": "..."}], "shared_data": {"fixed_slots": [{"type": "fixed", "label": "F"}, {"type": "question", "number": 41}, {"type": "question", "number": 42}, {"type": "fixed", "label": "H"}, {"type": "question", "number": 43}, {"type": "fixed", "label": "C"}, {"type": "question", "number": 44}, {"type": "question", "number": 45}]}, "questions": [{"number": 41, "answer": "B", "score": 2}]},
    {"kind": "subjective", "type": "translation", "title": "翻译", "sequence": 1, "prompt": "...", "requirements": "...", "max_score": 10, "reference_answer": "", "rubric": ""},
    {"kind": "subjective", "type": "writing", "subtype": "part_b", "title": "大作文", "sequence": 3, "prompt": "...", "requirements": "...", "max_score": 20, "min_words": 160, "max_words": 200, "reference_answer": "", "rubric": "", "image": "images/XXXX-writing-b.png", "image_note": "..."}
  ]
}
6. 只输出这个 JSON 对象；不要添加注释。若某部分确实缺失或无法辨认，可以省略对应 section，但必须在 paper 同级加 "recognition_notes": ["..."] 说明。

现在开始识别我提供的试卷图片。
```

## 使用建议

- 一次试卷有多页图片时，尽量按顺序、高分辨率提供；题号、选项和答案表尤其重要。
- 识别结果保存为 `manifest.json`；作文/图表图片按 `image` 字段路径保存到 `images/` 下，一起压缩成 zip。
- 导入时先用「校验预览」检查错误与 warning；缺少参考答案/评分标准可先发布，之后用补全包更新。
- 参考答案、评分标准可以让另一段文本模型辅助整理，但要人工核对后再写入；AI 参考分不作为官方成绩。
