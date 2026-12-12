# Phase 2 — System Architecture Reconstruction

This document reconstructs the **actual** architecture of Alchemist OS as verified from source code. It distinguishes what is implemented from what the original vision/documentation describes.

> **Rule observed:** No application source code was modified. All diagrams and descriptions are derived from reading the repository.

---

## 1. High-Level Architecture

Alchemist OS is a two-process system:

- **Backend (Python/FastAPI)** — the "agentic OS core." Runs on `http://localhost:8000`. Owns the LLM planner, tool registry, agent bus, SQLite memory, voice wake-word daemon, TTS engine, and Playwright browser session.
- **Frontend (Next.js 16 / React 19 / TypeScript)** — the "holographic HUD." Runs on `http://localhost:3000`. Connects to the backend over a single WebSocket (`ws://localhost:8000/ws`). Renders a 3D Three.js orb, conversation panel, execution console, status panel, memory panel, and admin dashboard.

There is **no separate auth service, no message queue, no vector database, and no dedicated API gateway.** The backend is a single monolithic FastAPI process with an in-process SQLite database.

### Mermaid: Overall Architecture

```mermaid
flowchart TD
    subgraph FE [Frontend — Next.js 16 / React 19 — localhost:3000]
        direction TB
        HUD[HUD / AlchemistCore]
        WP[WebSocketProvider — ws://localhost:8000/ws]
        CB[Command Input]
        AP[Admin Panel]
        MP[Memory Panel]
        SP[Status Panel]
        EC[Execution Console]
        ET[Execution Timeline]
        ORB[AICoreOrb — Three.js 3D]
    end

    subgraph BE [Backend — FastAPI — localhost:8000]
        direction TB
        WS[WebSocket /ws]
        ADMIN[Admin REST endpoints /admin/*]
        MET[/metrics Prometheus]
        LIF[lifespan — startup init]
    end

    subgraph CORE [Backend Core — in-process]
        direction TB
        PLAN[TaskPlanner — Groq LLM]
        EXEC[AgentExecutor — step loop]
        SUP[SupervisorAgent — retry/health]
        ORCH[TaskOrchestrator]
        REG[ToolRegistry — name -> callable]
        AREG[AgentRegistry — message bus]
        MEM[MemoryManager — SQLite data/memory.db]
        VOE[VoiceEngine — TTS]
        WW[WakeWordSystem — mic thread]
        BROWSER[BrowserSession — Playwright singleton]
        VISION[Vision — Groq llama-3.2-90b-vision]
    end

    subgraph EXT [External / Local]
        GROQ[Groq API]
        STT[Google STT / Whisper]
        TTS[ElevenLabs / edge-tts / pyttsx3]
        OS[Windows OS — PyAutoGUI / ctypes]
        BROWSER_BIN[Chromium via Playwright]
    end

    HUD <-->|JSON messages| WP
    WP <--> WS
    ADMIN <-->|HTTP| HUD
    WS -->|route message| AREG
    LIF --> WW
    LIF --> VOE
    LIF --> REG
    LIF --> AREG
    LIF --> BROWSER
    PLAN --> MEM
    PLAN --> GROQ
    PLAN --> EXEC
    EXEC --> REG
    SUP --> REG
    AREG --> SUP
    AREG --> PLAN
    AREG --> BROWSER
    AREG --> MEM
    AREG --> VOE
    REG --> BROWSER
    REG --> OS
    REG --> VISION
    WW -->|planner_callback| PLAN
    WW --> VOE
    VISION --> GROQ
    MEM -->|sqlite| DB[(data/memory.db)]
```

---

## 2. Subsystem Descriptions

### 2.1 Frontend Architecture

