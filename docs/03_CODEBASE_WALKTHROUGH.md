# Phase 3 — Codebase Walkthrough

This document provides a file-by-file technical explanation of the Alchemist OS codebase. For each file it covers:

1. File path
2. Responsibility
3. Important classes
4. Important functions
5. Inputs and outputs
6. Dependencies
7. Internal execution flow
8. Connections with other modules
9. Important implementation decisions
10. Known limitations and potential bugs

> **Rule observed:** No application source code was modified. All analysis is read-only from repository inspection.

---

## 1. Overview and Module Map

The Alchemist OS codebase consists of a Python FastAPI backend (ackend/) and a Next.js 16/React 19 TypeScript frontend (rontend/). The backend owns all AI orchestration, tool execution, agent messaging, voice I/O, browser automation, desktop control, vision, and SQLite memory. The frontend owns the user interface (3D orb, conversation, execution console, status panel, admin dashboard) and connects to the backend via a single WebSocket.

### Backend Modules (alphabetical by directory):

| Module | File | Key Purpose |
|---|---|---|
| **Config** | ackend/core/config.py | Environment loading, Settings validation |
| **Logger** | ackend/core/logger.py | Rotating file + DB error logging |
| **Providers** | ackend/core/providers.py | LLM/STT/TTS abstractions + ProviderManager factory |
| **Database** | ackend/database/database.py | MemoryManager singleton, 15-table SQLite schema |
| **Planner** | ackend/planner/planner.py | TaskPlanner: Groq JSON planning + context injection |
| **Executor** | ackend/executor/executor.py | AgentExecutor: step execution loop + experience logging |
| **Orchestrator** | ackend/orchestration/orchestrator.py | TaskOrchestrator: routes to SupervisorAgent |
| **Agents** | ackend/agents/ | Registry + planner/browser/system/memory/voice agents |
| **Tools** | ackend/tools/ | ToolRegistry + actions/browser/computer/desktop/file/system tools |
| **Vision** | ackend/vision/ | Screenshots + Groq vision LLM analysis |
| **Voice** | ackend/voice/ | Wake word detection + TTS engine |

### Frontend Modules:

| Module | File | Key Purpose |
|---|---|---|
| **HUD Page** | rontend/src/app/page.tsx | Home: WebSocketProvider + AlchemistHUD |
| **Root Layout** | rontend/src/app/layout.tsx | Root: Geist fonts, theme-color |
| **WebSocket Provider** | rontend/src/lib/WebSocketProvider.tsx | WS context + useAlchemistOS hook |
| **AICoreOrb** | rontend/src/components/AICoreOrb.tsx | Three.js animated orb (status/voice/audio level) |
| **TopBar** | rontend/src/components/TopBar.tsx | State badge + HUD/admin tabs |
| **MemoryPanel** | rontend/src/components/MemoryPanel.tsx | Conversation + activity feed |
| **StatusPanel** | rontend/src/components/StatusPanel.tsx | Hardware metrics + tool + vision |
| **ExecutionConsole** | rontend/src/components/ExecutionConsole.tsx | Activity log |
| **ExecutionTimeline** | rontend/src/components/ExecutionTimeline.tsx | Recent step timeline |
| **AdminPanel** | rontend/src/components/AdminPanel.tsx | Observability gauges + tool usage |
| **AlchemistCore** | rontend/src/components/AlchemistCore.tsx | Centers AICoreOrb |

### Test Modules:

| Module | File | Key Purpose |
|---|---|---|
| **Unit Tests** | 	ests/unit/ | Agent routing, planner, executor, vision, file agent, computer control, operator mode, experience system, wake word, e2e agents, screenshot |
| **Performance** | 	ests/performance/ | WebSocket/API load tests (requires running server) |
| **Stability** | 	ests/stability/ | 24-hour endurance test (DB, browser, screenshot, planner loops) |
| **Stress** | 	ests/stress/ | DB/tool/browser stress test |

### Configuration and Dependency Files:

