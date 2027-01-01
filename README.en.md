<div align="center">

# English One-Stop

**A local-first Windows desktop workspace for learning English**

Question banks · Reading · Writing · Vocabulary · AI Tutor

[简体中文](README.md) · [User guide](docs/user-guide.en.md) · [Documentation index](PROJECT_INDEX.md) · [Development log](QUIET_DESK.md) · [GPL-3.0-only](LICENSE)

</div>

---

## What it is

English One-Stop is a local Windows desktop application (Python FastAPI + Vue 3 + SQLite) for sustained English study, including postgraduate English and CET-4/6 exam preparation. It brings practice, wrong-answer review, vocabulary study, RSS reading, subjective-question grading, and AI voice conversation into one local workspace. Basic practice and grading work offline; content is sent to a model service only when you explicitly use an AI feature.

Current version: **1.0.2** (Windows desktop; no Android client)

![English One-Stop home](docs/images/homepage-en-public.png)

Click the date leaf in the top-right corner to open the full-year check-in calendar:

![English One-Stop yearly check-in calendar](docs/images/homepage-calendar-en-public.png)

## Features

### Home and study planning
- Daily check-in statistics: current streak and a month-aligned check-in calendar; click the date to view all 12 monthly thumbnails for the year
- Study todos and quick practice by question type (cloze, reading, Part B, listening, word bank, paragraph matching, subjective)
- Active question-bank switcher, library overview, vocabulary and reading entries
- AI Tutor entry points (scene practice and free talk)

### Question banks and practice
- Multiple question-bank profiles, including several papers for the same year; a 7-day recycle bin
- Whole-paper practice by year or random complete-unit practice; option shuffling; unit and whole-paper submission
- Timers with automatic pause, answer-resume snapshots, and a listening player
- Subjective translation and writing questions with reference answers, rubrics, AI grading, and review conversations
- Wrong-answer book with filters, redo, error-category statistics, AI analysis, and report history
- Two bundled starter banks installed automatically on first launch:
  - Postgraduate English I (2002, 2010–2026, content version 1.2.0)
  - Postgraduate English II (2010–2025, content version 1.1.2, with locked AI labels)

### Import and export
- **Paper pack**: AI vision recognition for exam PDFs or page images (PNG / JPG / WEBP, up to 30 pages / 80 MB, with optional PDF / DOC / DOCX / TXT answer files), assembled into a unified paper pack; structured JSON / zip paper packs can also be imported directly
- Validation, preview, and diff review before import; create a new paper or explicitly update an existing paper while preserving matched question IDs and practice history; a safety snapshot is saved before updates
- **Bank package (`.zip`)**: `manifest.json` + `bank.json` + optional `assets/`; export, re-import, conflict resolution (keep local / replace), and optional AI labels
- The Import page keeps two independent entries: paper packs and bank packages

![English One-Stop import page](docs/images/import-en-public.png)

### Vocabulary and daily study
- Select or right-click words during practice and reading to add them to the vocabulary book; queued for translation when leaving practice
- Batch translation and enrichment: common meaning, contextual meaning, morphology, synonyms / antonyms / similar forms, memory hints, and examples
- Offline dictionary lookup (ECDICT subset); word pronunciation with cached-first and online / offline fallback
- FSRS-6 spaced repetition, daily study view (two-column reading flow, swipe-to-switch with rebound, resume position), and study todos

### Reading
- RSS / Atom feeds and OPML import; built-in full-text sources including six The Conversation channels and MIT Technology Review AI
- Article reading, bookmarks, unread management, lookup / add to vocabulary, and exam-word overlap ranking
- Saved articles and caches stay local and are excluded from bank package exports

### AI Tutor speaking practice
- Scene practice: preset roles and topics, plus custom role / topic editing (voice, speed, tone, opening line, boundaries, key phrases, and more)
- Free talk: choose only a character with no fixed topic; 12 voice tags in scene practice and the full 36 Seed TTS 3.0 tags in free talk
- Speech: Volcengine Doubao Seed TTS 3.0 + Streaming ASR 2.0; configure the API key in the app with encrypted local storage, or use an environment variable
- Room controls: audio-only mode (chosen before entering), hold-to-talk or hold Space, interrupt, replay last line, hint, scene brief, and end-of-session review
- Transcripts and reviews stay on this device

