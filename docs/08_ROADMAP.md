## Phase 8: Roadmap

This document outlines the planned feature roadmap and priorities for Alchemist OS, based on the gap analysis between implemented functionality and the project vision.

### 8.1 Priority Hierarchy

| Priority | Label | Description |
|---|---|---|
| **P0** | Critical Path | Must-have for alpha release; blocks core functionality |
| **P1** | High Impact | Significantly improves user experience; needed for demo |
| **P2** | Medium Priority | Important but not blocking; can be delayed to beta |
| **P3** | Low Priority | Nice-to-have; future enhancement |

### 8.2 Phase-by-Phase Roadmap

#### Phase 9: Core Agent Orchestration (P0)
**Goal**: Wire the agent execution pipeline so Path A and Path B work end-to-end.

| Task | Priority | Dependencies |
|---|---|---|
| Wire `AgentRegistry.send_message()` between agents | P0 | `base_agent.py`, `AgentRegistry` singleton |
| Implement `SupervisorAgent.dispatch()` to route to BrowserAgent/SystemAgent/MemoryAgent/VoiceAgent | P0 | `SupervisorAgent`, agent registry, tool mappings |
| Fix executor step-to-tool mapping so planner steps trigger actual tool calls | P0 | `executor/executor.py`, `ToolRegistry`, all tool modules |
| Implement human-in-the-loop confirmation before critical tool execution | P0 | WS `pending_confirmation` message, backend validation, frontend overlay |
| **Success metric**: User can say "Open Chrome" and Chrome launches; "Take screenshot" captures and analyzes screen |

#### Phase 10: Frontend-Backend Communication (P0)
**Goal**: All UI components receive real-time data from the backend.

| Task | Priority | Dependencies |
|---|---|---|
| Backend sends `plan_created` WS message after TaskPlanner generates a plan | P0 | `TaskPlanner.plan()`, `main.py` WebSocket handler |
| Backend sends `step_start` / `step_complete` messages during executor run | P0 | `AgentExecutor`, `SupervisorAgent` |
| Backend sends `speech_start` / `speech_end` messages for TTS lifecycle | P0 | `VoiceEngine`, `main.py` lifespan |
| Backend sends `vision_update` messages with screenshot analysis | P0 | `vision/analyzer.py`, `broadcast_hardware_metrics()` pattern |
| Backend sends `pending_confirmation` message before tool execution | P0 | Gap analysis Section 6.4 |
| **Success metric**: Orb transitions through thinking→executing→idle; vision panel shows detected apps; conversation history populates |

#### Phase 11: Tool Expansion (P1)
**Goal**: Expand from 1 working tool to 10+ functional tools.

| Task | Priority | Dependencies |
|---|---|---|
| Implement `click_drag_click` in `backend/tools/computer.py` using PyAutoGUI | P1 | PyAutoGUI, `computer.py` structure |
| Implement `type_text` keyboard simulation | P1 | `pyautogui.write()`, `backend/tools/computer.py` |
| Implement `scroll_page` for web navigation | P1 | PyAutoGUI scroll or browser-specific |
| Implement `search_web` using default browser | P1 | `webbrowser.open()` or default browser URI |
| Implement `open_file` with associated program | P1 | `os.startfile` or `subprocess` based on file type |
| Implement `browser_automation` basic navigation | P1 | Playwright or Selenium integration |
| **Success metric**: 5+ tools fully functional and testable via planner steps |

#### Phase 12: Voice Pipeline Enhancements (P1)
**Goal**: Make voice interaction fully interruptible and responsive.

| Task | Priority | Dependencies |
|---|---|---|
| Make `VoiceEngine.interrupt()` actually stop TTS playback across all providers | P1 | `pyttsx3.stop()`, `edge-tts` cancellation, `elevenlabs` pause API |
| Check `is_interrupted` flag during `VoiceEngine.speak()` path | P1 | Add flag checks in speak loop |
| Wire frontend `speech_start`/`speech_end` messages from backend | P1 | Backend WS message sending (Phase 10) |
| Add wake word sensitivity configuration | P2 | `settings.WAKE_WORD_PHRASE` expansion |
| Add TTS provider auto-fallback (if one fails, try next) | P2 | `ProviderManager` factory pattern |
| **Success metric**: User can say "Stop" or interrupt with wake word and TTS ceases immediately |

#### Phase 13: Database and Memory Improvements (P2)
**Goal**: Fix gaps in the 14-table SQLite schema and improve memory management.

| Task | Priority | Dependencies |
|---|---|---|
| Add writers for `agent_messages` table (persist message bus) | P2 | `MemoryManager`, `AgentRegistry` |
| Fix `agent_metrics` table — populate per-agent fields or remove unused table | P2 | `MemoryManager.get_agent_metrics()` |
| Fix `tool_metrics` race condition under concurrency | P2 | Transactions or locking |
| Add database backup routine to setup | P3 | Cron/task scheduler, cloud backup |
| Add schema migration support (Alembic or similar) | P3 | Migration scripts |
| **Success metric**: All 14 tables have inbound writers; no race conditions; regular backups possible |