| Aspect | Detail |
|---|---|
| **What it does** | Renders the Alchemist OS HUD: conversation, memory stream, execution console/timeline, system status, 3D orb, admin dashboard, and a permission-authorization overlay for protected actions. |
| **Why it exists** | Unified user interface for voice/text commands and system observability. |
| **Files** | `frontend/src/app/page.tsx` (root HUD), `frontend/src/app/layout.tsx` (root layout + Geist fonts), `frontend/src/app/globals.css`, `frontend/src/app/admin/page.tsx` (admin dashboard, fetches `/admin/system`), `frontend/src/app/admin/layout.tsx` (admin shell — nav links NOT wired to actual routes), `frontend/src/lib/WebSocketProvider.tsx` (WebSocket context + `useAlchemistOS` hook), `frontend/src/components/*.tsx` (TopBar, MemoryPanel, StatusPanel, ExecutionConsole, ExecutionTimeline, AlchemistCore/AICoreOrb, Orb [unused], AdminPanel). |
| **Depends on** | Backend WebSocket at `ws://localhost:8000/ws`; `/admin/system` REST endpoint. |
| **Called by** | Browser loads `http://localhost:3000`. Next.js dev server (`npm run dev`). |
| **Calls** | WebSocket `send(JSON.stringify({text: msg}))`; `confirm_action` sends `{type: confirm_action/reject_action, task_id}`. |
| **Data in** | WebSocket JSON messages: `plan_created`, `step_start`, `step_complete` [not sent by backend], `chat_message`, `speech_start/end` [not sent], `metrics_update` [not sent], `hardware_metrics`, `vision_update` [not sent], `wake_word_state`, `status_update`, `pending_confirmation` [not sent], `observability_metrics`. |
| **Data out** | `{text: string}`; `{type: "confirm_action"|"reject_action", task_id}`. |
| **Errors** | JSON parse errors logged to console; WebSocket close sets `ws = null` (no auto-reconnect). |
| **Functional?** | PARTIALLY. UI renders and connects to WS, but many message types it handles (`step_complete`, `speech_start`, `vision_update`, `pending_confirmation`) are never emitted by the backend, so those UI states are dead. Admin page fetches `/admin/system` which works. |

### 2.2 Backend Architecture

| Aspect | Detail |
|---|---|
| **What it does** | Single FastAPI process that owns the whole agentic OS: LLM planning, tool execution, agent message bus, SQLite memory, voice wake-word daemon, TTS playback, browser automation, vision analysis, and observability metrics broadcast. |
| **Why it exists** | Central orchestration layer between user intent (voice or text) and OS/browser actions. |
| **Entry point** | `backend/main.py` (`uvicorn main:app --host 0.0.0.0 --port 8000`). |
| **Depends on** | `backend/core/config.py`, `backend/core/logger.py`, `backend/core/providers.py`, `backend/database/database.py`, `backend/planner/planner.py`, `backend/executor/executor.py`, `backend/orchestration/orchestrator.py`, `backend/agents/*`, `backend/tools/*`, `backend/vision/*`, `backend/voice/*`. |
| **Called by** | Uvicorn; frontend WebSocket; admin HTTP clients. |
| **Calls** | Groq API (LLM + vision); Google STT / Whisper; pyttsx3/edge-tts/ElevenLabs (TTS); Windows OS (PyAutoGUI, ctypes, subprocess); Playwright Chromium. |
| **Data in** | WebSocket `{text}`, `{type: confirm_action/reject_action, task_id}`; HTTP admin queries. |
| **Data out** | WebSocket JSON broadcasts; HTTP JSON responses; TTS audio; OS/browser side effects. |
| **Errors** | Per-endpoint try/except; WebSocket disconnect handled; `broadcast_hardware_metrics` swallows all exceptions; config `validate()` raises at import if `GROQ_API_KEY` missing (hard crash on startup). |
| **Functional?** | PARTIALLY. Core HTTP admin endpoints work. WebSocket text → planner → response works IF `GROQ_API_KEY` is valid. Confirmation flow, vision broadcast, and several UI message types are not implemented. |

**Lifespan startup sequence** (`main.py:139-227`):
1. Import/register all tool modules → `registry.print_registry_audit()`.
2. Instantiate `VoiceEngine`, `TaskPlanner`, `WakeWordSystem`.
3. Register 7 agents in `AgentRegistry`.
4. Set module globals `global_voice_engine`, `global_wake_word`.
5. Start `WakeWordSystem.start()` (daemon thread).
6. Start `asyncio.create_task(broadcast_hardware_metrics())` (2s loop).
On shutdown: cancel metrics task, `global_wake_word.stop()`.

