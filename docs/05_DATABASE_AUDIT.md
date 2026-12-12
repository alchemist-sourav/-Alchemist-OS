## Phase 5: Database Audit

This document provides a comprehensive analysis of the Alchemist OS SQLite database schema, table structures, data flow, and known implementation issues.

### 5.1 Schema Overview

The Alchemist OS database contains **14 tables** stored in a single SQLite file (path configured via `settings.DATABASE_PATH`, default `data/alchemist.db`). The schema is entirely owned by the `MemoryManager` class in `backend/database/database.py`.

| # | Table Name | Primary Key | Key Columns | Purpose |
|---|---|---|---|---|
| 1 | `profiles` | `key` (TEXT, PK) | `key`, `value` | Simple key-value store for user profiles |
| 2 | `projects` | `id` (INTEGER, AUTOINCREMENT) | `id`, `name`, `description`, `status` | Project organization for tasks |
| 3 | `tasks` | `id` (INTEGER, AUTOINCREMENT) | `id`, `project_id`, `description`, `status` | Individual tasks within projects |
| 4 | `conversations` | `id` (INTEGER, AUTOINCREMENT) | `id`, `timestamp`, `role`, `content` | Short-term conversation history |
| 5 | `long_term_memory` | `id` (INTEGER, AUTOINCREMENT) | `id`, `key`, `value`, `timestamp` | Generic key-value long-term memory |
| 6 | `agent_tasks` | `id` (TEXT, UUID) | `id`, `goal`, `status`, `current_step`, `steps_json`, `created_at`, `completed_at` | Agent orchestration tasks |
| 7 | `agent_experiences` | `id` (INTEGER, AUTOINCREMENT) | `id`, `goal`, `plan`, `outcome`, `success`, `execution_time`, `reflections`, `created_at` | Self-improvement through experience logging |
| 8 | `user_preferences` | `id` (INTEGER, AUTOINCREMENT) | `id`, `category`, `preference_rule`, `created_at` | User preference rules |
| 9 | `semantic_memories` | `id` (INTEGER, AUTOINCREMENT) | `id`, `category`, `content`, `created_at` | Semantic memory retrieval via TF-IDF cosine similarity |
| 10 | `agent_execution_logs` | `id` (INTEGER, AUTOINCREMENT) | `id`, `timestamp`, `session_id`, `request`, `planner_decision`, `selected_tool`, `tool_args`, `execution_result`, `execution_duration`, `success` | Full audit trail of agent step execution |
| 11 | `tool_metrics` | `tool_name` (TEXT, PK) | `tool_name`, `usage_count`, `success_rate`, `average_execution_time`, `failure_rate` | Tool usage analytics and performance tracking |
| 12 | `error_logs` | `id` (INTEGER, AUTOINCREMENT) | `id`, `timestamp`, `exception_type`, `stack_trace`, `component`, `request_context` | Centralized error tracking |
| 13 | `agent_messages` | `id` (INTEGER, AUTOINCREMENT) | `id`, `sender`, `receiver`, `task_id`, `priority`, `payload`, `timestamp` | Internal agent message bus audit log |
| 14 | `agent_metrics` | `agent_name` (TEXT, PK) | `agent_name`, `active_status`, `last_heartbeat`, `task_count`, `failure_count`, `avg_response_time`, `retry_count`, `delegation_count` | Per-agent health and performance metrics |

### 5.2 Table-by-Table Analysis

#### `profiles` (key-value store)
- **Functions**: `save_profile(key, value)`, `get_profile(key)`
- **Operations**: INSERT OR REPLACE, SELECT by key
- **Notes**: Very simple table with only 2 columns. Used for storing simple user settings. No data type validation on `value`.

#### `projects`
- **Functions**: `create_project(name, description)`, `get_active_projects()`
- **Operations**: INSERT with status='active', SELECT WHERE status='active'
- **Notes**: Two default projects are inserted at initialization: "Alchemist OS Tasks" and "Alchemist AI: Test Project". `name` has UNIQUE constraint.

#### `tasks`
- **Functions**: `add_task(project_name, description)`, `get_tasks(project_name)`, `update_task_status(task_id, status)`, `delete_task(task_id)`
- **Operations**: INSERT with project join, SELECT with WHERE filters, UPDATE, DELETE
- **Notes**: Foreign key to `projects(id)`. Cascading deletes not configured — deleting a project does not delete its tasks.

