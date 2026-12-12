# Phase 1 — Repository Map

**Repository:** Alchemist OS  
**Root:** `C:\Users\ssour\OneDrive\Desktop\-Alchemist-OS`  
**Git branch:** `main` (remotes: `origin/HEAD -> origin/main`, `origin/backup-before-rc1`)  
**Last commit:** `0c34386 chore: ignore generated audio files`  
**Release tag:** `v1.0.0-alpha` (file `VERSION` = `1.0.0`)

> **Rule observed:** No application source code was modified during this audit. All findings are read-only observations.

---

## 1. Complete Directory Tree

```
.Alchemist-OS/                          (project root)
├── .env.example                        # Environment variable placeholders (no real secrets)
├── .github/
│   ├── workflows/main.yml              # CI/CD: build + test + docker on push to main
│   └── workflows/pr.yml                # PR checks: lint (black/isort/flake8/mypy) + pytest
├── .gitignore                          # Ignores venv, .env, *.db, logs/, screenshots/, node_modules, .next
├── .pre-commit-config.yaml             # black, isort, flake8, trailing-whitespace, end-of-file-fixer, check-yaml
├── Alchemist.spec                      # PyInstaller spec to build backend/main.py -> Alchemist.exe (Windows paths)
├── backend/                            # Python agent core (FastAPI backend)
│   ├── __pycache__/                    (ignored)
│   ├── agents/
│   │   ├── __init__.py                 (missing - namespace package)
│   │   ├── base_agent.py               # BaseAgent + AgentMessage dataclass
│   │   ├── browser_agent.py            # Agent that executes browser tools via registry
│   │   ├── memory_agent.py             # Agent for save/retrieve semantic memory
│   │   ├── planner_agent.py            # Agent that plans tasks via LLM + memory context
│   │   ├── registry.py                 # AgentRegistry singleton (agent message bus)
│   │   ├── supervisor_agent.py         # Agent that executes steps with retry logic
│   │   ├── system_agent.py             # Agent that executes system/tools via registry
│   │   └── voice_agent.py              # Agent that speaks text via VoiceEngine
│   ├── core/
│   │   ├── config.py                   # Settings (loads .env, validates GROQ_API_KEY at import)
│   │   ├── logger.py                   # setup_logging() - rotating file + DB error handler
│   │   └── providers.py                # LLM/STT/TTS provider abstractions + ProviderManager factory
│   ├── database/
│   │   ├── database.py                 # MemoryManager singleton + SQLite schema + tool registrations
│   ├── executor/
│   │   ├── __init__.py                 (empty)
│   │   └── executor.py                 # AgentExecutor (step execution) + resume_agent_execution
│   ├── orchestration/
│   │   └── orchestrator.py             # TaskOrchestrator (routes to supervisor_agent)
│   ├── planner/
│   │   └── planner.py                  # TaskPlanner (Groq JSON planning + memory context)
│   ├── requirements.txt                # ONLY: prometheus-client, httpx, websockets (incomplete!)
│   ├── scripts/
│   │   ├── backup.py                   # SQLite backup with rotation (max 7)
│   │   ├── migrate.py                  # Lightweight schema migrations (schema_migrations table)
│   │   ├── restore.py                  # SQLite restore from backup
│   │   └── run_tests.py                # QA test runner (planner + wake word + performance)
│   ├── test_browser.py                 # Manual Playwright smoke test (imports browser_navigate which DOES NOT EXIST)
│   ├── tools/
│   │   ├── __init__.py                 (missing - namespace package)
│   │   ├── actions.py                  # Web/apps/clipboard/calendar/notes tools
│   │   ├── browser_agent.py            # Playwright BrowserSession singleton + SSRF protection
│   │   ├── computer.py                 # PyAutoGUI mouse/keyboard control
│   │   ├── desktop_agent.py            # Windows ctypes: windows, clipboard, processes, folders, monitors
│   │   ├── file_agent.py               # Path-validated file ops (list/search/move/delete/metadata/write)
│   │   ├── registry.py                 # ToolRegistry singleton (name -> callable), auto-imports tool modules
│   │   └── system.py                   # launch_application (os.startfile / subprocess)
│   ├── vision/
│   │   ├── analyzer.py                 # Groq vision (llama-3.2-90b-vision-preview): analyze_screen/read_screen_text/identify_active_window
│   │   └── screen.py                   # pyautogui + pygetwindow screenshots
│   ├── voice/
│   │   ├── engine.py                   # VoiceEngine (TTS via provider, pygame playback, interrupt)
│   │   └── wake_word.py                # WakeWordSystem (threaded speech_recognition loop, "alchemist" wake word)
│   └── main.py                         # FastAPI app entry point: WebSocket /ws, admin REST, lifespan startup
├── data/
│   ├── calendar.json                   # JSON calendar store (sample: {"2026-06-06": ["Test Event 123", ...]})
│   ├── notes.txt                       # Text notes store (sample entries)
│   └── memory.db                       (ignored by git - SQLite created at runtime)
├── development.env                     # Dev env sample (GROQ_API_KEY=test_key_here, TTS_PROVIDER=pyttsx3)
├── docs/                               # Existing + new documentation
│   ├── architecture.md                 # (pre-existing, partially stale vs implementation)
│   ├── deployment.md                   # (pre-existing)
│   ├── installation.md                 # (pre-existing)
│   ├── troubleshooting.md              # (pre-existing)
│   ├── phase1_verification.md          # (pre-existing feature verification narrative)
│   ├── internal/AGENTS.md              # Next.js version notice
│   ├── internal/CLAUDE.md              # @AGENTS.md alias
│   ├── deployment/README.md            # Docker / VPS deployment notes
│   └── reports/                        # RC1 audit reports (cleanup, code quality, security, stability, etc.)
├── frontend/                           # Next.js 16 / React 19 / TypeScript UI
│   ├── .gitignore
│   ├── eslint.config.mjs
│   ├── next.config.ts                  # output: 'standalone'
│   ├── package.json                    # next 16.2.7, react 19.2.4, tailwind 4, three.js, framer-motion
│   ├── package-lock.json
│   ├── postcss.config.mjs
│   ├── public/                         # file.svg, globe.svg, next.svg, vercel.svg, window.svg
│   ├── README.md                       # standard create-next-app README
│   ├── src/
│   │   ├── app/
│   │   │   ├── layout.tsx              # Root layout (Geist fonts, theme-color #050505)
│   │   │   ├── page.tsx                # Home: WebSocketProvider + AlchemistHUD (CommandInput inline)
│   │   │   ├── globals.css
│   │   │   ├── favicon.ico
│   │   │   └── admin/
│   │   │       ├── layout.tsx          # Admin shell with nav (logs/tools/tasks/errors links - NOT wired to routes)
│   │   │       └── page.tsx            # AdminDashboard: fetches http://localhost:8000/admin/system
│   │   ├── components/
│   │   │   ├── AdminPanel.tsx          # Observability gauges, tool usage, active workflows (from WS state)
│   │   │   ├── AICoreOrb.tsx           # 3D Three.js orb (CoreSphere, OuterRings, Particles)
│   │   │   ├── AlchemistCore.tsx       # Centers AICoreOrb
│   │   │   ├── ExecutionConsole.tsx    # Activity feed log
│   │   │   ├── ExecutionTimeline.tsx   # Recent step timeline
│   │   │   ├── MemoryPanel.tsx         # Conversation + activity feed
│   │   │   ├── Orb.tsx                 # (unused duplicate three.js orb)
│   │   │   ├── StatusPanel.tsx         # System status, hardware, vision
│   │   │   └── TopBar.tsx              # State badge + hud/admin tabs
│   │   └── lib/
│   │       └── WebSocketProvider.tsx   # WebSocket context (ws://localhost:8000/ws) + useAlchemistOS hook
│   └── tsconfig.json
├── infrastructure/
│   ├── deployment/docker-compose.yml   # backend, frontend, prometheus, grafana
│   ├── docker/
│   │   ├── Dockerfile.backend          # python:3.13-slim, copies backend/requirements.txt (INCOMPLETE)
│   │   ├── Dockerfile.frontend         # node:18-alpine multi-stage
│   │   └── .dockerignore
│   └── monitoring/prometheus.yml       # scrape backend:8000
├── LICENSE                             # MIT
├── production.env                      # Prod env sample (GROQ_API_KEY=replace_me)
├── README.md                           # Project README (features, stack, install, usage)
├── requirements.txt                    # (BINARY - unreadable as text; likely not a valid pip requirements file)
├── scripts/
│   ├── release/release.py              # Version bump + git tag
│   └── utilities/startup.bat           # Windows batch: starts uvicorn backend + npm dev frontend
├── tests/                              # Python test suite (pytest)
│   ├── conftest.py                     # Adds backend/ to sys.path
│   ├── unit/test_agents.py             # Agent routing, broadcast, failure recovery, orchestrator
│   ├── unit/test_wake_word.py          # Wake word state transitions, interruption, planner routing
│   ├── unit/test_system.py             # launch_application + tool registry
│   ├── unit/test_vision.py             # Vision tools + planner integration (mocks Groq)
│   ├── unit/test_file_agent.py         # File operations + path validation
│   ├── unit/test_computer_control.py   # PyAutoGUI mouse/keyboard (mocks pyautogui)
│   ├── unit/test_operator_mode.py      # Safety layer (submit_form blocking) - NOT in current executor
│   ├── unit/test_experience_system.py  # Experience storage, preferences, planner context injection
│   ├── unit/test_e2e_agents.py         # WebSocket + orchestrator/supervisor/browser agent flow
│   ├── unit/test_screenshot.py         # Screenshot tools + aliases
│   ├── performance/test_load.py        # WebSocket/API load tests (requires running server)
│   ├── stability/stability_test.py     # 24-hour endurance test (DB, browser, screenshot, planner loops)
│   └── stress/stress_test.py           # DB/tool/browser stress test
└── VERSION                             # 1.0.0
```