### 2.3 AI / LLM Architecture

| Aspect | Detail |
|---|---|
| **Provider** | Groq API, model `llama-3.3-70b-versatile` (`providers.py:33`). |
| **Abstraction** | `BaseLLMProvider` → `GroqLLMProvider`, `LocalLLMProvider` (Ollama + mock fallback). Selected by `ProviderManager.get_llm_provider()` based on `settings.LLM_PROVIDER` (default `groq`). |
| **Planner** | `TaskPlanner.process_request()` builds a system prompt (base + injected context: profile, projects, tasks, conversations, preferences, past experiences), calls LLM with `response_format={"type": "json_object"}`, parses with `extract_and_parse_json()`, then hands steps to `AgentExecutor.execute_task()`. |
| **Vision** | `vision/analyzer.py` calls Groq `llama-3.2-90b-vision-preview` with a base64-encoded screenshot + prompt; returns structured JSON observation. |
| **Offline fallback** | `LocalLLMProvider._mock_offline_completion()` maps keywords ("open google", "screenshot", "time", etc.) to canned tool steps so the planner never fully crashes offline. |
| **Context injection** | `TaskPlanner._build_context_prompt()` queries `memory_manager` for profile name, active projects + tasks, recent 5 conversations, all preferences, and 2 similar past experiences (keyword match on longest word > 4 chars). |
| **PlannerAgent path** | `agents/planner_agent.py` re-implements the LLM call inline (does NOT delegate to `TaskPlanner.process_request`), builds its own dynamic prompt, parses JSON, broadcasts `plan_result`, speaks `thought` via voice_agent, and calls `orchestrator.route_task()` if steps exist. |

**Used by:** websocket handler (`main.py`), WakeWord planner_callback (`main.py`), `PlannerAgent.process`.

### 2.4 Voice Input / Output Pipeline

| Aspect | Detail |
|---|---|
| **Wake word** | `WakeWordSystem` (`voice/wake_word.py`) — threaded `speech_recognition` microphone loop. State machine: `sleeping` → `listening` (hears "alchemist") → `thinking` → `speaking` → `sleeping`. 15-second listening timeout. Interruption on word "stop". |
| **STT** | `ProviderManager.get_stt_provider()` → `GoogleSTTProvider` (default, `recognize_google`) or `LocalWhisperSTTProvider` (faster-whisper/whisper, Sphinx fallback). |
| **LLM planning** | Wake word audio text → `planner_callback` (defined in `main.py`) → `TaskPlanner.process_request()` (runs via `asyncio.run_coroutine_threadsafe` on main loop). |
| **TTS** | `VoiceEngine.speak()` (`voice/engine.py`) → `ProviderManager.get_tts_provider()` (default `pyttsx3`, options `edge_tts`, `elevenlabs`) → writes `data/response.wav` → plays via `pygame.mixer.music` (blocking `while get_busy()` loop). |
| **Interrupt** | `VoiceEngine.interrupt()` stops pygame music; wake word calls it on "stop". |
| **Broadcast** | Wake word state transitions broadcast `status_update` (idle/listening/stt/tts) to WebSocket clients via `run_coroutine_threadsafe`. |
| **Errors** | Microphone `OSError` → 5s backoff + reconnect. `UnknownValueError` ignored. `RequestError` logged. TTS failures fall back down provider chain (ElevenLabs → edge-tts → pyttsx3). |
| **Functional?** | PARTIALLY. Wake word + STT + TTS path works locally on Windows with a mic and default TTS voice. ElevenLabs requires a real API key (default env has placeholder). Interruption logic exists but is coarse (global `is_interrupted` flag not checked mid-speech). |

### 2.5 Agent Architecture

