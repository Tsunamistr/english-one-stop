# 英语一站式版权与许可说明

Copyright (C) 2026 往事随风k（原项目作者）

本仓库（Tsunamistr/english-one-stop）是基于原项目的独立衍生版本，衍生修改由 Tsunamistr 维护，同样以 GPL-3.0-only 发布；原项目版权仍归原作者所有。本仓库不是原作者的官方发布。

英语刷题机程序代码以 GNU General Public License v3.0 only
（SPDX 标识：`GPL-3.0-only`）发布，完整条款见根目录 `LICENSE`。

题库、题目文本、答案、AI 标签及 ESQ 题库包可以拥有独立的来源和许可条件。
分发或贡献题库时，应以对应 ESQ 包 `manifest.json` 中的 `license` 和 `source`
声明为准。程序代码许可证不会自动授予第三方题目内容的传播权。

仓库随附的考研英语一、考研英语二起始题库属于独立 ESQ 内容包。其来源为
考生回忆与整理校对内容，并非官方试题发布；具体使用声明以包内
`manifest.json`、`README.md` 和 `LICENSE.txt`（如有）为准。

项目使用的第三方 Python 和 JavaScript 依赖继续适用各自许可证（包括用于解析 RSS/Atom 的 feedparser，BSD-2-Clause）。

## 离线词典与复习调度

- 离线词典数据来自 **ECDICT**（https://github.com/skywind3000/ECDICT ，MIT License），
  由 `tools/build_ecdict_dict.py` 从 `ecdict.csv` 抽取考试词库与常用词子集，
  以 `backend/app/assets/ecdict-subset.sqlite.gz` 随程序分发；完整许可见
  `backend/app/assets/ECDICT-LICENSE.txt`。词典中中文释义与例句的准确性以 ECDICT 原项目为准。
- 间隔重复调度使用 **py-fsrs**（https://github.com/open-spaced-repetition/py-fsrs ，MIT License），
  算法为 FSRS-6。
- 词典与界面排版字体 Newsreader（Production Type，SIL OFL 1.1）、Public Sans（USWDS，SIL OFL 1.1，许可文本见 `frontend/public/fonts/PublicSans-OFL.txt`）见 `frontend/public/fonts/`。