---

## 2. Applications, Services, Modules, Packages

| Component | Location | Type | Purpose |
|---|---|---|---|
| Backend API | `backend/main.py` | FastAPI application | HTTP admin endpoints + WebSocket `/ws`, lifespan startup of all subsystems |
| LLM Provider | `backend/core/providers.py` | Module | Groq (`llama-3.3-70b-versatile`), Ollama/local fallback, ProviderManager factory |
| STT Provider | `backend/core/providers.py` | Module | Google Speech Recognition, Whisper/faster-whisper, Sphinx fallback |
| TTS Provider | `backend/core/providers.py` | Module | pyttsx3, edge-tts, ElevenLabs (with fallback chain) |
| Wake Word | `backend/voice/wake_word.py` | Class | Threaded `speech_recognition` microphone loop, "alchemist" wake-word detection |
| Voice Engine | `backend/voice/engine.py` | Class | TTS playback via pygame mixer, interrupt support |
| Planner | `backend/planner/planner.py` | Class | TaskPlanner: Groq JSON planning, context injection, memory extraction |
| Executor | `backend/executor/executor.py` | Class | AgentExecutor: iterates tool steps, saves experiences, (confirmation API not wired) |
| Orchestrator | `backend/orchestration/orchestrator.py` | Class | TaskOrchestrator: routes tasks to supervisor_agent |
| Agent bus | `backend/agents/registry.py` | Singleton | AgentRegistry: register/route AgentMessages between agents |
| Agents | `backend/agents/*.py` | Classes | planner_agent, supervisor_agent, browser_agent, system_agent, memory_agent, voice_agent |
| Tool registry | `backend/tools/registry.py` | Singleton | ToolRegistry: name -> callable, auto-imports all tool modules |
| Tools | `backend/tools/*.py` | Functions | actions, browser_agent (Playwright), computer (PyAutoGUI), desktop_agent, file_agent, system |
| Vision | `backend/vision/*.py` | Functions | screen (screenshots), analyzer (Groq vision LLM) |
| Database | `backend/database/database.py` | Singleton | MemoryManager: SQLite schema + all memory methods + tool registrations |
| Frontend | `frontend/src/app/page.tsx` | Next.js page | WebSocket-connected HUD with 3D orb, console, memory, status, admin |
| CI/CD | `.github/workflows/*.yml` | GitHub Actions | Main branch build/test, PR lint+test |