| Aspect | Detail |
|---|---|
| **Message bus** | `AgentRegistry` (`agents/registry.py`) — singleton dict `name -> BaseAgent`. `route_message(message)` delivers to one agent or broadcasts to all except sender. |
| **Message format** | `AgentMessage` dataclass (`agents/base_agent.py`): sender, receiver, task_id, priority, payload, timestamp. |
| **Base agent** | `BaseAgent.__init__` writes metrics row to `agent_metrics` table on construction. `handle_message()` calls `process()`, updates task_count/failure_count/response_time, writes metrics. `send_message()` persists to `agent_messages` table and routes via registry (`asyncio.create_task`). |
| **Agents** | `planner_agent` (plans), `supervisor_agent` (executes steps with retries), `browser_agent` (runs browser tools), `system_agent` (runs system tools), `memory_agent` (save/retrieve memory), `voice_agent` (speak). |
| **Two parallel execution paths** | Path A (websocket): websocket → `AgentRegistry.route_message` → `PlannerAgent` → `MemoryAgent` → `PlannerAgent` (memory_results) → `orchestrator.route_task` → `SupervisorAgent` → `BrowserAgent`/`SystemAgent` → `registry.execute` → tools. Path B (wake word / direct): `TaskPlanner.process_request` → `AgentExecutor.execute_task` → tools directly (bypasses supervisor/orchestrator/agents entirely). |

### 2.6 Planner and Executor

**Planner** (`planner/planner.py`):
- `TaskPlanner.process_request(user_text, broadcast_func)` — async. Saves user conversation, builds context prompt, calls Groq, parses JSON `{goal, steps, thought}`. If no steps → conversational reply. If steps → creates `agent_task` in SQLite, broadcasts `plan_created`, runs `AgentExecutor.execute_task(task_id)`, saves assistant reply, triggers background memory extraction (`_extract_memory_background` — a second Groq call that classifies personal facts/preferences into `semantic_memories`).
- `extract_and_parse_json()` — robust JSON extraction (direct parse, markdown strip, brace matching, regex fallback).

**Executor** (`executor/executor.py`):
- `AgentExecutor.execute_task(task_id)` — iterates steps, calls `registry.execute(tool, args)` for each, broadcasts `step_start`, marks task running/failed/completed, saves `agent_experience` (goal, plan, outcome, success, execution_time, reflections). On failure, stops and returns error; **no retry, no confirmation.**
- `resume_agent_execution(task_id, confirmed, broadcast_func)` — pops a future from `_pending_confirmations` and sets its result. **Never called by `execute_task`** — the confirmation/pending mechanism is not wired.
- `_pending_confirmations: dict = {}` — module-level, never populated.

**Used by:** `TaskPlanner.process_request` (Path B); `resume_agent_execution` called by websocket `confirm_action`/`reject_action` handlers but with no pending future (no-op broadcast only).

### 2.7 Tool Registry

| Aspect | Detail |
|---|---|
| **What** | `ToolRegistry` singleton (`tools/registry.py`): `dict[name, callable]`. `register(name, func)`, `get_tool(name)`, `execute(tool_name, args)` (async), `print_registry_audit()`. |
| **Auto-load** | Module bottom imports `tools.actions`, `tools.browser_agent`, `tools.file_agent`, `tools.system`, `tools.computer`, `tools.desktop_agent` — each module self-registers its functions. `database/database.py` bottom also registers memory functions (`create_project`, `add_task`, `get_tasks`, `update_task_status`, `delete_task`, `save_preference`, `get_all_preferences`, `get_agent_metrics`, `show_successful_workflows`, `show_failed_tasks`, `get_profile`, `save_profile`, `get_memory`, `save_memory`, `save_semantic_memory`, `retrieve_semantic_memories`). |
| **Argument handling** | `execute()` has a long `if/elif` chain mapping tool names to fixed argument positions (e.g. `search_google` → `args.get("query","")`). Fallback `func(**args)`. `inspect.isawaitable` check awaits async tools (Playwright tools are async; most others sync). |
| **Returns** | String result from tool, or `"Error executing tool 'X': ..."` / `"Tool 'X' not found."` on failure. Exceptions are caught and returned as strings (never raised to caller). |
| **Depends on** | All tool modules import `registry` and call `registry.register(...)` at import time. |

### 2.8 Browser Automation

