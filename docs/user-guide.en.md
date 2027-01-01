# English One-Stop Configuration & User Guide

This guide is for Windows desktop users (current version **1.0.2**). The interface supports Chinese and English; labels below use the Chinese UI names, with English equivalents where helpful.

---

## 1. Installation and startup

### Download

- Releases: <https://github.com/Tsunamistr/english-one-stop/releases/latest>
- **One-click installer (recommended)**: `english-practice-machine-windows-1.0.2-setup.exe`
  - Double-click to install. Python and Node.js are not required on the target machine.
  - Installs per user, creates a Start Menu shortcut and an optional desktop shortcut.
- **Portable/source package (requires Python)**: `english-practice-machine-windows.zip`
  - Includes the source, prebuilt frontend, speech model and docs.
  - Requires Python 3.12. Unzip, run `setup.ps1`, then `start.ps1`.

> **SmartScreen / antivirus warning**: The installer is not commercially code-signed yet, so Windows may show an "Unknown publisher" warning. Confirm the file came from this repository's Releases page, then choose "More info → Run anyway". Never run files from unknown sources.

### Start the app

- The installed app opens <http://127.0.0.1:8775/> automatically. If not, open it manually in Chrome or Edge.
- On first launch the app validates and installs two bundled starter banks:
  - Postgraduate English I (2002, 2010–2026, content version 1.2.0)
  - Postgraduate English II (2010–2025, content version 1.1.2, with locked AI labels)
- Switch banks from "Current question bank" on the Home page or from Library.

### Data locations

| Mode | Data directory |
|---|---|
| Installed app | `%LOCALAPPDATA%\EnglishPracticeMachinePublic\` |
| Source / portable | `backend\data\` |

It contains the SQLite database, uploads/recognition staging, bank assets and automatic backups. Copy this directory when backing up or moving to another PC.

---

## 2. Models and API configuration

Basic practice, grading, vocabulary and reading work without a model. AI features require a configured model.

Open **Settings → Models & API**.

### Add an API profile

1. Click **Add API profile**.
2. Fill in:
   - **Profile name**: any name, e.g. `DeepSeek Official`.
   - **API protocol**: choose `OpenAI Chat` for most OpenAI-compatible services; choose the matching protocol for others.
   - **Default model**: you can enter a model name now and pick from synced models later. For DeepSeek official, `deepseek-flash` is an example placeholder (use the model actually available to your account).
   - **API Base URL**:
     - DeepSeek official: `https://api.deepseek.com`
     - OpenAI-compatible services: follow the provider's docs; often ends with `/v1`. The form previews the final request endpoint.
     - Local Ollama: `http://127.0.0.1:11434/v1` (use your actual port)
     - Local LM Studio: `http://127.0.0.1:1234/v1` (use your actual port)
   - **API Key**: paste the provider key (DeepSeek keys usually start with `sk-`; leave empty for local unauthenticated services). Keys are encrypted locally with Windows DPAPI and not shown in plaintext afterwards.
   - **Default reasoning effort**: optional, depending on the model/provider.
3. Save and expand the profile:
   - Click **Sync models** to fetch available models.
   - Select a **Default model**.
   - Toggle **Shown / Hidden** per model: only shown and available models appear in AI pickers.
   - Use the test button to verify connectivity.
4. Once a default model is configured, Home, AI Tutor, whole-paper recognition, wrong-answer analysis and vocabulary translation use the default profile. Some features allow choosing another model temporarily.

### Troubleshooting

| Symptom | Likely cause / fix |
|---|---|
| 401 / authentication failed | Wrong or expired API key, or key does not match the Base URL |
| 404 / endpoint not found | Base URL missing `/v1` or has extra path; check provider docs |
| Timeout | Network/proxy issue; for local models confirm Ollama / LM Studio is running |
| Model sync returns nothing | Some services do not support a model-list endpoint; enter a model name manually or check the key |
| Whole-paper vision recognition fails | Requires a **vision-capable model that accepts images**; text-only models cannot read pages |
| Saved key stops working after URL change | A saved key is bound to its original endpoint; re-enter the key after changing the URL |

Multiple profiles can coexist; use enabled/disabled, default model and visibility to control which models are used.

---

## 3. Voice configuration (AI Tutor)

Open **AI Tutor** from the sidebar. Without speech configuration the page shows "Voice not configured" and **Configure speech**.

Current speech provider: **Volcengine Doubao Speech** — Seed TTS 3.0 (`doubao-seed-tts-3.0`) + Streaming ASR 2.0 (`volc.seedasr.sauc.duration`).

### Steps

1. Open <https://console.volcengine.com/speech> and confirm the project (usually `default`) at top left.
2. Under "开通管理" enable or claim trial access for:
   - 豆包语音合成模型 3.0 (Doubao TTS 3.0)
   - 豆包流式语音识别模型 2.0 (Doubao Streaming ASR 2.0)
3. Under "API Key 管理" create and copy an API Key (UUID format; **not** an `ark-...` LLM key).
4. In AI Tutor click **Configure speech**, paste the key and click **Save & test**.
5. When verified, close the dialog and start talking. A chat model also needs to be configured under Models & API.

### Notes

- In-app keys are encrypted with Windows DPAPI and take priority over the `VOLC_SPEECH_API_KEY` environment variable (useful for source runs).
- **Scene practice**: pick a role and topic; uses 12 voice tags.
- **Free talk**: pick only a character with no fixed topic; uses all 36 Seed TTS 3.0 voice tags.
- **Audio-only mode** must be chosen before entering the room (Practice "Room display" or the Free talk settings card); it cannot be changed inside the room.
- Room controls: hold-to-talk or hold Space, interrupt, replay last line, hint, scene brief, and end-of-session review.
- Transcripts and reviews are stored locally; **audio recordings are not saved**.

