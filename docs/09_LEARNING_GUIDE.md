## Phase 9: Learning Guide

This document helps new developers understand the Alchemist OS codebase, navigate the repository, run the system, and make their first contributions.

### 9.1 Repository Structure Overview

```
Alchemist OS/
├── docs/                    # Documentation (this project)
│   ├── 01_REPOSITORY_MAP.md    # Repository discovery map
│   ├── 02_SYSTEM_ARCHITECTURE.md  # System architecture with diagrams
│   ├── 03_CODEBASE_WALKTHROUGH.md  # File-by-file technical explanation
│   ├── 04_VOICE_AND_AI_PIPELINE.md  # Voice/AI pipeline deep dive
│   ├── 05_DATABASE_AUDIT.md    # SQLite schema analysis
│   ├── 06_FUNCTIONALITY_GAP_ANALYSIS.md  # Implemented vs vision
│   ├── 07_SETUP_GUIDE.md       # Environment setup and running
│   ├── 08_ROADMAP.md           # Feature roadmap and priorities
│   ├── 09_LEARNING_GUIDE.md    # This file — onboarding and contribution
│   ├── 010_EXECUTIVE_REPORT.md    # Executive summary (forthcoming)
│   └── 011_DEVELOPER_BRIEFING.md  # Developer quick reference (forthcoming)
├── backend/                 # Python FastAPI backend
│   ├── main.py              # Entry point: FastAPI app, WS, lifespan, agent registry
│   ├── core/                # Core abstractions
│   │   ├── config.py        # Settings, GROQ_API_KEY validation
│   │   ├── logger.py        # Rotating file + DB error logging
│   │   └── providers.py     # LLM/STT/TTS abstractions, ProviderManager factory
│   ├── database/            # SQLite memory management
│   │   └── database.py      # MemoryManager, 15-table schema, CRUD functions
│   ├── planner/             # Task planning
│   │   └── planner.py       # TaskPlanner, JSON planning with Groq LLM
│   ├── executor/            # Agent execution loop
│   │   └── executor.py      # AgentExecutor, step execution, experience logging
│   ├── agents/              # Agent registry and implementations
│   │   ├── registry.py      # AgentRegistry singleton, message bus
│   │   ├── base_agent.py    # BaseAgent, AgentMessage dataclass
│   │   ├── planner_agent.py # PlannerAgent — wraps Groq LLM for planning
│   │   ├── supervisor_agent.py # SupervisorAgent — routes to tools
│   │   ├── browser_agent.py # BrowserAgent — (structure exists, limited function)
│   │   ├── system_agent.py  # SystemAgent — (structure exists, limited function)
│   │   ├── memory_agent.py  # MemoryAgent — (structure exists, limited function)
│   │   └── voice_agent.py   # VoiceAgent — wraps VoiceEngine for TTS
│   ├── tools/               # Action modules registries
│   │   ├── registry.py      # ToolRegistry, auto-import of all tool modules
│   │   ├── actions.py       # Web/clipboard/calendar/notes tools
│   │   ├── computer.py      # PyAutoGUI mouse/keyboard control
│   │   ├── desktop_agent.py # Windows Desktop (ctypes) interaction
│   │   ├── file_agent.py    # Validated file operations
│   │   └── system.py        # launch_application (os.startfile + subprocess fallback)
│   ├── vision/              # Screenshot + Groq vision analysis
│   │   ├── screen.py        # take_screenshot(), capture_active_window()
│   │   └── analyzer.py      # analyze_screen(), read_screen_text(), identify_active_window()
│   └── voice/               # Wake word + TTS engine
│       ├── engine.py        # VoiceEngine, pygame mixer, speak()/interrupt()
│       └── (wake word implementation not in separate dir)
├── frontend/                # Next.js 16 / React 19 / TypeScript frontend
│   ├── app/                 # App router pages
│   │   ├── page.tsx         # Root HUD page with WebSocketProvider
│   │   └── layout.tsx       # Root layout with Geist fonts
│   ├── lib/                 # Frontend utilities
│   │   └── WebSocketProvider.tsx  # WS context + useAlchemistOS hook
│   └── components/          # UI components (11 total)
│       ├── AlchemistCore.tsx       # Centers AICoreOrb
│       ├── AICoreOrb.tsx           # Three.js animated orb visualization
│       ├── TopBar.tsx              # State badge + HUD/admin tabs
│       ├── MemoryPanel.tsx         # Conversation + activity feed
│       ├── StatusPanel.tsx         # Hardware metrics + tool + vision
│       ├── ExecutionConsole.tsx    # Execution activity log
│       ├── ExecutionTimeline.tsx   # Recent step timeline
│       ├── AdminPanel.tsx          # Observability gauges + tool usage
│       └── (unused/placeholder components)
├── tests/                   # Test suites
│   ├── unit/                # Python unit tests (42+ tests)
│   ├── performance/         # WebSocket/API load tests
│   ├── stability/           # 24-hour endurance test
│   └── stress/              # DB/tool/browser stress test
├── data/                    # Runtime data directory
│   ├── screenshots/         # Captured screenshots (PNG)
│   └── alchemist.db         # SQLite database (created on first run)
├── .env.example             # Environment variable placeholders
├── requirements.txt         # 200+ packages (root — comprehensive)
├── backend/requirements.txt # 3 packages only (incomplete — use root)
├── package.json             # npm deps: next 16.2.7, react 19.2.4, tailwind 4
├── .github/workflows/       # CI/CD: lint + test + Docker build
└── Alchemist.spec           # PyInstaller build spec for Windows .exe
```