---

## 3. Entry Points & Startup Sequence

**Backend entry point:** `backend/main.py` (`python backend/main.py` from repo root with venv activated).

1. `sys.path.append(backend dir)` so `core`, `database`, `tools`, `agents`, etc. are importable as top-level packages.
2. `setup_logging()` from `core.logger` — configures rotating file logs (errors.log, actions.log, system.log) + console + DatabaseErrorHandler.
3. `Settings()` instantiated in `core/config.py` — `load_dotenv()`, `settings.validate()` **raises ValueError if `GROQ_API_KEY` is missing**. Directory creation for `data/`, `logs/`, `screenshots/`.
4. FastAPI app with `lifespan` context manager:
   - Imports and registers all tool modules (`tools.actions`, `tools.browser_agent`, `tools.file_agent`, `tools.system`, `tools.computer`, `tools.desktop_agent`).
   - `registry.print_registry_audit()` prints registered tools to stdout.
   - Instantiates `VoiceEngine()`, `TaskPlanner()`, `WakeWordSystem(...)`.
   - Registers 7 agents in `AgentRegistry`: PlannerAgent, BrowserAgent, SystemAgent, MemoryAgent, VoiceAgent, SupervisorAgent.
   - Starts `WakeWordSystem.start()` (background daemon thread listening on microphone).
   - Starts `asyncio.create_task(broadcast_hardware_metrics())` — broadcasts cpu/ram/observability every 2s to all WS clients.