| File | Purpose |
|---|---|
| .env.example | Environment variable placeholders |
| ackend/requirements.txt | Pip dependencies (incomplete — only 3 packages) |
| rontend/package.json | npm dependencies (next 16.2.7, react 19.2.4, tailwind 4, three, @react-three/fiber) |
| Alchemist.spec | PyInstaller build spec for Windows .exe |
| .github/workflows/*.yml | CI/CD: lint + test + docker build |

---

## 2. Backend Source Files


### 2.1 ackend/main.py — FastAPI Entry Point

**File path:** ackend/main.py

**Responsibility:** The main entry point for the Alchemist OS backend. FastAPI application that owns the entire agentic OS: HTTP REST admin endpoints, WebSocket /ws connection, lifespan startup/shutdown of all subsystems, metrics broadcast, and global state.

**Important classes:** None (module-level functions + FastAPI app).

**Important functions:**
- setup_logging() (from core.logger) — configures rotating file handlers (errors.log, actions.log, system.log) + console + DatabaseErrorHandler.
- ConnectionManager class — manages ctive_connections: list[WebSocket]; connect(), disconnect(), send_personal_message().
- roadcast_hardware_metrics() — async loop running every 2s, fetches cpu/ram via psutil, queries database observability metrics, broadcasts to all WS clients.
- lifespan(app: FastAPI) — async context manager that:
  - Imports and registers all tool modules (	ools.actions, 	ools.browser_agent, 	ools.file_agent, 	ools.system, 	ools.computer, 	ools.desktop_agent).
  - Calls egistry.print_registry_audit().
  - Instantiates VoiceEngine(), TaskPlanner(), WakeWordSystem(...).
  - Registers 7 agents in AgentRegistry: PlannerAgent, BrowserAgent, SystemAgent, MemoryAgent, VoiceAgent, SupervisorAgent.
  - Sets module globals global_voice_engine, global_wake_word.
  - Starts WakeWordSystem.start() (daemon thread).
  - Starts syncio.create_task(broadcast_hardware_metrics()).
  - Cleans up on shutdown: cancels metrics task, global_wake_word.stop().
- synccontextmanager decorator on lifespan.
- WebSocket endpoint (/ws) — accepts pi_key query param. If provided and != settings.API_KEY ? close 1008. Frontend connects with no query param (dev mode).
- Handles incoming WS text: {text: "..."} ? broadcasts chat_message, then syncio.create_task(AgentRegistry.route_message(planner_agent plan_task)).
- Handles payload.get("type") == "confirm_action" ? syncio.create_task(resume_agent_execution(task_id, True, personal_broadcast)).
- Handles payload.get("type") == "reject_action" ? syncio.create_task(resume_agent_execution(task_id, False, personal_broadcast)).
- GET / ? {"status": "Alchemist AI Backend is operational"}.
- Admin REST endpoints: /admin/health, /admin/logs, /admin/tools, /admin/tasks, /admin/metrics, /admin/system, /admin/errors.
- GET /metrics (if METRICS_ENABLED) ? Prometheus client generate_latest().

**Inputs:**
- WebSocket connections from frontend.
- Admin HTTP requests.
- Lifespan initialization.

**Outputs:**
- WebSocket JSON broadcasts: chat_message, plan_created, step_start, step_complete [never sent], speech_start/speech_end [never sent], metrics_update [never sent], hardware_metrics, wake_word_state, status_update, observability_metrics [partial], pending_confirmation [never sent].
- HTTP JSON responses on admin endpoints.
- TTS audio output via VoiceEngine.speak().
- OS/browser side effects from tool execution.

**Dependencies:**
- astapi, uvicorn, astapi.middleware.cors, prometheus_client (optional).
- core.logger, core.config, core.providers.
- database.database (memory_manager).
- ision.screen, ision.analyzer.
- 	ools.actions, 	ools.browser_agent, 	ools.file_agent, 	ools.system, 	ools.computer, 	ools.desktop_agent.
- 	ools.registry (egistry).
- gents.base_agent, gents.registry, gents.planner_agent, gents.supervisor_agent, gents.browser_agent, gents.system_agent, gents.memory_agent, gents.voice_agent.
- orchestration.orchestrator (orchestrator).
- oice.engine (VoiceEngine), oice.wake_word (WakeWordSystem).
- psutil (for hardware metrics).
- groq (for LLM calls in planner).
- speech_recognition (in wake word).
- pygame, pyttsx3 (in voice engine).

**Internal execution flow:**
1. Uvicorn loads main.py ? setup_logging() ? Settings() (validates GROQ_API_KEY at import).
2. lifespan context manager runs on startup:
   a. Imports all tool modules ? registers them in ToolRegistry (name?callable).
   b. egistry.print_registry_audit() prints registered tools.
   c. Creates VoiceEngine(), TaskPlanner(), WakeWordSystem(voice_engine=..., planner_callback=..., broadcast_func=..., main_loop=...).
   d. Registers 7 agents in AgentRegistry.
   e. Sets global_voice_engine and global_wake_word as module globals.
   f. Starts WakeWordSystem.start() (background daemon thread on microphone).
   g. Starts syncio.create_task(broadcast_hardware_metrics()) (2s loop).
3. HTTP requests handled by FastAPI.
4. WebSocket connections handled: text ? planner agent ? memory agent ? planner agent (re-planning with memory) ? orchestrator ? supervisor ? agents ? registry ? tools.
5. On shutdown: metrics task cancelled, wake word stopped.

**Connections with other modules:**
- Imports core.logger ? core.config ? core.providers.
- Imports database.database ? registers memory functions in ToolRegistry at module bottom.
- Imports all 	ools/* modules ? registers their functions in ToolRegistry.
- Imports gents/* ? registers in AgentRegistry.
- Imports orchestration.orchestrator ? orchestrator.route_task().
- Imports oice.engine ? global_voice_engine.
- Imports oice.wake_word ? global_wake_word.
- Frontend WebSocket connects to ws://localhost:8000/ws.

**Important implementation decisions:**
- settings.validate() raises ValueError if GROQ_API_KEY is missing — this means the app **cannot start** without a valid Groq key. The development.env has GROQ_API_KEY=test_key_here which is invalid, so the app would crash on startup in dev mode unless a real key is set.
- Two parallel agent execution paths exist: Path A (websocket ? AgentRegistry ? PlannerAgent ? MemoryAgent ? re-planning ? orchestrator ? SupervisorAgent ? BrowserAgent/SystemAgent ? registry.execute ? tools) and Path B (WakeWord planner_callback ? TaskPlanner.process_request ? AgentExecutor.execute_task ? tools directly, bypassing supervisor/orchestrator/agents entirely). Path B is the "real" wake-word path; Path A is the websocket/text command path.
- roadcast_hardware_metrics() references global_wake_word.state — a global set in lifespan. If global not set (edge case), falls back to "sleeping".
- The ConnectionManager.active_connections: list[WebSocket] grows unbounded; no cleanup on disconnect beyond emove().
- roadcast_hardware_metrics() inner try/except swallows ALL exceptions — if psutil or DB query fails, the entire 2s loop silently stops broadcasting until next iteration (no retry within the loop).
- Admin endpoint /admin/system references rom tools.browser_agent import session as browser_session — a singleton BrowserSession instance. If browser not initialized, rowser_session.page is None ? shows "inactive".
- WebSocket pi_key check: if api_key and api_key != settings.API_KEY — if pi_key is None (frontend connects without query), the condition is falsy and connection is allowed. This is dev-friendly but means unauthenticated WS connections are allowed when no pi_key param provided.
- esume_agent_execution() pops _pending_confirmations.pop(task_id, None) and uture.set_result(confirmed), but execute_task() never creates or registers futures in _pending_confirmations ? human-approval flow is fundamentally broken.

**Known limitations and potential bugs:**
- GROQ_API_KEY missing at import crashes the app. No graceful fallback (LocalLLMProvider exists but is not auto-selected in config default; developer must set real key or change LLM_PROVIDER=local).
- _pending_confirmations / esume_agent_execution human-approval flow is NOT wired — execute_task never creates confirmation futures, so the frontend authorization overlay is dead code.
- roadcast_hardware_metrics() 2s loop has no per-iteration error recovery — a single psutil/DB failure silently kills the loop's broadcasting for that cycle.
- WebSocket ctive_connections list has no cleanup mechanism beyond emove() on disconnect; no heartbeat/ping to detect stale connections.
- Two VoiceEngine instances exist: one created in main.py lifespan (global_voice_engine), one in VoiceAgent.__init__ (self.engine). Redundant; voice state may be inconsistent.
- global_wake_word referenced in roadcast_hardware_metrics() via globals() check — fragile pattern; if lifespans' global assignment order changes, runtime error.
- CORS llow_origins=["*"] — open to any origin; adjust for production.
- No rate limiting on admin endpoints or WebSocket.
- capture_active_window() in ision/screen.py uses pygetwindow which may fail if no window is actively focused.
- database/database.py shared sqlite3.connect(DB_PATH, check_same_thread=False) across wake-word thread, WS event loop, and planner agents — latent race conditions possible (no explicit locking beyond _execute_with_retry retry-on-locked).
- etrieve_semantic_memories() does full-table scan + Python cosine similarity — O(n) with no indexes; will be slow as memory table grows.
- LocalLLMProvider attempts Ollama at http://localhost:11434; if Ollama not installed, falls back to a keyword-mock engine that only matches a few hardcoded phrases — effectively a very limited offline mode.
- ElevenLabsTTSProvider requires ELEVENLABS_API_KEY; default TTS_PROVIDER=pyttsx3 means ElevenLabs is not used unless explicitly configured.
- 	est_operator_mode.py tests a "safety layer" (pending_confirmation, submit_form blocking, confirmed status) that does NOT exist in current executor.py — these tests will fail/ error against current code.
- 	est_e2e_agents.py and 	est_operator_mode.py rely on code paths (safety layer confirmation, orchestrator?supervisor?browser routing) that are partially or fully unimplemented in the current executor/orchestrator.


### 2.2 ackend/core/config.py — Settings & Environment

**File path:** ackend/core/config.py

**Responsibility:** Loads environment variables from .env via python-dotenv, provides the Settings class with all configuration for Alchemist OS, and validates critical settings at module import time.

**Important classes:** Settings.

**Important functions:** None (mostly class attributes and module-level instantiation).

**Class Settings fields:**
- PROJECT_NAME: str = "Alchemist AI" — project name string.
- GROQ_API_KEY: str = os.getenv("GROQ_API_KEY", "") — Groq API key. **Critical**: settings.validate() raises ValueError if empty.
- ELEVENLABS_API_KEY: str = os.getenv("ELEVENLABS_API_KEY", "") — ElevenLabs API key for TTS.
- LOG_LEVEL: str = os.getenv("LOG_LEVEL", "INFO") — logging level string, resolved via getattr(logging, ...).
- FRONTEND_URL: str = os.getenv("FRONTEND_URL", "http://localhost:3000") — frontend URL for CORS.
- BASE_DIR: str = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__)))) — three-levels-up from config.py = repo root.
- DATA_DIR: str = os.path.join(BASE_DIR, "data") — path to data/ directory.
- LOGS_DIR: str = os.path.join(BASE_DIR, "logs") — path to logs/ directory.
- SCREENSHOTS_DIR: str = os.path.join(BASE_DIR, "screenshots") — path to screenshots/ directory.
- DATABASE_PATH: str = os.getenv("DATABASE_PATH", os.path.join(DATA_DIR, "memory.db")) — default data/memory.db.
- WAKE_WORD_TIMEOUT: float = float(os.getenv("WAKE_WORD_TIMEOUT", "15.0")) — wake word listening timeout in seconds.
- LLM_PROVIDER: str = os.getenv("LLM_PROVIDER", "groq") — selects LLM provider: groq or local.
- STT_PROVIDER: str = os.getenv("STT_PROVIDER", "google") — selects STT provider: google or whisper.
- TTS_PROVIDER: str = os.getenv("TTS_PROVIDER", "pyttsx3") — selects TTS provider: pyttsx3, edge_tts, or elevenlabs.
- API_KEY: str = os.getenv("API_KEY", "alchemist_default_secret") — default API key for WebSocket auth.

**Validation (Settings.validate()):**
- Raises ValueError("CRITICAL: GROQ_API_KEY environment variable is missing!") if self.GROQ_API_KEY is empty string.
- If self.API_KEY == "alchemist_default_secret" and os.getenv("NODE_ENV") == "production", emits a logging.warning that using the default API key in production is highly insecure.

**Module-level instantiation:**
- settings = Settings() — created at module import time.
- settings.validate() — runs immediately, may crash app if GROQ_API_KEY not set.

**Dependencies:**
- os, dotenv.load_dotenv().
- .env file in repo root (not tracked by git per .gitignore).

**Internal execution flow:**
1. config.py is imported early in main.py (line 14: rom core.config import settings).
2. load_dotenv() loads .env values into os.environ.
3. Settings class reads os.getenv() for each config variable with defaults.
4. settings.validate() runs — if GROQ_API_KEY missing ? ValueError ? FastAPI app never starts.
5. Module-level settings = Settings() triggers validation immediately.

**Connections with other modules:**
- Imported by ackend/main.py line 14: rom core.config import settings.
- BASE_DIR used by core.logger.py to locate log files.
- DATA_DIR, LOGS_DIR, SCREENSHOTS_DIR used by core.logger.py, ision/screen.py, 	ools/file_agent.py, 	ools/actions.py.
- DATABASE_PATH used by ackend/database/database.py (MemoryManager.__init__).
- LOG_LEVEL used by core.logger.py (setup_logging()).
- ELEVENLABS_API_KEY used by core.providers.py (ElevenLabsTTSProvider).
- LLM_PROVIDER, STT_PROVIDER, TTS_PROVIDER used by core.providers.py (ProviderManager.get_*_provider()).
- API_KEY used by ackend/main.py WebSocket endpoint for auth validation.

**Important implementation decisions:**
- alidate() runs at module import — this is a **hard requirement**: the application will not start without a valid GROQ_API_KEY. This is a design choice that enforces API key presence but makes local development difficult if the key is omitted or set to a placeholder.
- BASE_DIR computed as three levels up from config.py — this assumes config.py is always at ackend/core/config.py. If the file is moved, the path computation breaks.
- API_KEY default is "alchemist_default_secret" — a hardcoded default that is insecure for production but convenient for development. The alidate() method warns if this default is used in NODE_ENV=production.
- All dir paths (DATA_DIR, LOGS_DIR, SCREENSHOTS_DIR) are auto-created via os.makedirs(..., exist_ok=True) at Settings instantiation — ensures directories exist before any code tries to write to them.
- NODE_ENV check for production warning: os.getenv("NODE_ENV") — this is non-standard; typically FLASK_ENV or ENV is used. This appears to be a custom convention for this project.

**Known limitations and potential bugs:**
- GROQ_API_KEY missing at import **crashes the entire application** with ValueError. No graceful degradation; developer must set the env var or change LLM_PROVIDER=local (but LocalLLMProvider requires Ollama running locally, which may not be available).
- development.env sets GROQ_API_KEY=test_key_here which is not a valid key — if a developer runs python backend/main.py from the repo root with this .env-equivalent, the app will crash immediately. The production.env sets GROQ_API_KEY=replace_me which similarly won't work.
- NODE_ENV usage is non-standard; if set to "production" with default API_KEY, a warning is emitted but the app still runs (the warning is not an error).
- No configuration validation for STT_PROVIDER or TTS_PROVIDER beyond default values; unknown values fall back via ProviderManager with a warning log.
- Settings class has no way to reload config without restarting the process; .env changes require process restart.


### 2.3 ackend/core/logger.py — Logging Configuration

**File path:** ackend/core/logger.py

**Responsibility:** Configures the root application logging system with rotating file handlers, a specialized DatabaseErrorHandler that writes error logs to SQLite, and specialized AlchemistAction logger for tool execution logging. Ensures structured, persistent logging across all subsystems.

**Important functions:** setup_logging().

**setup_logging() flow:**
1. Determines log_dir = os.path.join(settings.BASE_DIR, "logs") and creates it via os.makedirs(..., exist_ok=True).
2. Creates a Formatter with pattern "%(asctime)s - %(name)s - %(levelname)s - %(message)s".
3. Creates three RotatingFileHandler instances:
   - error_handler: level ERROR, filename errors.log, max 5MB, 3 backups.
   - ction_handler: level INFO, filename ctions.log, max 5MB, 3 backups (for tool execution logging).
   - system_handler: level INFO, filename system.log, max 5MB, 3 backups.
4. Creates a console_handler: StreamHandler for stdout, level INFO.
5. Gets the oot_logger and sets its level to settings.LOG_LEVEL.upper() (default INFO).
6. **Removes existing handlers** if oot_logger.hasHandlers() to avoid duplicates on re-import.
7. Creates a custom DatabaseErrorHandler logging handler:
   - Emits only if ecord.levelno >= logging.ERROR.
   - Imports memory_manager from database.database and 	raceback locally to avoid circular imports at module load time.
   - Extracts exception type name and full stack trace from ecord.exc_info.
   - Extracts component name and request context from the log record.
   - **Guards against recursive logging**: if component != "AlchemistMemory" before calling memory_manager.save_error_log().
   - Wraps the entire emit() in 	ry/except — any failure writing to DB is silently caught (except Exception: pass).
8. Creates an ction_logger = logging.getLogger("AlchemistAction"):
   - Adds the ction_handler (rotating file for tool actions).
   - Sets ction_logger.propagate = False to prevent double-root logging.
   - Additionally adds error_handler, console_handler, and db_handler to ction_logger so action logs still appear globally (intentional overlap).
9. Root logger gets added: system_handler, console_handler, error_handler, and db_handler (DatabaseErrorHandler).
10. All handlers use the same formatter for consistency.

**Dependencies:**
- logging, os from stdlib.
- logging.handlers.RotatingFileHandler.
- core.config (settings) — for settings.BASE_DIR, settings.LOG_LEVEL.
- database.database (memory_manager) — imported lazily inside DatabaseErrorHandler.emit() to avoid circular import at module load time.

**Internal execution flow:**
1. main.py imports rom core.logger import setup_logging (line 14) and calls setup_logging() (line 15) during FastAPI app startup (inside lifespan, before any requests).
2. setup_logging() configures the root logger and all handlers.
3. Throughout the codebase, logger = logging.getLogger("LoggerName") creates specialized loggers (e.g., "AlchemistBackend", "AlchemistMemory", "AlchemistAction", "AlchemistPlanner", "AlchemistTools", "AlchemistVoice", "AlchemistWakeWord", "TaskOrchestrator", "AgentExecutor").
4. Log messages are emitted via logger.info(), logger.warning(), logger.error(), logger.exception().
5. AlchemistAction logger is used in tools modules (	ools/actions.py, 	ools/browser_agent.py, etc.) via logger = logging.getLogger("AlchemistAction"); these logs go to ctions.log file AND also propagate to root handlers (since ction_logger adds all four handlers individually despite propagate=False).
6. When any Python module logs an ERROR, the custom DatabaseErrorHandler.emit() catches it and attempts to save the exception type, stack trace, component name, and request context into the error_logs SQLite table via memory_manager.save_error_log().
7. Log files (errors.log, ctions.log, system.log) are rotated at 5MB with 3 backups kept.

**Connections with other modules:**
- core.config (settings.BASE_DIR, settings.LOG_LEVEL) — for log directory path and log level.
- database.database (memory_manager) — lazily imported in DatabaseErrorHandler.emit() to write error logs to SQLite error_logs table.
- All backend modules — each creates their own logger = logging.getLogger("X") instance.
- Frontend does not directly interact with this logger (it's Python-only), but WS metrics_update and hardware_metrics data originates from backend logs/measurements.

**Important implementation decisions:**
- DatabaseErrorHandler imports memory_manager inside emit() method body, not at module top — this avoids a potential circular import since database.database imports 	ools.registry at its module bottom, and if 	ools.registry or other imported modules also tried to log during their initialization, a circular dependency could occur. The lazy import is a safe pattern.
- ction_logger.propagate = False but then manually adds all root handlers — this is intentionally redundant to ensure AlchemistAction logs always appear in all output destinations (file + console + DB), regardless of logger hierarchy.
- Three separate rotating file handlers for errors, actions, and system logs — this provides logical separation of concerns but means three file I/O operations per log event (though RotatingFileHandler is efficient).
- setup_logging() is called once in main.py lifespan; if the module is re-imported (e.g., in tests), the if root_logger.hasHandlers(): root_logger.handlers.clear() guard prevents duplicate handlers.
- Log format "%(asctime)s - %(name)s - %(levelname)s - %(message)s" includes timestamp, logger name, level, and message — good for structured parsing but adds slight overhead.

**Known limitations and potential bugs:**
- DatabaseErrorHandler imports memory_manager inside emit() — if memory_manager itself triggers logging during its initialization (unlikely but possible in edge cases), this could cause recursion or import errors. The 	ry/except Exception: pass inside emit() mitigates this, but silently fails to log the original error if the DB write itself fails.
- Three separate log files mean developers must check all three to get the full picture; no single file contains the complete log history.
- ction_logger.propagate = False combined with manual handler addition is confusing and could be simplified — the intent seems to be "force all output destinations" but the pattern is non-standard and could lead to subtle logging configuration issues.
- No log aggregation or central correlation ID — log entries from a single request/execution span may be spread across system.log, ctions.log, errors.log, and the error_logs SQLite table, making it difficult to trace a complete execution flow without manually joining data.
- No log level filtering per subsystem — all loggers output to the same root handlers at the configured root level. If root level is INFO, DEBUG messages from any subsystem are suppressed.
- No log rotation size/configuration beyond the hardcoded 5MB/3backups in RotatingFileHandler — if the system runs 24/7, these files will eventually fill disk space unless manually managed or the rotation is handled by an external process (e.g., logrotate).


### 2.4 ackend/core/providers.py — LLM/STT/TTS Abstractions

**File path:** ackend/core/providers.py

**Responsibility:** Provides abstract base classes and concrete implementations for the three core AI provider types: LLM (Large Language Model), STT (Speech-To-Text), and TTS (Text-To-Speech). Includes a ProviderManager factory that selects the appropriate concrete implementation based on settings environment variables. Guarantees the system never crashes when external services are unavailable by providing offline fallback engines.

**Base classes:**
- BaseLLMProvider — abstract with generate_completion(messages, response_format=None) -> str.
- BaseSTTProvider — abstract with ecognize(audio, recognizer) -> str.
- BaseTTSProvider — abstract with speak(text) -> None.

**LLM Provider Implementations:**

1. **GroqLLMProvider** — the default/primary provider.
   - **File scope:** Imports Groq client from groq package at __init__.
   - **__init__():** self.client = Groq(api_key=settings.GROQ_API_KEY) — uses the GROQ_API_KEY from config.
   - **generate_completion(messages, response_format=None):** Calls self.client.chat.completions.create(model="llama-3.3-70b-versatile", messages=messages, **kwargs if response_format) and returns esponse.choices[0].message.content.
   - **Dependencies:** groq package, valid GROQ_API_KEY.
   - **Used by:** TaskPlanner.process_request(), VisionAnalyzer._analyze_image(), ProviderManager.get_llm_provider().

2. **LocalLLMProvider** — offline fallback.
   - **Purpose:** Connects to a local Ollama server (http://localhost:11434/api/chat) or falls back to a keyword-mock engine.
   - **__init__():** Stores ollama_url = "http://localhost:11434/api/chat", imports urllib.request.
   - **generate_completion(messages, response_format=None):** POSTs JSON payload to Ollama endpoint. If successful, returns es["message"]["content"]. If Ollama is offline or request fails (any exception including timeout), logs warning and calls _mock_offline_completion().
   - **_mock_offline_completion(messages, response_format):** Keyword-mapper engine. Analyzes the **last** user message in the reversed messages list for standard queries ("open google", "open youtube", "open notepad", "screenshot", "time"/"date") and returns a canned JSON response with goal, steps, and 	hought. If no match, returns a message saying offline mode can't match the query.
   - **Dependencies:** Internet to reach Ollama OR none (fully offline keyword mode). No groq package needed.
   - **Used by:** ProviderManager.get_llm_provider() when LLM_PROVIDER=local.

3. **ProviderManager (static factory):**
   - **get_llm_provider():** Reads settings.LLM_PROVIDER.lower():
     - "groq" ? returns GroqLLMProvider().
     - "local" ? returns LocalLLMProvider().
     - else ? logs warning, returns GroqLLMProvider() (default to Groq).
   - **get_stt_provider():** Reads settings.STT_PROVIDER.lower():
     - "google" ? returns GoogleSTTProvider().
     - "whisper" ? returns LocalWhisperSTTProvider().
     - else ? logs warning, returns GoogleSTTProvider().
   - **get_tts_provider():** Reads settings.TTS_PROVIDER.lower():
     - "pyttsx3" ? returns Pyttsx3TTSProvider().
     - "edge_tts" ? returns EdgeTTSProvider().
     - "elevenlabs" ? returns ElevenLabsTTSProvider().
     - else ? logs warning, returns Pyttsx3TTSProvider().

**STT Provider Implementations:**

1. **GoogleSTTProvider** — default, online.
   - **ecognize(audio, recognizer):** Calls ecognizer.recognize_google(audio) — Google Web Speech API.
   - **Dependencies:** Internet access, speech_recognition package with Google language model.
   - **Used by:** Default STT path in WakeWordSystem.

2. **LocalWhisperSTTProvider** — offline, local Whisper.
   - **__init__():** Attempts to import aster_whisper.WhisperModel("base", device="cpu", compute_type="int8"). If that fails, tries whisper.WhisperModel("base"). If both fail, logs warning and self.model stays None.
   - **ecognize(audio, recognizer):** If self.model is set:
     - Writes audio to temp file data/temp_stt.wav.
     - Tries self.model.transcribe(temp_file) (faster_whisper) or self.model.transcribe(temp_file) (openai-whisper).
     - Strips temp file after.
     - Returns transcribed text.
   - **Fallback:** If model not available or transcription fails, falls back to ecognizer.recognize_sphinx(audio) (Pocketsphinx) or ecognizer.recognize_google(audio).
   - **Dependencies:** aster-whisper or openai-whisper packages + model files, or pocketsphinx; CPU only (no GPU acceleration configured).
   - **Used by:** ProviderManager.get_stt_provider() when STT_PROVIDER=whisper.

**TTS Provider Implementations:**

1. **Pyttsx3TTSProvider** — default, offline.
   - **__init__():** Initializes pyttsx3 engine, sets rate to 170, searches for a "Zira" or female voice and sets it.
   - **speak(text):** 
     - Writes text to temp WAV file data/response.wav via self.tts_engine.save_to_file(text, filename).
     - Calls self.tts_engine.runAndWait() (blocking).
     - Loads file into pygame.mixer.music, plays it in a while pygame.mixer.music.get_busy(): time.sleep(0.1) loop.
     - Unloads pygame music after playback finishes.
   - **Dependencies:** pyttsx3 package, a TTS voice installed on the OS (usually default on Windows).
   - **Used by:** Default TTS path (TTS_PROVIDER=pyttsx3).

2. **EdgeTTSProvider** — free online (Microsoft Edge).
   - **__init__():** Tries import edge_tts; if missing, sets self.has_edge = False and creates a Pyttsx3TTSProvider() fallback.
   - **speak(text):** If 
ot self.has_edge, delegates to self.fallback.speak(text). Otherwise, runs async communicate = self.edge_tts.Communicate(text, "en-US-EmmaMultilingualNeural"); await communicate.save(filename) synchronously via loop = asyncio.new_event_loop(); loop.run_until_complete(generate()); loop.close(). Then loads + plays via pygame.mixer same as Pyttsx3.
   - **Error handling:** If EdgeTTS fails (except Exception), logs error, sets self.fallback = Pyttsx3TTSProvider(), and calls self.fallback.speak(text).
   - **Dependencies:** edge-tts package, internet access.
   - **Used by:** ProviderManager.get_tts_provider() when TTS_PROVIDER=edge_tts; fallback when elevenlabs key missing.

3. **ElevenLabsTTSProvider** — premium online.
   - **__init__():** Reads self.api_key = settings.ELEVENLABS_API_KEY. If empty, warns and creates EdgeTTSProvider() fallback. Otherwise imports rom elevenlabs.client import ElevenLabs and creates self.client.
   - **speak(text):** If 
ot hasattr(self, 'client'), delegates to fallback. Otherwise calls self.client.generate(text=text, voice="Rachel", model="eleven_monolingual_v1"), writes chunks to data/response.wav, plays via pygame.mixer same as others.
   - **Error handling:** On any exception, logs error, sets self.fallback = EdgeTTSProvider(), calls self.fallback.speak(text).
   - **Dependencies:** elevenlabs package + valid ELEVENLABS_API_KEY env var.
   - **Used by:** ProviderManager.get_tts_provider() when TTS_PROVIDER=elevenlabs; otherwise fallback chain.

**Internal execution flow:**
1. Module loaded once at startup.
2. ProviderManager.get_llm_provider(), get_stt_provider(), get_tts_provider() are called during subsystem initialization (lifespan in main.py, and in respective component inits: VoiceEngine.__init__, WakeWordSystem.__init__, TaskPlanner.__init__).
3. The selected provider instance is stored as an attribute and used for all subsequent completions/recognitions/speech.

**Connections with other modules:**
- settings (core.config) — reads LLM_PROVIDER, STT_PROVIDER, TTS_PROVIDER, GROQ_API_KEY, ELEVENLABS_API_KEY.
- VoiceEngine.__init__() (oice/engine.py) — calls ProviderManager.get_tts_provider().
- WakeWordSystem.__init__() (oice/wake_word.py) — calls ProviderManager.get_stt_provider().
- TaskPlanner.__init__() (planner/planner.py) — calls ProviderManager.get_llm_provider().
- VisionAnalyzer._analyze_image() (ision/analyzer.py) — directly instantiates Groq(api_key=settings.GROQ_API_KEY) (not through ProviderManager, bypassing the factory for this specific use case).
- ase.py / ase.py abstractions — the base classes define the interface; all consumers should treat providers as BaseLLMProvider/BaseSTTProvider/BaseTTSProvider type hints.

**Important implementation decisions:**
- **Provider chain:** The ProviderManager factory allows runtime selection of LLM/STT/TTS via environment variables. This is flexible but means the entire behavior of the system is configured at startup — changing providers requires a restart.
- **Default choices:** LLM_PROVIDER=groq (requires API key), STT_PROVIDER=google (free but internet-reliant), TTS_PROVIDER=pyttsx3 (offline, local voices only). These defaults mean the system is designed to work with Groq cloud LLM and local offline TTS/STT by default.
- **Fallback resilience:** Each provider implements a fallback chain. LocalLLMProvider falls back to keyword mock. EdgeTTSProvider falls back to Pyttsx3TTSProvider. ElevenLabsTTSProvider falls back to EdgeTTSProvider. LocalWhisperSTTProvider falls back to Sphinx/Google. This ensures the system never crashes completely when a service is unavailable — it degrades gracefully.
- **LocalLLMProvider._mock_offline_completion()** is a deliberate "last resort" — it doesn't actually call an LLM; it just maps keywords to canned tool steps. This means if the system is completely offline and the user says something unrecognized, the "LLM" response is a canned message, not a thoughtful response.
- **ElevenLabsTTSProvider** checks settings.ELEVENLABS_API_KEY at instantiation. The default env has placeholder values, so unless a real key is set, this provider will always fall back to EdgeTTSProvider or Pyttsx3TTSProvider.
- **STT audio handling:** LocalWhisperSTTProvider.recognize() writes audio to a temp file (data/temp_stt.wav) and runs transcription on it. This is necessary because Whisper models operate on file paths, not raw audio data. The temp file is cleaned up after use (	ry: os.remove(temp_file) except Exception: pass).
- **pygame.mixer integration:** All TTS providers ultimately play audio through pygame.mixer.music using the same load()/play()/while get_busy() / unload() pattern. This means only one TTS audio can play at a time; concurrent TTS calls will block or overwrite each other.
- **VoiceEngine** (oice/engine.py) wraps the TTS provider: VoiceEngine.speak() ? self.tts_provider.speak(text). It also has VoiceEngine.interrupt() which stops pygame.mixer.music. This is the only interrupt mechanism for ongoing TTS.

**Known limitations and potential bugs:**
- GroqLLMProvider requires valid GROQ_API_KEY; if the key is invalid or expired, the groq.Client() constructor may not raise immediately but the API call will fail with 401/429 at runtime. The Settings.validate() only checks for empty string, not key validity.
- LocalWhisperSTTProvider requires aster-whisper or whisper packages + a ase model. If neither is installed, it silently falls back to ecognizer.recognize_sphinx() or ecognizer.recognize_google() — but Sphinx may not have the necessary acoustic models installed, and Google requires internet.
- EdgeTTSProvider runs async generate() synchronously via syncio.new_event_loop() / loop.run_until_complete() — this is an anti-pattern and can cause event loop conflicts if called from an already-running async context (e.g., within the FastAPI lifespan or WebSocket handler).
- ElevenLabsTTSProvider will always fall back if ELEVENLABS_API_KEY is not set. The .env.example and development.env have placeholder keys, so ElevenLabs TTS is effectively not the default.
- Pyttsx3TTSProvider.__init__() searches for a "Zira" or female voice; if neither is available on the system (unlikely on Windows but possible on minimal installations), it may use whatever default voice is selected or potentially fail silently.
- No provider health-check or connection testing at startup — the system assumes the configured provider is available. Only failure mode is at first use.
- GroqLLMProvider.generate_completion() hardcodes model="llama-3.3-70b-versatile" — there is no configuration for model selection via settings; the model name is embedded in code.
- ProviderManager.get_*_provider() default fallbacks (e.g., returning GroqLLMProvider() if unknown provider) mask configuration errors; a typo in LLM_PROVIDER silently uses Groq instead of raising an error.
- No provider caching or instance reuse beyond what the factory provides — each call to get_llm_provider() creates a new instance. This could lead to unnecessary resource usage (e.g., new Groq client each time), though in practice these are called once at startup.


### 2.5 ackend/database/database.py — MemoryManager & SQLite

**File path:** ackend/database/database.py

**Responsibility:** The MemoryManager singleton class that owns the Alchemist OS persistent state. Uses a single SQLite database (data/memory.db) with 15 tables to store user profiles, projects, tasks, conversations, long-term memory, agent states, experiences, metrics, and error logs. The singleton pattern means memory_manager = MemoryManager() at module level creates the DB and tables on first import, and all subsystems share this same connection thereafter.

**Important classes:** MemoryManager.

**__init__() flow:**
1. self.conn = sqlite3.connect(DB_PATH, check_same_thread=False) — opens a SQLite connection. check_same_thread=False allows the connection to be used across multiple threads (wake-word thread, WS event loop, planner agents). This is a deliberate trade-off: convenience over strict thread safety.
2. self.cursor = self.conn.cursor() — creates a cursor for executing SQL.
3. self._init_db() — creates all 15 tables if they don't exist, then inserts 2 default projects.
4. _execute_with_retry(func, *args, **kwargs) — internal helper that retries the function up to 5 times if sqlite3.OperationalError contains "database is locked" or "locked". Sleeps 1 second between retries. Raises Exception after 5 failed attempts. This is the primary concurrency safeguard.

**Table schema summary (15 tables):**

| Table | Purpose | Key Columns |
|---|---|---|
| profiles | User profile key-value store | key TEXT PRIMARY KEY, alue TEXT |
| projects | Project catalog | id INTEGER AUTOINCREMENT, 
ame TEXT UNIQUE, description TEXT, status TEXT |
| 	asks | Tasks within projects | id INTEGER AUTOINCREMENT, project_id INTEGER, description TEXT, status TEXT, FOREIGN KEY(project_id) REFERENCES projects(id) |
| conversations | Short-term conversation log (trimmed to 100) | id INTEGER AUTOINCREMENT, 	imestamp DATETIME, ole TEXT, content TEXT |
| long_term_memory | Generic key-value memory | id INTEGER AUTOINCREMENT, key TEXT, alue TEXT, 	imestamp DATETIME |
| gent_tasks | Autonomous agent task tracking | id TEXT PRIMARY KEY (UUID string), goal TEXT, status TEXT, current_step INTEGER DEFAULT 0, steps_json TEXT, created_at DATETIME, completed_at DATETIME |
| gent_experiences | Self-improvement log | id INTEGER AUTOINCREMENT, goal TEXT, plan TEXT, outcome TEXT, success BOOLEAN, execution_time REAL, eflections TEXT, created_at DATETIME |
| user_preferences | User preference rules | id INTEGER AUTOINCREMENT, category TEXT, preference_rule TEXT, created_at DATETIME |
| semantic_memories | Semantic long-term memory (cosine-similarity retrieval) | id INTEGER AUTOINCREMENT, category TEXT, content TEXT, created_at DATETIME |
| gent_execution_logs | Per-step execution audit | id INTEGER AUTOINCREMENT, 	imestamp DATETIME, session_id TEXT, equest TEXT, planner_decision TEXT, selected_tool TEXT, 	ool_args TEXT, execution_result TEXT, execution_duration REAL, success BOOLEAN |
| 	ool_metrics | Tool usage analytics | 	ool_name TEXT PRIMARY KEY, usage_count INTEGER DEFAULT 0, success_rate REAL DEFAULT 0.0, verage_execution_time REAL DEFAULT 0.0, ailure_rate REAL DEFAULT 0.0 |
| error_logs | Error tracking (written by DatabaseErrorHandler) | id INTEGER AUTOINCREMENT, 	imestamp DATETIME, exception_type TEXT, stack_trace TEXT, component TEXT, equest_context TEXT |
| gent_messages | Inter-agent message bus | id INTEGER AUTOINCREMENT, sender TEXT, eceiver TEXT, 	ask_id TEXT, priority TEXT, payload TEXT, 	imestamp DATETIME |
| gent_metrics | Agent lifecycle metrics | gent_name TEXT PRIMARY KEY, ctive_status BOOLEAN DEFAULT 0, last_heartbeat DATETIME, 	ask_count INTEGER DEFAULT 0, ailure_count INTEGER DEFAULT 0, vg_response_time REAL DEFAULT 0.0, etry_count INTEGER DEFAULT 0, delegation_count INTEGER DEFAULT 0 |

**Key methods (selected):**

- save_profile(key, value) — INSERT OR REPLACE INTO profiles.
- get_profile(key) — SELECT value FROM profiles WHERE key=?.
- create_project(name, description) — INSERT INTO projects, checks IntegrityError for duplicates.
- get_active_projects() — SELECT name, description FROM projects WHERE status='active'.
- dd_task(project_name, description) — looks up project ID, INSERT INTO tasks.
- get_tasks(project_name) — looks up project ID, SELECT id, description, status FROM tasks WHERE project_id=?.
- update_agent_task_status(task_id, status) — if status in ['completed','failed'], also sets completed_at=CURRENT_TIMESTAMP.
- update_agent_task_step(task_id, step_index) — UPDATE agent_tasks SET current_step=?.
- get_agent_task(task_id) — full row fetch, returns dict with all columns.
- create_agent_task(goal, steps_json) — generates uuid.uuid4() as task ID, INSERT INTO agent_tasks.
- update_agent_task_step(task_id, step_index) — tracks current execution step.
- save_experience(goal, plan, outcome, success, execution_time, reflections) — inserts into gent_experiences.
- get_similar_experiences(keyword, limit) — cosine-similarity search over goal and eflections columns using tokenization + frequency-dict comparison.
- get_agent_metrics() — SELECT COUNT(*), SUM(CASE WHEN success=1 THEN 1 ELSE 0 END), AVG(execution_time) FROM agent_experiences. Returns {"total_tasks": N, "success_rate": %, "avg_execution_time": sec}.
- save_conversation(role, content) — INSERT INTO conversations, then 	rim_conversations(100) to keep only the 100 most recent.
- 	rim_conversations(keep_limit) — DELETE FROM conversations WHERE id NOT IN (SELECT id FROM conversations ORDER BY id DESC LIMIT keep_limit).
- get_recent_conversations(limit) — SELECT role, content FROM conversations ORDER BY id DESC LIMIT ?, returns reversed (chronological) rows.
- save_memory(key, value) — INSERT INTO long_term_memory.
- get_memory(key) — SELECT value FROM long_term_memory WHERE key=? ORDER BY id DESC LIMIT 1.
- save_semantic_memory(category, content) — INSERT INTO semantic_memories.
- etrieve_semantic_memories(query, limit) — **full-table scan + Python cosine similarity**. Tokenizes all content + query, computes dot product / magnitudes. Returns top limit matches with similarity > 0.0. If no semantic matches found, falls back to simple ny(q in content.lower() for q in query_tokens) check with 0.1 similarity.
- save_error_log(exception_type, stack_trace, component, request_context) — INSERT INTO error_logs.
- get_execution_logs(limit) — SELECT ... FROM agent_execution_logs ORDER BY id DESC LIMIT ?.
- get_tool_metrics() — SELECT tool_name, usage_count, success_rate, average_execution_time, failure_rate FROM tool_metrics ORDER BY usage_count DESC.
- get_error_logs(limit) — SELECT ... FROM error_logs ORDER BY id DESC LIMIT ?.
- save_preference(category, preference_rule) — INSERT INTO user_preferences.
- get_all_preferences() — SELECT category, preference_rule FROM user_preferences ORDER BY created_at ASC.
- show_successful_workflows() — top 5 success=1 experiences.
- show_failed_tasks() — top 5 success=0 experiences.
- save_profile, get_profile, create_project, etc. all use _execute_with_retry() for DB lock handling.

**Dependencies:**
- sqlite3 from stdlib.
- os (for os.path.join in DB_PATH resolution, though DB_PATH = settings.DATABASE_PATH is used directly).
- json (for parsing steps_json, tool args).
- logging (module-level logger = logging.getLogger("AlchemistMemory")).
- core.config (settings) — for settings.DATABASE_PATH.
- datetime (for DATETIME DEFAULT CURRENT_TIMESTAMP columns, datetime.now() in Python code).
- 	ools.registry — imported at module bottom: rom tools.registry import registry; registers memory functions as callable tools (create_project, dd_task, get_tasks, update_task_status, delete_task, save_preference, get_all_preferences, get_agent_metrics, show_successful_workflows, show_failed_tasks, get_profile, save_profile, get_memory, save_memory, save_semantic_memory, etrieve_semantic_memories).
- core.logger — uses logger = logging.getLogger("AlchemistMemory").

**Internal execution flow:**
1. Module-level: memory_manager = MemoryManager() — this creates the SQLite database file at data/memory.db and executes _init_db(), which creates all 15 tables and inserts 2 default projects ('Alchemist OS Tasks' and 'Alchemist AI: Test Project').
2. After MemoryManager creation, the module executes rom tools.registry import registry and registers 15+ memory functions as callable tools (e.g., egistry.register("create_project", memory_manager.create_project), etc.). This means memory operations can be invoked via the tool registry (egistry.execute("create_project", ...)) — a convenience for the agent orchestration layer.
3. All CRUD methods use self._execute_with_retry(self.cursor.execute, ..., (params),) + self._execute_with_retry(self.conn.commit) for write operations.
4. Read operations typically use self._execute_with_retry(self.cursor.execute, ...) but do NOT always commit (reads don't need commit, but some methods like get_profile still call it — see individual methods).
5. _execute_with_retry retries 5x on "database is locked" with 1s sleep. After 5 failures, raises Exception.
6. The singleton memory_manager is imported/used by: core.logger (DBErrorHandler), gents/base_agent.py (metrics updates), gents/registry.py (health checks via agent_metrics), planner/planner.py (context injection, conversation management), executor/executor.py (task creation + experience logging), orchestration/orchestrator.py (task status queries), oice/wake_word.py (state broadcast), main.py (metrics broadcast), and many tool modules indirectly.

**Connections with other modules:**
- Imported as rom database.database import memory_manager in main.py and many other modules.
- core.logger — DatabaseErrorHandler writes error logs to error_logs table via memory_manager.save_error_log().
- gents/base_agent.py — _update_metrics() writes/updates gent_metrics table row for the calling agent.
- gents/registry.py — health_check() reads from gent_metrics table.
- planner/planner.py — _build_context_prompt(), save_conversation(), 	rim_conversations(), get_recent_conversations(), get_similar_experiences(), save_experience(), get_agent_metrics(), save_semantic_memory(), etrieve_semantic_memories().
- executor/executor.py — execute_task() calls memory_manager.create_agent_task(), update_agent_task_status(), update_agent_task_step(), save_experience(), save_conversation(). esume_agent_execution() calls memory_manager.update_agent_task_status().
- orchestration/orchestrator.py — get_task_status() calls memory_manager.get_agent_task().
- oice/wake_word.py — set_state() broadcasts status_update via memory_manager? No, it uses roadcast_func but also accesses global_wake_word.state.
- 	ools/file_agent.py — alidate_path() uses os.path.abspath and directory checks, not directly memory_manager.
- 	ools/actions.py — some tool functions (e.g., dd_note, ead_notes) write to local JSON/TXT files, not the SQLite DB.
- main.py lifespan — imports database.database to ensure memory_manager is initialized.
- scripts/backup.py, scripts/migrate.py, scripts/restore.py — operate on data/memory.db directly.

**Important implementation decisions:**
- check_same_thread=False is a deliberate choice to allow the shared memory_manager to be used across the wake-word daemon thread, the FastAPI/WebSocket event loop, and any agent threads. The trade-off is that SQLite's internal locking mechanism must be used to prevent corruption; the _execute_with_retry() 5-retry/1s-sleep pattern handles the most common "database is locked" scenario but is not foolproof. If two threads write simultaneously without proper coordination, corruption or data loss is possible.
- _init_db() inserts 2 default projects at module import time: 'Alchemist OS Tasks' (default project) and 'Alchemist AI: Test Project' (test/demo project). These are INSERT OR IGNORE, so re-importing the module is safe (duplicates are skipped).
- conversations table is trimmed to 100 entries via 	rim_conversations(100) on every save_conversation(). This is a hard limit; older conversations are permanently deleted.
- semantic_memories retrieval (etrieve_semantic_memories()) does a **full table scan** in Python (no SQL LIKE or FTS — full-text search). This is O(n) in the number of records and becomes slow as the table grows. No indexes are defined on content or category beyond the implicit id PK. For a production system with many semantic memories, this would need to be replaced with a vector database or SQL FTS/index.
- gent_metrics uses gent_name TEXT PRIMARY KEY — this means each agent name must be unique globally. The 7 registered agents (planner_agent, browser_agent, system_agent, memory_agent, voice_agent, supervisor_agent) each have unique names, so this works. However, if code adds agents with duplicate names, it will overwrite the existing metrics row (INSERT OR REPLACE implied by the primary key).
- 	ool_metrics uses 	ool_name TEXT PRIMARY KEY — same uniqueness constraint. All registered tool names (from 	ools/ modules plus memory functions) must be unique; they are by construction.
- error_logs has no size limit — it grows indefinitely. Combined with the lack of automatic cleanup, this could fill disk space over long-running 24/7 operations.
- long_term_memory is a simple key-value store with ORDER BY id DESC LIMIT 1 for retrieval — returns the most recently inserted value for a given key, not necessarily the most "semantically" relevant.
- No migration system active at runtime — the _init_db() method uses CREATE TABLE IF NOT EXISTS, so if the schema changes (new columns, new tables), the existing database is not upgraded. The migrate.py script exists but is not called automatically; it's a manual CLI tool.
- 	asks table has a FOREIGN KEY(project_id) REFERENCES projects(id) constraint, but SQLite does not enforce foreign keys by default (requires PRAGMA foreign_keys = ON). The code does not appear to enable this, so the FK constraint is effectively advisory only.

**Known limitations and potential bugs:**
- Shared sqlite3.Connection with check_same_thread=False across multiple threads (wake-word, WS loop, agent processes) is a latent concurrency bug. SQLite has its own coarse-grained locking, but the _execute_with_retry() 5-retry/1s-sleep pattern is a best-effort workaround. Real concurrency issues (write interleaving, lost updates) can still occur, especially in the gent_experiences and 	ool_metrics update paths where read-then-write patterns exist without explicit transaction isolation.
- etrieve_semantic_memories() full-table scan + Python cosine similarity will be slow if semantic_memories grows beyond a few dozen records. No indexes, no limit on record count. For a system designed for long-term operation, this is a performance concern.
- conversations trim to 100 is aggressive — if the system runs for months/years with high conversation volume, historical context is silently discarded. No archive/export mechanism is built in.
- gent_metrics primary key on gent_name means if an agent is re-registered with the same name (possible in test scenarios), the old metrics row is silently overwritten via INSERT OR REPLACE behavior of the primary key.
- 	ool_metrics primary key on 	ool_name similarly means re-registering a tool with the same name overwrites usage analytics.
- error_logs grows without bound — no cleanup, no TTL, no max-size configuration. In a 24/7 deployment, this could exhaust disk space.
- _execute_with_retry() retries only on "database is locked" errors. Other sqlite3.Error subclasses (e.g., constraint violations, syntax errors) are NOT retried; they propagate up. If a non-lock error occurs, the retry loop is skipped entirely (the except sqlite3.OperationalError branch only matches locked errors; all other errors re-raise immediately via aise e).
- No backup or restore mechanism is integrated into the running system — ackup.py and estore.py are standalone scripts, not automatic features. Database corruption or loss would require manual intervention.
- datetime.now() used in multiple places for timestamps — if the system clock is adjusted (NTP sync, manual change), timestamp ordering in the database may become inconsistent.
- long_term_memory get_memory() uses ORDER BY id DESC LIMIT 1 — this returns the most recently inserted value, which may not be the intended value if the same key was saved multiple times with different values. There's no "versioning" or "best value" logic.
- save_profile() uses INSERT OR REPLACE — this deletes the old row and inserts a new one, which could lose associated rowid indices or triggers if they existed.


### 2.6 ackend/planner/planner.py — TaskPlanner

**File path:** ackend/planner/planner.py

**Responsibility:** The TaskPlanner class is the core reasoning engine of Alchemist OS. It takes natural language user requests, enriches them with context from the user's profile, projects, conversation history, preferences, and past experiences, then delegates to a Groq LLM to produce a JSON plan consisting of a goal and a sequence of steps (each step specifying a 	ool and rgs). It also handles execution, experience logging, and background memory extraction.

**Important classes:** TaskPlanner.

**Important functions:**

1. **parse_first_json_object(text)** — low-level JSON extraction.
   - Finds the first { in text, then tracks brace depth while handling escape sequences and string boundaries.
   - When brace depth returns to 0, extracts the substring from first { to current }, parses with json.loads(), returns the dict.
   - If braces never match, raises json.JSONDecodeError.
   - **Used as a fallback** when other JSON extraction methods fail.

2. **extract_and_parse_json(text)** — primary JSON extraction (tries multiple strategies in order):
   - Tries direct json.loads() on stripped text.
   - If that fails, strips markdown code blocks (`json`, `).
   - Tries json.loads() again on cleaned text.
   - If still fails, calls parse_first_json_object() (bracket-matching fallback).
   - If that also fails, uses e.search(r'(\{.*\})', text, re.DOTALL) to find a JSON-like substring.
   - If all else fails, raises json.JSONDecodeError with the accumulated error message.
   - **This is the main JSON parser** used throughout the planner and executor.

3. **TaskPlanner.__init__():**
   - rom core.providers import ProviderManager; self.llm_provider = ProviderManager.get_llm_provider().
   - Defines self.base_system_prompt — a very long string that is the system prompt fed to the LLM. It lists all 100+ available tools (search_google, open_website, browser actions, file ops, computer control, vision, memory ops, etc.) and strict output format requirements:
     - Output MUST be a JSON object with { "goal": "...", "steps": [{"tool": "...", "args": {...}}] }.
     - CRITICAL: tool field MUST be exact name, no parentheses; arguments go in rgs object.
     - For user preference/name questions: MUST use get_profile or get_memory instead of general knowledge.
     - If no tools needed: return {"goal": "respond", "steps": [], "thought": "..."}.
   - **_build_context_prompt(user_text)** — builds the full prompt by combining the ase_system_prompt with injected context from memory:
     - User profile (name via memory_manager.get_profile("name")).
     - Active projects + tasks underneath each.
     - Recent conversation history (last 5 via get_recent_conversations(5)).
     - User preferences (via get_all_preferences()).
     - Past experiences (keyword extraction: longest word > 4 chars; queries get_similar_experiences(keyword, limit=2)).
     - Returns ase_system_prompt + "\n" + context.

4. **sync process_request(user_text, broadcast_func)** — the main entry point.
   - Saves user message via memory_manager.save_conversation("user", user_text).
   - Builds dynamic prompt via self._build_context_prompt(user_text).
   - Retrieves recent conversation history (last 10 messages via get_recent_conversations(10)).
   - Constructs messages array: [{"role": "system", "content": dynamic_prompt}] + history messages + current user message (avoiding duplicates).
   - Calls self.llm_provider.generate_completion(messages, response_format={"type": "json_object"}).
   - Logs the raw LLM reply.
   - **Parses the reply** via extract_and_parse_json(reply).
   - Extracts goal, steps from parsed data.
   - **If no steps**: extracts 	hought, saves assistant thought via save_conversation("assistant", thought), spawns _extract_memory_background() (a 2nd LLM call for memory extraction), broadcasts chat_message + status_update to frontend, returns the thought.
   - **If steps exist**:
     - Serializes steps to JSON (steps_json = json.dumps(steps)).
     - Creates agent task via memory_manager.create_agent_task(goal, steps_json).
     - Broadcasts plan_created to frontend ({"type": "plan_created", "task_id": task_id, "goal": goal, "steps": steps}).
     - Dynamically imports AgentExecutor from executor.executor.
     - Creates AgentExecutor(broadcast_func=broadcast_func) and **awaits** executor.execute_task(task_id).
     - Saves assistant final result via save_conversation("assistant", final_result).
     - Spawns _extract_memory_background(user_text, final_result) (same as above).
     - Broadcasts chat_message (assistant) + status_update (idle) to frontend.
     - Returns inal_result.
   - **json.JSONDecodeError catch**: if parsing fails, treats entire reply as a conversational thought, saves it, broadcasts, returns fallback message.
   - **Outer except Exception**: catches any other error (LLM failure, etc.), logs it, broadcasts error message, returns "Sorry, I encountered an error while connecting to the AI."

5. **_extract_memory_background(user_text, assistant_reply)** — background task (runs via syncio.create_task() in process_request).
   - Constructs a prompt asking the LLM to analyze the conversation turn and identify any personal facts, preferences, projects, or learned facts to save as semantic_memories.
   - Calls self.llm_provider.generate_completion(messages=[{"role": "user", "content": prompt}], response_format={"type": "json_object"}).
   - Parses the reply with extract_and_parse_json(reply).
   - For each memory in data.get("memories", []): calls memory_manager.save_semantic_memory(cat, content) where cat is the category and content is the fact/preference.
   - Wraps everything in 	ry/except — if the memory extraction LLM call fails, the error is logged but the main request flow continues unaffected (memory extraction is best-effort).

**Dependencies:**
- json, logging, e, syncio.
- groq (via core.providers.ProviderManager ? GroqLLMProvider).
- core.config (settings) — for settings.LLM_PROVIDER etc.
- database.database (memory_manager) — for all memory CRUD, context injection, experience logging.
- 	ools.registry — imported at module bottom: rom tools.registry import registry (used? actually not directly used in this file; the file imports from executor.executor dynamically).
- executor.executor — AgentExecutor is imported dynamically inside process_request (line 291: rom executor.executor import AgentExecutor) to avoid circular imports at module load time.

**Internal execution flow (process_request):**
1. User sends a text request (via WS or wake word).
2. process_request() is called async.
3. Saves user message to conversations table.
4. Builds context prompt: base system prompt + profile name + active projects/tasks + recent 5 conversations + all preferences + 2 similar past experiences (keyword-matched).
5. Calls Groq LLM with esponse_format={"type": "json_object"} — the strict format requirement forces the model to output valid JSON.
6. Parses the JSON reply via extract_and_parse_json() — multiple fallback strategies ensure robustness even if the model outputs markdown code blocks or malformed JSON.
7. If the model says "no tools needed" (steps empty): the response is treated as a conversational thought. Saves it to conversations, triggers background memory extraction (2nd LLM call), broadcasts assistant message to frontend, returns the thought.
8. If steps exist: serializes steps to JSON, creates an gent_task in SQLite (gent_tasks table with goal, steps_json, status='pending'). Broadcasts plan_created to frontend. Dynamically imports AgentExecutor (to avoid circular imports at module level) and **awaits** executor.execute_task(task_id). This blocks until the executor finishes all steps (or fails). Saves the final result as assistant conversation. Triggers another background LLM call to extract semantic memories from this turn. Broadcasts assistant message + status_update idle to frontend. Returns the final result.
9. On JSON parse error or any exception: fallback to treating the reply as a conversational thought, with appropriate error handling.

**Connections with other modules:**
- core.providers ? ProviderManager.get_llm_provider() ? instantiates the LLM provider (Groq by default).
- database.database ? memory_manager singleton for all memory operations (context injection, task creation, experience logging, conversation management, semantic memory).
- executor.executor ? AgentExecutor.execute_task() — called dynamically to avoid circular imports; the executor runs the steps and returns the final result.
- 	ools.registry ? imported at module bottom but not directly called in this file; the tools are invoked via the executor ? registry path.
- core.config ? settings.LLM_PROVIDER determines which LLM provider is used.
- main.py websocket handler ? calls syncio.create_task(planner.process_request(text, real_broadcast)).
- WakeWordSystem.planner_callback (oice/wake_word.py) ? calls planner.process_request(text, real_broadcast) directly (Path B execution).
- rontend WebSocketProvider ? receives plan_created, chat_message, status_update broadcasts and updates UI state.

**Important implementation decisions:**
- **Massive system prompt** (ase_system_prompt with 100+ tools): This is the primary mechanism for defining what the planner can do. The sheer size of the prompt (the ase_system_prompt string is ~300+ lines) is both a strength (comprehensive tool coverage) and a weakness (prompt tokens count toward the LLM's context window; may truncate or degrade reasoning for very long prompts).
- **extract_and_parse_json()** with 4-strategy fallback: This design choice makes the planner resilient to various LLM output formats (plain JSON, JSON in markdown, JSON with extra text, partially malformed JSON). The downside is complexity and the possibility of all 4 strategies failing if the model output is completely broken.
- **Dynamic AgentExecutor import** (rom executor.executor import AgentExecutor inside process_request): This avoids a circular import at module load time (since executor.py may import from planner.py indirectly, and planner.py imports from executor.py). The trade-off is that the import happens at runtime inside the async function, which is slightly slower but safe.
- **Two-stage LLM call**: process_request makes a primary LLM call for planning, and if steps exist, a secondary _extract_memory_background() LLM call for memory classification. This doubles the cost (latency + tokens) for every task that involves steps, but ensures both execution AND memory learning happen.
- **Conversation history injection**: The last 10 (or 5 for context prompt) messages are sent to the LLM each time. This means the planner "remembers" recent history within the context window, but older history is only in the SQLite conversations table (trimmed to 100) and semantic_memories.
- **_build_context_prompt() keyword extraction**: Uses the longest word in user_text with length > 4 as the keyword to search past experiences. This is a heuristic — if the user's query contains no words > 4 chars, words list is empty and keyword = words[0] would raise IndexError. Let me check: words = [w for w in user_text.split() if len(w) > 4], keyword = words[0] if words else "task". Yes, there's a fallback to "task", so no crash.
- **Background memory extraction is fire-and-forget**: _extract_memory_background() is spawned via syncio.create_task() but its result is not awaited in process_request. If it fails (exception), it's logged but doesn't halt the main request. This means semantic memory may not be updated on some turns silently.
- **No conversation deduplication**: The code checks if not has_current_user_msg by comparing content, but if the user repeats the same request, it's still added as a new user message (the check compares content == user_text which may miss paraphrased requests).
- **System prompt mentions get_profile and get_memory for user-specific questions**, but the planner LLM is not guaranteed to follow this instruction — it depends on the model's training and the prompt's persuasiveness. There's no enforcement mechanism if the model ignores it and answers from its general knowledge.

**Known limitations and potential bugs:**
- **Prompt token overflow**: The ase_system_prompt is very large (~300+ lines of text listing 100+ tools). Combined with profile context, projects, tasks, conversations, preferences, and experiences, the total tokens may exceed the Groq llama-3.3-70b-versatile context window (which has a 128k or 32k token limit depending on the specific implementation; in practice, the effective limit is lower when including the system prompt). If the context is too long, the LLM may truncate or produce degraded output.
- **extract_and_parse_json() all-4-strings-failure**: If the model outputs something that doesn't match any of the 4 strategies (e.g., complete gibberish, XML, HTML), a json.JSONDecodeError is raised and caught by the outer except, resulting in a fallback conversational response. This is safe but means the planner "fails gracefully" by ignoring the steps.
- **No step validation**: The parsed steps list is used directly without validating that each 	ool exists in the registry or that rgs contain the right types. If the LLM hallucinates a tool name, AgentExecutor.execute_task() ? egistry.execute() will return "Tool 'X' not found." which is then logged as a step failure.
- **No concurrency protection on memory operations**: process_request makes multiple async calls to memory_manager (save_conversation, create_agent_task, save_experience, _extract_memory_background). Since memory_manager uses a shared sqlite3.Connection with check_same_thread=False, these concurrent writes could theoretically cause issues, though the _execute_with_retry() 5-attempt pattern mitigates the most common "database is locked" errors.
- **_extract_memory_background() is fire-and-forget**: The syncio.create_task() means if the LLM call or DB write fails, the error is logged but the main request continues. This is intentional (don't block the planner) but means semantic memories may be missing for some turns.
- **Keyword-based experience search**: get_similar_experiences() tokens the longest word > 4 chars as the keyword. If the user query has no words > 4 chars (e.g., "hi", "ok", "the"), the fallback keyword is "task", which may return irrelevant experiences. No semantic similarity beyond the simple token/Freq method.
- **Agent task IDs are UUID strings** but there's no uniqueness guarantee beyond uuid.uuid4() — collisions are astronomically unlikely but theoretically possible.
- **process_request saves conversation before LLM call**: memory_manager.save_conversation("user", user_text) is called at the top. If the LLM call or any subsequent step fails, the user message is in the DB but the assistant response may not be (depending on where the error occurs). This could lead to conversation history that only has the user side.
- **No rate limiting on LLM calls**: The planner makes API calls to Groq on every request. No circuit breaker, no caching, no throttling. If the Groq API is rate-limited, the system will hit 429 errors and behave per the error handling in main.py / oice/engine.py (which generally swallow the error and respond via voice that it cannot process the request currently).
- **The esponse_format={"type": "json_object"} may not be fully enforced by the Groq API**: Some model versions may ignore the esponse_format parameter and return plain text anyway. The extract_and_parse_json() fallback strategies exist precisely for this reason.
- **The planner doesn't verify that selected tools are actually available**: The system prompt lists 100+ tools, but the LLM may suggest a tool that's not registered or not implemented. The executor will return "Tool 'X' not found." and the task will fail at that step.


### 2.7 ackend/executor/executor.py — AgentExecutor

**File path:** ackend/executor/executor.py

**Responsibility:** The AgentExecutor class is in charge of executing the sequential plan produced by the TaskPlanner. It iterates over each step (tool + args), calls the ToolRegistry.execute() to run the tool, collects results, updates the agent task status in SQLite, and saves gent_experience entries (success/failure, execution time, reflections). It also supports a human-in-the-loop confirmation mechanism that is **not currently wired** to the main execution flow.

**Important classes:** AgentExecutor.

**Important functions:**

1. **AgentExecutor.__init__(broadcast_func):**
   - Stores the roadcast_func callable (used to send WebSocket messages back to the frontend).
   - roadcast_func is typically the eal_broadcast closure from main.py lifespan or the personal_broadcast WS handler.

2. **sync execute_task(task_id)** — the core execution loop.
   - **Loads the task** from SQLite via memory_manager.get_agent_task(task_id). If not found, returns "Task {task_id} not found.".
   - **Parses steps** via json.loads(task["steps_json"]) if steps exist; if no steps, returns "No steps to execute.".
   - **Marks the task as "running"** via memory_manager.update_agent_task_status(task_id, "running").
   - **Iterates over steps** with index i, step:
     - Extracts 	ool = step.get("tool", "") and rgs = step.get("args", {}).
     - Updates the current step index via memory_manager.update_agent_task_step(task_id, i).
     - **Broadcasts** step_start via wait self.broadcast_func({"type": "step_start", "task_id": task_id, "step": i, "tool": tool}) to the frontend.
     - **Executes the tool** via esult = await registry.execute(tool, args) (the global egistry from 	ools.registry).
     - **Argument routing** inside egistry.execute() has a long if/elif chain for specific tools (e.g., search_google ? rgs.get("query",""); write_clipboard ? rgs.get("text",""); rowser_start ? rgs.get("url",""); etc.). General fallback is unc(**args).
     - **If the result is awaitable** (inspect.isawaitable(res)), it waits it; otherwise returns the sync result directly.
     - **On success**: appends "Step {i+1} ({tool}): {result}" to results list, continues to next step.
     - **On exception**: logs the error, appends "Step {i+1} ({tool}): FAILED - {e}" to results, marks task as "failed" via memory_manager.update_agent_task_status(task_id, "failed"), calculates execution time, and calls memory_manager.save_experience(goal=task["goal"], plan=task["steps_json"], outcome="\n".join(results), success=False, execution_time=execution_time, reflections=f"Failed at step {i}: {e}"). Then returns "Task failed at step {i+1}: {e}" — **immediate termination**, no retry, no step skipping.
   - **After all steps complete**:
     - Marks task as "completed" via memory_manager.update_agent_task_status(task_id, "completed").
     - Calculates total execution_time = time.time() - start_time.
     - Final result is esults[-1] if results else "Task completed.".
     - Calls memory_manager.save_experience(goal=task["goal"], plan=task["steps_json"], outcome="\n".join(results), success=True, execution_time=execution_time, reflections="Completed successfully.").
     - Returns inal_result.

3. **_pending_confirmations: dict** (module-level):
   - Dictionary mapping 	ask_id ? asyncio.Future.
   - Intended for human-in-the-loop: when a destructive tool is about to execute, the future is set with True (confirmed) or False (rejected) via the frontend confirmation overlay.
   - **esume_agent_execution(task_id, confirmed, broadcast_func)** (module-level async function):
     - uture = _pending_confirmations.pop(task_id, None).
     - if future and not future.done(): future.set_result(confirmed) — resolves the future with the user's choice.
     - elif broadcast_func: await broadcast_func({"type": "action_status", "task_id": task_id, "status": "confirmed" if confirmed else "rejected"}).
   - **CRITICAL**: execute_task() **never creates or registers** a future in _pending_confirmations. The confirmation flow is completely unimplemented in the main execution path. The _pending_confirmations dict and esume_agent_execution exist but are dead code for the normal request flow.

**Dependencies:**
- json, 	ime, logging, syncio.
- 	yping (Callable, Optional).
- core.logger (via logger = logging.getLogger("AgentExecutor")).
- database.database (memory_manager) — for task status updates, experience logging, step tracking.
- 	ools.registry (egistry) — for tool execution (wait registry.execute(tool, args)).
- inspect — for inspect.isawaitable(res) check.

**Internal execution flow (execute_task):**
1. Task ID loaded from SQLite; if not found ? early return.
2. Steps JSON parsed; if no steps ? early return.
3. Task status set to "running" in DB.
4. Start time recorded (start_time = time.time()).
5. For each step (index i, dict with 	ool + rgs):
   a. Broadcast step_start to frontend.
   b. Call egistry.execute(tool, args) — this has an elaborate if/elif chain routing to specific handler functions with argument parsing, or fallback unc(**args).
   c. inspect.isawaitable(res) check: if the tool result is a coroutine (Playwright browser tools are async), it waits it; otherwise uses the sync result directly.
   d. **On success**: appends step result string to esults list, continues to next step.
   e. **On exception**: logs error, appends "Step {i+1} ({tool}): FAILED - {e}", marks task "failed" in DB, saves experience with success=False, returns "Task failed at step {i+1}: {e}" — **immediate exit**, no retry, no step skipping.
6. If loop completes without failure:
   a. Marks task "completed" in DB.
   b. Computes execution_time = time.time() - start_time.
   c. Saves experience with success=True, eflections="Completed successfully.".
   d. Returns inal_result = results[-1] if results else "Task completed.".

**Connections with other modules:**
- 	ools.registry — the global egistry object; execute() routes to the specific tool function based on 	ool name.
- database.database ? memory_manager — task status, experience logging, step tracking.
- main.py lifespan ? creates AgentExecutor(broadcast_func=real_broadcast) where eal_broadcast sends messages to all connected WS clients.
- planner.planner ? process_request() dynamically imports AgentExecutor and calls wait executor.execute_task(task_id). The result is then spoken via voice and broadcast to frontend.
- gents/supervisor_agent.py — has its OWN step execution loop with retry logic (3 retries), but this is a **separate path** from AgentExecutor.execute_task(). The supervisor routes messages via AgentRegistry ? rowser_agent/system_agent ? egistry.execute(). It is NOT the same as the AgentExecutor used by the planner. The two parallel execution paths (supervisor vs executor) are independent.
- main.py websocket ? confirm_action/eject_action handlers call esume_agent_execution(task_id, True/False, personal_broadcast) — but since execute_task never creates a pending future, these calls pop None from _pending_confirmations and either set no result or broadcast a status message that has no effect on the task state.

**Important implementation decisions:**
- **Sequential step execution with immediate failure stopping**: The executor runs steps one after another, and if ANY step fails, it aborts the entire task, marks it "failed", and returns the error at the failing step. There is no step skipping, no compensation, no partial completion reporting (the final result is the failure message at the failed step).
- **No cross-step variable injection**: The rgs for each step are taken directly from the JSON produced by the planner. There is no mechanism to pass the output of step 1 as an argument to step 2. Each step's args are independent.
- **egistry.execute() argument routing**: The massive if/elif chain (70+ lines) in 	ools/registry.py maps tool names to specific argument positions. This was a design choice to avoid the LLM needing to learn argument schemas for each tool — the planner just puts arguments in rgs and the registry maps them. The downside is that adding a new tool requires updating this chain, and the mapping is rigid (e.g., search_google always takes rgs.get("query","")).
- **_pending_confirmations / esume_agent_execution human-in-the-loop is NOT wired**: This is the most significant gap. The frontend has a pendingConfirmation state and authorization overlay (in TopBar/AlchemistHUD), but nothing in the backend creates the confirmation futures. When the frontend sends confirm_action or eject_action via WS, the esume_agent_execution function pops None from _pending_confirmations and either sets no future result or broadcasts a status that has no effect on the running task. Human approval of destructive actions is not enforced.
- **execute_task is async but tools may be sync or async**: The inspect.isawaitable(res) check means some tools (Playwright browser tools) are genuinely async, while most others (file ops, system ops, PyAutoGUI) are sync. The executor handles both without issues, but it means the tool functions must consistently return either a string or an awaitable — no mixing.
- **Execution time tracking**: execution_time is tracked from step 1 start to final step end. This is saved in gent_experiences and used by get_agent_metrics() for vg_execution_time. No per-step timing is saved, only total.
- **Broadcasts per step**: step_start is broadcast before each step, but there is no step_complete broadcast after each step (only the final result is sent). The frontend ExecutionConsole listens for step_start to update the UI, but there's no step_complete handler implemented in the current frontend (the step_complete WS type is received by the frontend but the ExecutionConsole component doesn't have a specific handler for it beyond the general activity feed).
- **inal_result is esults[-1]**: The last step's result is returned as the task outcome. If you have 5 steps and step 3 fails, you never get to see steps 4 and 5 — the result is the failure message at step 3. If all steps succeed, the last step's return string is the outcome.

**Connections with other modules:**
- planner.planner.process_request() ? dynamically imports AgentExecutor ? wait executor.execute_task(task_id) ? returns result.
- main.py websocket ? syncio.create_task(AgentRegistry.route_message(msg)) for plan_task ? eventually calls planner.process_request() ? AgentExecutor.execute_task().
- gents/supervisor_agent.py ? separate execution path; its _execute_next_step() also calls egistry.execute() but via message routing (sender ? receiver agent ? registry), not directly.
- 	ools.registry ? the global egistry object; every tool call funnels through egistry.execute(tool, args).
- database.database ? memory_manager; task status, experiences, steps.
- rontend WebSocketProvider ? receives step_start, plan_created, chat_message, status_update broadcasts.

**Known limitations and potential bugs:**
- **Human approval not wired**: execute_task() never creates a confirmation future. The _pending_confirmations dict and esume_agent_execution() exist but are dead code for the main flow. Any destructive tool (delete_file, kill_process, move_mouse, click_mouse, type_text, submit_form) executes without human approval, even though the frontend UI shows a confirmation overlay that never triggers.
- **No retry on step failure**: If step 2 fails, the task immediately fails at step 2. Steps 3, 4, 5 are never attempted. There is no automatic retry logic within the executor.
- **No cross-step data passing**: The planner produces steps with rgs objects, but there's no mechanism to inject output from earlier steps into later steps' arguments. The planner must anticipate all needed arguments upfront.
- **esults[-1] as final outcome**: If you have N steps and the task succeeds, the returned string is literally the Nth step's result string. It may not be a meaningful "summary" of the whole task — it's just whatever the last tool returned.
- **egistry.execute() exception handling catches ALL exceptions**: The 	ry/except Exception as e: in egistry.execute() catches everything and returns an error string. The execute_task() then treats this as a step failure and aborts the task. This means if a tool has a bug that raises an exception the registry doesn't expect, the whole task fails rather than the exception propagating upward (which might be desired for debugging but could be overly destructive for production use).
- **Task status "running" persists in DB if the process crashes**: If the Uvicorn process is killed mid-execution, the task remains "running" in SQLite with current_step at the last completed step. On restart, the task would need to be manually cleaned up or the executor would need a resume-from-checkpoint mechanism (which doesn't exist).
- **No concurrency protection for task execution**: If two tasks are executed simultaneously (e.g., via separate WS connections), they share the same memory_manager connection and the _pending_confirmations dict. There's no locking or isolation between concurrent task executions.
- **roadcast_func may be None**: The AgentExecutor.__init__ accepts roadcast_func: Optional[Callable] = None. If None, the wait self.broadcast_func(...) calls in execute_task would raise TypeError: None is not awaitable. The planner's process_request always passes a roadcast_func (the eal_broadcast closure), but if AgentExecutor is instantiated directly without one, it crashes.
- **save_experience called with plan=task["steps_json"]**: The entire steps JSON string is saved as the plan field. This is fine for storage but means the plan field in gent_experiences is a JSON string, not a parsed structure — any post-analysis tools would need to json.loads() it first.
- **No task cancellation or timeout within executor**: The executor runs steps sequentially until completion or failure. There is no timeout per step or per task. If a tool hangs (e.g., Playwright browser navigation with no timeout configured), the executor will hang indefinitely. The supervisor_agent.py has a 60-second timeout task, but that's in the separate supervisor path, not the executor.
- **_execute_with_retry not used in executor**: The executor does NOT use memory_manager._execute_with_retry() for its DB writes. It calls memory_manager.cursor.execute() and memory_manager.conn.commit() directly. This means if a "database is locked" error occurs during task execution (e.g., concurrent write from the wake-word thread), the executor will crash with an unhandled exception rather than retrying.


### 2.8 ackend/orchestration/orchestrator.py — TaskOrchestrator

**File path:** ackend/orchestration/orchestrator.py

**Responsibility:** The TaskOrchestrator class serves as a task routing layer that directs tasks to the SupervisorAgent via the AgentRegistry message bus. It is the bridge between the TaskPlanner (which produces steps) and the agent execution layer (supervisor ? agents ? registry ? tools).

**Important classes:** TaskOrchestrator.

**Important functions:**

1. **__init__():**
   - self.active_tasks = {} — dictionary mapping task_id ? task info dict. Note: this is a **separate** in-memory cache from the SQLite gent_tasks table managed by MemoryManager. This active_tasks dict is never populated or used in the current code flow (see "Known limitations").

2. **oute_task(task_id, goal, steps)** (async):
   - Logs "Orchestrating task {task_id}: {goal}".
   - Constructs an AgentMessage with:
     - sender="orchestrator",
     - eceiver="supervisor_agent",
     - 	ask_id=task_id,
     - priority="high",
     - payload={"action": "execute_task", "goal": goal, "steps": steps}.
   - wait AgentRegistry.route_message(message) — routes the message to the SupervisorAgent via the agent message bus.
   - **No direct manipulation of self.active_tasks** in the current implementation; the dict is initialized but unused.

**Dependencies:**
- gents.base_agent (AgentMessage).
- gents.registry (AgentRegistry singleton).
- database.database (memory_manager) — get_agent_task(task_id) is defined on the orchestrator but never called within oute_task; it's only a method available on the instance.

**Internal execution flow:**
1. Some external caller (e.g., PlannerAgent.process() via orchestrator.route_task(task_id, goal, steps)) invokes oute_task.
2. Message constructed and sent to SupervisorAgent via AgentRegistry.route_message().
3. SupervisorAgent.process() handles ction == "execute_task" (see supervisor_agent section for full flow).
4. The orchestrator's self.active_tasks dict is never updated or read in the current implementation.

**Connections with other modules:**
- gents.registry ? AgentRegistry.route_message() delivers the message to SupervisorAgent.
- gents.supervisor_agent ? receives the execute_task action and executes the steps via its own internal loop (with retries, health checks, and browser/system agent routing).
- database.database ? memory_manager.get_agent_task() is imported but not called within oute_task; it's a method available on the instance for external use.
- main.py websocket ? does NOT currently call orchestrator.route_task(). The websocket path goes through PlannerAgent directly (Path A) or via WakeWord planner_callback (Path B). The orchestrator is only used if code explicitly calls orchestrator.route_task().

**Important implementation decisions:**
- The ctive_tasks: Dict[str, Any] = {} in __init__ appears to be intended for tracking currently running tasks in memory, but it is **never populated or read** in the existing code. This is likely an unfinished feature or a leftover from a refactoring.
- oute_task is the **only** way the orchestrator interacts with the rest of the system. It does not execute steps itself; it delegates entirely to the SupervisorAgent.
- The oute_task method does not validate that steps is a non-empty list or that goal is non-empty — it passes whatever it receives to the supervisor.

**Known limitations and potential bugs:**
- self.active_tasks is initialized but **completely unused**. The actual task tracking is done exclusively in the SQLite gent_tasks table via MemoryManager. The in-memory dict provides no redundant value and could be removed without affecting functionality.
- oute_task is **not called from the main WebSocket handler** (main.py) or the WakeWord system. The primary request flows (Path A and Path B) use PlannerAgent + AgentExecutor directly, bypassing the orchestrator/supervisor entirely. The orchestrator/supervisor path is only usable if code explicitly calls orchestrator.route_task(), which none of the current automated test suites do.
- The orchestrator provides no additional functionality beyond what SupervisorAgent already does — it's essentially a thin message router. The separation between "planner ? executor" (Path B) and "planner ? orchestrator ? supervisor ? agents" (Path A) means there are two parallel implementation of essentially the same task execution logic, leading to code duplication and potential inconsistencies.


### 2.9 ackend/agents/registry.py — AgentRegistry

**File path:** ackend/agents/registry.py

**Responsibility:** The AgentRegistry singleton manages the collection of named BaseAgent instances and routes AgentMessage objects between them. It serves as the central message bus for all inter-agent communication in Alchemist OS.

**Important classes:** Registry.

**Important functions:**

1. **__init__(self):**
   - self.agents: Dict[str, BaseAgent] = {} — empty dict mapping agent names ? agent instances.

2. **egister_agent(self, agent: BaseAgent):**
   - self.agents[agent.name] = agent — stores the agent instance keyed by its 
ame attribute (set in BaseAgent.__init__).
   - Logs "Registered Agent: {agent.name}".

3. **get_agent(self, name: str) ? BaseAgent | None:**
   - eturn self.agents.get(name) — simple dict lookup.

4. **list_agents(self) ? List[str]:**
   - eturn list(self.agents.keys()) — returns all registered agent names.

5. **health_check(self) ? Dict[str, Any]:**
   - Iterates all agents, returns dict: {name: {"active": agent.active, "task_count": agent.task_count, "failure_count": agent.failure_count}}.

6. **sync route_message(self, message: AgentMessage):**
   - If message.receiver == "broadcast": iterates all agents except the sender, wait agent.handle_message(message) for each.
   - Else: looks up gent = self.get_agent(message.receiver); if found, wait agent.handle_message(message); if not found, logs error "Cannot route message. Agent not found: {message.receiver}".

7. **Module-level singleton:** AgentRegistry = Registry() — created at module level, so rom agents.registry import AgentRegistry gives direct access to the singleton instance. Short form AgentRegistry used throughout the codebase.

**Dependencies:**
- gents.base_agent (BaseAgent, AgentMessage).
- database.database (memory_manager) — used in _update_metrics() (base_agent) and health_check() (agent_metrics table reads).
- Imported by almost every other backend module (planner_agent.py, supervisor_agent.py, rowser_agent.py, system_agent.py, memory_agent.py, oice_agent.py, main.py, orchestrator.py, 	est_* files).

**Internal execution flow:**
1. Agents are registered during main.py lifespan: AgentRegistry.register_agent(PlannerAgent()), AgentRegistry.register_agent(BrowserAgent()), etc.
2. When a message is sent via BaseAgent.send_message(), it both persists to the gent_messages SQLite table AND schedules AgentRegistry.route_message(message) as an async task on the main event loop.
3. AgentRegistry.route_message() delivers the message to the target agent's handle_message() ? process() method.
4. If eceiver == "broadcast", the message is forwarded to ALL registered agents (except sender). This is used in testing and potentially for fan-out patterns.
5. Agent names must be unique — if two agents have the same 
ame, the second egister_agent() overwrites the first in the dict.

**Dependencies on other modules:**
- gents.base_agent — provides the AgentMessage dataclass and the BaseAgent base class with handle_message(), send_message(), heartbeat(), _update_metrics().
- database.database — memory_manager is used in BaseAgent._update_metrics() (writes/reads gent_metrics table) and Registry.health_check() (reads agent metrics from DB).
- main.py lifespan — registers all 7 agents.

**Important implementation decisions:**
- **Singleton pattern** via module-level AgentRegistry = Registry(): This is a global point of access but makes testing harder (tests must clear the registry between cases). The conftest.py fixture clean_registry clears AgentRegistry.agents before/after each test.
- **Agent name as dict key**: gent.name is set in BaseAgent.__init__() from the constructor argument (super().__init__(name)). This means agent identity is tied to their constructor name string. If code creates agents with non-unique names, the registry will silently overwrite.
- **oute_message delivers to handle_message only**: The method does not perform any validation on the message content beyond checking the receiver name. Any message format is accepted; validation is left to the individual agent's process() method.
- **handle_message is sync**: Even simple agents (like BrowserAgent, SystemAgent) have sync def process(self, message), meaning message routing always goes through wait. This is consistent but adds overhead for very simple message passing.
- **No message priority enforcement**: The AgentMessage has a priority field ("high", "normal", "low"), but oute_message and handle_message do not use it for scheduling or routing decisions. All messages are treated equally once delivered.

**Known limitations and potential bugs:**
- **No message queuing or retry**: If an agent's handle_message() raises an exception, there is no automatic retry or fallback. The BaseAgent.handle_message() method does 	ry/except internally (logs error, increments ailure_count, still increments 	ask_count), but the message is not re-sent or redirected.
- **No agent lifecycle management**: The registry has egister_agent() but no unregister_agent() or emove_agent(). Agents are expected to live for the entire application lifetime once registered.
- **Circular import risk**: main.py imports rom agents.registry import AgentRegistry, and gents/*.py import rom agents.registry import AgentRegistry. This is a circular import pattern that works in Python 3 due to namespace packages, but if any module tries to access AgentRegistry during AgentRegistry's own initialization, issues could arise. In practice, the singleton is created at module load time, and all imports happen after, so it's safe.
- **Message routing relies on string agent names**: Any typo in the eceiver field of an AgentMessage (e.g., "supervsor_agent" instead of "supervisor_agent") silently results in an error log "Cannot route message. Agent not found: ..." and the message is lost.
- **roadcast routing sends to ALL agents**: If eceiver == "broadcast", the message is forwarded to every single registered agent. If many agents are registered, this could be slow and every agent must process the message (even if they ignore it). The handle_message method in BaseAgent raises NotImplementedError for the base class, so unrecognized broadcast messages would cause an exception in any agent that doesn't override process() to handle "broadcast" actions.


### 2.10 ackend/agents/base_agent.py — BaseAgent & AgentMessage

**File path:** ackend/agents/base_agent.py

**Responsibility:** Defines the foundational data structures and base class that all Alchemist OS agents inherit from. The AgentMessage dataclass is the standard format for inter-agent communication, and BaseAgent provides the lifecycle methods (heartbeat, metrics, message sending/receiving) that every agent implements.

**Important data classes:**

1. **AgentMessage** (dataclass, lines 11-22):
   - sender: str — name of the agent sending the message.
   - eceiver: str — name of the target agent (or "broadcast").
   - 	ask_id: str — UUID string linking the message to a specific agent task.
   - priority: str — "high", "normal", or "low".
   - payload: Dict[str, Any] — the message content (varies by action).
   - 	imestamp: str (optional, default datetime.utcnow().isoformat()).
   - __post_init__(): auto-sets 	imestamp if not provided.

**Important classes:**

1. **BaseAgent** (lines 24-79):
   - **__init__(self, name: str)**:
     - Sets self.name = name.
     - self.active = True.
     - self.last_heartbeat = time.time().
     - self.task_count = 0, self.failure_count = 0.
     - self.total_response_time = 0.0, self.retry_count = 0, self.delegation_count = 0.
     - Calls self._update_metrics() — writes an initial row to the gent_metrics SQLite table.
   - **heartbeat(self)**:
     - Updates self.last_heartbeat = time.time().
     - Sets self.active = True.
     - Calls self._update_metrics() — writes a new row to gent_metrics with current heartbeat time, task/failure counts, and averaged response time.
   - **send_message(self, message: AgentMessage)**:
     - payload_str = json.dumps(message.payload) — serializes the payload to JSON.
     - Persists to SQLite: INSERT INTO agent_messages (sender, receiver, task_id, priority, payload, timestamp).
     - Schedules routing: syncio.create_task(AgentRegistry.route_message(message)) — sends the message into the central message bus.
     - Also directly routes: syncio.create_task(AgentRegistry.route_message(message)) — note: this means the message is routed TWICE if not careful (once via send_message and once if called directly). Actually, looking at the code, send_message is the method that both persists AND routes. Other code paths may call AgentRegistry.route_message() directly without going through send_message.
   - **handle_message(self, message: AgentMessage)** (async):
     - start_time = time.time().
     - Calls self.heartbeat().
     - 	ry: await self.process(message) — dispatches to the subclass's process() method.
     - self.task_count += 1 — increments task count regardless of success/failure.
     - except Exception as e: logs error, increments self.failure_count, still increments self.task_count.
     - inally: self.total_response_time += (time.time() - start_time); self._update_metrics() — writes final metrics state.
   - **process(self, message: AgentMessage)** (abstract):
     - aise NotImplementedError("Subclasses must implement process()").

**Dependencies:**
- 	ime, json, logging, datetime, syncio.
- dataclasses (@dataclass for AgentMessage).
- gents.registry (AgentRegistry singleton) — send_message routes via AgentRegistry.route_message; handle_message forwards to AgentRegistry.route_message as well (indirectly via the message handling flow).
- database.database (memory_manager) — _update_metrics() writes to gent_metrics table.

**Internal execution flow:**
1. An agent is created: PlannerAgent("planner_agent") — this sets self.name = "planner_agent", calls _update_metrics() which inserts a row into gent_metrics with ctive_status=True, current heartbeat, task_count=0, etc.
2. When the agent receives a message (via AgentRegistry.route_message ? gent.handle_message(msg)):
   a. handle_message starts a timer, calls heartbeat().
   b. heartbeat() updates last_heartbeat, sets ctive=True, calls _update_metrics() which upserts a row into gent_metrics with current stats.
   c. process(message) is awaited — this is the subclass-specific logic (e.g., PlannerAgent.process(), SupervisorAgent.process()).
   d. On success: 	ask_count += 1.
   c. On exception: ailure_count += 1, 	ask_count += 1 (still counted as processed but failed).
   d. inally: 	otal_response_time accumulated, _update_metrics() called again with final stats.
3. When send_message(message) is called:
   a. JSON-serializes the payload.
   b. Persists to gent_messages SQLite table.
   c. Schedules AgentRegistry.route_message(message) as an async task on the main event loop.

**Important implementation decisions:**
- **AgentMessage as dataclass**: Provides a compact, auto-generated __init__, __repr__, and __eq__. The __post_init__ auto-setting of timestamp is convenient but means if you construct the dataclass without 	imestamp, it uses datetime.utcnow() at instantiation time — not the time the message was actually sent, which could be a minor source of confusion for time-based analysis.
- **send_message both persists AND routes**: This is a design choice that simplifies the common case (send a message and have it routed automatically). However, it means send_message has a side effect (routing) that isn't immediately apparent from its name. Code that wants just persistence without routing would need a different method (which doesn't exist — they'd have to manually persist to DB and call AgentRegistry.route_message() separately).
- **handle_message inally block always updates metrics**: Even if process() raises an exception, the inally block runs _update_metrics(). This means the agent's metrics (task_count, failure_count, response time) are always brought up-to-date after handling any message, which is good for accurate state tracking.
- **Heartbeat on every message**: Every message received triggers heartbeat(), which updates the last_heartbeat timestamp. This provides a keep-alive mechanism but means that high message throughput could generate a lot of DB writes (each _update_metrics() call is a DB operation).
- **Task count incremented regardless of outcome**: self.task_count += 1 is in both the success path and the exception path. This means a failed message still counts as a "task completed" for the purpose of metrics. The ailure_count is separate, so the ratio can be computed, but the raw task_count includes failures.
- **No message correlation beyond 	ask_id**: The AgentMessage has sender, eceiver, 	ask_id, priority, payload, 	imestamp. There's no correlation ID beyond 	ask_id, so if a sender needs to know when a message is processed, it must rely on the receiver sending a reply message (which is the pattern used throughout: e.g., PlannerAgent.process() sends a memory_results reply, then later sends a plan_result).

**Known limitations and potential bugs:**
- **send_message dual purpose**: As noted, the method both persists to DB AND routes. If code calls send_message AND then separately calls AgentRegistry.route_message() on the same message, the message would be delivered twice. The codebase mostly avoids this by using one or the other, but it's a potential source of duplicate message delivery.
- **Metrics DB writes on every message**: Every single message received triggers at least one _update_metrics() call (in handle_message), and heartbeat() adds another. If an agent receives many messages in a short time, this could become a DB bottleneck. The _execute_with_retry() 5-attempt pattern helps with "database is locked" errors, but the overall write volume is high.
- **No message timeout or expiration**: Messages sit in the gent_messages table indefinitely. No cleanup policy exists (though the conversations table has 	rim_conversations(100)). Over time, the gent_messages table could grow large.
- **Agent name uniqueness**: If two agents are created with the same name (e.g., PlannerAgent("planner_agent") and another PlannerAgent("planner_agent")), the second overwrites the first in AgentRegistry.agents. This would cause the first agent to be effectively removed from the message bus.
- **No mechanism for agents to request confirmation or approval**: The priority field exists on AgentMessage but is never used for routing decisions. There's no built-in way for a lower-priority message to be queued while a higher-priority one is processed.
- **process() not validated in base class**: The base process() just raises NotImplementedError. If a subclass forgets to implement it, the error would surface at runtime when a message is handled, which is fine but could be caught earlier with better static analysis.
- **heartbeat() writes to DB every time**: This is consistent with the metrics pattern but means that even idle agents generate DB write traffic. In a 24/7 system with many agents, this adds up.


### 2.11 ackend/agents/planner_agent.py — PlannerAgent

**File path:** ackend/agents/planner_agent.py

**Responsibility:** The PlannerAgent class acts as the primary intermediary between the agent message bus and the TaskPlanner. It receives structured messages (typically from the AgentRegistry or directly from the websocket handler), extracts the requested action, and orchestrates the planning process. It handles memory retrieval, builds the LLM prompt with context, parses the LLM's JSON response, and then either speaks the result via the voice agent or routes the task execution to the orchestrator.

**Important classes:** PlannerAgent.

**Important functions/methods:**

1. **__init__():**
   - super().__init__("planner_agent") — registers the agent in AgentRegistry with name "planner_agent".
   - self.planner = TaskPlanner() — creates the planner instance (which ownly initializes its own LLM provider).
   - self.pending_plans = {} — dict mapping 	ask_id ? user_text. Used to correlate memory retrieval requests with the original user query.

2. **sync process(self, message: AgentMessage):**
   - Extracts ction = message.payload.get("action").
   - **If ction == "plan_task"**:
     - user_text = message.payload.get("user_text").
     - Stores self.pending_plans[message.task_id] = user_text for later memory correlation.
     - Sends a memory_results request to the memory_agent:
       `python
       mem_msg = AgentMessage(sender=self.name, receiver="memory_agent", task_id=message.task_id, priority="high", payload={"action": "retrieve_memory", "query": user_text})
       self.send_message(mem_msg)
       `
     - Returns early (the actual plan generation happens after the memory agent replies).
   - **If ction == "memory_results"**:
     - user_text = self.pending_plans.pop(message.task_id, None) — retrieves the original user query.
     - memories = message.payload.get("results", []) — the retrieved semantic memories.
     - Builds memory_context = "\n".join([f"- [{cat}] {content}" for cat, content in memories]).
     - Calls self.planner._build_context_prompt(user_text) to get the base prompt + profile/projects/convos/prefs/experiences context.
     - If memory_context exists, appends it to the dynamic prompt.
     - Constructs messages = [{"role": "system", "content": dynamic_prompt}, {"role": "user", "content": user_text}].
     - Calls self.planner.llm_provider.generate_completion(messages=messages, response_format={"type": "json_object"}).
     - Parses the reply with extract_and_parse_json(reply).
     - Extracts goal, steps, 	hought from parsed data.
     - **Sends a plan_result message to all WebSocket clients** (bypassing the agent registry, directly using the manager from main.py):
     `python
     reply_msg = AgentMessage(sender=self.name, receiver="websocket", task_id=message.task_id, priority="normal", payload={"action": "plan_result", "goal": goal, "thought": thought})
     `
     - Directly broadcasts via main.manager:
       `python
       async def broadcast_plan():
           payload = json.dumps({...})
           for ws in manager.active_connections:
               await manager.send_personal_message(json.loads(payload), ws)
       asyncio.create_task(broadcast_plan())
       `
     - **If 	hought exists**, sends a speak message to the oice_agent:
       `python
       voice_msg = AgentMessage(sender=self.name, receiver="voice_agent", task_id=message.task_id, priority="normal", payload={"action": "speak", "text": thought})
       self.send_message(voice_msg)
       `
     - **If steps exist**, syncio.create_task(orchestrator.route_task(message.task_id, goal, steps)) — routes the task execution to the orchestrator ? supervisor ? agents ? registry ? tools path.
   - **Returns None** (the method is async and doesn't return a value; the results are broadcast via side effects).

**Dependencies:**
- gents.base_agent (BaseAgent, AgentMessage).
- planner.planner (TaskPlanner) — self.planner instance for _build_context_prompt(), llm_provider.generate_completion().
- orchestration.orchestrator (orchestrator) — orchestrator.route_task() for task execution routing.
- main import manager — direct reference to the ConnectionManager from main.py for WebSocket broadcasting.
- json module.
- gents.memory_agent (MemoryAgent) — memory retrieval replies.
- gents.voice_agent (VoiceAgent) — speak actions.
- json for payload construction.

**Internal execution flow (process):**
1. Agent receives an AgentMessage from the message bus.
2. ction field determines the branch.
3. For "plan_task": stores the user text, requests memory retrieval from memory_agent, and returns (planning happens async after memory reply).
4. For "memory_results": builds the full dynamic prompt (base system prompt + profile/context + retrieved memories), calls the LLM (via self.planner.llm_provider), parses JSON, extracts goal/steps/thought, broadcasts plan_result to frontend WebSocket clients, speaks 	hought via voice agent, and if steps exist, routes to orchestrator for execution.
5. The LLM call uses self.planner.llm_provider which was set in TaskPlanner.__init__() via ProviderManager.get_llm_provider() — so it respects settings.LLM_PROVIDER (default Groq).

**Connections with other modules:**
- AgentRegistry — registered as "planner_agent"; receives messages from the bus.
- TaskPlanner (in planner/planner.py) — the self.planner instance; provides _build_context_prompt() and the LLM provider.
- MemoryAgent — receives etrieve_memory messages and replies with memory_results.
- VoiceAgent — receives speak messages and calls VoiceEngine.speak().
- Orchestrator (orchestrator.route_task()) — receives tasks with steps for execution via the supervisor/supervisor path.
- main.py manager (ConnectionManager) — used for direct WebSocket broadcasting of plan_result (bypassing the agent registry for this specific message).
- WebSocketProvider (frontend) — receives plan_result, speech_start/speech_end, and updates UI state.

**Important implementation decisions:**
- **Memory retrieval before planning**: The plan_task action first requests relevant memories from the memory_agent, then builds the prompt with those memories included. This ensures the LLM's context includes user-specific facts, preferences, and past experiences that might influence the plan.
- **Direct WebSocket broadcasting of plan_result**: Instead of routing the plan_result message through AgentRegistry ? handle_message ? etc., the PlannerAgent directly accesses main.manager (the ConnectionManager from main.py) and broadcasts to all connected frontend clients. This is a deliberate optimization to deliver the plan to the UI faster, avoiding an extra layer of message routing. The downside is a direct dependency of planner_agent.py on main.py's manager object — if main.py is restructured, this reference would need updating.
- **pending_plans dict for correlation**: The 	ask_id ? user_text mapping ensures that when the memory_results reply arrives, the agent knows which user query the memories correspond to. This is necessary because the memory retrieval is async and could be reordered if multiple tasks are in flight.
- **steps ? orchestrator route**: If the LLM produces steps, the agent routes to orchestrator.route_task() which sends to SupervisorAgent ? BrowserAgent/SystemAgent ? egistry.execute(). This is the "Path A" execution route. If the LLM produces no steps (conversational reply), the agent speaks the thought via voice and does NOT route to the orchestrator.
- **No return value from process()**: The method is sync and doesn't eturn anything; all results are broadcast via side effects (WS messages, voice). This is consistent with the agent pattern but means the caller cannot wait a result from process() directly.

**Known limitations and potential bugs:**
- **Direct main.manager dependency**: planner_agent.py imports rom main import manager inside the process() method (line 79: rom main import manager). This is a runtime import that creates a circular dependency risk: main.py imports from gents.planner_agent (indirectly via lifespan registration), and planner_agent.py imports from main.py. In practice, it works because the import happens inside the async method body, not at module top level, and main.py is guaranteed to be fully loaded by the time any message is processed. However, it's a fragile pattern — if main.py's structure changes (e.g., manager is created inside a function), this breaks.
- **pending_plans not cleared on task completion**: The self.pending_plans[message.task_id] = user_text is set in "plan_task" branch, and popped in "memory_results" branch. If the "memory_results" branch is never reached (e.g., the agent receives a different action first, or the message loop gets interrupted), the key remains in pending_plans indefinitely. No cleanup happens on task completion/failure.
- **Voice agent speak is fire-and-forget**: When 	hought is sent to the oice_agent via self.send_message(voice_msg), the oice_agent.process() calls self.engine.speak(text), which is blocking (pygame playback). There's no way to know if the speech completed successfully, was interrupted, or failed beyond the logging.
- **No concurrency protection on pending_plans**: If multiple plan_task messages are in flight with the same 	ask_id (shouldn't happen in normal operation, but possible in edge cases), the pending_plans dict could have keys overwritten.
- **The "memory_results" branch is the ONLY path that generates plan execution**: If the agent receives a message with an unknown action, or if the ction is not "plan_task" or "memory_results", the process() method does nothing (no else/elif branch, just the if/elif for those two actions). The message is effectively ignored.
- **The plan_result broadcast is WebSocket-only**: The plan_result message is sent directly to connected frontend clients via main.manager. It is NOT routed through AgentRegistry, so it won't appear in gent_messages SQLite table, and other agents (supervisor, browser, etc.) won't receive it via the message bus. This is intentional for UI speed but creates an asymmetric messaging system.
- **The orchestrator.route_task() call only happens if steps exist**: If the LLM returns a goal and 	hought but empty steps, the agent speaks the thought and does NOT route to the orchestrator. This means the "Path A" execution route is gated on the LLM producing steps, which may not always happen for ambiguous requests.


### 2.12 ackend/agents/supervisor_agent.py — SupervisorAgent

**File path:** ackend/agents/supervisor_agent.py

**Responsibility:** The SupervisorAgent class is the primary task execution engine in the "Path A" routing (planner ? orchestrator ? supervisor ? agents ? registry ? tools). It receives a task with goal and steps, manages the execution of each step with built-in retry logic (up to 3 attempts), handles success/failure propagation, and escalates to the voice agent to notify the user. It maintains per-task state in an in-memory dictionary and communicates with other agents via the AgentRegistry message bus.

**Important classes:** SupervisorAgent.

**Important methods/unctions:**

1. **__init__():**
   - super().__init__("supervisor_agent") — registers in AgentRegistry.
   - self.active_tasks: Dict[str, Any] = {} — in-memory dict tracking active tasks: {task_id: {"goal", "steps", "current_step", "status", "retries"}}.
   - **self.retries counter at agent level** (not per-task) is tracked via self.retry_count (inherited from BaseAgent).

2. **sync process(self, message: AgentMessage):**
   - Extracts ction = message.payload.get("action").
   - **If ction == "execute_task"**:
     - 	ask_id = message.task_id, goal = message.payload.get("goal"), steps = message.payload.get("steps", []).
     - Stores task state: self.active_tasks[task_id] = {"goal": goal, "steps": steps, "current_step": 0, "status": "running", "retries": 0}.
     - Logs "Supervisor starting task {task_id}: {goal}".
     - Awaits self._execute_next_step(task_id).
   - **If ction == "tool_result"**:
     - 	ask_id = message.task_id, success = message.payload.get("success"), esult = message.payload.get("result").
     - Looks up 	ask_info = self.active_tasks.get(task_id).
     - If success is True:
       - 	ask_info["current_step"] += 1; resets 	ask_info["retries"] = 0; calls wait self._execute_next_step(task_id) to proceed to the next step.
     - If success is False:
       - Logs error "Task {task_id} failed at step {task_info['current_step']}: {result}".
       - **Retry logic**: if 	ask_info.get("retries", 0) < 3:
         - Increments 	ask_info["retries"]; increments self.retry_count.
         - Logs info "Retrying task {task_id} step {task_info['current_step']} (Attempt {task_info['retries']}/3)".
         - Sends a voice notification: oice_msg = AgentMessage(sender=self.name, receiver="voice_agent", task_id=task_id, priority="high", payload={"action": "speak", "text": "I encountered an error. Retrying the step."}); self.send_message(voice_msg).
         - wait asyncio.sleep(2) — 2-second delay before retry.
         - Calls wait self._execute_next_step(task_id) to retry the same step.
       - **Else (retries exhausted)**:
         - Sets 	ask_info["status"] = "failed".
         - Calls memory_manager.update_agent_task_status(task_id, "failed") (from database.database).
         - Saves a failed experience to memory: sends memory_msg = AgentMessage(sender=self.name, receiver="memory_agent", task_id=task_id, priority="normal", payload={"action": "save_memory", "category": "failed_execution", "content": f"Task {task_info['goal']} failed on tool {task_info['steps'][task_info['current_step']]['tool']} with error: {result}"}); self.send_message(mem_msg).
         - Sends voice failure notification: oice_msg = AgentMessage(sender=self.name, receiver="voice_agent", task_id=task_id, priority="high", payload={"action": "speak", "text": "I'm sorry, I couldn't complete the task after multiple attempts."}); self.send_message(voice_msg).
   - **sync _execute_next_step(self, task_id: str)**:
     - Fetches 	ask_info = self.active_tasks.get(task_id).
     - If 	ask_info["current_step"] >= len(task_info["steps"]): task is complete.
       - Logs "Task {task_id} completed.".
       - Sets 	ask_info["status"] = "completed".
       - Calls memory_manager.update_agent_task_status(task_id, "completed").
       - Returns (task ends).
     - Otherwise, gets the current step: step = task_info["steps"][task_info["current_step"]].
     - Extracts 	ool = step.get("tool"), rgs = step.get("args", {}).
     - **Agent health check**: Calls AgentRegistry.health_check() to verify the target agent is active.
     - **Routing decision**: If 	ool.startswith("browser_") or 	ool in ["open_url", "click_element", "type_into_field", "extract_page_text", "navigate_back", "submit_form", "open_youtube", "open_google", "open_github", "open_linkedin", "open_chatgpt"], routes to "browser_agent"; otherwise routes to "system_agent".
     - **Health check failure**: If 
ot health.get(receiver, {}).get("active", False), logs error, sends error result back to sender via msg = AgentMessage(sender=self.name, receiver=self.name, task_id=task_id, priority="high", payload={"action": "tool_result", "success": False, "result": "Agent Offline"}); self.send_message(msg); returns (step skipped).
     - **Constructs message** to route to the chosen agent:
       `python
       msg = AgentMessage(sender=self.name, receiver=receiver, task_id=task_id, priority="normal", payload={"action": "execute_tool", "tool": tool, "args": args})
       self.delegation_count += 1
       self.send_message(msg)
       `
     - **Timeout handling**: Creates sync def wait_for_timeout() that wait asyncio.sleep(60.0). If the task is still status == "running" and current_step unchanged after 60s, logs timeout error, sends 	ool_result with "result": "Timeout exceeded".
     - Schedules the timeout task: syncio.create_task(wait_for_timeout()).

**Dependencies:**
- gents.base_agent (BaseAgent, AgentMessage).
- gents.registry (AgentRegistry) — health_check(), send_message() routes via registry.
- database.database (memory_manager) — update_agent_task_status() for marking tasks completed/failed; also used for saving failed execution memories.
- orchestration.orchestrator (orchestrator) — not directly dependent, but the supervisor is the target of orchestrator.route_task().
- 	ools.registry (egistry) — indirectly via rowser_agent/system_agent ? egistry.execute().
- gents.browser_agent, gents.system_agent — target agents for tool execution.
- syncio — for sleep(2) and create_task(wait_for_timeout).

**Internal execution flow (process ? "execute_task"):**
1. Supervisor receives execute_task message from orchestrator (or directly from planner via orchestrator.route_task).
2. Stores task state in self.active_tasks[task_id].
3. Calls _execute_next_step(task_id).
4. _execute_next_step checks if all steps done ? if so, marks completed in DB, returns.
5. Otherwise, gets current step's 	ool + rgs.
6. Routes based on tool name: browser tools ? rowser_agent, everything else ? system_agent.
7. health check verifies target agent is active; if not, sends offline error and returns.
8. Constructs AgentMessage and calls self.send_message(msg) which routes via AgentRegistry.route_message() ? target agent's process() ? egistry.execute().
9. Also schedules a 60-second timeout task.
11. When a 	ool_result comes back (from the routed agent):
    - If success: increments current_step, resets retries, proceeds to next step.
    - If failure: increments retries; if under 3, speaks "I encountered an error. Retrying the step." via voice, waits 2s, retries the same step.
    - If over 3 retries: marks task failed in DB, saves failed execution memory, speaks "I'm sorry, I couldn't complete the task after multiple attempts." via voice.
12. On task completion: status set to "completed" in DB.

**Connections with other modules:**
- AgentRegistry — registered as "supervisor_agent"; receives and routes messages.
- database.database ? memory_manager — task status updates + failed execution memory saving.
- 	ools.registry ? target agents (rowser_agent, system_agent) call egistry.execute(tool, args) to run the actual tool.
- gents.browser_agent ? receives execute_tool messages for browser tools; calls egistry.execute().
- gents.system_agent ? receives execute_tool messages for system/tools; calls egistry.execute().
- orchestration.orchestrator ? orchestrator.route_task() sends messages to the supervisor.
- gents.voice_agent ? receives speak messages for user notifications.
- syncio — for sleep and timeout task.

**Important implementation decisions:**
- **Three-level retry per step**: The supervisor allows up to 3 retries for any failed step. After 3 failures, the entire task is marked failed. This provides a basic resilience mechanism without infinite looping.
- **Tool-name-based routing**: The supervisor hardcodes which tools go to the rowser_agent (anything with rowser_ prefix or specific web-related names) and everything else goes to the system_agent. This is a simple heuristic; if a new tool is added that should go to the browser but doesn't have the prefix, it will be sent to the system agent instead.
- **60-second per-step timeout**: An syncio.sleep(60) timeout is set for each step. If a tool takes longer than 60 seconds, it's considered timed out. This prevents indefinite hangs but may cut off legitimate long-running operations (e.g., large file downloads, slow webpage loads).
- **Voice notifications for retries/failures**: The supervisor sends TTS messages to the user when a step fails and is being retried, and when the task ultimately fails. This provides human-in-the-loop feedback without requiring the user to watch the UI.
- **ctive_tasks in-memory dict separate from SQLite**: The self.active_tasks dict tracks task state in memory, while the actual persistent state is in gent_tasks SQLite table. The two are supposed to be kept in sync via memory_manager.update_agent_task_status(), but there's no guarantee they're always consistent (e.g., if the process crashes mid-execution).
- **send_message routes via registry**: When the supervisor calls self.send_message(msg), it goes through AgentRegistry.route_message() which delivers to the target agent (browser_agent or system_agent). This is the message bus pattern, but it adds latency compared to a direct function call.
- **Step state is shared between in-memory and SQLite**: 	ask_info["current_step"] is used both in the in-memory ctive_tasks dict and persisted to SQLite via memory_manager.update_agent_task_status(task_id, status). The update_agent_task_status method also sets completed_at if status is 'completed' or 'failed'. There's no explicit sync mechanism beyond calling both.

**Known limitations and potential bugs:**
- **ctive_tasks desync from SQLite**: The in-memory self.active_tasks dict and the SQLite gent_tasks table are supposed to be kept in sync, but there's no transactional guarantee. If the process crashes between updating the in-memory dict and calling memory_manager.update_agent_task_status(), the on-disk state could be stale. On restart, the task would be in an inconsistent state.
- **Browser tool prefix routing is fragile**: The routing condition 	ool.startswith("browser_") or tool in ["open_url", "click_element", "type_into_field", "extract_page_text", "navigate_back", "submit_form", "open_youtube", "open_google", "open_linkedin", "open_chatgpt"] is a hardcoded list. Any tool not in this list is sent to system_agent, even if it's a browser-related tool. New tools would need this list updated.
- **No concurrent task protection**: If two tasks are executed simultaneously via the supervisor, they share self.active_tasks dict. No locking mechanism exists; one task's current_step could overwrite another's. The supervisor is designed for single-task-at-a-time operation.
- **60-second timeout may not align with tool expectations**: The wait_for_timeout checks if status == "running" and current_step == task_info["current_step"] after 60s. But if the step is waiting for an external event (e.g., user confirmation, network latency), the 60s may expire prematurely, causing a false timeout.
- **Voice notifications are blocking but fire-and-forget**: self.send_message(voice_msg) ? oice_agent.process() ? oice_engine.speak() — this is a blocking TTS call, but it's scheduled via syncio.create_task() indirectly (via send_message's syncio.create_task(AgentRegistry.route_message(message))). The TTS playback could overlap with other TTS calls or block the event loop if not managed carefully.
- **	ool_result action expects specific payload format**: The supervisor's ction == "tool_result" branch expects success (bool) and esult (str) from the message payload. If the sending agent uses a different payload format, the supervisor may raise KeyError or act on incorrect data.
- **No cancellation of running timeouts**: If a task is marked "failed" or "completed", the 60-second timeout task still runs in the background (started via syncio.create_task()). It will check the state, find it's no longer "running", and do nothing — but the task is not cancelled, just orphaned.
- **The supervisor does NOT directly call egistry.execute()**: It routes messages to rowser_agent or system_agent, which then call egistry.execute(). This indirection is intentional (message bus pattern) but adds complexity and potential for message delivery failures.


### 2.13 ackend/agents/browser_agent.py — BrowserAgent

**File path:** ackend/agents/browser_agent.py

**Responsibility:** The BrowserAgent class handles tool execution messages that are routed to it (typically from the SupervisorAgent when the tool name matches a browser-related tool). It executes the tool via the ToolRegistry and sends a 	ool_result message back to the sender.

**Important classes:** BrowserAgent.

**Important methods/unctions:**

1. **sync process(self, message: AgentMessage):**
   - Extracts ction = message.payload.get("action"), 	ool = message.payload.get("tool"), rgs = message.payload.get("args", {}).
   - **Only handles ction == "execute_tool"**:
     - Logs "Browser Agent executing tool: {tool}".
     - Attempts esult = await registry.execute(tool, args) — runs the tool via the global tool registry (which dispatches to the specific browser tool function, e.g., Playwright-based operations).
     - Catches any exception: esult = str(e); success = False.
   - **Always sends a result message back**:
     `python
     reply_msg = AgentMessage(
         sender=self.name,
         receiver=message.sender,
         task_id=message.task_id,
         priority="high",
         payload={"action": "tool_result", "tool": tool, "result": result, "success": success}
     )
     self.send_message(reply_msg)
     `

**Dependencies:**
- gents.base_agent (BaseAgent, AgentMessage).
- 	ools.registry (egistry) — egistry.execute(tool, args) dispatches to the correct browser tool function.

**Internal execution flow:**
1. BrowserAgent receives an execute_tool message from the message bus (sent by SupervisorAgent).
2. It extracts the tool name and arguments.
3. Calls egistry.execute(tool, args) which routes to the specific browser tool function (Playwright operations, Google search, etc.).
4. If the tool execution succeeds, the result string is sent back in a 	ool_result message to the original sender (SupervisorAgent).
5. If an exception occurs at any point (tool not found, Playwright error, etc.), the error string is sent back as success=False.
6. The BrowserAgent does NOT itself manage the browser session state (that's the BrowserSession singleton in 	ools/browser_agent.py at the module level); it merely dispatches to the registry.

**Known limitations and potential bugs:**
- **No direct browser session management**: The BrowserAgent.process() does not ensure a browser is running before executing. It relies on the egistry.execute() call, which may route to a browser tool that accesses the global BrowserSession singleton. If the browser has been closed or crashed, the tool function will return an error string, which the BrowserAgent forwards to the supervisor.
- **No argument validation**: The rgs dict is passed directly to egistry.execute() without validation. If the LLM produces incorrect argument types or keys, the tool function may fail or behave unexpectedly.
- **Error result is a string, not a structured object**: The esult field in the 	ool_result message is whatever egistry.execute() returns (usually a string like "Error executing tool 'X': ..." or the actual tool output). The supervisor then interprets this as a success/failure boolean plus a message, which is a fragile parsing pattern.


### 2.14 ackend/agents/system_agent.py — SystemAgent

**File path:** ackend/agents/system_agent.py

**Responsibility:** The SystemAgent class handles tool execution messages that are routed to it (typically from the SupervisorAgent when the tool name does NOT match a browser-related tool). It executes the tool via the ToolRegistry and sends a 	ool_result message back to the sender. This is the fallback routing for any tool that doesn't have the rowser_ prefix or isn't in the hardcoded browser tool list.

**Important classes:** SystemAgent.

**Important methods/unctions:**

1. **sync process(self, message: AgentMessage):**
   - Extracts ction = message.payload.get("action"), 	ool = message.payload.get("tool"), rgs = message.payload.get("args", {}).
   - **Only handles ction == "execute_tool"**:
     - Logs "System Agent executing tool: {tool}".
     - Attempts esult = await registry.execute(tool, args) — dispatches to the global tool registry.
     - Catches any exception: esult = str(e); success = False.
   - **Always sends a result message back**:
     `python
     reply_msg = AgentMessage(
         sender=self.name,
         receiver=message.sender,
         task_id=message.task_id,
         priority="high",
         payload={"action": "tool_result", "tool": tool, "result": result, "success": success}
     )
     self.send_message(reply_msg)
     `

**Dependencies:**
- gents.base_agent (BaseAgent, AgentMessage).
- 	ools.registry (egistry) — egistry.execute(tool, args) dispatches to the correct tool function (computer control, file operations, system commands, etc.).

**Internal execution flow:**
1. SystemAgent receives an execute_tool message from the message bus (sent by SupervisorAgent when the tool is not a browser tool).
2. It extracts the tool name and arguments.
3. Calls egistry.execute(tool, args) which routes to the specific tool function (e.g., launch_application, move_mouse, click_mouse, 	ype_text, press_key, list_directory, search_files, move_file, delete_file, ead_metadata, write_file, or the memory functions registered from database.database).
4. If successful, the result string is sent back in a 	ool_result message to the SupervisorAgent.
5. If an exception occurs, the error string is sent back with success=False.

**Known limitations and potential bugs:**
- **Same as BrowserAgent**: No argument validation, error result is a plain string, no structured error handling.
- **Tool coverage**: The system agent routes to whatever is registered in 	ools.registry, which includes actions, computer, desktop_agent, file_agent, and system tools. If a tool is not registered, egistry.execute() returns "Tool 'X' not found.".


### 2.15 ackend/agents/memory_agent.py — MemoryAgent

**File path:** ackend/agents/memory_agent.py

**Responsibility:** The MemoryAgent class handles two specific actions for saving and retrieving semantic memories via the MemoryManager. It acts as the bridge between the agent message bus and the SQLite memory database, ensuring that memory operations are properly logged and responses are sent back to the originating agent.

**Important classes:** MemoryAgent.

**Important methods/unctions:**

1. **sync process(self, message: AgentMessage):**
   - Extracts ction = message.payload.get("action").
   - **If ction == "save_memory"**:
     - cat = message.payload.get("category") — the memory category (e.g., from MemoryManager.save_semantic_memory usage).
     - content = message.payload.get("content") — the memory content/fact to save.
     - Calls memory_manager.save_semantic_memory(cat, content) — inserts into the semantic_memories SQLite table.
     - Sends a reply message back to the sender:
       `python
       reply_msg = AgentMessage(sender=self.name, receiver=message.sender, task_id=message.task_id, priority="low", payload={"action": "memory_saved", "success": True})
       self.send_message(reply_msg)
       `
   - **If ction == "retrieve_memory"**:
     - query = message.payload.get("query") — the search query string.
     - esults = memory_manager.retrieve_semantic_memories(query) — performs cosine-similarity search over all semantic_memories table rows.
     - Sends a reply message back to the sender:
       `python
       reply_msg = AgentMessage(sender=self.name, receiver=message.sender, task_id=message.task_id, priority="high", payload={"action": "memory_results", "results": results})
       self.send_message(reply_msg)
       `

**Dependencies:**
- gents.base_agent (BaseAgent, AgentMessage).
- database.database (memory_manager) — save_semantic_memory and etrieve_semantic_memories are methods on the singleton.

**Internal execution flow:**
1. MemoryAgent receives a message from the bus with action "save_memory" or "retrieve_memory".
2. For save: extracts category and content, calls memory_manager.save_semantic_memory(), sends success reply.
3. For retrieve: extracts query, calls memory_manager.retrieve_semantic_memories(), sends results reply (which are a list of (category, content) tuples, or similar, depending on the retrieval method's output format).
4. All operations are synchronous DB calls within an async method; the memory_manager methods use _execute_with_retry() for DB lock handling, but since they're called from within an sync def process(), the retry and DB operations block the event loop briefly. In practice, these are fast SQLite operations, so this is not an issue.

**Known limitations and potential bugs:**
- **etrieve_semantic_memories() full-table scan**: As documented in the MemoryManager section, the retrieval method scans the entire semantic_memories table in Python and computes cosine similarity. If the table has many rows, this operation could take noticeable time (seconds) and block the event loop, degrading the responsiveness of the agent message bus.
- **No deduplication of saved memories**: The save_semantic_memory() method does a simple INSERT OR REPLACE (or INSERT if the key doesn't exist, based on the schema which has id INTEGER PRIMARY KEY AUTOINCREMENT). There's no check for whether the exact same content already exists under the same category, so duplicate memories can accumulate over time.
- **No score threshold filtering in the agent**: The MemoryAgent returns the raw results list from etrieve_semantic_memories(). The caller (e.g., PlannerAgent) is responsible for filtering or using the results. The retrieval method does include a minimal similarity > 0.0 filter, but no configurable threshold is exposed through the agent API.
- **save_semantic_memory and etrieve_semantic_memories are the only memory operations**: The MemoryAgent only handles semantic memory (category/content). Other memory types (profiles, projects, tasks, conversations, long-term key-value memory) are handled directly by other modules via memory_manager methods, not through the agent bus.


### 2.16 ackend/agents/voice_agent.py — VoiceAgent

**File path:** ackend/agents/voice_agent.py

**Responsibility:** The VoiceAgent class handles TTS (text-to-speech) operations received via the agent message bus. It is the endpoint for the voice output pipeline: when any agent (including itself) needs to speak text, it sends a speak message to the VoiceAgent, which calls the VoiceEngine.speak() method to synthesize and play the audio.

**Important classes:** VoiceAgent.

**Important methods/unctions:**

1. **sync process(self, message: AgentMessage):**
   - Extracts ction = message.payload.get("action").
   - **Only handles ction == "speak"**:
     - 	ext = message.payload.get("text") — the text to be spoken.
     - Logs "Voice Agent speaking: {text}".
     - Calls self.engine.speak(text) — the VoiceEngine instance (initialized in __init__).
     - After speech completes, sends a speak_complete reply message back to the sender:
       `python
       reply_msg = AgentMessage(sender=self.name, receiver=message.sender, task_id=message.task_id, priority="normal", payload={"action": "speak_complete"})
       self.send_message(reply_msg)
       `

**Dependencies:**
- gents.base_agent (BaseAgent, AgentMessage).
- oice.engine (VoiceEngine) — self.engine = VoiceEngine(); the VoiceEngine handles TTS provider selection, pygame mixer initialization, and audio playback.

**Internal execution flow:**
1. VoiceAgent receives a speak message from the message bus (sent by any other agent, typically after a task plan result or a conversational thought).
2. Extracts the 	ext payload.
3. Calls self.engine.speak(text) — this is the core TTS execution:
   - VoiceEngine.speak() ? self.tts_provider.speak(text) (provider selected by ProviderManager.get_tts_provider() at VoiceEngine.__init__()).
   - The provider (pyttsx3, edge-tts, or elevenlabs) writes a WAV file and plays it via pygame.mixer.music.
   - This is a blocking operation (the while pygame.mixer.music.get_busy(): time.sleep(0.1) loop blocks the thread/coroutine).
4. After speak() returns (audio finished), sends a speak_complete message back to the original sender via self.send_message().
5. The speak_complete message is routed through AgentRegistry.route_message() and can be handled by any subscriber (typically the frontend WebSocketProvider which updates the orb state from speaking to idle).

**Dependencies:**
- gents.base_agent (BaseAgent, AgentMessage).
- oice.engine (VoiceEngine) — the engine instance and its speak() and interrupt() methods.

**Known limitations and potential bugs:**
- **Blocking TTS within async process**: VoiceEngine.speak() contains a while pygame.mixer.music.get_busy(): time.sleep(0.1) loop that blocks the execution thread. Since process() is sync but uses a blocking sleep (not syncio.sleep()), this can block the entire event loop if the TTS takes a significant amount of time. In practice, TTS is usually fast enough (1-3 seconds) that this is not a major issue, but it's an anti-pattern in async code.
- **Only one VoiceEngine instance per VoiceAgent**: Each VoiceAgent creates its own VoiceEngine() instance with its own TTS provider. There is no shared TTS state across agents. Since only one VoiceAgent is registered (oice_agent), this is not an issue, but if multiple agents were created, each would have its own pygame mixer state, potentially causing conflicts.
- **No interrupt handling within process()**: The VoiceAgent does not check or respect any interruption flag. If the user says "stop" during TTS playback, the VoiceEngine.interrupt() method exists (stopping pygame music) but is not called from within VoiceAgent.process(). The interrupt is only called from the WakeWordSystem._handle_interruption() method, which is part of the wake-word loop, not the agent message bus.
- **speak_complete message not widely consumed**: The speak_complete message is sent to the original sender, but there's no guaranteed subscriber. The frontend WebSocketProvider does handle speech_end to set orb state to idle, but speak_complete is a different message type. If no one is listening, the message is sent but has no effect (lost in the void).
- **self.engine is a VoiceEngine instance, not the provider**: The VoiceAgent delegates to self.engine.speak(), which in turn uses the ProviderManager-selected TTS provider. If the provider misbehaves (e.g., edge-tts async pattern issues), the VoiceAgent has no fallback within its own process() — the exception would propagate up through handle_message() in BaseAgent, be logged as an error, and increment the failure count.


### 2.17 ackend/tools/registry.py — ToolRegistry

**File path:** ackend/tools/registry.py

**Responsibility:** The ToolRegistry class is the central abstraction for tool execution. It maintains a dictionary of registered tool names mapped to callable functions, provides argument routing (mapping tool names + args to the correct function signature), and handles async/sync tool results. Every tool in the system (actions, browser, computer, desktop, file, system) registers itself by importing this module, making the registry auto-populated.

**Important classes:** ToolRegistry.

**Important methods/unctions:**

1. **__init__():**
   - self._tools: Dict[str, Callable] = {} — empty dict mapping tool name ? function.

2. **egister(self, name: str, func: Callable):**
   - self._tools[name] = func — stores the function keyed by name.
   - Typically called at module bottom of each tool file (e.g., egistry.register("open_youtube", open_youtube)).

3. **get_tool(self, name: str) ? Callable | None:**
   - eturn self._tools.get(name) — simple dict lookup.

4. **get_registered_tools(self) ? list[str]:**
   - eturn list(self._tools.keys()) — returns all registered tool names.

5. **print_registry_audit(self):**
   - Prints "\nRegistered Tools:" followed by sorted list of tool names, then "\n".
   - Used in main.py lifespan: egistry.print_registry_audit().

6. **sync execute(self, tool_name: str, args: Dict[str, Any]) ? str:**
   - The core tool execution method. Logs "Executing tool {tool_name} with args {args}".
   - unc = self.get_tool(tool_name); if not found, returns "Tool '{tool_name}' not found.".
   - **Argument routing**: A massive if/elif chain (70+ lines) maps tool names to specific argument extraction patterns:
     - Tools that take NO arguments from the rgs dict (run unc() directly): 	ake_screenshot, capture_screen, save_screenshot, capture_active_window, open_youtube, open_google, open_github, open_calculator, open_notepad, ead_clipboard, get_current_datetime.
     - write_clipboard: unc(args.get("text", "")).
     - dd_note: unc(args.get("note_text", "")).
     - ead_calendar: unc(args.get("date_str", "")).
     - dd_calendar_event: unc(args.get("date_str", ""), args.get("event_desc", "")).
     - search_google: unc(args.get("query", "")).
     - open_website, 
avigate_page, open_url: unc(args.get("url", "")).
     - ead_file, delete_file: unc(args.get("filename", "")).
     - save_profile / save_memory: unc(args.get("key", ""), args.get("value", "")).
     - get_profile / get_memory: unc(args.get("key", "")).
     - list_directory, ead_metadata: unc(args.get("path", ".")).
     - search_files: unc(args.get("query", ""), args.get("path", ".")).
     - move_file: unc(args.get("src", ""), args.get("dest", "")).
     - launch_application: unc(args.get("app_name_or_path", "")).
     - rowser_start: unc(args.get("url", "")).
     - rowser_click: unc(args.get("selector", "")).
     - rowser_type: unc(args.get("selector", ""), args.get("text", "")).
     - move_mouse, click_mouse, double_click: unc(int(args.get("x", 0)), int(args.get("y", 0))).
     - 	ype_text: unc(args.get("text", "")).
     - press_key: unc(args.get("key", "")).
     - **Fallback** (last resort): unc(**args) — pass all args as keyword arguments.
   - **If the result is awaitable**: if inspect.isawaitable(res): return await res.
   - **On exception**: except Exception as e: msg = f"Error executing tool '{tool_name}': {e}"; logger.error(msg); return msg.
   - **Returns** the string result from the tool function (or error message).

**Dependencies:**
- logging (logger = logging.getLogger("AlchemistTools")).
- 	yping (Callable, Dict, Any).
- inspect (inspect.isawaitable).
- All tool modules are auto-imported at the bottom of this file: import tools.actions, import tools.browser_agent, import tools.file_agent, import tools.system, import tools.computer, import tools.desktop_agent. These modules each call egistry.register(...) for their functions, so the registry is populated on import.

**Internal execution flow (execute):**
1. Log the execution attempt.
2. Look up the tool function by name.
3. If not found ? return error string.
4. Enter the if/elif argument routing chain. The specific pattern depends on the tool name:
   - Some tools run with no args extraction (unc()).
   - Some extract specific args (rgs.get("query", ""), rgs.get("url", ""), etc.).
   - The move_mouse/click_mouse/double_click tools convert args to int.
   - The fallback unc(**args) passes all args as kwargs.
5. Call the function and capture the result.
6. If the result is a coroutine (Playwright browser tools are async), wait it.
7. Return the string result.
8. If any exception occurs at any point, catch it, log it, and return the error string.

**Connections with other modules:**
- **Auto-import**: The bottom of the file imports all tool modules, which register their functions. This means any new tool added to 	ools/ is automatically available without modifying egistry.py itself.
- **main.py lifespan**: egistry.print_registry_audit() is called at startup to verify all tools are registered.
- **AgentExecutor.execute_task()**: calls wait registry.execute(tool, args) for each step.
- **SupervisorAgent._execute_next_step()**: also calls egistry.execute(tool, args) but via the agent message routing path (browser_agent or system_agent ? registry.execute).
- **database/database.py bottom**: registers memory functions (create_project, dd_task, etc.) in the same registry, so they can be called via egistry.execute() just like the other tools.
- **	ools/actions.py**, **	ools/computer.py**, **	ools/desktop_agent.py**, **	ools/file_agent.py**, **	ools/system.py**, **	ools/browser_agent.py**: each registers its functions; the registry is the single distribution point.

**Important implementation decisions:**
- **Massive if/elif argument routing**: This was a design choice to avoid requiring the LLM (planner) to learn the argument schema for each tool. The planner just produces {"tool": "name", "args": {"key": "value"}} and the registry maps the key to the correct function parameter. The downside is that adding a new tool requires updating this chain in egistry.py, and the mapping is rigid (e.g., search_google always expects rgs.get("query", "")).
- **Auto-import of all tool modules**: The bottom-of-file import tools.actions, etc., means the registry is populated on module import. This is convenient but has a side effect: importing 	ools.registry triggers import of ALL tool modules, even if they're not immediately needed. This can slightly slow down startup time and has potential circular import risks (though in practice it works because the tool modules only import core.config and 	ools.registry itself, and core.config loads .env without heavy side effects).
- **inspect.isawaitable() check**: Some tools (Playwright browser operations) are genuinely async; most others are sync. The registry handles both without the caller needing to know. The tool functions themselves are responsible for either being pure sync or using syncio.coroutine/sync def properly.
- **Error handling returns strings, never raises**: The 	ry/except Exception in execute() means that if a tool function raises an exception (e.g., PyAutoGUI fails, Playwright times out), the registry catches it and returns an error string like "Error executing tool 'X': ...". The caller (e.g., AgentExecutor.execute_task()) then treats this as a step failure and aborts the task. This design prevents tool exceptions from propagating upward and crashing the main event loop, but it means errors are silently swallowed and reported as strings.
- **No type validation on args**: The rgs dict is used directly via rgs.get("key", "") patterns. If the caller passes wrong types (e.g., string where int expected), the tool function may fail. The move_mouse/click_mouse tools do int(args.get("x", 0)) which would crash with ValueError if args["x"] is a string, but this is not caught by the registry's except Exception because the int() call is inside the tool function itself.
- **Registry is a singleton**: All code shares the same egistry = ToolRegistry() instance. There's no per-connection or per-task registry isolation. If tools have global state (e.g., browser session), it's shared across all tool executions.

**Known limitations and potential bugs:**
- **Argument routing maintenance**: The if/elif chain is the single point of failure for tool argument mapping. If a tool is added or renamed without updating this chain, egistry.execute() will fall through to the unc(**args) fallback, which may work or may fail depending on the function signature. The chain is 70+ lines of hardcoded mappings, making it brittle.
- **unc(**args) fallback may silently accept wrong args**: If a tool function expects specific keyword arguments and the caller passes **args with wrong keys or types, the function may raise a TypeError inside the 	ry/except, which is caught and returned as an error string. The caller then sees "Error executing tool 'X': ..." instead of a more informative message.
- **No tool execution timeout**: The execute() method has no timeout. If a tool like the Playwright browser hangs (infinite scroll, never-navigates), the wait res (or sync call) will block indefinitely. The AgentExecutor.execute_task() has no timeout either. The SupervisorAgent._execute_next_step() has a 60-second timeout, but the AgentExecutor does not.
- **Auto-import circular dependency risk**: Importing 	ools.registry triggers import of all tool modules. 	ools.actions imports core.config (for settings.DATA_DIR, etc.). core.config uses load_dotenv() which is lightweight. 	ools.desktop_agent imports ctypes, subprocess, psutil. These are all stdlib or commonly available, but in a minimal environment, some imports could fail. The 	ry/except in each tool module mitigates this, but the auto-import pattern is still fragile.
- **open_website / open_url aliased to same function**: egistry.register("open_website", open_url) and egistry.register("open_website", open_url) (duplicate registration, but since it's the same function, it's harmless). More importantly, egistry.register("open_website", open_url) and egistry.register("open_url", open_url) mean both names point to the same function — useful for the planner to use either name.
- **rowser_tools vs system_tools routing confusion**: The registry doesn't know about "browser vs system" distinction; that's done at the supervisor/agent routing level (rowser_agent vs system_agent). The registry just executes by name. This means a tool named rowser_start will be executed by whatever agent receives the message — if the supervisor routes it to system_agent, the system_agent will call egistry.execute("browser_start", args) which will work (since it's a registered function), but the system_agent doesn't manage a browser session, so the Playwright operations inside rowser_start may fail or behave unexpectedly because there's no BrowserSession singleton accessible to the system_agent. Wait, let me re-check: actually, looking at the code, rowser_start is registered in 	ools/browser_agent.py bottom, and the system_agent also has access to the same global egistry. So egistry.execute("browser_start", args) would run the browser_start function, which accesses the BrowserSession singleton. If the system_agent runs it, the BrowserSession is a module-level singleton in 	ools/browser_agent.py, so it would still work (the singleton is importable from anywhere). But the system_agent doesn't import BrowserSession — it just calls egistry.execute(), which runs the function. The function itself has rom tools.browser_agent import session ... wait, no, let me re-check. Actually looking at 	ools/browser_agent.py, the rowser_start function uses session.start(url) where session = BrowserSession() is the module-level singleton. So as long as the function can be called (which it can, since it's a module-level function), it will work regardless of which agent calls it, because the BrowserSession singleton is module-level and importable. This is actually a design strength — the tools are not agent-bound; they're global functions.
- **No concurrency protection for tool state**: The BrowserSession singleton is shared across all browser tool executions. If two tasks try to use the browser simultaneously, they'll share the same session, which could lead to race conditions (two navigations at once, etc.). The BrowserSession does have some basic protection (_ensure_browser, _force_restart), but it's not designed for true concurrency.


### 2.18 ackend/tools/actions.py — Web/Clipboard/Calendar/Notes Tools

**File path:** ackend/tools/actions.py

**Responsibility:** A collection of standalone utility functions for common automation tasks: opening web applications, file management, clipboard operations, calendar and notes management, and system control. Each function is self-contained and registers itself in the ToolRegistry at module import time.

**Important functions:**

| Function | Purpose | Key Dependencies |
|---|---|---|
| open_youtube() | Opens https://youtube.com in default browser | webbrowser, logging |
| open_google() | Opens https://google.com | webbrowser, logging |
| open_github() | Opens https://github.com | webbrowser, logging |
| open_calculator() | Launches OS calculator | os.system("calc") |
| open_notepad() | Launches OS notepad | os.system("notepad") |
| create_file(filename, folder_path, file_name, content) | Creates a file at specified path | os.makedirs, open(..., "w") |
| ead_file(filename) | Reads file content | os.path.exists, open(..., "r") |
| ead_clipboard() | Returns text from system clipboard | pyperclip.paste() |
| write_clipboard(text) | Writes text to system clipboard | pyperclip.copy() |
| get_current_datetime() | Returns formatted current date/time | datetime.now() |
| dd_calendar_event(date_str, event_desc) | Adds event to JSON calendar file | json.load, json.dump |
| ead_calendar(date_str) | Reads events for a date from calendar | json.load |
| dd_note(note_text) | Appends a timestamped note to TXT file | open(..., "a") |
| ead_notes() | Reads all notes from TXT file | open(..., "r") |

**Argument patterns:**
- Most functions take explicit parameters; some have optional parameters with defaults.
- create_file(filename=None, folder_path=None, file_name=None, content="") — if ilename not provided, constructs from older_path + ile_name, or defaults to "new_file.txt".
- dd_calendar_event(date_str, event_desc) — stores JSON {date_str: [events]} in data/calendar.json.
- dd_note(note_text) — appends [YYYY-MM-DD HH:MM] note_text to data/notes.txt.

**Dependencies:**
- webbrowser, os, logging, pyperclip, json, datetime.
- core.config (settings) — for settings.DATA_DIR path used in dd_calendar_event and dd_note (constructing CALENDAR_FILE = os.path.join(settings.DATA_DIR, "calendar.json") and NOTES_FILE = os.path.join(settings.DATA_DIR, "notes.txt")).
- 	ools.registry — each applicable function calls egistry.register("name", func) at module bottom.

**Internal execution flow:**
1. Functions are standalone (no IPC, no DB calls except writing to JSON/TXT files).
2. At module import, each function calls egistry.register("name", func) to make it available via egistry.execute().
3. When egistry.execute("open_google", {}) is called, the if/elif chain in egistry.execute() matches open_google and calls unc() (no args needed).
4. Results are returned as strings (e.g., "Opened YouTube", "File not found: ...").

**Connections with other modules:**
- 	ools.registry — auto-registration at import.
- core.config — DATA_DIR for calendar/notes file paths.
- database.database — MemoryManager is NOT directly dependent; these are file-based operations.
- main.py lifespan — imports 	ools.actions to register tools.
- rontend — no direct dependency; these are backend-only tools.
- 	ests/unit/test_file_agent.py, 	ests/unit/test_system.py — test these functions.

**Known limitations and potential bugs:**
- **open_youtube/open_google/open_github**: Use webbrowser.open() which opens the default browser. On headless servers (no display), this may fail or open unexpectedly. No error handling beyond the webbrowser module's internal error handling.
- **create_file**: Constructs filename from older_path + ile_name without extensive sanitization. Path traversal or invalid filename characters could cause OS errors (caught by the try/except in the function, returning error string).
- **ead_clipboard/write_clipboard**: Depend on pyperclip, which relies on xclip/pbcopy being installed and accessible. On some minimal Windows setups, this may fail.
- **Calendar/notes file paths**: Use settings.DATA_DIR which defaults to data/ under the repo root. If the data/ directory doesn't exist or is not writable, these functions will fail. The Settings.__init__() does os.makedirs(DATA_DIR, exist_ok=True), so the directory is created on startup, but if the process doesn't start via the normal entry point, the directory may be missing.
- **dd_note and ead_notes use a single TXT file**: data/notes.txt. No locking mechanism for concurrent writes (though the system is single-threaded for most operations, the wake-word thread could theoretically write to the same file). No atomic write pattern (write to temp file then rename) is used.
- **write_clipboard**: Uses pyperclip.copy() which may fail if the clipboard is owned by another application. The try/except catches this and returns an error string.
- **No argument validation**: Functions assume correct types. create_file expects older_path and ile_name to be valid path strings; if None values are passed unexpectedly, the construction logic may produce unexpected filenames.


### 2.19 ackend/tools/computer.py — PyAutoGUI Mouse/Keyboard

**File path:** ackend/tools/computer.py

**Responsibility:** Provides low-level OS control functions using pyautogui for mouse movement/clicking and keyboard input. These tools enable the "Operator Mode" of Alchemist OS — direct control of the mouse and keyboard as if a human was sitting at the computer. pyautogui.FAILSAFE is enabled (mouse to corner aborts execution).

**Important functions:**

| Function | Purpose | Key Behavior |
|---|---|---|
| move_mouse(x, y) | Moves mouse to absolute coordinates | pyautogui.moveTo(x, y); FAILSAFE: mouse to corner aborts |
| click_mouse(x, y) | Clicks at absolute coordinates | pyautogui.click(x, y) |
| double_click(x, y) | Double-clicks at coordinates | pyautogui.doubleClick(x, y) |
| 	ype_text(text) | Types text via keyboard | pyautogui.write(text, interval=0.01) |
| press_key(key) | Presses a single key | pyautogui.press(key) |

**Dependencies:**
- pyautogui (must be installed; requires display/GPW).
- 	ools.registry — each function calls egistry.register("name", func) at module bottom.

**Important implementation decisions:**
- pyautogui.FAILSAFE = True is set at module level — the user can stop runaway mouse execution by moving the mouse to any screen corner. This is a safety mechanism but can trigger unexpectedly during rapid mouse movements.
- 	ype_text uses interval=0.01 (10ms between keystrokes) for a balance of speed and reliability.
- All functions wrap pyautogui calls in 	ry/except, returning error strings on failure rather than raising exceptions.

**Known limitations and potential bugs:**
- **Destructive power**: move_mouse, click_mouse, 	ype_text, press_key can control the actual computer. No confirmation gate exists in the executor — these tools can be called without human approval. Moving mouse to corners triggers FAILSAFE which raises pyautogui.FailSafeException, which will be caught by the registry's except Exception and returned as an error string, aborting the current step.
- **Screen resolution dependence**: Coordinates are absolute; if the user has a different screen resolution or multi-monitor setup, coordinates that work on one machine may be off-screen or on a different monitor on another.
- **pyautogui requires a display**: On headless servers (no monitor), pyautogui may fail or behave unexpectedly. The system is designed for Windows workstations with a display.
- **No rate limiting on key presses**: press_key and 	ype_text can send keystrokes as fast as pyautogui handles them. Could trigger unintended actions if the system has hotkeys or automation-running software active.


### 2.20 ackend/tools/desktop_agent.py — Windows Desktop (ctypes)

**File path:** ackend/tools/desktop_agent.py

**Responsibility:** Provides Windows-specific desktop automation via ctypes calls to the Windows API (user32, kernel32). Enables window management (list, minimize, maximize, focus), clipboard operations (read/write), process enumeration/termination, folder creation, File Explorer launch, monitor information, and screenshot annotation. This is the most Windows-specific module in the toolkit.

**Important functions** (grouped by category):

1. **Window Management (ctypes user32):**
   - list_active_windows() — enumerates all visible windows with HWND handles and titles.
   - minimize_window(title_substring) — minimizes a window matching the substring.
   - maximize_window(title_substring) — maximizes a matching window.
   - ocus_window(title_substring) — brings a matching window to foreground (restore if minimized).

2. **Clipboard (ctypes user32):**
   - ead_clipboard() — reads text from system clipboard via OpenClipboard, GetClipboardData(CF_UNICODETEXT), CloseClipboard.
   - write_clipboard(text) — writes text to system clipboard via EmptyClipboard, GlobalAlloc, GlobalLock, SetClipboardData, CloseClipboard.

3. **Process Monitoring (psutil):**
   - list_running_processes() — top 15 processes by RSS memory usage.
   - kill_process(pid_or_name) — terminates a process by PID or name substring.

4. **Folder & File Explorer:**
   - create_folder(folder_path) — os.makedirs(folder_path, exist_ok=True).
   - open_file_explorer(path) — os.startfile(abs_path) on Windows.

5. **Display Monitors:**
   - get_monitors_info() — PowerShell query for all display devices, with PyAutoGUI fallback.

6. **Screenshot Annotation:**
   - nnotate_screenshot(screenshot_path, label_text, x, y) — draws red target box + label text onto an existing image via PIL.

**Dependencies:**
- ctypes, logging, subprocess, psutil.
- PIL.Image (for nnotate_screenshot only).
- 	ools.registry — each function calls egistry.register("name", func) at module bottom.

**Important implementation decisions:**
- **Windows-only**: All ctypes calls use windll.user32, windll.kernel32, etc. This module will fail or import-error on non-Windows platforms. The code assumes a Windows environment (consistent with os.name == 'nt' checks elsewhere).
- **nnotate_screenshot requires PIL**: rom PIL import Image, ImageDraw — if Pillow is not installed, this function will raise ImportError. It's the only vision-related tool that uses PIL (the ision/screen.py uses pyautogui + pygetwindow).
- **Clipboard ctypes patterns**: The ead_clipboard and write_clipboard functions use specific Windows API constants (CF_UNICODETEXT = 13, GMEM_MOVEABLE = 2, GlobalLock, GlobalUnlock). These are well-established patterns but can fail if the clipboard is locked by another application.
- **kill_process by name**: Substring matches proc.info['name'].lower() — this means searching for "chrome" will match "googlegroupupdatechrome.exe" or similar, potentially terminating the wrong process. No confirmation prompt is built in.
- **list_running_processes sorts by RSS memory**: This is a valid metric but may not reflect CPU usage or responsiveness. Also, psutil.process_iter() may raise psutil.NoSuchProcess, psutil.AccessDenied, or psutil.ZombieProcess for some processes, which are silently caught and skipped.
- **get_monitors_info PowerShell fallback**: The PowerShell command queries $System.Windows.Forms.Screen::AllScreens. If PowerShell is not available or fails, it falls back to pyautogui.size() which only gives the primary monitor geometry — multi-monitor info is lost.

**Known limitations and potential bugs:**
- **Destructive without confirmation**: kill_process, minimize_window, maximize_window, ocus_window all operate directly on the OS with no human-in-the-loop approval. In the executor, these would execute without confirmation overlay.
- **kill_process by name substring**: Could match and terminate unintended processes. No whitelist/blacklist validation.
- **Clipboard functions and concurrent access**: No lock mechanism; if another application has the clipboard open, OpenClipboard may fail (returns 0), and the function returns an error string — but the error may be confusing to the user.
- **ctypes error handling**: Most functions have 	ry/except Exception as e: logger.error(...); return f"Failed to ...: {e}", which is good for logging but returns opaque error messages to the caller.
- **No input validation on window title substrings**: minimize_window, maximize_window, ocus_window all use 	itle_substring.lower() in title.lower(). If the window title changes (localization, dynamic titles), the match may fail silently (return "No active window found matching...").
- **open_file_explorer uses os.startfile**: Windows-specific; would fail on macOS/Linux. The function itself checks os.name == 'nt' and returns a message for non-Windows, but the os.startfile call itself could raise if the path is invalid.
- **nnotate_screenshot requires PIL**: If Pillow is not installed, the function will raise ImportError at the rom PIL import Image, ImageDraw line, which is not caught by the function's 	ry/except (it's at the top of the function, before the try block starts). Actually, looking at the code more carefully, the 	ry/except wraps the entire function body including the import... let me re-check. Actually, looking at the code, the rom PIL import Image, ImageDraw is inside the 	ry block (line 235: 	ry: from PIL import Image, ImageDraw). Wait, no, looking at lines 235-247, the import is inside the try block. So if PIL is missing, it would be caught by the except Exception as e: and return "Failed to annotate image: {e}". Good.
- **list_active_windows returns HWND handles**: The handles are integers meaningful only on the current system. If the caller tries to use these handles elsewhere (e.g., with other ctypes functions), they may need to be converted or re-enumerated.


### 2.21 ackend/tools/file_agent.py — Validated File Operations

**File path:** ackend/tools/file_agent.py

**Responsibility:** Provides file system operations with path validation to prevent unauthorized file access. Functions include listing directories, searching files, moving/deleting files, reading metadata, and writing files. All operations validate that the target path is within an allowed set of directories (data/, workspace/, screenshots/, plus temp dir under pytest), making this the safest way to perform file operations in Alchemist OS.

**Important function: alidate_path(path):**
- Computes ase_dir = os.path.abspath(os.path.join(os.path.dirname(__file__), "..", "..")) — this resolves to the repo root directory (one level up from ackend/, i.e., the project root).
- Defines llowed_dirs = [
    os.path.join(base_dir, "data"),
    os.path.join(base_dir, "workspace"),
    os.path.join(base_dir, "screenshots")
].
- If PYTEST_CURRENT_TEST in os.environ: temporarily adds 	empfile.gettempdir() to llowed_dirs (for test file operations).
- eal_path = os.path.realpath(path) — resolves symlinks.
- For each llowed dir: llowed_real = os.path.realpath(allowed); checks if eal_path.startswith(allowed_real + os.sep) or real_path == allowed_real.
- If path is valid, returns eal_path; otherwise raises ValueError(f"Error: Path access denied: {path}").

**Important functions:**

| Function | Purpose | Path Validation |
|---|---|---|
| list_directory(path) | Lists directory contents | alidate_path(path) called first |
| search_files(query, path=".") | Finds files matching query | alidate_path(path) called first |
| move_file(src, dest) | Moves file from src to dest | Both validated |
| delete_file(path) | Deletes file or directory | alidate_path(path) called first |
| ead_metadata(path) | Returns file/dir metadata (size, created, modified) | alidate_path(path) called first |
| write_file(filename, content, folder_path, file_name) | Writes content to file | alidate_path(filename) called after construction |

**Path safety rationale:**
- The alidate_path function is the primary security control. It ensures that no tool can write/read outside of the designated data/, workspace/, and screenshots/ directories (plus temp dir during tests).
- The ase_dir computation: os.path.dirname(__file__) is ackend/, so os.path.join("..", "..") goes up two levels to the project root. This is fragile if the file is moved.
- Under PYTEST_CURRENT_TEST, the temp directory is allowed, which is essential for the unit tests that create temporary files.

**Dependencies:**
- os, shutil, logging, datetime.
- 	ools.registry — functions list_directory, search_files, move_file, delete_file, ead_metadata, write_file each call egistry.register("name", func) at module bottom.

**Internal execution flow:**
1. User (or planner) requests a file operation via egistry.execute("function_name", args).
2. egistry.execute() matches the tool name and calls the function with the provided args.
3. The function calls alidate_path(path) (or equivalent) early in its execution.
4. If ValueError is raised (path denied), the error is caught by egistry.execute()'s 	ry/except and returned as "Error: Path access denied: ...".
5. If validation passes, the function performs the file operation within the allowed directory.
6. Returns success/failure string.

**Connections with other modules:**
- 	ools.registry — auto-registration at import; egistry.execute() is the entry point.
- core.config — settings.DATA_DIR is used implicitly via the ase_dir computation in alidate_path (the ase_dir is the repo root, not settings.DATA_DIR directly, but they're related since both point to the project structure).
- ackend/database/database.py — no direct dependency; file_agent operates on the filesystem, not SQLite.
- 	ests/unit/test_file_agent.py — the test fixture 	emp_env relies on the PYTEST_CURRENT_TEST path allowance.
- data/calendar.json, data/notes.txt — the actual files read/written by some of these functions.

**Known limitations and potential bugs:**
- **ase_dir computation is fragile**: os.path.dirname(__file__) assumes ile_agent.py is always at ackend/tools/file_agent.py. If the directory structure changes, ase_dir will be wrong, and alidate_path may either reject valid paths or allow invalid ones.
- **PYTEST_CURRENT_TEST check**: The allowance for tests means that in normal operation (no pytest), the temp dir is NOT allowed. If a developer runs a script that creates temp files outside the allowed dirs, it will be denied. This tight coupling of test infrastructure to the production code is a design smell.
- **workspace/ directory**: Listed as allowed but may not exist on first run. The alidate_path function only checks that the path starts with the allowed real path; it doesn't create the directory. If the user tries to operate on workspace/ and it doesn't exist, the underlying OS function (e.g., os.listdir, os.remove) will raise an error that propagates up through egistry.execute() ? execute_task() ? user sees an error.
- **No recursive path validation for nested operations**: alidate_path checks the final resolved path, but if a function internally navigates (e.g., os.chdir — none of these functions do, but still), there's no guard. The functions operate on the explicitly provided path after validation.
- **delete_file can delete directories**: shutil.rmtree(path) — if a user (or planner) asks to delete a path that happens to be a directory, it will be removed recursively. No confirmation or protection against accidental directory deletion.
- **search_files query matching**: query.lower() in file.lower() matches the filename, not the content. A user searching for "config" might find configuration.txt but also my_config_backup.txt; there's no stemming or semantic matching.
- **write_file content length**: No limit on the content parameter size. Writing extremely large content could be slow or cause memory issues, though Python handles large strings well.


### 2.22 ackend/tools/system.py — launch_application

**File path:** ackend/tools/system.py

**Responsibility:** Provides a function to dynamically launch applications by name or path. This is the primary mechanism for the "Operator Mode" to start software, open files, or execute commands on the operating system.

**Important function:** launch_application(app_name_or_path: str) -> str.

**Function flow:**
1. Logs "Attempting to launch application: {app_name_or_path}".
2. If os.name == 'nt' (Windows):
   - Tries os.startfile(app_name_or_path) first (best for opening apps, files, or URIs with default associated programs).
   - If FileNotFoundError, falls through to the subprocess fallback.
3. **Fallback (both Windows and other OS)**: Uses shlex.split(app_name_or_path, posix=(os.name != 'nt')) to safely split the command, then subprocess.Popen(args, shell=False) — this is security-conscious (no shell=True).
4. On success: returns "Successfully launched {app_name_or_path}" or "Successfully launched {app_name_or_path} via subprocess.".
5. On exception: returns "Failed to launch application '{app_name_or_path}': {e}".

**Dependencies:**
- os, logging, subprocess, shlex.
- 	ools.registry — egistry.register("launch_application", launch_application) at module bottom.

**Important implementation decisions:**
- **os.startfile preference on Windows**: os.startfile is the most native way to launch an application on Windows; it respects file associations (e.g., double-clicking a .py file runs it with the default Python interpreter). The code tries this first before the more generic subprocess approach.
- **subprocess.Popen with shell=False**: The fallback avoids shell injection vulnerabilities by not using shell=True. The shlex.split safely parses the command string into a list.
- **posix=(os.name != 'nt') in shlex.split**: When on Windows (os.name == 'nt'), posix=False, which affects how shlex.split handles the string (keeping it mostly as-is for Windows command syntax). On non-Windows, posix=True, treating the string as POSIX shell syntax.
- **Error handling returns strings**: Any exception (app not found, permission denied, etc.) is caught and returned as a descriptive string. The caller (executor/supervisor) sees this as a step failure.

**Known limitations and potential bugs:**
- **os.startfile is Windows-only**: If this function is called on a non-Windows system and the os.name != 'nt' branch isn't properly handled, it may fail. The code does handle it via the fallback subprocess path, but os.startfile availability is Windows-specific.
- **subprocess.Popen with shell=False and shlex.split**: shlex.split may not handle all command-line syntax correctly. For example, arguments with spaces inside quotes may be split differently than expected, or complex paths may be mishandled.
- **No working directory context**: The function launches the application at the current process's working directory. If the application needs to be launched from a specific directory, this is not supported.
- **No application existence validation**: The function attempts to launch whatever string is provided. If the application doesn't exist in PATH or as a valid path, the error is caught and returned as a string, but there's no pre-flight check.
- **launch_application is the ONLY tool for OS-level app launching**: There's no alternative for launching apps. The planner can suggest this tool, and the executor will run it.


### 2.23 ackend/vision/screen.py — Screenshot Capture

**File path:** ackend/vision/screen.py

**Responsibility:** Captures screenshots of the full screen or active window using pyautogui and pygetwindow, saves them to the data/screenshots/ directory, and provides alias functions. These tools are registered in the ToolRegistry and are the primary way Alchemist OS acquires visual data from the desktop.

**Important functions:**

| Function | Purpose | Key Behavior |
|---|---|---|
| 	ake_screenshot() | Full screen capture | pyautogui.screenshot(); saves to data/screenshots/screenshot_full_YYYYMMDD_HHMMSS.png |
| capture_active_window() | Active window capture | Uses pygetwindow.getActiveWindow() to get window region; saves to data/screenshots/screenshot_window_YYYYMMDD_HHMMSS.png |
| capture_screen() | Alias for 	ake_screenshot() | — |
| save_screenshot() | Alias for 	ake_screenshot() | — |

**Dependencies:**
- pyautogui, pygetwindow, os, logging, datetime.
- core.config (settings) — for settings.SCREENSHOTS_DIR (the save directory).
- 	ools.registry — each function calls egistry.register("name", func) at module bottom.

**Important implementation decisions:**
- **Save path**: Screenshots are saved to settings.SCREENSHOTS_DIR which defaults to data/screenshots/ under the project root. The _ensure_screenshot_dir() function creates this directory if it doesn't exist via os.makedirs(..., exist_ok=True).
- **Retry logic**: Both 	ake_screenshot and capture_active_window have max_retries = 3 with exponential backoff (	ime.sleep(0.5 * (2 ** attempt))) on OSError. Other exceptions are caught and return an error string after 3 attempts.
- **Region-based capture for active window**: Uses window.left, window.top, window.width, window.height as the egion parameter for pyautogui.screenshot(region=region). This means only the active window's pixels are captured, not the entire screen.
- **Aliases**: capture_screen() and save_screenshot() are exact aliases for 	ake_screenshot(), providing alternative function names that the planner can use interchangeably.

**Known limitations and potential bugs:**
- **pygetwindow dependency**: capture_active_window() requires pygetwindow to be installed and a window to be actively focused. If no window is active, returns "Failed to take active window screenshot: No active window detected.".
- **DPI scaling issues**: On Windows with custom DPI scaling (e.g., 125%, 150%), pygetwindow may report window coordinates that don't match actual pixel positions, causing the captured region to be offset or clipped.
- **Only one monitor captured**: pyautogui.screenshot() captures the "primary" monitor. On multi-monitor setups, secondary monitors are not included in the full-screen capture.
- **Retry only on OSError**: The retry logic specifically catches OSError (e.g., file permission issues, disk full). Other exceptions (e.g., pyautogui.FailSafeException if mouse moves to corner, or pyautogui.ImageNotFoundException if relevant) are not retried and immediately return an error string.
- **No image format option**: Screenshots are always saved as PNG. No option to save as JPEG or BMP, which would reduce file size at the cost of quality.
- **Screenshot filename collisions**: The filename includes a timestamp (YYYYMMDD_HHMMSS), but if two screenshots are taken within the same second, the filename would collide. The code doesn't handle this explicitly, but the max_retries loop and the timestamp granularity (seconds) makes collisions rare in practice.


### 2.24 ackend/vision/analyzer.py — Groq Vision Analysis

**File path:** ackend/vision/analyzer.py

**Responsibility:** Analyzes screenshots using the Groq LLM vision model (llama-3.2-90b-vision-preview). Provides three main functions: nalyze_screen() (structured UI analysis), ead_screen_text() (OCR-style text extraction), and identify_active_window() (application identification + summary). Also provides the low-level _analyze_image() helper and _encode_image() for base64 encoding.

**Important functions:**

1. **_encode_image(image_path)** — base64-encodes the screenshot file for transmission to the LLM.

2. **_analyze_image(image_path, prompt)** — the core vision LLM call:
   - Calls Groq(api_key=settings.GROQ_API_KEY) client.
   - Sends a message with text + base64 image URL (data:image/png;base64,).
   - Uses model llama-3.2-90b-vision-preview, temperature 0.1.
   - Returns the model's raw text response.

3. **nalyze_screen()** — structured UI analysis:
   - Calls 	ake_screenshot().
   - If failure, returns the error string.
   - Extracts the image path from the result string.
   - Calls _analyze_image() with a prompt asking for a strictly formatted JSON with pplications, isible_text, uttons, errors, summary.
   - Strips potential markdown code blocks (`json` `) from the model output.
   - Attempts json.loads() validation; if it fails, logs the error but returns the raw text anyway.
   - Returns the (possibly cleaned) analysis string.

4. **ead_screen_text()** — OCR-style text extraction:
   - Calls 	ake_screenshot().
   - Same path cleanup as nalyze_screen().
   - Calls _analyze_image() with a prompt: "Read all the text visible in this image. Output only the exact text you see, preserving layout as much as possible."
   - Returns the model's text output.

5. **identify_active_window()** — application identification:
   - Calls capture_active_window().
   - Same path cleanup.
   - Calls _analyze_image() with prompt: "Identify the application shown in this image and briefly summarize what is currently happening in it (e.g., error messages, dialog boxes, content)."
   - Returns the model's response.

**Dependencies:**
- ase64, json, logging.
- groq (Groq API client).
- core.config (settings) — settings.GROQ_API_KEY; also indirectly settings.GROQ_API_KEY for the vision model.
- ackend/vision/screen.py (	ake_screenshot, capture_active_window) — to capture the screenshot.
- 	ools.registry — nalyze_screen, ead_screen_text, identify_active_window are registered tools.

**Important implementation decisions:**
- **Groq vision model llama-3.2-90b-vision-preview**: This is a specific, paid Groq model. The code assumes API access; if the key is invalid or the model is rate-limited, the Groq API call will fail and an error string will be returned.
- **Base64 encoding of screenshots**: The _encode_image function reads the PNG file and base64-encodes it. This is necessary because the Groq vision API accepts image data as data URLs (data:image/png;base64,).
- **Prompt-enforced JSON output**: The nalyze_screen() prompt explicitly asks the model to return ONLY JSON without markdown code blocks. The code then strips `json ` markers anyway as a safety measure. The model may still output malformed JSON, and the code's fallback is to log the error and return the raw text.
- **JSON validation tolerance**: nalyze_screen() attempts json.loads() on the model output. If it fails, the error is logged but the function still returns the (potentially invalid) JSON string. This "best-effort" approach means the system doesn't crash on bad vision output, but downstream consumers must handle non-JSON output.
- **Path extraction from function results**: Both nalyze_screen() and ead_screen_text() assume the 	ake_screenshot() result string has the format "Screenshot successfully saved to <path>" and extract the path via split("saved to ")[-1].strip(). If the result string format changes (e.g., different wording), the path extraction will fail, and image_path will be incorrect, likely causing a FileNotFoundError when trying to read the image.

**Connections with other modules:**
- ackend/vision/screen.py — 	ake_screenshot(), capture_active_window().
- core.config — settings.GROQ_API_KEY.
- 	ools.registry — nalyze_screen, ead_screen_text, identify_active_window are registered.
- main.py lifespan — imports ision.screen and ision.analyzer to register tools.
- rontend — receives vision updates via WebSocket ision_update (though this message type is never actually sent by the backend in the current implementation).
- ackend/database/database.py — no direct dependency, but save_semantic_memory could store vision results.

**Known limitations and potential bugs:**
- **Groq API key required**: settings.GROQ_API_KEY must be valid; otherwise, every vision call fails. The Settings.validate() only checks for empty string, not key validity.
- **Model availability**: The llama-3.2-90b-vision-preview model may be rate-limited or unavailable; the system has no fallback LLM for vision (no local vision model, no alternative cloud provider).
- **Screenshot format**: Screenshots are PNG (from pyautogui.screenshot()). If the model expects a different format, there's no conversion.
- **Path extraction fragility**: As noted, the split("saved to ") assumes a specific result string format from 	ake_screenshot(). If the function is modified or if capture_active_window() is used (which has a different result string format), the path extraction will break.
- **No image preprocessing**: The raw PNG screenshot is sent directly. If the model has trouble with certain screen contents (dark themes, low contrast, embedded images), the analysis quality may degrade.
- **Vision results not fed back into memory**: The nalyze_screen() and similar functions return strings that are sent to the LLM, but the results are not automatically saved to semantic_memories or used for context in future planning cycles. They're ad-hoc analysis results.
- **Rate limiting not handled**: No retry logic or rate-limit handling for Groq vision API calls. If the API returns 429, the exception propagates and an error string is returned.


### 2.25 ackend/voice/engine.py — VoiceEngine

**File path:** ackend/voice/engine.py

**Responsibility:** The VoiceEngine class owns the TTS (Text-To-Speech) pipeline. It selects the appropriate TTS provider based on settings.TTS_PROVIDER, initializes pygame mixer for audio playback, and provides speak() and interrupt() methods. It is the bridge between the abstract TTS provider implementations and the concrete audio playback system.

**Important classes:** VoiceEngine.

**Important functions:**

1. **__init__():**
   - rom core.providers import ProviderManager; self.tts_provider = ProviderManager.get_tts_provider().
   - self.is_interrupted = False.
   - self._mixer_ready = _init_pygame_mixer() — calls the module-level _init_pygame_mixer() to initialize pygame mixer once.

2. **speak(self, text: str):**
   - self.is_interrupted = False.
   - logger.info(f"Speaking: {text}").
   - 	ry: self.tts_provider.speak(text) — delegates to the configured TTS provider (pyttsx3, edge-tts, or elevenlabs).
   - except Exception as e: logger.error(f"TTS execution error: {e}").

3. **interrupt():**
   - logger.info("Interrupting speech.").
   - 	ry: if pygame.mixer.get_init() and pygame.mixer.music.get_busy(): pygame.mixer.music.stop() — stops currently playing audio.
   - except Exception as e: logger.error(f"Failed to interrupt Pygame mixer: {e}").

**Dependencies:**
- core.providers (ProviderManager).
- pygame (mixer initialization and playback).
- core.config (settings) — TTS_PROVIDER determination.

**Internal execution flow:**
1. VoiceEngine is instantiated in main.py lifespan (global_voice_engine = VoiceEngine()) and also in VoiceAgent.__init__() (self.engine = VoiceEngine()) — two instances exist.
2. When VoiceEngine.speak(text) is called, it calls the provider's speak(text).
3. The provider (pyttsx3, edge-tts, elevenlabs) writes a WAV file and plays it via pygame mixer.
4. VoiceEngine.interrupt() can stop the currently playing audio by calling pygame.mixer.music.stop().

**Important implementation decisions:**
- **Two VoiceEngine instances**: One in main.py lifespan (global_voice_engine), one in VoiceAgent.__init__(). Both are separate instances with their own provider selection. This redundancy means if one is used, the other's state is not synchronized. The VoiceEngine in main.py is used by the background roadcast_hardware_metrics loop? No, actually it's not explicitly used elsewhere in main.py besides initialization. The VoiceAgent instance is the one that receives speak messages via the agent message bus.
- **_init_pygame_mixer() module-level guard**: The module-level _mixer_initialized flag ensures pygame mixer is initialized only once, even if VoiceEngine is instantiated multiple times. This prevents errors from re-initializing pygame mixer.
- **interrupt() only stops pygame music**: It does NOT stop the underlying TTS provider (e.g., pyttsx3 has its own stop() method, but VoiceAgent.interrupt() is the only interceptor, and it only calls pygame.mixer.music.stop()). If pyttsx3 is the provider and it's already speaking, interrupt() may not actually stop it because it only touches the pygame mixer.
- **is_interrupted flag not checked mid-speech**: The VoiceEngine.speak() method sets self.is_interrupted = False at the start, but never checks it during the provider's speak() call. The interrupt() method sets the flag, but since it's not checked, it has no effect on ongoing playback. This is a design gap — the interrupt mechanism exists but is not fully wired.

**Known limitations and potential bugs:**
- **Two VoiceEngine instances**: As noted, having two instances means TTS state could be inconsistent. If the main.py instance speaks and the VoiceAgent instance also speaks, they both use pygame mixer, and one could interfere with the other (e.g., stopping the other's playback via interrupt()).
- **interrupt() not fully effective**: The interrupt() method only stops pygame mixer music. If the TTS provider is pyttsx3, the pyttsx3 engine may continue speaking despite the pygame stop, because pyttsx3 has its own internal state. The is_interrupted flag is set but never read within the speak path.
- **No provider health check**: The VoiceEngine assumes the configured provider is working. If the Groq API is down (but TTS is ElevenLabs), or if the ElevenLabs key is invalid, the speak() call will fail with an exception that's caught and logged, but the user hears nothing (or the fallback chain runs).
- **pygame mixer singleton behavior**: pygame.mixer.music.load(filename) followed by pygame.mixer.music.play() and while pygame.mixer.music.get_busy(): time.sleep(0.1) is a blocking pattern. In an async event loop (Uvicorn), this blocking sleep will block the event loop for the duration of the TTS playback (~1-10 seconds). This is an anti-pattern in async code, but since TTS is typically fast and the system is otherwise event-driven, it's been tolerated.
- **VoiceEngine.__init__() calls _init_pygame_mixer() which may fail silently**: If pygame mixer initialization fails (e.g., no audio hardware), _mixer_initialized is set to False, and VoiceEngine.speak() will still try self.tts_provider.speak(text), which may also fail. The error is logged but the user gets no audio feedback.
- **Only one TTS provider active at a time**: ProviderManager.get_tts_provider() returns one provider based on settings.TTS_PROVIDER. The others are not initialized, so if the active provider fails, there's no quick switch to another provider within the same VoiceEngine call — the exception is caught and logged.


### 3. Frontend Source Files


## 3. Frontend Source Files

The Alchemist OS frontend is a Next.js 16 (app router) / React 19 / TypeScript application running on localhost:3000. It connects to the backend via a WebSocket at ws://localhost:8000/ws and renders a holographic HUD with a 3D orb, conversation panel, execution console, status panel, memory panel, and admin dashboard.

### 3.1 rontend/src/app/page.tsx — Root HUD Page

**File path:** rontend/src/app/page.tsx

**Responsibility:** The main entry point for the Alchemist OS web interface. Mounts the WebSocketProvider (which creates the WebSocket connection and provides state/hooks) and renders the top-level AlchemistHUD component.

**Key elements:**
- WebSocketProvider — wraps all children, connects to ws://localhost:8000/ws (no query param in dev; ?api_key= in prod), handles incoming messages via handleIncomingMessage, maintains systemState and functions sendMessage, confirmAction.
- AlchemistHUD — the main layout component (see below).
- TopBar — state badge + tab switching (HUD/Admin).
- CommandInput (inline) — the text input form at the bottom with mic icon and SEND button.

**WebSocket message handling** (in WebSocketProvider.tsx):
- chat_message — adds to conversation history.
- plan_created — sets orb state to "thinking", stores active goal.
- step_start — sets orb state to "executing", stores current tool.
- step_complete — sets orb state to "idle".
- speech_start / speech_end — sets orb state to "speaking"/"idle".
- chat_message — adds user/assistant turns to conversation.
- metrics_update — updates gauges.
- hardware_metrics — updates CPU/RAM.
- ision_update — updates visual analysis.
- wake_word_state — updates wake word status.
- status_update — updates status badge and orb state.
- pending_confirmation — shows the authorization overlay.
- observability_metrics — updates observability gauges.

**Dependencies:**
- React, useState from "react".
- useAlchemistOS hook from "@/lib/WebSocketProvider".
- TopBar, MemoryPanel, StatusPanel, ExecutionConsole, ExecutionTimeline, AlchemistCore, Orb.tsx (unused), AdminPanel, motion, AnimatePresence from framer-motion, Mic, AlertTriangle from lucide-react.
-  "@/lib/WebSocketProvider" for the hook and context.

**Important implementation decisions:**
- The CommandInput is inline within page.tsx rather than a separate component file — this is a deviation from typical Next.js component organization but keeps the HUD self-contained.
- The WebSocket connects without an pi_key query param in development mode. The frontend useAlchemistOS hook creates socket = new WebSocket("ws://localhost:8000/ws"). The backend websocket_endpoint checks if api_key and api_key != settings.API_KEY — since pi_key is undefined (no query param), the check is skipped, allowing unauthenticated dev connections.
- Orb.tsx is imported/defined but never used in the component hierarchy; AICoreOrb.tsx is the actual orb used. This is a dead component.
- The admin page (/admin) fetches http://localhost:8000/admin/system via useEffect, but the dmin/layout.tsx navigation links (Dashboard, Logs, Tools, Tasks, Errors) are NOT wired to actual route handlers — clicking them may not do anything meaningful since the routes may not be set up or the data may not flow correctly.

**Known limitations and potential bugs:**
- Orb.tsx is defined but never imported or rendered in the component tree — it's a dead component. AICoreOrb.tsx is the orb actually used.
- The admin panel navigation links in dmin/layout.tsx are NOT connected to any route handlers; the dmin/page.tsx only fetches /admin/system. Navigating via the links may result in 404 or empty pages.
- The WebSocket connection has no auto-reconnect logic; if the connection drops, ws.onclose sets setWs(null) and the UI state stops updating. The user must refresh the page to re-establish the connection.
- The CommandInput sends {text: msg} via WebSocket. If the frontend is used without a microphone (or with a different input method), the text input is the only way to interact, but the wake-word system (which runs on the backend) is not triggered.


### 3.2 rontend/src/app/layout.tsx — Root Layout

**File path:** rontend/src/app/layout.tsx

**Responsibility:** The root Next.js layout component. Sets up the HTML structure, imports the Geist font (Geist Sans for sans-serif, Geist Mono for monospace), and defines the page metadata (title, description, theme-color).

**Key elements:**
- Geist and Geist_Mono font definitions from 
ext/font/google — these are variable fonts loaded from Google Fonts.
- metadata object with 	itle: "Alchemist OS — AI Operating System" and description.
- <html> with lang="en", className combining the Geist font variables and ntialiased.
- <head> with <meta name="theme-color" content="#050505" /> — matches the app's dark theme.
- <body> with min-h-full flex flex-col bg-[#050505] — dark theme background, flex column layout.
- {children} — the page content is injected here.

**Dependencies:**
- 
ext/font/google for the Geist fonts.
- ./globals.css for global styles.

**Important implementation decisions:**
- The dark theme color #050505 is consistent throughout the app (background, components).
- The Geist font is used as a branding choice (Vercel-backed font), but if the Google Fonts CDN is unavailable or slow, the fallback system fonts will be used, potentially causing a flash of unstyled text (FOUT).

**Known limitations and potential bugs:**
- No csrf token or authentication on the root layout — the entire app relies on the backend WebSocket auth model (or lack thereof in dev).
- The theme-color meta tag is #050505, matching the dark background, but if the app is viewed in a browser UI with different theming, there may be a visual mismatch.


### 3.3 rontend/src/lib/WebSocketProvider.tsx — WebSocket Context

**File path:** rontend/src/lib/WebSocketProvider.tsx

**Responsibility:** The central WebSocket context provider for the entire frontend. Creates a WebSocket connection to the backend, manages the global state (systemState), and provides the useAlchemistOS hook for all components to access the state and action functions.

**Important classes:** SystemState, OrbState.

**Important functions/hooks:**

1. **WebSocketProvider({ children })** component:
   - const [state, setState] = useState<SystemState>(initialState) — initialized with default values (orbState: "idle", status: "idle", empty activity feed, empty conversation, etc.).
   - const [ws, setWs] = useState<WebSocket | null>(null) — WebSocket instance.
   - useEffect that creates 
ew WebSocket("ws://localhost:8000/ws") on mount.
   - socket.onopen ? sets setWs(socket) and logs "Connected to Alchemist OS".
   - socket.onmessage ? event.data parsed as JSON, passed to handleIncomingMessage.
   - socket.onclose ? sets setWs(null), logs "Disconnected from Alchemist OS".
   - **handleIncomingMessage(data)** — switch statement on data.type updating the state:
     - plan_created ? orbState = "thinking", ctiveGoal = data.goal, ctivityFeed updated.
     - step_start ? orbState = "executing", currentTool = data.step, ctivityFeed updated.
     - step_complete ? orbState = "idle", currentTool = null, ctivityFeed updated.
     - speech_start ? orbState = "speaking".
     - speech_end ? orbState = "idle".
     - chat_message ? conversation updated (add, keep last 20).
     - metrics_update ? metrics = data.metrics.
     - hardware_metrics ? hardware.cpu, hardware.ram updated.
     - ision_update ? ision.screenshot, ision.applications, ision.summary updated; ctivityFeed updated.
     - wake_word_state ? hardware.wakeWord updated.
     - status_update ? status updated; orbState mapped from status: listening?"listening", stt/planning?"thinking", executing?"executing", tts?"speaking", idle?"idle".
     - pending_confirmation ? pendingConfirmation set with task_id, tool, message, args; ctivityFeed updated.
     - observability_metrics ? observability updated.
   - **sendMessage(msg)** — if ws && ws.readyState === WebSocket.OPEN, sends ws.send(JSON.stringify({ text: msg })), and updates state: orbState = "thinking", conversation adds user message.
   - **confirmAction(taskId, confirm)** — if ws && ws.readyState === WebSocket.OPEN, sends JSON.stringify({ type: confirm ? "confirm_action" : "reject_action", task_id }), and sets pendingConfirmation = null.

2. **useAlchemistOS()** hook:
   - const ctx = useContext(WebSocketContext).
   - If no context, throws Error("useAlchemistOS must be used within WebSocketProvider").
   - Returns ctx (state, sendMessage, confirmAction).

**Dependencies:**
- React, useContext, useEffect, useState from "react".
- initialState object with all default values (27 fields).
- WebSocket global browser API.

**Important implementation decisions:**
- The WebSocket URL is hardcoded as ws://localhost:8000/ws — no environment variable configuration; the developer must ensure the backend is running on port 8000.
- The initialState has 27 fields covering orb state, status, hardware, vision, metrics, activity feed, conversation, etc. This ensures the UI has all data available from the start, but means any missing field from a WS message will keep the default value until explicitly updated.
- socket.onmessage parses event.data as JSON with a 	ry/catch — if the message is not valid JSON, it's silently caught and console.errord. No user-visible error, but the state won't update for that message type.
- confirmAction sends either confirm_action or eject_action type, and then sets pendingConfirmation = null in state. This clears the authorization overlay immediately after sending, even if the backend never responds confirmation — the overlay disappears after the button click.

**Known limitations and potential bugs:**
- **No auto-reconnect**: If the WebSocket closes, the connection is not automatically re-established. The UI state will freeze until the user refreshes the page.
- **Hardcoded WS URL**: ws://localhost:8000/ws — if the backend runs on a different port or host, the connection fails and the UI shows no state updates.
- **initialState defaults vs. reality**: If the backend sends a message type that's not in the switch statement, the state keeps its default value. Several message types that the frontend handles (step_complete, speech_start, speech_end, ision_update, pending_confirmation) are never sent by the backend (as documented in the backend analysis), so those UI states never transition from default.
- **sendMessage adds user message to conversation but doesn't clear the input**: The input field 	ext state is not reset after sending — the CommandInput component handles its own state (setText("") on submit), but the conversation state just adds the message.
- **useAlchemistOS throws if used outside WebSocketProvider**: This is a strict runtime guard, which is good for development but means any component outside the provider will crash.


### 3.4 rontend/src/components/AlchemistCore.tsx — Core Orb Container

**File path:** rontend/src/components/AlchemistCore.tsx

**Responsibility:** A minimal component that centers the AICoreOrb 3D visualization within an absolutely positioned container covering the full viewport. It is a layout wrapper with no independent logic.

**Important components:**
- AICoreOrb — the actual Three.js visualization (see below).

**Internal structure:**
`html
<div className="absolute inset-0 flex items-center justify-center pointer-events-none z-0">
  <div className="w-[500px] h-[500px]">
    <AICoreOrb />
  </div>
</div>
`

**Dependencies:**
- AICoreOrb.tsx — the actual orb visualization.

**Known limitations:**
- No independent functionality; exists purely as a wrapper.

---

### 3.5 rontend/src/components/AICoreOrb.tsx — Three.js Orb Visualization

**File path:** rontend/src/components/AICoreOrb.tsx

**Responsibility:** A Three.js-based animated 3D orb that visualizes the current system state (orb state: idle/listening/thinking/speaking/executing) and audio level. It features a central sphere with distort material, orbiting rings, and surrounding particles that react to the system state.

**Important classes:** AICoreOrb (default export).

**Key sub-components:**
- CoreSphere — the central rotating sphere with mesh distortion material. Its scale, rotation speed, and material distort speed are driven by the orb state (listening ? pulse, thinking ? spin faster, speaking ? breathing animation).
- OuterRings — three torus knots that rotate around the sphere; speed varies by state.
- Particles — 500 points rendered as a PointCloud; their rotation and scale are state-dependent.
- OrbitControls — OrbitControls component from @react-three/fiber; auto-rotates when orb state is "idle", otherwise stationary.

**AICoreOrb prop:**
- ({ audioLevel = 0 }: { audioLevel?: number }) — optional audio level (0 to 1) that can be used to animate the orb's pulse/scale.

**State-driven animation parameters:**
- listening: green color, distort 0.6, speed 4.
- 	hinking: blue color, distort 0.8, speed 2.
- speaking: pink/red color, distort 0.5, speed 6.
- idle: dark blue color, distort 0.3, speed 1.

**Dependencies:**
- @react-three/fiber, @react-three/drei (Sphere, MeshDistortMaterial, OrbitControls, Torus, Environment, Points, PointMaterial).
- 	hree (core Three.js library).
- useAlchemistOS hook from "@/lib/WebSocketProvider" — provides state.orbState and udioLevel.

**Important implementation decisions:**
- The orb's color, distortion, and speed are driven by the orbState from the WebSocket context, creating a visual feedback loop: the user sees the orb change color/speed as the system transitions between listening, thinking, speaking, and executing.
- OrbitControls auto-rotates only when state.orbState === "idle", giving the user a still orb during active periods and auto-rotation during idle — a subtle UX feedback.
- The Particles system uses a pre-computed position state with useState, updated via rotation each frame via useFrame. This is performance-efficient compared to dynamically computing 500 point positions each frame.
- MeshDistortMaterial creates the "fluid/liquid" effect around the sphere; parameters (color, distort, speed) are state-driven.

**Known limitations and potential bugs:**
- **Requires WebSocket connection**: The orb state and audioLevel are fetched via useAlchemistOS(), which requires the component to be within WebSocketProvider. If the WS connection is down, useAlchemistOS throws, and the component will crash unless wrapped in a try/catch (which the parent page.tsx does via the WebSocketProvider wrapper).
- **Three.js requires a rendering context**: The <Canvas> component from @react-three/fiber requires a display with WebGL support. On mobile browsers or environments without WebGL, the orb will not render (may cause JS errors or blank space).
- **udioLevel prop not automatically connected**: The parent page.tsx does not pass an udioLevel prop to AICoreOrb. The orb uses udioLevel = 0 by default. There is no code that updates the audio level from microphone input — the udioLevel prop would need to be connected from the WebSocket speech_start/speech_end events or a microphone-level analyzer, which is not implemented.
- **Canvas size fixed at 500x500**: The orb has w-[500px] h-[500px] fixed dimensions. On smaller screens (mobile), this may overflow or look disproportionate. The parent AlchemistCore.tsx wraps it in bsolute inset-0 but the inner div has fixed dimensions.
- **OrbitControls auto-rotate speed is hardcoded**: utoRotateSpeed={0.5} is fixed; there's no configuration via props or state.


### 3.6 rontend/src/components/TopBar.tsx — State Badge + Tabs

**File path:** rontend/src/components/TopBar.tsx

**Responsibility:** The top bar component that displays the orb state badge, the Alchemist logo, and tab switching between HUD and Admin views. It reflects the current system state (orbState, status) via the useAlchemistOS hook.

**Important state labels (STATE_LABELS):**
- idle: "STANDBY", color 	ext-white/30
- listening: "LISTENING", color 	ext-green-400
- 	hinking: "THINKING", color 	ext-blue-400
- speaking: "SPEAKING", color 	ext-cyan-400
- executing: "EXECUTING", color 	ext-[#ff003c]

**Key UI elements:**
- **Logo** — "Alchemist" wordmark with "OS" accent color.
- **Orb state** — a small colored circle with the state label; when not idle, has an animated pulsing dot.
- **Tab switching** — "HUD" and "Admin" buttons; the active tab has 	ext-white with a border indicator.

**Dependencies:**
- React, motion from "framer-motion".
- useAlchemistOS from "@/lib/WebSocketProvider".
- LayoutGrid from "lucide-react" (used as icon).

**Important implementation decisions:**
- The orb state label color maps directly to the visual state, providing immediate feedback.
- The tab buttons use motion.button for hover/scale animation.
- The active tab has a layoutId="topbar-indicator" animated div below it — this is a Framer Motion layout transition effect.

**Known limitations and potential bugs:**
- The STATE_LABELS mapping is hardcoded; if the backend sends a statusUpdate that maps to an orb state not in this table, the fallback is STATE_LABELS.idle (STANDBY), which may be misleading.
- No ria-label or accessibility attributes on the orb or tabs — the component is visually decorative only.
- The orb pulsing animation (nimate-ping) is purely CSS/JS-based; if the user reduces motion preferences, the animation may not play or may be suppressed by prefers-reduce-motion (not explicitly handled).

---

### 3.7 rontend/src/components/MemoryPanel.tsx — Memory Stream

**File path:** rontend/src/components/MemoryPanel.tsx

**Responsibility:** The left-side panel that displays the conversation history, active goal, and activity feed. It visualizes the "memory stream" of the Alchemist OS — what was said, what the current goal is, and what recent actions have been taken.

**Key sections:**
- **Header**: "MEMORY STREAM" badge + brain icon.
- **Active Goal**: Shows the current goal from state.activeGoal. If none, "No active goal".
- **Conversation**: Lists recent messages from state.conversation (last 20, reversed for chronological order). User messages are styled differently (right-aligned, #ff003c background) vs assistant messages (left-aligned, white background).
- **Activity Log**: Lists items from state.activityFeed (most recent at top). Each item is prefixed with › in #ff003c color.

**Dependencies:**
- React, motion, AnimatePresence from "framer-motion".
- MessageSquare, Activity, Brain from "lucide-react".
- useAlchemistOS from "@/lib/WebSocketProvider".

**Important implementation decisions:**
- Conversation messages are limited to 20 entries (state.conversation.length) and display the last 20 exchanges.
- The conversation is reversed ([...state.conversation].reverse()) so the most recent message is at the top (chronological order when reading upward).
- Message styling distinguishes user (right-aligned, #ff003c tint) vs assistant (left-aligned, subtle tint).
- AnimatePresence wraps each new message with entrance animations (opacity + x-offset).

**Known limitations and potential bugs:**
- state.conversation is populated only from WebSocket chat_message types. Since the backend broadcasts chat_message on text commands (Path A) and the planner result (Path B), this works. However, if the WS connection is down or messages are of other types, the conversation will be empty or stale.
- state.activeGoal is set from the plan_created WS message (data.goal). If the planner produces a plan, the goal is displayed; if the system is in a pure conversational mode (no steps), ctiveGoal may be 
ull and "No active goal" is shown.
- The activity feed (state.activityFeed) is also populated from WS messages (plan_created, step_start, status_update, etc.). Several message types that the frontend handles are never sent by the backend (as documented), so the activity feed may be sparse or stagnant.

---

### 3.8 rontend/src/components/StatusPanel.tsx — System Status

**File path:** rontend/src/components/StatusPanel.tsx

**Responsibility:** The right-side panel that displays the current system status badge, hardware metrics (CPU/RAM), the active tool (if any), and performance metrics (tasks, success rate, avg time). It also shows vision data (applications, summary).

**Key elements:**
- **Status badge** — shows current system state (idle/listening/stt/planning/executing/reflection/tts) with color coding.
- **Hardware metrics** — CPU bar + percentage, RAM bar + percentage. Colors change based on threshold (>80% red, >50% orange, <50% green).
- **Current tool** — if state.currentTool is set, displays the tool name in a tinted box.
- **Peripherals** — MIC status (listening), WAKE WORD status (active/sleeping).
- **Metrics** — total tasks, success rate, avg execution time.
- **Vision** — summary text, list of detected applications.

**Dependencies:**
- React, motion from "framer-motion".
- Cpu, MemoryStick, Mic, Eye, Radio, Wrench, CheckCircle, XCircle, LayoutGrid from "lucide-react".
- useAlchemistOS from "@/lib/WebSocketProvider".

**Important implementation decisions:**
- CPU/RAM colors are threshold-based: >80% red (#ff3333), >50% orange (#ffaa00), <50% green (#00ff88).
- The MetricBar sub-component is a reusable gauge bar (horizontal bar filling proportionally).
- StatRow shows labeled key-value pairs (e.g., "Tasks: 42", "Success: 95%").

**Known limitations and potential bugs:**
- state.currentTool is never set by the backend in the current implementation (the supervisor sends 	ool_result messages but the frontend WebSocketProvider does not forward a currentTool state update consistently). Thus, the "Active Tool" section may often be empty.
- state.vision.summary and state.vision.applications are populated from ision_update WS messages, which are never sent by the backend. The vision section may show "No visual data captured yet." permanently.
- state.hardware.cpu and state.hardware.ram come from hardware_metrics WS messages (broadcast every 2s from main.py). If the WS connection is slow or these messages are dropped, the CPU/RAM may show stale or default (0) values.

---

### 3.9 rontend/src/components/ExecutionConsole.tsx — Execution Log

**File path:** rontend/src/components/ExecutionConsole.tsx

**Responsibility:** The bottom log panel that displays the execution activity history. It shows a chronological log of system events (plan creation, step execution, vision analysis, etc.) with color-coded prefixes and timestamps.

**Key elements:**
- **Header**: "EXECUTION LOG" + terminal icon; shows "LIVE" badge when status is not idle.
- **Log entries**: A list of entries, each with an index number, a color-coded prefix (e.g., [PLAN], [EXEC], [DONE], [AUTH], [VISI]), and the message text.
- **Auto-scrolling**: The log automatically scrolls to the bottom when new entries are added (via useEffect watching state.activityFeed).
- **Log sources**: Entries come from state.activityFeed (propagated from WS) plus some hardcoded boot entries ("Alchemist OS initialized", "WebSocket bridge established", "Memory systems online").

**Dependencies:**
- React, useRef, useEffect from "react".
- motion, AnimatePresence from "framer-motion".
- Terminal from "lucide-react".
- useAlchemistOS from "@/lib/WebSocketProvider".
- LOG_PREFIX_COLORS and getLogPrefix helper functions for color-coding.

**Important implementation decisions:**
- The first three entries are hardcoded boot entries, providing immediate context even before any WS messages arrive.
- LOG_PREFIX_COLORS maps message prefixes to colors: "Plan Created" ? blue, "Running" ? yellow, "Completed" ? green, "Action pending" ? #ff003c, "Vision Analyzed" ? purple.
- getLogPrefix() maps a message to a prefix string based on keywords.
- The log scrolls to the bottom whenever state.activityFeed changes (via useEffect).

**Known limitations and potential bugs:**
- state.activityFeed is populated from WS messages. Several message types that the frontend handles (step_complete, speech_start, speech_end, ision_update) are never sent by the backend, so the activity feed may miss those events.
- The hardcoded boot entries are always present, even if the system has been running for a while; they don't provide a "clear history" mechanism.
- The getLogColor() and getLogPrefix() functions use msg.startsWith() which is prefix-sensitive; if the message text doesn't start with the expected keyword, the default color 	ext-white/40 is used, which may not provide good contrast.

---

### 3.10 rontend/src/components/ExecutionTimeline.tsx — Step Timeline

**File path:** rontend/src/components/ExecutionTimeline.tsx

**Responsibility:** A horizontal timeline that visualizes the recent execution steps. It shows the last 5 items from state.activityFeed (reversed) as a step progression, with color-coded indicators for each step type.

**Key elements:**
- **Timeline structure**: A glass-panel horizontal bar with GitCommitHorizontal icon.
- **Step indicators**: Each recent step has a colored circle (matching the step type) and the step text (truncated to ~200px).
- **Navigation arrow**: ? between steps, except after the last step.
- **Awaiting state**: If there are no recent steps and no active goal, the timeline displays "Awaiting Command".

**Dependencies:**
- React, motion, AnimatePresence from "framer-motion".
- GitCommitHorizontal from "lucide-react".
- useAlchemistOS from "@/lib/WebSocketProvider".
- STEP_COLOR mapping and getStepColor() helper.

**STEP_COLOR mapping:**
- Plan Created: bg-blue-500
- Running: bg-yellow-500
- Completed: bg-green-500
- Action pending: bg-[#ff003c]
- Vision: bg-purple-500

**Important implementation decisions:**
- Only the last step has its full text displayed; previous steps show only the colored circle + arrow navigation.
- The timeline only shows items from state.activityFeed.slice(0, 5).reverse() — the 5 most recent items, in reverse order (oldest of the 5 first, newest last).
- If there are no recent steps AND no active goal, the timeline shows "Awaiting Command" and renders nothing else.

**Known limitations and potential bugs:**
- Same as other components: state.activityFeed is the data source, and many WS message types are never sent.
- The colored circles use g- Tailwind classes; if the activity feed items don't match the expected prefix colors, the getStepColor() function falls back to g-white/30.

---

### 3.11 rontend/src/components/AdminPanel.tsx — Admin Dashboard

**File path:** rontend/src/components/AdminPanel.tsx

**Responsibility:** The admin dashboard panel that displays observability metrics, tool usage statistics, and active workflows. It fetches system data from the backend REST API (http://localhost:8000/admin/*) and visualizes it gauges, bars, and tables.

**Key sections:**
- **Top stats row**: Total tasks, success rate, avg time, errors — gauges with color-coded progress bars.
- **Observability section**: Requests, avg latency, success rate, memory usage gauges.
- **Tool usage section**: Tool names sorted by usage count, with proportional bars showing relative frequency.
- **Active workflows section**: List of active task IDs, goals, current step, and status.

**Dependencies:**
- React, motion from "framer-motion".
- BarChart3, Zap, Clock, CheckCircle, AlertTriangle, Layers, TrendingUp from "lucide-react".
- GaugeBar, StatRow sub-components (defined inline).
- useAlchemistOS from "@/lib/WebSocketProvider".
- obs = state.observability — the observability data from WebSocket state.

**Important implementation decisions:**
- The observability gauges pull from state.observability, which is updated via WS observability_metrics messages. These messages are generated by roadcast_hardware_metrics() in main.py every 2s.
- Tool usage bars are sorted by count (highest to lowest) and show a percentage width based on the max count.
- Active workflows list shows the 5 most recent tasks with their ID, goal, step number, and status badge.

**Known limitations and potential bugs:**
- state.observability is never fully populated in the current implementation. While roadcast_hardware_metrics() constructs an observability object, the observability_metrics WS message type is handled by the frontend (see WebSocketProvider.tsx), but it's unclear if the backend actually sends this message consistently. The admin panel may show default zeros.
- Tool usage data depends on state.observability.tool_usage, which is populated from the same observability metrics. If observability is empty, the tool usage section shows "No tool usage data."
- Active workflows depend on state.observability.active_workflows, which is also from observability metrics. If that's empty, the section shows "No active workflows."

---