#### `conversations`
- **Functions**: `save_conversation(role, content)`, `get_recent_conversations(limit)`, `trim_conversations(keep_limit)`
- **Operations**: INSERT, SELECT ORDER BY id DESC LIMIT, DELETE keeping last N entries
- **Notes**: `trim_conversations()` keeps the most recent 100 entries by default (configurable). Deletes oldest entries when limit exceeded. Used for short-term conversation history fed to the LLM planner.

#### `long_term_memory`
- **Functions**: `save_memory(key, value)`, `get_memory(key)`
- **Operations**: INSERT OR REPLACE pattern (via individual INSERT), SELECT ORDER BY id DESC LIMIT 1
- **Notes**: Generic key-value store for persistent data. Unlike `profiles`, this table has a timestamp. No uniqueness constraint on `key` — multiple entries can exist for the same key (latest retrieved by DESC id).

#### `agent_tasks`
- **Functions**: `create_agent_task(goal, steps_json)`, `update_agent_task_status(task_id, status)`, `update_agent_task_step(task_id, step_index)`, `get_agent_task(task_id)`
- **Operations**: INSERT with UUID primary key, UPDATE status/completed_at/current_step, SELECT by ID
- **Notes**: Each task has a UUID `id`, a `goal` string, `steps_json` (serialized JSON of execution steps), and tracking of `current_step`. When status is `completed` or `failed`, `completed_at` is set to `CURRENT_TIMESTAMP`.

#### `agent_experiences`
- **Functions**: `save_experience(goal, plan, outcome, success, execution_time, reflections)`, `get_similar_experiences(keyword, limit)`, `get_agent_metrics()`
- **Operations**: INSERT, SELECT with LIKE wildcard on `goal` or `reflections`, aggregate COUNT/SUM/AVG
- **Notes**: Core self-improvement data store. Experiences are logged after each agent task completion. `get_similar_experiences()` uses SQL LIKE matching on `goal` and `reflections`, not full-text search. `get_agent_metrics()` computes success rate and average execution time.

#### `user_preferences`
- **Functions**: `save_preference(category, preference_rule)`, `get_all_preferences()`
- **Operations**: INSERT, SELECT ORDER BY created_at ASC
- **Notes**: Simple preference store. No validation on `preference_rule` format. Used for storing user-defined behavioral rules.

#### `semantic_memories`
- **Functions**: `save_semantic_memory(category, content)`, `retrieve_semantic_memories(query, limit)`
- **Operations**: INSERT, SELECT all rows, then Python-side cosine similarity computation between query token frequency and each memory's token frequency
- **Notes**: Semantic similarity is computed entirely in Python using a **bag-of-words TF-IDF-like cosine similarity**. The query tokenizes the user's search string and compares it against all stored memories. Similarity threshold of >0.0 filters results; if none meet threshold, a loose substring match falls back with score 0.1. Limited to 5 results default.

#### `agent_execution_logs`
- **Functions**: `save_execution_log(session_id, request, planner_decision, selected_tool, tool_args, execution_result, execution_duration, success)`, `get_execution_logs(limit)`
- **Operations**: INSERT with all audit fields, SELECT ORDER BY id DESC LIMIT
- **Notes**: Full step-level audit trail. Every agent step execution is logged here, including the planner's decision, which tool was selected, the tool arguments, the result, duration, and success flag. Used for post-hoc analysis and debugging.

#### `tool_metrics`
- **Functions**: `save_execution_log()` (also updates metrics internally), `get_tool_metrics()`
- **Operations**: INSERT/UPDATE on each execution_log write, SELECT ORDER BY usage_count DESC
- **Notes**: **Auto-updated** by `save_execution_log()` — every time an execution log is saved, the corresponding tool_metrics row is incremented and averages recalculated. Uses a complex recalculation of success_rate by tracking total success counts. `failure_rate = 100.0 - success_rate`. Tool is auto-created on first use with initial rates of 100% or 0% depending on success.

#### `error_logs`
- **Functions**: `save_error_log(exception_type, stack_trace, component, request_context)`, `get_error_logs(limit)`
- **Operations**: INSERT, SELECT ORDER BY id DESC LIMIT
- **Notes**: Simple error tracking. Stores exception type, full stack trace, component name, and request context. No deduplication — same error can be logged multiple times.

#### `agent_messages`
- **Functions**: (No dedicated functions in `MemoryManager` — messages are managed by `AgentRegistry` message bus, not persisted to DB)
- **Notes**: Table exists but appears to have no active writer in the current codebase. The `AgentRegistry` has an in-memory message bus. This table may be intended for future persistence or was planned but not implemented.

