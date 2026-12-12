## Phase 11: Developer Briefing

This document is a quick-reference guide for developers working on Alchemist OS. It summarizes the most important code, configurations, and workflows needed for daily development.

### 11.1 Environment Setup Checklist

| Item | Status | Action |
|---|---|---|
| `.env` file exists with `GROQ_API_KEY` | ❓ Check `.env` | `copy .env.example .env` then set `GROQ_API_KEY=your_key_here` |
| Python venv activated | ❓ Run `python -m venv .venv`.\.venv\Scripts\activate | Required for `pip install` |
| `pip install -r requirements.txt` run from project root | ❓ Run `pip install -r requirements.txt` | Root requirements.txt has 200+ packages; backend/requirements.txt only has 3 |
| Frontend `npm install` complete | ❓ Run `cd frontend && npm install` | Needed before `npm run dev` |
| Backend starts: `python -m backend.main` | ❓ Try it | Should see Uvicorn on port 8000 |
| Frontend starts: `npm run dev` from frontend dir | ❓ Try it | Should see "ready: local: http://localhost:3000" |

---

### 11.2 Key Commands Reference

**Environment safety:** Create `.env` from `.env.example`; never commit real credentials. The tracked `development.env` and `production.env` files are removed in the repository-cleanup branch, but any real credentials must still be rotated because old commits remain in Git history. Local env files are now ignored by `.gitignore`.

| Action | Command | Directory |
|---|---|---|
| Install all deps (backend + frontend) | `pip install -r requirements.txt` then `cd frontend && npm install` | Project root, then frontend |
| Start backend only | `python -m backend.main` | Project root |
| Start frontend only | `npm run dev` | frontend |
| Run Python unit tests | `pytest` or `python -m pytest tests/` | Project root |
| Run frontend type check | `npx tsc --noEmit` | frontend |
| Build PyInstaller .exe | `py -m PyInstaller Alchemist.spec` | Project root |
| Lint Python code | `ruff check backend/` (if ruff installed) | Project root |
| View database with GUI | Install "DB Browser for SQLite", open `data/alchemist.db` | Project root |
| Handle generated screenshots | Review and back up first; do not recursively delete as a routine setup step | Project root |

---

### 11.3 File Quick Reference

#### Backend Entry Points
| File | Purpose |
|---|---|
| `backend/main.py` | FastAPI app, WS /ws, lifespan (starts agents, tools, wake word, hardware metrics) |
| `backend/core/config.py` | Settings class, GROQ_API_KEY validation, env loading |
| `backend/core/logger.py` | Rotating file handlers (errors.log, actions.log, system.log) + DatabaseErrorHandler |
| `backend/core/providers.py` | ProviderManager factory: `get_llm_provider()`, `get_tts_provider()`, `get_stt_provider()` |

#### Agent System
| File | Purpose |
|---|---|
| `backend/agents/registry.py` | AgentRegistry singleton; `send_message(sender, receiver, task_id, priority, payload)`; message bus |
| `backend/agents/base_agent.py` | BaseAgent, AgentMessage dataclass; `self.engine = VoiceEngine()` (second instance) |
| `backend/agents/planner_agent.py` | TaskPlanner — wraps Groq LLM for JSON planning |
| `backend/agents/supervisor_agent.py` | SupervisorAgent — routes to tools (but does NOT dispatch to other agents currently) |
| `backend/agents/browser_agent.py` | BrowserAgent — structure exists, limited functional implementation |
| `backend/agents/system_agent.py` | SystemAgent — structure exists, limited functional implementation |
| `backend/agents/memory_agent.py` | MemoryAgent — structure exists, limited functional implementation |
| `backend/agents/voice_agent.py` | VoiceAgent — wraps VoiceEngine for TTS within agent message system |

#### Tool System
| File | Purpose |
|---|---|
| `backend/tools/registry.py` | ToolRegistry; auto-imports all tool modules; `registry.register("name", func)` at module bottom |
| `backend/tools/actions.py` | Web/clipboard/calendar/notes tools |
| `backend/tools/computer.py` | PyAutoGUI mouse/keyboard control (structure; many functions not yet implemented) |
| `backend/tools/desktop_agent.py` | Windows Desktop (ctypes) interaction |
| `backend/tools/file_agent.py` | Validated file operations |
| `backend/tools/system.py` | `launch_application(app_name_or_path)` — `os.startfile` on Windows, subprocess fallback |

