# 整卷包（客观题 + 主观题）

「导入题库 → 整卷导入」接受视觉模型或转换脚本生成的整卷包。一次上传、一份预览、一次发布，客观题和翻译/作文等主观题一次入库并绑定在同一套试卷上。

## 1. 包格式

- **zip（推荐）**：根目录 `manifest.json` + `images/` 文件夹。
- **json**：只含 `manifest.json` 的内容；没有独立图片文件时用 `image_data_url`（data URL），或先留空、导入后到「主观题」管理页补图。

```text
paper-package.zip
├─ manifest.json
└─ images/
   ├─ 2025-writing-a.png
   └─ 2025-writing-b.png
```

## 2. manifest 顶层

```json
{
  "schema_version": 1,
  "paper": {
    "year": 2025,
    "subject": "英语一",
    "title": "2025年考研英语一真题",
    "external_key": "可选：稳定的试卷标识"
  },
  "sections": []
}
```

- `paper_id`：可选；仅用于把**只含主观题**的补全包绑定到指定试卷。
- `paper`：整卷新试卷必须包含 `year`、`subject`、`title`；补全包按 `year + subject + title`（不填 `title` 时按 `year + subject`）匹配已有客观题试卷。
- `sections`：按顺序排列的客观题与主观题 section。

### 两种导入模式

| 模式 | 触发条件 | 行为 |
|---|---|---|
| **新试卷整卷导入** | `sections` 中至少有一个 `kind: "objective"` | 在 active 题库配置下新建试卷；客观题写入原 `papers/units/questions/options`，主观题写入独立主观题表并绑定到新试卷。如果 `year + subject + title` 已有试卷，校验会报错，要求改标题或改作主观题补全包。 |
| **主观题补全/更新** | `sections` 全部为 `kind: "subjective"` | 绑定已有试卷；按 `external_id` 或 `(type, title)` 匹配并更新已存在的主观题，否则新建。可用于先导题目、之后再补参考答案/评分标准。 |

## 3. 客观题 section

```json
{
  "kind": "objective",
  "type": "cloze",
  "subtype": "",
  "title": "完形填空",
  "sequence": 1,
  "directions": "Read the following text...",
  "passage": "Advances in technology __(1)__ ...",
  "questions": [
    {
      "number": 1,
      "stem": "",
      "options": [
        { "key": "A", "content": "Still" },
        { "key": "B", "content": "Therefore" },
        { "key": "C", "content": "Afterward" },
        { "key": "D", "content": "Instead" }
      ],
      "answer": "A",
      "score": 0.5
    }
  ]
}
```

- `type` 支持：`cloze`、`reading`、`part_b`、`word_bank`、`paragraph_matching`、`listening`（后两个及听力目前按文字/选项结构导入，听力音频需另行处理）。
- `sequence`：单元顺序，正整数；不填时按客观题 section 出现顺序分配。所有客观题 `number` 必须唯一。
- `stem` 可空（完形填空）；`score` 不填时：完形 0.5，阅读/Part B/段落匹配 2，其他 1。
- `cloze` / `reading` 每题都需要自己的 `options`（至少两个）和 `passage`。
- `part_b` / `word_bank` / `paragraph_matching` / `listening` 支持在 **section 级** 放共享候选项（`options`），映射到第一题作为候选池；每题 `answer` 必须是候选标识之一。按题型现有约定：
  - `part_b` + `subtype: "paragraph_reordering"`：`options` 为候选段落 A/B/C…，每道题的 `answer` 是正确段落字母；如果原题已经固定了部分段落的位置（例如 `F → 41 → 42 → H → 43 → C → 44 → 45`），在 `shared_data.fixed_slots` 按原顺序写出，否则练习页不会显示固定段落链：
    ```json
    "shared_data": {
      "fixed_slots": [
        { "type": "fixed", "label": "F" },
        { "type": "question", "number": 41 },
        { "type": "question", "number": 42 },
        { "type": "fixed", "label": "H" },
        { "type": "question", "number": 43 },
        { "type": "fixed", "label": "C" },
        { "type": "question", "number": 44 },
        { "type": "question", "number": 45 }
      ]
    }
    ```
    `fixed` 的 `label` 必须是候选段落之一，`question` 的 `number` 必须是本单元题目；每个题号应恰好出现一次。
  - `part_b` 其它子类型（如匹配、判断）同理；
  - `word_bank`：`options` 为词库（`key`、`content`），各题 `answer` 为词库标识。
