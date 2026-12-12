## Phase 7: Setup Guide

This document provides instructions for setting up, running, and configuring the Alchemist OS system. All analysis is read-only; no source code was modified.

### 7.1 Prerequisites

| Requirement | Version | Notes |
|---|---|---|
| **Operating System** | Windows 10/11 (primary); Linux/macOS may work with limitations | `os.startfile` in `backend/tools/system.py` is Windows-only; PyAutoGUI/PyGetWindow used for computer control |
| **Python** | 3.10+ | Backend FastAPI runs on Python 3.10+ |
| **Node.js** | 20.9+ | Required by the installed Next.js 16 application. |
| **Groq API key** | Required | `GROQ_API_KEY` must be valid; available at <https://groq.com/> |
| **Microphone** | Required | For wake word detection and STT input |
| **Display** | Minimum 1280x720 | For HUD UI rendering; Three.js WebGL required for 3D orb |

### 7.2 Environment Configuration

Copy `.env.example` to `.env` and fill in the required values:

```bash
copy .env.example .env
```

**.env required variables:**

| Variable | Description | Example |
|---|---|---|
| `GROQ_API_KEY` | Groq API key for LLM vision and planning | `gsk_...` |
| `ELEVENLABS_API_KEY` | Optional; required if `TTS_PROVIDER=elevenlabs` | `...` |
| `LOG_LEVEL` | Logging verbosity | `INFO`, `DEBUG`, `WARNING` |
| `FRONTEND_URL` | Frontend development URL | `http://localhost:3000` |
| `API_KEY` | Set a strong random value | Application API authentication secret; never use the code default in a shared/deployed environment. |

**.env optional variables:**

| Variable | Default | Description |
|---|---|---|
| `DATABASE_PATH` | `./data/memory.db` | Path to SQLite database file from `backend/core/config.py`. |
| `WAKE_WORD_TIMEOUT` | `15.0` | Wake-word listening timeout from `backend/core/config.py`. |
| `TTS_PROVIDER` | `pyttsx3` | TTS engine: `pyttsx3`, `edge_tts`, or `elevenlabs` |
| `STT_PROVIDER` | `google` | STT engine: `google` or `whisper` |

**Dependency note:** `backend/requirements.txt` currently contains only three packages and is not enough for the full backend or test suite. The root `requirements.txt` is the project's broader dependency list; validate platform-specific packages on the target OS.

**Node.js note:** Next.js 16 requires Node.js 20.9 or later.

**Security note:** The repository's tracked `development.env` and `production.env` have been removed in the repository-cleanup branch, and local env files are ignored. Removing them from the latest tree does not erase previous Git history. Rotate any credentials that were real.

**Note on `GROQ_API_KEY`**: The `core/config.py` `Settings` class validates that `GROQ_API_KEY` is not empty at module import time. If the key is missing or empty, the entire `core.providers` module will fail to import, breaking the planner, vision, and any code that depends on `ProviderManager`. Ensure the key is valid before running the system.

### 7.3 Backend Installation and Running

```bash
# 1. Create and activate a Python virtual environment
python -m venv .venv
.\.venv\Scripts\activate

# 2. Install backend dependencies
pip install -r requirements.txt

# 3. (Optional) Install frontend dependencies in separate step
#    (see Section 7.4)

# 4. Ensure SQLite data directory exists
mkdir data

# 5. Start the backend server
python -m backend.main
```

**Expected output:**
```
INFO:     Uvicorn running on http://127.0.0.1:8000 (Press CTRL+C to quit)
```

The backend will:
- Start FastAPI on `http://localhost:8000`
- Initialize the SQLite database with all 14 tables
- Load Groq LLM provider (fails if `GROQ_API_KEY` invalid)
- Start WakeWordSystem daemon thread
- Start `broadcast_hardware_metrics()` async loop (every 2s)
- Register all tool modules (actions, browser_agent, file_agent, system, computer, desktop_agent)
- Print registry audit to console
- Instantiate `VoiceEngine()`, `TaskPlanner()`, `WakeWordSystem(...)`
- Register 7 agents in `AgentRegistry`: PlannerAgent, BrowserAgent, SystemAgent, MemoryAgent, VoiceAgent, SupervisorAgent
- Set globals: `global_voice_engine`, `global_wake_word`

**Admin endpoints** (after backend is running):
- `GET http://localhost:8000/admin/system` — system status
- `GET http://localhost:8000/admin/metrics` — observability metrics

