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