- 选项也支持字符串数组（自动按 A、B、C… 编号），推荐显式 `{key, content}`。
- `directions` 会写入单元说明；`shared_data` 可放额外的渲染数据（可选）。

## 4. 主观题 section

```json
{
  "kind": "subjective",
  "type": "writing",
  "subtype": "part_b",
  "title": "2025 英语一 大作文",
  "sequence": 3,
  "external_id": "2025-en1-writing-b",
  "prompt": "Write an essay of 160-200 words based on the picture below.",
  "requirements": "160–200 words. Total 20 points.",
  "max_score": 20,
  "min_words": 160,
  "max_words": 200,
  "reference_answer": "参考范文……",
  "rubric": "内容、结构、语言、格式分档给分，满分 20 分。",
  "image": "images/2025-writing-b.png",
  "image_note": "图画说明（选填，进入 AI 判题 prompt）"
}
```

- `type`：`writing`（作文）或 `translation`（翻译）。
- 题目材料/题干 `prompt` 与作答要求 `requirements` 至少填一项。
- `reference_answer`、`rubric` 可先留空：导入校验会给出 warning 但允许发布；之后用只含同一 `external_id` 或相同 `(type, title)` 的主观题补全包更新即可。
- 图片：`image` 填 zip 内相对路径（如 `images/xxx.png`）；也支持 `image_data_url`（data URL）。一题一张图，PNG/JPG/WebP/GIF，解码后不超过 5 MB。没有 `image` 时 `image_note` 会作为图片说明进入 AI 判题 prompt。
- `external_id` 是主观题跨包匹配与重复导入的稳定标识（全局唯一，可选）。
- 主观题 `sequence` 只决定同一试卷内主观题之间的先后；整卷练习中主观题统一排在客观题单元之后。

## 5. 校验规则与提示

- 错误会阻止导入：缺少 section 类型、客观题选项/答案不合法或题号重复、新试卷缺少 `year/title`、整卷包与已有试卷冲突、补全包找不到目标试卷、图片无法解析等。
- 仅提示（warning）不阻止导入：缺少参考答案、缺少评分标准、作文无配图/图片说明（`part_a` 小作文可为纯文字，不提示）、听力题没有音频、zip 缺少 `images/xxx` 等。
- 校验接口只读，不写数据库；发布在事务中完成（客观题走原 `publish_draft`，主观题写入独立表并绑定）。

## 6. 两种导入方式

「导入题库 → 整卷导入」里保留两个页签，分别处理非结构化试卷和已结构化文件：

- **AI 识别导入**：上传试卷 **PDF**（文本型或扫描型）或页面图片，也可附答案文件（PDF、DOC、DOCX、TXT；旧版 DOC 建议先转成 DOCX）。应用在后台逐页渲染，先让默认视觉模型做整卷版面分析，再按 section 分别识别并拼装成上面的 `manifest.json` + 图片；随后自动走同一套校验、预览与发布。文本型 PDF 的文字层会和页面图片一起提供给模型。
  - 未附答案文件时：客观题答案、翻译参考和作文参考由 AI 推断，预览会明确提示需要核对；建议同时上传答案文件。
  - 作文配图优先直接取 PDF 的内嵌图；扫描件/照片由模型返回的 `image_crop`（全局页码 + 归一化 bbox）从页面裁切。
  - 识别任务进度会实时显示；识别结果不会直接写数据库，仍要确认预览与校验后才会发布。任务状态保存在进程内存中，服务重启或关闭页面后需要重新识别。
- **整卷包直接导入**：上传已经结构化的 `manifest.json`（或 zip，或 AI 识别后导出的整卷包），不做任何 AI 调用，直接解析、校验和发布。只含主观题的补全包可以绑定到已有试卷。

从本应用通过「导入题库 → 题库包导出」得到的 `.zip` 题库包包含 `manifest.json`、`bank.json` 和可选的 `assets/`（其中含主观题配图），再次通过「导入题库包」直接解析入库，不需要经过 AI。题库包与整卷包是两条独立链路。

给视觉模型使用的独立 prompt 模板见 [paper-package-vision-prompt.md](./paper-package-vision-prompt.md)；应用内 AI 识别使用同样的格式约定，但按 section 分块调用模型。
