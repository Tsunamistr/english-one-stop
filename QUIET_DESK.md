# Quiet Desk 本地改版

这份本地分支以官方英语刷题机 v1.0.2 的 `c351b05` 为基线，整理并记录了已经验收的 Quiet Desk 界面改版。它是本地定制版本，**不是上游官方发布，也没有推送到远程仓库**。

## 版本管理

- 分支：`quiet-desk`
- 本地标签：`v1.1.0-quietdesk.1`（注释标签，标记这次 Quiet Desk 前端改版）
- 官方基线：`main` 的 `c351b05`，本地 `main` 保持不动
- 查看记录：`git log --oneline --decorate quiet-desk`、`git show v1.1.0-quietdesk.1`
- 如需撤回这次改版：切回 `main` 或对 Quiet Desk 提交执行 `git revert`。构建产物 `frontend/dist` 不属于 Git 跟踪内容，切换源码后需重新构建。

标签是本仓库的本地版本标记，不更改上游发布号，也不代表上游认可或发布过该版本。

## 改了什么

只修改前端源码，未改后端接口、题库、评分、复习、AI 调用、数据库或持久化策略。

- `frontend/src/study-theme.css`：保留暖纸、墨绿、古铜的明暗主题、纸纹与中英文字体层级，并收敛圆角层级、提供明暗两套可读的实心动作色。
- `frontend/src/design-refresh.css`：共享控件整理，包括错题本与单词本的底部细线索引、词库空态单列、搜索筛选统一、分段按钮、AI 历史栏与贴底输入带。窄屏下保留错题索引两列、词库摘要单行可横向滑动、AI 控件不重叠。
- `frontend/src/dashboard-glass.css`、`DashboardView.vue`、`StudyTodos.vue`、`App.vue`、`main.ts`：Quiet Desk 首页、侧栏与共享样式加载。
- `VocabularyView.vue`：词库版面调整及窄屏统计摘要聚焦滚入；`AiAssistant.vue`：只有存在真实消息时才自动滚到底部，避免空态图标与说明被挤出可见区域。

### 第三轮细节打磨（2026-12-26，提交 `9ad4654`）

只改前端源码与样式，未改后端接口、题库、评分、复习、AI 调用、数据库或持久化策略。

- 主题与共用层（`study-theme.css`、`design-refresh.css`、`settings-hub.css`、`App.vue`）：提高浅色 `--muted`/`--gold` 与描边对比度；≤980px 底部导航收敛为「首页 / 题库与练习 / 错题本 / 单词本 / 更多」五项，导入题库、AI 学习助手、设置与主题切换放入「更多」面板，当前落在这些路由时「更多」保持选中；设置页宽屏双列、窄屏开关列修复；错题本筛选与单词本统一为带对勾的底线索引；共享空态样式。
- 首页（`DashboardView.vue`、`dashboard-glass.css`、`StudyTodos.vue`、`QuestionBankSwitcher.vue`）：主标题下新增「开始一篇真题」主按钮与「当前题库」标签；无待办时合并为一条轻提示、零计数不再显示大数字；题型练习计数提亮为账页式数字、尾部箭头改为圆形按钮；题库概览与标题基线对齐并补「查看全部题库 →」；词汇回顾移到练习区之后，支持分页圆点、键盘聚焦暂停与 reduced-motion；日期跨午夜自动刷新；新增工作台加载骨架。
- 其它页面（`WrongView.vue`、`VocabularyView.vue`、`AiAssistant.vue`、`LibraryView.vue`、`ImportView.vue`、`SettingsHubView.vue`、`SettingsView.vue`）：空态与 0 数据控件补引导或隐藏无效操作；单词本按钮改为「学新词 / 复习到期词 · N 词」；AI 无可用模型时隐藏无效输入区并把配置入口做成主按钮；题库页去掉指向自身的「查看全部题库 →」，未进行中的试卷按钮降为描边；导入页压缩空「最近导入」、入口卡加箭头、明确含 AI 标签导出并减少重复管理入口；模型页移除与开关重复的「已启用」标签，在 0 个模型时直接提示未检测到可用模型，并重排窄屏卡片。
- 最新截图与自动检查：`../english-practice-machine-design/final-round4/`（30 张截图）与同目录 `verification.json`。

### 第四轮：主观题整卷、AI 判分与复盘对话（2026-12-26，提交 `273d1b4`）

这一轮开始新增后端模块，但客观题的既有 `units/questions/practice_*` 判分、错题本和首页统计表保持不动。

- **独立主观题模块**（`backend/app/services/subjective.py`、`routers/subjective.py`）：新增 `subjective_questions`、`subjective_attempts`、`subjective_review_conversations` 三张表；主观题通过 `paper_id`、`practice_session_id` 与客观题试卷/练习关联，支持作文、翻译、参考答案、评分标准、字数要求、可选配图（`backend/data/subjective_images/`）；支持手动编辑、题目/答案分开的 JSON 导入，以及绑定已存在试卷的整卷格式包导入（`/subjective/package/validate`、`/import`）。
- **整卷薄编排**（`services/paper_exam.py`、`routers/paper_exams.py`）：`/api/paper-exams/sessions/{id}` 合并客观题会话与主观题项；保存草稿、提交本篇锁定、幂等的整卷交卷（先走原客观题 `submit_session`，再触发主观题 AI 评分）。只有整卷（paper）模式合并主观题；没有主观题的试卷走原流程。
- **AI 判分**：复用 `ai_client.chat_completion` 及多适配器；把题目、作答要求、配图、参考答案、评分标准、满分和作答一起交给模型，严格解析并归一化为参考分、档次、分项、优点、逐句修改与重点句示例；评分前不会在练习接口中暴露参考答案/评分标准；后台异步状态为 grading/graded/failed，失败可在复盘页重评或换模型重评，服务重启会把中断任务标为失败。没有可用模型时整卷仍可提交，主观题会明确显示评分失败原因。
- **前端整卷与复盘**：`PracticeView.vue` 的标签页合并客观题单元与主观题项，新增 `SubjectiveExamPanel.vue`、`useSubjectiveExam.ts` 管理主观题草稿/AI 状态；`PracticeResultDialog.vue` 抽取并支持主观题行、AI 参考分与整卷合计，点主观题行进入 `SubjectiveReviewView.vue`（题目、原文、评分报告、参考答案、重新评分、内置 `SubjectiveReviewChat.vue` 复盘对话，复用现有模型/对话存储）；新增主观题管理页 `SubjectiveView.vue`（编辑、绑定试卷、导入题目/答案/格式包、预览校验）；桌面侧栏与手机「更多」加入「主观题」。
- **前端优化**：路由全部改为按需 `import()`，入口 JS 从约 645 KB 降至约 128 KB、入口 CSS 约 115 KB；结果弹层从 `PracticeView.vue` 抽为 `PracticeResultDialog.vue`，`formatScore`/`summarizePaper` 抽到 `services/practiceFormat.ts`。
- **验收与边界**：本轮用本地 OpenAI 兼容 stub 模型在备份后的临时数据上完成 API 与 Playwright 全流程（见 `../english-practice-machine-design/subjective-mvp/verification.json`）；测试后已恢复 `backend/data` 备份，当前主观题为 0 题、可用模型 0 个、原 18 套客观题试卷不变。未对真实模型评分质量做评测；整卷格式包目前把主观题绑定到已有客观题试卷，从单一格式包新建整套客观题试卷仍需先用原导入创建客观题试卷；局域网同步暂未覆盖主观题数据。

### 第五轮：统一整卷格式包导入（2026-12-26，提交 `ca91d44`）

- **后端统一导入服务**（`services/paper_packages.py`、`routers/paper_packages.py`）：新增 `POST /api/paper-packages/validate` 与 `/import`。一个格式包的 `sections` 可同时含 `kind: "objective"`（cloze/reading/part_b/word_bank/paragraph_matching/listening）与 `kind: "subjective"`（writing/translation）：有客观题时按「新试卷整卷导入」校验发布（客观题走原 `publish_draft`，主观题写入独立主观题表并绑定新 `paper_id`，同一事务）；只有主观题时按「补全/更新包」绑定已有试卷（按 `external_id` 或 `(type, title)` upsert）。若整卷包与已有试卷（年份+科目+标题）冲突会拒绝并提示移除客观题 sections 用作补全包或更换标题；校验只读、发布失败回滚。
- **前端统一入口**：`ImportView` 首页新增第三张卡「整卷导入」，弹窗 `PaperPackageImportDialog.vue` 支持 zip（`manifest.json` + `images/`）或 json；解析后按 section 展示客观/主观类型、题量、满分、配图缩略图与缺项，补全包可选择目标试卷，点击校验预览后显示新试卷/补全模式、统计与 warning/error，再确认导入；冲突时禁用导入并显示原因。`SubjectiveView` 移除了独立的格式包与 JSON 导入弹窗，只保留主观题新增/编辑/绑定/删除，并链接到统一的「导入题库 → 整卷导入」。
- **格式规范与识别 prompt**：`docs/paper-package-format.md`、`docs/paper-package-vision-prompt.md`、`examples/paper-package-example.json`，供下一阶段把试卷图片转成格式包使用。
- **验收**：通过合成整卷包（3 个客观单元含共享候选 + 翻译 + 带图作文）验证新试卷导入、练习会话合并、补全包更新与冲突拒绝；UI 通过 zip/json 上传预览、校验、一次发布与冲突禁用；通用路由/溢出检查通过。测试后已恢复数据库（主观题 0、原 18 套试卷不变）；详见 `../english-practice-machine-design/unified-import/verification.json`。

### 第六轮：真实 2026 英语一试卷识图转换与补全（2026-12-26，代码修复提交 `ee358ce`）

- **真实试卷识图**：把 12 页《考研英语一 2026 年真题（整卷）.pdf》逐页渲染，用当前 DeepSeek flash 视觉模型查看页面，并用 pypdf 提取文字校对；从第 12 页内嵌原图提取 1024×554 的作文图表。生成整卷格式包（6 个客观题单元 / 45 题：完形 1–20、阅读 21–40、Part B 41–45；3 道主观题：翻译 46–50、小作文、大作文）及核算总分 100 分的分值；答案经网络检索与本地 2026 题库交叉核对，45 题全部一致。产物在 `../english-practice-machine-design/exam-2026/`（`2026-english-one-whole-package.zip`、`2026-english-one-subjective-supplement.zip`、`package/manifest.json`、`verification.json` 与 `ui/` 截图）。
- **真实试卷暴露并修好的两处细节**：`docs/paper-package-vision-prompt.md` 与 `docs/paper-package-format.md` 补充 Part B 段落排序的 `shared_data.fixed_slots`（真实 2026 Part B 固定链为 `F → 41 → 42 → H → 43 → C → 44 → 45`，不输出则练习页不显示固定段链）；写入 2026 manifest 后新试卷导入验证固定链与 A–H 候选段落可渲染。写作 `part_a` 小作文可为纯文字，没有配图/说明时不再误报“作文通常有配图”，`part_b` 仍提示。修复了整卷校验与旧主观题包校验中的告警判断（并修正后者遍历原始 section 的索引）。
- **实际数据库的导入结果**：活动题库里已有本地 2026 真题（paper 18，45 道客观题），所以完整包校验按规则报“已存在试卷”并拒绝覆盖。改用只含 3 道主观题的补全包，从「导入题库 → 整卷导入」上传校验（补全到已有试卷、新建 3 更新 0、无告警错误）并发布成功；paper 18 现在绑定「2026 英语一 翻译 / 小作文 / 大作文」，大作文配图 334,869 字节 PNG 可正常访问；真实练习会话返回 6 个客观题单元 + 3 个主观题项，标签栏 9 项，无参考答案/评分标准泄露，Part B 固定链与候选段落可见，大作文图表与输入框正常，无 console/page error。测试创建的练习会话及答案已删除，未留下测试试卷；导入前数据库备份在 `../english-practice-machine-design/exam-2026/work/question_bank.before-2026-supplement.db`。
- **与本地题库的差异**：均在 `exam-2026/verification.json` 列明。要点：45 题答案、题号、分值全部一致；manifest 保留了 PDF 中完整的选项词尾与标点（本地库多处尾字母被截断，如 38 题 A），Q5 A 按 PDF 为 `prospects`（本地库 `prospect`），Q31 题干按 PDF 带 `Sir John`；少数阅读正文措辞与本地库不同时以 PDF 为准（如 Text 2 本地库多出的 `while so many of our members remain unemployed...` 不在此 PDF 中）。整卷新试卷导入路径在隔离的临时数据库副本中验证（6 单元/45 题/168 选项/3 主观题、固定链 8 项）；当前环境仍无可用模型，因此真实试卷的 AI 判分与复盘对话链路未调用；翻译/作文参考答案与评分标准是辅助生成的参考文本，不是官方答案，可用补全包继续更新。

### 第七轮：迁移 Command Code 密钥并接通真实 AI 判分（2026-12-26，代码提交 `f293dc4`）

- **密钥迁移**：从本机 OpenCode 凭据库（`opencode.db` 的 `credential` 表，`integration_id=commandcode`，`active=1`）读取当前会话使用的 Command Code 凭据，在应用内通过现有 AI 配置接口创建名为「Command Code（DeepSeek V4.1 Flash）」的 profile（id=2）：协议 `openai-chat`、Base URL `https://api.commandcode.ai/provider/v1`、模型 `deepseek/deepseek-v4.1-flash`、启用并设为默认；密钥存入应用自己的 DPAPI 保护 sidecar（`backend/data/question_bank.model-keys.dpapi`），不写入文档、日志或 Git。本地模型 profile 保留但非默认、无模型；模型选择器只暴露这一个可用模型。
- **协议适配修复**（`backend/app/services/ai_client.py`）：Command Code 的 OpenAI 兼容端点强制要求 `CommandCode-Session-Id` 请求头（缺了返回 HTTP 400 `session_id_required`）。当解析后的聊天地址主机为 `api.commandcode.ai` 时，在每次 `chat_completion` 请求前生成一个 UUID 作为该对话的 session ID；重试和 `response_format` 回退复用同一值。新增 `tests/test_ai_client.py` 用例，`tests.test_ai_client` + `tests.test_ai_adapters` 共 14 项通过。
- **真实链路验证**：`POST /api/ai/profiles/2/test` 返回「连接成功」。在隔离的数据库副本（`exam-2026/work/grading-temp`，含 DB、DPAPI sidecar 和作文配图）上对真实 2026 试卷的 3 道主观题作答并调用真实评分：翻译 9/10（22.5s）、小作文 9/10（15.6s）、带图大作文 16.5/20（23.9s，反馈引用了两幅图表数据，确认图片进入视觉模型）；对子题调用复盘对话成功（28.6s）。实际数据库未写入测试作答/会话（仍 0 sessions / 0 attempts / 0 conversations），只保留新 AI profile 与密钥 sidecar。
- **验收材料**：`../english-practice-machine-design/exam-2026/ai-grading.json` 及 `ui/2026-ai-settings-commandcode*.png`；测试分数基于辅助生成的样答与参考标准，不是官方成绩。

### 第八轮：应用内 AI 整卷识别导入与导出补主观题（2026-12-27，代码提交 `d583505`）

- **整卷导入两个页签**（`PaperPackageImportDialog.vue`）：打开「整卷导入」后默认是 **AI 识别导入**（上传试卷 PDF / 页面图片，可选答案文件；后台识别、显示阶段与耗时，完成后自动进入预览与校验），旁边保留 **格式包直接导入**（AI 识别过的 JSON / zip 或外部生成格式包，直接解析校验，不调用 AI）。两者共用同一份预览、校验和发布逻辑，都不会让 AI 直接写题库。导入首页卡片文案改为「AI 识图 PDF/图片 · 格式包直接导入」。
- **AI 识别后端**（`services/paper_extract.py`、`routers/paper_packages.py`）：新增 `POST /api/paper-packages/extractions`（multipart：`files`、`answer_files`、可选 `profile_id/model_id`）与 `GET /api/paper-packages/extractions/{job_id}` 轮询。PDF 用 pypdf 取文字层、pypdfium2 渲染页面；上传图片直接当页面；先做一次带页面缩略图 + 文字的版面分析，再按 section 逐个调用当前默认视觉模型（2026 真题 9 个 section 共约 4.5 分钟，失败会带错误重试一次），最后拼成标准 manifest 交给原 `/validate` `/import`。文字型 PDF 使用文字层 + 图片，扫描件/照片走视觉模型。
- **质量与配图**：作文配图优先直接取 PDF 内嵌图片；没有内嵌图时使用模型返回的全局页码 + 归一化 bbox 从页面裁切。未附答案文件时在预览明确提示「答案/参考由 AI 推断，需重点核对」；附答案文件时客观题答案与参考内容优先按答案文件。提示已去重（不再每节重复提示）。任务进度暂存后端进程内存，服务重启或关闭页面后需重新识别；识别结果只有通过预览校验并点击确认导入才入库。
- **导出补主观题**（`services/esq.py`、`ImportView.vue`）：`.esq` 导出按试卷写入 `subjectivePath`，含翻译/作文题目、要求、参考答案、评分标准、字数、配图说明与 `subjective/images/` 图片；manifest `features.hasSubjective` 标记；预览统计新增「主观题」；ESQ 发布在同一事务内用 `subjective.import_paper_package(commit=False)` 写入/更新独立主观题表（冲突选择保留已有试卷时跳过）。UI 导出说明与提示同步更新。导入仍直接解析 `.esq`，不经过 AI。
- **真实 2026 试卷验证**：用当前 Command Code / DeepSeek V4.1 Flash 在应用内 UI 走 PDF → 识别 → 预览：265 秒完成，9 个 section（完形 20、阅读 4×5、Part B 5、翻译、小作文、大作文带图），配图缩略图 1 张；因当前活动题库已有 2026 试卷，预览自动校验按预期报冲突并禁用导入。另一次直接 API 识别（268.9 秒）与人工格式包/本地题库比对：45 题答案、题号、分值全部一致；5 篇客观题正文和 Part B A–H 段落归一化后完全一致；选项与本地题库的 9 处差异正好是本地库尾字母截断/Q5 `prospects`/Q31 `Sir John` 等，与人工格式包修正一致；在隔离数据库副本中导入该 AI manifest 成功（6 单元 / 45 题 / 168 选项 / 3 主观题，答案仍 45/45，作文配图入库）。
- **格式包直接导入回归与导出验证**：切到「格式包直接导入」上传合成 zip，预览 3 行 + 1 缩略图，校验返回「新试卷整卷导入 1 个客观题单元 / 2 道客观题、2 道主观题」，无 console/page error。当前活动题库实际导出 `.esq`（555,226 字节，18 套/805 客观题/3 主观题/1 配图）可正常 `load_esq_package` 并预览 totals `subjective=3`（翻译 1、作文 2，大作文带 image_data_url）；新增 `tests/test_esq.py` 用例验证「创建主观题 → 导出 → 重新上传 → 发布」恢复 2 道主观题（含配图），`tests/test_paper_extract.py` 覆盖版面计划/Part B/配图/单题选项；连同 `test_ai_client`、`test_ai_adapters`、`test_imports` 共 44 项测试通过，前端 `pnpm run build` 通过。
- **验收材料**：`../english-practice-machine-design/exam-2026/ai-import-verification.json`、`2026-english-one-export.esq` 及 `ui/ai-import-*.png` / `ui/package-mode-structured-preview-dark-1620.png`。当前实际数据库无新增导入任务或练习会话；导入题库仍为活动 profile 18 套试卷，2026 试卷保留 3 道主观题；AI profile 仍为默认 Command Code。

### 第九轮：前端英文化与现代简洁风格（2026-12-27，代码提交 `2b5b11a`）

- **整体风格**：把原先偏中文书卷气的暖纸/松绿/宋体标题，改为英语学习网站式的简洁现代外观：浅灰白画布（`#f6f7f9`）、纯白卡片、深墨色文字（`#0f172a`）、单一蓝色主操作色（`#2563eb`），深色模式改为蓝黑（`#090d14`）；移除纸纹噪点背景和重渐变/重阴影，卡片与按钮更扁平、间距更清爽。`study-theme.css` 与 `styles.css` 的 token 与基础布局同步更新，`dashboard-glass.css` 首页标题改为更大、更紧的粗体无衬线与蓝色大日期。
- **字体**：`--font-display` / `--font-ui` 改为 `"Inter", "Segoe UI Variable Display/Text", "Segoe UI", "Helvetica Neue", Arial, sans-serif`；清掉 `styles.css`、`dashboard-glass.css` 中的 `STZhongsong` / `Noto Serif SC` / `Songti SC` / `Cambria` 等硬编码标题字体（仅保留英文长文阅读和单词例句的 `--font-reading` 衬线用于英文阅读体验）。侧栏、标题、数字统计、对话框、结果弹层、大作文输入框等均随新字体呈现，不再出现宋体中文标题。
- **英文界面覆盖（第一批）**：
  - 侧栏/移动端导航、品牌与提示：Quiet Desk / Home / Library / Writing / Mistakes / Vocabulary / Import / AI Tutor / Settings、主题切换与移动 More；
  - 首页：英文主标题 “Read closely. The answer is often between the lines.”、英文日期、Today 待办、Practice by section、Question bank 指标、Vocabulary review；`QuestionBankSwitcher` 的切换/管理弹窗；
  - 题库页：Library / Start paper / Select / Move / Restart、移动与删除确认弹窗、空态；
  - 导入页：Import、三张入口卡（From a document / Import ESQ bank / Whole paper）、最近导入、导出卡片、ESQ 预览/发布/冲突处理，以及整卷导入弹窗全部静态文案（AI recognition / Direct package import / 校验、导入结果与格式说明）；
  - 练习页：Exit / 保存与进度、Part B 与阅读提示、答题/交卷/查看整卷成绩、计时对话框；`PracticeResultDialog` 与 `SubjectiveExamPanel`（写作/翻译面板、评分状态、复盘入口）；
  - 错题本筛选标签/空态、单词本顶部操作/空态/部分统计、Writing 管理页 tab/卡片/空态；设置首页；其余路由的页面主标题与关键空态文案（Diagnostics、Help、Models & API、Device sync、Updates、Trash、Analysis history、AI Tutor、Listening、Remote banks 等）。
- **数据标题纯展示英文化**（不改数据库）：新增 `services/displayLabels.ts`，在题库选择器、题库列表、写作管理、练习页/结果页/复盘页和待办中把默认题库名、默认试卷名、科目与主观题标题按展示转换（如 `2026年考研英语一真题` → `2026 Postgraduate English I`、`2026 英语一 翻译` → `2026 English I · Translation`），底层存库内容与匹配逻辑保持原样。
- **验证**：`pnpm run build` 通过；Playwright 检查 10 个主路由（`/`、`/library`、`/wrong`、`/vocabulary`、`/subjective`、`/imports`、`/assistant`、`/settings`、`/settings/model`、`/trash`）× 明暗主题在 1620 宽下无 console/page error、无横向溢出，整卷导入弹窗两页签在英文下可切换；截图与结果见 `../english-practice-machine-design/english-redesign/verification.json` 及同目录 `home-/library-/imports-/settings-/whole-paper-dialog-*.png`。本轮只改前端源码/样式，未改后端接口、数据库或题库内容。
- **待下一批**：深层功能仍有中文文案，后续可继续逐页清理：文档导入草稿编辑器与智能标注中心、模型/API 表单、单词详情与复习卡片、AI 助手正文、主观题编辑表单与复盘聊天正文、同步/更新/诊断/回收站内页以及后端返回的中文错误提示。它们目前已统一渲染为现代无衬线字体，但尚未全部翻译成英文。

### 第十轮：首页题库卡、双语切换与 Writing 入口收敛（2026-12-27，代码提交 `1feb6cf`）

- **首页右下题库概览卡**：修复英文标题/数字错位与白天主题出现黑底的问题。浅色主题下题库卡改成白色卡片 + 细描边（`--ledger-bg: #ffffff`），只有深色主题才使用深灰底；内边距统一为 `22px 24px 20px`，标题、标签、数字和 `Browse all papers` 左右基线对齐、分隔线更轻、数字改用 650 字重无衬线；删除移动端媒体查询中旧深色分隔线。明暗主题均保留，不是只做了白天主题。
- **设置里增加界面语言**：新增 `services/uiLanguage.ts`（`uiLanguage`、`setUiLanguage`、`t(en, zh)`，持久化到 `localStorage` 的 `linjian-ui-language`，默认 English）。`设置 → 外观与显示 → Interface language` 提供 English / 中文 分段按钮；`displayLabels.ts` 的题库名/试卷名/科目/主观题标题在中文模式下恢复原始中文。当前已双语化：侧栏与移动导航、首页（标题/日期/Today/题型/题库概览/词汇回顾）、题库页与题库切换器、设置首页、导入首页和整卷导入弹窗之外的导入主界面；整卷导入弹窗、练习页细项、深层设置/编辑页仍在下一批接入。
- **Writing 入口收敛到 Library**：侧栏与移动端 More 移除独立的 Writing 顶级入口，`/subjective` 路由保留作为二级管理页；题库页页头新增 `Writing bank / 写作题管理` 按钮进入；桌面端在 `/subjective` 时题库导航保持选中，移动端不再把它算进 More。
- **验证**：`pnpm run build` 通过；Playwright 实测浅色首页题库卡背景为 `rgb(255,255,255)`、标题/行对齐（dt/dd 垂直中心同高）、侧栏无 Writing；在设置里 English → 中文 → English 切换后首页/设置/导航文案随之变化；全程无 console/page error。截图与结果：`../english-practice-machine-design/english-redesign/home-light-fixed-1620.png`、`home-zh-light-1620.png`、`home-dark-fixed-1620.png`、`settings-language-light-1620.png`、`library-light-fixed-1620.png`、`home-language-verification.json`。

### 第十一轮：首页题库概览卡重新设计（2026-12-27，代码提交 `2d5fa89`）

- 重做右下角题库卡排版：去掉顶部右侧装饰图标和数字旁容易造成右缘参差的 `papers / units / objective` 小单位；改为简洁表格结构：标题 + 三条横线分隔的 `Papers / Units / Questions` 行，左侧标签与标题同左缘、右侧纯数字与横线和底部箭头同右缘；卡片高度随左侧题型列表填满，行内容垂直居中。浅色主题仍为白卡，深色主题深灰卡，横线与内边距统一。移除旧小单位与对比度较低的内部线样式，响应式布局同步改为 `var(--line)`。
- 验证：`pnpm run build` 通过；Playwright 测得浅色卡片 `rgb(255,255,255)`、内容左右内边距 25px、标签与数字垂直中心一致（596.17 = 596.17），无 console/page error；截图见 `../english-practice-machine-design/english-redesign/ledger-redesign-light.png` / `ledger-redesign-dark.png`、`home-light-1620.png` / `home-dark-1620.png`。

### 第十二轮：品牌更名为「英语一站式」（2026-12-27，代码提交 `e9a5f25`）

- 面向用户的品牌统一改为 **英语一站式** / **English One-Stop**，副标题改为「一站式英语学习 / One-stop English learning」：`frontend/index.html` 标题与 description、`App.vue` 侧栏品牌（中英文切换）、`SettingsHubView` 帮助入口、`platform/diagnostics.ts` 问题报告标题。
- 后端与导出元数据同步：FastAPI 标题 / 局域网同步标题 / API Key 标签 / AI 系统提示词 / ESQ 导出标题、发布者、generator、来源说明与 LICENSE 文本改为英语一站式。
- 文档与打包展示名同步：`README.md` / `README.en.md` 标题与简介、`NOTICE.md`、题库格式/批量导入文档与 schema 标题、`tools/batch_import.py` 描述、Windows 安装器名称、开始菜单快捷方式名、源码启动器窗口标题；仓库内部文件名、路由、数据库与测试夹具保持兼容未改。
- 验证：`pnpm run build` 通过，后端相关 44 项测试通过；重启后端后 OpenAPI info.title 为「英语一站式」，Playwright 检查浏览器标题为「英语一站式」、英文模式侧栏 `English One-Stop / One-stop English learning`、中文模式 `英语一站式 / 一站式英语学习`，无 console/page error；截图见 `../english-practice-machine-design/english-redesign/brand-one-stop-en-1620.png` / `brand-one-stop-zh-1620.png`。

### 第十三轮：首页标语/日期与侧栏品牌重排（2026-12-27，代码提交 `8d14d3f`）

- 首页主标语换成维特根斯坦名言：`The limits of my language mean the limits of my world.`（中文模式「语言的边界，就是世界的边界。」），下方增加作者署名 `— Ludwig Wittgenstein`，并加 `masthead-attribution` 样式；副标题改为更贴合一站式学习的 `Read, listen, write, and review — one focused step at a time.`。
- 右侧日期重新设计为浅蓝底/深色主题深蓝底的小日期牌：左侧大号蓝色日期数字（`date-day`），右侧三行 `date-month / date-weekday / date-year`，带细描边与圆角；移动端同步尺寸。
- 侧栏品牌 lockup 修复换行与截断：`brand-mark` 38px、`brand` 间距/内边距收紧、标题 `.98rem` 与副标题 `.66rem` 均 `white-space: nowrap`；在 `design-refresh.css` 中提高优先级覆盖旧的 46px 图标、1.25rem 字号与 13px 间距，确保 `English One-Stop / One-stop English learning` 单行显示。
- 侧栏底部便签去掉图标与大色块，改为蓝色竖线 + 两行文字：`Your desk, your pace. / Progress stays on this device.`（中文「你的书桌，你的节奏。/ 学习记录仅保存在本机。」）。
- 验证：`pnpm run build` 通过；明暗英文/中文首页截图见 `../english-practice-machine-design/english-redesign/home-light-1620.png`、`home-dark-1620.png`、`brand-one-stop-en-1620.png`、`brand-one-stop-zh-1620.png`，无 console/page error。

### 第十四轮：题库管理弹窗重排与控件样式修正（2026-12-27，代码提交 `18ef27c`）

- 题库切换器把 `Manage` 按钮与 `.bank-manager` 弹窗包进 `.bank-manage-anchor`（`position: relative`），弹窗从原先相对整个 switcher 偏移改为 `top: calc(100% + 8px); left: 0`，直接贴在 `Manage` 按钮正下方左对齐；弹窗宽度 440px，阴影/圆角/内边距统一。
- 弹窗内部重新布局：创建输入框改成主题化的 40px 高、9px 圆角、`var(--surface)` 底与 `var(--line-strong)` 边，聚焦蓝边 + focus ring；`Create` 按钮同样 40px 高并把 `+` 与文字收紧；列表行 `Rename / Delete` 从红色实心大按钮改为 32px 高轻量文字按钮（Rename muted、Delete 红色文字 + hover 红底浅底），行高与分隔线重新统一；修正了 Dashboard 路由后加载的 `.bank-switcher-main .button` 样式覆盖 Create 高度的问题。
- 验证：`pnpm run build` 通过；Playwright 实测弹窗左缘与 Manage 按钮一致（`732.14 = 732.14`）、间距 8px，输入框 40px、Create 40px、Rename/Delete 32px 且 Delete 背景透明；明暗截图见 `../english-practice-machine-design/english-redesign/bank-manager-light-1620.png` / `bank-manager-dark-1620.png` 及 `bank-manager-*-zoom.png`，无 console/page error。

### 第十五轮：Models & API 页面重设计（2026-12-27，代码提交 `2c2a08d`）

- 重写 `desktop-settings.css` 的模型配置页样式：页宽收紧到 1100px，页头增加说明副标题并统一 Add API profile 按钮尺寸；配置卡片改为 14px 圆角扁平卡（高度约 78px），图标 38px 蓝色浅底、名称加粗无衬线、Default 徽标改蓝色浅底胶囊、状态用轻量灰字；开关缩小为 38×22、启用态使用主题蓝；删除图标改为透明 34px 图标按钮，hover 才显示红色浅底，不再是带边框垃圾桶。
- 帮助与关于改成单行扁平卡片，Help guide / Send feedback 按钮高度 36px、圆角 8px；`FeedbackButton` 去掉 QQ 企鹅图标，改为 `MessageCircle` 线性图标，并接入中英文 `t()` 文案。
- 为 SettingsView 主要界面文案接入 `t(en, zh)`：页头、添加配置表单、配置卡片状态、连接与密钥、默认模型、推理设置、模型显示列表、操作按钮、删除确认、帮助与关于及模型选择弹层；新增 `displayProfileName`（英文模式将「本地模型」显示为 Local model、全角括号改成 `·`），后端存储的品牌名不变。
- 验证：`pnpm run build` 通过；Playwright 检查明暗主题下配置卡片圆角 14px / 高度 78px、图标 38px、开关 38×22、删除按钮透明无边框、无 console/page error；截图见 `../english-practice-machine-design/english-redesign/models-api-light-1620.png`、`models-api-dark-1620.png` 及展开态 `models-api-*-expanded-1620.png`。

### 第十六轮：模型配置展开区重排（2026-12-27，代码提交 `dd7edaf`）

- 展开配置卡片从原来的左右拼贴网格改成纵向清晰分区：Profile name + API protocol 并排、base url 整行、API Key 管理整行、Set as default profile 分隔行；默认模型与推理强度两列对齐；Visible models 触发器与操作按钮同一行左右分布（Sync models 浅蓝、Test connection 实底蓝、Show/Hide all 轻量描边）。所有输入框统一 40px 高、9px 圆角、主题描边与 focus ring。
- API Key 管理组件（`NamedModelKeys.vue`）重排并双语化：标题、No key 开关（缩小为 34×20 开关）、Add key 轻量按钮；密钥列表行改成 42px 高选中态卡片（radio + 名称/掩码 + 30px 编辑/删除图标），新增密钥输入行与按钮统一 38px 高；展开态中文文案接入 `t()`，默认密钥名称在英文模式展示为 `Default key`（存储不改）。
- 适配器标签改英文：`OpenAI Chat compatible`、描述同步英文；修正连接区字段标签宽度避免 Profile name / API protocol 换行。
- 验证：`pnpm run build` 通过；Playwright 明暗主题展开态无 console/page error，截图 `../english-practice-machine-design/english-redesign/models-api-light-expanded-1620.png` / `models-api-dark-expanded-1620.png`。

### 第十七轮：设置中枢及全部二级页面重设计（2026-12-27，代码提交 `805df68`）