### 9.2 Quick Start: First 5 Minutes

**Prerequisites:**
- Windows 10/11 (primary support)
- Python 3.10+
- Node.js 18+ (for frontend)
- Groq API key (get from <https://groq.com/>)

**Steps:**

1. **Clone and enter directory:**
   ```bash
   git clone <repo-url>
   cd -Alchemist-OS
   ```

2. **Set up environment:**
   ```bash
   copy .env.example .env
   # Edit .env: add GROQ_API_KEY=your_key_here
   ```

3. **Start the backend:**
   ```bash
   python -m venv .venv
   .\.venv\Scripts\activate
   pip install -r requirements.txt
   python -m backend.main
   # Should see: "Uvicorn running on http://127.0.0.1:8000"
   # Backend initializes DB, LLM, agents, tools, wake word
   ```

4. **Start the frontend:**
   ```bash
   cd frontend
   npm install         # (first time only)
   npm run dev
   # Should see: "ready: local: http://localhost:3000"
   # Frontend connects to ws://localhost:8000/ws
   ```

5. **Test basic functionality:**
   - Open `http://localhost:3000` in browser
   - Use the CommandInput at the bottom to type text (e.g., "Hello")
   - The orb should transition from "idle" to "thinking"
   - Check console for backend registry audit output

**Expected behavior after quick start:**
- Orb starts "idle" (dark blue, slow orbit)
- Typing text in CommandInput → orb → "thinking"; message sent to backend
- Hardware metrics gauges update after ~2 seconds
- Wake word system is listening (if microphone permissions granted)

### 9.3 Code Navigation

#### Key Files for Understanding the Critical Path

| Goal | File(s) | What to Read |
|---|---|---|
| **Understand the agent execution flow** | `backend/main.py`, `backend/planner/planner.py`, `backend/executor/executor.py`, `backend/agents/registry.py`, `backend/tools/registry.py` | Read in this order: main.py shows lifespan initialization → planner.py shows JSON planning → executor.py shows step loop → registry.py shows agent message bus → tools/registry.py shows available tools |
| **Modify the planner/steps** | `backend/planner/planner.py`, `core/providers.py` | `planner.py` has `TaskPlanner.plan()` — the prompt and JSON output format. `providers.py` has `ProviderManager` and the Groq client setup. |
| **Add a new tool** | `backend/tools/system.py` (example), then create new module in `backend/tools/` | `system.py` shows the pattern: register in `ToolRegistry`, define `launch_application()`, add to `__init__.py` if one exists. All tools auto-import via `tools/__init__.py` or direct module references. |
| **Fix the WS message pipeline** | `backend/main.py` WebSocket handler, `frontend/src/lib/WebSocketProvider.tsx`, `backend/agents/registry.py` | The backend WS handler (`websocket_endpoint`) processes `chat_message` type. The frontend expects ~12 message types but only `chat_message` is sent. To add a new type, add it to both the backend handler and the frontend switch. |
| **Debug the database** | `backend/database/database.py`, `data/alchemist.db` | `MemoryManager` has all CRUD functions. Use SQLite browser (DB Browser for SQLite) to inspect `data/alchemist.db`. |

#### Critical Path Flowchart (text description)

```
User types text
    ↓
CommandInput.sendMessage() → ws.send({text: msg})
    ↓
backend WebSocket handler receives → processes as chat_message
    ↓
Conversation added to state → orbState = "thinking"
    ↓
TaskPlanner.plan("Hello") → Groq LLM → JSON steps
    ↓
AgentExecutor runs steps → tool_mapping[tool_name](args)
    ↓
Tool executes (e.g., launch_application "Chrome")
    ↓
save_execution_log() → tool_metrics updated
    ↓
save_experience() → agent_experiences logged
    ↓
Orb → "idle" (if no ongoing steps)
```

#### How to Find Things

| Question | Look in |
|---|---|
| "Where are the tools registered?" | `backend/tools/registry.py` — `registry.register("name", func)` at module bottom |
| "How does the planner output JSON?" | `backend/planner/planner.py` — `TaskPlanner.plan()` prompt and `json.loads()` parsing |
| "Where is the WebSocket connection defined?" | `frontend/src/lib/WebSocketProvider.tsx` — `new WebSocket("ws://localhost:8000/ws")` |
| "How do I add a new WS message type?" | Add to `backend/main.py` WS handler (`websocket_endpoint`) AND `frontend/src/lib/WebSocketProvider.tsx` (`handleIncomingMessage` switch) |
| "Where is the wake word system started?" | `backend/main.py` lifespan — `WakeWordSystem.start()` as daemon thread |
| "What does the database schema look like?" | `backend/database/database.py` — `MemoryManager._init_db()` with 14 CREATE TABLE statements |
| "How does TTS work?" | `backend/voice/engine.py` — `VoiceEngine.speak()` → `ProviderManager.get_tts_provider()` → pygame mixer |
| "Where are the UI components?" | `frontend/src/components/` — 11 component files (AICoreOrb.tsx, TopBar.tsx, etc.) |
| "What is the orb state mapping?" | `frontend/src/components/TopBar.tsx` — `STATE_LABELS: {idle: "STANDBY", listening: "LISTENING", ...}` |

### 9.4 Development Commands

| Action | Command | Working Directory |
|---|---|---|
| Install all dependencies (backend + frontend) | `pip install -r requirements.txt` then `cd frontend && npm install` | Project root, then frontend |
| Run backend only | `python -m backend.main` | Project root |
| Run frontend only | `npm run dev` | frontend |
| Run backend + frontend (concurrent) | Two terminal windows as above | N/A |
| Run Python unit tests | `pytest` or `python -m pytest tests/` | Project root |
| Run frontend type check | `npx tsc --noEmit` | frontend |
| Lint backend | `ruff check backend/` (if ruff installed) or `py_compile` checks | Project root |
| Build PyInstaller .exe | `py -m PyInstaller Alchemist.spec` | Project root |
| Generate docs from this project | (docs are already generated via bash commands in this session) | N/A |

### 9.5 First Contribution: Good First Issues

Based on the gap analysis (docs/06), here are prioritized "good first issues" for new contributors:

| Issue | Priority | Estimated Effort | Description |
|---|---|---|---|
| **Wire `pending_confirmation` WS message from backend** | P0 | 1-2 hours | Add `pending_confirmation` handling in `main.py` WebSocket handler; send message before tool execution. Frontend already has the overlay UI ready. |
| **Add `step_start`/`step_complete` WS messages in executor** | P0 | 2-3 hours | In `executor/executor.py`, emit WS messages after each step so the frontend orb animates correctly. |
| **Fix `VoiceEngine.interrupt()` to actually stop TTS** | P1 | 2-3 hours | Add provider-specific stop logic: `pyttsx3.engine.stop()`, check `is_interrupted` flag during speak loop. |
| **Add `type_text` tool to `backend/tools/computer.py`** | P1 | 3-4 hours | Implement `type_text(text: str)` using `pyautogui.write()`. Register in `ToolRegistry`. |
| **Fix `agent_messages` table writer in MemoryManager** | P2 | 1-2 hours | Add `save_agent_message(sender, receiver, task_id, priority, payload)` function to `database.py`. |
| **Add WebSocket auto-reconnect to frontend** | P2 | 2-3 hours | In `WebSocketProvider.tsx`, add `useEffect` that re-opens WS on `onclose` with exponential backoff. |
| **Populate admin panel tool usage gauges** | P2 | 2-3 hours | Ensure `broadcast_hardware_metrics()` sends observability data with `tool_usage`; frontend already has the UI ready. |
| **Make orb audioLevel responsive to microphone** | P3 | 3-4 hours | Connect microphone audio level from STT to the `AICoreOrb` prop; currently always 0. |
| **Remove dead `Orb.tsx` component** | P3 | 30 min | Delete `frontend/src/components/Orb.tsx` — it's never imported or used; `AICoreOrb.tsx` is the active component. |

### 9.6 Code Smells and Gotchas

| Issue | File/Location | Description |
|---|---|---|
| **Two VoiceEngine instances** | `backend/main.py:96`, `backend/agents/base_agent.py` | One in lifespan (`global_voice_engine`), one in `VoiceAgent.__init__()` (`self.engine`). Both use pygame mixer; `interrupt()` on one may affect the other. |
| **GROQ_API_KEY at import time** | `backend/core/providers.py` | `ProviderManager` instantiates at module level; if `GROQ_API_KEY` is invalid, import fails. Always set `.env` before running. |
| **`shlex.split` posix flag quirk** | `backend/tools/system.py:launch_application()` | `posix=(os.name != 'nt')` means on Windows the string is split differently. May cause issues with complex PATH arguments. |
| **pygame blocking sleep in TTS** | `backend/voice/engine.py:VoiceEngine.speak()` | `while pygame.mixer.music.get_busy(): time.sleep(0.1)` blocks the async event loop. Consider running in a thread. |
| **No auto-reconnect on WS drop** | `frontend/src/lib/WebSocketProvider.tsx` | If the backend WS closes, the connection is not re-established. User must refresh the page. |
| **Database lock retries are fixed 1s** | `backend/database/database.py:_execute_with_retry()` | No exponential backoff; if the lock persists, 5 retries with 1s each = 5s delay. |
| **`tool_metrics` auto-update race condition** | `backend/database/database.py:save_execution_log()` | Reads-modifies-writes `tool_metrics` without transaction isolation; concurrent execution logs may corrupt averages. |
| **`agent_messages` and `agent_metrics` tables have no writers** | `backend/database/database.py` | Tables exist but no CRUD functions populate them. The `agent_metrics.get_agent_metrics()` actually queries `agent_experiences` — a discrepancy. |
| **Hardcoded WS URL in frontend** | `frontend/src/lib/WebSocketProvider.tsx:15` | `ws://localhost:8000/ws` — cannot be configured via .env without modifying source. |
| **Wake word daemon thread not restarted** | `backend/main.py` lifespan | If the thread dies, it's not auto-restarted (daemon thread behavior). |
| **`long_term_memory` allows duplicate keys** | `backend/database/database.py:long_term_memory` table | No UNIQUE constraint on `key`. `get_memory()` returns only the latest (ORDER BY id DESC LIMIT 1). |
| **Conversations trim keeps most recent 100** | `backend/database/database.py:trim_conversations()` | Oldest entries silently deleted; no archive or export before deletion. |

### 9.7 Getting Unstuck

| Symptom | Likely Cause | Fix |
|---|---|---|
| Backend won't start — "GROQ_API_KEY missing" | `.env` not set or key empty | Add `GROQ_API_KEY=your_key` to `.env`; verify it's not blank |
| Frontend shows blank orb, no state updates | Backend not running, or WS URL mismatch | Ensure `python -m backend.main` is running; default URL is `ws://localhost:8000/ws` |
| Orb stays "idle" never changes | Backend not sending state-transition messages | This is current system state — backend only sends `chat_message` and `hardware_metrics`. See docs/06 for full gap analysis. |
| "database is locked" errors in console | Concurrent SQLite access without sufficient retries | Retries exist (5 attempts, 1s sleep). Reduce concurrent DB writes or increase retry config. |
| TTS plays but UI freezes | pygame blocking sleep | This is by design; TTS uses blocking `while` loop. Interrupt with Ctrl+C or the interrupt command. |
| Vision analysis returns "Invalid API key" | GROQ key expired or invalid | Generate new key at <https://groq.com/>; update `.env` |
| Wake word not detected | Microphone permissions, wrong phrase | Check Windows microphone permissions; verify `.env` `WAKE_WORD_PHRASE` |
| Frontend type errors about WebSocket | Type mismatch in message handling | Ensure backend and frontend message types match; add `type: "chat_message"` checks |
| Tool execution has no effect | Planner step → tool mapping not wired | The planner generates steps but the executor's tool mapping is incomplete. See which tools work in `backend/tools/registry.py`. |
| Admin panel shows zeros for all gauges | Observability metrics not sent | `broadcast_hardware_metrics()` constructs observability data; verify it's being sent via WS. |

### 9.8 QA Checklist: "Is My Contribution Ready?"

Before submitting a PR or marking a task complete, verify:

- [ ] **All `.env` variables are set** (especially `GROQ_API_KEY`)
- [ ] **Backend starts without errors** (`python -m backend.main` runs until Ctrl+C)
- [ ] **Frontend connects** (`http://localhost:3000` loads without WS errors in console)
- [ ] **At least one new functional feature** is working (e.g., new tool, WS message, database writer)
- [ ] **No new import errors** or runtime exceptions
- [ ] **Existing tests still pass** (`pytest` runs without failures)
- [ ] **Documentation is updated** (this learning guide or other docs reflect the change)
- [ ] **Code follows existing style** (matching indentation, naming conventions in the repo)
- [ ] **No `print()` statements added** without also being logged via the `logger` object
- [ ] **SQLite schema changes are backward-compatible** or migration plan is documented

---