5. HTTP routes: `GET /`, `/admin/health`, `/admin/logs`, `/admin/tools`, `/admin/tasks`, `/admin/metrics`, `/admin/system`, `/admin/errors`, `/admin/agents`, optional `/metrics` (prometheus).
6. WebSocket route: `WS /ws?api_key=` — accepts text `{text: ...}`, routes to planner_agent; supports `confirm_action`/`reject_action` (not wired to executor).
7. `__main__`: `uvicorn.run(app, host="0.0.0.0", port=8000)`.

**Frontend entry point:** `frontend/src/app/page.tsx` — Next.js App Router client page. Mounts `WebSocketProvider` (connects to `ws://localhost:8000/ws`) and renders `AlchemistHUD`.

**Alternative startup:** `scripts/utilities/startup.bat` (Windows) launches `uvicorn main:app --reload` in `backend/` and `npm run dev` in `frontend/`.

---

## 4. Configuration & Environment Variables

| File | Status | Notes |
|---|---|---|
| `.env.example` | Present | Placeholders: `GROQ_API_KEY`, `ELEVENLABS_API_KEY`, `LOG_LEVEL`, `FRONTEND_URL` |
| `development.env` | Present | `GROQ_API_KEY=test_key_here` (NOT a real key), `API_KEY=alchemist_default_secret`, `TTS_PROVIDER=pyttsx3` |
| `production.env` | Present | `GROQ_API_KEY=replace_me`, `API_KEY=replace_me_with_secure_random_string` |
| `.env` | Absent (gitignored) | Must be created by developer; not tracked |