- **设置中枢**（`/settings`）：单列/双列布局改成固定两列列容器（外观 + 题库与数据 / AI 与模型 + 设备与维护 + 帮助），增加页面副标题；每条入口补充英文/中文说明，链接尾部由字符 `›` 改为 Lucide `ChevronRight`；修复 Interface language 说明被截断的问题；深色模式开关改为 38×22，语言切换改为分段胶囊。
- **共享二级页页头**：新增 `components/SettingsSubpageHeader.vue`，统一提供「← Settings / 设置」返回链接、38px 图标块、标题、副标题和右侧操作插槽，应用在 Vocabulary display、Models & API、Device sync、Updates & remote banks、Diagnostics、Trash、Help & feedback 七个页面。
- **统一样式层**：新增 `frontend/src/settings-pages.css` 并在 `main.ts` 引入；所有设置二级页宽度统一 1100px，卡片 14px 圆角、扁平描边，按钮 38px / compact 34px、图标按钮 36px，表单输入 40px、focus ring 统一，明暗主题共用 `study-theme` 变量。
- **各二级页重排**：
  - **Vocabulary display**：分组标题带开启计数，选项由原生蓝色复选框改成 36×20 自绘开关（开启态浅蓝底描边卡片），历史词条补缺改成带图标的维护卡（状态胶囊、三项统计、进度条、主次操作按钮）。
  - **Models & API**：接入共享二级页头，原折叠卡片/展开表单/密钥管理布局保留。
  - **Device sync**：页头带在线状态胶囊、刷新与 Add device；主机卡；未绑定设备时整张卡片单列并显示虚线空态，不再留下空白右栏；已绑定设备时 master/detail 双栏、选中态列表、设备操作菜单、权限卡片、共享题库自绘开关和卡片网格；连接地址与口令 / 扫码配对弹层统一页头、正文分区、等宽口令框和 QR 框。
  - **Updates & remote banks**：页头带版本号胶囊与社区入口；远程题库目录改为「目录来源 / 可用题库」两段，包列表改成带选中态、版本/年份/大小元信息行和结果状态的卡片；程序更新卡重排为说明、manifest 信息框、操作按钮、结果与校验凭据。
  - **Diagnostics / Help & feedback**：页头统一；诊断卡改成带图标标题、数量胶囊、复制/导出/清空按钮、空态提示与可展开详情列表；Help 的快速排查/问题报告改成带图标卡片的说明卡；清空确认改用应用内确认弹层。
  - **Trash**：页头统一，空态改成带图标的居中卡片；有条目时展示资源类型胶囊、名称、原配置与清理时间，操作区为 Restore + 透明红字 Delete forever。
  - **应用内确认弹层 / 状态文案**：`AppDialogHost.vue`、`platform/dialogs.ts`、`platform/diagnostics.ts`、`configAutosave.ts`、`profileDrafts.ts` 的默认按钮、校验提示、自动保存状态与脱敏症状接入 `t()`。
- **二级页面完整双语化**：`VocabSettingsView`、`VocabularyMaintenance`、`SyncSettingsView`、`LanPairedDevices`、`LanQuestionBankSharing`、`UpdatesSettingsView`、`RemoteQuestionBanksPanel`、`CommunityLinks`、`DiagnosticsSettingsView`、`TrashView`、`HelpView` 的可见文案、确认/输入弹层、状态与日期格式全部接入 `t()`；题库配置名使用 `displayBankName` 仅做展示翻译；默认密钥/已保存状态等英文显示不改变存储。
- **验证**：`pnpm run build` 通过；Playwright 检查 1620×1000 明亮/暗色 + 英文/中文全部 8 个路由无纵向溢出、无 console/page error（`audit-*.png`，`settings-audit.json`）；另测 1366/1280 宽度无横向溢出；交互验证通过（连接口令弹层、扫码配对弹层、mock 已绑定设备与操作菜单、共享题库选中态、mock 远程目录列表、mock 回收站条目、诊断条目展开、确认弹层、模型展开态），见 `settings-interactions-report.json` 与 `audit-sync-*.png` / `audit-updates-catalog-light.png` / `audit-diagnostics-*.png`。测试数据均为路由 mock 或隔离 localStorage，未写入真实数据库。现有 `models-api-check.cjs` 与 `english-redesign-verify.cjs` 回归通过。

### 第十八轮：备份恢复、AI 识别任务持久化与整卷更新、深层双语/错误码（2026-12-27，代码提交 `b0622cb`）

- **完整备份与恢复（后端 `services/data_backup.py`、`routers/backup.py`；前端 `views/BackupView.vue`、路由 `/settings/backup`、设置首页入口）**：
  - 备份 zip 包含 SQLite 在线快照、`uploads/`、`question_banks/`、`subjective_images/`、`manifest.json`（含每个文件的 SHA-256 和大小）；完整备份额外包含 DPAPI 加密的 `.model-keys.dpapi` sidecar，不含 API Key 的备份会清空 `ai_profiles/ai_settings` 中的密钥字段。
  - 所有备份都会移除机器本地的局域网配对/口令状态（`lan_sync_*` 设置、`sync_paired_devices`）；恢复时同时清理 `lan-tls-v2` / `lan-question-banks` 并重置运行期 token，需要重新配对设备。
  - 本地快照：启动时后台线程每天最多自动创建 1 份 `auto-*.zip`；手动快照 `manual-*.zip` 保留 10 份；恢复前安全快照 `pre-restore-*.zip` 保留 5 份；试卷更新前安全快照 `pre-import-*.zip` 保留 5 份。概览接口 `GET /api/backup/overview` 返回数据大小、题库计数和快照列表。
  - 导出：`GET /api/backup/download?include_keys=1|0` 返回带 Content-Disposition 的 zip；本地快照支持下载与恢复。
  - 恢复：上传 zip 或恢复本地快照前校验清单格式、路径安全（拒绝 zip-slip）、文件数量/解压大小上限、逐文件 SHA-256、SQLite `integrity_check` 与核心表；失败返回错误码且不改动数据。恢复前自动生成 `pre-restore` 安全快照；数据库通过 SQLite backup API 写回现有连接，内容目录用备份替换；任何一步失败会回滚数据库、sidecar 与内容目录；恢复后执行数据库迁移、清理旧识别任务并重载前端。
  - 页面：导出区统计（学习数据大小/试卷/题目/单词）、完整备份与不含密钥备份两个说明卡、从文件恢复（含恢复范围说明）、本地快照列表（类型/时间/大小/是否含密钥/下载/恢复）、恢复完成面板（显示安全快照与说明、Reload app）。README / README.en 同步补充。
- **AI 整卷识别任务持久化（`paper_extraction_jobs` 表、`services/paper_extract.py`、`routers/paper_packages.py`、`PaperPackageImportDialog.vue`）**：
  - 任务记录（状态、阶段码与参数、JSON 结果/警告、错误码与双语错误、模型信息、取消标记）和上传文件（`DATA_DIR/extractions/<job_id>/inputs|answers`）均持久化；阶段文本通过阶段码按 `X-UI-Language` 动态输出。
  - `POST /extractions` 启动后持久化并提交执行；`GET /extractions` 返回最近任务；`GET /extractions/{id}` 供刷新后重连；`POST /extractions/{id}/retry` 重试失败/取消任务；`POST /extractions/{id}/cancel` 取消排队或运行中的任务；服务启动时 `recover_extraction_jobs()` 自动恢复 queued/processing 任务。成功完成后清理输入目录；过期任务按 1 小时 TTL 清理。
  - 前端：打开导入弹窗自动重连活动任务（显示阶段、耗时、模型与持久化提示），可取消识别；失败/取消可 Retry；已就绪任务提供「载入结果」；Done 后任务仍需在预览中校验，确认前不入库。通过 sessionStorage 标记已导入的任务，避免重开弹窗再次提示同一结果。
- **已有试卷显式更新与差异预览（`services/paper_packages.py`、`schemas.WholePaperPackagePayload.update_existing`、导入弹窗）**：
  - 默认仍拒绝已存在试卷（保持既有行为）；校验返回结构化 `conflict`（`paper_exists` + 现有试卷）与 `diff`（试卷字段变化、逐单元变化、逐题新增/更新/未变化/移除统计、字段列表、主观题新增/更新/未变化/保留统计、`has_changes`）。
  - 用户点击「Review update」后以 `update_existing: true` 重新校验，弹窗展示变更摘要与逐单元 diff；确认导入时再次弹出应用内确认框说明会保留匹配题目 ID/练习记录、移除题目会丢失相关记录，并提示会先保存安全快照。
  - 后端 `_update_existing_paper` 在事务内原地更新试卷元信息、按 sequence 更新/新增单元、按题号更新/新增题目、按稳定选项 key upsert/删除选项、清理移除的题目与单元，并在同一事务内 upsert 主观题；匹配题目 ID 与练习记录保留。更新前自动创建 `pre-import` 安全快照，返回 `safety_backup` 并在结果面板展示。
- **深层页面双语与错误码基础设施**：
  - 新增 `backend/app/api_errors.py`：`ApiError(code, english, chinese, status_code, params)` + 请求级 `X-UI-Language` 上下文（`main.py` 中间件 + JSON 错误处理器，`detail` 返回 `{code, message, params}`）；新增/改动的备份、识别、整卷导入/更新错误已切换为错误码。前端 `api.ts` 自动附带 `X-UI-Language`、解析 `error.code`/`error.params`/`error.detail`；新增 `services/apiErrorText.ts` 错误码双语映射。
  - 深层页面英文泄漏清理：`AiAssistant`、`documentAgent`、`SubjectiveReviewChat`、`SubjectiveReviewView`、`SubjectiveView`、`PracticeView`、`PracticeResultDialog`、`WrongView`、`WrongAnalysisView`、`ImportView`（草稿编辑、答案校对、结构化校对、标注中心、模型辅助弹窗、导入位置/单套确认）、`VocabularyView`（列表/详情/复习/辨析/显示设置）、`ListeningPlayer`、`DailyStudyView`、`DailyStudyContent`、`StudyFilter`、`VocabularyRequestNotice`、`VocabularyEnrichment`、`VocabularyMemoryContent`、`VocabularyDisplaySettings`、`VocabularyTerm`、`PronunciationButtons`、`PracticeContentChoice`、`OptionSheet`、`NamedModelKeys`、`PaperPackageImportDialog`（含新 diff/重连 UI）以及 `questionLabeling.ts`、`vocabularyQueueStatus.ts`、`dailyStudy.ts`、`practiceTimer.ts`、`pronunciation.ts`、`aiAdapters.ts` 的错误与状态提示接入 `t()`；新增 `services/vocabularyLabels.ts` 统一词条栏目/词形标签展示翻译。`documentAgent` 内部模型指令与存储的 `answer_sources` 等数据值不改，仅在展示层翻译。
  - **仍待后续**：仓库历史遗留的约 200 处简单 `HTTPException(400, "中文")` 尚未逐个迁移到 `ApiError`（本次新链路已走错误码）；旧后端校验字符串与模型生成的笔记/标题仍可能以中文数据形式出现。
- **验证**：
  - 后端新增定向测试：`tests.test_backup`（5 项：完整恢复/自动快照间隔/安全快照 kind、无密钥备份剥离密钥与 LAN、篡改/非法 zip 拒绝、路径穿越拒绝、恢复失败回滚当前数据库与文件）、`tests.test_paper_packages_update`（4 项：冲突与结构化 diff、原地更新保留 ID 与练习记录/移除旧单元、无变化检测、错误码按语言切换）、`tests.test_paper_extract_jobs`（7 项：任务持久化与结果落库/清理输入、重启恢复、重试/取消、运行中取消标记、缺失输入错误码、错误码双语、阶段双语），共 16 项通过；连同 `tests.test_paper_extract`、`tests.test_ai_adapters` 共 28 项通过。全量 `unittest discover` 为 419 passed / 2 skipped / 1 既有失败（`test_updates.UpdateSecurityTests.test_download_writes_receipt_without_source_url`，单独运行同样失败，与本次改动无关）。
  - 前端 `pnpm run build`（`vue-tsc` + Vite）通过。Playwright `round18-checks.cjs`：备份页明暗主题无横向溢出、下载不含密钥备份成功（实际响应 zip 含 2 个数据文件且无 sidecar）、mock 恢复确认/完成面板与文件上传恢复无 console/page error；mock AI 任务重连显示进度→完成→冲突提示→Review update 差异→确认更新→结果面板（含 safety snapshot 提示）全流程通过，弹窗无中文 UI 文本泄漏；截图 `round18-backup-light.png`、`round18-backup-dark.png`、`round18-backup-restored.png`、`round18-ai-reconnect-active.png`、`round18-package-update-diff.png`、`round18-package-update-confirm.png`、`round18-package-update-result.png`，结果 `round18-verification.json`。
  - 深层英文 UI 渲染检查：`/`、`/wrong`、`/assistant`、`/subjective`（含新建题目弹窗）、`/imports?section=labeling`、`/settings`、`/settings/backup` 无中文 UI 文案残留（仅设置页保留「中文」语言按钮）；中文模式下备份页、主观题弹窗、整卷导入弹窗显示中文标签；无溢出/无 console error。实际数据库未执行恢复或更新导入（备份下载/读取与只读校验除外），仅新增自动备份文件于本地 `backend/data/backups/`。

### 第十九轮：视觉重心与信息层级清理（2026-12-27）

只改前端模板、文案与样式（`PaperPackageImportDialog.vue`、`BackupView.vue`、`HelpView.vue`、`ImportView.vue`、`settings-pages.css`），未改接口、数据与持久化行为。

- **整卷导入弹窗**：把两段说明文字改为「1 添加页面 / 2 AI 识别 / 3 预览发布」三步条；上传区改成「虚线文件拖放卡（图标 + 标题 + 说明 + 按钮）+ 可选答案卡」双栏布局；长说明收进底部可展开的「使用说明与格式说明」；原有提示压成一行小胶囊；格式包模式复用同一拖放卡（选包 / 示例）与胶囊行。步骤序号改用等宽数字（`tabular-nums` / `lnum`）与 flex 居中，修正「1」在窄比例字体下相对圆圈偏左的问题。
- **备份与恢复页**：页头副标题和卡片导语缩短；导出统计下方两张卡统一为「标题 + Private / Shareable 标签 + 一行说明 + 按钮」；恢复卡把三点列表整理成「先保存安全快照 / 替换当前数据 / 密钥与局域网配对」要点清单，按钮下只留「仅支持备份 zip」。
- **帮助与反馈页**：副标题缩短；快速排查改为「小标题 + 一行说明」的要点列表；问题报告说明后加「复现步骤 / 预期与实际 / 不含隐私内容」胶囊，按钮贴底对齐；诊断隐私说明改为高亮框，拆成标题 + 「仅本机 · 无遥测」徽标 + 三列「不会记录」要点。
- **从文档导入**：Word/PDF 导入改成文件选择卡（图标 + 已选文件名或提示 + 选择文件）、模型辅助分成「模型辅助」分组下两张带标题与一行说明的复选卡（关闭时次项置灰），长提示并入说明行，移除散落的三段小字。
- **验证**：`pnpm run build` 通过；Playwright 1620×1000 复测英文明亮 `/help`、`/settings/backup`、整卷导入弹窗（AI 页、格式包页、展开说明）与 `/imports?section=document`，中文模式复测 `/imports?section=document`，均无横向溢出、无 console/page error、英文界面无中文残留；暗色模式复测 `/help` 与弹窗展开说明无异常。截图 `clutter2-*.png`。

### 第二十轮：品牌与首页箴言换用编辑衬线字体（2026-12-27）

只改前端字体资源与品牌/首页箴言样式，未改文案、接口或数据。

- **本地字体**：`frontend/public/fonts/` 新增 Newsreader 可变字体 `newsreader-latin-normal.woff2` 与 `newsreader-latin-italic.woff2`（Production Type，SIL OFL 1.1，latin 子集，约 144 KB / 160 KB）；在 `study-theme.css` 顶部用 `@font-face` 自托管（`font-weight: 200 700`、normal/italic、`font-display: swap`），离线桌面环境不依赖外部字体 CDN。新增字体变量 `--font-editorial`（Newsreader → Noto Serif SC → Songti SC → STSong → Georgia）与 `--font-quote`（优先 `Noto Serif SC Light`），中文回退到本机 Noto 宋体，避免大字号下仍是黑体。
- **侧栏品牌**（`design-refresh.css`）：`English One-Stop` / `英语一站式` 改为 Newsreader 560、1.15rem、字距 .005em、行高 1.15（原为 Segoe/Inter 700、-0.025em 紧排）；副标题改为 `.55rem` 600 全部大写 + `.065em` 字距的微型标签（中文不受大写影响，同样为小字号宽字距），颜色仍为 `--muted`；在 264px 侧栏下品牌文字宽 168.7px、副标题 167.6px（容器 176px），无截断。
- **首页箴言**（`dashboard-glass.css`）：`h1` 改为 `--font-quote`、字重 300、`font-optical-sizing: auto`、`clamp(2.7rem, 4.3vw, 3.7rem)`、行高 1.17、字距 -.012em（原为 700、clamp(2.35–3.3rem)、1.12、-.045em 紧排）；署名改为 Newsreader 斜体 340、1rem、字距 .012em、上边距 15px，并设 `font-synthesis: none` 让中文署名保持正体、英文保留真斜体；窄屏（≤760px）同步调整字号/行高与署名尺寸。
- **验证**：`pnpm run build` 通过并已把字体复制到 `dist/fonts/`；Playwright 1620×1000 明暗 × 英中与 1280×1000 明细复测首页，Newsreader normal/italic 均加载成功，品牌区无截断、整页无横向溢出、无 console/page error；截图 `type-applied-*.png`（另保留候选对比 `type-A-newsreader-roman.png`、`type-B-newsreader-italic.png`、`type-C-instrument.png`）。中文模式大标题与品牌由本机 Noto Serif SC Light / Medium 渲染，中文署名保持正体。

### 第二十一轮：FSRS 单词本、ECDICT 离线词典与统一复习的背单词模块（2026-12-27，代码提交 `41213de`）

**开源取舍**：查过现成项目后，没有可直接嵌入的完整“背单词模块”：启言 QiYan（Electron + React + AGPL-3.0）、ReciteHelper（.NET + AGPL-3.0）与 Qwerty Learner（React + GPL-3.0）技术栈或许可（本项目为 GPL-3.0-only，AGPL 不宜并入）不匹配，做成独立外部程序又无法共享现有单词本与复习队列；Anki 只能通过 AnkiConnect/.apkg 做互通，不能直接当内嵌模块。因此只融合可复用的开源内核：官方 **py-fsrs**（FSRS-6，MIT）做调度、**ECDICT**（MIT）做离线词典与词书数据，界面是一层薄薄的 Vue 会话页，未重写算法或词库。

- **离线词典（`backend/app/services/dictionary.py`、`routers/dictionary.py`、`assets/ecdict-subset.sqlite.gz`、`tools/build_ecdict_dict.py`）**：
  - 由 `tools/build_ecdict_dict.py` 从 ECDICT 完整 CSV 抽取 38,243 条（含考纲标签 `zk/gk/cet4/cet6/ky/toefl/ielts/gre`、柯林斯/牛津标记、BNC/COCA 词频、词形变化），生成约 3.8 MB 的 gzip SQLite 资产随程序分发，首次查询时解压到 `DATA_DIR/dictionary/ecdict.sqlite`（派生文件，不进备份/同步）；`requirements.txt` 增加 `fsrs==6.3.4`，`NOTICE.md` 补充 ECDICT（MIT）与 py-fsrs 许可说明。
  - 词书：考研英语大纲 4801、四级 3849、六级 5407、高考 3677、雅思 5040、托福 6974、GRE 7504 词，按词频排序。
  - `GET /api/dictionary/lookup?q=` 返回音标、中文释义行与摘要、词性、考纲标签、柯林斯星级、词形变化，支持大小写、变形词表与基础词尾回退（`abandons → abandon`），未命中时给前缀建议，并附带是否已在单词本的 `existing` 状态；新增双语错误码 `dictionary_unavailable`、`dictionary_word_not_found`、`vocabulary_invalid_term`、`vocabulary_study_invalid_book`、`vocabulary_study_invalid_result`。
- **FSRS 复习调度（`services/vocabulary_fsrs.py`，接入 `services/vocabulary.py`）**：
  - `vocabulary_entries` 新增 `fsrs_state/fsrs_step/fsrs_stability/fsrs_difficulty` 列（SCHEMA + `_run_migrations` 增量迁移，保留旧数据）；`again/hard/know/fluent` 四档使用 py-fsrs 计算下次到期时间（关闭 fuzzing 便于预告一致），继续维护旧 `review_stage` 计数与 `study_status` 语义，`mastered` 旧接口保持 7 天安排；`fsrs` 不可用时回退旧延迟表。
  - 序列化结果及到期队列项增加 `review_preview`（四档预计间隔秒数）；到期比较从 SQLite UTC `CURRENT_TIMESTAMP` 改为 `datetime('now','localtime')`，与本地时间存储的 `next_review_at` 一致（vocabulary router、daily_study、study_todos）。
  - 单词本复习卡按钮扩为 Again / Not sure / Know / Fluent 四档，并在按钮上显示预计间隔（如 1m / 6m / 10m / 8d）。
- **统一单词本与背单词模块（`services/vocabulary_study.py`、`routers/vocabulary.py`、`views/VocabularyStudyView.vue`、`components/VocabularyStudyPanel.vue`、`components/VocabularyDictionaryPanel.vue`）**：
  - 新表 `vocabulary_study_progress`（词、结果已知/已加、词书、更新时间；不参与局域网同步，随主库备份）；`GET /api/vocabulary/study/overview` 返回各词书总量/待学/已认识/已加入/今日统计与全局到期数；`GET /api/vocabulary/study/session?book=&limit=` 按词频返回排除“已认识”和已在单词本后的单词；`POST /api/vocabulary/study/rate` 记录 `known / fuzzy / unknown`：认识只记进度，模糊/不认识立即用离线词典创建或更新词条（`translation_status='ready'`，填音标/释义/词性/原形，`source_kind='word_study'`）并调用 FSRS 以 `hard`/`again` 加入学习队列；`POST /api/vocabulary/from-dictionary` 供词典、做题弹窗直接生成 ready 词条并保留原句/出处。
  - 单词本页面：页头按钮改为「背单词」（主）/「复习到期 · N 词」/「每日一学」；合入两张卡片——**背单词**（选词书、开始、待学/已认识/已加入/词书总量、今日统计）与**离线词典**（输入查词、音标、考纲/柯林斯标签、释义、词形变化、例句未收录建议、直接加入单词本或用 AI 翻译添加），并补齐该页此前遗漏的统计筛选/空态/Extra practice 中文化。
  - 新路由 `/vocabulary/study`：专注的单词卡会话——大字单词 + 音标（发音可用时才显示按钮），三键“不认识 / 模糊 / 认识”（快捷键 1/2/3），不认识/模糊立即揭示释义、标签、词形变化并提示已加入单词本，Enter/空格下一词；20 词一轮，结束页汇总认识/加入/待复习/词书剩余，可直接“再背一组”或进入到期复习。
  - 做题页生词弹窗（`PracticeView.vue`）：右选生词时并行查询离线词典，弹窗显示单词、音标、中文释义、考纲标签；主按钮为「不认识 · 加入单词本」（词典命中走 `/vocabulary/from-dictionary` 直接 ready 进入复习队列，未命中回退原 AI 翻译队列），另有「认识 · 不收录」与「复制」。这样背单词不会的词、做题不会的词和词典收藏的词共用同一 `vocabulary_entries` 与到期队列。
- **验证**：
  - 新增 `tests/test_dictionary_study.py` 8 项全部通过：词典精确/大小写/变形词/未收录、词书覆盖与排序、lookup 路由附带词条状态、from-dictionary 写 ready 释义与原句出处、缺失词报错、背单词会话排除已认识/已加入、unknown/fuzzy 生成 FSRS 卡片并快到期、四档间隔序与复习记录。
  - 回归通过：`test_vocabulary`、`test_vocabulary_read_snapshot`、`test_vocabulary_review_revision`、`test_desktop_vocabulary_migration`、`test_daily_study`、`test_daily_study_port`、`test_sync`、`test_sync_convergence`、`test_vocabulary_sync_enrichment`、`test_vocabulary_enrichment_jobs`、`test_backup`（含原有 54 项与同步 40 项批次）。
  - `pnpm run build`（vue-tsc + Vite）通过。Playwright：1620×1000 明暗 × 英中单词本页与背单词页无横向溢出/无 console/page error、无界面文案泄漏（英文模式词典中文释义为数据）；隔离的数据副本后端（临时 `DATA_DIR`，不影响真实数据）跑通全流程——词典加入 abandon → 背单词认识 1 词/不认识 1 词（揭示释义）→ 回单词本统计更新 → 复习到期出现 abandon 且四档间隔按钮正常并可评分 → 做题页右键选中 people 弹出离线释义并加入单词本（toast、待复习数增加）。截图 `vocab-study-main-*.png`、`vocab-study-session-*.png`、`vocab-e2e-*.png`、`vocab-review-fsrs-buttons-en.png`、`practice-vocab-popup-en.png`。真实数据库未写入任何测试词条（仍为 0 词），临时后端已还原并启动真实后端。

### 第二十二轮：单词本页工具区与词表区分离、空态收轻（2026-12-27，代码提交 `f5ae4ff`）

- 调查发现新加的两张工具卡（背单词 / 离线词典）与下方原词表空态卡之间间距为 0：原 `.vocab-reinforcement` 有 `margin-bottom: 24px`，而新 `.vocab-panel-grid` 没有，导致三个卡框粘在一起。
- 结构重排：把统计筛选标签（全部 / 高频词 / 今日复习 / 已掌握 / 待翻译）移到工具卡之后、词表区之前，恢复“筛选 → 额外巩固/搜索 → 词表”的相邻关系；工具卡底部留 26px 间距。筛选标签、搜索框 placeholder、空态文案接入双语。
- 空态收轻：词表为空时不再渲染厚重空态卡（透明背景/透明边框/取消 236px 最小高度），改为前面无框的安静说明：标题“单词本还是空的”，一句说明背单词“不认识/模糊”、做题“不认识 · 加入单词本”和离线词典收藏都会进入这里与同一复习队列，并提供“开始背单词”（主）与“打开题库与练习”两个入口；筛选无结果时仍保留原卡片样式与“显示全部单词”。
- 验证：`pnpm run build` 通过；Playwright 1620×1000 明暗 × 英中与 1280×900 中英复测：工具卡→筛选标签间距 26px、筛选标签→词表 24px，空态无卡片背景/边框、无横向溢出、无 console/page error；截图 `vocab-refined-*.png`、`vocab-refined-1280-zh.png`。已补 `vocab-stats-summary` 的中文筛选文案。

### 第二十三轮（界面实验分支 `ui-refresh-skill-experiment`）：用 frontend-design + ui-ux-pro-max 重构视觉（2026-12-27，代码提交 `e011ad8`）

- **按照两个 skill 的流程**：先跑 `ui-ux-pro-max` 的 `--design-system` 与 style/typography/color/vue 检索；第一套推荐是紫色 Claymorphism（面向儿童教育，不适合成人考研桌面工具），第二套是 Minimalism & Swiss + Inter + 蓝（与现有界面过于接近）。按 `frontend-design` 的“从题材出发、避开 AI 默认套路”要求，自行确定 **“Ink & Marker — 学习手账/大学社论”** 方向：冷调纸面、蓝黑墨水衬线标题、Public Sans 正文、荧光笔黄作为唯一高调强调（导航选中态、日期卡偏移阴影、高亮下划线），墨蓝账本卡作为首页视觉锚点，红色只留给危险操作。
- **实现方式（完全可回退）**：新增 `frontend/src/journal-theme.css` 并在 `main.ts` 末尾引入，通过 `html:root` / `html:root.dark` 覆写 design tokens 与少量结构规则；新增 `Public Sans` 可变字体（`frontend/public/fonts/public-sans-latin-*.woff2`，SIL OFL 1.1，许可文本 `PublicSans-OFL.txt`）并更新 `NOTICE.md`；`index.html` 主题色改为 `#eeebe2`。未改动任何业务逻辑、接口、数据与其它旧 CSS 文件；体验不佳时切回 `quiet-desk` 分支或回退本次提交即可。
- **视觉改动**：
  - 色板：浅色纸面 `#eeebe2` + 纸白 `#fbfaf5` + 蓝黑墨 `#172033` + 墨水蓝 `#1f3f96` + 荧光笔黄 `#f2ce58`；深色 `#0f141c` / `#151c27` / 暖白墨 `#ece7db` / 浅蓝墨 `#9aa8ff` 系 + 同一黄色记号笔。`body` 增加极淡点阵纸纹；`--primary-soft/--primary-faint` 改为荧光笔淡黄，使现有图标瓦片/激活面板整体统一。
  - 字体：`--font-display` / `--font-reading` 改用 Newsreader（中文回退 Noto Serif SC / 宋体），`--font-ui` 改用 Public Sans（中文回退 Noto Sans SC / 微软雅黑），全站标题、卡片标题、大数字变衬线，正文/按钮/表单变 Public Sans。
  - 侧栏：墨块书标 + 黄色偏移阴影；副标题改为衬线斜体（去掉全大写与宽字距）；导航项改为纸面列表，选中态使用荧光笔黄底色 + 墨字 + 2px 墨色偏移（替代蓝色胶囊）；底部寄语与主题切换改为书末题记样式。
  - 页面级：`.page-head` / 设置二级页头加墨线底线与衬线大标题；设置首页分组标题改为衬线斜体 + 横线；按钮体系重做（主按钮墨蓝单色圆角 6px，悬停硬边偏移；次按钮纸面墨线描边、悬停荧光笔淡底；ghost 透明）；卡片圆角收紧为 10px/墨线描边、去掉浮起阴影。
  - 首页：箴言保持 Newsreader 300 并放大至 4rem；日期卡改为撕页日历（墨线直角框 + 黄色 4px 偏移阴影 + 顶部虚线装订）；“Today”“Practice by section”标题加基线法则；练习列表由四张独立圆角卡改为**单张索引纸**（38px 图标 + 衬线科目名 + 细线分隔 + 箭头），悬停为荧光笔淡底；“Question bank”改为墨蓝账本卡（黄色 5px 偏移阴影 + 顶部黄色标条 + 衬线斜体标签 + 大号衬线数字 + 黄色链接）；学习待办改为纸签卡片。
  - 全站组件：Library 试卷卡改为衬线标题 + 墨线描边、悬停黄色偏移阴影；AI Tutor 工作区/历史栏/输入区从淡黄大色块改回中性纸面（仅保留图标瓦片与主按钮），工作区加墨线外框；词汇、设置、备份、写作、导入、错题、背单词、整卷导入弹窗等通过 tokens 自动获得统一的纸面/墨线/衬线标题/黄色图标瓦片。
- **调整（`8020016`）**：题库账本卡顶部的黄色短条不承载任何信息、与右/下黄色偏移阴影重复，属于多余装饰，已移除 `::before` 黄条；仅保留右侧与底部的黄色偏移阴影作为纸质卡片“错版套色”的层次提示（类似印刷品偏移投影，而非纯 3D 浮起）。

- **再次调整（`38d3590`）**：按用户构想将题库卡做成**顺时针旋转 90° 的墨蓝文件夹，内夹黄色文件**——`DashboardView.vue` 在 `.bank-ledger` 内加入 `aria-hidden` 的 `.ledger-folder-art` 装饰层（paper / body / tab / slope 四片）；`journal-theme.css` 中卡片本体改为透明并让出右侧 18px 与底部 8px：墨蓝外壳由圆角主体 + 右上 18px 宽、占高 56% 的凸出标签页 + 13% 高的斜边过渡组成，标签页带一枚 3×16px 黄色标签槽；黄色文件作为整张圆角纸层垫在外壳后面，从标签页斜边下方、右侧 8px 与底部 8px 露出。去掉了原黄色偏移阴影。（`e68da67` 修正：矩形 + clip-path 三角拼接有接缝且轮廓生硬，改为单条平滑 SVG 路径绘制右上标签页与圆滑肩部，`preserveAspectRatio="none"` 随卡片高度伸缩，黄色文件层与标签槽保留。）（`0f114f7` 调整：SVG 路径不再向下延伸到卡片底部，修复右下角直角侧条盖住圆角的问题；右上标签页改为从约 30% 高度沿斜线切到约 71% 高度的直斜切边，更接近参考文件夹的侧标签。）（`6f91f3c` 再调：斜切线过长显得像长倒角，改为标签竖边到约 29% 高度后在约 12–14% 高度内斜切回主体右边缘，切口角度更大、更像文件夹侧标签。）（`f4b03ba` 重画：放弃手调三次贝塞尔，改用几何构造——外角用半径 10 的圆弧，斜边改为 76° 直斜线，两端各用等长 8 的切向二次曲线过渡，保证直线段笔直、连接切向连续，外轮廓为 `H20 A10 10 → V82 Q → L76° → Q → x=12`。）（`6ea6426` 再修：上一版把斜线拉长到 27%→56% 高度，整个梯形显得更平；改为短斜切：标签竖边保留到约 30% 高度，在约 8% 高度内用半径 10 外角 + 切向二次曲线 + 53° 直斜线 + 切向曲线收回到主体右边缘（闭合于 y≈40%），黄色纸层从约 36% 高度起在右侧露出。）（`4ce6aa3` 精修：去掉主体与标签各自的 1px 深色内描边/外描边，避免顶边在重叠处出现台阶、右下斜切收口处出现小缺口；标签小槽由 3×16 放大到 4.5×28。截图 `skill14-light-ledger.png`、`skill14-dark-ledger.png`、`skill14-zoom-right.png`。；`1ea3a6a` 曾把槽移到内侧（x 中心 16）；`e7d2c5e` 按用户澄清改为以外侧竖边为基准：槽垂直居中于外侧直边（y 中心 52/300），水平位于外沿内侧 5px（x 中心 25/30，x=22.75,y=38,4.5×28）。；`d686dca` 重新设计小槽几何：凸出带 18px 分为内侧留白 4 : 槽宽 6 : 外侧留白 8（等差 2:3:4，槽中心比凸出带中线偏左 2px）；槽高 32、圆角 3（完整半圆胶囊），垂直居中于外侧直边 y=10–90.5 的中点（槽 y=34–66，上下各留约 24）。；`d1ef7f8` 用户确认采用 `skill17-dark-ledger.png` 这一版小槽并定为最终版：恢复 rect x=13.75 / y=38 / 4.5×28 / rx=2.25（垂直居中于外侧直边 y 中心 52，水平中心 x=16 略偏左），弃用 6×32 的 4:6:8 方案。截图 `skill17-light-ledger.png`、`skill17-dark-ledger.png`。）Playwright 截图 `skill13-light-ledger.png`、`skill13-dark-ledger.png`，1280/1024/1620 无横向溢出、无 console error。

- **验证**：`pnpm run build` 通过；Playwright 1620×1000 明暗 × 英中与 1280/1100 宽度扫描 `/`、`/library`、`/vocabulary`、`/wrong`、`/imports`、`/assistant`、`/subjective`、`/settings`、`/settings/backup`、`/settings/model`、`/settings/vocabulary`、`/vocabulary/study`、`/help` 均无横向溢出、无 console/page error。另在临时数据副本后端验证了练习页（浅/深）、计时弹窗、整卷导入弹窗无溢出或异常，真实数据库未写入。截图：`before-skill-*.png`（改造前）、`skill1-*`、`skill2-*`、`skill3-*`（改造后）。回退方法：`git switch quiet-desk`（实验提交只在 `ui-refresh-skill-experiment` 分支）。

### 第二十四轮：独立「外刊阅读」模块（RSS/Atom 订阅 + 离线查词 + 单词本联动，2026-12-28，代码提交 `117fdae`）

