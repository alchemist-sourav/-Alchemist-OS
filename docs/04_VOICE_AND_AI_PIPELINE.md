## Phase 4: Voice and AI Pipeline Deep Dive

This document provides a comprehensive analysis of the Alchemist OS voice interaction lifecycle, speech-to-text (STT), large language model (LLM) processing, text-to-speech (TTS), wake word detection, and interruption handling.

### 4.1 Voice Interaction Lifecycle

The voice interaction lifecycle in Alchemist OS follows a state-machine pattern orchestrated by the `VoiceEngine` and `WakeWordSystem`. The lifecycle transitions are:

| State | Trigger | Next State | Action |
|---|---|---|---|
| `idle` | Wake word detected | `listening` | `WakeWordSystem` fires, `TaskPlanner` initiates planning |
| `listening` | User speaks (audio captured) | `planning` | `STT` processes audio, `TaskPlanner` generates plan |
| `planning` | STT result available | `executing` | `TaskPlanner` creates execution steps |
| `executing` | Step completes | `idle`/`listening` | `AgentExecutor` runs tools, `SupervisorAgent` orchestrates |
| `speaking` | `VoiceEngine.speak()` called | `idle` | TTS plays audio, then returns to `idle` |
| `interrupted` | `VoiceEngine.interrupt()` called | `idle` | Audio stops, state resets |

**Important implementation decisions:**
- The `WakeWordSystem` runs as a **daemon thread** started in `main.py` lifespan (`WakeWordSystem.start()`). This means it does not block the FastAPI startup, but also means it will be abruptly terminated when the process exits.
- The `VoiceEngine` is instantiated **twice**: once in `main.py` lifespan (`global_voice_engine = VoiceEngine()`) and once in `VoiceAgent.__init__()` (`self.engine = VoiceEngine()`). This creates two independent TTS pipelines, which can lead to state desynchronization.
- The `interrupt()` method only stops `pygame.mixer.music` — it does **not** stop the underlying TTS provider (e.g., pyttsx3). The `is_interrupted` flag is set but never checked within the `speak()` path, making the interrupt mechanism partially wired.

**Known limitations and potential bugs:**
- **Two VoiceEngine instances**: Inconsistent TTS state between `global_voice_engine` and `VoiceAgent.instance.engine`. If both speak simultaneously, they share the `pygame.mixer` singleton, causing audio conflicts.
- **`interrupt()` not fully effective**: Only stops pygame mixer; does not propagate to pyttsx3 or edge-tts providers. The `is_interrupted` flag is set but never read during playback.
- **No auto-reconnect for wake word**: If the wake word thread dies, it is not automatically restarted. The system requires a full restart.
- **`GROQ_API_KEY` required at import time**: `core/providers.py` loads `Settings()` at module level, which validates `GROQ_API_KEY` is not empty. If the key is missing, the entire module fails to import, breaking the planner, vision, and any code that depends on `ProviderManager`.

---

### 4.2 Speech-to-Text (STT)

Alchemist OS uses the `ProviderManager` abstraction to select an STT provider at runtime based on `settings.STT_PROVIDER`. Three providers are supported:

| Provider | Configuration | Key Behavior |
|---|---|---|
| **pyttsx3** (default) | `settings.STT_PROVIDER = "pyttsx3"` | Uses microphone via `speech_recognition` library; local, offline processing. |
| **edge-tts** | `settings.STT_PROVIDER = "edge-tts"` | Windows edge speech API; requires internet, supports custom voices. |
| **elevenlabs** | `settings.STT_PROVIDER = "elevenlabs"` | Cloud-based TTS (note: labeled STT in config but is actually TTS provider). |

**Important implementation decisions:**
- The `ProviderManager.get_stt_provider()` factory method instantiates the selected provider and returns it as a unified interface.
- All providers expect microphone input via `speech_recognition.Microphone()` with `pause_threshold = 0.8` seconds of silence to detect end of utterance.
- The STT result is sent to the backend via WebSocket `chat_message` or `plan_created` message type, containing the recognized text and optional intent.

**Known limitations and potential bugs:**
- **pyttsx3 as STT provider name confusion**: The `settings.STT_PROVIDER` label is historically named for "Speech-To-Text" but the actual implementations may overlap with TTS capabilities. The pyttsx3 provider is primarily a TTS engine but can be repurposed for STT via the `speech_recognition` wrapper.
- **No STT provider fallback**: If the selected provider fails (e.g., no microphone permissions, API key invalid for elevenlabs), the system logs the error and returns no text. There is no automatic fallback to a secondary provider.
- **`pause_threshold = 0.8`**: This fixed threshold may not suit all speaking styles. Fast speakers may be cut off; slow speakers may cause excessive waiting before the STT call is sent.
- **No real-time audio level feedback**: The STT pipeline does not expose audio levels to the frontend, so the `AICoreOrb` audioLevel prop remains at 0 (see Section 3.5).

---

### 4.3 Large Language Model (LLM) Processing

The LLM pipeline is the central "brain" of Alchemist OS. All agent reasoning, planning, and decision-making flows through the Groq API using the `llama-3.2-90b-vision-preview` model.

**Important implementation decisions:**
- **ProviderManager factory** (`core/providers.py`): The `get_llm_provider()` method returns a `Groq` client instance initialized with `settings.GROQ_API_KEY`. The model is hardcoded as `llama-3.2-90b-vision-preview` with `temperature = 0.1`.
- **TaskPlanner context injection** (`backend/planner/planner.py`): The `TaskPlanner.plan()` method injects conversation history, active goal, and tool usage context into the prompt. The planner outputs JSON-structured steps that the executor interprets.
- **JSON planning**: The planner prompt explicitly asks the model to output a JSON array of steps, each with `tool`, `args`, and `description`. The executor then parses this JSON to run each step sequentially.
- **No LLM provider fallback**: If the Groq API is unavailable or rate-limited, the system has no alternative LLM. The planner and all agent reasoning will fail.