#### `agent_metrics`
- **Functions**: `get_agent_metrics()` (returns aggregate across `agent_experiences`, not per-agent metrics from this table)
- **Notes**: Table exists with per-agent tracking fields (`agent_name`, `active_status`, `last_heartbeat`, `task_count`, `failure_count`, `avg_response_time`, `retry_count`, `delegation_count`), but there are **no writer functions** to populate these fields. `get_agent_metrics()` in the code actually queries `agent_experiences` table, not this `agent_metrics` table. This is a discrepancy — the table seems planned but not wired.

### 5.3 Initial Data

At database initialization (`MemoryManager._init_db()`), two default projects are inserted:
- `Alchemist OS Tasks` — description: "Default project for Alchemist OS tasks", status: "active"
- `Alchemist AI: Test Project` — description: "Test project for demos", status: "active"

These projects are the default containers for tasks created via `add_task()`.

### 5.4 Data Flow Relationships

**Primary data flow (agent task execution):**
1. `TaskPlanner.plan()` generates steps → `AgentExecutor` runs each step
2. Each step calls a tool → `save_execution_log()` is called with tool result
3. `save_execution_log()` also updates `tool_metrics` auto-increment and averages
4. After completion, `save_experience()` logs the goal, plan, outcome, success, and execution time
5. `get_similar_experiences()` and `retrieve_semantic_memories()` are used for context injection in future planning cycles

**Secondary data flows:**
- `save_conversation()` adds entries to `conversations`, which are read by `get_recent_conversations()` for LLM context
- `save_profile()` / `get_profile()` for user settings
- `save_semantic_memory()` / `retrieve_semantic_memories()` for long-term conceptual knowledge

### 5.5 Known Limitations and Potential Bugs

| Issue | Impact |
|---|---|
| **`agent_messages` table has no writer** | The table exists but no code writes to it. The in-memory `AgentRegistry` message bus is used instead. This table is effectively dead storage. |
| **`agent_metrics` table has no writer** | Same as above — the table schema exists with per-agent tracking fields, but no functions populate them. `get_agent_metrics()` actually queries `agent_experiences`, creating confusion. |
| **SQLite concurrency — `_init_db` not thread-safe** | `MemoryManager.__init__()` creates the connection with `check_same_thread=False`, allowing cross-thread access. However, `_init_db()` is called in `__init__` and assumes single-threaded initialization. The `broadcast_hardware_metrics()` async task in `main.py` reads/writes the database concurrently. |
| **Database lock retries** | `_execute_with_retry()` retries 5 times with 1-second sleep on "database is locked" errors. If the lock persists, the entire operation fails after 5 retries. No exponential backoff — fixed 1-second delay. |
| **`tool_metrics` auto-update race condition** | `save_execution_log()` reads `tool_metrics`, computes new averages, and writes back — all in the same connection. If two execution logs run concurrently for the same tool, the second read may see stale counts, leading to incorrect averages. No transaction isolation. |
| **No database backup/export** | SQLite is a single file, but there is no backup mechanism. Corruption or accidental deletion results in data loss. |
| **`long_term_memory` key uniqueness not enforced** | Multiple rows can have the same `key`. `get_memory()` only returns the latest (ORDER BY id DESC LIMIT 1), potentially silently dropping older entries with the same key. |
| **`conversations` trim logic keeps most recent 100** | If the system runs for extended periods without manual cleanup, the oldest conversations are lost. No way to recover trimmed entries. |
| **No migration system** | Schema changes require manual ALTER TABLE commands. No Alembic or similar migration tooling is configured. |
| **`error_logs` can grow unbounded** | No automatic cleanup or archiving. In a 24-hour endurance test, this table could grow to hundreds of thousands of rows. |

### 5.6 Summary

The SQLite database provides a comprehensive 14-table schema covering user profiles, project/task management, conversation history, agent orchestration, experience/learning, tool metrics, error tracking, and semantic memory. The schema is well-structured for a personal OS use case.

**Critical gaps:**
1. `agent_messages` and `agent_metrics` tables exist but have no writers — they are effectively dead storage.
2. `tool_metrics` auto-update has a race condition under concurrency.
3. No database migration or backup system.
4. `long_term_memory` allows duplicate keys without warning.

**Recommendations:**
- Add writers for `agent_messages` and ensure `agent_metrics` is properly populated (or remove the unused table).
- Implement proper transactions or locking for `tool_metrics` updates.
- Add a simple backup step to the setup routine.
- Enforce key uniqueness in `long_term_memory` or handle duplicates explicitly.