#### Phase 14: Frontend Polish and UX (P2)
**Goal**: Fix gaps between UI component expectations and backend data.

| Task | Priority | Dependencies |
|---|---|---|
| Add WebSocket auto-reconnect logic | P2 | `WebSocketProvider.useEffect` retry |
| Make orb `audioLevel` prop responsive to microphone input | P2 | Audio level analysis from STT or microphone |
| Fix admin panel: populate tool usage and active workflows from observability metrics | P2 | `broadcast_hardware_metrics()` observability data |
| Fix StatusPanel: vision data, current tool display | P2 | Backend WS messages (Phase 10) |
| Remove dead component `Orb.tsx` (unused, `AICoreOrb.tsx` used instead) | P3 | Component cleanup |
| **Success metric**: All panels display live data; orb reflects all state transitions; no "dead" UI sections |

#### Phase 15: Multimodal and Vision (P2)
**Goal**: Enhance screen analysis and visual understanding.

| Task | Priority | Dependencies |
|---|---|---|
| Add fallback LLM for vision if Groq is unavailable | P2 | Alternative provider or local model |
| Improve `analyze_screen()` prompt output reliability | P2 | Prompt engineering, JSON validation |
| Add multi-monitor screenshot support | P2 | `pyautogui` multi-monitor aware |
| Add real-time screen monitoring (periodic screenshots + analysis) | P3 | Background thread, scheduling |
| **Success metric**: Vision analysis works reliably; can identify applications and summarize on-screen content |

#### Phase 16: Learning Guide and Developer Onboarding (P3)
**Goal**: Make it easy for new developers to understand and contribute to the codebase.

| Task | Priority | Dependencies |
|---|---|---|
| Create `docs/09_LEARNING_GUIDE.md` with code navigation, run steps, debugging tips | P3 | All existing docs |
| Add inline code comments to critical path files | P3 | `main.py`, `planner.py`, `executor.py` |
| Add "quick start" onboarding script | P3 | Shell script automating setup |
| **Success metric**: New developer can clone, setup, and make their first contribution within 1 hour |

### 8.3 Milestone Timeline

| Milestone | Target | Deliverables |
|---|---|---|
| **M1: Alpha Release** | 4 weeks from start | Core agent orchestration wired (P0); basic tool support (launch_application, screenshot, analyze_screen); frontend-backend WS communication for core messages; system usable for "open app → analyze → speak" flows |
| **M2: Beta Release** | 8 weeks from start | 5+ tools functional; voice interruptible; all UI panels populated with live data; database schema fixes; stable WS auto-reconnect |
| **M3: Release Candidate** | 12 weeks from start | All P0-P1 items complete; learning guide documented; multimonitor vision support; production hardening (HTTPS, backup, cost monitoring) |
| **M4: 1.0 Release** | 16 weeks from start | All features from roadmap complete or deferred to post-1.0; comprehensive learning guide; developer onboarding < 30 minutes |

### 8.4 Success Metrics Summary

| Metric | Target | Current Status |
|---|---|---|
| End-to-end "open app" flow | User says "Open Chrome"; Chrome launches | ❌ Partially works (launch_application tool exists but not wired from planner) |
| Orb state transitions | idle → listening → thinking → executing → idle | ❌ Backend never sends most message types |
| Vision analysis on demand | User triggers; Groq identifies apps on screen | ⚠️ Function exists but never called in main loop |
| Voice interruptibility | User says "Stop"; TTS ceases immediately | ❌ Not wired; `interrupt()` only stops pygame |
| Conversation history | 20+ exchanges stored and displayed | ✅ Works via WS `chat_message` |
| Hardware metrics live display | CPU/RAM gauges update every 2s | ✅ Works via `broadcast_hardware_metrics()` |

### 8.5 Risk Mitigation

| Risk | Likelihood | Impact | Mitigation |
|---|---|---|---|
| GROQ API cost overruns | Medium | High | Set API budget alerts; implement query caching; add local LLM fallback |
| SQLite concurrency issues under load | Medium | Medium | Retry logic exists; consider switching to PostgreSQL for multi-user |
| Wake word thread reliability | High | Low | Daemon thread terminates on exit; add restart logic; test thoroughly |
| pygame blocking degrades UI responsiveness | Medium | Medium | Refactor TTS to thread; monitor event loop latency |
| Frontend-backend WS mismatch (most critical) | High | High | Roadmap Phase 10 explicitly addresses this; prioritize WS message wiring |
| Incomplete requirements.txt causing import failures | Medium | Medium | Use root requirements.txt; pin versions; document known missing packages |

---