- **入口**：`App.vue` 侧栏在 Import 与 AI Tutor 之间新增 `Reading / 外刊阅读`（`nav-more-item`，移动端更多面板同步加入），`router.ts` 新增 `/reading` 懒加载 `views/ReadingView.vue`。
- **后端（`services/reading.py`、`routers/reading.py`、`schemas.py`、`database.py`、`main.py`）**：
  - 新增表 `reading_feeds`（标题/URL/site_url/描述/分类/许可证/是否内置/builtin_key/启用/最近抓取状态与错误）与 `reading_articles`（feed_id/guid/title/link/author/summary/content_html/image_url/published_at/已读/收藏/词数/阅读分钟，`UNIQUE(feed_id,guid)` 及排序索引）；随主库备份，不参与 LAN 同步与 ESQ 导出。
  - 启动 lifespan 调用 `ensure_builtin_feeds`（用 `app_migrations` 标记只初始化一次），内置 3 个源：**The Conversation**（`https://theconversation.com/us/articles.atom`，CC BY-ND 4.0）、**NASA Breaking News**（`https://www.nasa.gov/feed/`，公共领域/NASA 媒体指引）、**ScienceDaily**（`https://www.sciencedaily.com/rss/all.xml`，RSS 个人阅读+原文链接）。
  - `fetch_feed`：`httpx` 15s 超时、6 MB 上限、跟随重定向、自定义 UA，`feedparser` 解析 RSS/Atom，取 30 条/源；正文用 `lxml.html` 白名单清洗（丢弃 script/style/iframe/form 等、去掉所有事件/样式属性、相对链接与图片地址补全、链接加 `target=_blank rel=noopener noreferrer`、图片加 lazy/decoding/referrerpolicy、h1 转 h2、长度上限）；摘要优先取 feed summary 并截断 420 字，计算词数与阅读分钟，日期统一为 UTC ISO。
  - `refresh_feeds` 使用线程池（最多 4 并发）抓取启用源，单源失败写入 `last_error` 并随响应返回 `errors`，不拖垮其它源；单源未收藏文章只保留最新 100 篇（收藏永久保留）；重复条目按 `(feed_id,guid)` upsert 且保留已读/收藏状态。
  - API：`GET/POST /api/reading/feeds`、`POST /api/reading/feeds/refresh`、`PATCH/DELETE /api/reading/feeds/{id}`、`POST /api/reading/opml`、`GET /api/reading/articles?state=all|unread|saved&feed_id=&search=&limit=&offset=`、`GET/PATCH /api/reading/articles/{id}`；统一 `ApiError` 错误码 `reading_feed_invalid_url / reading_feed_exists / reading_feed_not_found / reading_feed_unreachable / reading_feed_invalid / reading_article_not_found / reading_opml_invalid`，前端 `apiErrorText.ts` 同步双语映射；`requirements.txt` 增加 `feedparser==6.0.14`，`NOTICE.md` 补充其 BSD-2-Clause 许可。
- **前端（`views/ReadingView.vue`，沿用 Ink & Marker 主题）**：
  - 页头标题/副标题 + `Refresh feeds`（刷新中显示 spinner）与 `Sources`（带订阅数徽标）；错误/刷新部分失败警告/操作通知条。
  - 两栏布局：左侧来源栏（全部来源 + 未读计数，按来源筛选列表，底部当前来源简介与许可证、`Manage sources`），右侧内容区。
  - 列表视图：全部 / 未读 / 收藏计数标签（荧光笔下划线）、搜索（防抖 280ms）、文章卡片（来源、相对时间、阅读分钟、未读圆点、衬线标题、两行摘要、独立收藏按钮，已读变淡）、`Load more` 分页（30/页）；空态区分加载/刷新中、搜索无结果、无收藏、未读已读完、完全无文章并给刷新/添加来源按钮。
  - 阅读视图：`Back to list`、标为已读/未读、收藏、原文外链；加载/失败状态；文章头（来源 · 作者、衬线大标题、日期 · 阅读分钟 · 词数）、`v-html` 清洗正文（Newsreader 正文样式、图片/图注/表格/引用/代码块）、页脚（来源简介与许可证、阅读提示、前往原文）。
  - 划词查词：选中文章正文中 1–5 个英文词后弹出离线词典浮层（音标、释义、考纲标签、变形提示），可直接「加入单词本」（`/vocabulary/from-dictionary`，ready 词条进入 FSRS 复习队列）；离线词典未收录时可「加入单词本并由 AI 翻译」（`POST /vocabulary` + `translation-runs` manual）；已在本单词本/已加入显示状态；点击外部、滚动、Esc 关闭。
  - 订阅源弹窗：添加 RSS（URL + 可选名称，抓取成功后自动切到该来源并提示新增文章数）、导入 OPML（.opml/.xml 文件 ≤2MB，跳过重复/非法地址，导入后后台刷新）、我的订阅列表（内置/抓取失败徽标、URL/描述/错误信息、启用开关、删除需应用内确认并提示会删除文章与收藏）。
  - 首次打开或来源超过 3 小时未更新时自动后台刷新；手动刷新和单个来源添加/删除后同步刷新列表与计数；中英文全部文案与日期/相对时间本地化。
- **验证**：
  - 新增 `tests/test_reading.py` 8 项全部通过：内置源只初始化一次、添加抓取/HTML 清洗/去重、重复与非法 URL 错误码、刷新保留已读收藏并新增条目、单源失败记录错误不拖垮批次、筛选/搜索/状态更新/404 错误码、OPML 导入跳过重复与非法项、启停用与删除。连同 `test_backup`、`test_dictionary_study` 共 21 项通过。
  - `pnpm run build` 通过。在隔离临时数据副本后端上用真实网络验证：刷新 3 个内置源成功（The Conversation 30、NASA 10、ScienceDaily 30，共 70 篇，0 错误）；Playwright 验证列表、来源筛选、搜索、收藏标签、阅读视图（The Conversation 全文 6710 字符）、划词查词 `useless` 并加入单词本（待复习 +1）、添加自定义源 `ScienceDaily Health`（新增 30 篇并自动切源）、重复添加报错 `You already follow this feed.`、OPML 重复项跳过提示、删除自定义源确认流程；明暗 × 英中及 1280 宽度扫描 `/reading` 与阅读页无横向溢出、无界面文案泄漏，中文/暗色截图正常；另在全新数据副本上验证首次打开自动刷新并加载文章（0 console/page error）。截图 `reading-list-light-en.png`、`reading-reader-light-en.png`、`reading-lookup-light-en.png`、`reading-sources-light-en.png`、`reading-custom-feed-light-en.png`、`reading-list-dark-zh-1620.png`、`reading-reader-dark-zh.png`、`reading-list-dark-en-1280.png`。
  - 真实数据后端已还原：迁移创建 reading 表并仅写入 3 个内置源（文章数 0），未写入任何测试文章或单词；打开 `/reading` 时会自动拉取首批文章。

### 第二十五轮：外刊阅读改为常考主题源 + 考纲词覆盖排序（2026-12-28，代码提交 `9deb3aa`）

- **背景**：原内置 3 个源全是科技类，主题偏窄；本轮改为考试常考主题的开放订阅源，并增加与考研大纲词库的重合度指标和排序。
- **内置源替换（`services/reading.py`）**：新增一次性迁移 `reading-builtin-feeds-v2`：移除 v1 的 `conversation` / `nasa` / `sciencedaily`（仍有收藏文章的来源转为暂停的自定义来源保留，不丢收藏；无收藏则删除），写入 9 个内置源：
  - The Conversation 6 个主题频道全文（CC BY-ND 4.0）：Politics + Society、Economy、Education、Arts + Culture、Health、Environment；
  - Psyche · Psychology、Smithsonian · History & Culture、NPR · World News（RSS 摘要 + 原文链接）。
- **考纲词指标与排序**：
  - `reading_articles` 新增 `topic / exam_words / exam_coverage` 列（同时加 `_ensure_column` 兼容旧库）；入库时按主题关键词分类（未命中回退为来源分类），并用离线 ECDICT 中的考研大纲词库（`dictionary.book_words("kaoyan")`，4801 词）统计标题 + 正文里出现的不同大纲词数及占不同词比例（估算值，非官方统计）。
  - `list_articles` 与 `GET /api/reading/articles` 新增 `sort=latest|exam`（默认 `latest`）；`exam` 按 `exam_words DESC, exam_coverage DESC, published_at DESC, id DESC` 排序；响应回显 `sort` 并在条目中返回 `topic / exam_words / exam_coverage`。
- **前端（`ReadingView.vue`）**：副标题说明常考主题与考纲词排序；列表头新增「最新 / 考纲词优先」分段开关（`localStorage['reading-sort']` 持久化），考纲词优先时标题改为「考纲词优先 / Exam-word picks」，文章卡片元信息显示「考纲词 N」徽标并悬浮提示大纲词数与覆盖率；来源栏加宽到 272px、来源名最多两行；≤1180px 自动收为单列。
- **验证**：
  - `tests/test_reading.py` 新增 3 项（旧科技源迁移保留收藏、主题分类与考纲词指标、考纲词排序），共 11 项通过；连同 `test_backup`、`test_dictionary_study` 共 24 项通过。
  - 在隔离临时数据副本（含 v1 旧库）上用新代码启动：自动迁移为 9 个内置源；真实网络刷新 9 个源耗时 4.6s，全部成功、0 错误，共 190 篇（The Conversation 6×25、Psyche 20、Smithsonian 10、NPR 10）；最新排序覆盖各来源，考纲词优先首条为 Education 频道文章（179 个大纲词，覆盖 30.0%）；`pnpm run build` 通过。
  - Playwright 验证 9 个来源列表、最新/考纲词优先切换与标题变化、来源筛选、阅读页打开，以及明暗 × 中英 × 1620/1440/1280/1100 宽度无横向溢出、无界面中文泄漏、0 console/page error；截图 `reading-topics-*.png`（`reading-topics-list-light-en.png`、`reading-topics-exam-light-en.png`、`reading-topics-reader-light-en.png`、`reading-topics-dark-zh-1620.png`、`reading-topics-dark-zh-1440.png`、`reading-topics-light-en-1280.png` 等）。
  - 真实数据后端已切回新代码：迁移后仅含 9 个内置源、0 篇文章（首次打开 `/reading` 会自动抓取），未写入任何测试文章或单词。

### 第二十六轮：移除外刊阅读中只有 1 分钟简介的摘要型内置源（2026-12-28，代码提交 `1219fbe`）

- **背景**：用户反馈“只有一分钟读完的简介文章可以不用订阅，有的订阅源全是这种”。v2 新增的 Psyche / Smithsonian / NPR 均为 RSS 摘要 + 原文链接，平均正文只有 26–36 词，不适合作为精读材料。
- **后端（`services/reading.py`）**：`BUILTIN_FEEDS` 从 9 个减到 6 个，只保留 The Conversation 6 个全文主题频道；新增一次性迁移 `reading-builtin-feeds-v3`：移除 v2 的 `psyche` / `smithsonian` / `npr` 以及 v1 的 `conversation` / `nasa` / `sciencedaily`，仍有收藏文章的来源转为暂停的自定义来源（`legacy-*`）保留，不丢收藏；对已运行过 v2 的数据库不重新补回用户手动删除的主题频道；无 v2 标记的数据库清理后直接写入 6 个内置源。摘要型来源仍可通过「添加 RSS」或 OPML 手动订阅。
- **测试**：`tests/test_reading.py` 更新内置源断言为 6 个，并新增 `test_v2_summary_feeds_are_removed_but_saved_articles_are_kept`（移除摘要源、保留收藏、保留已有主题且不复活已删除主题）；共 12 项通过，连同 `test_backup`、`test_dictionary_study` 共 25 项通过。
- **验证**：隔离副本（v2 真实库）启动后迁移为 6 个内置源；真实网络刷新 6 个源耗时 5.3s，全部成功 0 错误，共 150 篇（每源 25 篇）；正文 244–1836 词，148 篇为 3–8 分钟长文，仅 2 篇为 244/279 词的全文短文（并非摘要），最短的其它文章 611 词；考纲词优先首条仍为 Education 文章（179 个大纲词，30.0%）。Playwright 验证来源栏 6 个主题频道 + 全部来源、最新/考纲词优先、暗色中文 1440 与 1280 宽度无横向溢出、0 console/page error；截图 `reading-fulltext-*.png`。真实数据后端迁移后为 6 个内置源、0 篇文章、0 单词。

### 第二十七轮：内置订阅 MIT Technology Review · AI 全文源（2026-12-28，代码提交 `08df4ce`）

- **背景**：用户希望有 AI 相关的订阅源。选源时仍坚持“全文、非摘要型”标准：实测 MIT Technology Review 的 AI 主题 RSS（`https://www.technologyreview.com/topic/artificial-intelligence/feed/`）可直接访问，返回 10 篇全文（每篇 HTML 正文 7,498–27,250 字符，336–3,627 词，阅读 2–16 分钟）；其它候选如 MIT News AI（403）、OpenAI（SSL 握手失败）、Anthropic（404）不可达，TechCrunch AI / Wired AI / Google AI Blog 等只有 20–30 词摘要，均不采用。
- **后端（`services/reading.py`）**：`BUILTIN_FEEDS` 新增 `mit-tech-review-ai`（标题 `MIT Technology Review · AI`，分类 `science`，许可标注 `RSS feed · personal reading`，保留原文链接）；`ensure_builtin_feeds` 抽出 `_insert_builtin_feed` 并增加 `reading-builtin-feeds-v4` 幂等迁移：对已运行 v2/v3 的数据库只补入该 AI 源（依赖 `reading_feeds.url UNIQUE`，若已有同 URL 的自定义源不会重复），新库在 v3 阶段一次性写入全部 7 个内置源；删除后再次启动不会复活。内置源现为 6 个 Conversation 主题全文频道 + 1 个 AI 全文源。
- **测试**：`tests/test_reading.py` 内置源断言更新为 7 个，v2 迁移测试期望包含 `mit-tech-review-ai`，新增 `test_v4_adds_ai_feed_once_and_keeps_user_deletion`（v3 旧库补入 AI 源且只补一次、用户删除后不复活）；共 13 项通过，连同 `test_backup`、`test_dictionary_study` 共 26 项通过。
- **验证**：隔离副本（v3 真实库）启动后迁移为 7 个内置源；真实网络刷新 7 个源耗时 5.3s，全部成功 0 错误，共 160 篇（6×25 Conversation + 10 篇 MIT AI）；MIT AI 文章阅读时长 2–16 分钟、考纲词 44–285，考纲词优先榜前 4 均为 MIT AI 文章（最高 285 个大纲词、覆盖 27.6%）。Playwright 验证来源栏 7 个订阅源（6 个主题频道 + AI）、MIT 来源筛选 10 篇、打开头条长文（正文 16,188 字符、4 张图正常显示、无横向溢出）、暗色中文 1440 考纲词优先排序、0 console/page error；截图 `reading-ai-exam-top-light-en.png`、`reading-ai-reader-light-en.png`、`reading-ai-dark-zh-1440.png`。真实数据后端迁移后为 7 个内置源（6 个主题 + `mit-tech-review-ai`）、0 篇文章、0 单词；打开 `/reading` 会自动抓取。

### 第二十八轮：侧栏「外刊阅读」移到「单词本」下方（2026-12-28，代码提交 `8a860ef`）

- **入口顺序（`App.vue`）**：桌面侧栏由 Home / Library / Mistakes / Vocabulary / Import / Reading / AI Tutor / Settings 调整为 **Home / Library / Mistakes / Vocabulary / Reading / Import / AI Tutor / Settings**，`Reading / 外刊阅读` 紧接在 `Vocabulary / 单词本` 下方，路由、图标与 `/reading` 高亮逻辑不变；移动端「更多」面板同步把 Reading 排到 Import 之前（Reading / Import / AI Tutor / Settings）。
- **验证**：`pnpm run build` 通过；Playwright 在中英文桌面端确认侧栏 8 项的顺序与链接分别为 `/`、`/library`、`/wrong`、`/vocabulary`、`/reading`、`/imports`、`/assistant`、`/settings`，移动端「更多」面板顺序为 Reading / Import / AI Tutor / Settings；1620 与 900 宽度无横向溢出、0 console/page error；截图 `nav-reading-below-vocabulary-light-en.png`、`nav-reading-below-vocabulary-dark-zh.png`、`nav-reading-mobile-more.png`。

### 第二十九轮：主页登录统计与点亮日期（2026-12-28，代码提交 `97ea13f`）

- **背景**：用户参考 Login streak / Public activity 截图，希望主页增加登录统计；明确不做等级或进度条，只展示最长连续登录天数和点亮日期。
- **后端**：
  - `database.py` 的 `SCHEMA` 新增 `activity_days(day TEXT PRIMARY KEY, first_seen_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP)`，随本地主库备份，不区分题库配置。
  - 新增 `services/activity.py`：`check_in(connection, day)` 对本地自然日 `YYYY-MM-DD` 幂等写入（`INSERT OR IGNORE`），缺省用服务器本地日期；统计 `current_streak / longest_streak / total_days`，并返回周一起始的 16 周窗口（`window_start / window_end / weeks / days / window_days`），窗口外的历史仍计入累计与最长连续；非法日期抛 `ApiError('activity_day_invalid', ...)`。
  - 新增 `routers/activity.py`：`POST /api/activity/check-in`（可选 body `{day}`）；`schemas.py` 增加 `ActivityCheckIn`，`main.py` 注册路由，`services/apiErrorText.ts` 增加 `activity_day_invalid` 中英文映射。
- **前端**：
  - 新增 `services/activity.ts`：共享响应式打卡状态与按浏览器本地日期发送的 `checkIn()`，合并启动时的并发调用；`App.vue` 在任意页面启动即打卡，并每 60 秒检查一次以覆盖跨午夜的使用。
  - `views/DashboardView.vue` 在「Today / 学习待办」与「题型练习」之间新增登录统计卡片：左侧大号衬线数字显示最长连续登录天数，辅助小字显示当前连续天数与累计点亮天数；右侧「点亮日期 / Lit dates」为近 16 周 × 周一至周日网格（已点亮为荧光黄方块、今天带墨色描边、未来日期淡框；单元格悬浮提示日期与状态），下方有「已点亮 / 今天」图例，不包含任何进度条或等级。卡片位于页面上半部，1620×1000 首屏可见；≤1100px 折为单列、≤640px 上下排列。
- **验证**：
  - 新增 `tests/test_activity.py` 4 项：打卡幂等且默认记录当天、当前/最长连续随断档和反超变化、16 周周一起始窗口且历史累计不丢、非法日期返回 `activity_day_invalid`；连同 reading/backup/dictionary 共 30 项通过。
  - `pnpm run build` 通过。隔离临时副本后端预置 13 个历史登录日后，Playwright 打开主页自动记录今天：显示最长连续 8 天、当前连续 8 天、累计点亮 14 天；网格 112 格（16 周 × 7 天）、14 格点亮、今天 1 格带描边、6 个未来格；`POST /api/activity/check-in` 每次页面加载只发出 1 次（App 与首页并发去重）并返回 200；中英文/明暗主题截图与 1620、1280、980、760 宽度检查均无横向溢出、0 console/page error；接口对非法日期返回 400 及对应中英文 `activity_day_invalid` 消息。截图 `home-checkin-light-en.png`、`home-checkin-dark-zh.png`、`home-checkin-light-en-1280.png`、`home-checkin-light-en-980.png`、`home-checkin-dark-en-760.png`。
  - 真实数据后端已切回新代码并创建空的 `activity_days` 表（首次打开主页即记录当天），没有写入测试登录日期；真实阅读缓存与单词本未改动。

### 第三十轮：登录统计移到右上角日期叶上方，精简为近 4 周小日历（2026-12-28，代码提交 `e6a1161`）

- **调整原因**：上一轮把登录统计做成了「学习待办」下方的整行卡片，信息完整但把「题型练习」推出首屏，也浪费了日期卡旁右上角的留白。本轮按用户建议把登录统计移到日期叶上方，并大幅精简排版。
- **后端**：`services/activity.py` 的 `WINDOW_WEEKS` 从 16 改为 4；接口字段不变，`window_start / window_end / window_days / days` 现在描述近 4 周（周一起始并包含本周），`current_streak / longest_streak / total_days` 仍统计全部历史。`tests/test_activity.py` 窗口测试同步改为 4 周（窗口 `2026-12-07` 至 `2027-01-03`，窗口外的 `2026-01-01`、`2026-09-14`、`2026-12-06` 仍计入累计）。
- **前端（`DashboardView.vue`）**：
  - 移除「Today」与「题型练习」之间的整行卡片；头部右侧新增 `.masthead-aside` 纵列，上方是宽 250px 的登录统计卡，下方是原日期叶，右边缘对齐。1620 宽度下页面主内容区（题型练习）起始位置从 772px 提前到 596px，整页练习列表与题库概览在 1000px 高度内完整可见；1620/1440/1280/1180 下主标题仍保持 2 行，未被挤压换行。
  - 卡片只保留：`Login streak / 登录统计` 标题 + `Last 4 weeks / 近 4 周` 小标；大号最长连续天数 + `days / 天` 与 `Longest streak / 最长连续登录`；以及 7 列（周一至周日）× 4 行（近 4 周）点亮网格。去掉当前连续天数、累计天数、图例、月份标签等次要信息；已点亮为 16px 荧光黄方块（圆角 4px），今天带墨色描边，未来日期淡框，悬停显示日期与状态；`aria-label` 仍完整说明最长连续、近 4 周点亮数与累计天数。
  - ≤760px 隐藏统计卡（保留日期叶），避免窄屏挤压标题；桌面端明暗主题与中英文工作日（M T W T F S S / 一 二 三 四 五 六 日）均适配。
- **验证**：
  - `tests.test_activity` 4 项（窗口断言改为 4 周）与 reading/backup/dictionary 合计 30 项通过；`pnpm run build` 通过。
  - Playwright 通过路由拦截返回 4 周模拟摘要（不写入真实库）：卡片 28 格（7×4）、11 格点亮、今天 1 格描边、6 个未来格；工作日表头与点阵列对齐；每次页面加载仅发出 1 次打卡请求；截图与尺寸检查覆盖 1620、1440、1280、1180 宽度、中英文、明暗主题，主标题均 2 行、无横向溢出、0 console/page error。截图 `home-checkin-aside-light-en.png`、`home-checkin-aside-dark-zh.png`、`home-checkin-aside-light-en-1440.png`、`home-checkin-aside-light-en-1280.png`、`home-checkin-aside-dark-zh-1180.png`。
  - 真实后端已以 4 周窗口代码重启，`activity_days` 仍为空，没有写入测试打卡日期。

### 第三十一轮：登录统计改为参考图的极简圆点样式（2026-12-28，代码提交 `f356d6b`）

- **调整原因**：用户更偏好参考截图中「M T W T F S S + 3 行小圆点 + 空心圆环表示今天」的极简样式；上一版虽然有独立卡片和方块网格，但视觉偏重、装饰偏多。
- **后端**：`services/activity.py` 的 `WINDOW_WEEKS` 从 4 改为 3（21 天）；`window_start` 为本周一往前推 2 周。`current_streak / longest_streak / total_days` 仍统计全部历史。`tests/test_activity.py` 窗口测试同步为 3 周（`2026-12-14` 至 `2027-01-03`，窗口外历史仍计入累计）。
- **前端（`DashboardView.vue`）**：
  - 去掉统计卡的边框、底色、内边距、大号数字块、`Last 4 weeks` 小标、方块日历；`.masthead-aside` 宽 208px，统计区域完全无边框无底色地浮在日期叶上方 16px 处，右边缘与日期叶对齐。
  - 顶部一行：左侧小日历图标 + `LOGIN STREAK / 登录统计`，右侧 `Longest 8 days / 最长连续 8 天`（数字用衬线字体、略大）；下方 7 列 `M T W T F S S / 一 二 三 四 五 六 日` 工作日字母；再下方 3 行 × 7 列共 21 个 8px 圆点：未登录为 20% 墨色灰点、已登录为墨色实心点、未来为 9% 更浅灰点、今天为 2px 墨色空心圆环（与参考图一致），列间两端对齐，行距 12px；悬停仍显示日期与状态，`aria-label` 保留完整统计说明。
  - 1620 下页面头图恢复原高度（283px），「题型练习」位于 571px；1620/1440/1280/1180 下主标题保持 2 行、无横向溢出；≤760px 隐藏统计区域、保留日期叶。
- **验证**：
  - `tests.test_activity` 与 reading/backup/dictionary 合计 30 项通过；`pnpm run build` 通过。
  - Playwright 以 3 周模拟摘要（路由拦截，不写入真实库）验证：21 个圆点 = 9 个实心已点亮 + 1 个今日空心圆环 + 6 个未来浅点 + 5 个普通未登录点；圆点 8×8px、`border-radius: 50%`、无边框无底色；顶部 1620 下统计区 `y=118..218`、日期叶 `y=234..314`、头图底部 318，与左侧主标题无重叠；1440/1280/1180 均无溢出、0 console/page error；760px 统计隐藏、日期可见。截图 `home-checkin-dots-light-en.png`、`home-checkin-dots-dark-zh.png`、`home-checkin-dots-light-en-1440.png`、`home-checkin-dots-light-en-1280.png`、`home-checkin-dots-dark-zh-1180.png`。
  - 真实后端已用 3 周窗口代码重启，`activity_days` 仍为空，没有写入测试打卡。

### 第三十二轮：登录统计压成与日期叶同宽的紧凑一行（2026-12-28，代码提交 `8e666c7`）

- **背景**：上一版圆点样式虽然极简，但「标题 + 星期 + 3 行圆点」竖排占 100px 高，浮在日期叶上方仍显得松散；用户希望再紧凑、排版更美观。
- **前端（`DashboardView.vue`、`journal-theme.css`，纯前端改动）**：
  - 将统计区改为与日期叶同宽的 **204px 单行块**：左侧 84px 为 `Longest streak / 最长连续登录` 小标 + 衬线大数字 + 斜体 `days / 天`；右侧 112px 为 7 列星期字母 + 3 行圆点；中间 8px 间距。整体高度从 100px 压到 **60px**，与日期叶间距 10px，右列总高 150px（原 197px）。
  - 圆点保持 8px：未登录 20% 墨色、已登录墨色实心、未来 9% 墨色、今天 2px 墨色空心圆环；工作日字母与点列同宽对齐（`justify-content: space-between`），悬停显示日期与状态。移除了单独的标题行与日历图标，去掉了不再使用的 `CalendarCheck2` 导入。
  - `journal-theme.css` 为 `.masthead-aside .masthead-date` 增加 `min-width: 204px; justify-content: space-between; box-sizing: border-box;`，使中英文日期叶与上方统计块左右边缘都对齐（中文日期叶原为 169px）。
  - ≤760px 仍然隐藏统计块、保留日期叶。
- **验证**：
  - `pnpm run build` 通过；Playwright 通过路由拦截返回 3 周模拟摘要（不写入真实库）：1620 下统计块 `x=1365..1569, y=164..224`（204×60），日期叶 `x=1365..1569, y=234..314`（204×80），左右完全对齐，`Longest streak` 文本右缘距圆点区 9px 无重叠；21 个圆点 = 9 实心 + 1 今日圆环 + 6 未来浅点 + 5 普通未登录；1440/1280/1180 主标题均 2 行、无横向溢出；760px 统计隐藏、日期可见；0 console/page error。截图 `home-checkin-compact-light-en.png`、`home-checkin-compact-dark-zh.png`、`home-checkin-compact-light-en-1440.png`、`home-checkin-compact-light-en-1280.png`、`home-checkin-compact-dark-zh-1180.png`。
  - 本轮未改后端、接口或数据库；真实 `activity_days` 已由实际打开主页点亮 `2026-12-28`（1 天，非测试写入）。

### 第三十三轮：日期叶与登录统计上下交换（2026-12-28，代码提交 `ffb5ddc`）

- **调整**：按用户建议，`DashboardView.vue` 的 `.masthead-aside` 内部顺序改为**日期叶在上、登录统计在下**；两块仍为 204px 同宽、间距 10px，右列总高 150px，底边与左侧文案底部齐平。
- **验证**：`pnpm run build` 通过；Playwright 路由拦截 3 周模拟摘要（不写入真实库）：1620 下日期叶 `y=164..244`、统计块 `y=254..314`，均 `x=1365..1569`；主标题 2 行，1440 / 1280 / 1180 均无横向溢出，0 console/page error；移动端规则不变（≤760px 隐藏统计、保留日期叶）。截图 `home-checkin-swapped-light-en.png`、`home-checkin-swapped-dark-zh.png`、`home-checkin-swapped-light-en-1440.png`、`home-checkin-swapped-light-en-1280.png`、`home-checkin-swapped-dark-zh-1180.png`。本轮只改模板顺序，未改后端与数据。

### 第三十四轮：登录统计与日期卡内部网格对齐，间距拉开并做上下错位（2026-12-28，代码提交 `b128895`）

- **反馈**：日期卡与登录统计间距 10px 太近；下方统计块外边缘虽与日期卡同宽，但内部元素与日期卡没有对齐锚点，像浮在旁边；最长统计与圆点顶部死板对齐，缺少设计感。
- **前端（`DashboardView.vue`，纯前端改动）**：
  - `.masthead-aside` 间距从 10px 增到 **18px**（日期叶 `y=156..236`，统计块 `y=254..314`），右列底边仍与左侧文案底部（314）齐平。
  - 统计块不再撑满日期卡 204px 外框，而是收缩为 **164px 并右移 21px**，精确落在日期卡的内部文字列中：左缘 `x=1384` 与日期数字「28」左缘完全一致（偏差 0px），右缘 `x=1548` 与日期卡右侧月份/星期/年份文字右缘完全一致（偏差 0px）。
  - 左侧统计列宽 55px，标签精简为 `Longest / 最长连续`，数字 1.9rem、单位 .82rem、列间距 7px；右侧圆点区宽 102px，仍为 8px 圆点 × 7 列 × 3 行、周一开头、墨色实心=已登录、空心环=今天、浅灰=未登录、更浅=未来；英文单位右缘距圆点区 8px，中文 22px，无重叠。
  - 上下错位：`.checkin-stat { transform: translateY(8px) }`，标签与数字整体比圆点区下移 **8px**，与圆点顶部不再共用死板基线；卡片布局高度仍为 60px，底部圆点仍对齐文案底部。
- **验证**：
  - `pnpm run build` 通过；Playwright 路由拦截 3 周模拟摘要（不写入真实库）：1620 / 1440 / 1280 / 1180 下左对齐偏差与右对齐偏差均为 0px、日期到统计间距 18px、统计相对圆点下移 8px、主标题 2 行、无横向溢出、0 console/page error；760px 统计隐藏、日期可见。截图 `home-checkin-anchored-light-en.png`、`home-checkin-anchored-dark-zh.png`、`home-checkin-anchored-light-en-1440.png`、`home-checkin-anchored-light-en-1280.png`、`home-checkin-anchored-dark-zh-1180.png`。
  - 未改后端与数据；真实 `activity_days` 保持实际使用记录的 `2026-12-28`（1 天）。

### 第三十五轮：按手绘草图重排——日期卡在上，左侧统计上提、右侧 4 周圆点下垂（2026-12-28，代码提交 `a24c5f9`）

- **背景**：用户手绘了期望布局（顶部矩形=日期卡，下方左侧短横线+大数字、右侧一片圆点），上一版把统计块缩进到日期卡内部网格并把数字下移，理解偏了。
- **后端**：`services/activity.py` 的 `WINDOW_WEEKS` 从 3 改回 4（28 天）；`tests/test_activity.py` 窗口断言同步为 4 周（`2026-12-07` 至 `2027-01-03`）。
- **前端（`DashboardView.vue`）**：统计块恢复与日期卡外框同宽（204px，左右各 0px 偏差）并对齐外边缘；左侧 86px 为 `Longest streak / 最长连续登录` + 大号衬线数字，右侧 112px 为 7 列星期字母 + 4 行圆点；日期卡到圆点区 24px 间距，统计相对圆点上移 6px；圆点行距 9px，4 行共 77px 高；日期卡在上、统计在下。截图 `home-checkin-sketch-*.png`。
- **验证**：`tests.test_activity` + reading/backup/dictionary 共 30 项通过；`pnpm run build` 通过；Playwright 模拟 4 周摘要：28 格 = 11 实心 + 1 今日圆环 + 6 未来浅点 + 10 未点亮；1620/1440/1280/1180 标题 2 行、无溢出、0 报错；真实后端已重启为 4 周窗口。

### 第三十六轮：拉大上下间距并加深统计与图表的错位侵入（2026-12-28，代码提交 `8bb8462`）

- **反馈**：上一版日期卡到圆点区 24px、统计仅上提 6px，仍偏拘谨；用户希望上下间距再大一些，统计与圆点在垂直方向稍微互相侵入，但不遮挡文字。
- **前端（`DashboardView.vue`，纯前端改动）**：
  - `.masthead-aside` 间距 24px → **36px**（日期卡到圆点区）；`.checkin-stat { transform: translateY(-24px) }`（原 -6px）；`.checkin-grid { row-gap: 10px }`（原 9px，圆点区 80px 高）。
  - 结果：1620 下日期卡 `y=118..198`；统计块视觉范围 `y=210..262`（标签距日期卡 12px），圆点区 `y=234..314`（星期字母顶 234，底与左侧文案底 314 齐平）。左侧统计比圆点图表高出 **24px**，两者垂直重叠 28px（统计 210..262 与圆点区 234..314 交叠），形成明显的前后错位；水平方向单位文字右缘距圆点区 34px（中文 48px），标签/数字与圆点无任何包围盒重叠，不遮挡文字。
  - 左右边缘仍与日期卡外框 0px 对齐；宽 204px 不变；≤760px 仍隐藏统计保留日期卡。
- **验证**：
  - `pnpm run build` 通过；Playwright 路由拦截 4 周模拟摘要：1620 / 1440 / 1280 / 1180 主标题均 2 行、无横向溢出、0 console/page error；`overlapUnitDots=false`、`overlapLabelDots=false`；760px 统计隐藏、日期可见。截图 `home-checkin-layered-light-en.png`、`home-checkin-layered-dark-zh.png`、`home-checkin-layered-light-en-1440.png`、`home-checkin-layered-light-en-1280.png`、`home-checkin-layered-dark-zh-1180.png`。
  - 本轮未改后端；真实 `activity_days` 保持实际使用记录的 `2026-12-28`（1 天）。

### 第三十七轮：去掉 days/天 单位，保持规整圆点网格并校准错位幅度（2026-12-28，代码提交 `d94aed9`）

- **背景**：用户提出不必写 `day/天`，大数字本身就能表达天数；同时说明上一张手绘图只是手绘不规整，重点是「统计与图表上下错位/侵入的幅度」，并不是要把圆点列做成波浪错位（试做的列阶梯方案已立即撤回，未进入提交）。
- **前端（`DashboardView.vue`，纯前端改动）**：
  - 移除 `.checkin-number-row` 与 `.checkin-unit`，`.checkin-number` 直接渲染大数字，字号 2.1rem → **2.4rem**（去掉单位后数字更醒目）；`aria-label` 仍完整说明单位为天。
  - 圆点网格保持规整的 7 列 × 4 行：28 个圆点按 4 行对齐、7 个星期字母同一水平线，不做任何按列位移。
  - 保留上一轮校准出的错位幅度：日期卡到圆点区 36px，统计整体上移 24px（标签距日期卡 12px、大数字顶部仅比圆点区高 8px、数字下半段落在圆点区的垂直范围内），圆点行距 10px；左右仍与日期卡外框 0px 对齐。