![AI Tutor speaking practice](docs/images/assistant-en-public.png)

### Models and AI
- Multiple API profiles, model catalog synchronization, connection tests, default model, enable / disable, and visible-model controls
- Built-in protocol adapters: OpenAI Chat, OpenAI Responses, Anthropic, Google, Kiro, and Command Code; compatible with local services such as Ollama and LM Studio
- API keys are encrypted locally with Windows DPAPI
- Text, images, or audio are sent to the selected service only when you explicitly invoke an AI feature

### Data and privacy
- Data lives in `backend/data/` by default: SQLite database, upload / recognition staging, bank assets, and backup snapshots
- Automatic snapshots (at most one per day) plus manual, pre-restore, and pre-import snapshots; export backups with or without keys and restore from a backup
- Local diagnostic logs are redacted; no telemetry or analytics reporting
- GPL-3.0-only open-source license; copyright in the upstream project remains with its original author (see [License and credits](#license-and-credits))

## Quick start

### Requirements
- Windows 10 / 11
- Python 3.12
- Node.js 24.x with Corepack (pnpm 11.x)

### Install and run (PowerShell)

```powershell
# 1. Create the virtual environment, install Python / frontend dependencies, build the frontend, and add a desktop shortcut
.\setup.ps1

# 2. Start the app (default http://127.0.0.1:8775)
.\start.ps1
```

After setup, you can also double-click **`启动英语一站式.bat`** in the project root: it starts the server in the background and opens the browser, or simply opens the page if the app is already running.

Development mode:

```powershell
.\start-dev.ps1    # backend on 127.0.0.1:8765 + Vite on 5173
.\open-dev.ps1     # open the local development page
```

### Manual run

```powershell
py -3.12 -m venv .venv
.\.venv\Scripts\python.exe -m pip install -r requirements.txt

cd frontend
corepack pnpm install --frozen-lockfile
corepack pnpm run build
cd ..

.\.venv\Scripts\python.exe run_app.py
```

## Tests

```powershell
.\.venv\Scripts\python.exe -m unittest discover -s tests
cd frontend; pnpm build
```

## Documentation

- [Configuration & user guide](docs/user-guide.en.md) (models, speech, import, backups and troubleshooting)
- [Project index](PROJECT_INDEX.md)
- [Bank package format (.zip)](docs/question-bank-package.md)
- [Paper pack format](docs/paper-package-format.md)
- [Paper recognition prompts](docs/paper-package-vision-prompt.md)
- [Desktop responsive UI](docs/desktop-responsive-ui.md)
- [Windows release process](docs/release-windows.md)
- [Development log](QUIET_DESK.md)

## Repository layout

```text
backend/app/        FastAPI routes and services
frontend/           Vue 3 + TypeScript frontend and build output
tests/              Backend tests
frontend/tests/     Frontend and UI smoke tests
docs/               Format specifications and release docs
examples/           Example bank packages and paper packs
packaging/          Windows packaging scripts
scripts/            Build helper scripts
tools/              Bank package validation and related tools
```

## License and credits

- Program code is released under **GPL-3.0-only**; see [LICENSE](LICENSE).
- This project is a derivative of the open-source project by **往事随风k** at [wssfk12138/english-multiple-choice-practice-machine](https://github.com/wssfk12138/english-multiple-choice-practice-machine) (GPL-3.0-only). Copyright in the upstream project remains with its original author. This repository is independently maintained by [Tsunamistr](https://github.com/Tsunamistr) and is not an official release of the upstream author.
- Third-party components and bundled question-bank content licensing boundaries are described in [NOTICE.md](NOTICE.md), [AUTHORS.md](AUTHORS.md), and each package's `manifest.json`.
- Configuration guide: [docs/user-guide.en.md](docs/user-guide.en.md)
- Feedback and issues: <https://github.com/Tsunamistr/english-one-stop/issues> (see Section 8 of the guide and attach redacted diagnostics)