| Aspect | Detail |
|---|---|
| **What** | `BrowserSession` singleton (`tools/browser_agent.py`) — Playwright Chromium (`headless=False`). Lazy init (`_ensure_browser`), force restart on failure (`_force_restart`), retry with exponential backoff (`_retry_playwright`), SSRF URL blocking (`is_url_allowed` blocks localhost/private/link-local). |
| **Tools** | `browser_start`/`open_url`/`navigate_page`, `browser_click`/`click_element`, `browser_type`/`type_into_field`, `browser_get_html`, `browser_close`, `read_page_title`, `extract_page_text`, `navigate_back`, `submit_form`, `search_google`, `open_linkedin`, `open_github`, `open_chatgpt`. All registered in `tools/browser_agent.py` bottom. |
| **Element location** | 3 strategies: `get_by_role` (button/link/textbox/checkbox/searchbox), `get_by_text`, fallback `page.locator(selector)`. |
| **Depends on** | Playwright (`playwright.async_api`), `urllib.parse`, `ipaddress`, `socket`. Chromium browser binary must be installed (`playwright install chromium`). |
| **Errors** | Playwright timeouts/errors caught; `_capture_failure_screenshot` + `_get_html_snippet` logged; `get_html`/`extract_page_text` trigger `_force_restart` on PlaywrightError. Tools return error strings, never raise. |
| **Functional?** | PARTIALLY. Playwright logic looks robust but requires `playwright install chromium` and a display (headless=False → will fail on headless CI/servers). SSRF protection is present. `test_browser.py` is broken (imports nonexistent `browser_navigate`). |

### 2.9 Desktop Automation

| Aspect | Detail |
|---|---|
| **What** | OS-level control: mouse/keyboard (PyAutoGUI), Windows window management (ctypes user32/kernel32), clipboard (ctypes + pyperclip), process enumeration/termination (psutil), folder creation, File Explorer launch, monitor info (PowerShell), screenshot annotation (PIL). |
| **Files** | `tools/computer.py` (move_mouse, click_mouse, double_click, type_text, press_key), `tools/desktop_agent.py` (window enumerate/minimize/maximize/focus, clipboard, processes, kill_process, create_folder, open_file_explorer, get_monitors_info, annotate_screenshot), `tools/actions.py` (create_file, read_file, clipboard, calendar, notes, open_calculator/notepad, launch via webbrowser), `tools/system.py` (launch_application via os.startfile/subprocess). |
| **Safety** | `pyautogui.FAILSAFE = True` (mouse to corner aborts). `file_agent.validate_path()` restricts file ops to `data/`, `workspace/`, `screenshots/` (+ tempdir under pytest). |
| **Errors** | All tools wrapped in try/except returning error strings. |
| **Functional?** | PARTIALLY. Windows-only for ctypes desktop agent and os.startfile. PyAutoGUI screen control works on Windows with a display. `kill_process` and process enumeration are powerful/destructive with no user approval. Path validation in file_agent is a good control. |

### 2.10 Vision System

| Aspect | Detail |
|---|---|
| **What** | Captures screen and asks Groq vision model to interpret it. |
| **Files** | `vision/screen.py` (`take_screenshot`, `capture_active_window`, aliases `capture_screen`/`save_screenshot`), `vision/analyzer.py` (`analyze_screen`, `read_screen_text`, `identify_active_window`, `_analyze_image`). |
| **Model** | Groq `llama-3.2-90b-vision-preview`, base64 PNG data URL, temperature 0.1. |
| **Tools registered** | `take_screenshot`, `capture_screen`, `save_screenshot`, `capture_active_window`, `analyze_screen`, `read_screen_text`, `identify_active_window`. |
| **Depends on** | `pyautogui`, `pygetwindow`, `groq`, `base64`, `PIL` (only in desktop_agent.annotate_screenshot, not vision). |
| **Errors** | `analyze_screen` checks `if "Failed" in screenshot_result`. JSON parse failure is logged but raw text returned anyway. Groq exceptions caught → `"Failed to analyze image: ..."`. |
| **Functional?** | PARTIALLY. Requires valid Groq API key and vision model access. Screenshot capture works on Windows. JSON output from model is not strictly enforced (markdown stripped, parse failure tolerated). |

