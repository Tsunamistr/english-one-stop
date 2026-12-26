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

## 构建

在 `frontend` 目录执行：

```powershell
pnpm run build
```

该命令先运行 `vue-tsc --noEmit -p tsconfig.app.json`，再由 Vite 生成 `frontend/dist`。类型检查与生产构建均已通过；仅有上游已有的 diagnostics 动态/静态导入与分块体积警告。`frontend/dist` 被 `.gitignore` 忽略，安装时需使用最新构建产物，而不是仅切换源码。

第三轮打磨后再次通过 `pnpm run build`。最新实机检查（8 个路由多宽度无横向溢出、明暗主题、手机「更多」面板、mock 首页有数据/加载骨架、错题空态、窄屏模型卡片、零 console error/page error）见 `../english-practice-machine-design/final-round4/verification.json`；未运行需要随包 Chromium 的 `frontend/tests/desktop-ui.mjs`。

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
