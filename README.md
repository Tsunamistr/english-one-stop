<div align="center">

  <img src="docs/images/cover.webp" alt="英语一站式 Windows封面" width="100%">

  # 英语一站式

  **One-stop English learning · 题库 · 阅读 · 写作 · 词汇 · AI 复盘**

  面向一站式英语学习者的本地学习工具

  <p>
    <a href="README.en.md">English</a> · <a href="docs/question-bank-format.md">题库格式</a> · <a href="LICENSE">GPL-3.0-only</a>
  </p>

  <p>
    <a href="https://linux.do/" target="_blank" rel="noopener noreferrer"><img src="https://img.shields.io/badge/LINUX-DO-FFB003.svg?logo=data:image/svg%2bxml;base64,DQo8c3ZnIHhtbG5zPSJodHRwOi8vd3d3LnczLm9yZy8yMDAwL3N2ZyIgd2lkdGg9IjEwMCIgaGVpZ2h0PSIxMDAiPjxwYXRoIGQ9Ik00Ni44Mi0uMDU1aDYuMjVxMjMuOTY5IDIuMDYyIDM4IDIxLjQyNmM1LjI1OCA3LjY3NiA4LjIxNSAxNi4xNTYgOC44NzUgMjUuNDV2Ni4yNXEtMi4wNjQgMjMuOTY4LTIxLjQzIDM4LTExLjUxMiA3Ljg4NS0yNS40NDUgOC44NzRoLTYuMjVxLTIzLjk3LTIuMDY0LTM4LjAwNC0yMS40M1EuOTcxIDY3LjA1Ni0uMDU0IDUzLjE4di02LjQ3M0MxLjM2MiAzMC43ODEgOC41MDMgMTguMTQ4IDIxLjM3IDguODE3IDI5LjA0NyAzLjU2MiAzNy41MjcuNjA0IDQ2LjgyMS0uMDU2IiBzdHlsZT0ic3Ryb2tlOm5vbmU7ZmlsbC1ydWxlOmV2ZW5vZGQ7ZmlsbDojZWNlY2VjO2ZpbGwtb3BhY2l0eToxIi8+PHBhdGggZD0iTTQ3LjI2NiAyLjk1N3EyMi41My0uNjUgMzcuNzc3IDE1LjczOGE0OS43IDQ5LjcgMCAwIDEgNi44NjcgMTAuMTU3cS00MS45NjQuMjIyLTgzLjkzIDAgOS43NS0xOC42MTYgMzAuMDI0LTI0LjM4N2E2MSA2MSAwIDAgMSA5LjI2Mi0xLjUwOCIgc3R5bGU9InN0cm9rZTpub25lO2ZpbGwtcnVsZTpldmVub2RkO2ZpbGw6IzE5MTkxOTtmaWxsLW9wYWNpdHk6MSIvPjxwYXRoIGQ9Ik03Ljk4IDcwLjkyNmMyNy45NzctLjAzNSA1NS45NTQgMCA4My45My4xMTNRODMuNDI2IDg3LjQ3MyA2Ni4xMyA5NC4wODZxLTE4LjgxIDYuNTQ0LTM2LjgzMi0xLjg5OC0xNC4yMDMtNy4wOS0yMS4zMTctMjEuMjYyIiBzdHlsZT0ic3Ryb2tlOm5vbmU7ZmlsbC1ydWxlOmV2ZW5vZGQ7ZmlsbDojZjlhZjAwO2ZpbGwtb3BhY2l0eToxIi8+PC9zdmc+" alt="LINUX DO 社区"></a>
    <img src="https://img.shields.io/badge/platform-Windows-2563EB?style=flat-square&logo=windows&logoColor=white" alt="Windows">
    <img src="https://img.shields.io/badge/version-1.0.1-F59E0B?style=flat-square" alt="1.0.1">
    <img src="https://img.shields.io/badge/privacy-local--first-16A34A?style=flat-square" alt="Local first">
    <img src="https://img.shields.io/badge/license-GPL--3.0--only-7C3AED?style=flat-square" alt="GPL-3.0-only">
  </p>
  <p>
    <a href="#sponsor"><img src="docs/assets/fastai-sponsor.svg" alt="FastAI 模型赞助商"></a>
    <a href="#support"><img src="https://img.shields.io/badge/%E8%B5%9E%E5%8A%A9%E6%9C%AC%E9%A1%B9%E7%9B%AE-%E5%BE%AE%E4%BF%A1-07C160.svg?logo=wechat&logoColor=white" alt="微信赞助本项目"></a>
  </p>
</div>

## 关于本仓库

