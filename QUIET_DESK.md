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

## 构建

在 `frontend` 目录执行：

```powershell
pnpm run build
```

该命令先运行 `vue-tsc --noEmit -p tsconfig.app.json`，再由 Vite 生成 `frontend/dist`。类型检查与生产构建均已通过；仅有上游已有的 diagnostics 动态/静态导入与分块体积警告。`frontend/dist` 被 `.gitignore` 忽略，安装时需使用最新构建产物，而不是仅切换源码。

更详细的界面说明、明暗与窄屏截图、自动检查结果及最终数据边界，见仓库外的本地交付记录 `../english-practice-machine-design/README.md`。

## 本机安装与回退

- 当前采用**原地覆盖**：Quiet Desk 前端构建已替换官方 v1.0.2 安装内的 `_internal/frontend/dist`，仍由原安装的可执行文件启动，原数据目录 `%LOCALAPPDATA%\EnglishPracticeMachinePublic` 保持原样。不再保留并行的 Quiet Desk 程序副本、重复数据或第二套日常入口。
- 开始菜单的「英语刷题机」指向原安装的可执行文件。界面是 Quiet Desk，后端运行时仍是官方 v1.0.2；因为只换了随包前端，未重新打包官方可执行文件。
- 回退只需原始前端资源：`%LOCALAPPDATA%\EnglishPracticeMachineQuietDeskBackups\original-v1.0.2-before-quietdesk\original-frontend-dist` 保存了覆盖前官方前端的 20 个文件，并已逐文件与基线校验。要恢复官方界面，先停止英语刷题机运行时，再用该目录覆盖回安装内的 `_internal/frontend/dist`。
- 覆盖没有重写数据库。用户已说明没有实际使用、没有个人学习数据，因此不把应用库内已有的题库、预置条目或计数当作个人学习历史，也没有另外保留数据库或密钥副本；它们仍在原数据目录中保持原样，数据库副本与密钥不在 Git 中。