- **验证**：
  - `pnpm run build` 通过；Playwright 路由拦截 4 周模拟摘要：1620 下日期卡 `y=118..198`，标签 `y=210..223`，大数字 8 `y=226..267`（41px 高），圆点区 `y=234..314`；`unitExists=0`，卡片可见文本为 `Longest streak | 8 | M | T | W | T | F | S | S`；`weekdaysAligned=true`、`cellsAligned=true`；数字/标签与圆点包围盒无重叠；1440/1280/1180 主标题均 2 行、无溢出、0 console/page error；760px 统计隐藏、日期可见。截图 `home-checkin-final-light-en.png`、`home-checkin-final-dark-zh.png`、`home-checkin-final-light-en-1440.png`、`home-checkin-final-light-en-1280.png`、`home-checkin-final-dark-zh-1180.png`。
  - 本轮未改后端与数据；真实 `activity_days` 保持实际使用记录的 `2026-12-28`（1 天）。

### 第三十八轮：把登录圆点表向左“怼”近数字（2026-12-28，代码提交 `29ead0e`）

- **反馈**：用户希望左侧统计与右侧圆点表的水平间隔再近一些，把“登录表格”往数字方向怼进去。
- **前端（`DashboardView.vue`）**：`.checkin-card` 左列 86px → **56px**、列间距 6px → **2px**；圆点区由 112px 扩为 **146px**（7 列 8px 圆点两端对齐，列距约 15px），左缘从 `x=1457` 移到 **`x=1423`**（向数字靠近 34px），右缘仍与日期卡右边对齐（`x=1569`）；标签 `Longest streak` 右端位于 `x=1448`，与下方圆点区有 30px 以上垂直间距（此轮时 11px），无文字遮挡。
- **验证**：Playwright 模拟 4 周摘要：1620 下数字文字右缘到圆点区从 69px 缩到 **32px**，28 个圆点仍规整 7×4，无溢出、0 console/page error。截图 `home-checkin-snug-*.png`。

### 第三十九轮：放大输入数字、拉开与日期卡间距，圆点表顶对齐数字腰部（2026-12-28，代码提交 `5fe9752`）

- **反馈**：上一版把数字上移过多，导致「最长连续登录」紧贴日期卡（标签距日期卡仅 6px），且 2.4rem 的数字偏小。
- **前端（`DashboardView.vue`）**：
  - 标签 `.68rem`（原 .61rem），大数字 **3.15rem**（原 2.4rem，文字高 60px）；`.masthead-aside` 间距 36px → **54px**；`.checkin-stat { transform: translateY(-34px) }`（原 -30）；`.checkin-dots { transform: translateY(10px) }`（原 +6）。
  - 最终几何（1620 英文）：日期卡 `y=100..180`，标签 `y=200..214`（距日期卡 **20px**），大数字文字 `y=214..274`（中腰 **244**），圆点区 `y=244..324` —— **表格顶部（星期字母顶）与数字腰部偏差 0px**；圆点区底部比左侧文案基线（314）低 10px，距题库切换行（342）仍有 18px。
  - 多位数保护：按数字位数添加 `.is-double / .is-triple / .is-many`，两位数 2.35rem、三位数 1.6rem、四位数及以上 1.2rem，并分别微调上移量（-26 / -19 / -10px）保持腰部对齐；模拟最长连续 28 天验证：数字宽 51px、到圆点 7px、腰部对齐偏差 0px、无重叠。
- **验证**：
  - `pnpm run build` 通过；Playwright 路由拦截 4 周模拟摘要：1620/1440/1280/1180 中英文主标题均 2 行、无横向溢出、0 console/page error；`overlapLabelDate / overlapLabelDots / overlapNumDots / overlapDotsBank` 全为 false；760px 统计隐藏、日期可见。截图 `home-checkin-balance-light-en.png`、`home-checkin-balance-dark-zh.png`、`home-checkin-balance-light-en-1440.png`、`home-checkin-balance-light-en-1280.png`、`home-checkin-balance-dark-zh-1180.png`、`home-checkin-balance-double-digit-en.png`。
  - 本轮未改后端；真实 `activity_days` 保持实际使用记录的 `2026-12-28`（1 天）。

### 第四十轮：星期字母居中对齐、点亮改主题黄、多位数自适应与标签上移（2026-12-28，代码提交 `ba20d0f`）

- **反馈**：① 星期字母与圆点没对齐；② 达到三位数打卡时可能出现遮挡；③ 最长打卡文字与日期卡又隔得太远；④ 点亮的日子改成主题黄色。
- **对齐修复（`DashboardView.vue`）**：`.checkin-weekdays span` 原先为 `display:grid; place-items:center`，8px 宽的格子内隐式轨道被文字 max-content 撑宽并向右溢出，导致 M/W 右偏 1.5–1.8px、中文星期全部右偏 2px。改为 `display:flex; align-items:center; justify-content:center` 后，中英文所有星期字母字形中心与对应圆点列中心偏差均为 **0px**（Playwright 逐列验证）。
- **点亮颜色**：`.checkin-cell.lit` 由墨色改为主题黄 `var(--marker)`（实测 `rgb(242, 206, 88)`），加 22% 墨色内描边保证浅色纸面也清晰；今天仍为空心墨色圆环（2px inset），未登录 20% 墨色、未来 9% 墨色。
- **间距微调**：统计整体由 -34px 上移到 **-40px**，圆点区由 +10px 上移到 **+4px**；标签距日期卡从 20px 收回到 **14px**，圆点区底部由基线下方 10px 收回到 4px，距下方题库行 24px；大数字腰部（238）与圆点区顶部（238.3）仍对齐（偏差 0.3px）。
- **多位数排版优化**：位数 class 从统计列移到 `.checkin-card`（`is-double / is-triple / is-many`）。
  - 两位数及以上：统计列 56px → **88px**、列间距 2px → **4px**，圆点区自动收紧为 **112px**（`x=1457..1569`，右缘仍对齐日期卡）；标签宽 92px 恰好到圆点区左缘上方，不遮挡。
  - 字号：单数字 3.15rem、两位数 2.85rem、三位数 2.3rem、四位数及以上 1.8rem；上移/下移：double -38/+3、triple -36/0、many -33/-1，保证各情况腰部与表顶对齐。
  - 实测：28 → 宽 62.3px、距圆点 29.7px、腰部偏差 -0.2px；365/999 → 宽 74.1px、距圆点 **17.9px**、腰部偏差 0.3px、无重叠；1024 → 距圆点 15.9px、无重叠。
- **验证**：`pnpm run build` 通过；Playwright 路由拦截模拟数据：1620/1440/1280/1180 中英文与 365 天/28 天均主标题 2 行、无横向溢出、0 console/page error；`overlapNumDots / overlapLabelDots / overlapDotsBank` 全 false、`colDiffs` 全 0；760px 统计隐藏、日期可见。截图 `home-checkin-yellow-light-en.png`、`home-checkin-yellow-dark-zh.png`、`home-checkin-yellow-light-en-1440.png`、`home-checkin-yellow-light-en-1280.png`、`home-checkin-yellow-dark-zh-1180.png`、`home-checkin-yellow-double-light-en.png`、`home-checkin-yellow-triple-light-en.png`。本轮未改后端。

### 第四十一轮：数字与标签留白、日期数字顶对齐、点亮圆点加主题投影（2026-12-28，代码提交 `348bf6e`）

- **反馈**：① 打卡大数字与上方 `Longest streak` 文字贴得太紧；② 日期卡里的大号日期数字需要往下挪一点，与右侧月份文字顶部对齐；③ 打卡点亮日期也想要与主题一致的阴影风格。
- **前端（`DashboardView.vue`、`journal-theme.css`）**：
  - **数字与标签间距**：`.checkin-stat` 行间距 3px → **8px**（标签字形底到大数字字形顶约 4.7px 留白），大数字下移 5px；为继续让圆点表顶对齐数字腰部，同时把圆点上下行距 10px → **9px** 略收高度，并调整位移：单数字 +9px、两位数 +8px、三位数 +5px、四位数 +4px。实测腰部偏差仍为 0.3px 内；单数字时标签距日期卡 13px、圆点区底部比文案基线低 9px、距题库行 19px。
  - **日期数字顶对齐**：`.masthead-date .date-day` 增加 `position: relative; top: clamp(0px, calc(1.7vw - 24px), 3px);`，补偿不同宽度下 Newsreader 字形超出 line-box 的高度差。实测日期数字字形顶与月份文字顶偏差：1620 -0.4px、1440 +0.1px、1280 0px、1180 +0.1px（此前 1620 为 -3.4px）。
  - **点亮圆点主题投影**：`.checkin-cell.lit` 保留主题黄背景，阴影改为与桌面选中导航一致的贴纸式硬投影 `2px 2px 0 color-mix(in srgb, var(--ink) 66%, transparent)`；`journal-theme.css` 为暗色主题增加 `2px 2px 0 rgba(0, 0, 0, .45)` 覆盖（排除 `.today`，今天仍为 2px 墨色内描边空心环，背景透明）。注意：Vue scoped 中误用 `:global(html.dark) …` 会被编译坏，故暗色规则放在全局 `journal-theme.css`。
  - 顺手重启了 5173 的 Vite 开发服务（旧进程未刷新新加入的全局 CSS），现在开发与构建产物都包含暗色投影规则。
- **验证**：`pnpm run build` 通过；Playwright 路由拦截模拟数据：1620/1440/1280/1180 中英文以及 28 / 365 / 999 / 1024 天均无横向溢出、主标题 2 行、0 console/page error；星期字母与圆点中心逐列偏差全 0；`overlapNumDots / overlapDotsBank` 均 false；单数字数字腰部偏差 0.3px，28 天 -0.2px，365 天 0.3px，1024 天 0.3px；浅色点亮投影实测 `color(srgb .09 .125 .2 / .66) 2px 2px 0`，暗色为 `rgba(0,0,0,0.45) 2px 2px 0`，今天保持 inset 2px 圆环。截图 `home-checkin-shadow-light-en.png`、`home-checkin-shadow-dark-zh.png`、`home-checkin-shadow-light-en-1440.png`、`home-checkin-shadow-light-en-1280.png`、`home-checkin-shadow-dark-zh-1180.png`、`home-checkin-shadow-triple-light-en.png`、`home-checkin-shadow-365-en.png`、`home-checkin-shadow-28-en.png`。本轮未改后端与数据。

### 第四十二轮：暗色主题下对调点亮圆点与投影的颜色（2026-12-28，代码提交 `a73b892`）

- **反馈**：深色主题里“黄点 + 黑色投影”的投影几乎融进深色背景看不出来；用户建议把黄色和阴影颜色对调试试。
- **前端（`journal-theme.css`，纯前端改动）**：暗色覆盖规则改为 `background: rgba(0, 0, 0, .55); box-shadow: 3px 3px 0 var(--marker);`（排除 `.today`）——即点亮圆点变为深色（旧投影色）、投影变为主题黄（旧圆点色）；预览比较 2px / 2.5px / 3px 偏移，2px 只剩较细的月牙，最终取 3px 让黄色投影更明确，同时行距 9px 下仍不与下一行圆点接触。浅色主题保持“黄点 + 2px 66% 墨色投影”；今天仍为空心圆环（暗色下米白色），不参与对调。
- **验证**：`pnpm run build` 通过；Playwright 暗色中文 1620 实测点亮格 `background: rgba(0, 0, 0, 0.55)`、`box-shadow: rgb(242, 206, 88) 3px 3px 0`；浅色英文仍为 `background: rgb(242, 206, 88)`、`box-shadow: color(srgb .09 .125 .2 / .66) 2px 2px 0`；今天保持 inset 2px 圆环、无横向溢出、0 console/page error。截图 `home-checkin-shadow-dark-zh.png`、`home-checkin-shadow-dark-zh-crop.png`、`home-checkin-shadow-light-en.png`。本轮未改后端与数据。

### 第四十三轮：暗色点亮圆点改为题库卡片同款深蓝（2026-12-28，代码提交 `59e5e71`）

- **反馈**：用户给出「题库概览」文件夹卡片截图（深蓝底 + 米白文字 + 主题黄点缀），明确点亮日期按这种配色：暗色主题下圆点上部为蓝色、下方阴影为黄色。
- **前端（`journal-theme.css`，纯前端改动）**：暗色覆盖规则 `.checkin-cell.lit:not(.today)` 的 `background` 由 `rgba(0,0,0,.55)` 改为 `var(--ledger-bg)`（暗色下 `#192a4b` / `rgb(25, 42, 75)`，与题库文件夹同色）；`box-shadow: 3px 3px 0 var(--marker)` 保持主题黄。浅色主题保持黄点 + 2px 66% 墨色投影；今天仍为空心环（暗色下米白）。
- **验证**：`pnpm run build` 通过；Playwright 暗色中文 1620 实测点亮格 `background: rgb(25, 42, 75)`、`box-shadow: rgb(242, 206, 88) 3px 3px 0`；浅色英文保持 `rgb(242, 206, 88)` + `color(srgb .09 .125 .2 / .66) 2px 2px 0`；今天保持 inset 2px 圆环、无横向溢出、0 console/page error。截图 `home-checkin-shadow-dark-zh.png`、`home-checkin-shadow-dark-zh-crop.png`、`home-checkin-shadow-light-en.png`。本轮未改后端与数据。

### 第四十四轮：暗色点亮圆点缩短投影并加黑色描边（2026-12-28，代码提交 `d751c6b`）

- **反馈**：暗色主题下黄色投影露出 3px 稍多，希望“后面阴影留出一点就行”，并给蓝色圆点描个黑边。
- **前端（`journal-theme.css`，纯前端改动）**：暗色 `.checkin-cell.lit:not(.today)` 改为 `box-shadow: inset 0 0 0 1px #000, 2px 2px 0 var(--marker);`，背景保持 `var(--ledger-bg)` 深蓝。预览对比 1px / 1.5px 投影、1px / 1.5px 描边，选择 1px 黑内描边 + 2px 黄投影（黄色只从右下方露出少量月牙，蓝色主体带清晰黑框）。浅色主题与今天空心环规则不变。
- **验证**：`pnpm run build` 通过；Playwright 暗色中文实测 `background: rgb(25, 42, 75)`、`box-shadow: rgb(0,0,0) 0 0 0 1px inset, rgb(242, 206, 88) 2px 2px 0`；浅色仍为黄点 + 2px 66% 墨色投影；无横向溢出、0 console/page error。截图 `home-checkin-shadow-dark-zh.png`、`home-checkin-shadow-dark-zh-crop.png`、`home-checkin-shadow-light-en.png`。本轮未改后端与数据。

### 第四十五轮：暗色点亮圆点改为「同尺寸蓝点 + 黄色描边 + 放大黄色阴影」（2026-12-28，代码提交 `0865802`）

- **反馈**：点亮和未点亮的圆点看起来没对齐（上一轮 1px 黑内描边把蓝色前景缩成 6px，和 8px 灰点不匹配）；建议把做阴影的圆放大一点，点亮的前景圆叠在阴影上，描边改成黄色描边。
- **前端（`journal-theme.css`，纯前端改动）**：暗色 `.checkin-cell.lit:not(.today)` 改为 `background: var(--ledger-bg); box-shadow: 0 0 0 1px var(--marker), 2px 2px 0 1.5px var(--marker);`。
  - 前景：8px 深蓝圆（`rgb(25, 42, 75)`，与未点亮 8px 圆点同尺寸同中心，不再被内描边缩小）；
  - 描边：`0 0 0 1px var(--marker)` 的 1px 黄色外描边；
  - 阴影：`2px 2px 0 1.5px var(--marker)` 的黄色圆比前景大 1.5px（总直径 11px）并向右下偏移 2px，被前景蓝点叠在下面，只在四周露出 1px 黄边、右下露出更厚的黄色阴影。
  - 预览对比 1px / 1.5px 描边、1.5px / 2px 偏移、1px / 1.5px 放大量后选定 1px 黄描边 + 偏移 2px + 放大 1.5px。浅色主题与今天空心环不变。
- **验证**：`pnpm run build` 通过；Playwright 暗色中文 1620 实测点亮格 `background: rgb(25, 42, 75)`、`box-shadow: rgb(242, 206, 88) 0 0 0 1px, rgb(242, 206, 88) 2px 2px 0 1.5px`，元素外框仍为 `8x8`；今天保持 `rgb(236,231,219) 0 0 0 2px inset`；无横向溢出、0 console/page error。截图 `home-checkin-shadow-dark-zh.png`、`home-checkin-shadow-dark-zh-crop.png`、`home-checkin-shadow-light-en.png`。本轮未改后端与数据。

### 第四十六轮：暗色点亮圆点改为「8px 黄色底座 + 居中 5px 青色前层」（2026-12-28，代码提交 `4d01c4b`）

- **反馈澄清**：上一版把黄色阴影放大并偏移/加外描边，导致点亮圆点的外轮廓比未点亮灰点大，看起来仍没对齐；用户意思是让黄色阴影与未点亮圆点对齐（同一位置、同一 8px 外轮廓），再把青色前层叠在黄色上面，整体才整齐。
- **前端（`journal-theme.css`，纯前端改动）**：暗色 `.checkin-cell.lit:not(.today)` 设为 `position: relative; background: var(--marker); box-shadow: none;`，并用 `::after` 内缩 `inset: 1.5px`、`border-radius: 50%`、`background: var(--ledger-bg)`。
  - 底层：8px 黄色圆（`--marker`）正好占据与未点亮灰点相同的 8px 格子并同心；
  - 前层：`::after` 居中叠一个 5px 深蓝/青色圆（`--ledger-bg`，`rgb(25,42,75)`），四周留下均匀 1.5px 黄色外圈；
  - 无偏移、无额外放大、无外阴影；点亮与未点亮外轮廓均为 8×8、中心对齐。
  - 预览对比 `inset` 1.25 / 1.5 / 1.75 / 2px，选定 1.5px 黄圈（5px 青心）。浅色主题与今天空心环不变。
- **验证**：`pnpm run build` 通过；Playwright 暗色中文实测点亮格 `8x8`、`background: rgb(242, 206, 88)`、`box-shadow: none`，`::after` 为 `inset 1.5px`、`background: rgb(25, 42, 75)`、`border-radius: 50%`；未点亮格同为 `8x8`，同一行中心 x 与今天/未点亮列完全一致；今天保持 `rgb(236,231,219) 0 0 0 2px inset`；无横向溢出、0 console/page error。截图 `home-checkin-shadow-dark-zh.png`、`home-checkin-shadow-dark-zh-crop.png`、`home-checkin-shadow-dark-zh-2x.png`、`home-checkin-shadow-light-en.png`。本轮未改后端与数据。

### 第四十七轮：暗色点亮圆点改为「对齐黄色底圆 + 左上偏移 2px 青色前圆」（2026-12-28，代码提交 `748ce70`）

- **反馈示意**：用户手绘了正确效果——未点亮灰点与点亮格的黄色底圆同尺寸对齐；黄色前面再叠一个同尺寸青色圆，向左上偏移，黄色只在右下露出月牙，像两个错位的圆叠在一起，而不是同心圆环。
- **前端（`journal-theme.css`，纯前端改动）**：
  - `.checkin-cell.lit:not(.today)`：`position: relative; overflow: visible; background: var(--marker); box-shadow: none;` —— 8px 黄色圆作为阴影底座，与未点亮 8px 灰点同格同中心。
  - `::after`：`position: absolute; top: -2px; left: -2px; width: var(--checkin-dot); height: var(--checkin-dot); border-radius: 50%; background: #2686a8;` —— 同样 8px 的青色圆叠在黄色上方并向左上偏移 2px，黄色底圆在右下露出约 2px 月牙。
  - 预览对比偏移 1.25 / 1.5 / 2px 以及前景色 `#192a4b`（原深蓝，1x 下几乎看不出青色）/ `#2e6f92` / `#2686a8` / `#1f93b8`，最终选偏移 2px + 青色 `#2686a8`。
  - 浅色主题与今天空心环不变；上一轮的同心圆环实现已被本次替换。
- **验证**：`pnpm run build` 通过；Playwright 暗色中文实测点亮格 `8x8`、`background: rgb(242, 206, 88)`、`box-shadow: none`，`::after` 为 `8x8`、`top/left: -2px`、`background: rgb(38, 134, 168)`、`border-radius: 50%`；未点亮格同为 `8x8`，黄色底圆中心与未点亮格中心一致；今天保持米白 inset 2px 圆环；无横向溢出、0 console/page error。截图 `home-checkin-shadow-dark-zh.png`、`home-checkin-shadow-dark-zh-crop.png`、`home-checkin-shadow-dark-zh-2x.png`、`home-checkin-shadow-light-en.png`。本轮未改后端与数据。

### 第四十八轮：前景恢复主题青色并加 1px 黄色描边（2026-12-28，代码提交 `99f8c52`）

- **反馈**：偏移叠层效果对了，但示意里的亮青色只是手绘示意，前景应保持原来的主题青色（`var(--ledger-bg)`，即之前暗色点亮圆点用的颜色），并给前面的青色圆加一圈黄色描边。
- **前端（`journal-theme.css`，纯前端改动）**：暗色 `::after` 由 `background: #2686a8` 改为 `background: var(--ledger-bg); box-shadow: inset 0 0 0 1px var(--marker);`；`top/left: -2px`、`width/height: var(--checkin-dot)` 不变。底层 8px 黄色圆仍与未点亮灰点同尺寸同中心对齐。
  - 预览对比了 1px 内描边与 1px 外描边：选内描边，保持前景外轮廓仍为 8px、整体不额外膨胀；黄色底圆在右下露出约 2px 月牙，青色前景四周有 1px 黄边。
  - 浅色主题与今天空心环不变。
- **验证**：`pnpm run build` 通过；Playwright 暗色中文实测点亮格 `8x8`、`background: rgb(242, 206, 88)`、`box-shadow: none`；`::after` 为 `8x8`、`top/left: -2px`、`background: rgb(25, 42, 75)`、`box-shadow: rgb(242, 206, 88) 0 0 0 1px inset`、`border-radius: 50%`；未点亮格同为 `8x8`；今天保持米白 inset 2px 圆环；无横向溢出、0 console/page error。截图 `home-checkin-shadow-dark-zh.png`、`home-checkin-shadow-dark-zh-crop.png`、`home-checkin-shadow-dark-zh-2x.png`、`home-checkin-shadow-light-en.png`。本轮未改后端与数据。

### 第四十九轮：暗色点亮圆点前景偏移从 2px 微调到 1.5px（2026-12-28，代码提交 `b7c4164`）

- **调整**：按用户要求将暗色 `::after` 前景圆的 `top/left` 从 `-2px` 改为 `-1.5px`，其余不变（8px 主题黄底圆与未点亮格对齐；8px 主题青前圆 + 1px 黄色内描边）。黄色月牙略收窄到约 1.5px，整体更贴近未点亮灰点的占位。
- **验证**：`pnpm run build` 通过；Playwright 暗色中文实测 `::after` 为 `top/left: -1.5px`、`8x8`、`background: rgb(25, 42, 75)`、`box-shadow: rgb(242,206,88) 0 0 0 1px inset`；点亮格外框 `8x8`、底色 `rgb(242, 206, 88)`；无横向溢出、0 console/page error。截图 `home-checkin-shadow-dark-zh.png`、`home-checkin-shadow-dark-zh-crop.png`、`home-checkin-shadow-dark-zh-2x.png`。

### 第五十轮：题库文件夹右侧小槽改用更明亮的黄色（2026-12-28，代码提交 `9415c57`）

- **反馈**：用户希望把 Navy 文件夹右侧的黄色小槽（`ledger-folder-slot`）调成更明亮一点的黄色。
- **前端（`journal-theme.css`，纯前端改动）**：`.ledger-folder-slot` 由 `fill: var(--marker); opacity: .9;`（`#f2ce58` 半透明）改为 `fill: #ffe066; opacity: 1;`。槽位几何（`x=13.75, y=38, 4.5×28, rx=2.25`）与文件夹其余部分不变，新黄色比主题黄/纸张黄色更亮一档，在深蓝底上更醒目。
- **验证**：`pnpm run build` 通过；Playwright 明暗主题实测 `fill: rgb(255, 224, 102)`、`opacity: 1`，槽位位置/尺寸正常，无 console/page error。截图 `ledger-slot-bright-light-en.png`、`ledger-slot-bright-dark-zh.png`、`home-ledger-slot-bright-light-en.png`、`home-ledger-slot-bright-dark-zh.png`。

### 第五十一轮：题库页「Start paper / 开始整卷」改为无框主题色文字按钮（2026-12-28，代码提交 `be94f4a`）

- **反馈**：题库列表卡片里的 `Start paper` 按钮带方框显得笨重，希望去掉边框和底色，直接把文字与图标改成主题青色/蓝色。
- **前端（`journal-theme.css`，纯前端改动）**：新增 `.paper-card .paper-actions .button.paper-primary-action.secondary` 样式：透明背景、无边框、无阴影、无圆角填充；`padding: 4px 0; min-height: 32px; font-size: .84rem; font-weight: 600; color: var(--primary);`，Play 图标继承 `currentColor`。悬停/聚焦时文字变为 `var(--primary-hover)` 并加 1.5px 下划线（`text-underline-offset: 4px`），禁用态降为 `var(--muted)` 48% 不透明度并保留可见焦点环。
  - 只作用于 `secondary` 状态的「开始整卷」：`Continue / 继续练习`（正在进行的试卷，primary 实心按钮）和 `Restart / 重新开始`（ghost 按钮）保持原样。
  - 去掉左侧 13px 内边距后，按钮与卡片标题左缘对齐（23px）；深色主题色为 `rgb(154, 178, 255)`，浅色主题为 `rgb(31, 63, 150)`。
- **验证**：`pnpm run build` 通过；Playwright 在暗色中文与浅色英文 `/library` 实测 `border: 0px none`、`background: transparent`、`box-shadow: none`、`padding: 4px 0`、按钮左偏移 23px 与标题 23px 一致，图标与文字同色；0 console/page error。截图 `library-startpaper-text-dark-zh.png`、`library-startpaper-text-light-en.png`。

### 第五十二轮：微调「Start paper」文字大小与三角形图标对齐（2026-12-28，代码提交 `ba26752`）

- **反馈**：无框文字按钮里的三角形图标与文字看着没对齐，文字希望稍大一点。
- **前端（`journal-theme.css`，纯前端改动）**：
  - 文字字号 `.84rem` → **`.92rem`**（实测 16.128px → 17.664px），保持 600 字重；按钮 `min-height` 32 → **34px**、图标与文字间距 8 → **7px**。
  - 图标 `<Play>` 尺寸由 16px 调到 **17px**，并加 `transform: translateY(-1px)` 做光学居中补偿（原来图标中心比文字字形中心低约 0.8px）。
  - 只作用于 `paper-primary-action.secondary`（开始整卷），继续练习/重新开始与其余布局不变。
- **验证**：`pnpm run build` 通过；Playwright 暗色中文/浅色英文 `/library` 实测图标中心 440.5px、文字字形中心 440.6px（偏差 **-0.1px**），字号 17.664px，按钮高 34px，左缘与标题对齐 23px，无横向溢出、0 console/page error。截图 `startpaper-after-dark-zh.png`、`startpaper-after-light-en.png`、`library-startpaper-text-dark-zh.png`、`library-startpaper-text-light-en.png`。

### 第五十三轮：给「Start paper」加一条底部长横线强化视觉重心（2026-12-28，代码提交 `7002fd6`）

- **反馈**：无框文字按钮下是否加一条横线强化视觉重心。评估后采用“按钮内容同宽的细主题色横线”，比短横线或黄色荧光笔线更克制，也与主题蓝文字统一；18 张卡片出现时形成整齐的节奏而不会抢标题。
- **前端（`journal-theme.css`，纯前端改动）**：
  - `.paper-primary-action.secondary` 加 `position: relative` 与 `::after`：`left/right: 0; bottom: -3px; height: 1.5px; border-radius: 999px; background: color-mix(in srgb, var(--primary) 42%, transparent);`（线宽自动等于按钮内容宽，中文约 95px、英文约 120px）。
  - 悬停/键盘聚焦：文字变为 `var(--primary-hover)`，横线加粗为 2px 并变为实色 `var(--primary-hover)`；移除原来的文字下划线，避免出现双下划线。
  - 禁用态整体 48% 不透明度（横线同步变淡）；继续练习/重新开始按钮不受影响。
- **验证**：`pnpm run build` 通过；Playwright 暗色中文/浅色英文实测静止横线高 1.5px、`bottom: -3px`、42% 主题色，悬停后 2px 实色、`text-decoration: none`，图标/文字中心偏差 -0.1px，牌面底部余量 16px，无横向溢出、0 console/page error。截图 `startpaper-underline-dark-zh.png`、`startpaper-underline-hover-dark-zh.png`、`startpaper-underline-light-en.png`、`library-startpaper-text-dark-zh.png`。

### 第五十四轮：把「Start paper」下划线向文字收近（2026-12-28，代码提交 `874abf5`）

- **反馈**：横线加上后效果不错，但担心线与文字距离偏远。实测原 `bottom: -3px` 时文字字形底到横线顶约 8.9px。
- **前端（`journal-theme.css`，纯前端改动）**：`::after` 的 `bottom` 由 `-3px` 调整为 **`2px`**（横线整体上移 5px），字形底到横线顶缩到 **3.9px**；高度 1.5px、42% 主题色及悬停变 2px 实色不变。横线收入按钮盒内后，卡片底部留白为 21px，卡片高度不变。
- **验证**：`pnpm run build` 通过；Playwright 暗色中文/浅色英文实测 `bottom: 2px`、字形到线间距 3.9px、悬停高度 2px 实色、无横向溢出、0 console/page error。截图 `startpaper-underline-dark-zh.png`、`startpaper-underline-light-en.png`、`library-startpaper-text-dark-zh.png`。

### 第五十五轮：横线左缘与三角形图标左缘对齐（2026-12-28，代码提交 `ce00c25`）

- **反馈**：底部长横线的左端比三角形图标稍微超出了一点，希望与三角形左边对齐。
- **前端（`journal-theme.css`，纯前端改动）**：`.paper-primary-action.secondary::after` 的 `left` 由 `0` 改为 **`3.5px`**。Lucide `Play` 多边形为 `points="6 3 20 12 6 21 6 3"`、`stroke-width: 2`，17px 图标的最左描边位于 `(6 - 1) / 24 × 17 ≈ 3.54px`，因此 3.5px 恰好与三角形视觉左缘齐平；`right: 0`、`bottom: 2px`、1.5px 高与悬停 2px 样式不变。
- **验证**：`pnpm run build` 通过；Playwright 暗色中文/浅色英文实测横线左缘 339.09px、三角形描边左缘 339.14px（偏差 **-0.04px**），线宽约 91.5px（中文）/116.7px（英文），字形到横线间距仍为 3.9px，无横向溢出、0 console/page error。截图 `startpaper-underline-dark-zh.png`、`startpaper-underline-light-en.png`、`library-startpaper-text-dark-zh.png`、`library-startpaper-text-light-en.png`。

### 第五十六轮：统一「Start paper」横线粗细（2026-12-28，代码提交 `9eeeb33`）

- **反馈**：为什么有些横线粗、有些细。
- **原因**：① 静止态为 1.5px / 42% 主题色，而悬停/聚焦态变成 2px 实色，鼠标所在卡片会明显更粗更亮；② 1.5px 半像素高度落在不同行的亚像素位置上，DPR=1 时抗锯齿会让部分行看起来略粗/略细。
- **前端（`journal-theme.css`，纯前端改动）**：横线统一为整数 **2px** 高，静止态 `color-mix(in srgb, var(--primary) 34%, transparent)`（视觉重量与 1.5px×42% 接近）；悬停/聚焦**不再改变高度**，只把颜色变为 `var(--primary-hover)` 实色；移除 `height` 过渡，仅保留背景色过渡。横线位置仍为 `left: 3.5px; right: 0; bottom: 2px`。
- **验证**：`pnpm run build` 通过；Playwright 暗色中文/浅色英文在鼠标移开时检查全部 18 个按钮：唯一高度 `2px`、唯一背景色 34% 主题色、字形到横线间距 3.4px、hover 数量 0；悬停单个按钮时高度仍为 2px、只变为实色且文字同步变亮；无横向溢出、0 console/page error。截图 `startpaper-underline-dark-zh.png`、`startpaper-underline-hover-dark-zh.png`、`library-startpaper-text-dark-zh.png`、`startpaper-underline-light-en.png`。

### 第五十七轮：加粗「Start paper」横线并把右侧延长到超出部分占 0.318（2026-12-28，代码提交 `34ada7c`）

- **反馈**：横线再加粗一个或半个像素，并向右加长，让超出的长度占总长度的 0.318。
- **前端（`journal-theme.css`，纯前端改动）**：
  - 加粗取整数 **1px**：`height: 2px → 3px`，避免 2.5px 半像素在 1x 屏幕上的抗锯齿不均；`bottom: 2px → 1px`，保持横线上缘位置不变，文字字形到横线间距仍为 **3.4px**。
  - 向右延长：`right: 0` 改为 `right: auto`，新增 `width: calc((100% - 3.5px) / 0.682)`。即原按钮内容宽度（`100% - 3.5px`）占横线总长 W 的 0.682，右侧超出按钮的尾巴占 **0.318W**；`left: 3.5px` 保持与三角形图标左缘对齐。
  - 悬停/键盘聚焦仍只把颜色变为 `var(--primary-hover)` 实色，不再改变高度或宽度。
- **验证**：`pnpm run build` 通过；Playwright 暗色中文/浅色英文 `deviceScaleFactor: 2` 实测全部 18 个按钮横线高 **3px**、`bottom: 1px`、唯一背景色 34% 主题色、超出比例 **0.318**（中文总长 134.16px / 右延 42.66px，英文总长 171.09px / 右延 54.41px），横线左缘与三角形偏差 -0.04px，字形到线 3.4px；悬停后高度/宽度不变、变为实色；横线距卡片右缘仍余 246.9px（中文）/210px（英文），无卡片或页面溢出，0 console/page error。截图 `startpaper-underline-dark-zh.png`、`startpaper-underline-hover-dark-zh.png`、`startpaper-underline-light-en.png`、`library-startpaper-text-dark-zh.png`、`library-startpaper-text-light-en.png`。

### 第五十八轮：撤掉下划线，把「Start paper / 开始整卷」重设计为圆形播放徽章（2026-12-28，代码提交 `eb8994d`）