#### Vision System
| File | Purpose |
|---|---|
| `backend/vision/screen.py` | `take_screenshot()`, `capture_active_window()` — saves to `data/screenshots/` |
| `backend/vision/analyzer.py` | `analyze_screen()`, `read_screen_text()`, `identify_active_window()` — Groq vision LLM calls |

#### Voice System
| File | Purpose |
|---|---|
| `backend/voice/engine.py` | `VoiceEngine` class; `speak(text)`, `interrupt()`; pygame mixer; two-instance issue |
| (wake word) | `WakeWordSystem` — daemon thread started in `main.py` lifespan |

#### Database
| File | Purpose |
|---|---|
| `backend/database/database.py` | `MemoryManager` class; 14 CREATE TABLE statements; all CRUD functions |
| `data/alchemist.db` | SQLite database (created on first run) |

#### Frontend Entry Points
| File | Purpose |
|---|---|
| `frontend/src/app/page.tsx` | Root HUD page; WebSocketProvider + AlchemistHUD |
| `frontend/src/app/layout.tsx` | Root layout; Geist fonts; theme-color `#050505` |
| `frontend/src/lib/WebSocketProvider.tsx` | WS context; `useAlchemistOS()` hook; 12 message type handlers |
| `frontend/src/components/AICoreOrb.tsx` | Three.js animated orb (status/voice/audio level) |
| `frontend/src/components/TopBar.tsx` | State badge + HUD/admin tabs; STATE_LABELS mapping |
| `frontend/src/components/MemoryPanel.tsx` | Conversation history + active goal + activity feed |
| `frontend/src/components/StatusPanel.tsx` | Hardware metrics + current tool + vision summary |
| `frontend/src/components/ExecutionConsole.tsx` | Execution activity log |
| `frontend/src/components/ExecutionTimeline.tsx` | Recent step timeline (last 5 from activityFeed) |
| `frontend/src/components/AdminPanel.tsx` | Observability gauges + tool usage + active workflows |

---

### 11.4 Critical Development Workflows

#### Adding a New Tool

1. **Create the tool function** in a new file `backend/tools/new_tool.py`:
   ```python
   def new_tool(args: str) -> str:
       """Do something useful."""
       # implementation
       return "result"
   ```

2. **Register it** at the bottom of the new file:
   ```python
   registry.register("new_tool", new_tool)
   ```

3. **Ensure it's importable** — the `ToolRegistry` auto-imports via module references or `__init__.py`. May need to add an import reference in `main.py` lifespan or another central location.

4. **Add planner step mapping** — in `executor/executor.py`, map the planner's JSON step `tool: "new_tool"` to the function call.

5. **Test**: Start the system, try via text command or planner generation.

#### Adding a New WebSocket Message Type

1. **Backend** (`backend/main.py` WebSocket handler `websocket_endpoint`):
   - Add `elif data.type == "new_type": ...` to the message switch
   - Use `await websocket.send_json(...)` or `await connection_manager.send_personal_message(...)`

2. **Frontend** (`frontend/src/lib/WebSocketProvider.tsx`):
   - Add `case "new_type":` to the `handleIncomingMessage` switch
   - Update the relevant state field (e.g., `setState({ ...state, newTypeField: data.value })`)

3. **Ensure both sides send/receive the same message structure** (JSON with matching fields).

#### Debugging the Agent Execution Flow

1. **Check the registry audit** at backend startup — it prints all registered tools and agents.

2. **Enable debug logging**: Set `LOG_LEVEL=DEBUG` in `.env`; this shows WS message parsing, planner output, and executor step details.

3. **Inspect the database**: `data/alchemist.db` — use DB Browser for SQLite to view table contents, especially `agent_execution_logs`, `tool_metrics`, and `agent_experiences`.

4. **Test planner output manually**: In the backend console, the `TaskPlanner.plan()` output is printed. It should be a JSON array of steps.

5. **Run unit tests**: `pytest` from project root — covers planner, executor, vision, file agent, computer control, operator mode, wake word, e2e agents, screenshot.

#### Fixing the Orb State

The orb (`AICoreOrb.tsx`) reflects `state.orbState` from the WebSocket context. If the orb stays in one state:

1. **Check if the backend is sending the right WS message** — use `LOG_LEVEL=DEBUG` to see WS messages in the backend console.

2. **Verify the frontend is receiving it** — open the browser dev tools, look at the WebSocket sent/received messages.