### 2.11 Memory Architecture

| Aspect | Detail |
|---|---|
| **What** | Single SQLite database (`data/memory.db`) managed by `MemoryManager` singleton (`database/database.py`). 15 tables. Short-term (conversations, trimmed to 100), long-term (long_term_memory, semantic_memories with cosine-similarity retrieval), agent state (agent_tasks, agent_experiences, agent_metrics, agent_messages, error_logs, execution_logs, tool_metrics), plus profiles, projects, tasks, preferences. |
| **Files** | `backend/database/database.py`. |
| **Concurrency** | `sqlite3.connect(DB_PATH, check_same_thread=False)`, `_execute_with_retry()` retries "database is locked" up to 5x with 1s sleep. Single shared connection across threads (wake word thread, websocket event loop, planner agent) — race conditions possible. |
| **Depends on** | `settings.DATABASE_PATH`. |
| **Functional?** | PARTIALLY. Schema creation and CRUD work. Shared connection across threads is a latent concurrency bug. No indexes beyond PKs. `retrieve_semantic_memories` does full-table scan + Python cosine similarity (no vector search). |

Full schema detail is in Phase 5 (`docs/05_DATABASE_AND_MEMORY.md`).

### 2.12 WebSocket Communication

| Aspect | Detail |
|---|---|
| **Endpoint** | `WS /ws?api_key=` (`main.py:240`). |
| **Auth** | `api_key` query param. If provided and != `settings.API_KEY` → close 1008. If absent (None) → allowed (dev mode). Frontend connects with no query param. |
| **Manager** | `ConnectionManager` — list of active WebSockets; `connect`/`disconnect`/`send_personal_message`. `ACTIVE_WEBSOCKETS` prometheus gauge if enabled. |
| **Incoming** | `receive_text()` loop. `payload.get("text")` → broadcast user `chat_message`, then `asyncio.create_task(AgentRegistry.route_message(planner_agent plan_task))`. `type == "confirm_action"`/`"reject_action"` → `resume_agent_execution`. |
| **Outgoing (broadcast)** | `chat_message`, `plan_created`, `step_start`, `status_update`, `hardware_metrics` (every 2s), `observability_metrics` (every 2s), `wake_word_state`. |
| **Missing** | `step_complete`, `speech_start/end`, `vision_update`, `pending_confirmation` are handled by frontend but never sent by backend. |
| **Errors** | `WebSocketDisconnect` and generic exceptions → `manager.disconnect`. Send failures logged. |
| **Functional?** | PARTIALLY. Text commands flow through and responses come back. Confirmation, vision, step-complete UI messages are unimplemented. No auto-reconnect on frontend. |

### 2.13 Authentication & Authorization

| Aspect | Detail |
|---|---|
| **Auth** | `settings.API_KEY` (default `alchemist_default_secret`). WebSocket query param only. Admin HTTP endpoints have **no auth**. |
| **Authorization / human approval** | Frontend renders `pending_confirmation` overlay. Backend has `_pending_confirmations` and `resume_agent_execution` but `execute_task` never creates a confirmation → **human approval is not enforced for any tool**, including `delete_file`, `submit_form`, `kill_process`, `move_mouse/click_mouse/type_text` (operator mode). |
| **Weaknesses** | Default API key is a hardcoded secret; CORS `allow_origins=["*"]`; no rate limiting; destructive tools have no confirmation gate in the executor. |
| **Functional?** | BROKEN for its stated purpose. Human-approval UI exists but backend never triggers it. |

### 2.14 External API Integrations