---

## 4. Importing question banks

Open **Settings → Import**. There are two independent flows.

### 4.1 Paper packs

Two tabs:

- **AI recognition**
  - Upload exam PDFs (text or scanned) or page images (PNG / JPG / WEBP, up to 30 pages / 80 MB).
  - Optional answer files (PDF / DOC / DOCX / TXT).
  - Requires a configured vision-capable model.
  - Usually takes 1–5 minutes; progress is saved locally and can be resumed after refresh or restart.
  - Without answer files, answers and references are inferred by AI — review carefully before publishing.
  - After recognition, review the preview, click **Validate preview**, then confirm import.
- **Direct package import**
  - Import a structured JSON or zip paper pack (`manifest.json` + `images/`).
  - No model calls; parsed, validated and imported directly.
  - A downloadable example package is available from the dialog.
- On import:
  - Default creates a new paper; if the paper already exists you can explicitly choose to update it (matched question IDs and practice history are preserved; a safety snapshot is created first).
  - Subjective-only packs can attach to an existing paper.
  - Nothing is written to the official bank before confirmation.
- One paper per recognition/import.

### 4.2 Bank packages (`.zip`)

Used to export, back up and share question banks. A package contains `manifest.json` + `bank.json` + optional `assets/`.

- Upload a `.zip`, preview contents and year conflicts.
- Resolve each conflict with **Keep local** or **Replace with imported**.
- Publishing happens only after confirmation; import drafts appear in Import history.
- Export as a normal bank package or "Export with AI labels".
- Legacy `.esq` packages are no longer supported.

---

## 5. Daily usage quick reference

- **Home**: random practice by section (Cloze, Reading, Part B, Listening, Subjective), study todos, bank overview, Vocabulary / Reading / AI Tutor entries.
- **Check-in**: opening the app records the day. The top-right card shows current streak and the current month's calendar. **Click the date box** to open the 12-month thumbnail calendar for the year.
- **Library & practice**: whole-paper practice by year or random full units; option shuffling; timer with auto-pause; unit/paper submission.
- **Wrong answers**: filter by year/unit, redo, error-category statistics, AI wrong-answer analysis.
- **Subjective questions**: translation/writing with reference answers, rubrics, AI grading and review chat.
- **Vocabulary & daily study**: select/right-click words while practicing or reading; batch translation on leaving practice; offline dictionary lookup; FSRS-6 spaced repetition; daily study view.
- **Reading**: RSS/Atom feeds, OPML import, built-in sources, article reader and lookup.
- **Backup & restore**: Settings → Backup & restore; daily automatic snapshots plus manual, pre-restore and pre-import snapshots; export with or without keys and restore.
- **App updates**: Settings → Updates; releases come from this repository's Releases page and are checked by size and SHA-256 after download.
- **Trash**: deleted papers, non-empty bank profiles and unfinished import drafts remain for 7 days and can be restored or removed early.
- **Diagnostics**: Settings → Diagnostics stores redacted local events only and never uploads them automatically.

---

## 6. Data and privacy

- Banks, practice history, wrong answers, vocabulary, reading cache, chats and settings live in local SQLite/files.
- No account system, cloud sync, telemetry or analytics.
- Content is sent to the model service you configured only when you invoke an AI feature; that provider's privacy and billing policies apply.
- API keys are encrypted with Windows DPAPI; keep backups containing keys secure.
- AI Tutor stores transcripts and reviews only, not audio recordings.
- Bank package exports exclude practice history, wrong answers, vocabulary, chats, API profiles and keys.

---

## 7. FAQ

- **Page does not open / is blank**: confirm the app is running, open <http://127.0.0.1:8775/> manually, and check whether another program uses the port.
- **App does nothing after install**: check Task Manager for the process, restart from the Start Menu, and report the Windows version and symptoms if it still fails.
- **All AI features unavailable**: check that Models & API has an enabled profile with shown models and a passing connection test.
- **AI Tutor lets you pick a role but cannot start**: confirm speech shows "Voice ready" (speech key configured) and a chat model is configured.
- **401 / 404 / timeout errors**: see the table in Section 2.
- **Check for updates says latest**: the current version matches the published manifest; newer releases will show a download action.
- **Downloaded update does not install automatically**: the updater verifies size and SHA-256 first, then opens the downloaded package; follow the installer instructions.
- **Import fails**: check preview validation errors and messages; paper packs need valid `manifest.json`, section types, image paths and answers; bank packages must be valid `.zip` packages.
- **Recover deleted data**: open Trash within 7 days and restore.

---

## 8. Help and feedback

If this guide and in-app messages do not solve the problem, use the official channel:

- **GitHub Issues**: <https://github.com/Tsunamistr/english-one-stop/issues>
  - Click **New issue** and choose the bug report template.
- Before posting, collect local info in the app:
  - **Settings → Diagnostics**: click **Copy diagnostics** or **Export JSON** (redacted local events only).
  - **Settings → Help & feedback**: click **Copy report template**.
- Please include:
  1. Windows version and app version (diagnostics show the app version)
  2. The page and exact steps that triggered the issue
  3. Expected vs actual result
  4. Full error text or screenshots (mask API keys)
  5. Whether AI model / speech / import is involved and the provider/model name (never the key)
- **Never post API keys, full backups, question-bank/answer text or private study records publicly.**
- GitHub Issues is currently the official feedback channel. There is no official QQ/WeChat group yet; if one is created later it will be announced only in the README and this guide.
