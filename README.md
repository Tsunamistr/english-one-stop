<div align="center">

# 英语一站式 · English One-Stop

**本地优先的 Windows 英语学习桌面应用**

题库 · 阅读 · 写作 · 词汇 · AI Tutor

[English](README.en.md) · [配置手册](docs/user-guide.md) · [文档索引](PROJECT_INDEX.md) · [开发记录](QUIET_DESK.md) · [GPL-3.0-only](LICENSE)

</div>

---

## 这是什么

英语一站式是运行在本机的 Windows 桌面应用（Python FastAPI + Vue 3 + SQLite），面向考研英语、四六级等学习场景。它把刷题、错题复习、词汇记忆、外刊阅读、主观题批改和 AI 口语对话放在同一个本地工作台里：基础刷题与判分完全离线，只有你主动使用 AI 功能时，相关内容才会发送到你配置的模型服务。

当前版本：**1.0.2**（Windows 桌面版，不含 Android 客户端）

![英语一站式主页](docs/images/homepage-public.png)

界面支持 **中文 / English** 双语切换与深色 / 浅色主题。下面是深色英文界面预览：

![英语一站式英文界面](docs/images/homepage-en-public.png)

点击右上角日期可展开全年 12 个月的打卡日历：

![英语一站式全年打卡日历](docs/images/homepage-calendar-public.png)

## 功能

### 首页与学习计划
- 每日登录统计（当前连续天数、按月对齐的打卡日历；点击日期查看全年 12 个月缩略图）
- 学习待办、按题型快速开始（完形填空 / 阅读理解 / Part B / 听力 / 选词填空 / 长篇匹配 / 主观题）
- 当前题库切换、题库概览、单词本与外刊阅读入口
- AI Tutor 入口（场景练习 / 自由闲聊）

### 题库与练习
- 多题库配置，同一配置支持同年多套试卷；回收站保留 7 天
- 按年份整卷练习或随机抽完整篇目；选项打乱；整篇 / 整卷提交
- 倒计时与自动暂停、答题恢复快照、听力播放器
- 翻译 / 写作等主观题：参考译文 / 范文、评分标准、AI 批改与复盘对话
- 错题本：年份 / 篇目筛选、重做、错误类型统计、AI 错题分析与历史报告
- 内置两套起始题库包（首次启动自动安装）：
  - 考研英语一（2002、2010–2026，内容版本 1.2.0）
  - 考研英语二（2010–2025，内容版本 1.1.2，含已锁定 AI 标签）

### 导入与导出
- **整卷包**：AI 识图识别试卷 PDF / 页面图片（PNG / JPG / WEBP，最多 30 页 / 80 MB，可附 PDF / DOC / DOCX / TXT 答案文件），逐页识别后生成统一整卷包；也支持直接导入结构化 JSON / zip 整卷包
- 导入前校验、预览与差异对比；可新建试卷或明确更新已有试卷（保留匹配题目 ID 与练习记录）；更新前自动保存安全快照
- **题库包（`.zip`）**：`manifest.json` + `bank.json` + 可选 `assets/`；支持导出、再导入、冲突选择（保留本地 / 替换）与可选 AI 标签
- 导入页只保留两种独立入口：整卷包与题库包

![英语一站式导入题库](docs/images/import-public.png)

### 单词本与每日学习
- 练习 / 阅读中划词或右键加入单词本，离开练习时批量加入翻译队列
- 批量翻译与词汇补全：常见释义、语境释义、词形变化、近义 / 反义 / 形近词、记忆提示、例句
- 离线词典（ECDICT 子集）查词；单词发音（缓存优先 + 在线 / 离线回退）
- FSRS-6 间隔重复、每日学习视图（双栏阅读流、拖动切词、续读定位）、学习待办

### 外刊阅读
- RSS / Atom 订阅、OPML 导入；内置 The Conversation 六个频道与 MIT Technology Review AI 等全文源
- 文章阅读、收藏、未读管理、划词查词 / 加入单词本、考点词重合度排序
- 文章与缓存保存在本地，不进入题库包导出

### AI Tutor 口语对话
- 场景练习：预置角色 / 主题、自定义角色与主题编辑（音色、语速、语气、开场白、边界、关键句型等）
- 自由闲聊：只选角色，不设主题；场景 12 个语气标签 / 自由对话完整 36 个 Seed TTS 3.0 标签
- 语音：火山引擎豆包 Seed TTS 3.0 + 流式语音识别 2.0；可在应用内配置并加密保存 API Key，或使用环境变量
- 房间内支持盲听模式（进入前选择）、按住 / 空格说话、打断、重播上句、提示、场景简报、结束复盘
- 对话记录与复盘保存在本机