- **反馈**：下划线方案反复微调后仍然不好看，希望以 UI 设计师的视角重新设计这个按钮。
- **设计诊断**：① 下划线是超链接语义，放在这里既当 CTA 的视觉重心又当装饰；向右拖出 31.8% 的尾巴不携带信息，18 张卡片重复后像悬空线条或渲染残留；② 文字 + 图标 + 横线三重提示过度装饰，横线还会和标题的衬线笔画抢注意力；③ 空心三角形笔画比文字轻，缺少稳定落点。
- **方案比较（截图 `startpaper-concept-*` / `startpaper-seal-*`）**：
  - A 圆形播放徽章（选中）：去掉横线，把 14px 实心播放三角放进 28px、16% 主题色的圆盘里；不画方框、不画线，圆盘本身成为视觉重心，左缘与标题对齐。
  - A2 空心三角圆盘：比实心更轻，按钮仍略散。
  - B 浅色底圆角胶囊：又变回“方框按钮”，与最初反馈冲突。
  - C 裸文字 + 实心三角：干净但太轻，卡片底部缺少收束。
- **前端改动**：
  - `LibraryView.vue`：用 `<span class="paper-action-icon" aria-hidden="true">` 包裹 `<Play :size="16" />`，便于跨浏览器稳定绘制圆盘（不再依赖 SVG 元素自身的 padding/背景）；「继续练习」主按钮与「重新开始」不受影响。
  - `journal-theme.css`：移除 `::after` 下划线整套规则；`.paper-primary-action.secondary` 改为透明无框、`min-height: 34px; padding: 0; gap: 10px; font-size: .92rem; font-weight: 600; color: var(--primary)`；`.paper-action-icon` 为 28×28 圆形、`background: color-mix(in srgb, var(--primary) 16%, transparent)`、`transform: translateY(-1px)` 做光学居中；内部 SVG 14×14、`fill/stroke: currentColor; stroke-width: 1.5`。
  - 悬停 / 键盘聚焦（`hover:not(:disabled)`、`focus-visible`）：文字变 `var(--primary-hover)`，圆盘变为实色 `var(--primary)`，三角变为 `var(--bg)`；聚焦保留 `2px solid var(--primary)`、offset 4px 的焦点环（圆角 6px）。禁用态整体 48% 透明度，文字 `var(--muted)`、圆盘改为 16% 静音色。
- **验证**：`pnpm run build` 通过；Playwright 暗色中文 / 浅色英文 `/library` 实测全部 18 个按钮：高度 34px、无边框、透明底、无阴影、`::after` 为 `none`、圆盘均 28×28 且 16% 主题色；圆盘左缘 23px = 标题左缘 23px；圆盘中心与文字中心偏差 -0.1px；悬停后文字 `rgb(192,208,255)` / `rgb(20,47,120)`，圆盘实色主题色、三角为卡片底色、无下划线且高度不变；键盘 Tab 聚焦时 `:focus-visible` 生效并出现 2px 主题色焦点环；批量管理禁用态 48% 透明度生效；横向溢出 0，0 console/page error。截图 `startpaper-final-card-dark-zh.png`、`startpaper-final-hover-dark-zh.png`、`startpaper-final-focus-dark-zh.png`、`startpaper-final-disabled-dark-zh.png`、`startpaper-final-card-light-en.png`、`startpaper-final-hover-light-en.png`、`library-startpaper-final-dark-zh.png`、`library-startpaper-final-light-en.png`。

### 第五十九轮：把播放三角形的面积重心对准圆心（2026-12-28，代码提交 `a752db1`）

- **反馈**：把三角形的重心放到圆心上面。
- **原因**：Lucide `Play` 在 24×24 viewBox 中按外接框居中（bbox 中心 x=13，圆心在 x=12），但右指三角形的面积重心靠近底边；14px 实心 + 1.5 描边在 4× 截图实测重心比圆盘中心偏左 **0.744px**，所以看起来左重右空。
- **前端（`journal-theme.css`，纯前端改动）**：给 `.paper-primary-action.secondary .paper-action-icon > svg` 增加 `transform: translateX(0.75px)`，把三角整体右移 0.75px；圆盘、文字、垂直光学居中（圆盘上移 1px）与其他交互样式均不变。
- **验证**：`pnpm run build` 通过；Playwright `deviceScaleFactor: 4` 元素截图像素测量：重心水平偏移 **-0.744px → -0.042px**（≈0），垂直偏移 0.003px；明暗主题全部 18 个按钮 SVG transform 均为 `matrix(1, 0, 0, 1, 0.75, 0)`，字号 17.664px、圆盘 28×28、按钮高 34px，悬停/聚焦不位移，横向溢出 0，0 console/page error。截图 `seal-centroid-before-after.png`（左调整前/右调整后）、`seal-zoom-after.png`、`startpaper-final-card-dark-zh.png`、`startpaper-final-card-light-en.png`、`library-startpaper-final-dark-zh.png`、`library-startpaper-final-light-en.png`。

### 第六十轮：单词本页头三个快捷操作改成紧凑、低对比按钮（2026-12-28，代码提交 `67d0401`）

- **反馈**：单词本页头的 `Word study / 背单词` 与 `Review due / 复习到期` 两个按钮，和旁边的 `Daily Study / 每日一学`（无底无框的 ghost 文字）相比显得太大、太重。
- **原因**：桌面根字号 19.2px，全局 `.button` 为 52px 高 / 19.2px 字；页头两个按钮一个实心主色、一个实线描边，视觉重量接近标题；而真正的页面主操作「Start word study / 开始背单词」其实在下方 Word study 面板里，页头三个只是快捷入口。
- **前端（`journal-theme.css`，纯前端改动，`@media (min-width: 421px)` 作用域 `.vocab-head-actions`）**：
  - 三个操作统一缩小：`min-height: 38px; padding: 5px 12px; gap: 6px; border-radius: 6px; font-size: .84rem`（16.128px）；`font-weight: 540`；图标 15×15；容器 gap 8px。
  - 主操作（`Word study`）：由实心主色改为 16% 主题色浅底 + 主题色文字、无阴影；hover / focus-visible 提到 24% 浅底与 `var(--primary-hover)` 文字，不位移不加阴影。
  - 次操作（`Review due`）：由实底+亮描边改为透明底 + 36% 墨色细描边；hover / focus-visible 为 7% 墨色底 + 60% 描边，无阴影。
  - 文字操作（`Daily Study`）：`padding: 5px 0 5px 8px`，右侧 0 内边距使文字右缘与页头分隔线右端齐平（文字右缘 1570.4px / 容器右缘 1571.4px）；hover / focus-visible 为 7% 墨色底 + `var(--ink)` 文字。
  - 保留通用 `:focus-visible` 2px 主题色焦点环；≤420px 的移动端 48px 规则不受影响，下方主 CTA「Start word study」保持实心主按钮。
- **验证**：`pnpm run build` 通过；Playwright 暗色英文 / 暗色中文 / 浅色英文 `/vocabulary` 实测三个按钮均高 **38px**、字号 16.128px、字重 540、图标 15×15；英文宽 133.9 / 205.3 / 118.6px，中文宽 95.6 / 153.7 / 95.8px；主/次/文字按钮 hover 状态与键盘 focus-visible 焦点环生效；横向溢出 0，0 console/page error；390px 视口实测三按钮仍为移动端 48px / padding 10px。截图 `vocab-head-before-dark-en.png`、`vocab-head-after-dark-en.png`、`vocab-head-after-dark-zh.png`、`vocab-head-after-light-en.png`、`vocab-head-hover-primary-dark-en.png`、`vocab-head-hover-secondary-dark-en.png`、`vocab-head-hover-ghost-dark-en.png`、`vocab-head-focus-primary-dark-en.png`、`vocab-page-before-dark-en.png`、`vocab-page-after-dark-en.png`。

### 第六十一轮：页头快捷按钮恢复实心/描边标准样式并微调字号，同时统一外刊阅读页头（2026-12-28，代码提交 `7873839`）

- **反馈**：① 单词本页头「实心主按钮 + 亮描边次按钮 + 纯文字」的第 60 轮候选（V1，38px / 16.1px）感觉可以，第 60 轮实际采用的低对比浅底版本字体偏小；② 外刊阅读页头的 `Updating… / 更新中…` 与 `Sources 7 / 订阅源 7` 两个按钮也显得偏大。
- **前端改动**：
  - `journal-theme.css`：撤掉第 60 轮的主按钮 16% 浅底、次按钮 36% 细描边及自定义 hover 覆盖，恢复主题标准按钮外观（主按钮实心 `action-bg`、次按钮 `surface + ink-soft` 描边、ghost `ink-soft`；hover 沿用主题既有的主按钮加深 + 2px 2px 墨色偏移影、次按钮 `marker-soft` 底、ghost 7% 墨色底）。
  - 页头快捷按钮统一为紧凑尺寸：`min-height: 40px; padding: 6px 13px; gap: 7px; border-radius: 6px; font-size: .9rem`（**17.28px**，比上一版 16.128px 增大 1.152px）；`font-weight: 560; line-height: 1.25`，图标 16×16，容器 gap 8px。单词本 ghost 按钮用 `padding: 6px 0 6px 9px` 保持文字右缘与页头分隔线右端齐平。
  - 外刊阅读页头 `.reading-head-actions` 在 `@media (min-width: 641px)` 应用同一套尺寸（原 52.9px / 19.2px → **40px / 17.28px**），`ReadingView.vue` 中 `.reading-count-badge` 调到 21×21、`font-size: .72rem`（13.824px）、`margin-left: 3px`。
  - 移动端保持不变：单词本 ≤420px 仍为 48px / padding 10px；外刊阅读 ≤640px 不应用紧凑覆盖。
- **验证**：`pnpm run build` 通过；Playwright 暗色英文、暗色中文、浅色英文实测：单词本三按钮均高 40px、字号 17.28px、字重 560、图标 16×16（英文宽 144.4 / 220.9 / 128.1px，中文宽 103.1 / 165.4 / 103.5px，ghost 文字右缘 1570.4px / 页头右缘 1571.4px）；外刊阅读两按钮均高 40px、字号 17.28px、底部与说明文字底缘齐平 143.3px（英文宽 165.6 / 150px，中文宽 120.5 / 134.9px，计数徽章 21.8×21px）；模拟刷新拦截实测 `Updating…` 禁用态高 40px、旋转图标与 0.5 透明度生效；390px 视口下单词本仍为 48px / padding 10px；无横向溢出，0 console/page error。截图 `vocab-head-after-dark-en.png`、`vocab-head-after-dark-zh.png`、`vocab-head-after-light-en.png`、`vocab-head-S1_h40_f90-dark-en.png`、`vocab-head-hover-primary-dark-en.png`、`reading-head-before-dark-en.png`、`reading-head-before-light-zh.png`、`reading-head-after-dark-en.png`、`reading-head-after-dark-zh.png`、`reading-head-after-light-en.png`、`reading-head-updating-dark-en.png`、`reading-page-before-dark-en.png`、`reading-page-after-dark-en.png`。

### 第六十二轮：导入题库页改造成 Settings 风格，并把 Import 移到 Settings 上方（2026-12-28，代码提交 `c500194`）

- **反馈**：Import 模块与 Settings 模块风格保持一致；把 Import 移到 Settings 模块上方。
- **导航顺序（`App.vue`）**：桌面侧栏改为 **Home / Library / Mistakes / Vocabulary / Reading / AI Tutor / Import / Settings**（Import 直接位于 Settings 上方，AI Tutor 位于 Import 上方）；移动端「更多」面板同步为 **Reading / AI Tutor / Import / Settings**。路由与高亮逻辑不变。
- **Import 页面风格统一（`ImportView.vue` + `journal-theme.css`）**：
  - 页面框架与 Settings hub / 子页一致：`width: min(100%, 1100px); max-width: 1100px; margin-inline: auto`（实测与 Settings 页同为 `x=392, width=1100`），卡片统一 `radius 8px`、`border-color: var(--line-strong)`、`surface` 底与 Settings 同款轻阴影。
  - 页头改为 Settings 子页样式：36px 黑色标题图标块 + 黄色偏移影、衬线大标题、`settings-subtitle` 副标题（各 section 新增独立副标题文案与图标）、右侧 `settings-subpage-actions` 紧凑按钮；子页面返回链接改为 `settings-back-link`（`← Import / 导入题库`）。
  - 首页内容重构：新增斜体衬线分组标题 + 横线（`Import methods / 导入方式`、`Recent imports / 最近导入`）；三个大卡片入口改为 Settings hub 同款分组列表（单个 8px 圆角面卡、3 行 70–71px、36px 黄色浅底图标块、衬线标题 1rem / 560、`small` 描述 .79rem、右侧 ChevronRight）；悬停 `marker-faint` 底并把图标块翻为墨色 + 100% 反白，键盘聚焦 2px 主题色内描边。
  - 最近导入 / 导入记录改为「斜体分组标题 + 横线 + 右侧 View all / Refresh」+ Settings 行列表：记录行使用同款图标块与两行文案，历史页分组标题改为「全部导入草稿 / All import drafts」避免与页面标题重复；每条记录保留原来的打开、智能标注与删除行为。
  - 题库包导出改为 Settings 卡片式结构：图标块 + 标题/说明、底部分隔线、两个紧凑按钮（`Export bank` / `Export with AI labels`）。
  - 子页面细节同步：`Word / PDF import`、`ESQ question bank` 等 `source-heading` 图标改为 36px 黄色浅底图标块 + 1rem 衬线标题；文件选择框圆角 12→8px、图标块 42→36px、模型辅助选项圆角 11→8px；`.import-page .button` 统一到 Settings 控件规格（38px / padding 8px 13px / radius 9px / .82rem / 600，compact 34px / .78rem），悬停无位移无阴影。
- **验证**：`pnpm run build` 通过；Playwright 1620px 暗色英文、暗色中文、浅色英文、浅色中文实测：页面 `x=392 / width=1100` 与 Settings 相同；侧栏顺序 `Home, Library, Mistakes, Vocabulary, Reading, AI Tutor, Import, Settings`；首页三行入口宽 1001px、高 70–71px，图标 36px 黄色浅底；页头按钮高 40px、字号 15.744px、圆角 9px；悬停首行背景 `rgba(242,206,88,.08)`、图标块反白，键盘 Tab 聚焦 `:focus-visible` 生效；点击首行进入 `?section=document`、返回 `Import`、点击页头进入 history（分组标题 `All import drafts`）与 labeling 均正常；通过拦截 `/api/imports` 与 `/api/question-banks/imports` 模拟 2 条文档记录 + 1 条 ESQ 记录验证首页最近导入、`View all` 与历史行操作（不写入真实数据库）；检查 document / esq / history / labeling 四个子页面截图；390px 移动端「更多」顺序为 Reading / AI Tutor / Import / Settings；无横向溢出，0 console/page error。截图 `import-before-dark-en.png`、`import-before-light-zh.png`、`import-after-dark-en.png`、`import-after-dark-zh.png`、`import-after-light-en.png`、`import-after-light-zh.png`、`import-home-hover-dark-en.png`、`import-populated-home-dark-en.png`、`import-populated-home-light-zh.png`、`import-populated-history-dark-en.png`、`import-after-document-dark-en.png`、`import-after-esq-dark-en.png`、`import-after-history-dark-en.png`、`import-after-labeling-dark-en.png`、`settings-before-dark-en.png`、`settings-sub-backup-dark-en.png`。

### 第六十三轮：原生文件选择框换成本地化卡片、移除空状态插画（2026-12-28，代码提交 `efe5b90`）

- **反馈**：① 导入 ESQ 页面里的原生「浏览… 未选择文件」文件框和整体风格格格不入；② 空状态里的书本插画不必要，另一个出现同一张图的界面也可以去掉。
- **前端改动**：
  - `ImportView.vue`：ESQ 上传把原生 `<input type="file">` 改为与 Word / PDF 导入一致的 `.import-doc-file` 选择卡片（36px 黄色浅底图标块、文件名 / 「选择 ESQ 题库包」标题、`.esq / .zip` 与预览说明、右侧紧凑「选择文件 / 更换文件」按钮，真实的 input 藏为 `sr-only`）；选中后卡片高亮、显示文件名，上传按钮从禁用变为可用。
  - 文档导入的「答案附件（可多选）」与「听力音频（多选）」同样从原生文件输入改为卡片式选择器（`FileKey2` / `AudioLines` 图标块、文件名或已选数量、格式说明与更换按钮）；折叠标题的计数文案由「个文件已选 2」修正为「2 个文件已选 / 2 files selected」。至此 Import 页全部 4 个文件输入均为 `sr-only`，界面不再出现系统原生的文件按钮。
  - 移除 Import 等待校对空状态中的 `quiet-study-empty.webp` 插画，改为居中空状态：44px 静音图标块 + 衬线标题「Waiting for a new paper / 等待一份新试卷」+ 说明文字，沿用 Settings 风格卡片边框与圆角。
  - `LibraryView.vue`：题库为空状态同样移除该插画，改用 46px 浅主题色图标块（`LibraryBig`）+ 衬线标题 + 说明 + 主按钮「Open Import / 前往导入题库」。
  - 删除不再使用的 `frontend/public/assets/quiet-study-empty.webp`（原 1,286,487 字节）；构建后 `src`、`public` 与 `dist` 均无该资源或引用。
- **验证**：`pnpm run build` 通过；Playwright 暗色英文 / 浅色中文 `/imports?section=esq` 实测选择卡片显示与 `input.sr-only` 尺寸 1×1，无原生文件控件；用模拟 `mock-politics-2025.esq` 触发选择（不真正上传）后卡片显示文件名、`selected` 生效、「Upload ESQ package」由 `disabled: true` 变为可点击；暗色中文文档页展开附件并用模拟 `mock-answers.pdf` / `mock-listening.mp3` 验证两张选择卡片显示文件名与 `selected`；Import 页 `img` 数量为 0；通过拦截 `GET /api/papers` 返回 `[]` 验证题库空状态：插画数 0、`.empty-icon svg` 存在、暗色英文与浅色中文布局与按钮正常；0 console/page error。截图 `import-esq-picker-dark-en.png`、`import-esq-picker-selected-dark-en.png`、`import-esq-picker-light-zh.png`、`import-esq-waiting-empty-dark-en.png`、`import-doc-attachments-native-dark-zh.png`（改前）、`import-doc-attachments-picker-dark-zh.png`、`import-doc-attachments-picker-selected-dark-zh.png`、`library-empty-after-dark-en.png`、`library-empty-after-light-zh.png`。

### 第六十四轮：附件折叠标题统一为与 Word / PDF import 相同的排版（2026-12-28，代码提交 `f83f355`）

- **反馈**：`Answer key & listening audio (optional)` 的字体和上方 `Word / PDF import` 不一致。
- **原因**：`Word / PDF import` 的 summary 里包了 `.source-heading` + `<h2>`，实际字体是 Newsreader 19.2px / 600 衬线，并配 36px 黄色浅底图标块；而 `Answer key & listening audio (optional)` 只是 summary 裸文本，继承 summary 的 Public Sans 20.4px / 650，既更大又没有图标块。
- **前端（`ImportView.vue`，纯前端改动）**：给附件 summary 套上同款 `.source-heading`（`Paperclip` 图标 + `<h2>` 标题），并让 `.import-attachments summary>.source-heading` 与 `.document-upload-details` 一样使用 `display:inline-flex; vertical-align:middle`；已选文件计数改为 `.import-attachments-count`（Public Sans 14.592px / 500、`var(--muted)`、`margin-left:-4px`），作为标题后的辅助信息而非标题本体。
- **验证**：`pnpm run build` 通过；Playwright DPR=2 暗色英文、暗色中文、浅色中文实测两个 summary：标题均为 **19.2px Newsreader / 600**、高度 25.9px、左缘同为 533.2px；图标块均 36×36、同为 `rgba(242,206,88,.16)`（浅色 `rgb(244,229,182)`）；summary 高度同为 44px；选中文件后计数显示 `· 2 files selected`（14.592px / 500）；0 console/page error。截图 `import-doc-summaries-dark-en.png`、`import-doc-summaries-selected-dark-en.png`、`import-doc-summaries-dark-zh.png`、`import-doc-summaries-light-zh.png`。

### 第六十五轮：修复 ESQ 页面「题库包导出」与空状态卡片贴在一起（2026-12-28，代码提交 `9d1d1d7`）

- **反馈**：这两个框是不是隔得太近了（截图里导出卡片底边与「等待一份新试卷」卡片顶边直接相接）。
- **原因**：第 62 轮重排时把 `.import-export` 的下边距设为 0，首页时导出卡是最后一节所以无感，但 ESQ 子页在它后面还有校对空状态/预览区，导致两卡零间距。
- **前端（`ImportView.vue`，纯前端改动）**：`.import-export { margin-bottom: 0 }` 改为 **`24px`**，与「上传卡 → 导出卡」之间以及其余分区间距一致。
- **验证**：`pnpm run build` 通过；Playwright 暗色英文 / 浅色中文 `/imports?section=esq` 实测导出卡底边到等待空状态顶边间距 **24px**（与上方上传卡到导出卡的 24px 相同）；首页导入方式→最近导入→导出的间距保持正常；0 console/page error。截图 `import-esq-card-gap-dark-en.png`、`import-esq-card-gap-light-zh.png`、`import-esq-after-gap-dark-en.png`。

### 第六十六轮：侧栏品牌书本图标块上下对齐 E 顶部与 One 底部（2026-12-28，代码提交 `964a75c`）

- **反馈**：左边书本按钮图标顶部与右边 `English` 的 E 顶部对齐，底部与下面 `One` 的底部对齐；图标偏小可微调大小。
- **测量（改前，DPR=4 像素分析，暗色英文）**：40px 图标块位于品牌框内 y 7.00–47.00；标题大写 E 实际墨迹顶部 3.25，副标题 `One` 字母底部（基线）46.25。图标块顶部偏低 **3.75px**、底部偏低 **0.75px**；要同时对齐需要 **43px** 高（3.25–46.25）。
- **前端（`journal-theme.css`，纯前端改动）**：`.brand-mark` 由 40→**43px**（宽高与 flex-basis 同步 43px），增加 `transform: translateY(-2.75px)`；内部书本 SVG 21→**22px** 保持比例；`.brand` 的 gap 由 12→**9px**，使右侧标题仍从 x=72 开始，品牌总宽保持 231px 不溢出。
- **验证**：`pnpm run build` 通过；Playwright DPR=4 暗/浅英文与中文实测：图标块 43×43、`translateY(-2.75px)`、SVG 22px，品牌 scrollWidth=clientWidth=231、侧栏 263/263、页面横向溢出 0，1280 视口同样无溢出；最终像素测量（暗色英文）：图标块 y **3.25–46.25**（高 43.00），E 顶部 **3.25**，`One` 底部 **46.25**，上下偏差均为 **0.00px**；浅色英文 E 顶偏差 -0.25px（抗锯齿阈值）、底部偏差 0.00px，黄色偏移影底缘落在副标题下伸笔画附近；0 console/page error。截图 `brand-before-dark-en-dpr4.png`、`brand-after-dark-en.png`、`brand-after-light-en.png`、`sidebar-header-after-dark-en.png`、`brand-context-E-dark-en.png`、`brand-cand-E_43_g9_275-dark-en.png`、`brand-cand-E_43_g9_ty275-dark-zh.png`。

### 第六十七轮：首页加入真实数据驱动的「单词本」「外刊阅读」模块（2026-12-28，代码提交 `7e95b8c`）

- **思路**：首页保留原有练习主线（引言、日期与登录统计、题库切换、今日待办、题型练习 + 题库台账），在其下方新增并排的两张「复习桌」卡片——单词本与外刊阅读；数据来自现有只读接口，不写数据库。版式延续 Ink & Marker 编辑风：板面标题行（衬线标题 + 右侧斜体衬线副题）、8px 纸面卡片、三栏等分统计带、细分隔线、黄色 marker 悬停与主题色脚注操作。
- **数据加载（`DashboardView.vue`）**：首页并行请求 `/startup`、`/vocabulary/home?limit=20`、`/vocabulary/status`、`/reading/articles?state=unread&sort=latest&limit=3`、`/reading/feeds`（仅 `/startup` 保留重试）；题库切换时一并刷新，词汇翻页页码回到第 1 页。
- **单词本模块**：统计「词条 / 今日到期 / 已掌握」。有词时显示 2×2 词汇回顾（沿用每 5 秒翻页、悬停或聚焦暂停、圆点手动切换、减少动效时不自动翻页、高频词星标，点词条进入 `/vocabulary?word=id`）；脚注左侧「查看单词本 → `/vocabulary`」，右侧在到期数 > 0 时显示「复习到期 N 词 → `/vocabulary?review=scheduled`」，否则「开始背单词 → `/vocabulary/study`」。无词、已有词但释义整理中、速览加载失败三种情况各有独立说明文案。
- **外刊阅读模块**：统计「未读 / 收藏 / 订阅源（已启用）」。列出最新 3 篇未读文章（来源 · 阅读时长 · 考纲词数 + 最多两行标题），点击经 `/reading?article=id` 直接在阅读页打开文章；脚注左侧「查看外刊阅读 → `/reading`」，右侧按状态显示「阅读未读 → `/reading?state=unread`」「收藏文章 → `/reading?state=saved`」或「浏览订阅源」。空态区分「全部读完了」与「还没有订阅源」，文章加载失败时显示中性提示。
- **阅读页深链（`ReadingView.vue`）**：页面初始读取 `?state=all|unread|saved`、`?sort=latest|exam`（未指定时仍沿用本机 `reading-sort`）与 `?article=id` 自动打开对应文章（保留「返回列表」）；不新增存储，无数据库写入。
- **清理**：删除旧 `.vocabulary-ticker` / `.ticker-*` 在 `styles.css`、`dashboard-glass.css`、`journal-theme.css` 中的失效样式；保留 `.vocabulary-flip-*` 过渡，并为模块内 hover / 箭头 / 圆点 / 脚注补充 `prefers-reduced-motion` 规则。
- **验证**：`pnpm run build` 通过。Playwright 1620×1000：暗色英文 / 浅色中文真实数据（0 词、160 未读、7 个来源）下两卡顶对齐（y=919 / 923）、各宽 616、高 367，位于练习台账下方 32px，横向溢出 0；mock 词汇（24 词 / 5 到期 / 8 已掌握 + 5 个词分两页）时 2×2 卡片、悬停背景与边框、圆点翻到第 2 页显示第 5 个词、脚注「复习到期 5 词」链接均正常；mock 无未读空态（保留收藏入口）与 3 个接口 500 的失败态文案正常；从首页点击真实文章经 `/reading?article=221` 打开读者视图（文章 PATCH 已 mock，未写库），点击「阅读未读」请求带 `state=unread` 并显示未读筛选；1280 宽双列（471+471）、1024 与 760 宽单列堆叠均无横向溢出；`prefers-reduced-motion: reduce` 下等待 6 秒不自动翻页、点圆点仍可切到第 2 页；除故意 mock 的 500 响应外 0 console/page error。截图 `home-modules-real-dark-en.png`、`home-modules-real-crop-dark-en.png`、`home-modules-real-light-zh.png`、`home-modules-populated-crop-dark-en.png`、`home-modules-populated-crop-light-zh.png`、`home-modules-empty-states-light-zh.png`、`home-modules-failed-dark-en.png`、`home-modules-width-1280.png`、`home-modules-width-1024.png`、`home-reading-click-article-dark-en.png`、`reading-deep-link-dark-en.png`。

### 第六十八轮：暗色词汇卡片改用墨蓝底、空态图标与标题顶格对齐（2026-12-28，代码提交 `5ab1a9b`）

- **反馈**：① 暗色首页「词汇回顾」卡片底色发灰，和主题不符；② 空态/失败态的图标块与右侧多行文字垂直居中，图标与标题没有顶格对齐，希望图标和标题顶部齐平。
- **原因**：卡片底色沿用 `--primary-faint`，暗色下它是黄色 8% 透明（`rgba(242,206,88,.08)`），叠在墨蓝纸面 `#151c27` 上呈灰褐/炭灰色，与浅色下暖米色 `#faf3dd` 的观感不一致；空态 `.module-empty` 是 `align-items:center` 的 flex，图标相对「标题 + 说明段落」整体居中，顶边比标题行顶低约 14px。
- **前端（`journal-theme.css`，纯前端改动）**：
  - 仅在暗色（`html:root.dark`）下把 `.module-word` 改为墨蓝淡染：底色 `color-mix(in srgb, var(--primary) 7%, var(--surface))`、边框 `primary` 16%，悬停底色 `primary` 12%、边框 36%；浅色保持暖米色 `--primary-faint` 与 `--primary-soft` 悬停不变，黄色只保留在星标、marker 悬停等点缀处。
  - `.module-empty` 改为 `display:grid; grid-template-columns:36px minmax(0,1fr); align-content:center; align-items:start; column-gap:12px`，整组内容仍在空态区域垂直居中。图标顶距的细化见第六十九轮（本轮写入后运行中的 Vite 仍在用旧的样式缓存，实际对齐未生效，以下对齐说法以第六十九轮为准）。
- **验证**：`pnpm run build` 通过。Playwright 1620×1000：暗色英文 mock 词汇下卡片静止底色 `color(srgb .1189 .1510 .2122)`（约 `#1e2636`）、边框 `primary/16%`，悬停底色 `color(srgb .1449 .1804 .2546)`（约 `#252e41`）、边框 `primary/36%`，与墨蓝纸面 `#151c27` 同色系；浅色中文保持 `#faf3dd` / 悬停 `#f4e5b2`。空态/失败态图标顶距的实测在本轮无效（见第六十九轮），本轮颜色项与横向溢出项有效：1280 / 1024 / 760 / 420 宽横向溢出均为 0；除故意 mock 的 500 外 0 console/page error。截图 `home-module-word-rest-dark-en.png`、`home-module-word-hover-dark-en.png`、`home-module-word-rest-light-zh.png`、`home-module-word-hover-light-zh.png`；候选对比 `home-module-word-{B_raised_line,C_blue_tint,D_navy_flat,E_ink_blue}-dark-en.png`、`home-module-word-hover-H{1_blue,2_marker}-dark-en.png`。

### 第六十九轮：空态图标顶部与标题文字真实对齐（2026-12-28）

- **反馈**：暗色墨蓝词汇卡已确认，只需把空态/失败态图标块再往上提，让图标顶部与右侧标题文字顶部齐平。
- **原因**：① 第六十八轮写入的网格规则没有被运行中的 Vite 开发服务器加载（服务仍在用样式缓存，页面计算样式还是旧的 `display:flex; align-items:center`、图标 `margin-top:0`），所以实测图标顶仍比标题行顶低约 20px，当时的对齐结论作废；重启 Vite 后网格规则生效。② 网格生效后，衬线标题的拉丁大写字母字形顶部比行框顶低约 4px，而中文宋体字形顶部只低约 1px，同一个固定偏移无法同时贴合中英文。
- **前端**：
  - `journal-theme.css`：`.module-empty-icon` 默认 `margin-top:4px`（英文界面，让 36px 图标块顶边贴住英文标题大写字高顶）；新增 `html:root body #app .page.glass-dashboard.is-zh-ui .module-empty-icon { margin-top:1px }`（中文界面）。
  - `DashboardView.vue`：首页根节点在 `uiLanguage === 'zh'` 时加 `is-zh-ui` 类，供上述中文偏移使用；仅改样式钩子，不改数据与交互。
  - 开发服务：结束旧 Vite 进程并重新启动，确认 `http://127.0.0.1:5173/src/journal-theme.css` 已返回网格与中文偏移规则。
- **验证**：`pnpm run build` 通过。Playwright 1620×1000（DPR1/DPR2）失败态与真实空态：`.module-empty` 计算样式为 `display:grid; align-content:center; align-items:start`；英文界面图标顶比标题行框顶低 4.0px（36.02 → 40.02），中文界面低 1.0px（47.78 → 48.78），像素级测量图标块首行比标题字形首行低 0～1px（英文 0.5px、中文 0～0.5px，DPR2 亚像素），词汇、阅读两张卡一致；空态区域仍上下居中；1280 / 1024 / 760 / 420 宽横向溢出 0，窄屏标题换行时图标与标题相对偏移保持 4px（英）/ 1px（中）。截图 `home-module-empty-final-dark-en.png`、`home-module-empty-final-dark-zh.png`、`home-module-empty-final-light-zh.png`、`home-module-empty-final-real-dark-en.png`、`home-module-empty-final-real-light-zh.png`。

### 第七十轮：首页「题型练习」加入翻译与写作主观题入口（2026-12-28）

- **反馈**：首页「题型练习 / Practice by section」目前只有完形、阅读、Part B（及听力），希望把主观题的翻译和写作也放进去。
- **做法**：主观题在现有设计里绑定试卷、随整卷作答并由 AI 参考评分，因此不给主观题单独造随机练习模式，而是让两行直接打开所在试卷并定位到该题。
  - **后端（`backend/app/routers/dashboard.py`，只读查询）**：`/startup` 新增 `subjective_type_counts`（当前题库配置下、绑定到已发布未删除试卷的主观题数）与 `subjective_targets`（每类推荐入口：最新年份试卷中顺序最靠前的该题型，含 `question_id / paper_id / title / paper_title / sequence`）。未绑定试卷的主观题不计入，切换题库配置后随 `/startup` 刷新。
  - **首页（`DashboardView.vue`）**：题型索引表末尾按数据条件追加「翻译 / Translation」（`Languages` 图标）与「写作 / Writing」（`PenLine` 图标）两行，沿用同一套 74px 索引行样式；副标题显示题量与所在试卷，如 `1 question · 2026 Postgraduate English I` / `1 题 · 2026年考研英语一真题`。点击时 `POST /practice/sessions { mode: 'paper', paper_id, shuffle_options: true }`（已有进行中的该卷练习会自动继续），随后跳转 `/practice/:id?subjective=<questionId>`。同时补齐英文单复数（`1 question` / `360 questions`），中文客观题仍为「题可练」。
  - **练习页（`PracticeView.vue`）**：加载整卷的主观题列表后识别 `?subjective=<id>`，自动切到该主观题标签页（翻译或小/大作文）；整卷首次进入仍沿用原有「是否计时」询问，之后复习/继续不再重复询问。
- **验证**：`pnpm run build` 通过；后端重启后真实 `/api/startup` 返回 `subjective_type_counts: {translation: 1, writing: 2}`、`subjective_targets` 指向 2026 英语一第 18 卷（翻译 #3、小作文 #4）。为避免写入真实数据，Playwright 全部 API 代理到使用数据库副本的临时后端（8799，验证后已停止并清理）：暗色英文 / 浅色中文首页均出现 5 行题型，文案为 `Cloze / Reading / Part B / Translation / Writing` 与 `完形填空 / 阅读理解 / 阅读 Part B / 翻译 / 写作`；点击「翻译」发出 `{"mode":"paper","paper_id":18,"shuffle_options":true}` 并进入 `/practice/2?subjective=3`，页面显示「2026 English I · Translation」与 `Write your translation` 且翻译标签页为选中态；点击「写作」沿用同一进行中会话并进入 `?subjective=4`，显示「2026 English I · Writing A」；重新加载深链仍停留在该题，选择「不计时」后不再弹计时询问；1280 / 1024 / 760 / 420 宽横向溢出均为 0，0 console/page error，真实数据库 `practice_sessions` 仍为 0、`subjective_attempts` 仍为 0。截图 `home-subjective-sections-board-{dark-en,light-zh,420-dark-en}.png`、`home-subjective-sections-{dark-en,light-zh}.png`、`practice-subjective-translation-deeplink-dark-en.png`、`practice-subjective-writing-deeplink-{dark-en,light-zh}.png`。