**`backend/core/config.py` Settings** (all read from env with defaults):
- `GROQ_API_KEY` (required — `validate()` raises if empty)
- `ELEVENLABS_API_KEY`
- `LOG_LEVEL` (default INFO)
- `FRONTEND_URL` (default http://localhost:3000)
- `BASE_DIR`, `DATA_DIR`, `LOGS_DIR`, `SCREENSHOTS_DIR`
- `DATABASE_PATH` (default `data/memory.db`)
- `WAKE_WORD_TIMEOUT` (default 15.0)
- `LLM_PROVIDER` (default groq)
- `STT_PROVIDER` (default google)
- `TTS_PROVIDER` (default pyttsx3)
- `API_KEY` (default `alchemist_default_secret`)

**Dependency manifests:**
- Root `requirements.txt` — **binary/unreadable**, cannot be used with pip.
- `backend/requirements.txt` — only 3 lines (`prometheus-client`, `httpx`, `websockets`). Missing `fastapi`, `uvicorn`, `groq`, `python-dotenv`, `speech_recognition`, `pyttsx3`, `pygame`, `playwright`, `pyautogui`, `pygetwindow`, `psutil`, `pytest`, `pyperclip`, `Pillow`. **Incomplete.**
- `frontend/package.json` — complete: next 16.2.7, react 19.2.4, tailwindcss 4, three, @react-three/fiber, @react-three/drei, framer-motion, lucide-react, clsx, tailwind-merge.

---

## 5. Unused / Duplicated / Abandoned / Experimental Code

| Item | Location | Assessment |
|---|---|---|
| `frontend/src/components/Orb.tsx` | `frontend/src/components/Orb.tsx` | **Unused.** A three.js orb component that is never imported anywhere. `AICoreOrb.tsx` is used instead. |
| `backend/scripts/test_browser.py` | `backend/test_browser.py` | **BROKEN imports.** Imports `browser_navigate` and `browser_close` from `tools.browser_agent`, but the module exports `navigate_page` and `close` (no `browser_navigate`). Will raise ImportError. |
| `backend/agents/supervisor_agent.py` + `backend/orchestration/orchestrator.py` | Agent orchestration layer | **Partially dead.** The primary request flow (WakeWord planner_callback + websocket TaskPlanner path) uses `AgentExecutor` directly, NOT the supervisor/orchestrator. The supervisor's retry logic and health-check routing only run if `orchestrator.route_task` is invoked directly (only exercised by `test_e2e_agents`). |
| `backend/executor/executor.py` `_pending_confirmations` / `resume_agent_execution` | Executor | **Not wired.** `execute_task` never creates or registers confirmation futures. Frontend sends `confirm_action`/`reject_action` but nothing awaits them. Human-approval UI overlay in frontend is dead code. |
| `backend/core/providers.py` `LocalLLMProvider` | Providers | **Fallback only.** Used only if `LLM_PROVIDER=local`. Connects to Ollama at localhost:11434, falls back to a keyword-mock engine. Default is `groq`. |
| `backend/voice/wake_word.py` `_play_activation_sound` | Wake word | **No-op.** Logs "[Activation Sound Played]"; no audio asset loaded. |
| `docs/reports/*.md` | `docs/reports/` | **Stale reports.** RC1 audit reports (security, code quality, stability, performance, error handling) claim 100% pass and "all systems verified" but several unit tests reference code paths that do not exist in the current executor (see Phase 6). |
| `docs/architecture.md` | `docs/` | **Stale.** Describes executor doing "cross-step dynamic variable injections" and tools registering with "JSON schema" — neither exists in current code. Describes vision as "PIL" — actually pyautogui + Groq vision. |
| `infrastructure/docker/Dockerfile.backend` | Docker | **Would fail to build.** Copies `backend/requirements.txt` which lacks fastapi/uvicorn/groq/etc. |
| `data/calendar.json`, `data/notes.txt` | `data/` | Sample data files, gitignored `*.json`/`*.txt` per `.gitignore` (line 19 ignores `data/*.json` and `data/*.txt`) — yet they are tracked in git. |

---

## 6. Existing Documentation vs Actual Implementation

| Doc | Claim | Reality |
|---|---|---|
| `docs/architecture.md` | Executor resolves "cross-step dynamic variable injections" | Executor runs steps sequentially, no variable injection between steps |
| `docs/architecture.md` | Tools register with "JSON schema" | ToolRegistry stores name -> callable, no schemas |
| `docs/architecture.md` | Vision built on "PIL" | Vision uses `pyautogui` + `pygetwindow` + Groq vision LLM; PIL only used in `desktop_agent.annotate_screenshot` |
| `docs/architecture.md` | Wake word detects "Alchemist" | Code checks substring `"alchemist"` (case-insensitive via `.lower()`) |
| `README.md` | Wake word "Hey Alchemist" | Code triggers on any text containing "alchemist" |
| `README.md` / RC1 reports | ElevenLabs TTS primary | Default `TTS_PROVIDER=pyttsx3`; ElevenLabs is a fallback-only provider |
| `docs/reports/RC1_CHECKLIST.md` | All subsystems PASS | `test_operator_mode.py` tests a safety layer (`pending_confirmation`, `submit_form` blocking) that does not exist in `executor.py` |
| `docs/reports/code_quality_report.md` | "0 circular imports" | `planner_agent.py` imports `from main import manager` at runtime; `database.py` imports `tools.registry` at module bottom — working but tight coupling |
| `docs/installation.md` | `pip install -r requirements.txt` | Root `requirements.txt` is unreadable/binary; `backend/requirements.txt` is incomplete |
| `README.md` | `python backend/main.py` | Correct entry point, but crashes without valid `GROQ_API_KEY` (validate() at import) |

---

## 7. Git History Summary

| Commit | Message |
|---|---|
| `0c34386` | chore: ignore generated audio files |
| `97d199f` | release: Alchemist OS v1.0.0-alpha |
| `3714720` | Pre-planning fix commit |
| `25ee980` | feat: production deployment infrastructure and observability |
| `8f77508` | fix: stabilize browser automation and voice services |
| `100afd7` | ui fix |
| `d2f6081` | Fix Playwright browser agent initialization |
| `39cdba8` | 1-hour stability test passed |
| `c402e79` | Pre-RC1 backup |
| `f91fa5f` | Convert frontend submodule to regular directory |
| `5a4ccb3` | first commit |

Branches: `main` (local), `remotes/origin/HEAD -> origin/main`, `remotes/origin/backup-before-rc1`. No other local branches. Working tree clean at last check.

---

## 8. Important File Quick Reference

| File | Role |
|---|---|
| `backend/main.py` | Backend entry point, FastAPI app, WebSocket, admin API, lifespan |
| `backend/core/config.py` | Settings, env loading, validation |
| `backend/core/logger.py` | Logging setup, rotating files, DB error handler |
| `backend/core/providers.py` | LLM/STT/TTS providers + factory |
| `backend/database/database.py` | MemoryManager, SQLite schema, all memory methods |
| `backend/planner/planner.py` | TaskPlanner, JSON planning, context injection |
| `backend/executor/executor.py` | AgentExecutor, step execution, (unwired) confirmation |
| `backend/orchestration/orchestrator.py` | TaskOrchestrator, routes to supervisor |
| `backend/agents/registry.py` | AgentRegistry message bus |
| `backend/agents/base_agent.py` | BaseAgent, AgentMessage dataclass |
| `backend/agents/planner_agent.py` | PlannerAgent (LLM + memory + orchestrator) |
| `backend/agents/supervisor_agent.py` | SupervisorAgent (step execution + retries) |
| `backend/agents/browser_agent.py` | BrowserAgent (registry tool execution) |
| `backend/agents/system_agent.py` | SystemAgent (registry tool execution) |
| `backend/agents/memory_agent.py` | MemoryAgent (save/retrieve semantic memory) |
| `backend/agents/voice_agent.py` | VoiceAgent (speak via VoiceEngine) |
| `backend/tools/registry.py` | ToolRegistry singleton + auto-import |
| `backend/tools/actions.py` | Web/app/clipboard/calendar/notes tools |
| `backend/tools/browser_agent.py` | Playwright BrowserSession + SSRF protection |
| `backend/tools/computer.py` | PyAutoGUI mouse/keyboard |
| `backend/tools/desktop_agent.py` | Windows desktop automation (ctypes) |
| `backend/tools/file_agent.py` | Validated file operations |
| `backend/tools/system.py` | launch_application |
| `backend/vision/screen.py` | Screenshot capture |
| `backend/vision/analyzer.py` | Groq vision analysis |
| `backend/voice/engine.py` | VoiceEngine TTS |
| `backend/voice/wake_word.py` | WakeWordSystem |
| `frontend/src/lib/WebSocketProvider.tsx` | Frontend WebSocket context + hook |
| `frontend/src/app/page.tsx` | Frontend root HUD page |
| `backend/requirements.txt` | Backend pip deps (incomplete) |
| `frontend/package.json` | Frontend npm deps |
| `.env.example` | Env var placeholders |
| `Alchemist.spec` | PyInstaller build spec |
