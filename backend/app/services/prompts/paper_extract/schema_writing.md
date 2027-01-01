{
  "kind": "subjective", "type": "writing", "subtype": "{{subtype}}", "title": "{{title}}",
  "prompt": "Directions 原文（英文照录）",
  "requirements": "作答要求中文简述与分值",
  "max_score": {{max_score}},
  "min_words": {{min_words}},
  "max_words": {{max_words}},
  "reference_answer": "参考范文（如提供了答案文件，优先按答案文件）",
  "rubric": "评分标准说明（中文）",
  "image_note": "若题目含图表/图画，用中文描述画面、标题、所有图表数字与标签；纯文字书信/通知类作文留空字符串",
  "image_crop": {"page": 12, "bbox": [0.08, 0.08, 0.92, 0.62]}
}
要求：英语一写作通常分 part_a 小作文（书信/通知，约 100 词，10 分）和 part_b 大作文（图画/图表作文，约 160-200 词，20 分），按本 section 实际题目判断 subtype；纯文字作文不要输出 image_crop；以图画/图表命题的作文必须输出 image_crop：page 为该图所在的全局页码（从 1 开始），bbox 为 [x0,y0,x1,y1] 归一化坐标（0~1，相对于整页左上角），框住整个图表/图画（包含标题和所有标签），框稍大一些以免裁掉内容；image_note 同时写出图表标题和所有可视数据。
