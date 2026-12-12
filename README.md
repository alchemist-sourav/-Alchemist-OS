# Alchemist OS

**Alchemist OS is an experimental, local-first AI desktop assistant prototype.** It combines a Python backend, a Next.js control interface, an LLM-based planner, a tool registry, voice and vision modules, desktop/browser automation, and SQLite-backed memory.

It is an early-stage engineering project—not a production-ready operating system. Several components exist in the repository but are not yet connected into a reliable end-to-end workflow. Read the current audit before relying on feature claims.

## Current implementation at a glance

| Area | Current repository state |
|---|---|
| Backend | FastAPI application with WebSocket endpoint, planner/executor and modular tools |
| Frontend | Next.js App Router, React, TypeScript and a Three.js HUD |
| LLM | Groq provider integration |
| Voice | Wake-word, speech-recognition and text-to-speech modules |
| Vision | Screenshot capture and Groq-based screen analysis |
| Automation | Playwright browser module and Windows-oriented desktop tools |
| Memory | SQLite tables for conversations, preferences, tasks, semantic memories and agent telemetry |
| Tests | Unit, performance, stability and stress test folders; CI is currently failing and needs repair |

The existence of a module does **not** mean the corresponding feature has passed end-to-end verification. See [the functionality audit](docs/06_FUNCTIONALITY_GAP_ANALYSIS.md).

## Documentation

Start with the current technical reconstruction:

1. [Repository map](docs/01_REPOSITORY_MAP.md)
2. [System architecture](docs/02_SYSTEM_ARCHITECTURE.md)
3. [Codebase walkthrough](docs/03_CODEBASE_WALKTHROUGH.md)
4. [Voice and AI pipeline](docs/04_VOICE_AND_AI_PIPELINE.md)
5. [Database audit](docs/05_DATABASE_AUDIT.md)
6. [Functionality gap analysis](docs/06_FUNCTIONALITY_GAP_ANALYSIS.md)
7. [Setup guide](docs/07_SETUP_GUIDE.md)
8. [Restart roadmap](docs/08_ROADMAP.md)
9. [Developer learning guide](docs/09_LEARNING_GUIDE.md)
10. [Executive report](docs/10_EXECUTIVE_REPORT.md)
11. [Developer briefing](docs/11_DEVELOPER_BRIEFING.md)

See [docs/README.md](docs/README.md) for the complete documentation catalogue, including retained historical RC1 reports.

## Local development

The repository's documented local setup targets Windows 10/11. Desktop-control and audio dependencies may not work on other operating systems without additional changes.

### Prerequisites

- Python 3.10 or newer (use the version supported by the pinned dependencies on your platform).
- Node.js **20.9 or newer** for the installed Next.js 16 application.
- npm.
- A Groq API key.
- Microphone/audio hardware for voice features.
- Windows is the primary target for desktop automation.

### Configure the backend

From the repository root, create a local environment file:

```powershell
Copy-Item .env.example .env
```

Edit `.env` and set your own `GROQ_API_KEY` and a strong, random `API_KEY`. Never commit `.env`, development credentials or production credentials.

Create and activate a virtual environment, then install the repository's root dependency set:

```powershell
py -m venv .venv
.\.venv\Scripts\Activate.ps1
python -m pip install --upgrade pip
pip install -r requirements.txt
```

The smaller `backend/requirements.txt` is not currently a complete dependency set for the backend or test suite. Do not use it as the sole local installation file.

### Start the backend

From the repository root:

```powershell
python -m backend.main
```

The API is expected to listen on `http://127.0.0.1:8000`; verify the startup output rather than assuming startup succeeded.

### Start the frontend

In a second terminal:

```powershell
cd frontend
npm ci
npm run dev
```

Open [http://localhost:3000](http://localhost:3000). The frontend currently expects the backend WebSocket at `ws://localhost:8000/ws`.

### Tests and current CI status

From the repository root:

```powershell
pytest tests/
```

The GitHub Actions main-branch workflow is currently failing during pytest collection because it installs only the incomplete `backend/requirements.txt`. The CI log reports missing modules including `dotenv`, `pyautogui`, `pyperclip`, `groq` and `speech_recognition`. Lint checks also report pre-existing formatting debt. A CI repair is required before treating the suite as green.

## Safety and privacy

Alchemist OS includes tools that can interact with the local desktop, files, browser and clipboard. Run it only on a development machine with test data until permissions, confirmation gates and tool restrictions have been fully reviewed.

- Keep API keys in an untracked local `.env` file or a secret manager.
- Rotate any credential that was ever committed to this public repository.
- Review destructive file and desktop actions before enabling them.
- Do not point automation at accounts or data you cannot afford to modify.
- Back up the SQLite database before testing migrations or cleanup.

## Project status

The project is in the **technical recovery and stabilization stage**. The immediate priorities are secret hygiene, dependency/CI repair, reproducible local startup, and wiring one safe end-to-end interaction before expanding features.

Historical RC1 reports are retained under `docs/reports/` as project history. They are not proof that the current `main` branch passes those historical tests.

## License

See [LICENSE](LICENSE).