![AI Tutor 口语对话练习](docs/images/assistant-public.png)

### 模型与 AI
- 支持多份 API 配置、模型目录同步、连接测试、默认模型、启用 / 停用与可见模型控制
- 内置协议适配：OpenAI Chat、OpenAI Responses、Anthropic、Google、Kiro、Command Code；兼容 Ollama / LM Studio 等本地服务
- API Key 使用 Windows DPAPI 加密保存到本机
- 只有主动调用 AI 功能时，相应文本 / 图片 / 音频内容才发送到所选服务

### 数据与安全
- 数据默认保存在 `backend/data/`：SQLite 数据库、上传 / 识别暂存、题库资源、备份快照
- 自动快照（每天最多一份）与手动、恢复前、试卷更新前快照；可导出含密钥或不含密钥的备份，也可从备份恢复
- 本地诊断日志自动脱敏；无遥测 / 统计上报
- GPL-3.0-only 开源许可；原项目版权归原作者（见[许可与致谢](#许可与致谢)）

## 快速开始

### 环境要求
- Windows 10 / 11
- Python 3.12
- Node.js 24.x + Corepack（pnpm 11.x）

### 安装与启动（PowerShell）

```powershell
# 1. 创建虚拟环境、安装 Python / 前端依赖并构建前端，同时创建桌面快捷方式
.\setup.ps1

# 2. 启动应用（默认 http://127.0.0.1:8775）
.\start.ps1
```

装好环境后，日常也可以直接双击项目根目录的 **`启动英语一站式.bat`** 启动：它会在后台启动服务并自动打开浏览器；服务已在运行时则直接打开页面。

开发模式：

```powershell
.\start-dev.ps1    # 后端 127.0.0.1:8765 + Vite 5173
.\open-dev.ps1     # 打开本地开发页面
```

### 手动运行

```powershell
py -3.12 -m venv .venv
.\.venv\Scripts\python.exe -m pip install -r requirements.txt

cd frontend
corepack pnpm install --frozen-lockfile
corepack pnpm run build
cd ..

.\.venv\Scripts\python.exe run_app.py
```

## 测试

```powershell
.\.venv\Scripts\python.exe -m unittest discover -s tests
cd frontend; pnpm build
```

## 文档

- [配置与使用手册](docs/user-guide.md)（模型、语音、导入、备份与常见问题）
- [项目索引](PROJECT_INDEX.md)
- [题库包格式（.zip）](docs/question-bank-package.md)
- [整卷包格式](docs/paper-package-format.md)
- [整卷识图提示词](docs/paper-package-vision-prompt.md)
- [桌面自适应界面](docs/desktop-responsive-ui.md)
- [Windows 发布流程](docs/release-windows.md)
- [开发记录](QUIET_DESK.md)

## 目录结构

```text
backend/app/        FastAPI 服务、路由与业务服务
frontend/           Vue 3 + TypeScript 前端与构建产物
tests/              后端测试
frontend/tests/     前端与界面冒烟测试
docs/               格式说明与发布文档
examples/           示例题库包与整卷包
packaging/          Windows 打包脚本
scripts/            构建辅助脚本
tools/              题库包校验等工具
```

## 许可与致谢

- 程序代码以 **GPL-3.0-only** 发布，详见 [LICENSE](LICENSE)。
- 本项目衍生自 **往事随风k** 的开源项目 [wssfk12138/english-multiple-choice-practice-machine](https://github.com/wssfk12138/english-multiple-choice-practice-machine)（GPL-3.0-only），原项目版权归原作者所有；本仓库由 [Tsunamistr](https://github.com/Tsunamistr) 独立维护，不代表原作者的官方发布。
- 第三方组件与内置题库内容许可边界见 [NOTICE.md](NOTICE.md)、[AUTHORS.md](AUTHORS.md) 与各题库包 `manifest.json`。
- 配置手册：[docs/user-guide.md](docs/user-guide.md)
- 反馈与问题：<https://github.com/Tsunamistr/english-one-stop/issues>（提交前请看手册第 8 节，附上脱敏诊断更便于排查）