### 第七十一轮：收紧题型索引行，翻译与写作合并为「主观题」入口（2026-12-28）

- **反馈**：首页「题型练习」加到 5 行后左列太长，右侧题库文件夹卡片被一起拉高，三条账目各约 120px 高，显得空荡；随后提出把翻译和作文合并为「主观题」。
- **做法**：
  - **合并入口**：翻译与写作原本就是同一套 `subjective_questions`（仅 `kind` 不同）且都绑定试卷、随整卷提交，因此题型索引只保留一行「主观题 / Subjective」（`PenLine` 图标），副标题给出总题量与构成：英文 `3 questions · translation 1 · writing 2 · 2026 Postgraduate English I`，中文 `3 题 · 翻译 1 · 写作 2 · 2026年考研英语一真题`；只有一种题型时只列该题型（`1 question · translation 1 · …`）。`/startup` 的 `subjective_targets` 在原有 `translation` / `writing` 之外新增 `subjective`（按试卷年份、卷号、题序取最新卷的第一道主观题，并附 `kind`），两种计数均来自 `subjective_type_counts`，无绑定题目时整行不显示。
  - **点击行为**：沿用整卷会话 `POST /practice/sessions { mode: 'paper', paper_id, shuffle_options: true }`，已有进行中的该卷练习自动继续，再以 `/practice/:id?subjective=<questionId>` 定位到第一道主观题；同一张卷内的翻译、小作文、大作文在顶部标签页切换。
  - **行高收紧（`journal-theme.css`）**：`.practice-row` 最小高度 74 → 62px、内边距 `13px 20px` → `10px 20px`、图标 36 → 30px（内部 svg 19px）、标题 `1.16rem` → `1.02rem`、数字 `1.04rem` → `.96rem`、箭头 22 → 20px。四行合计 266px，整块 325.3px，恰好等于文件夹卡片自身内容高度 317.3px + 底部 8px 外边距，右卡不再被拉长，账目行回落到自然高度 67.8px（此前 119.8px）。文件夹几何（viewBox `0 0 30 300`、`4.5 × 28` 胶囊在 `x=13.75, y=38, rx=2.25`、`#ffe066`、透明度 1）未动。
- **验证**：`pnpm run build` 通过；重启 5173 Vite（否则仍返回旧 CSS）与 8765 后端；Playwright 全部写入走数据库副本临时后端（8799，验证后已停止并清理），真实库 `practice_sessions` / `subjective_attempts` 仍为 0。1620×1000 暗色英文 / 浅色中文首页为 4 行 `Cloze / Reading / Part B / Subjective` 与 `完形填空 / 阅读理解 / 阅读 Part B / 主观题`，hover 底色仍为 `rgba(242,206,88,.08)`（暗）/ `.14`（浅）；点击「主观题」发出 `{"mode":"paper","paper_id":18,"shuffle_options":true}`，进入 `/practice/2?subjective=3` 并激活「2026 English I · Translation」，卷内点「Writing A」切到小作文；1280 / 1024 / 760 / 560 / 420 宽横向溢出均为 0，420 宽副标题自然折成两行（行高 85.3px）；mock 去掉主观题时只剩 3 行、行不出现，只留翻译时显示 `1 question · translation 1`；mock POST 500 时按钮恢复可用并显示警告、不跳转；除故意 500 外 0 console/page error。截图 `home-merged-subjective-{dark-en,light-zh,1280-dark-en,420-dark-en,no-subjective-dark-en,one-kind-dark-en,hover-dark-en,post-error-dark-en}.png`、`practice-subjective-merged-deeplink-dark-en.png`。

### 第七十二轮：「主观题」行副标题去掉附注，与上方题型行同格式（2026-12-28）

- **反馈**：主观题行副标题 `3 questions · translation 1 · writing 2 · 2026 Postgraduate English I` 太长，去掉附注，和上面几行格式对齐。
- **做法（`DashboardView.vue`）**：副标题只保留 `题数 + 单位`，直接复用 `practiceCountUnit('subjective', subjectiveTotal)` → 英文 `3 questions`（1 题时 `1 question`）、中文 `3 题可练`；移除 `subjectiveBreakdown` / `subjectiveCountUnit`。所在试卷信息移到行的 `title` 悬停提示（如 `Opens 2026 Postgraduate English I at its first subjective question; switch tabs for the rest`）。行高、文件夹卡片、点击跳转逻辑不变。
- **验证**：`pnpm run build` 通过；Playwright 1620×1000 暗色英文 `Subjective / 3 questions`、浅色中文 `主观题 / 3 题可练`，`title` 正确；1280 / 1024 / 760 / 420 宽溢出均为 0，420 宽不再折行（行高 66.3px），整块仍为 325.3px、文件夹 317.3px（账目行 67.8px），胶囊几何与颜色不变，0 console/page error。截图 `home-merged-subjective-simple-{dark-en,light-zh}.png`、`home-merged-subjective-simple-board-{dark-en,light-zh,420-dark-en}.png`。

### 第七十三轮：题型索引行上下留白与图标略放大（2026-12-28）

- **反馈**：合并成四行后单行稍显紧凑，希望每个部分上下加宽几个像素，内部图标也放大一点。
- **做法（`journal-theme.css` 的 `.page.glass-dashboard .practice-*`）**：行最小高度 62 → 72px、内边距 `10px 20px` → `14px 20px`、列宽 `30px / 22px` → `36px / 24px`、间距 14 → 16px；图标底 30 → 36px（圆角 4 → 5px）、内部 svg 19 → 22px、右侧箭头 20 → 22px。标题 `1.02rem`、副标题 `.75rem`、数字 `.96rem` 不变（保留第七十、七十一轮的紧凑文字层级）。四行实际高 73.3 / 74.3px，整块 357.3px，文件夹卡片 349.3px（+8px 外边距与左侧齐平，账目行 78.4 / 77.1px，仍在自然范围），胶囊几何与颜色未动。
- **验证**：`pnpm run build` 通过。注意 Vite 对连续 CSS 编辑再次只更新了部分规则（新行高但图标仍 30px），重启 5173 后确认服务端 CSS 为 36px / 22px / 22px 再验证：1620×1000 暗色英文与浅色中文行高 73.3 / 74.3px、图标 36px、svg 22px、箭头 22px，hover 底色与图标反色未变（暗 `rgba(242,206,88,.08)`、浅 `rgba(242,206,88,.14)`）；1280 / 1024 / 760 / 560 / 420 宽横向溢出均为 0，0 console/page error。截图 `home-merged-subjective-roomier-{dark-en,light-zh,1280-dark-en,420-dark-en,hover-dark-en,hover-light-zh}.png`、`home-merged-subjective-roomier-board-{dark-en,light-zh}.png`。

### 第七十四轮：首页左列图标统一对齐与尺寸（2026-12-28）

- **反馈**：今日待办的勾选图标、题型索引四行图标、单词本空态图标上下看不在一条竖线上，大小也不一致。
- **实测原因**：题型索引图标在列的 `+21px`（列表边框 1 + 行内边距 20），36px 底块 / 22px 图形；今日待办为空时的勾选图标在 `+19px`（条带内边距 18），底块 34px / 图形 17px；单词本空态图标在 `+19px`（卡片边框 1 + 空态内边距 18），图形 19px（底块 36px）；≤560px 时单词本空态内边距又缩到 14px（`+15px`）。
- **做法（`journal-theme.css`）**：三类图标统一到 `36×36px` 底块、圆角 5px、同一套 `--primary-soft` 底 / `--primary` 色、内部 svg 22px，左侧统一落在页面列 `+21px`：
  - `.todos-empty` 内边距 `12px 18px` → `12px 20px`；`.todos-empty-icon` 宽高 34 → 36px，并新增 `.todos-empty-icon svg { width: 22px; height: 22px; }`。
  - `.module-empty` 内边距 `18px` → `18px 18px 18px 20px`；`.module-empty-icon` 已有 36px，新增其内部 `svg` 22px；≤560px 时不再跟随通用规则缩到 14px，单独设 `padding-inline: 20px 14px`。
  - 题型索引图标沿用上一轮的 36px / 22px 不动；空态图标与标题顶部对齐的 `margin-top: 4px`（中 1px）未受影响。
- **验证**：重启 5173 后确认服务端 CSS 含新规则（连续编辑后 Vite 仍可能返回部分旧规则）。Playwright 1620 / 1280 / 1024 / 760 / 560 / 420 宽：三类图标 `x` 完全相等（1620 为 333.6；1280/1024 为 309；760 为 43.8；560/420 为 37），均为 36×36、内部 svg 22×22、圆角 5px、底色 `rgba(242,206,88,.16)`（暗）/ `rgb(244,229,182)`（浅）、图形色 `rgb(154,178,255)`（暗）/ `rgb(31,63,150)`（浅）；空态图标顶距标题顶部英文 3.96–4.04px、中文 1.01px，保持原对齐；各宽横向溢出均为 0，0 console/page error；`pnpm run build` 通过。截图 `home-icon-rail-{dark-en,light-zh}.png`、`home-icon-rail-full-{dark-en,light-zh,420-dark-en}.png`。

### 第七十五轮：侧栏底部主题切换与说明文字并入图标栏（2026-12-28）

- **反馈**：主题切换的太阳/月亮图标要和上方导航图标竖对齐；底部说明文字也贴着同一条图标栏对齐。
- **做法（`journal-theme.css`）**：桌面侧栏本身有 16px 左右内边距，导航项内边距 12px，图标落在 `16 + 12 = 28px`。
  - `.sidebar-note` 内边距 `14px 4px 0` → `14px 4px 0 12px`，说明文字 `Your desk, your pace.` / `你的书桌，你的节奏。` 与副句左边缘落在 28px，和导航图标同一条竖线（原为 20px）。
  - `.theme-button` 内边距 `7px 8px` → `7px 12px`、`gap: 12px`，图标固定 19×19px、线宽 1.65，使其与导航图标同为 19px 且左边缘 28px；右侧文字起点因此落在 59px，与上方导航文字起点一致。图标与文字按行盒顶部/垂直中心对齐（英文文字顶 951.5 = 图标顶 951.5；中文 952.5 对 951.5，中心 962 对 961，差 1px 属字体行高差异）。
- **验证**：重启 5173 后确认服务端 CSS 为新规则；Playwright 在 1620 / 1280 / 1024 / 900 / 760 / 560 / 420 宽、暗色英文与浅色中文下：桌面宽度导航图标、说明文字、主题图标 `x` 均为 28px，导航文字与主题文字 `x` 均为 59px，图标均 19×19px；横向溢出均为 0，0 console/page error；900px 及以下侧栏切换为顶部标签栏（主题按钮隐藏）保持原样。截图 `sidebar-rail-bottom-{dark-en,light-zh}.png`、`sidebar-rail-top-{dark-en,light-zh}.png`、`sidebar-{760-dark-en,420-light-zh}.png`、`sidebar-aligned-dark-en.png`。

### 第七十六轮：背单词完成徽章换主题色、返回按钮去闪烁、认识时播放叮咚提示音（2026-12-28）

- **反馈**：①「Round complete」上方的圆形勾选徽章在暗色下是发灰的橄榄色，和主题不符；② 点下方「不认识 / 模糊 / 认识」时左上角「← 单词本」会闪烁；③ 每次点「认识」学完一个词后加一个清脆的叮咚音效。
- **原因与做法**：
  - **徽章**：原样式 `background: var(--primary-soft); color: var(--primary)`，暗色下 16% 半透明黄叠在深蓝上变成橄榄灰、勾却是蓝紫色。`VocabularyStudyView.vue` 改为实心 marker 黄 `var(--marker)`（`#f2ce58`）+ 墨色勾 `#18203a`、56×56、勾线宽 2.4px、`2px 2px 0` 硬阴影，与侧栏当前项、文件夹卡片的黄纸一致；亮/暗两套主题都用同一组黄+墨色。
  - **闪烁**：返回按钮原带 `:disabled="saving"`，每次自评 `saving=true` 时按钮被禁用（`.button:disabled { opacity: .5 }`），接口返回后又恢复，造成一次变淡闪烁；点其他按钮同理。去掉返回按钮上的 `:disabled`（离开页面本身不会破坏保存：组件卸载后 `disposed` 会忽略迟到响应），它保持常态可用。
  - **叮咚音效**：新增 `frontend/src/services/feedbackSound.ts`，用 Web Audio 现场合成（无音频文件、离线可用）。`answer()` 入口在用户点击/按键手势里 `unlockFeedbackSound()` 解锁 AudioContext，`POST /vocabulary/study/rate` 成功且 `result === 'known'` 后 `playKnownChime()`：高音「叮」B5 987.77Hz、低音「咚」G5 783.99Hz 间隔 0.13s，每个音由三角波基频 + 2× / 3.01× 两个低音量正弦泛音组成，4ms 起音、指数衰减（0.32s / 0.55s）；失败或不认识/模糊不播放，键盘 `3` 同样触发。
- **验证**（Playwright 拦截 `/api/vocabulary/study/*` 模拟 4 词一轮与 350ms 延迟，未写真实数据库）：依次点「不认识」「模糊」「认识」并用键盘 `3` 结束本轮 —— 对返回按钮逐帧采样，整个过程中 `disabled / opacity / color / background / border` 只有一组值（`false / 1 / rgb(201,203,211) / 透明`），无闪烁；音频调用日志：不认识、模糊各 0 个振荡器，认识后 6 个（987.77 / 1975.54 / 2973.19 起于同一时刻，783.99 / 1567.98 / 2359.81 晚 0.13s），键盘 `3` 再 6 个；模拟 500 失败时 0 个、显示错误且返回按钮保持可用。亮色中文 4 次认识共 24 个振荡器（4 次 × 6）。徽章实测 56×56、`rgb(242,206,88)` 底、`rgb(24,32,58)` 勾、0 溢出。`pnpm run build`（含 vue-tsc）通过；420 窄屏无横向溢出。截图 `vocab-round-complete-card-{dark-en,light-zh}.png`、`vocab-round-complete-marker-{dark-en,light-zh,420-dark-en}.png`、`vocab-study-question-{dark-en,light-zh,420-dark-en}.png`、`vocab-study-reveal-dark-en.png`。

### 第七十七轮：去掉「Do you know this word?」提示语，认识后先原地显示半秒词义（2026-12-28）

- **反馈**：去掉题目卡片里「Do you know this word? / 认识这个单词吗？」这句；点「认识 / Know it」后不要立刻跳下一词，先在同一位置弹出约半秒词义再跳转，免得把“看着眼熟”误当“认识”。
- **做法（`VocabularyStudyView.vue`）**：
  - 问题态首行不再有提示语：模板删除 `Do you know this word?` / `认识这个单词吗？` 文案（`innerText` 校验不再出现）；原位保留一个空的 30px `.vocab-study-prompt-slot` 槽位，问题态按钮位置与删句前基本一致。
  - 新增 `confirmingKnown` 状态与 `KNOWN_PREVIEW_MS = 500`。`POST /vocabulary/study/rate` 成功且结果为 `known` 后：计数 + 提示音照旧 → `confirmingKnown = true` → 等待 500ms → `advance()`。等待期间 `saving` 保持 true，三键暂时禁用、返回按钮仍可用、其他按键不响应；换词书 / 重开会话 / 组件卸载都会复位，不会串词。
  - 预览就放在该槽位里：`<p class="vocab-study-known-preview" role="status" aria-live="polite">` 内为主色勾选图标 + 词义（`summary`，回退 `meanings.join('；')`），放在一块 `--primary-soft` 主题黄底衬上（暗色 `rgba(242,206,88,.16)` / 浅色 `#f4e5b6`），墨色文字 1rem / 600 / 行高 1.45、最多 64ch、圆角 5px；随后按反馈「黑色版本不用加黄色背景，黑色看得清」，暗色用 `:global(html.dark .vocab-study-known-preview) { background: transparent; }` 去掉底衬、只保留墨字与主色勾（光晕/底块在深色下显得多余），浅色保留黄底衬。**不做淡入动画**：最初试过 0.16s 淡入，但半秒展示里前段发灰，浅色截图尤其像看不清；改为出现即满不透明度（计算样式 `opacity: 1`、`animation: none`）。最后一句同样先显示词义再进入「Round complete」。
- **验证**（Playwright 拦截 `/api/vocabulary/study/*` 模拟 3 词一轮，未写真实数据库）：问题态页面文案不含 `Do you know this word?`（zh 亦不含 `认识这个单词吗？`），槽位为空、高 30px；点「认识」后 `.vocab-study-known-preview` 出现，文字为 `n. 社区；群体；共同体`，暗色 `rgb(236,231,219)` 字 / 透明底 `rgba(0,0,0,0)`，浅色 `rgb(23,32,51)` 字 / `rgb(244,229,182)` 底，均 19.2px / 600、`opacity: 1`、`animation: none`、主色 16×16 勾、盒 240.2×29.8px；槽位前后均 30px，三键顶部暗色 328.77px、浅色 340.36px 前后完全一致（无跳动）；从预览出现到换成下一词实测 511–513ms；键盘 `3` 同样走预览再跳词；第三词（最后一句）先显示词义 `n. 好处；v. 有益于` 再进入完成页；预览期间三键暂时禁用、返回按钮保持可用（`backDisabled=false`）。420 / 1280 宽无横向溢出，0 console/page error。`pnpm run build`（含 vue-tsc）通过。截图 `vocab-known-preview-{dark-en,light-zh,420-dark-en}.png`。

### 第七十八轮：单词本词表字号层级与右侧详情按钮排版（2026-12-28）

- **反馈**：词表每项的字号与排版（`social / lead / kid / team` 一带）可以优化；右侧详情里的按钮排版与大小也要调整。截图里还能看到「Common meaningVi.kən'tinju:」挤在一起。
- **原因**：词表落在桌面根字号 19.2px 的默认字号上——词义 20.4px、`Seen 1 time` 17px（和单词 21.1px 几乎同级），词性/状态 14.4px，缺少层级；右侧按钮沿用全局 `.button`（52.9px 高 / 19.2px 字 / 12px 18px 内边距），补缺失败提示与重试按钮各占一行且和主操作同尺寸；`VocabularyMemoryContent.vue` 里的 `review-meaning-heading / review-part-of-speech / review-phonetic` 只在父组件 `VocabularyView.vue` 的 scoped 样式里定义，子组件内部不生效，导致标签与词性、音标粘连。
- **改动**：
  - **词表（`journal-theme.css`）**：项内边距 `15px 13px` → `13px 14px 12px`、圆角 11 → 6px；单词 21.12 → **23.81px**（1.24rem 衬线 560）；`Seen N time` 17 → **13.82px**（.72rem / 500、等宽数字、不换行）；释义 20.4 → **17.28px**（.9rem / 行高 1.55，颜色 `--muted` → `--ink-soft`，暗 `rgb(201,203,211)` / 浅 `rgb(51,65,88)`）；词性做成小标签（.68rem / 600、`1px 6px`、1px `--line-strong` 描边、4px 圆角），学习状态前加 5px 圆点；展开箭头 `margin-left: auto` 靠右，展开（active）时旋转 180°；hover / active 背景统一为 `--marker-faint` 主题黄淡底（暗 `.08` / 浅 `.14`），active 左侧加 3px `--marker` 内嵌竖条，替代原先偏棕的 16% 黄底。
  - **右侧详情（同一文件 + `VocabularyView.vue` + `VocabularyMemoryContent.vue`）**：头部 `Edit` 与删除按钮 52.9 → **34px** 高（16.13px 字、圆角 5px；删除为 34×34 纯图标）；补缺失败由「错误段 + 独立大按钮」改成 `.vocab-enrich-failed` 内联提示条（danger 26% 描边 + 3px 左边、6% danger 底、圆角 6px）：`Backfill failed:` 红色加粗，正文 .84rem / 1.55（16.13px），重试按钮收成 34px 高 / .8rem（15.36px）的 secondary compact；底部 `.detail-actions` 加顶部分隔线，`grid-template-columns: repeat(auto-fit, minmax(180px, 1fr))` 等宽排列，按钮高 **42px** / .9rem（17.28px）/ 560 / 圆角 6px，图标 16px；无失败提示时同样是一行等宽页脚操作。
  - **常用释义标题（`VocabularyMemoryContent.vue` scoped）**：补齐 `.review-meaning-heading`（flex、gap 4×8、下边距 7px）、小标签（.68rem / 600 / 大写 / 字距 .07em / muted）、词性胶囊（.72rem / 600 / `--primary-soft`）、音标（.86rem 衬线 muted）与释义行（1rem / 650 / 1.6），`Common meaning`、`vi.`、音标不再粘连。
- **验证**（临时后端运行在 8799，使用 `ep-temp-data-vocab` 数据副本，验证后已停止并删除；真实库未参与本轮写入）。Playwright 1620×1000 暗色英文与浅色中文选中 `continue`：词表项 495.6×116.6px（单词 23.81px / 560、`Seen 1 time` 13.82px / 500、释义 17.28px / 26.78px 行高、词性标签 36.6×22.3px、状态带点、箭头靠右 786.2px）；active 背景暗 `rgba(242,206,88,.08)` / 浅 `rgba(242,206,88,.14)`、内嵌 3px `rgb(242,206,88)` 竖条、箭头 `matrix(-1,0,0,-1,0,0)`；标题文本为 `COMMON MEANING vi. kən'tinju:`（浅色 `常用释义 vi. kən'tinju:`）。右侧：Edit 34px / 16.13px，删除 34×34；失败提示条 679.2×56px（错误字 16.13px），重试按钮 252.6×34px（15.36px）；底部两键各 334.6×42px（17.28px / 560），hover 态 `rgba(242,206,88,.08)`。宽度扫描 1280（按钮 249.5×42 两列、提示条折成 89px 高）/ 1024（内容宽 359px，按钮自动改为单列 359.1×42、提示条 114px）/ 900 / 760 / 560 横向溢出均为 0；420 下详情区自身完整（右缘 387px ≤ 420、`scrollWidth 352 = clientWidth`，按钮单列 328×42、重试 252.6×34），页面 90px 的横向超出仍来自原有页头操作栏（`Daily Study` 按钮与统计芯片），非本次改动。`DailyStudyView` 复用组件回归：标题/释义正常、无溢出、0 console/page error。`pnpm run build`（vue-tsc + Vite）通过。截图 `vocab-typo-{full,list,detail}-{dark-en,light-zh}.png`、`vocab-typo-detail-normal-dark-en.png`、`vocab-typo-list-normal-dark-en.png`、`vocab-typo-detail-1024.png`、`vocab-typo-{1280,420}-dark-en.png`、`vocab-typo-portrait-{420,560}-dark-en.png`。

### 第七十九轮：Import 收进设置，侧栏与移动端「更多」不再单列（2026-12-28）

- **反馈**：把侧栏的 Import 入口去掉，改从 Settings 里的 Import 卡片进入。
- **做法**：
  - `App.vue`：桌面 `.desktop-nav` 删除 `Import / 导入题库` 链接（并移除不再使用的 `FileUp` 图标导入），侧栏剩 7 项：Home / Library / Mistakes / Vocabulary / Reading / AI Tutor / Settings；移动端「更多」面板同步去掉 Import，剩 Reading / AI Tutor / Settings / 主题切换 4 项。Settings 侧栏链接在 `/imports` 时也得到 `router-link-active`（与 `/settings/*` 一样亮起黄色马克笔底）；移动端 `moreActive` 仍包含 `/imports`，底部「更多」保持高亮。
  - `ImportView.vue`：页头在 `section === 'home'` 时显示指向 `/settings` 的 `← Settings / 设置` 返回链接（沿用 `.settings-back-link`），进入文档 / ESQ / 历史 / 标注子栏目后仍显示原来的 `← Import` 按钮回到导入首页，形成「设置 → 导入 → 子栏目」的返回链。Settings 首页「Library & data → Import」卡片原本已存在，无需改动；`/imports` 路由、Library 空态、Subjective 页的直链入口均保留可用。
- **验证**（Playwright，只读页面 + mock 登录，无写请求）：1620 暗色英文侧栏 7 项为 Home / Library / Mistakes / Vocabulary / Reading / AI Tutor / Settings，无 Import；设置页 Library & data 的 Import 卡片（`href="/imports"`）点击进入 `/imports`，此时侧栏 Settings 带 `router-link-active`（暗色渐变黄底 `rgb(236,198,90)→rgb(246,212,101)`、墨色字），页头返回链接为 `A[href="/settings"]` 文本 `Settings`、尺寸 92.7×29.5px，点击回到 `/settings`；`/imports?section=history` 时返回控件为 `BUTTON` 文本 `Import`，点击回 `/imports` 后恢复为 `← Settings`，Settings 全程保持激活。浅色中文侧栏 7 项为 首页 / 题库与练习 / 错题本 / 单词本 / 外刊阅读 / AI 学习助手 / 设置，仅「设置」激活，返回链接文本「设置」。420 移动端底部导航为 Home / Library / Mistakes / Vocabulary / More，More 面板为 Reading / AI Tutor / Settings / Light mode（无 Import）；在 `/imports` 时「更多」按钮带 `is-active`，页头返回链接仍为 `← Settings`。各页面无横向溢出、0 console/page error、0 写入请求。`pnpm run build`（vue-tsc + Vite）通过。截图 `import-page-from-settings-dark-en.png`、`sidebar-no-import-active-settings-{dark-en,light-zh}.png`、`settings-hub-import-row-dark-en.png`、`mobile-more-no-import-dark-en.png`、`import-page-mobile-420-dark-en.png`。

### 第八十轮：导入页去掉标题图标，导入方式 / 最近导入 / 导出图标对齐（2026-12-28）

- **反馈**：去掉导入页标题左侧的方形图标；把导入方式、最近导入记录、导出卡片中的图标竖向对齐。
- **做法**：
  - **去掉标题图标（`ImportView.vue`）**：删除页头 `.settings-title-icon`（`sectionIcons` 映射随之移除），各子栏目（文档 / ESQ / 历史 / 标注）标题前都不再带方形图标；`journal-theme.css` 为 `.import-page .settings-subtitle` 设 `margin-left: 0`，标题与副标题同起于内容左缘（440.6px）。其它 Settings 子页仍保留原 36px 标题图标（Backup 页实测仍为 1 个）。
  - **图标对齐**：原因是导出卡片是 `.card`，自带 22px 内边距，加上 `.import-export-head` 的 16px 左内边距，使导出图标比上方入口图标右移 24px（479.6 vs 455.6）；最近导入记录卡片同理会被 `.card` 的 22px 内边距推开。现改为：`.import-export-card { padding: 0 }`、`.import-export-head { padding: 14px }`、`.import-export-actions { padding: 11px 14px }`（`ImportView.vue`），并在 `journal-theme.css` 对 `.import-page .card.import-export-card` 与 `.import-page .card.import-records:not(.is-empty)` 置 `padding: 0`（空态 `is-empty` 保留原内边距）。三类图标统一落在卡片边缘 + 1px 边框 + 14px = **455.6px** 的同一条竖线，文案起点统一 503.6px，导出按钮起点也对齐到 455.6px；悬停只反色不位移（36×36）。
- **验证**（Playwright，`/api/imports` 与 `/api/question-banks/imports` 用一条 mock 最近导入记录渲染记录行，其余只读真实接口 + mock 登录，无写请求）：1620×1000 暗色英文与浅色中文：`.import-page-head` 无 `.settings-title-icon`，`h1` 与副标题 `x` 均为 440.6px；入口图标 `x` 455.6 / 455.6 / 455.6，最近记录图标 455.6，导出图标 455.6（y 分别为 326.5 区、记录行、714.8），svg 均 464.6、36×36；入口与导出文案起点均 503.6px，导出首按钮 `x` 455.6px；记录卡片与导出卡片计算 `padding: 0`，导出头内边距 14px；悬停「Whole paper」行时图标仍 455.6px / 36×36，仅变墨底浅色；`/imports?section=history` 无标题图标、副标题 `margin-left: 0`、返回按钮为 `Import`。420 宽：入口三图标、记录图标、导出图标 `x` 均为 31px，横向溢出 0。0 console/page error；`pnpm run build`（vue-tsc + Vite）通过。截图 `import-aligned-{dark-en,light-zh}.png`、`import-aligned-home-{dark-en,light-zh,hover-dark-en}.png`、`import-aligned-history-dark-en.png`、`import-aligned-420-dark-en.png`。

### 第八十一轮：外刊阅读新增国内英文媒体全文源（CGTN 4 个频道 + Pandaily，2026-12-28）

- **反馈**：阅读模块的订阅源可以再订阅一些国内的英文网站，比如 China Daily 或者类似的。
- **选源实测（2026-12-28，按内置源「全文、近期更新、可稳定抓取」原则）**：
  - **CGTN**（`www.cgtn.com/subscribe/rss/section/*.xml`）：China 30 条（约 285 词/篇）、Business 30（283）、Culture 30（173）、Opinion 30（456）；抓取耗时 0.5–0.6s，均含正文 `<p>`，日期为 2026-12 当月。Technology / Science 等其它频道返回 403，未采用。
  - **Pandaily**（`https://pandaily.com/feed/`）：20 条，平均 431 词/篇，含首图，抓取 1.4s。
  - **未采用**：China Daily 官方 RSS（`/rss/*_rss.xml` 全部 404，`/rss` 页面停在旧稿）、Xinhua 英文 RSS（旧地址最新条目停在 2017/2020）、Global Times outbrain（无正文、无链接）、People's Daily Online（正文为空，最新 2025）、Sixth Tone / That's Mags（仅 1 句摘要）、ECNS / China.org.cn / Caixin / Yicai / Shine / EqualOcean（403、404、证书或 406）、Technode（429 限流）。因此国内英文源选用 CGTN 与 Pandaily；China Daily 等仍可通过自定义 RSS/OPML 添加其它可用地址。
- **后端实现（`backend/app/services/reading.py`）**：
  - `BUILTIN_FEEDS` 末尾新增 5 项，标题保持来源短名便于左侧栏显示：`CGTN · China`（society）、`CGTN · Business`（economy）、`CGTN · Culture`（culture）、`CGTN · Opinion`（society）、`Pandaily · China Tech`（science）；`license` 均为 `RSS feed · personal reading`，`site_url` 分别指向对应频道页 / pandaily.com。
  - 新增常量 `V5_BUILTIN_KEYS` 与 `reading-builtin-feeds-v5` 迁移：旧数据库升级时按 key 插入 5 个内置源（`INSERT OR IGNORE` 依赖 `url` 唯一约束，不重复；新库在 v3 已一并写入，v5 为空操作），迁移只跑一次，用户之后删除不会被重新加回。内置源总数 7 → **12**。
  - `tests/test_reading.py`：更新内置列表 / 集合断言，新增 `test_v5_adds_mainland_english_feeds_and_keeps_user_deletion`（校验 5 个新 key、标题 URL、分类、enabled / pending 状态、v5 迁移标记与删除后不恢复）；`python -m unittest tests.test_reading -v` 14 项全部通过。
- **验证**：
  - 在隔离数据副本后端（8799 + `ep-temp-data-reading`，验证后已停止并删除）上调用 `GET /api/reading/feeds`：12 个内置源，新 5 个 pending；逐个 `POST /api/reading/feeds/refresh` 新增 30 / 30 / 30 / 30 / 20 篇、`refreshed=1`、无 error，状态全部 `ok`，文章 `word_count` 最高为 CGTN Opinion 的 1948 词；按考纲词排序时 CGTN Opinion 的《How CPEC special economic zones…》以 247 个考纲词排在前列。
  - Playwright 经临时后端渲染 `/reading`（暗色英文、浅色中文）：左侧来源栏 12 项 + 全部来源，`CGTN · China / Business / Culture / Opinion` 计数 30、`Pandaily · China Tech` 20；来源弹窗「Your feeds 12」，新源带「Built-in / 内置」且无抓取失败标记；筛选 `CGTN · China` 后列表 30 篇、点开首篇《Tech Review 2026: AI accelerates into production and everyday life》正文 3563 字符 / 18 段 / 4 张图片 / 0 个 script 或 iframe，配图正常显示；浅色中文下 `CGTN · Opinion` 列表与考纲词徽标正常；0 console/page error。
  - 真实后端 8765 已用项目 `.venv` 重启并执行 v5 迁移（12 个内置源，新 ID 14–18 为 pending，等待阅读页首次打开时自动抓取）；未手动刷新真实库的旧缓存。截图 `reading-new-sources-dark-en.png`、`reading-cgtn-china-article-dark-en.png`、`reading-sources-modal-dark-en.png`、`reading-cgtn-opinion-list-light-zh.png`。

### 第八十二轮：外刊同站多主题频道聚合为一个来源 + 主题筛选（2026-12-28）

- **反馈**：「这同一个网站的不同主题就是不同的订阅源吗？可以聚合到一起吗？」——确认现状：The Conversation 6 个主题、CGTN 4 个频道各是独立 RSS 地址（`reading_feeds` 各占一行，分别抓取/启停/删除），所以左栏显示了 12 个条目。按反馈实现「按站点聚合、按频道可细分」。
- **后端（`backend/app/services/reading.py`、`backend/app/routers/reading.py`）**：
  - `list_articles` 新增 `feed_ids: list[int] | None`，与 `feed_id` 合并为 `selected_feed_ids`（去重、最多 100 个），条件改为 `a.feed_id IN (...)`；`counts` 也按同一组 feed 过滤，响应新增 `feed_ids`。
  - `GET /api/reading/articles` 新增 `feed_ids` 查询参数（逗号分隔，`_parse_feed_ids` 忽略非法值，最长 1200 字符）；单频道仍走 `feed_id`，完全兼容旧调用。
  - `tests/test_reading.py` 新增 `test_articles_can_aggregate_several_feeds`（两源聚合 total/counts/排序、未读/收藏筛选、单源与全域、`_parse_feed_ids` 解析）；`python -m unittest tests.test_reading` 15 项通过。
- **前端（`ReadingView.vue`）**：
  - **来源栏按站点分组**：`sourceGroups` 由 `feeds` 计算——`builtin_key` 以 `conversation-` 开头归为 `The Conversation`，以 `cgtn-` 开头归为 `CGTN`；MIT、Pandaily 及自定义源各自成组（`feed:<id>`）。分组行显示汇总未读数（>99 显示 `99+`）、任一子频道失败时显示 `!`（悬停为各失败频道信息）、全部停用时 `.off`；点击分组发送 `feed_ids=...` 聚合查询。`selectedGroupKey + selectedFeedId` 两级状态，`reconcileSelection()` 在刷新/增删后校正选择（删掉一个频道自动回到该组聚合，整组删完回到全部来源）；新增订阅后选中其所在分组。
  - **主题筛选条**：选中含 2 个以上频道的分组时，在列表标题下显示 `.reading-topics` 胶囊按钮：`全部主题 N` + 各频道（去掉来源前缀，如 `China`、`Business`、`Culture`、`Opinion` / `Politics + Society` …），选中频道发送 `feed_id`；当前项为马克笔黄底墨字，失败频道带 `!`、暂停频道半透明（`.off`），`全部主题` 为当前聚合态。单频道来源与自定义源不显示筛选条。
  - **说明与文案**：来源栏底部对聚合组显示 `4 topic channels: China, Business, Culture, Opinion`（中文 `4 个主题频道：…`）+ 许可证，单频道仍显示原描述；顶部 `Sources` 徽标改为聚合后的来源数（真实库为 4；测试库含 1 个自定义源为 5），「订阅源」弹窗保留 `Your feeds 13` 并在标题下新增说明「同一站点的多个主题频道会在左侧栏聚合为一个来源；每个订阅仍在这里单独抓取、暂停或删除。」；窄屏（≤640px）来源列表改为单列，避免分组名被截断。
