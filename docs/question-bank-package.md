# 题库包（.zip）格式

题库包用于在不同用户之间分享本地题库，本质是一个普通 ZIP 文件。

```text
my-bank.zip
├── manifest.json
├── bank.json
└── assets/                 # 可选：图片、听力音频
```

## manifest.json

```json
{
  "format": "english-one-stop.bank-pack",
  "version": 1,
  "packageId": "local.english-practice.export.20260101",
  "contentVersion": "1.0.0",
  "title": "英语一站式题库 2026",
  "subject": "考研英语（一）",
  "publisher": "英语一站式用户",
  "source": { "type": "local_export", "description": "从英语一站式本地题库导出" }
}
```

导入时只识别 `format: "english-one-stop.bank-pack"` 且 `version: 1` 的 ZIP；旧版 ESQ 包不再支持导入。

## bank.json

`bank.json` 是题库主体，结构为 `{ "papers": [...], "assets": [...] }`：

- `papers[]`：`paperKey`、`year`、`title`、`subject`、`units[]`、`answers`、可选 `subjective[]`、可选 `labels`
- `units[]`：`unitKey`、`type`（cloze / reading / part_b / listening / word_bank / paragraph_matching）、`passage.blocks`、`questions[]`
- `questions[]`：`questionKey`、`number`、`type`（single_choice）、`stem`、`options[]`、`score`
- `answers`：以 `questionKey` 映射 `{ "correctOption": "A", "score": 2 }`
- `assets[]`：`assetId`、`path`（`assets/...`）、`mediaType`、`size`、`sha256`

## 校验

```powershell
.\.venv\Scripts\python.exe .	oolsalidate_question_bank.py path	oank.zip
```

校验包括：ZIP 大小/文件数/解压后大小、路径穿越、加密 ZIP、压缩比、允许的文件类型、资源文件头/大小/SHA-256、题目字段与答案范围。