**WebSocket endpoint:**
- `ws://localhost:8000/ws` — WebSocket connection for real-time communication
- No `api_key` query parameter required in development mode (backend skips auth check when `api_key` is undefined)

### 7.4 Frontend Installation and Running

```bash
# 1. Navigate to frontend directory
cd frontend

# 2. Install npm dependencies
npm install

# 3. Start the development server
npm run dev
# or: npm start
```

**Expected output:**
```
> alchemist-os@16.2.7 dev
> next dev --turbo

# ready: local: http://localhost:3000
```

The frontend will:
- Connect to `ws://localhost:8000/ws` (WebSocket)
- Render the HUD with 3D orb, conversation panel, execution console, status panel, memory panel, and admin dashboard
- Display default states until backend WS messages arrive

**Note on WebSocket URL**: The frontend hardcodes `ws://localhost:8000/ws`. If the backend runs on a different host/port, modify `frontend/src/lib/WebSocketProvider.tsx` or set the appropriate environment variable (not currently supported — hardcoded URL).

### 7.5 Full System Startup Sequence

1. **Activate Python venv** and `cd` to project root
2. **Start backend**: `python -m backend.main`
   - Backend initializes DB, LLM, agents, tools, wake word, hardware metrics broadcast
   - Backend prints registry audit to console
   - Backend waits for WS connections on port 8000
3. **Open a new terminal** and `cd` to `frontend`
4. **Install dependencies** (first time only): `npm install`
5. **Start frontend**: `npm run dev`
   - Frontend connects to backend WS
   - HUD renders with initial "idle" state
6. **System is now operational**:
   - Wake word system is listening (if configured)
   - Text input via CommandInput sends messages via WS
   - Hardware metrics update every 2s
   - Orb state reflects system status from WS messages

### 7.6 Development Notes

| Issue | Workaround |
|---|---|
| `GROQ_API_KEY` required at import time | Set `.env` `GROQ_API_KEY` before starting backend; do not remove the env var |
| `requirements.txt` incomplete (backend only 3 packages) | Root `requirements.txt` has 200+ packages; use `pip install -r requirements.txt` from project root |
| pygame blocking during TTS | Blocking `while pygame.mixer.music.get_busy(): time.sleep(0.1)` will block the async event loop; consider running TTS in a separate thread |
| Wake word daemon thread | Thread terminates on process exit; no auto-reconnect if it dies |
| Frontend WebSocket hardcoded URL | Must run backend on `localhost:8000` for default config to work |
| No auto-reconnect on WS drop | Refresh page to re-establish connection |
| `agent_messages` and `agent_metrics` tables have no writers | These tables exist but are not populated; ignore or implement if needed |

### 7.7 Troubleshooting

| Symptom | Likely Cause | Fix |
|---|---|---|
| Backend fails to start | Missing `GROQ_API_KEY` in `.env` | Add `GROQ_API_KEY=your_key_here` to `.env` |
| Frontend connects but no state updates | Backend not running, or WS URL mismatch | Ensure backend is running on `localhost:8000` |
| Orb stays "idle" never transitions | Backend not sending `status_update` or `plan_created` messages | This is current — UI expects messages that backend never sends (see docs/06) |
| TTS plays but blocks UI | pygame blocking sleep in `VoiceEngine.speak()` | Interrupt with Ctrl+C or `VoiceEngine.interrupt()` (stops pygame only) |
| `database is locked` errors | Concurrent SQLite access without retry | Retries are implemented (5 attempts with 1s sleep); reduce concurrent access |
| Wake word not detected | `WAKE_WORD_PHRASE` not configured or microphone not working | Check `.env` `WAKE_WORD_PHRASE` and microphone permissions |
| Vision analysis returns errors | Invalid `GROQ_API_KEY` or model rate-limited | Validate key at <https://groq.com/>; wait for rate limit reset |

### 7.8 Production Considerations

- **Database backup**: Regularly backup `data/alchemist.db` — SQLite is a single file at risk of corruption
- **GROQ API cost**: `llama-3.2-90b-vision-preview` is a paid model; monitor usage and set budget alerts
- **Wake word thread**: Daemon thread means abrupt termination on process exit; consider adding restart logic
- **pygame blocking**: For production, refactor TTS to run in a separate thread or process to avoid blocking the event loop
- **WS connection stability**: Consider adding auto-reconnect logic on both backend (Socket.IO) and frontend (useEffect retry)
- **HTTPS/WSS**: For production deployment, terminate SSL at a reverse proxy (nginx, Caddy) and ensure WebSocket connections upgrade properly