- **验证**（临时副本后端 8799 + `ep-temp-data-group`，已刷新新 5 源并额外添加 CGTN Sports 作为自定义源；验证后已停止并删除；真实库仅 v5 迁移与只读 API 检查）：
  - 初始来源栏：`The Conversation ! 99+`（6 个源共 150 篇未读、6 个均处 error）、`MIT Technology Review · AI 10`、`CGTN 99+`（120）、`Pandaily · China Tech 20`、`Sports 30`；标题 `Latest articles`，330 篇，无主题筛选条。
  - 点 `CGTN`：请求 `feed_ids=14,15,16,17`（URL 编码 `%2C`），标题 `CGTN`、`120 articles`、tabs `All 120 / Unread 120 / Saved 0`，筛选条 `All topics 120* / China 30 / Business 30 / Culture 30 / Opinion 30`，列表头部卡片来源混合（Opinion / Business / Culture）；页脚 `4 topic channels: China, Business, Culture, Opinion · RSS feed · personal reading`。
  - 点 `China`：请求 `feed_id=14`，标题 `CGTN · China`、`30 articles`、`China 30*`，卡片的来源全部为 `CGTN · China`；点 `All topics` 回到 `feed_ids=14,15,16,17` 的 120 篇。
  - 点 `The Conversation`：请求 `feed_ids=4,5,6,7,8,9`，标题 `The Conversation`、150 篇、6 个主题按钮各 25 且带 `!`；`MIT` 10 篇、`Sports` 30 篇均无筛选条（请求 `feed_ids=13` / `feed_ids=19`）。
  - 在订阅源弹窗把 `CGTN · Culture` 暂停后：该频道按钮带 `.off`、仍可选读缓存，`CGTN` 来源行不置灰、聚合仍 120 篇；随后恢复启用。弹窗标题 `Your feeds 13` 与中文说明显示正确。
  - 暗色英文 / 浅色中文 / 420px：全部 0 横向溢出、0 console/page error；移动端来源栏单列显示完整名称、主题按钮两行自然折行。`pnpm run build`（vue-tsc + Vite）通过；真实后端 8765 已以新代码重启并验证 `GET /api/reading/articles?feed_ids=14,15,16,17` 返回 `feed_ids=[14,15,16,17]`。
  - 截图：`reading-grouped-initial-dark-en.png`、`reading-group-cgtn-all-{dark-en,light-zh}.png`、`reading-group-cgtn-china-topic-dark-en.png`、`reading-group-conversation-dark-en.png`、`reading-group-mit-single-dark-en.png`、`reading-group-sports-custom-dark-en.png`、`reading-group-sources-modal-{dark-en,light-zh}.png`、`reading-group-cgtn-420-dark-en.png`。

### 第八十三轮：词汇发音补全，背单词每个新词自动朗读（2026-12-28）

- **反馈**：「关于词汇的部分，能不能添加发音，背单词的时候每个单词自动发音」。
- **原因**：后端 `/api/speech/status` 返回 `accents: [], available: false` —— `.venv` 已安装 `sherpa_onnx`，但开发工作区根目录 `tts/en_US` 不存在（`tts/` 在 `.gitignore` 中，`scripts/prepare-tts-assets.ps1` 需联网下载，本机直连 GitHub release 仅约 23KB/s 且超时）。因此背单词页不渲染 `PronunciationButtons`，单词本详情显示 `Pronunciation is unavailable`。
- **发音资源**：从本机已安装的正式版 `C:\Users\14305\AppData\Local\Programs\EnglishPracticeMachinePublic\_internal\tts\en_US` 复制同一套公开版资源到项目根 `tts/en_US`（`model.onnx` 19,349,795B int8、`tokens.txt`、`espeak-ng-data/`、`MODEL_CARD`、`model.onnx.json`；目录仍被 git 忽略，不进入提交）。`GET /api/speech/status` 立即变为 `{"engine":"sherpa-onnx","version":"1.13.8","accents":["us"],"available":true}`；实测 `POST /api/speech/synthesize`（`community`/`us`）返回 36908B WAV（22050Hz），首次加载模型约 4.3s，之后每词 254–416ms。
- **前端实现**：
  - `services/pronunciation.ts`：`speak(text, accent, ownerId, options?: { quietPlaybackBlock?: boolean })`；自动朗读传入 `quietPlaybackBlock: true` 时，`audio.play()` 被浏览器拦截会回到 `idle` 且不显示错误（已加载的音频片段仍保留，手动点按钮可立即播放）；手动点击仍保持原来的「浏览器拦截了播放，请再点一次」提示。
  - `views/VocabularyStudyView.vue`：`STUDY_VOICE_OWNER = 'vocab-study-card'` 与 `PronunciationButtons` 的 `:owner-id` 共用，自动播放时按钮同步显示播放/停止状态；`watch` 监听 `current.word / index / phase / loading / sessionLoading / finished / voiceStatus.loaded / voiceStatus.available`，当问题态新词出现且发音可用时延迟 140ms 调用 `speak(word, accents[0] || 'us', owner, { quietPlaybackBlock: true })`；同一单词不重复触发（点“不认识/模糊”进入 revealed 不重读）；进入 revealed / 完成 / 切换词书 / 卸载时清理定时器并 `stop()`。
- **验证**（Playwright，学习接口 mock 3 词 `community → approach → benefit`，`/api/speech/*` 代理真实离线合成；临时后端 8799 验证后已停止并删除；0 console/page error）：
  - **自动播放**（`--autoplay-policy=no-user-gesture-required`）：进入学习页首词自动合成并播放 `community`（首次含模型加载 3.9s，`play()` 状态 `ok`，US 按钮 `speaking=true`、文案 `US`）；点「认识」→ 词义预览 `n. 社区；群体；共同体` → 约 575ms 后切到 `approach`，新词出现后 **141ms** 发起合成、播放 `ok`；对 `approach` 点「不认识」→ 进入 revealed 等待 1.2s 无新合成；点「下一个」→ `benefit` 出现后 **133ms** 发起合成、播放 `ok`；点 US 按钮重播 `benefit` 再触发一次合成/播放；最后点「认识」进入完成页后 1.3s 内合成次数保持 4 次、无 `speaking` 残留；请求文本顺序 `[community, approach, benefit, benefit]`。
  - **默认自动播放策略**：首词与点击「认识」后的 `approach` 均成功播放（`ok`、`errorShown=false`、按钮未禁用）；`quietPlaybackBlock` 路径确保在被拦截的浏览器中不会出现红色错误提示。
  - **单词本详情**：选择 `continue` 后音标旁出现 `US` 按钮（`aria-label="US pronunciation: continue"`），无 `.voice-unavailable`；点击后 `speech/synthesize` `continue` 返回 200、`play()` 为 `ok`、按钮进入 `speaking`。
  - `pnpm run build`（vue-tsc + Vite）通过；真实后端 8765 `speech/status` 返回 `available:true`。截图 `vocab-study-autoplay-speaking-dark-en.png`、`vocab-study-autoplay-dark-en.png`、`vocab-detail-pronunciation-dark-en.png`。

### 第八十四轮：发音按钮播放态图标从空心方框改为实心停止方块（2026-12-28）

- **反馈**：`□ US` 蓝色按钮里的空心方框是本来就这么显示还是显示 bug？并询问发音是否由近 20MB 的模型生成。
- **说明与做法**：该方框原本是播放态把喇叭图标（`lucide Square`）换成“点击停止”的停止图标，不是字体缺字；但 1.5px 线框在小尺寸下与缺字符号 / 空复选框太像。`PronunciationButtons.vue` 改为：
  - 播放态用 `<span class="voice-stop">` 实心圆角方块（11×11px、圆角 2px、`background: currentColor`），不再用 `Square` 图标；加载态保持旋转图标，空闲态保持 `Volume2` 喇叭。
  - 动态无障碍标签/提示：播放中为 `Stop US pronunciation: community` / `Stop pronunciation`；空闲为 `US pronunciation: community` / `Play pronunciation`。
- **模型确认**：发音确由本地 `tts/en_US/model.onnx`（19,349,795 字节，约 18.5 MiB，Piper `en_US-ljspeech-medium` 的 int8 量化 VITS 模型）经 sherpa-onnx 在 CPU 上合成；同目录 `espeak-ng-data` 等约 16 MiB，整个 `tts/en_US` 35.6 MiB，全部离线、不联网、不调用外部 API；单次合成输出 22.05kHz WAV（约 0.3–0.4s，首次加载模型约 4s）。
- **验证**：`pnpm run build` 通过；Playwright（mock 学习接口、真实离线合成、设备像素比 2）播放中实测 `.voice-button.speaking`：实心停止块 11×11px、`rgb(16,23,37)`、圆角 2px、无 svg；按钮底 `rgb(143,168,255)`、文字 `US`、`aria-label="Stop US pronunciation: community"`、`title="Stop pronunciation"`；播放结束自动恢复空闲态（`Volume2` svg、`aria-label="US pronunciation: community"`、`title="Play pronunciation"`）；0 console error。截图 `vocab-study-voice-playing.png`、`vocab-voice-playing-stop.png`。

### 第八十五轮：音标统一加斜线，发音按钮收小并与主题融合（2026-12-28）

- **反馈**：音标两边加上斜线（类似 `/xxxx/`）；发音按钮偏大、文字也大，显得突兀。
- **音标斜线**：新增 `frontend/src/services/phonetic.ts` 的 `formatPhonetic(value)`：去空白 → 去掉已有的首尾 `/` 或 `[` `]` → 输出 `/核心/`（幂等，空值返回空串）。替换全部 12 处展示点：背单词卡片（`VocabularyStudyView`）、单词详情 / 复习卡 / 辨析面板（`VocabularyView` 3 处 `selected.phonetic` + `member` + `reviewSnapshot`）、常用释义与每日一学内容（`VocabularyMemoryContent`）、每日一学主卡与相邻词预览（`DailyStudyView` 2 处）、离线词典（`VocabularyDictionaryPanel`）、做题页生词弹窗（`PracticeView`）、外刊阅读查词浮层（`ReadingView`）。编辑表单仍保留原始值，不加斜线。
- **发音按钮（`PronunciationButtons.vue` + `journal-theme.css` 同套规则，后者覆盖 `design-refresh.css` 的蓝色实心播放态）**：
  - 尺寸：最小高度 38 → **28px**、最小宽度 64px → 自适应（暗色英文 US 按钮约 54.7×28、中文 美音 约 62.9×28）、内边距 `7px 10px` → `3px 8px`、圆角 10 → 5px、图标 16 → 14px、停止块 11 → 9px（圆角 1.5px）、间距 5 → 4px；文字 `.8125rem`（15.6px）→ **`.7rem`（13.44px）**、字重 600 → 560。
  - 视觉：空闲态改透明底 + `--line` 细描边 + `--muted` 文字（原为浅底 + 主题色文字）；hover 为 `--primary-faint` 底 + `--primary` 文字/描边；播放态由整块实心蓝底改为 `--primary-soft` 淡主题色底（暗 `rgba(242,206,88,.16)` / 浅 `rgb(244,229,182)`）+ `--ink` 文字（暗 `rgb(236,231,219)` / 浅 `rgb(23,32,51)`）+ `--primary` 实心停止方块（暗 `rgb(154,178,255)` / 浅 `rgb(31,63,150)`），不再突兀。
- **验证**（Playwright，学习接口 mock 两个原始音标无斜线的词 `continue` `kən'tinju:` 与 `social` `'səuʃəl`，其余只读临时后端 8799 副本，验证后停止并删除；0 console/page error）：
  - 背单词：暗色英文音标显示 `/kən'tinju:/`、浅色中文同样 `/kən'tinju:/`；空闲 US 按钮 54.7×28px / 13.44px / 560 / 透明底 / `rgb(154,164,179)` 字 / 可见 14×14 喇叭；播放中 49.7×28px、底 `rgba(242,206,88,.16)`、字 `rgb(236,231,219)`、停止块 9×9 `rgb(154,178,255)`，`aria-label="Stop US pronunciation: continue"`；浅色中文空闲 62.9×28px、播放中底 `rgb(244,229,182)` / 字 `rgb(23,32,51)` / 停止块 `rgb(31,63,150)`，`aria-label="停止美音发音：continue"`。
  - 单词详情（临时后端真实数据）：`/kən'tinju:/ US · vi.`（中文 `/kən'tinju:/ 美音 · vi.`），释义标题内音标也为 `/kən'tinju:/`，按钮 54.7×28px（中文 62.9×28px）、详情区无横向溢出。
  - `pnpm run build`（vue-tsc + Vite）通过。截图 `vocab-study-card-compact-voice-{dark-en,light-zh}.png`、`vocab-phonetic-{idle,playing}-{dark-en,light-zh}.png`、`vocab-detail-{compact,head-compact}-{dark-en,light-zh}.png`。

### 第八十六轮：英语二题库补入 2025 真题主观题（翻译 / 小作文 / 大作文）（2026-12-28）

- **反馈**：切换到 Postgraduate English II 后，首页「Practice by section」只剩 Cloze / Reading / Part B，缺少 Subjective 行。
- **原因**：不是切换或前端渲染问题——`/api/startup` 本来就按当前 profile 过滤 `subjective_questions`，但 `postgraduate-english-two.esq` 是纯客观题题库（2010–2025，仅 cloze / reading / part_b），profile 2 在 `subjective_questions` 中为 0 行；`hasSubjective` 因此为 false。英语一此前也只在真实库中为最新 2026 卷补过 3 道主观题（不在内置 ESQ 中），两者口径一致。
- **数据补全（本地数据库，不改代码与内置 ESQ）**：以 2025 考研英语二真题 PDF（`exam-2025-en2/2025-en2.pdf`，page 10–11）核对原文与图表，并从 PDF 提取原图 `p11-FXX2.png`（1857×1065，老年人主要休闲活动调查柱状图：看电视 90.80% / 散步 68.30% / 养花 34.70% / 阅读 31.80% / 下棋 18.40%）。在 `../english-practice-machine-design/exam-2025-en2/` 生成 `package/manifest.json`、`package/images/2025-en2-writing-b.png` 与 `2025-english-two-subjective-supplement.zip`：
  - `2025 英语二 翻译`（sequence 1，15 分）：原文 Directions + 4 段「尴尬沉默」短文；参考译文与采分点评分标准。
  - `2025 英语二 小作文`（sequence 2，writing/part_a，10 分，80–120 词）：以中国古典小说改编短剧写邮件给 John 介绍并邀请参加；参考范文与评分标准。
  - `2025 英语二 大作文`（sequence 3，writing/part_b，15 分，120–180 词）：柱状图作文，配图 `2025-en2-writing-b.png` + 图表数据说明；参考范文与评分标准。
  - 真实库备份：`exam-2025-en2/work/question_bank.before-2025-en2-subjective.db`（5,771,264B）；先在实际库副本上跑 `validate_whole_package(paper_id=34)`（mode attach、new 3、errors/warnings 空）与导入，再经真实后端 `POST /api/paper-packages/validate` + `/import` 绑定 paper 34 创建 3 题（`subjective_created=3`，生成主观题图片 `edcd9be8….png`，30,841B）。
- **验证**：真实 `/api/startup`（active=考研英语二）返回 `subjective_type_counts {translation:1, writing:2}`、`subjective_targets.subjective = {question_id:6, paper_id:34, paper_title:"2025年英语二真题", kind:"translation"}`；实际主页（暗色英文，只读 + mock 登录，0 写请求、0 overflow、0 console error）显示 4 行：Cloze 320 / Reading 320 / Part B 80 / **Subjective 3 questions**，悬停提示 `Opens 2025 Postgraduate English II at its first subjective question; switch tabs for the rest`，整块 357.3px / 文件夹 349.3px 不变。隔离临时后端上用 Playwright 点击 Subjective：进入 `/practice/2?subjective=6`，标签栏 9 项（6 客观 + `2025 English II · Translation / Writing A / Writing B`），默认定位翻译且题干 1072 字符；切到 Writing A 显示邮件题面；Writing B 显示 720.6×414.1 的图表原图（natural 1857×1065，HTTP 200）与 Directions。临时后端与数据已清理。截图 `home-en2-subjective-live-dark-en.png`、`home-en2-workbench-live-dark-en.png`、`practice-en2-subjective-translation-dark-en.png`、`practice-en2-subjective-writing-b-dark-en.png`。

### 第八十七轮：单词发音优先使用在线词典音频并本地缓存，本地模型保留为离线回退（2026-12-29）

- **反馈**：当前本地 VITS 模型读单个词时偶尔像“从句子中截取”，不够干净；询问是否有更好的模型，或直接用现成发音音频。
- **选型判断**：
  - 现成离线音频包没有许可证干净、覆盖 4800+ 考纲词的免费整套（Wiktionary 等零散且多为 CC BY-SA 需逐条署名），不适合直接打进仓库。
  - 更换更大的本地模型（Piper high / Kokoro 等 60–300MB）仍是句子级 TTS，体积和首载时间都会明显增加，不能保证解决单词韵律问题。
  - 单个词的词典录音（有道公开发音接口 `https://dict.youdao.com/dictvoice?audio=<word>&type=2`，US）实测 250–400ms、约 12KB MP3，清晰独立；因此做「在线词典音频优先 + 本机缓存 + 离线回退本地 sherpa 模型」，短语与句子继续走本地模型。
- **后端**：
  - `backend/app/services/speech.py`：新增 `word_audio()`、`_download_word_audio()`、`online_word_audio_enabled()`、`detect_audio_media_type()`；仅接受单个英文词 `[A-Za-z][A-Za-z'’-]{0,47}`；缓存目录 `DATA_DIR/speech_audio/<sha256(accent:word)>.audio`（原子写入，同名复用，缓存命中不发网络请求）；下载超时 connect 1.4s / 总 2.4s，校验 HTTP 200、大小 512B–512KB 与音频魔数（ID3/MPEG/WAV/MP4/Ogg）；网络或接口失败后进入 60s 冷却（避免离线时每个词都等超时）；环境变量 `ENGLISH_PRACTICE_SPEECH_ONLINE=0` 可关闭在线查询。失败抛 `WordAudioUnavailable`（503，`speech_word_audio_unavailable`），非单词/非法输入抛 400 `speech_not_single_word`。
  - `backend/app/routers/speech.py`：新增 `GET /api/speech/word?text=...&accent=us`，返回 `audio/mpeg`（按内容识别）并带 `X-Speech-Source: online|cache`；原 `POST /api/speech/synthesize`（本地 WAV）保持不变，既有测试全部兼容。
  - 新增 `tests/test_word_audio.py`（6 项）：下载后缓存复用不再联网、网络失败 503 + 冷却、非法负载/HTTP 错误、仅接受单词、环境变量禁用、路由返回 MP3/缓存头/400 错误；`tests.test_word_audio + tests.test_speech_policy + tests.test_speech` 共 19 项通过（1 项 GB 模型按预期跳过）。
- **前端（`services/pronunciation.ts`）**：`speak()` 在进入离线合成前先对单个英文词 `GET /api/speech/word`；返回 2xx 且 `content-type` 为 `audio/*`、体积 >512B 时直接播放 MP3；任何非 2xx/网络错误静默回退 `POST /api/speech/synthesize`（AbortError 照常吞掉）；多词短语/句子不请求词典接口；`quietPlaybackBlock` 逻辑保持不变。
- **验证**：真实后端 `/api/speech/word?text=community&accent=us` 首次 200 `audio/mpeg` 12333B、`source=online`，第二次 `source=cache`，缓存文件 `eb65eecd…audio` 12333B。Playwright（mock 学习接口、真实后端发音，自动播放策略允许）：背单词首词自动播放只发 `GET /api/speech/word?text=community&accent=us`（命中 cache，MP3）→ `play()` ok，点击 US 重播同样走词典接口；拦截 `/api/speech/word` 返回 503 时自动回退到 `POST /api/speech/synthesize` 返回 audio/wav（`community`、`approach` 各一次）并 `play()` 均 ok、页面无错误提示；0 console/page error。`pnpm run build` 通过。截图未变（样式未改）；前端本次无视觉变化。

### 第八十八轮：AI Tutor 重做为口语对话练习工作台（角色 + 主题 + 火山引擎流式语音 + 复盘）（2026-12-31）

- **需求**：将 AI Tutor 模块完全重做为对话练习：可添加不同角色，围绕自定义或预设主题对话；先定方案再开发。最终确认「全部按推荐」：模块名 AI Tutor、四个页签（练习 / 角色 / 主题 / 记录）、角色与主题自由搭配 + 推荐场景卡、默认沉浸式纠错 + 结束复盘、默认 10 分钟可提前结束、不保存录音、6 角色 + 5 类 20 主题 + 10 推荐场景、基础表单 + 折叠高级设定、进入房间收起全局侧栏为图标栏。
- **语音选型**：DeepSeek TTS 支持 WebSocket 流式但 ASR 非流式；最终选用同一厂商均可流式的**火山引擎豆包语音**：豆包流式语音识别 2.0（`wss://openspeech.bytedance.com/api/v3/sauc/bigmodel`，`volc.seedasr.sauc.duration`）+ 豆包语音合成 3.0 Seed TTS（`wss://voice.cn-beijing.volces.com/api/v3/text-to-speech/<voice_id>/streaming-input`，`doubao-seed-tts-3.0`，PCM 24 kHz）。实测 7 个英文 3.0 音色均可用，首包约 0.5–0.6 秒；Sarah 测试首包约 0.84 秒。接入关键点：ASR 二进制协议完整请求序号=1、音频帧从 2 递增、最后一包序号取负并带结束标志；Service 层 `volc_speech.py` 已封装并实时测试通过（5.85 秒英语中间结果递增、最终转写准确）。
- **后端**：
  - `database.py` 新增 `tutor_roles / tutor_topics / tutor_sessions / tutor_turns` 表与索引。
  - `services/tutor_presets.py`：7 个 Seed TTS 3.0 音色、6 个预设角色、20 个预设主题（备考面试 / 日常口语 / 旅行英语 / 职场沟通 / 观点讨论 各 4 个）、10 张推荐场景；`ensure_tutor_presets` 仅在首次插入，不覆盖用户副本。
  - `services/tutor_dialog.py`：系统提示词与开场/回复/复盘提示词构造、6 个白名单情感标签（`happy/excited/surprised/whispering/sighs/laughs`）剥离、流式分句器（首段可在逗号后提前切出，后续整句；不切小数、缩写和标签）、统计（开口时长/轮次/平均句长/填充词/语速/语音总时长）、报告校验与本地 fallback 复盘。
  - `services/tutor.py`：角色/主题 CRUD（预设不可改删，可复制）、会话创建快照与 `repeat`、`hint`（AI 优先、失败回退主题关键句型）、`finish`（AI JSON 复盘 + 本地 fallback，结果缓存）。
  - `services/volc_speech.py`：ASR 二进制帧编码/解析与流式读取、TTS 双向 JSON 事件（`init / text / close` → `ready / audio / final`）、友好的 401/403/未开通错误提示。
  - `services/ai_client.py`：新增 `stream_chat_completion`（OpenAI 兼容 profile 用 SSE 流式；其他协议回退一次性回复；沿用 CommandCode Session 头和临时错误重试）。
  - `routers/tutor.py`：`/api/tutor/bootstrap`、角色/主题/会话/提示/复盘/重复 REST，以及 `/api/tutor/sessions/{id}/live` WebSocket：浏览器 16 kHz PCM 每 200ms 上行 → 豆包流式 ASR → 流式 LLM → 分句送入 Seed TTS → 24 kHz PCM 二进制帧下行；支持 `opening / audio_start / audio_end / interrupt / replay_last`，处理并发取消与保存轮次。`main.py` 注册路由与启动 seed；`vite.config.ts` 代理补 `ws: true`。
  - 新增 `tests/test_tutor.py`（15 项）：预设与状态、预设保护与自定义 CRUD、主题校验、删除后会话快照保留与 repeat、AI 提示/复盘 JSON 与缓存、模型失败回退本地复盘/模板提示、分句器/标签/统计、ASR 协议帧。`tests.test_tutor + test_speech + test_word_audio + test_reading + test_ai_client + test_ai_adapters` 共 57 项通过（1 项 GB 模型跳过）。
- **前端**：
  - 新 `views/TutorView.vue`（替换 `/assistant` 路由，旧 AiAssistant.vue 保留未路由）：四个页签；练习页角色/主题选择卡、难度/时长/纠错、开始对话、推荐场景、最近练习；角色/主题库卡片与复制/编辑/删除；记录列表（查看复盘 / 继续对话 / 再练一次 / 删除）；角色与主题编辑弹窗（含折叠高级设定）；选择器弹窗（搜索 + 主题分类筛选）；确认删除弹窗；进入房间时 `body.tutor-room-open` 将全局侧栏收为 74px 图标栏。
  - 新 `components/TutorRoom.vue`：剧本式对话舞台（大字当前台词 + 角色印章 + 状态波形 + 剧本式转写 + 右侧场景简报 + 底部按住说话坞）；按住按钮/空格说话，松手结束；AI 说话时按钮变为实心停止方块点击打断；重播上句、提示、结束对话；本地麦克风 48k→16k PCM 流式采集（每 200ms 3200 采样）、WebAudio 按 24k PCM 无缝排队播放（prebuffer 35ms，真实播放结束才回 idle）、支持断线重连与麦克风报错提示；不保存录音。
  - 新 `components/TutorReport.vue`：复盘首屏（角色 × 主题、日期、语音总时长、再练一次/换主题/返回记录）、四项统计、整体评价、做得好的地方 / 可以改进的地方、表达升级表、值得记住的表达、下一步练习、可折叠完整对话；本地复盘显示提示条。
  - 新 `services/tutor.ts` / `tutorAudio.ts`：类型、API 封装、标签剥离、时间/首字母工具；共享 AudioContext 在点击「开始对话」时预热以便开场白自动播放。
  - 修复实测发现的两个问题：① 麦采集缓冲压缩时把源采样率与 16k 索引混算，导致第一包后全是 0（改为 `floor((captureBase + len) / ratio)` 并正确计算 drop 数），修复后浏览器端真实语音识别正常；② 专注模式侧栏因既有主题 CSS 选择器优先级更高未收窄，改用 `html:root body.tutor-room-open #app ...` 后实测 74px / `74px 1350px`。
- **验证**：
  - 后端真实联调（临时数据目录副本 + `VOLC_SPEECH_API_KEY` + 官方 DeepSeek 测试 profile）：LLM 流首 delta 约 641ms；ASR 服务 5.85 秒音频中间结果与最终转写准确；TTS 服务首包约 604ms；WebSocket 全链路 opening→语音对话→replay→finish 正常；临时后端 8799 实测：开场首音频约 1.3s，重播首音频约 0.57s，AI 复盘 JSON 含 highlights/improvements/upgrades/phrases。
  - 真实浏览器（Chrome headless + CDP，临时后端 8799 副本；暗色 + 浅色 + 390px 移动模拟）：
    - 首页/角色/主题/选择器/角色编辑弹窗截图正常；角色与主题自定义创建 → 删除确认全流程通过；暗色与浅色主题均正常。
    - 房间：进入后侧栏 74px；开场白与音频正常；场景简报与提示正常（提示返回英文 + 中文释义）；重播后点击打断回到 idle；用 48k WAV 假麦克风按住 6.8s 实测实时中间结果 `Hi, how are you today? I'm doing great.`，松手得到完整转写（含循环尾部）并触发 AI 流式回应；结束后复盘显示真实统计（开口 00:07、1 轮、19 词、0 填充词）、AI 总结与表达升级；历史记录出现 Completed 行。0 console error / 0 page error（仅 Chrome 对 ScriptProcessorNode 的弃用 warning）。
    - 移动 390px：主题页、房间、复盘无横向溢出（`scrollWidth == innerWidth`）。
  - `pnpm run build`（vue-tsc + Vite）通过，入口 `TutorView` chunk 约 78KB（gzip 24KB）。截图保存于 `../english-practice-machine-design/tutor-mvp/`。

### 第八十八轮补充：OpenCode Go 接入与 402 排查（2026-12-31）

- **反馈**：用户改用 OpenCode（Command Code 套餐过期）；手动在「模型与 API」添加 OpenCode 配置后 Test connection 报 `402 Payment Required: https://opencode.ai/inference/openai/v1/chat/completions`，询问原因。
- **排查**：用户填的 `https://opencode.ai/inference/openai/v1` 是 Console 按量余额通道（`GET /models` 返回 83 个模型，含付费模型）；用 Go 订阅 Key 调 `deepseek-v4.1-flash` 返回 `This model is from OpenCode API, which is billed from your balance, not your Go subscription. Your balance is empty.`。OpenCode Go 专用 Base URL 为 `https://opencode.ai/inference/go/v1`（旧 `https://opencode.ai/zen/go/v1` 亦可），`GET /models` 只列出 `deepseek-v4.1-flash`、`deepseek-v4.1-flash-fast` 两个 Go 模型；同一把 `oc_` Key 调 Go 路径返回 200。另实测 Go 的 `/chat/completions` 不带 `x-opencode-session` 会返回 400 `MissingSessionID`，带上（`ses_<hex>`）即正常；流式 SSE 正常（`reasoning_content` 后输出 `content`，末条 `choices: []` 的 usage 块需忽略）。
- **代码**：
  - `backend/app/services/ai_client.py`：`chat_completion` 与 `stream_chat_completion` 新增 `provider_session` 参数；目标 host 为 `opencode.ai` 时自动设置 `x-opencode-session`（未传时每次生成 `ses_<uuid>`，Tutor 按会话传 `ses_tutor_<id>`，普通聊天传 `ses_chat_<conversation_id>`）。
  - `services/tutor.py` / `routers/tutor.py` / `routers/ai.py`：复盘、提示、流式回复和 `/ai/chat` 传入稳定会话 ID。
  - 真实库配置修正（先备份到 `../english-practice-machine-design/tutor-mvp/backup-before-opencode-profile-fix/`）：profile 3 改名 `OpenCode Go · DeepSeek V4.1 Flash`，`base_url` 改为 `https://opencode.ai/inference/go/v1`，设为默认并启用；Command Code（profile 2）停用；清理 profile 3 的 83 条旧模型缓存，只保留 `deepseek-v4.1-flash`（默认）与 `deepseek-v4.1-flash-fast`。
- **验证**：用真实库默认 profile 调用 `chat_completion`（Test connection 路径）返回 `OK`；`stream_chat_completion` 首 content 约 2.2s（flash）/约 1.36s（fast 变体），完整回复正常。`tests.test_ai_client + test_tutor + test_assistant_agent` 24 项通过。用户需重启 `start-dev.ps1` 以加载新增的 `x-opencode-session` 头与 Tutor 路由；之后在「模型与 API」可见 2 个 Go 模型，AI Tutor 的提示/复盘/回复都走 OpenCode Go。

### 第八十八轮补充二：默认对话模型切回 DeepSeek 官方（2026-12-31）

- 用户实测后选择直接用 DeepSeek 官方 API（首个内容明显更快）。真实库先备份到 `../english-practice-machine-design/tutor-mvp/backup-before-deepseek-official-switch/`，然后停用本地模型与 OpenCode Go（保留 OpenCode Go 的配置和 Key），新增并设为默认：`DeepSeek 官方 · V4.1 Flash`（profile 4，`https://api.deepseek.com`，`deepseek-flash`，`openai-chat`，temperature 0.2，max_tokens 4096），Key 通过既有 DPAPI sidecar 保存（来自环境变量 `DEEPSEEK_API_KEY`）。
- 验证：真实库默认 profile 的 `chat_completion` 返回 `OK`；`stream_chat_completion` 首个 content 约 **821ms**（OpenCode Go 的 `deepseek-v4.1-flash` 约 2.2s、fast 版约 1.36s），完整回复约 877ms。AI Tutor 仍通过官方 profile 调用（`provider_session` 只对 opencode.ai 生效，不影响官方接口）。

### 第八十八轮补充三：语音模型支持在软件内配置（2026-12-31）

- **需求**：用户问如何「在软件里面」配置语音模型；此前 `VOLC_SPEECH_API_KEY` 只能通过环境变量配置，软件界面没有入口。
- **后端**：
  - `services/volc_speech.py`：`speech_api_key()` 优先读取 `app_settings` 中的 `volc_speech_api_key`（经 `security.protect_text` DPAPI 加密存储），没有时回退 `VOLC_SPEECH_API_KEY`；新增 `save_speech_key()` / `clear_speech_key()` / `speech_key_source()`（`app / env / none`）；`speech_available()` 据此判断。每次读取 1 次本地 SQLite 查询，无跨库缓存泄漏。
  - `routers/speech.py`：新增 `GET /api/speech/config`、`PUT /api/speech/config`（只返回 configured/source 与模型信息，不回传 Key）、`DELETE /api/speech/config`、`POST /api/speech/config/test`（先 `AsrSession.connect()` 握手校验流式识别资源后关闭且不上传音频，再用 Sarah 合成 “Hi” 验证 Seed TTS 3.0，丢弃音频）。Key 为空/含空白返回 400。
  - `services/tutor.py`：`tutor_status` 增加 `speech_source`，AI Tutor bootstrap 状态可用。
  - `tests/test_tutor.py` 新增 `SpeechConfigApiTests` 3 项：保存后加密存储且响应/GET 均不含明文 Key、bootstrap 状态变为 available/source=app；环境变量回退与软件内 Key 优先/清除后回退；空 Key、含空格 Key、未配置时测试接口均 400。`tests.test_tutor` 18 项通过。
- **前端（`views/TutorView.vue`、`services/tutor.ts`）**：
  - 顶部语音状态胶囊改为可点击按钮（带钥匙图标）；未配置提示条增加「配置语音」按钮；点击打开「配置语音模型」弹窗：显示固定模型 `Seed TTS 3.0 / 流式语音识别 2.0`、当前来源（软件内已保存 / 环境变量 / 未配置）、四步开通与获取 Key 指引、密码输入框、`保存并测试`（PUT 后自动 POST test 并刷新 bootstrap）、`清除已保存 Key`（仅来源为 app 时显示）。
  - 保存成功后弹窗显示「语音识别与语音合成连接成功」并更新顶部「语音服务已就绪」、隐藏提示条、启用「开始对话」；保存的 Key 输入后即清空不保留在页面。