本仓库（[Tsunamistr/english-one-stop](https://github.com/Tsunamistr/english-one-stop)）是 **英语一站式 / English One-Stop** 的独立衍生版本，基于 **往事随风k** 的开源项目 [wssfk12138/english-multiple-choice-practice-machine](https://github.com/wssfk12138/english-multiple-choice-practice-machine)（GPL-3.0-only）继续开发而来。

- 原项目的著作权归原作者 **往事随风k** 所有；本仓库不是原作者的官方发布，也不代表原作者认可或维护本仓库的改动。
- 本仓库在原项目之上的新增与改动（离线词典与 FSRS 单词学习、外刊阅读、主观题 AI 判分、备份恢复、主页登录统计、界面重做等）由 [Tsunamistr](https://github.com/Tsunamistr) 维护，详见 [QUIET_DESK.md](QUIET_DESK.md)。
- 代码继续以 **GPL-3.0-only** 许可发布，完整条款见 [LICENSE](LICENSE)；第三方组件与题库内容许可见 [NOTICE.md](NOTICE.md)。

> 下方“下载 1.0.1”中的 Windows / Android 安装包链接指向原作者发布的旧版本，**不包含本仓库的改动**。当前仓库版本请通过源码运行（见 [QUIET_DESK.md](QUIET_DESK.md) 与 `start-dev.ps1` / `open-quiet-desk-dev.ps1`）。

## 下载 1.0.1

| 平台 | 版本 | 获取方式 |
| --- | --- | --- |
| Windows 10 / 11 | 1.0.1 | [安装包](https://github.com/wssfk12138/english-multiple-choice-practice-machine/releases/download/v1.0.1/EnglishPracticeMachinePublic-1.0.1-Setup.exe) · [免安装 ZIP](https://github.com/wssfk12138/english-multiple-choice-practice-machine/releases/download/v1.0.1/english-practice-machine-windows.zip) |
| Android 手机 / 平板 | 1.0.1 | [下载 APK](https://github.com/wssfk12138/android-english-multiple-choice-practice-machine/releases/download/v1.0.1/english-practice-machine-android-1.0.1.apk) · [Android README](https://github.com/wssfk12138/android-english-multiple-choice-practice-machine) |

> **1.0.1 修复**：在计时模式、听力单元且尚未作答时退出练习，确认“继续退出”后页面会停留在原处、无法离开。现在可以正常返回题库，Windows 与 Android 两端均已修复。

覆盖安装会保留本地题库、练习记录和模型配置。应用内检查更新会先核对文件大小与 SHA-256，再启动安装程序。

![英语一站式主界面](docs/images/homepage-public.png)

*README 截图使用项目自建演示题库，不包含个人 API、做题记录或单词本数据库。*

## 让有限的题目，也能反复刷出新鲜感

英语一站式（English One-Stop，原英语刷题机 / English Practice Machine）是一款面向长期英语学习者的本地一站式学习应用，覆盖题库练习、听力、写作、词汇与 AI 复盘。

它不是一套内容固定、无法扩展的封闭题库，而是一套可以由使用者持续导入、整理和分享题库的英语学习工具。项目目前支持考研英语（一/二）以及大学英语四、六级的主要客观题型，并可通过开放的题库格式扩展到其他英语考试。

使用者可以通过 API 接口接入自己选择的大模型，让模型辅助完成错题分析、单词翻译与记忆、题库考点标注、导入草稿校正和英语学习问答。完整的 API 配置与模型管理功能，让使用者可以自由选择本地模型或远程模型，而不被绑定到某一家服务。

项目采用 local-first 设计：题库、做题记录、错题本、单词本和模型配置默认保存在本机 SQLite 数据库中；基础刷题和判分不依赖大模型。

![英语一站式功能一图看懂](docs/images/feature-overview-public.webp)

*信息图中的词汇卡片为展示用画面，不是随仓库分发的单词本数据。*

### 📦 自由题库

支持自行导入 Word 题库，也支持通过 ESQ 格式导入、导出和分享题库。不同使用者可以互相交换题库，而个人练习记录、错题、单词本、聊天记录和 API 配置不会写入分享包。

### 🤖 大模型辅助学习

大模型不仅用于普通聊天，还可以辅助分析高频错题、翻译和记忆单词、标注题目考点、发现题库结构问题并提出导入校正建议。模型不能直接改写正式题库，需要用户确认的修改不会被静默执行。

### 🔌 完整的模型配置管理

支持保存多个 API 配置、自动拉取可用模型、测试连接、设置默认模型、启用或停用 API，以及控制模型是否出现在选择器中。内置 OpenAI Chat、OpenAI Responses、Anthropic、Google、Kiro 和 Command Code 六种协议适配，本地 Ollama、LM Studio 等兼容服务也可接入。

### 🔁 自由刷题

随机练习始终抽取完整篇目；选项可以在每次练习前重新打乱；错题重做保留文章语境，但只要求回答曾经做错的题；错题分析只给出错误类型和复习建议，尽可能避免通过翻译或复述原题强化答案记忆。

> 我们希望即使题目数量有限，每一次重新练习仍然需要理解文章、判断逻辑和重新作答，而不是把反复刷题变成机械地背答案。

项目当前发布 `1.0.1`。核心刷题、错题本、单词本、AI 助手、模型辅助导入、局域网同步和 ESQ 题库分享链路已经可以使用；公开 CI 和更多考试模板仍在完善中。

## 功能概览

| 模块 | 当前能力 |
| --- | --- |
| 主页 | 学习概览、登录统计（最长连续登录 + 近 4 周点亮圆点）、按题型快速开始、单词本速览（词条 / 今日到期 / 已掌握 + 每 5 秒翻页的词汇回顾）、外刊阅读速览（未读 / 收藏 / 订阅源 + 最新 3 篇未读直达）、暗色模式 |
| 练习 | 按年份整卷、随机抽整篇、考研英语一/二、四六级听力/选词填空/段落匹配/阅读 |
| 提交 | 整篇提交、整卷提交、未答题定位、得分/正确数/错题数反馈 |
| 错题本 | 按年份 → 篇目组织、重做/分析、高频错题统计、分析缓存与重做门控 |
| 单词本 | 文章/题干/选项右键收藏、退出练习后批量翻译、同义/反义/形近词辨析 |
| 外刊阅读 | RSS/Atom 订阅、内置 12 个全文 RSS 频道并归并为 4 个站点来源（The Conversation 6 个主题频道、MIT Technology Review AI、CGTN China / Business / Culture / Opinion、Pandaily 中国科技）、同站多主题聚合 + 主题筛选、考纲词覆盖排序、OPML 导入、文章阅读、划词查离线词典并加入单词本 |
| AI Tutor | 口语对话练习：6 个预设角色 + 20 个预设主题（5 类）+ 自定义角色/主题、10 张推荐场景卡、按住说话、流式 ASR / LLM / TTS、打断/重播/提示、复盘报告与记录（Volcengine 豆包语音 Seed TTS 3.0 + 流式 ASR 2.0）；模型配置与 API 管理仍在「模型与 API」 |
| 题库 | 多题库配置、回收站、Word/PDF 草稿、答案/音频附件、ESQ 1.1、批量导入 |
| 数据 | 本地存储、可复制备份、API Key 使用 Windows DPAPI 加密 |

## 详细功能

### 1. 主页与学习概览

- 用简洁的学习面板查看最近练习、累计得分和待复习内容。
- 登录统计：每次打开应用会在本地记录当天，主页右上角日期卡下方以与日期卡同宽（204px）的紧凑块展示**最长连续登录天数**与**近 4 周点亮圆点**：日期卡下方约 13px 是统计标签「最长连续登录 / Longest streak」，标签与大号衬线数字 3.15rem（不写 days/天，数字即天数）之间留约 5px 间距；圆点区顶部与数字腰部齐平，圆点区底部比左侧文案基线低约 9px（距题库行 19px）；单个数字右缘到圆点区约 23px。日期卡内的大号日期数字也做了顶部对齐微调，视觉上与右侧月份文字顶部齐平。已登录日期带贴纸式主题投影：浅色主题为**主题黄色圆点**配 2px 66% 墨色投影；暗色主题下：8px 黄色圆（`--marker`）作为底层阴影，与未点亮灰点同尺寸、同中心对齐；其上通过 `::after` 叠一个同样 8px 的主题青色圆（`var(--ledger-bg)`，并带 1px 黄色内描边 `inset 0 0 0 1px var(--marker)`），向左上偏移 1.5px，于是黄色底圆在右下方露出约 1.5px 的新月形阴影，与未点亮灰点保持同一行列对齐。今天为空心墨色圆环（暗色下为米白色圆环），未登录/未来为浅灰圆点；星期字母与圆点列中心完全对齐。达到两位数/三位数时，统计列自动加宽为 88px、圆点区收紧为 112px 并保持右对齐，数字按位数缩放为 2.85rem / 2.3rem / 1.8rem，腰部仍与圆点表顶部对齐且不遮挡（如 365 天时数字与圆点间距约 18px）。只保存在本机数据库并随备份迁移，不做账号或云端同步。
- 支持深色模式，适合长时间阅读。
- 首页底部并排展示「单词本」与「外刊阅读」两个真实数据模块（只读加载，不改动数据库）：
  - **单词本**：显示词条 / 今日到期 / 已掌握数量。有词时以 2×2 卡片展示词汇回顾，**每 5 秒翻页**（悬停或聚焦时暂停，可用圆点手动翻页，开启减少动效时停用自动翻页）；重复加入两次及以上的高频词优先展示，并以 `🌟` 标记；点击卡片进入对应词条。没有到期词时脚注提供「开始背单词」，到期数大于 0 时显示「复习到期 N 词」直达复习；空词本、释义整理中与加载失败各有单独提示。
  - **外刊阅读**：显示未读 / 收藏 / 已启用订阅源数量，并列出最新 3 篇未读文章（来源、阅读时长、考纲词数），点击经 `/reading?article=…` 直接在阅读页打开；脚注可进入「阅读未读」或「收藏文章」筛选；空态区分「全部读完了」与「还没有订阅源」。
- 可从主页「题型练习」进入随机完形、随机阅读、随机 Part B 或听力练习。当前题库配置的已发布试卷若绑定了翻译或写作主观题，同一张题型索引表末尾会追加一行「主观题 / Subjective」，副标题与其它行一致只显示题量（如 `3 题可练` / `3 questions`），所在试卷放在悬停提示里；点击后打开最新试卷并定位到第一道主观题（已有进行中的该卷练习则继续沿用），其余翻译/写作题可在卷内标签页切换，主观题随整卷提交后由 AI 批改，与「按年份刷题」的规则一致。
- AI Tutor 位于左侧导航，独立路由 `/assistant`，不再嵌入做题页面；做题页面不放置聊天窗口，避免分散注意力。

### 2. 练习模式

#### 按年份刷题

选择某一年后，可以完成该年份的整套客观题。提交方式有两种：

- **单篇提交**：做完完形、某篇阅读或 Part B 后单独判分，适合分段学习。
- **整卷提交**：完成该年份全部题目后统一判分并查看整卷成绩。

如果目标范围内有未答题，程序不会提交，而是提醒缺题并跳转到第一道未完成的题。

#### 随机刷题

随机模式按**完整篇目**抽取，而不是把文章拆成孤立小题：

- 完形填空：一篇文章 + 20 道题。
- 阅读 Part A：一篇文章 + 5 道题。
- Part B：一篇材料 + 5 道题。

这样既能保留上下文，也不会因为只记住某一道题的选项顺序而失去训练价值。

#### Part B 题型

第一版纳入以下 Part B 变体：

- 段落插入（paragraph insertion）
- 句子插入（sentence insertion）
- 段落排序（paragraph ordering）
- 小标题匹配（title matching）
- 信息/观点匹配（information or viewpoint matching）

完形和 Part B 中需要填写的位置使用结构化空位标记，渲染时会将下划线与数字正确对齐，避免“数字悬在下划线中间”或空位难以定位。

#### 英语二与四六级题型

- 考研英语（二）支持 T/F 判断式 Part B，并继续使用完整篇目练习和稳定选项键判分。
- 四六级支持听力、选词填空、长篇段落匹配和仔细阅读。选词填空使用文章 + A—O 可拖拽词库；段落匹配使用陈述旁的字母选择器。
- 听力原文不显示，也不进入错题分析；音频按整轨播放、整段提交。启用计时器时不能拖动进度，未计时时可以自由定位。
- 未完成听力练习直接退出时会明确提示本次记录不会保留。

#### 做题体验

- 可在开始前选择是否打乱选项。
- 选项显示顺序可以改变，但系统使用稳定的内部选项键判分，不会因打乱而误判。
- 答案会自动保存，刷新页面后可以继续当前练习。
- 可选计时；练习过程中点击“休息一下”会暂停计时，继续练习后恢复。
- 提交后立即显示本篇得分、本篇错题数；整卷提交后额外显示整卷得分和各篇成绩。

### 3. 错题本与错题分析

错题本按“年份 → 具体篇目”组织，避免把同一年不同文章混在一起。年份和篇目右侧分别提供操作按钮：

- 开始重做该年份的错题，或只重做某篇错题。
- 开始分析该年份的错题，或只分析某篇错题。

重做错题时保留完整文章，但只要求回答过去做错的题；做对的题不重复显示，既保持语境，也减少无效重复。

系统会保留每次选择记录，并给近期记录更高权重。默认将 `wrong_count >= 3` 的题标记为高频错题，也支持手动标记/取消标记。

错题分析遵循“尽量不翻译原题”的刷题理念：

- 模型收到题号、题目、用户错误选项、标准答案及结构化考点信息。
- 输出错误类型的数量和比例，以及可执行的复习建议。
- 不向用户展示题号，也不大段翻译题目和选项，降低再次刷题时的记忆干扰。
- 当证据不足时保留“不确定”，不会强行把错误归因于词汇、语法或逻辑中的某一种。

题库还可以先批量标注考点、词汇需求、上下文依赖、常见陷阱和注意事项。人工编辑或锁定后的标签不会被后续批量任务覆盖。

分析结果会缓存在本机。同一篇错题在完成下一次重做前只展示已有报告，不会重复消耗模型；完成重做后才允许重新分析，并把上一次错误选项快照提供给模型进行趋势比较。

### 4. 单词本

在文章、题干或选项中，用鼠标右键选中一个单词或不超过 5 个词的短语即可加入单词本。

设计原则是**加入时不显示翻译**：

1. 加入时立即保存单词、真题原句、出处年份、篇目和出现次数。
2. 只有离开答题界面时才把全部待处理单词加入批量翻译队列，单篇/整卷提交不会提前触发。
3. 路由离开、页面隐藏或应用切换会触发可靠入队；下次启动会恢复已入队但未完成的任务。
4. 单词本显示 `queued`、`translating`、`ready`、`failed` 等翻译状态。

单词本当前支持：

- 普通中文释义优先展示。
- **发音**：单词详情、复习、每日一学、离线词典与背单词卡片中的音标统一用斜线包裹显示（如 `/kən'tinju:/`，原始数据已带斜线或方括号时不会重复添加）；音标旁提供紧凑的美音（US / 美音）按钮（28px 高、.7rem 字、5px 圆角，空闲为透明描边，播放中改为浅主题色底 + 实心停止方块）。单个英文单词优先读取在线词典发音（有道公开发音接口，单次请求约 250–400ms，12KB 左右的 MP3），首次听到后缓存到本机数据目录 `speech_audio/`，之后离线也能直接复用；网络不可用、接口失败或设置 `ENGLISH_PRACTICE_SPEECH_ONLINE=0` 时自动回退到本地 sherpa-onnx 离线合成（`tts/en_US`，美音，首次加载约 4 秒、之后每词约 0.3–0.4 秒）；短语与句子仍由本地模型合成。背单词时每个新词出现后自动朗读一次，点击音标旁的 US 按钮可重播或停止；若浏览器在首次点击前拦截自动播放，会静默跳过，作答后的下一个词恢复正常自动发音。
- 词表按「单词 → 释义 → 词性与学习状态」分层排版：单词用衬线大字，遇见次数弱化为小号辅助文字，释义使用次级墨色，词性显示为小标签，展开箭头贴右并在展开时翻转。右侧详情把补缺失败收成一条带行内重试按钮的紧凑提示，底部「标记重点 / 标记已掌握」与头部「编辑 / 删除」使用统一的紧凑尺寸（42px / 34px）。
- 语境释义放在“真题中的遇见”旁边，用于说明该词在原句中的含义。
- 同一词重复加入会累计“遇见次数”；达到两次及以上自动显示 `🌟` 高频标记。
- 支持人工标记重点、搜索、筛选、编辑、删除和重试翻译。
- **背单词**：在单词本页面选择词书（考研英语大纲、四级、六级、高考、雅思、托福、GRE）逐词自评；选“不认识”或“模糊”的词会加入单词本并立即进入 FSRS 复习安排，选“认识”的词只记录进度，不加入单词本，并会先原地显示约 0.5 秒词义（带一声 Web Audio 合成的两音「叮咚」提示音，离线可用、无需音频资源）再跳到下一词，避免把似曾相识误当认识。
- **统一复习队列**：背单词不会的词、做题时右选中标记“不认识 · 加入单词本”的生词、离线词典里收藏的词，共用同一个单词本和到期复习队列；“今日复习”使用 FSRS-6 调度（`py-fsrs`），提供不认识 / 模糊 / 认识 / 熟练四档评分，按钮上直接显示预计的下次复习间隔。
- **离线词典**：内置 ECDICT 子集（约 3.8 万词条，含音标、中文释义、考纲标签、柯林斯星级与词形变化，数据以 MIT 许可随程序分发）；不联网也能在单词本页面查词、直接加入单词本，或在做题时右选中生词先看离线释义再加入。“今日复习”原有三档状态扩展为上述 FSRS 四档。
- 可按全局显示设置展开同义词、反义词和形近词辨析；形近词优先使用本地单词本匹配，模型只补充自然存在的关系。
- 已完成或人工编辑的释义不会被自动翻译覆盖。

### 4.1 外刊阅读（RSS 订阅）

侧栏「外刊阅读」是一个独立的持续阅读模块：

- 内置 12 个**全文** RSS 频道、归并为 4 个站点来源，按常考主题组合，并保留一个 AI 专题：
  - **The Conversation** 6 个主题频道（CC BY-ND 4.0）：Politics + Society、Economy、Education、Arts + Culture、Health、Environment；
  - **MIT Technology Review · AI**：人工智能深度报道与分析（全文 RSS，个人阅读用途；文章保留来源与原文链接）；
  - **CGTN · China / Business / Culture / Opinion**：中国国际电视台英文网站的 4 个频道，提供中国社会、经济商业、文化艺术与观点评论的英文报道（全文 RSS，个人阅读用途；文章保留来源与原文链接）；
  - **Pandaily · China Tech**：中国科技、AI、电动车与创业公司的英文报道（全文 RSS，个人阅读用途；文章保留来源与原文链接）。
  - 国内其它英文媒体暂未内置：China Daily 官方 RSS 旧地址目前返回 404、`/rss` 页面内容停更在旧稿，新华网英文 RSS 已停更，Sixth Tone / Global Times / People's Daily Online 的 RSS 仅有标题或极短摘要，因此按「只内置全文源」的原则未收录；仍可通过自定义 RSS 地址或 OPML 自行添加其它可用来源。
  - 只有一两句摘要或“1 分钟简介”的 RSS 源不再作为内置来源；旧版内置的 NASA / ScienceDaily / Psyche / Smithsonian / NPR 等会在升级时自动移除，其中仍有收藏文章的来源会保留为暂停的自定义来源，不会丢失收藏。想看的摘要型来源仍可手动添加 RSS 地址或通过 OPML 导入。旧数据库升级时通过 `reading-builtin-feeds-v5` 自动补入 CGTN 4 个频道与 Pandaily（不重复插入、不恢复用户已删除的内置源）。
  - 首次打开或超过 3 小时会自动刷新，也可手动「刷新订阅」。
- **同站多主题聚合**：同一站点的多个主题频道在左侧来源栏只显示为一个来源（`The Conversation`、`CGTN`；MIT Technology Review 与 Pandaily 各只有一个频道，各自成源），点击来源即聚合该站全部频道的文章，按最新 / 考纲词优先统一排序，未读数与文章数也是合计值；列表上方会出现「全部主题 / 该站各频道」筛选按钮，可继续只看某个频道。抓取、暂停、删除与「订阅源」弹窗仍按单个 RSS 频道管理（弹窗内注明聚合规则）；顶部「订阅源」按钮的计数为聚合后的来源数，弹窗「Your feeds」显示实际订阅频道数。窄屏下来源栏自动改为单列显示完整来源名。
- **考纲词覆盖与排序**：文章入库时与内置考研大纲词库（约 4800 词）比对，估算文中出现的不同大纲词数及其占不同词的比例；列表卡片显示「考纲词 N」，列表头可在「最新 / 考纲词优先」间切换（选择会记在本机），考纲词优先会先显示大纲词更多的文章，便于按考试词汇重合度选读。文章主题（政治 / 经济 / 教育 / 文化 / 健康 / 环境 / 心理等）由关键词分类后随文章保存，供筛选与后续扩展使用。
- 支持添加任意 http(s) RSS/Atom 地址（设置名称可选）和导入 OPML 订阅列表；在「订阅源」弹窗里可暂停/启用、删除订阅源（删除会同时移除其已下载文章及收藏）。
- 左侧来源栏按来源筛选，顶部可按全部 / 未读 / 收藏筛选并搜索标题或摘要；点击收藏按钮可稍后阅读，打开文章会自动标为已读，也可手动标为已读/未读。
- 阅读页使用衬线正文排版，支持图片/列表/引用/表格，保留作者、日期、来源、许可证和原文链接；**选中任意英文单词或短语**会弹出离线词典释义与考纲标签，可直接加入单词本（复用 ECDICT 与 FSRS 复习队列；词典未收录时可加入并由 AI 后台翻译）。
- 订阅与文章缓存在本地 SQLite（随主库备份），HTML 在入库前按白名单清洗（移除脚本、事件属性、内嵌框架，补全相对链接并外链新窗口）；默认不进入 ESQ 导出和局域网共享。

### 5. AI Tutor 口语对话与模型设置

AI Tutor 是可选增强功能，不启用模型也可以完成全部基础刷题流程。

#### AI Tutor 口语对话练习

左侧导航「AI Tutor」（`/assistant`）已重做为口语练习工作台，内部五个页签：**练习 / 自由闲聊 / 角色 / 主题 / 记录**。首页在 Vocabulary / Reading 模块下方新增全宽 **AI Tutor / AI 口语对话** 模块（与左侧导航顺序一致：单词本 → 外刊阅读 → AI 口语对话）：统计角色 / 主题 / 练习记录，展示语音与对话模型就绪状态、两张模式入口卡（Scene practice 主题练习 → `/assistant`、Free talk 自由闲聊 → `/assistant?tab=free`，带右侧箭头，移除了盲听卡）以及底部「打开 AI 口语对话」和「上次练习：角色 × 主题/自由闲聊」（无记录时显示「开始自由闲聊」）。

- **练习**：选择角色 + 主题（可自由搭配，也可一键套用推荐场景），设置 CEFR 难度（A2–C1）、目标时长（5/10/15/20 分钟）和纠错方式（沉浸式 / 即时轻提示 / 关闭），点击「开始对话」进入专注模式房间（全局侧栏收成图标栏）。
- **自由闲聊**：独立的无主题对话页签；顶部说明自由闲聊规则与 3 个特点（不设主题 / 36 个语气标签 / 进入前可选盲听），下面直接列出全部预设与自定义角色卡片选择（默认 Sarah 口语陪练伙伴，选中卡片带墨色边框与偏移阴影），再下方是独立的「本场设定 / SESSION SETTINGS」卡片，只包含「房间显示」（显示文本 / 盲听模式）和「进入自由闲聊」按钮（难度 / 时长 / 纠错固定按 B1 / 沉浸式 / 10 分钟），点击后直接进入房间；最近练习、历史记录与复盘里标题显示「角色 × 自由闲聊」。
- **角色与主题**：内置 6 个角色（Prof. Evans 考研复试考官、Sarah 口语陪练伙伴、Mia 咖啡店主理人、Mr. Carter 求职面试官、Alex 旅行信息员、Maya 观点讨论伙伴）、5 类 20 个主题（备考面试 / 日常口语 / 旅行英语 / 职场沟通 / 观点讨论）和 10 张推荐场景卡。预设项不可直接修改或删除，可「复制」为自定义后编辑；自定义角色可设名称、身份、性格与说话方式、音色（7 个 Seed TTS 3.0 英文音色，可调语速 0.8–1.2×）、默认语气指令、开场白、边界及高级追加提示词；自定义主题可设标题、分类、难度、场景说明、我的目标、对方立场、关键句型和开场问题。
- **对话房间**：像剧本一样的「通话舞台」而不是聊天气泡；顶部只保留左侧退出与右侧计时/轮次/盲听徽标/场景简报，角色、音色、主题或自由闲聊与 CEFR 难度放在舞台头部副标题；按住圆形按钮（72px，按下时整体向右下沉入偏移阴影、无外发光）或空格说话（16 kHz PCM，每 200 ms 流式上行），松手结束；底部操作栏两侧按钮（重播 / 结束对话）垂直对齐中间圆形按钮的圆心，提示文字绝对定位在按钮下方 13px；识别中间结果实时替换显示；AI 流式文字逐字出现并同步语音回复，主按钮在 AI 说话时变为「点击打断」；「练习」页的设置行（LEVEL / LENGTH / FEEDBACK STYLE 旁）与「自由闲聊」页的「本场设定」卡片中都有「房间显示」选项，可选「显示文本」或「盲听模式」；进入房间后按此设定锁定，房间内不能修改（盲听模式下只显示静态“盲听模式”徽标）。盲听模式隐藏当前台词、完整文字稿、提示按钮和右侧场景简报，舞台只显示音频波形状态与“文本已隐藏”提示，文字稿区域显示盲听说明占位；房间主体变为单列，结束后复盘仍显示全文。房间左下角提供「重播上句」（重播 AI 上一句音频，含语气标签，盲听模式下同样可用）与「提示」（优先 AI 给出一句英文 + 中文释义，模型不可用时回退主题关键句型；盲听模式下隐藏），以及「结束对话」。右侧可折叠场景简报显示主题背景、你的目标、对方立场、关键句型、提示和隐私说明（盲听模式下隐藏）。
- **语气控制**：Seed TTS 3.0 双向流式接口只支持 36 个行内标签闭集合。固定场景仅允许 12 个（`[happy]`、`[excited]`、`[surprised]`、`[sad]`、`[nervous]`、`[tired]`、`[whispering]`、`[laughs]`、`[chuckles]`、`[sighs]`、`[gasps]`、`[clears throat]`）；自由闲聊模式（会话 `mode=free`）允许全部 36 个，通过 AI Tutor 顶部「自由闲聊」页签进入（独立角色选择页，默认 Sarah，可更换角色）。提示词会把角色的 `tone_instruction` 作为声音底色同步给 LLM，由 LLM 按场景与角色底色自行决定标签，每条回复预算固定场景 2 个、自由闲聊 3 个。后端流式清洗器（`backend/app/services/tutor_tags.py`）在文本进入切句器和 TTS 前只放行当前模式白名单内的规范小写标签：大小写/别名/官方中文标签归一化，自造与越界标签、不支持的标签、全角/圆括号/星号等变体、未闭合或超长括号、无正文跟随的控制标签、超预算标签一律丢弃；跨分块发送时会给后续块补上当前生效的控制标签。字幕/转写与历史自动移除标签，仅 TTS 原始文本和重听保留。
- **复盘**：结束后由对话模型生成中文复盘（整体评价、做得好的地方、可以改进的地方、表达升级「你的原句 → 更自然的说法 → 说明」、本场值得记住的表达、下一步建议）并保存；统计开口时长、发言轮次、平均句长与填充词次数。模型失败或无法解析时自动生成本地统计版复盘（标注为本地生成）。
- **数据与隐私**：角色、主题、会话、轮次、复盘保存在本地 SQLite（`tutor_roles / tutor_topics / tutor_sessions / tutor_turns`）；会话保存开始时的角色/主题快照，修改或删除自定义角色/主题不影响历史记录，支持「再练一次」按快照新建会话。**不保存录音**，只保留转写、时长和复盘；语音 Key 通过 Windows DPAPI 加密保存在本机数据库（或环境变量），不会回传浏览器。

**语音服务配置（软件内或环境变量）**：AI Tutor 语音使用火山引擎豆包语音，需要先在[豆包语音控制台](https://console.volcengine.com/speech)为对应项目开通「豆包语音合成模型 3.0」和「豆包流式语音识别模型 2.0」。之后有两种配置方式：

- **软件内配置（推荐）**：打开 AI Tutor 页面，点击标题栏的语音状态胶囊（「语音服务未配置 / 语音服务已就绪」）或提示条里的「配置语音」按钮，粘贴豆包语音 API Key（UUID 形式）后点「保存并测试」。Key 通过 Windows DPAPI 加密保存在本机数据库 `app_settings`（键 `volc_speech_api_key`），接口只返回是否已配置与来源（`app / env / none`），绝不回传 Key；同一弹窗可「清除已保存 Key」。**软件内保存的 Key 优先于环境变量**，保存后无需重启即可生效。
- **环境变量（备选）**：在启动后端的终端设置 `VOLC_SPEECH_API_KEY`（`start-dev.ps1` 会继承当前终端环境）；没有软件内 Key 时使用它：

```powershell
$env:VOLC_SPEECH_API_KEY = "<豆包语音 API Key，UUID 形式>"
.\start-dev.ps1
```

对应接口：`GET /api/speech/config`、`PUT /api/speech/config`（`{api_key}`）、`DELETE /api/speech/config`、`POST /api/speech/config/test`（握手验证流式 ASR 资源 + 用默认 Sarah 音色合成一个 “Hi” 并丢弃音频）。

- ASR：`wss://openspeech.bytedance.com/api/v3/sauc/bigmodel`，资源 `volc.seedasr.sauc.duration`（流式输入、累积修正，最终结果为权威转写）。
- TTS：`wss://voice.cn-beijing.volces.com/api/v3/text-to-speech/<voice_id>/streaming-input`，模型 `doubao-seed-tts-3.0`，返回 24 kHz 16-bit 单声道 PCM，由浏览器 WebAudio 排队无缝播放；默认音色 `multi_female_sarah_v3_uranus_bigtts`。
- 对话模型仍使用「模型与 API」中已配置的默认 profile（需支持 OpenAI 兼容流式输出；非 OpenAI 协议自动回退为一次性回复）；对话模型 Key 由本机 DPAPI 加密凭据库保存，不会发送给浏览器。
- **OpenCode Go**：Base URL 填 `https://opencode.ai/inference/go/v1`（只列出 2 个 Go 订阅模型 `deepseek-v4.1-flash` / `deepseek-v4.1-flash-fast`）；不要填 `https://opencode.ai/inference/openai/v1`，那是 Console 按量余额通道，用 Go Key 调 `deepseek-v4.1-flash` 会返回 402（该模型 billed from your balance, not your Go subscription）。后端对 `opencode.ai` 会自动带上 Go 必需的 `x-opencode-session` 请求头（每个会话稳定）。
- 未配置语音 Key 时，界面上方会提示「还差一把语音钥匙」，可浏览角色/主题和历史，配置后才能开始语音对话。

#### 模型与 API 设置

支持的模型管理能力：

- 保存多个 API 配置。
- 为配置设置名称、接口地址、API Key、默认模型和最大输出 Token。
- 可调整 Temperature；界面会提示低温度更适合判分、标注和结构化导入，高输出 Token 更适合长文档校对。
- 启用/停用某个配置，控制某个模型是否显示在模型选择器中。
- 自动拉取可用模型；对 Ollama 兼容服务支持 `/api/tags` 回退。
- 测试 API 连接，并在聊天窗口内切换模型。
- 保存多个对话，支持新建、切换和删除会话。

内置 `openai-chat`、`openai-responses`、`anthropic`、`google`、`kiro` 和 `command-code` 六种协议适配器，可按协议转换消息、图片附件、推理强度和响应文本。本地 Ollama、LM Studio 等兼容服务可使用相应的 OpenAI 协议，具体能力取决于用户配置的服务和模型。

当前验证覆盖六种协议的本地请求/响应契约、推理强度映射、后端测试和前端构建；尚未向六类真实供应商端点发起请求，因此不能视为全部服务的真实连通性认证。

AI 可用于：

- 学习问答和复习计划讨论。
- 单词本批量翻译。
- 高频错题的错误类型统计与复习建议。
- 预先批量标注题库考点。
- 为 Word/PDF 导入草稿核对答案、修正题号映射，并在用户开启高风险开关时修正题干和选项归属。

安全边界：

- 模型不能直接修改正式题库；导入校正和标签建议必须由用户确认后才写入。
- API Key 使用 Windows DPAPI 加密后存入本地数据库。
- 只有在用户主动调用相应功能时，聊天内容、词汇语境、错题材料或题库草稿才会发送到所选远程模型；请根据服务商政策选择模型。

### 6. 题库配置、回收站与批量管理

- 可以为不同考试创建独立题库配置，并从主页、题库页和导入页切换当前配置。
- 同一配置允许存在同一年份的多套试卷；导入前必须选择目标配置。
- 题库页长按试卷进入多选模式，可批量移动到其他配置或移入回收站。
- 删除试卷、非空题库配置和未完成导入草稿后会进入统一回收站，保留 7 天；期间可以恢复或立即彻底删除。
- 错题本跟随当前题库配置筛选；单词本跨题库共享，并优先展示最近加入的词。

### 7. Word / PDF 题库导入

“导入题库”页面支持 `.docx`、`.doc` 和文本型 `.pdf` 试卷：

- 入口位于「设置 → Library & data（题库与数据）→ Import / 导入题库」；桌面侧栏与移动端「更多」面板不再单列 Import，访问 `/imports` 时侧栏高亮「设置」，页头提供「← 设置」返回链接（进入子栏目后则显示「← 导入题库」）。

1. 选择目标题库配置、试卷文件、一个或多个答案附件，以及可选听力音频（MP3/M4A/WAV/OGG）。
2. 本地解析后生成草稿；默认可调用所选模型全量核对题目定位、答案对应和题号映射。
3. 在逐字段可视化校对器中编辑试卷信息、篇章、题干、选项、答案来源和 Part B 候选项。
4. 校验通过后发布到正式题库，再选择是否立即对本次试卷执行智能标注；听力题不会发送给标注模型。

模型辅助失败时保留本地草稿，并允许人工审查或切换其他模型重试。模型只修改草稿，正式题库仍必须由用户批准入库；旧式 `.doc` 转换依赖本机 Microsoft Word COM，建议优先使用 `.docx`。

如果文档不含答案，可以上传 DOC/DOCX/PDF 答案附件；仍未识别到答案时可以先保存题目并逐题人工录入。扫描版或水印严重且缺少可靠文字层的 PDF 会明确提示先 OCR 或人工处理。

当前公开导入器一次只导入一套题目。点击开始导入前会弹窗提醒；同一文档包含多套真题时只生成第 1 套草稿，其余套次忽略，避免未知文档的跨套错位。

需要处理大量文档时，可以使用可恢复批量工具：

```powershell
.\.venv\Scripts\python.exe .\tools\batch_import.py --help
```

批量工具支持文件发现、答案/音频匹配、模型全量校对、失败重试、断点续跑和内容哈希去重。请先在少量样本上确认解析质量。

### 8. ESQ 1.1 题库分享格式

`.esq` 是“ZIP + UTF-8 JSON”的可分享题库包，目标是让题库可以脱离本机 SQLite ID，在不同用户之间稳定交换。

格式特性：

- 一个包可包含多个年份。
- ESQ 1.1 增加考试类型、月份、套次和听力轨道元数据，同时保持对 ESQ 1.0 的向后兼容。
- 使用稳定的 `packageId`、`paperKey`、`unitKey`、`questionKey`。
- 标准答案默认随包提供。
- 可选携带 AI 标签。
- 支持段落、引用、表格、图片、音频、分隔线。
- 完形空位使用 `{{blank:n}}` 结构化标记。
- 导入前预览，冲突时由用户选择“保留本地”或“使用导入版本替换”。
- 替换时尽量保留内部 `question_id`、练习记录和错题统计。
- 只有内容哈希匹配的 AI 标签才会导入，人工编辑或锁定标签不会被覆盖。

分享包不会包含以下个人数据：

- 做题记录与计时记录
- 错题本
- 单词本
- AI 聊天记录
- API 配置和 API Key

格式文档、JSON Schema、示例包和校验器：

- [题库格式说明](docs/question-bank-format.md)
- [ESQ 1.0 JSON Schema](docs/schemas/esq-1.0.schema.json)
- [示例题库包](examples/demo-bank.esq)
- [命令行校验器](tools/validate_question_bank.py)

验证自定义题库包：

```powershell
.\.venv\Scripts\python.exe .\tools\validate_question_bank.py .\你的题库.esq
```

## 快速开始

仓库现已内置两套可直接练习的起始题库：**考研英语一（2002、2010-2026，
内容版本 1.1.0）**与**考研英语二（2010-2025，内容版本 1.1.2，含已锁定
智能标注）**。首次启动时程序会自动校验并安装这两套 ESQ
题库，用户无需再手动导入；之后启动会按题库包 ID 与内容版本自动跳过，
不会重复创建试卷或覆盖个人练习数据。可在主页或题库页面随时切换题库配置，
也可以继续导入其他 ESQ、Word 或 PDF 题库。

内置题库是独立的内容包，不适用本仓库代码的 GPL-3.0-only 许可。题目来源、
使用说明与内容许可边界以各 ESQ 包内的 `manifest.json` 和声明文件为准。

### 已验证环境

- Windows 10/11
- Python 3.12.13
- Node.js 24.x
- pnpm 11.x

其他版本可能可用，但目前没有作为公开兼容矩阵验证。

### 从源码运行

在项目根目录打开 PowerShell：

```powershell
py -3.12 -m venv .venv
.\.venv\Scripts\python.exe -m pip install -r requirements.txt

cd frontend
corepack pnpm install --frozen-lockfile
corepack pnpm run build
cd ..

.\.venv\Scripts\python.exe run_app.py
```

程序会监听 `http://127.0.0.1:8765`，并尝试自动打开浏览器。也可以手动访问该地址。

也可以使用项目提供的 PowerShell 脚本完成同样的流程：

```powershell
.\setup.ps1
.\start.ps1
```

开发模式需要两个终端：

```powershell
# 终端一：后端
.\.venv\Scripts\python.exe -m uvicorn backend.app.main:app --host 127.0.0.1 --port 8765 --reload
```

```powershell
# 终端二：前端
cd frontend
corepack pnpm run dev
```

开发页面为 `http://127.0.0.1:5173`，`/api` 请求会代理到本地后端。后端 OpenAPI 文档位于 `http://127.0.0.1:8765/docs`。

## 常用使用流程

1. 启动程序，在主页查看今日词汇和学习概览。
2. 选择“按年份”完成整卷，或从主页随机抽取一整篇文章。
3. 开始前决定是否打乱选项、是否启用计时。
4. 阅读文章后完成全部题目；需要休息时点击“休息一下”。
5. 单篇或整卷提交，查看得分、正确数和错题数。
6. 在错题本按年份/篇目重做或分析。
7. 阅读复习建议，回到同一篇文章再次训练。
8. 遇到生词时右键加入单词本，稍后在单词本查看普通释义和语境释义。

## 数据、隐私与备份

默认数据目录：

```text
backend/data/
├── question_bank.db       # SQLite 题库、练习、错题、单词本、模型配置
├── uploads/                # Word/PDF 导入文件
└── question_banks/         # ESQ 包及其媒体资源
```

- 服务默认只监听 `127.0.0.1`，不提供账户系统。
- 基础刷题、判分和本地复习不需要联网。
- 项目当前未设计 analytics、telemetry 或 Sentry 等遥测功能。
- 启用 AI 后，主动提交给模型的文本会离开本机；模型服务商的留存、计费和隐私政策由用户自行承担。
- 备份前关闭程序，然后复制整个 `backend/data` 目录；也可以在应用内打开「设置 → 备份与恢复」：下载完整备份（含 DPAPI 加密的 API Key 文件）、下载不含密钥备份，或从备份文件恢复。应用每天最多自动创建一份本地快照，并保留手动快照、恢复前快照与试卷更新前快照；恢复前会先自动保存当前数据安全快照，并在恢复后重置局域网配对。
- 不要把数据库、上传题库、API Key 或个人练习记录提交到 GitHub；这些路径已加入 `.gitignore`。

### 局域网学习记录同步

- 主应用继续只监听 `127.0.0.1:8765`；局域网同步默认关闭，启用后由独立的 `8766` 主机只公开 handshake、pull 和 push。管理接口、前端静态资源和 OpenAPI 文档不会暴露到局域网端口。
- 用户生成的当前口令是配对凭据，`device_id` 只用于设备清单和撤销，不是认证秘密。每次握手都校验当前口令；轮换口令会作废旧令牌，撤销后可用当前口令重新配对。
- 同步按设备选择的题库配置隔离，使用增量游标、删除墓碑和事务合并；全局词汇与模型配置按协议共享。地址、口令、设备令牌和学习数据不会写入仓库或 ESQ 包。
- Android/Windows 公测候选已使用临时 SQLite、随机回环端口和本项目真实 HTTP 表面完成自动化联调，覆盖双端新增、冲突、删除、断网恢复、配置隔离、增量游标、失败批次回滚、口令轮换、旧凭据拒绝、撤销与重新配对。

## 技术栈与架构

- 前端：Vue 3、TypeScript、Vite、Vue Router、Lucide Vue、Auto Animate。
- 后端：Python、FastAPI、Uvicorn、SQLite。
- 文档解析：`python-docx`、`lxml`、`pypdf`。
- 安全存储：`cryptography` 提供 Windows DPAPI 加密。

```mermaid
flowchart LR
    A["Vue 3 + Vite 前端"] -->|"HTTP /api"| B["FastAPI 本地服务"]
    B --> C["SQLite 本地数据库"]
    B --> D["Word / PDF 解析"]
    B --> E["ESQ 导入导出"]
    B -.可选.-> F["用户配置的 AI API"]
```

目录概览：

```text
backend/
  app/
    routers/       # 练习、错题、词汇、AI、导入和题库接口
    services/      # 解析、判分、翻译、标注和 ESQ 逻辑
    data/          # 本地运行数据（已忽略）
frontend/
  src/
    views/         # 主页、练习、错题本、单词本、设置等页面
docs/              # 题库格式与 Schema
examples/          # 可分享题库示例
tools/             # 题库校验与可恢复批量导入工具
tests/             # 后端与格式测试
```

## 测试与质量检查

本地可运行：

```powershell
.\.venv\Scripts\python.exe -m unittest discover -s tests -v
```

```powershell
cd frontend
corepack pnpm run build
```

当前最近一次完整后端测试为 162 项通过、1 项私人全题库测试按环境跳过；局域网与启动定向测试、Python 编译和前端生产构建通过。完整真题库集成测试通过 `ENGLISH_PRACTICE_CORPUS` 环境变量显式启用，在没有私人题库的公开环境中会自动跳过。GitHub CI 仍在准备中。

## 当前状态与路线图

已完成的核心链路：

- Windows 本地刷题与判分
- 完整篇目随机练习
- 错题本、重做和结构化错题分析
- 退出练习后批量翻译、支持词义辨析的单词本
- 多 API 配置与模型目录同步
- 多题库配置、统一回收站与批量试卷管理
- Word/PDF 可视化草稿校对、模型辅助导入与批量导入工具
- 英语二、四六级客观题模板和 ESQ 1.1 分享格式
- GPL-3.0-only 代码许可证与作者信息

后续仍建议完成：

- 加入 GitHub Actions CI，并持续执行密钥和隐私文件扫描。
- 增加 `CONTRIBUTING.md`、`SECURITY.md`、Issue/PR 模板。
- 补充更多考试模板与公开题库目录。

## 贡献题库与代码

欢迎提交代码、解析器修复、界面改进和合法可分享的 ESQ 题库包。提交题库时请同时说明：

- 来源与整理方式
- 题库包许可证
- 是否包含标准答案、媒体或 AI 标签
- 是否允许再分发

代码贡献遵循 GPL-3.0-only。题库内容不自动继承代码许可证，必须以 ESQ `manifest.json` 的 `license` 和 `source` 声明为准。

<a id="sponsor"></a>
<h2><img src="docs/assets/fastai-icon.png" alt="FastAI 图标" height="40" valign="middle"> FastAI 模型赞助商</h2>

如果你正在寻找稳定、实惠的 AI 模型中转服务，可以看看 [FastAI](https://www.fastaitoken.com/register?aff=BF9KNKFHX725&promo=WSSFK&utm=english-multiple-choice-practice-machine)。它支持 DeepSeek、GLM、Kimi、GPT、Claude 等模型，也提供图片与视频生成能力；国模分组采用大厂自部署模型，注册即送 3 美元体验金。

通过上方链接注册或充值，作者会获得返利，用于继续维护本项目。

<a href="https://www.fastaitoken.com/register?aff=BF9KNKFHX725&amp;promo=WSSFK&amp;utm=english-multiple-choice-practice-machine"><img src="docs/assets/fastai-register.svg" alt="FastAI 点击注册" height="18"></a> · [中转站新手帮助文档](https://github.com/wssfk12138/fastaitoken-beginner-guide)

<a id="support"></a>
<h2>赞助本项目<br><sub><sup>如果它帮你省下了一点整理题库的时间，欢迎请作者喝杯咖啡。</sup></sub></h2>

<p align="center">
  <img src="docs/assets/wechat-sponsor.png" alt="微信赞赏码" width="360">
</p>

## 作者与许可证

作者与维护者：**往事随风k**

程序代码以 [GNU General Public License v3.0 only](LICENSE) 发布。版权与第三方依赖说明见 [AUTHORS.md](AUTHORS.md) 和 [NOTICE.md](NOTICE.md)。

题库、题目文本、答案、AI 标签以及 ESQ 包可以有独立的来源和授权条件。使用或分享题库前，请确认自己拥有相应权利。
