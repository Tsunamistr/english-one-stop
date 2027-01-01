{
  "kind": "objective", "type": "{{type}}", "subtype": "{{subtype}}", "title": "{{title}}",
  "directions": "Directions 原文",
  "passage": "如有文章或候选材料则照录，没有留空",
  "options": [{"key": "A", "content": "共享候选/词库/段落内容"}],
  "questions": [
    {"number": 41, "stem": "题干原文（如有）", "answer": "A", "score": 2}
  ]
}
要求：共享候选项放在 section 级 options（key 为 A/B/C…，content 为完整内容），questions 全部列出，answer 必须是候选 key 之一；如题目是每题自带选项，则把本题选项放进该题的 options 数组。
