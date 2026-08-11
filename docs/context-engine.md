# Context Engine — Architecture and Future Memory Engine

Sprint 6 introduces a **Session Context Engine** that tracks short-lived state for the active Racchha AI session. It provides continuity within a running instance without persisting data to disk or a database.

## Request Flow

```
Raw Input
    ↓
Language Processor        (Sprint 5 — normalize text)
    ↓
Context Engine            (Sprint 6 — read/update session state)
    ↓
Command Engine            (Sprint 2 — unchanged)
    ↓
Plugin Manager            (Sprint 3 — unchanged)
```

## Module Layout

```
backend/app/core/context/
├── protocol.py         # ContextStore interface
├── models.py           # SessionContext dataclass
└── context_engine.py   # In-memory implementation
```

## Session State

| Field | Description |
|-------|-------------|
| `session_id` | UUID identifying the current in-memory session |
| `last_normalized_command` | Most recent NLP output (e.g. `"open notepad"`) |
| `last_plugin_executed` | Plugin that handled the last successful command |
| `last_application_referenced` | Target application from the normalized command |
| `timestamp` | UTC time of the last successful context update |

## API

```python
context_engine.update(
    normalized_command="open notepad",
    plugin_executed="SystemPlugin",
    application_referenced="notepad",
)

snapshot = context_engine.get_context()
context_engine.clear()
```

## Design Principles (SOLID)

| Principle | Application |
|-----------|-------------|
| **Single Responsibility** | `ContextEngine` only manages session state |
| **Open/Closed** | New storage backends implement `ContextStore` without changing `CommandService` |
| **Liskov Substitution** | Any `ContextStore` implementation can replace `ContextEngine` in DI |
| **Interface Segregation** | `ContextStore` exposes only `update`, `get_context`, `clear` |
| **Dependency Inversion** | `CommandService` depends on `ContextEngine`, not persistence details |

## Integration Point

`CommandService` orchestrates the pipeline:

1. Normalize raw input via `LanguageProcessor`
2. Read current context via `get_context()` (extension point for follow-up commands)
3. Execute via `CommandEngine`
4. On success, call `update()` with normalized command and execution metadata

The Command Engine and Plugin Manager are **not modified**.

## Persistence Boundary

Sprint 6 is **in-memory only**:

- State is lost when the backend process restarts
- No files, no databases, no external caches
- One singleton `ContextEngine` per process via dependency injection

This is intentional — session context is ephemeral working memory, not long-term memory.

## Future Memory Engine

A future **Memory Engine** can build on the Context Engine without rewriting the command pipeline.

### Layered model

```
┌─────────────────────────────────────┐
│         Memory Engine               │  Long-term: preferences, history, facts
│  (persistent store — future sprint) │
├─────────────────────────────────────┤
│         Context Engine              │  Short-term: last command, last app
│  (in-memory — Sprint 6)             │
├─────────────────────────────────────┤
│    Language Processor → Command Engine │
└─────────────────────────────────────┘
```

### Extension strategies

#### 1. Decorator pattern (recommended)

```python
class PersistentContextEngine:
    def __init__(self, inner: ContextEngine, memory: MemoryEngine):
        self._inner = inner
        self._memory = memory

    def update(self, **kwargs) -> SessionContext:
        snapshot = self._inner.update(**kwargs)
        self._memory.append_event(snapshot)
        return snapshot

    def get_context(self) -> SessionContext:
        return self._inner.get_context()

    def clear(self) -> None:
        self._inner.clear()
```

Wire the decorator in `dependencies.py` — `CommandService` stays unchanged.

#### 2. Implement `ContextStore` with persistence

A `PersistentContextStore` class implements the same protocol, writing through to SQLite or a local file while returning identical `SessionContext` objects.

#### 3. Enrich NLP using context + memory

Before the Command Engine runs:

```python
context = context_engine.get_context()
memory_hints = memory_engine.recall(context.session_id)
normalized = language_processor.process(raw, hints=memory_hints)
```

Example future behavior:

- User: `"open notepad"` → context stores `notepad`
- User: `"open it again"` → NLP + context resolve `"it"` → `"open notepad"`

### Contract stability

Both Context Engine and a future Memory Engine should:

- Return normalized command strings compatible with `CommandParser`
- Avoid modifying `CommandEngine` or `PluginManager`
- Integrate at the `CommandService` orchestration layer

## Testing

- Unit tests: `tests/backend/test_context_engine.py`
- Integration tests: `tests/backend/test_context_integration.py`

Tests use isolated `ContextEngine` instances to avoid cross-test pollution from the process singleton.