3. **Check the `STATE_LABELS` in `TopBar.tsx`** — the orb state mapping. If the backend sends a state not in the mapping, it falls back to "STANDBY" (idle).

4. **Ensure the component is within `WebSocketProvider`** — `useAlchemistOS()` throws if used outside the provider.

---

### 11.5 Common Debugging Scenarios

| Symptom | Investigation Steps | Fix |
|---|---|---|
| "Backend starts but frontend shows no state changes" | 1. Is backend running? 2. Check browser dev tools WS tab 3. Look for connection open/close events | Start backend (`python -m backend.main`); ensure frontend connects to `ws://localhost:8000/ws` |
| "Orb stays idle, never transitions" | 1. Check backend console for WS messages 2. Look for `plan_created`, `status_update`, etc. 3. With DEBUG logging, see what's being sent | This is a known gap — backend only sends `chat_message` and `hardware_metrics`. See docs/06. |
| "TTS plays but blocks the UI" | 1. Check `backend/voice/engine.py` for the blocking `while pygame.mixer.music.get_busy()` loop 2. Look at `time.sleep(0.1)` in the speak path | Acknowledge — blocking sleep is by design; consider running TTS in a thread for production |
| "Vision analysis returns error" | 1. Check `GROQ_API_KEY` in `.env` 2. Verify it's valid at <https://groq.com/> 3. Look at backend logs for Groq API error details | Validate/refresh the Groq API key |
| "Wake word not detected" | 1. Check microphone permissions in Windows 2. Verify `.env` `WAKE_WORD_PHRASE` 3. Check backend logs for wake word thread startup | Ensure mic is enabled; correct phrase in `.env` |
| "'database is locked' errors in console" | 1. Check concurrent DB writes 2. Look at `_execute_with_retry()` retry count 3. Consider increasing retry attempts or reducing concurrent access | Retries exist (5 attempts, 1s sleep). Reduce concurrent writes or optimize queries. |
| "Admin panel shows all zeros" | 1. Check if `observability_metrics` WS message is being sent 2. Look at `broadcast_hardware_metrics()` in main.py 3. Verify the WS handler forwards it | `broadcast_hardware_metrics()` constructs the data; verify WS message type and frontend handler |
| "Tool execution has no effect" | 1. Check if the planner step's `tool` name matches a registered tool 2. Look at `backend/tools/registry.py` for registered names 3. Check executor step-to-tool mapping in `executor/executor.py` | The planner generates steps but the executor's tool mapping is incomplete. See which tools work. |

---

### 11.6 Code Style Guidelines

| Convention | Example |
|---|---|
| **Imports** | Standard library → third-party → local. Each group separated by a blank line. |
| ```python | import os\nimport logging\nfrom core.config import settings\nimport pyautogui\nfrom tools.registry import registry\n``` |
| **Function docstrings** | Google style, one sentence summary, followed by Args/Returns if applicable. |
| **Variable naming** | `snake_case` for functions/variables; `UPPER_CASE` for constants; `CamelCase` for React components. |
| **Class naming** | `PascalCase`; e.g., `VoiceEngine`, `TaskPlanner`, `AgentRegistry`. |
| **Type annotations** | Preferred but not always present; when used, follow Python 3.10+ style (`x: str`, `-> str`, not `from typing import`). |
| **Indentation** | 4 spaces (no tabs). |
| **Line length** | Maximum 88 characters (per `ruff`/`pyproject.toml` if configured). |
| **Comments** | Minimal; the codebase uses self-documenting function names and docstrings. New comments should explain *why*, not *what*. |
| **Error handling** | Explicit `try/except` with logging; avoid bare `except Exception` when possible. |
| **Logging** | Use the module-level `logger` object (`import logging; logger = logging.getLogger(__name__)`). Do not use `print()` in production code — use `logger.info()`, `logger.error()`, etc. |

---

### 11.7 PyInstaller Build Note

The `Alchemist.spec` file at the project root is used to build a Windows `.exe` installer. To rebuild:

```bash
py -m PyInstaller Alchemist.spec
```

**Known build considerations**:
- Includes all packages from `requirements.txt` (200+); build time may be 5-15 minutes
- The `.exe` will be in the `dist/` directory
- GUI mode (Windows) — no console window appears by default
- Ensure `GROQ_API_KEY` is set in `.env` before building; the build includes the `.env` check logic

---