| Service | Use | File | Credential | Status |
|---|---|---|---|---|
| Groq | LLM planning + vision analysis | `providers.py`, `vision/analyzer.py` | `GROQ_API_KEY` | Required; `validate()` crashes startup if missing. Default env value `test_key_here` is invalid → runtime 401 on calls. |
| ElevenLabs | TTS | `providers.py` (`ElevenLabsTTSProvider`) | `ELEVENLABS_API_KEY` | Fallback only; not default (`TTS_PROVIDER=pyttsx3`). |
| Google Speech | STT | `providers.py` (`GoogleSTTProvider`) | None (free quota, IP-based) | Default STT provider. Requires internet. |
| Whisper/faster-whisper | Offline STT | `providers.py` | None | Optional; only if `STT_PROVIDER=whisper` and package installed. |
| edge-tts | Offline/free TTS | `providers.py` | None | Optional fallback. |
| Ollama | Local LLM | `providers.py` (`LocalLLMProvider`) | None | Optional; `LLM_PROVIDER=local`. |
| Playwright/Chromium | Browser automation | `tools/browser_agent.py` | None | Local binary. |
| PyAutoGUI | Desktop control | `tools/computer.py` | None | Local. |

---

## 3. Request Lifecycle (Two Paths)

### Path A — WebSocket text command

```mermaid
sequenceDiagram
    participant U as User
    participant FE as Frontend (WebSocketProvider)
    participant BE as Backend /ws (main.py)
    participant AR as AgentRegistry
    participant PA as PlannerAgent
    participant MA as MemoryAgent
    participant ORCH as TaskOrchestrator
    participant SUP as SupervisorAgent
    participant BA/SA as BrowserAgent / SystemAgent
    participant REG as ToolRegistry
    participant T as Tool (Playwright / OS / FS)
    participant MEM as MemoryManager (SQLite)

    U->>FE: types "open google"
    FE->>BE: WS {text: "open google"}
    BE->>BE: broadcast chat_message (user)
    BE->>AR: route_message planner_agent / plan_task
    AR->>PA: handle_message(plan_task)
    PA->>MA: send_message retrieve_memory
    MA->>MEM: retrieve_semantic_memories
    MA->>PA: reply memory_results
    PA->>PA: LLM call (Groq) + parse JSON
    PA->>BE: broadcast plan_result {goal, steps}
    PA->>ORCH: route_task(task_id, goal, steps)
    ORCH->>SUP: handle_message execute_task
    SUP->>SUP: active_tasks[task_id]
    SUP->>BA/SA: send_message execute_tool
    BA/SA->>REG: execute(tool, args)
    REG->>T: run tool
    T->>REG: result string
    REG->>BA/SA: return
    BA/SA->>SUP: send_message tool_result {success, result}
    SUP->>SUP: _execute_next_step / completed
    SUP->>MEM: update_agent_task_status
```

Note: Path A does **not** broadcast a final assistant `chat_message` to the frontend after tool execution completes; only `plan_result` is sent. The user sees the plan but not the outcome in chat.

### Path B — Wake word / direct planner

```mermaid
sequenceDiagram
    participant U as User (voice)
    participant WW as WakeWordSystem (thread)
    participant STT as STT Provider
    participant CB as planner_callback (main.py)
    participant TP as TaskPlanner
    participant EX as AgentExecutor
    participant REG as ToolRegistry
    participant T as Tool
    participant MEM as MemoryManager
    participant VE as VoiceEngine
    participant FE as Frontend

    U->>WW: speaks "alchemist, open notepad"
    WW->>WW: state sleeping -> listening
    WW->>STT: recognize audio
    STT->>WW: "open notepad"
    WW->>CB: planner_callback(text) [run_coroutine_threadsafe]
    CB->>TP: process_request(text, real_broadcast)
    TP->>MEM: save_conversation(user)
    TP->>TP: _build_context_prompt (profile/projects/convos/prefs/experiences)
    TP->>TP: Groq LLM -> JSON {goal, steps, thought}
    alt no steps
        TP->>MEM: save_conversation(assistant thought)
        TP->>FE: broadcast chat_message (assistant)
    else steps
        TP->>MEM: create_agent_task
        TP->>FE: broadcast plan_created
        TP->>EX: execute_task(task_id)
        EX->>REG: execute(step.tool, step.args) x N
        REG->>T: tool side effect
        T->>REG: result
        EX->>MEM: save_experience (+ status completed/failed)
        EX->>TP: final_result
        TP->>MEM: save_conversation(assistant)
        TP->>FE: broadcast chat_message (assistant) + status_update idle
    end
    TP->>TP: _extract_memory_background [2nd Groq call -> semantic_memories]
    WW->>VE: speak(response)
    WW->>FE: broadcast status_update speaking/idle
    WW->>WW: state speaking -> sleeping
```