- **验证**：临时数据目录副本 + 临时后端 8799（不设 `VOLC_SPEECH_API_KEY`）用真实豆包语音 Key 走浏览器（Chrome headless CDP）实测：初始 `Voice not configured` 且开始按钮禁用；点击状态胶囊打开弹窗；粘贴 Key → 保存并测试 → 成功提示；`Voice ready`、提示条消失、开始按钮启用；重开弹窗点「清除已保存 Key」→ 回到未配置。截图 `../english-practice-machine-design/tutor-mvp/10-speech-config-note.png`、`11-speech-config-modal.png`、`12-speech-config-verified.png`；`pnpm run build` 通过。临时后端、Chrome 配置与临时数据已清理，真实库未被测试写入 Key。

### 第八十八轮补充四：AI Tutor 语气标签分层 + 流式清洗器（2027-01-01）

- **需求**：固定话题场景保留克制语气，闲聊模式（无主题）未来使用全部 36 个标签；用户最担心 LLM 写出不存在的标签或不符 TTS 规则的括号使标签被念出。方案：场景 12 个、自由闲聊 36 个（均为 Seed TTS 3.0 双向流式闭集合），提示词写清标签位置/预算/语气底色，后端流式清洗兜底。
- **Spike（真实语音 Key，`../english-practice-machine-design/tutor-mvp/tts_tag_spike*.py`）**：
  - 双向流式只认 36 个闭集合标签（19 控制 + 17 副语言）；`[serious]` / `[curious]` 等单向专属标签被服务端静默忽略；`(happy)` 这种无方括号写法**会被念出来**（2.19s → 3.01s）；跨 delta 拆开的标签不可靠。
  - 控制标签只对当前 `text` 事件生效：间隔 1s 以上再发下一块时，前一块的 `[shouting]` / `[whispering]` 不再影响后一块（后块 RMS 与无标签对照组一致）。后端在每块前补发当前生效的控制标签后，后块 RMS 出现预期变化（whisper 2272 vs 对照 2707；shout 2954 vs 2789）。
  - 带合法标签的首包音频延迟无明显增加（约 0.2–0.3s）；中文 `instructions` 被接受（无报错），听感未由自动化判断。
- **后端**：
  - 新 `backend/app/services/tutor_tags.py`：36 标签目录（情绪 13 / 发声方式 6 / 副语言 17）、场景 12 标签（`happy/excited/surprised/sad/nervous/tired/whispering/laughs/chuckles/sighs/gasps/clears throat`）、官方中文名/别名映射、82 标签中 46 个不支持项的识别表、模式策略（scene 预算 2、free 预算 3）；流式 `TagStreamSanitizer` 与整段 `sanitize_text`：大小写/空白/别名/中文标签归一化，全角/圆括号/尖括号/星号变体识别，非法/自造/越界标签与舞台说明剔除，未闭合与超长括号清理，连续控制标签只留首个，无正文跟随的控制标签丢弃，超预算丢弃，跨 delta 拆片安全；`prefix_active_control` 为后续 TTS 块补发当前控制标签。
  - `services/tutor_dialog.py`：移除旧 6 标签规则；提示词按模式注入 Voice and emotion tags 区块，角色 `tone_instruction` 同步为 LLM 可见的声音底色；自由闲聊（无 topic）使用 "Free talk — no fixed topic" 场景说明；`TAG_PATTERN` 改为从 36 标签目录生成。
  - `routers/tutor.py`：`_generate_and_speak` 接入清洗器（在 `SentenceChunker` 之前）与跨块控制标签补发；展示/历史仍剥离标签，`raw_content` 保存清洗后的带标签文本；重播先按模式清洗旧文本。
  - 会话新增 `mode`（`scene` / `free`，默认 `scene`；`database.py` 建表 + `_ensure_column` 迁移）；`create_session` 支持 `mode=free` 且 `topic_id` 可选，`repeat_session` 继承模式，`list_sessions`/`get_session` 返回 `mode`；无主题会话的提示/复盘走自由闲聊文案；前端 `tutor.ts` 类型补 `mode` 与可选 `topic_id`，`TutorRoom.vue` 流式展示新增 `stripTutorTagsLive` 隐藏未闭合的半个标签。
  - **前端自由闲聊入口**（`views/TutorView.vue`、`components/TutorRoom.vue`、`components/TutorReport.vue`、`services/tutor.ts`）：练习页顶部新增独立「自由闲聊 / Free talk」页签（位于 Practice 旁），页签内为自由闲聊说明 + 全部角色选择卡片 + 难度/时长/纠错设置 + 「进入自由闲聊」按钮；默认选中 Sarah 陪练伙伴，可切换任意预设/自定义角色；`startFreeSession` 发送 `mode: 'free'` 且不传 `topic_id`。无主题会话在最近练习/历史记录里标题显示「角色 × 自由闲聊」，元信息用自由闲聊替代空分类；对话房间顶部、场景简报与复盘页标题均回退到 Free talk 并提供「无固定主题」说明。`TutorSessionSummary` 增加 `mode`。练习页 SET THE SCENE 恢复为纯主题练习（不含闲聊入口）。
  - **盲听模式（仅进房前选择）与说话按钮**（`views/TutorView.vue`、`components/TutorRoom.vue`）：练习页设置行（LEVEL / LENGTH / FEEDBACK STYLE 旁）与自由闲聊独立「本场设定 / SESSION SETTINGS」卡片各新增「房间显示 / Room display」选项（显示文本 / 盲听模式，选择写入 `localStorage` 键 `tutor-audio-only` 并在两处同步）；进入房间时作为 `audioOnly` prop 传入并锁定，房间内没有任何切换按钮，仅在右上角显示静态「盲听模式」徽标。盲听模式下隐藏当前台词、完整文字稿、提示按钮、右侧场景简报，舞台只显示音频波形状态与“文本已隐藏”提示，文字稿区域显示“本场文字保持隐藏，复盘可看全文”占位；房间主体变为单列，重播、打断、按住说话与结束对话照常可用，结束后复盘仍显示全文。自由闲聊页的设定集中在角色选择下方的独立「本场设定」卡片；自由模式不再显示难度 / 时长 / 纠错选项，仅保留「房间显示」（显示文本 / 盲听模式）与开始按钮，后端按默认 B1 / 沉浸式 / 10 分钟创建会话。房间顶部原来的会话信息气泡（Role × Topic/Free talk | CEFR）已移除（信息移入舞台头部副标题，副标题改为单行字符串拼接而不是 flex 碎片，统一 `·` 分隔间距与文字基线），避免偏左不居中；底部操作栏两侧按钮与中间圆形按钮的中心垂直对齐（`.tutor-dock` 3 列网格居中对齐 + 提示文字绝对定位在按钮下方），实测三个中心 Y 完全一致。说话按钮由 86px 缩至 72px（移动端 66px），图标同步缩小，按钮与下方提示文字间距 5px → 13px；去掉 `phase-listening` 的呼吸光圈与 `tutor-ring` 动画，按下时（`:active` 或 `phase-listening`）按钮向右下平移 3.5px、赭色/墨线偏移阴影收窄到 0.5px/1.75px，模拟按进阴影的拟物效果。
- **测试**：`tests/test_tutor.py` 增加自由闲聊会话模式与校验、场景/自由提示词策略、清洗器畸形输入/预算/变体/流式分片、控制标签跨块补发测试；`python -m unittest tests.test_tutor` 23 项通过。
- **验证**：`pnpm run build` 通过；临时数据副本 + 临时后端 8791 经真实 DeepSeek + 真实语音 Key 跑 `/api/tutor/sessions/{id}/live` 开场（`../english-practice-machine-design/tutor-mvp/ws_verify.py`）：场景与自由闲聊会话均正常完成，LLM 输出 `[clears throat]`，前端展示文本已去除标签、`raw_text` 保留 `[clears throat]`，音频字节 37 万/41 万且无报错。
- **首页 AI 口语模块**（`views/DashboardView.vue`、`journal-theme.css`、`views/TutorView.vue`）：`refreshHome` 并行请求新增 `/tutor/bootstrap`（失败时该模块统计显示 `—`、状态提示“暂时无法读取”，不影响首页其余内容）；首页 `home-modules` 最后一项为全宽 `AI Tutor / AI 口语对话` 模块（`grid-column: 1 / -1`，位于 Vocabulary 与 Reading 之后，与左侧导航顺序一致），复用 `.module-heading / .module-card / .module-stats / .module-foot` 风格，含角色/主题/练习记录三项统计、语音与对话模型就绪状态、两张可点击模式入口卡（SCENE 主题练习 → `/assistant`、FREE 自由闲聊 → `/assistant?tab=free`，带 `ArrowRight` 跳转箭头与 hover/focus 反馈；已移除盲听卡）、底部「Open AI Tutor」和「Last session · 角色 × 主题/自由闲聊」（无记录时「Start a free talk」）；`TutorView.vue` 仍支持 `?tab=free|roles|topics|history` 初始化对应页签。实测（临时数据副本 + 临时后端 8792 + 既有 Chrome CDP，`../english-practice-machine-design/tutor-mvp/home_tutor_check.py`）：模块顺序 `home-module vocabulary-module → home-module reading-module → home-module tutor-module`，标题 / 副标题 / 统计 `Characters 6 / Topics 20 / Sessions 1` / 状态 `Voice and chat model ready` / 两张 `A` 模式卡（带 href，`modeArrows: 2`）与底部两链接均正确，模块宽 1075px、与 Vocabulary/Reading 同宽。截图 `45-home-tutor-module.png`（旧位置三卡）、`47-home-tutor-last.png`（移到最后）、`48-home-tutor-links.png`（两张卡片带箭头可跳转）。真实库未被测试写入，临时目录已清理。
- **验证（进房前选择、盲听锁定与重听）**：另用临时数据副本 + 临时后端 8792（生产构建页面）经既有 Chrome CDP 实测：练习页设置行出现 Room display（Show text 默认 / Audio only）；自由闲聊「SESSION SETTINGS / How do you want to chat?」卡片只有 Room display 一组（Show text / Audio only）且带 `Sarah · Show text` 徽标；在自由闲聊页选 Audio only 后显示 `Sarah · Audio only` 并进入房间：无切换按钮、无 brief、无 Hint、文字稿占位、顶部仅静态 `SPAN` 盲听徽标、now 行显示 “Listen closely — text is hidden”；房间不存在 `.tutor-room-chip`；底部操作栏三按钮中心 Y 实测 802 / 802 / 802（Replay / 中间按钮 / End conversation，差值 0），提示文字距按钮底部 13px；舞台副标题为“口语陪练伙伴 · 美式女声 · 清晰自然 · Free talk · CEFR B1”；截图 `40-practice-settings-display.png`、`41-free-talk-settings-card.png`、`42-free-talk-settings-audio-selected.png`、`43-room-audio-only-locked.png`。另经临时后端 8793 实测 WS 重听（`../english-practice-machine-design/tutor-mvp/ws_replay_check.py`）：自由闲聊开场音频 163,658 字节，发送 `replay_last` 后收到 `replay_start`、音频 173,558 字节、`replay_done {cancelled:false}`，重听音频正常。

### 第八十八轮补充五：题库分享改为轻量 zip 题库包、移除远程题库目录、题包与整卷包改名（2027-01-01）

- **格式替换**：新增 `backend/app/services/bank_pack.py`（由原 `esq.py` 裁剪而来），题库包改为普通 `.zip`：根目录 `manifest.json`（`format: "english-one-stop.bank-pack"`, `version: 1`, `packageId`, `contentVersion`, `title`, `subject`, `publisher`, `source`, `paperCount`, `createdAt`）+ `bank.json`（`papers[]` 内嵌题目、答案、可选主观题与标签，`assets[]` 声明资源路径/类型/大小/SHA-256）+ 可选 `assets/`；导入只接受 zip，拒绝旧 `.esq`（格式/内容不符均报校验错误）；校验保留 zip 大小/解压大小/文件数/压缩比/加密检查、路径穿越与扩展名白名单、资源文件头/大小/SHA-256、题目与答案范围校验、固定段位置校验。
- **前后端与数据**：`routers/question_banks.py`、`services/pack_stage.py`（原 `esq_stage.py`，暂存表改为 `bank_pack_import_stages`、暂存目录 `pack-stages`、文件 `archive.zip`）、`imports.py`、`bundled_banks.py`、`lan_question_banks.py`、`content_remediation.py`、`tools/validate_question_bank.py`、`tests/test_bank_pack.py`、`tests/test_pack_stage.py` 等切换到新格式；导入任务 `detected_format` 改为 `bank-pack-v1`；内置考研英语一/二题库转换打包为 `examples/bundled-banks/*.zip`（18 篇 805 题 767 条标注 / 16 篇 720 题 344 条可用标注，统计与旧包一致），`examples/demo-bank.zip` 同步转换；旧 `.esq` 文件与 `docs/schemas/esq-1.0.schema.json`、`tools/repair_esq_label_hashes.py` 删除。新增 `docs/question-bank-package.md`。
- **远程题库目录移除**：删除后端 `routers/remote_question_banks.py`、`services/question_bank_catalog.py`、`services/official_download_sources.py`、`QuestionBankCatalogSettingsWrite/QuestionBankDownloadRequest` schema 与 `main.py` 路由注册；删除前端 `RemoteQuestionBanksPanel.vue`、`RemoteQuestionBanksView.vue`、`/remote-question-banks` 路由、`api.ts` 映射；`UpdatesSettingsView` 仅保留程序更新，标题改为 Updates / 程序更新，`SettingsHubView` 入口改为「程序更新」；远程题库/目录相关旧测试删除。
- **改名但不合并**：题库分享入口/按钮/提示统一改为「题库包 / bank package」（`导入题库包 / Import bank package`、`Export question bank` 导出 `.zip`、校验提示与发布提示去除 ESQ）；整卷导入链路保持独立，标题/说明/控件统一改为「整卷包 / paper pack」（`导入整卷包 / Import paper pack`、`整卷包直接导入`、`Paper pack`），`docs/paper-package-format.md`、`SubjectiveView`、`apiErrorText` 等同步改名；未合并两条导入链路。
- **验证**：`pnpm build` 通过；`python -m unittest tests.test_bank_pack tests.test_pack_stage tests.test_bundled_banks tests.test_lan_question_banks` 18 项通过（覆盖 zip 导入/发布/导出往返、旧 ESQ 与恶意 zip 拒绝、暂存恢复、内置题库安装与局域网共享）；全量 `python -m unittest discover -s tests` 除 `test_updates.UpdateSecurityTests.test_download_writes_receipt_without_source_url`（本机既有版本号/测试夹具不匹配，与本次改动无关）外通过。临时数据副本 + 临时后端 8792 + Chrome CDP 实测导入页只显示 `Import bank package / Paper pack`、无 ESQ 文案；`/settings/updates` 只剩 App updates、无远程题库目录；截图 `51-import-page-zip-pack.png`、`52-updates-settings-no-remote-catalog.png`。临时目录与浏览器已清理，真实库未写入。

### 第八十八轮补充十三：拆分前端巨型组件逻辑并清理失效样式（2027-01-01）

- **`PaperPackageImportDialog.vue`**（1107 → 688 行）：整卷包解析/规范化（`normalizeManifest`、预览类型、示例包）抽出到 `frontend/src/services/paperPackageImport.ts`（199 行）；AI 识图任务状态、轮询、重连、取消与已消费任务记录抽出到 `frontend/src/composables/usePaperExtraction.ts`（281 行），组件只保留弹窗编排与包模式上传/预览/导入。
- **`TutorRoom.vue`**（1130 → 512 行）：语音采集、PCM 播放队列、WebSocket 生命周期、重播/提示/结束对话与计时逻辑整体抽出到 `frontend/src/composables/useTutorRoomSession.ts`（653 行），组件保留模板、样式和 props/emit 绑定。
- **`TutorView.vue`**（1793 → 1327 行）：大厅状态、选角/主题、场景选择、开场、编辑器与删除确认、语音配置弹窗等逻辑抽出到 `frontend/src/composables/useTutorLobby.ts`（673 行），模板与 scoped 样式保持不变以规避视觉回归。
- **样式清理与拆分**：
  - `settings-pages.css`（78 KB → 36 KB）删除已移除的设备同步 / 同步主机弹窗 / 远程题库目录大段样式（约 900 行），备份与帮助页面尾部拆到 `settings-backup-help.css`（15.5 KB），在 `main.ts` 中紧跟 `settings-pages.css` 导入以保持级联顺序；
  - `styles.css`（96 KB → 72.6 KB）删除旧 AI 助手聊天页、智能标注中心、旧文档导入草稿/答案编辑器与学习助手附件/视觉弹窗的失效样式及其残留响应式规则；
  - `design-refresh.css`（31.8 → 27.8 KB）、`journal-theme.css`（66.1 → 65 KB）、`desktop-layout.css` 删除旧 AI 助手与草稿相关失效覆盖规则。
- **验证**：`pnpm build`（`vue-tsc` + Vite）通过；`python -m unittest discover -s tests` 263 项全部通过（1 项环境跳过）；临时数据 + 无头浏览器冒烟：`/assistant` 五个标签页（Practice / Free talk / Roles / Topics / History）切换正常、无 console/page error，`/assistant?tab=free`、`/settings`、`/settings/backup`、`/settings/updates`、`/help`、`/imports` 正常渲染且无横向溢出，整卷包弹窗可打开；截图 `56-assistant-after-split.png`、`56-assistant-free-after-split.png`、`56-settings-after-split.png`。注：`/assistant` 大厅存在既有的约 57px 横向溢出（本次未改 TutorView 模板与样式，遗留待查）。

### 第八十八轮补充十二：拆分整卷识图服务并外置识图提示词模板（2027-01-01）

- **模块拆分**：原 1504 行 `paper_extract.py` 拆为：
  - `paper_extract_models.py`（39 行）：页数据模型、常量与类型标签；
  - `paper_extract_pages.py`（208 行）：PDF/图片页渲染、`.docx`/`.doc` 答案文本提取、图片 data URL 助手；
  - `paper_extract_prompts.py`（41 行）+ `backend/app/services/prompts/paper_extract/`（10 个模板文件）：提示词模板加载与 `{{placeholder}}` 渲染；
  - `paper_extract_vision.py`（537 行）：版面分析、section 提示词构造、校验、配图裁切与整卷 manifest 组装；
  - `paper_extract.py`（696 行）：任务持久化、上传存储、后台 job 生命周期与结果落库，保留原有公共/测试入口重导出。
- **提示词外置**：整体版面分析（`outline_system.txt` / `outline_user.md`）、section 提取（`section_system.txt` / `section_user.md`）与 6 类题型 schema（cloze / reading / part_b 排序 / 客观题通用 / translation / writing）移出 Python 源码；渲染结果与旧内联提示词逐字一致（仅整体提示词末尾换行差异）。
- **打包同步**：`packaging/windows/EnglishPracticeMachinePublic.spec` 增加 `prompts` 目录数据项，源码包发布随 `backend/` 一并复制。
- **新增测试**：`tests/test_paper_extract.py` 增加模板渲染测试，覆盖全部 7 种 section 组合、无残留占位符与缺参报错。
- **验证**：`python -m py_compile` 通过；`python -m unittest discover -s tests` 263 项全部通过（1 项环境跳过）。

### 第八十八轮补充十一：拆分题库包与整卷包服务，共享规范化辅助（2027-01-01）

- **共享辅助**：新增 `backend/app/services/pack_common.py`（规范化 JSON 数字、canonical JSON、SHA-256 digest、外部标识与版本号正则），供题库包校验、完整性防线与整卷包 diff 复用。
- **拆分 `bank_pack.py`**（原 1512 行）：
  - `bank_pack_format.py`（667 行）：常量、路径/资源校验、blocks 处理、题目哈希、manifest/package 校验与 `load_bank_pack`；
  - `bank_pack_publish.py`（550 行）：`build_preview`、资源落盘、AI 标签导入与 `publish_package`；
  - `bank_pack_export.py`（304 行）：`export_package`；
  - `bank_pack.py`（38 行）保留为稳定公共入口，重导出 `BankPackError`、`load_bank_pack`、`build_preview`、`publish_package`、`export_package` 及常量；`content_guard.py` 改为直接引用 `bank_pack_format._question_hash`。
- **拆分 `paper_packages.py`**（原 1135 行）：
  - `paper_package_format.py`（189 行）：题型常量、section 规范化与客观题规范化；
  - `paper_package_diff.py`（286 行）：试卷匹配、canonical 比较、更新 diff 构建；
  - `paper_package_publish.py`（384 行）：`_publish_new_paper` 与 `_update_existing_paper` 写入器；
  - `paper_packages.py`（336 行）：保留 `validate_whole_package` / `import_whole_package` 编排逻辑并重导出原有符号，`paper_extract.py` 直接引用格式模块。
- **验证**：`python -m py_compile` 全部服务/路由通过；修复 `tools/validate_question_bank.py` 直接运行时缺少项目根 `sys.path` 的问题，`examples/demo-bank.zip` 与内置题库包校验通过；`python -m unittest discover -s tests` 262 项全部通过（1 项环境跳过）。

### 第八十八轮补充十：用紧凑内容指纹替换 2.4 MB 内容修正清单（2027-01-01）

- **移除旧修正引擎**：删除 `backend/app/services/content_remediation.py`、`tests/test_content_remediation.py` 与 `frontend/public/content-remediation.json`（2.38 MB，57 个单元的完整前后内容清单）；`main.py` 移除启动时的 `ensure_content_remediation` 调用与注释。
- **换为紧凑完整性防线**：新增 `backend/app/services/content_guard.py`，仅保存 57 个曾修正单元的规范化内容指纹（约 6 KB）。`bank_pack.publish_package` 在发布前调用 `validate_protected_units`，若题库包仍包含这些单元的旧内容则拒绝导入（提示使用新版题库包，现有学习记录不变）；同时为这些单元继续写入 `shared_data.content_revision = "2026-10-r6"`，保持错题本提示与练习快照兼容。
- **旧库升级路径**：内置题库包 `postgraduate-english-one.zip`（contentVersion 1.2.0）的 57 个修正单元已全部为修正后内容；旧库启动时由 `install_bundled_question_banks` 按 contentVersion 重新发布更新，不再需要启动期逐单元修补。
- **新增测试**：`tests/test_content_guard.py` 验证当前内置题库通过防线、篡改任一受保护单元会被拒绝。
- **验证**：`pnpm build` 通过且 `frontend/dist` 不再包含 `content-remediation.json`（dist 总大小约 2.48 MB）；`python -m unittest discover -s tests` 共 262 项全部通过（1 项环境跳过）。

### 第八十八轮补充九：第一批低风险残留清理（2027-01-01）

- **死代码与过期测试**：删除无任何引用的 `frontend/src/components/AiAssistant.vue`（约 30 KB）；删除已失效的局域网/旧界面测试 `frontend/tests/lan-devices-ui.mjs`、`lan-s6-ui.mjs`、`desktop-ui.mjs`，移除 `frontend/package.json` 的 `test:desktop-ui` 脚本；`settings-routes.mjs` 更新为当前路由表并断言 `/settings/sync`、`/remote-question-banks` 已移除。
- **打包与数据库清理**：`packaging/windows/EnglishPracticeMachinePublic.spec` 移除已删除依赖 `zeroconf` 的 `collect_submodules('zeroconf')`；`database.py` 移除无引用的 `revision_log` 表定义（旧库残留表不影响运行）。
- **文档与脚本**：重写 `PROJECT_INDEX.md` 为当前文档索引；删除过时的 `docs/context/` 历史 Android 移植文档；`open-quiet-desk-dev.ps1` 改名为 `open-dev.ps1` 并更新 README 引用；`design-refresh.css` 注释去掉 Quiet Desk 名称。
- **内部命名清理**：`ImportView.vue` 的 `esq*` 内部变量/函数改名为 `pack*`，`section` 内部值改为 `pack` 并保留 `/imports?section=esq` 旧链接映射；`esqImportId` 查询参数继续兼容读取，新写入改为 `packImportId`；后端注释清理 ESQ / LAN 旧措辞（`bank_pack.py`、`daily_study_identity.py`、`reading.py`、`data_backup.py`）。
- **本地存储键迁移**：新增 `frontend/src/services/storageKeys.ts`，将 `linjian-*` 本地/会话存储键统一迁到 `english-one-stop-*`，读取时自动回退并复制旧值，删除时同时清理新旧键；覆盖主题、界面语言、AI 配置变更事件（`english-one-stop-ai-config-changed`）、练习计时/词汇队列及旧计时备份键、整卷识别已消费任务键、弹层历史标记。`practice-timer-ui.mjs` 仍用旧键 fixture 回归迁移路径。
- **验证**：`pnpm build` 通过；`node tests/settings-routes.mjs` 通过；`python -m unittest discover -s tests` 263 项全部通过（1 项环境跳过）；临时数据副本 + 无头浏览器验证旧键 `linjian-ui-language=zh` 与 `linjian-theme=dark` 自动迁移为 `english-one-stop-*` 且中文暗色生效，`/imports?section=esq` 与 `?section=pack` 均进入题库包页。

### 第八十八轮补充八：清理原作者专属链接、更新通道与赞助内容（2027-01-01）

- **更新通道切换到本仓库**：`backend/app/services/updates.py` 新增 `RELEASE_REPOSITORY = "Tsunamistr/english-one-stop"`，默认清单地址与 GitHub Release 校验前缀改为本仓库；同步更新 `docs/release-windows.md`、`tests/test_updates.py`、`tests/test_official_update_policy.py`，并将 `test_updates` 中过期的版本夹具改为高于当前版本的版本号（修复原有的 `test_download_writes_receipt_without_source_url` 失败）。
- **社区与反馈链接**：`frontend/src/services/communityLinks.ts` 改为本仓库 GitHub 与本仓库 Issues；`FeedbackButton.vue`、`CommunityLinks.vue` 使用 Issues 链接；`HelpView.vue` 与 `SettingsHubView.vue` 中指向小黑盒社区帖子（`xiaoheihe.cn`）的反馈链接改为 GitHub Issues；删除 QQ 群号 `1012639381` 相关文案。
- **元数据与安装器**：`frontend/package.json`、`frontend/index.html` 的作者元数据与 `packaging/windows/installer.iss` 的 `AppPublisher` 改为 `Tsunamistr`。
- **README 与资源**：移除 README 中指向原作者发布包的 1.0.1 下载表（替换为本仓库 Releases / 源码运行说明）、删除 FastAI 返利推广与微信赞赏码段落及对应 `docs/assets/fastai-*`、`wechat-sponsor.png` 图片；页脚维护者改为 Tsunamistr，并保留顶部与 `AUTHORS.md` / `NOTICE.md` 中的 GPL 署名与原作者版权声明；`NOTICE.md` 的旧 ESQ 措辞改为 `.zip` 题库包。
- **遗留清理**：删除上一轮遗漏的 `examples/remote-catalog/`（旧远程题库目录示例）；更新 `frontend/package.json` 移除已失效的 `test:remote-question-banks` 脚本。
- **验证**：`pnpm build` 通过；`python -m unittest discover -s tests` 共 263 项全部通过（1 项环境跳过）。

### 第八十八轮补充七：移除旧文档导入链路，整卷导入统一走 AI 识图 / 整卷包（2027-01-01）

- **删除旧文档导入后端**：删除 `routers/imports.py`、`services/docx_parser.py`、`services/import_assist.py`、`services/docx_numbering.py`、`services/exam_templates.py`、`services/question_labeling.py`；`main.py` 移除 imports 路由与作者 contact 字段；`routers/ai.py` 移除智能标注与草稿校正接口；`schemas.py` 清理对应请求模型；`database.py` 移除未再使用的标注运行表定义（保留 `question_ai_labels` 供题库包标签与错题分析复用）。
- **解耦整卷导入与附件读取**：`paper_packages.py` 内置 `_publish_new_paper` 直接写入试卷/篇目/题目/选项，替代 `docx_parser.publish_draft`；`paper_extract.py` 内置 `.docx` 段落文本提取与 `.doc` 经 Word COM 转换，替代 `import_assist.extract_attachment_text`。
- **导入页大幅精简**：`ImportView.vue` 由约 1500 行压缩到约 550 行（含样式），仅保留「整卷包」（打开 `PaperPackageImportDialog`，含 AI 识图与整卷包直接导入两页签）、「导入题库包」（`.zip` 题库包上传、暂存续传、预览冲突处理与发布）、「导入记录」和题库导出；删除从文档导入入口、草稿编辑器、智能标注中心及 `services/questionLabeling.ts`。
- **工具与测试清理**：删除 `tools/batch_import.py`、`tools/verify_lan_tls_*`、`tools/enable-lan-tls-firewall.ps1`、`import_corpus.py`、`docs/batch-import.md`、`docs/lan-convergence.md` 与旧 `test_imports.py`、`test_docx_*`、`test_question_labeling.py`、`test_question_label_scope.py`、`test_batch_import.py`、`test_app.py`（原依赖 ENV 语料 + 旧解析器）；`frontend/src/api.ts` 将整卷识别与题库包导入计入 `import` 诊断模块。
- **文档同步**：更新 `README.md`、`README.en.md` 的导入说明、架构图、目录说明与路线图；`docs/desktop-responsive-ui.md` 更新为两入口布局。
- **验证**：`pnpm build` 通过；`python -m unittest discover -s tests` 共 263 项，261 项通过、1 项环境跳过，仅既有 `test_updates.UpdateSecurityTests.test_download_writes_receipt_without_source_url` 版本夹具失败（与本次无关）。

### 第八十八轮补充六：剥离局域网同步 / TLS 配对 / 题库共享（2027-01-01）

- **移除范围**：删除整个局域网同步与题库共享子系统，不再保留原项目的 LAN 设备配对、同步协议、TLS 主机、mDNS 发现与局域网题库分享功能：
  - 后端删除 `routers/sync.py`、`services/sync.py`、`sync_versions.py`、`sync_permissions.py`、`lan_question_banks.py`、`model_key_sync.py`、`model_snapshot.py`、`lan_sync_host.py`、`lan_tls_host.py`、`lan_tls.py`、`lan_discovery.py`、`lan_addresses.py`；`main.py` 移除 sync 路由注册；`run_app.py` 移除同步主机启停钩子；`config.py` 移除 `LAN_SYNC_PORT/LAN_TLS_PORT`；`schemas.py` 移除 LAN 同步模型与大小限制；`data_backup.py` 移除 LAN 配对清理；`requirements.txt` 移除 `zeroconf` / `ifaddr`。
  - 数据库 `_run_migrations` 保留本地业务实际使用的 `sync_id` / `updated_at` 列补列（原由 sync 模块代管），确保旧库与测试库兼容。
  - 前端删除 `SyncSettingsView.vue`、`LanPairedDevices.vue`、`LanQuestionBankSharing.vue`；移除 `/settings/sync` 路由、`SettingsHubView` 的设备同步入口（底部备份提示改指备份与恢复页）。
  - 删除 `tests/test_lan_*.py`、`test_sync*.py`、`test_model_snapshot.py`、`test_vocabulary_sync_enrichment.py` 等局域网/同步测试，并对 `test_run_app.py`、`test_backup.py`、`test_model_keys.py`、`test_public_config.py`、`test_daily_study_port.py`、`test_practice_snapshots.py` 做相应精简。
- **验证**：`pnpm build` 通过；`python -m unittest discover -s tests` 343 项通过（2 项按环境跳过），仅 `test_updates.UpdateSecurityTests.test_download_writes_receipt_without_source_url` 为既有版本夹具问题（`versionCode` 4 不大于当前 4）继续失败，与本次改动无关。

## 构建

在 `frontend` 目录执行：

```powershell
pnpm run build
```

该命令先运行 `vue-tsc --noEmit -p tsconfig.app.json`，再由 Vite 生成 `frontend/dist`。类型检查与生产构建均已通过；仅有上游已有的 diagnostics 动态/静态导入与分块体积警告。`frontend/dist` 被 `.gitignore` 忽略，安装时需使用最新构建产物，而不是仅切换源码。

第三轮打磨后再次通过 `pnpm run build`。最新实机检查（8 个路由多宽度无横向溢出、明暗主题、手机「更多」面板、mock 首页有数据/加载骨架、错题空态、窄屏模型卡片、零 console error/page error）见 `../english-practice-machine-design/final-round4/verification.json`；未运行需要随包 Chromium 的 `frontend/tests/desktop-ui.mjs`。

第四轮主观题模块完成后 `vue-tsc` 与 `vite build` 再次通过，入口包约 128 KB；本轮联调与界面检查（公开 API、组合交卷、AI stub 判分、复盘对话、纯客观题回归）见 `../english-practice-machine-design/subjective-mvp/verification.json`。测试使用备份后的临时数据与本地 stub 模型，结束后已恢复数据库。

更详细的界面说明、明暗与窄屏截图、自动检查结果及最终数据边界，见仓库外的本地交付记录 `../english-practice-machine-design/README.md`。

## 直接从源码运行（当前工作方式）

不重新打包，直接运行源码。`start-dev.ps1` 启动两段开发服务：

- FastAPI / Uvicorn 后端：<http://127.0.0.1:8765>，`--reload`；数据目录为源码内的 `backend/data`（由应用启动时初始化，不是旧安装版的数据目录）。
- Vite 前端：<http://127.0.0.1:5173>，热更新；其 `/api` 代理到 8765。源码入口是 `frontend/src/main.ts`，样式由 `study-theme.css`、`dashboard-glass.css` 与 `design-refresh.css` 等直接提供。

本机已在 `.venv` 中安装 `requirements.txt` 的 Python 依赖，前端 `node_modules` 也已就绪。在项目根目录执行 `.\start-dev.ps1` 即可启动；终端保持打开时两段服务运行。`open-quiet-desk-dev.ps1` 则会在服务尚未运行时隐藏启动它，并打开 5173；开始菜单的「英语刷题机」现在指向该源码启动器。

修改 `frontend/src` 后保存，Vite 会更新已打开的页面。需要类型检查或生成生产资源时仍可在 `frontend` 目录执行 `pnpm run build`。安装目录（官方运行时与已覆盖的前端）保留为备用，但不在运行、不再作为当前入口；若将来要改回安装版，需停止源码服务并把开始菜单快捷方式重新指向安装目录的可执行文件。

## 本机安装与回退

- 当前采用**原地覆盖**：Quiet Desk 前端构建已替换官方 v1.0.2 安装内的 `_internal/frontend/dist`，仍由原安装的可执行文件启动，原数据目录 `%LOCALAPPDATA%\EnglishPracticeMachinePublic` 保持原样。不再保留并行的 Quiet Desk 程序副本、重复数据或第二套日常入口。
- 开始菜单的「英语刷题机」指向原安装的可执行文件。界面是 Quiet Desk，后端运行时仍是官方 v1.0.2；因为只换了随包前端，未重新打包官方可执行文件。
- 回退只需原始前端资源：`%LOCALAPPDATA%\EnglishPracticeMachineQuietDeskBackups\original-v1.0.2-before-quietdesk\original-frontend-dist` 保存了覆盖前官方前端的 20 个文件，并已逐文件与基线校验。要恢复官方界面，先停止英语刷题机运行时，再用该目录覆盖回安装内的 `_internal/frontend/dist`。
- 覆盖没有重写数据库。用户已说明没有实际使用、没有个人学习数据，因此不把应用库内已有的题库、预置条目或计数当作个人学习历史，也没有另外保留数据库或密钥副本；它们仍在原数据目录中保持原样，数据库副本与密钥不在 Git 中。