**Known limitations and potential bugs:**
- **Groq API key required at import time**: `core/config.py` `Settings.validate()` only checks that `GROQ_API_KEY` is not empty, but does not verify it's valid. If the key is invalid, every LLM call will fail with an API error.
- **Temperature 0.1**: Low temperature makes the model more deterministic but may reduce creativity in open-ended conversational modes.
- **No streaming responses**: The LLM calls are synchronous (blocking). In an async FastAPI event loop, this can block the event loop during planning/execution, though the impact is mitigated by the typically fast Groq response times.
- **Vision LLM separate from text LLM**: The `llama-3.2-90b-vision-preview` model is used for both text planning and vision analysis (see Section 4.4), but the system has no separate text-only LLM fallback if vision is not needed.

---

### 4.4 Text-to-Speech (TTS)

The TTS pipeline is owned by `VoiceEngine` in `backend/voice/engine.py`. The provider is selected based on `settings.TTS_PROVIDER`.

| Provider | Configuration | Key Behavior |
|---|---|---|
| **pyttsx3** | `settings.TTS_PROVIDER = "pyttsx3"` | Local, offline TTS. Uses pygame mixer for playback. Supports voice selection by ID. |
| **edge-tts** | `settings.TTS_PROVIDER = "edge-tts"` | Windows Edge API cloud TTS. Generates a WAV file then plays via pygame. Requires internet. |
| **elevenlabs** | `settings.TTS_PROVIDER = "elevenlabs"` | Cloud-based TTS with high-quality voices. Requires `ELEVENLABS_API_KEY` in env. |

**Important implementation decisions:**
- `VoiceEngine.__init__()` calls `ProviderManager.get_tts_provider()` to select the provider at instantiation.
- The provider's `speak(text)` method writes a temporary WAV file and uses `pygame.mixer.music.load()` + `pygame.mixer.music.play()` to play audio.
- `VoiceEngine.interrupt()` calls `pygame.mixer.music.stop()` to cease playback. As noted in Section 4.1, this does not stop the underlying TTS engine.

**Known limitations and potential bugs:**
- **pygame mixer blocking**: `pygame.mixer.music.play()` starts playback, and the typical pattern is `while pygame.mixer.music.get_busy(): time.sleep(0.1)`. This blocking sleep will block the async Uvicorn event loop during TTS playback, degrading WebSocket responsiveness.
- **Two VoiceEngine instances**: As noted in Section 4.1, having two independent `VoiceEngine` instances means TTS state is not synchronized. The `global_voice_engine` and `VoiceAgent.instance.engine` can both be speaking, and `interrupt()` on one may not affect the other.
- **No provider health check**: The system assumes the configured TTS provider is functional. If the ElevenLabs API key is invalid or the Edge TTS service is down, `speak()` will fail and the user hears nothing.
- **No TTS queue**: Only one TTS request can be processed at a time. Concurrent `speak()` calls will queue implicitly via the pygame mixer, but the order is not guaranteed.

---

### 4.5 Wake Word Detection

The wake word system runs as a separate daemon thread, monitoring audio input for the configured wake word phrase.

**Important implementation decisions:**
- `WakeWordSystem.start()` is called in `main.py` lifespan as `asyncio.create_task()`-wrapped, but the actual implementation may use `threading.Thread` internally.
- The wake word phrase is configured via `settings.WAKE_WORD_PHRASE` (e.g., "Alchemist OS").
- When the wake word is detected, the system transitions from `idle` to `listening` state, sends a `status_update` message via WebSocket, and the `TaskPlanner` begins the planning cycle.

**Known limitations and potential bugs:**
- **Daemon thread lifecycle**: As a daemon thread, the wake word system is terminated immediately when the main process exits, without cleanup. Audio streams may not be properly closed.
- **Single wake word phrase**: Only one wake word phrase is supported. Changing it requires a code restart and `settings` reload.
- **No sensitivity adjustment**: The wake word detection sensitivity is not configurable via environment variables; it is fixed by the underlying model/hardware.

---

### 4.6 Interruption Handling

Interruption in Alchemist OS is a best-effort mechanism. The `VoiceEngine.interrupt()` method sends a signal to stop pygame mixer playback, but the full interrupt chain is not wired.

**Important implementation decisions:**
- The `is_interrupted` flag on `VoiceEngine` is set by `interrupt()` but never checked within `speak()`. This means calling `interrupt()` during ongoing playback has no effect on the current speech.
- The frontend `useAlchemistOS` hook handles `speech_start` and `speech_end` WebSocket messages to update the orb state, but since the backend never sends these messages (as documented in the architecture), the frontend never transitions the orb to/from the "speaking" state automatically.

**Known limitations and potential bugs:**
- **Interrupt not wired to planner/executor**: There is no mechanism to interrupt an ongoing plan execution. If the user says "stop" or "cancel" during tool execution, the system continues the current step and has no cancellation logic.
- **No speech-endedetection during TTS**: The system cannot detect when the user speaks while TTS is playing, because `interrupt()` only stops pygame mixer and does not monitor microphone input for a "user interrupt" phrase.
- **Frontend-backend mismatch**: The frontend expects `speech_start`/`speech_end` messages to update the orb, but the backend never emits these messages. The orb state remains "idle" or "thinking" during TTS playback.
"@