---

## 4. Trace: WebSocket → Tool Execution → Response (data flow)

1. Frontend `sendMessage("open notepad")` → WS sends `{"text":"open notepad"}`.
2. `main.py` websocket handler broadcasts `{"type":"chat_message","role":"user","content":"open notepad"}` to all clients.
3. Creates `AgentMessage(sender="websocket", receiver="planner_agent", ..., payload={action:"plan_task", user_text:"open notepad", session_id:"default"})`, `asyncio.create_task(AgentRegistry.route_message(msg))`.
4. `PlannerAgent.process`: action `plan_task`, stores `pending_plans[task_id] = user_text`, sends `AgentMessage` to `memory_agent` action `retrieve_memory`.
5. `MemoryAgent.process`: `retrieve_semantic_memories("open notepad")`, replies `memory_results`.
6. `PlannerAgent.process` (memory_results branch): builds dynamic prompt via `TaskPlanner._build_context_prompt` (queries SQLite for profile/projects/convos/prefs/experiences), appends memory context, calls `self.planner.llm_provider.generate_completion` (Groq), `extract_and_parse_json`.
7. `goal="open notepad"`, `steps=[{"tool":"open_notepad","args":{}}]`. Broadcasts `plan_result` to all WS clients (raw `manager.active_connections` loop, `import json as _json`).
8. Speaks `thought` via voice_agent (`send_message` → persists to `agent_messages`, routes to `VoiceAgent`, which calls `VoiceEngine.speak()` — blocking pygame playback).
9. If steps: `asyncio.create_task(orchestrator.route_task(task_id, goal, steps))` → `SupervisorAgent` → checks agent health → routes to `system_agent` (open_notepad is not in browser list → `system_agent`) → `registry.execute("open_notepad", {})` → `tools.actions.open_notepad()` → `os.system("notepad")` → returns `"Opened Notepad"`.
10. `tool_result` flows back to supervisor; supervisor marks task completed in SQLite (`agent_tasks`). No final assistant chat message is broadcast to the frontend for tool-based Path A.

---

## 5. What Is Implemented vs. What the Vision Claims

| Vision claim | Implemented? | Evidence |
|---|---|---|
| Always-on voice interface with TTS | PARTIALLY | Wake word + TTS exist (`voice/wake_word.py`, `voice/engine.py`) but default TTS is pyttsx3, not ElevenLabs; no continuous "background companion" loop beyond the wake-word thread. |
| "Hey Alchemist" wake word | PARTIALLY | Code triggers on substring `"alchemist"`, not the phrase "Hey Alchemist". |
| Persistent short/long-term memory | PARTIALLY | SQLite tables exist; retrieval is keyword/cosine, not semantic/vector. |
| Autonomous multi-step planning | PARTIALLY | Planner produces JSON steps; executor runs them sequentially with no cross-step variable injection, no retries, no confirmation. |
| Browser automation | PARTIALLY | Playwright session with SSRF protection; headless=False (won't run headless); `test_browser.py` broken. |
| Desktop / operator automation | PARTIALLY | PyAutoGUI + ctypes Windows tools registered; **no human approval gate** for destructive actions (`delete_file`, `kill_process`, `click_mouse`, `type_text`). |
| Vision agent | PARTIALLY | Groq vision + screenshot works; results not broadcast to frontend (`vision_update` never sent). |
| Human approval / control | NOT IMPLEMENTED | Frontend overlay exists; backend `_pending_confirmations` never populated; `execute_task` never pauses for confirmation. |
| Self-improvement / reflection | PARTIALLY | `agent_experiences` table + `save_experience` + background memory extraction exist; no actual reflection/improvement loop that changes behavior. |
| Unified WebSocket interface | PARTIALLY | WS works for text commands; several frontend message types never sent by backend. |
