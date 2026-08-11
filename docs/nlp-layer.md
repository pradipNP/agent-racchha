# NLP Layer — Architecture and Future AI Integration

Sprint 5 introduces a **Natural Language Processing (NLP) layer** that sits between the HTTP API and the Command Engine. Its job is to convert conversational user input into normalized command strings the engine already understands (e.g. `"open notepad"`).

## Current Flow

```
POST /command
    │
    ▼
CommandService
    │
    ▼
LanguageProcessor.process(raw_text)   ← Sprint 5 NLP layer
    │
    ▼
CommandEngine.execute(normalized)   ← unchanged since Sprint 2
    │
    ▼
PluginManager → Plugin.execute()
```

## Module Layout

```
backend/app/core/nlp/
├── protocol.py           # LanguageProcessor interface
├── processor.py          # RuleBasedLanguageProcessor (pipeline orchestrator)
├── normalizer.py         # Lowercase, punctuation, whitespace
├── phrase_filter.py      # Polite phrase removal
├── verb_normalizer.py    # launch/start/run → open
└── alias_mapper.py       # text editor → notepad, etc.
```

## Processing Pipeline

The rule-based processor applies steps in a fixed order:

1. **TextNormalizer** — lowercase, strip punctuation, collapse whitespace
2. **PhraseFilter** — remove "please", "can you", etc.
3. **VerbNormalizer** — map synonym verbs to canonical `open`
4. **AliasMapper** — rewrite application aliases and remove filler words (`the`, `a`, `an`)

Example:

```
"Please, can you launch the text editor?"
        ↓
"open notepad"
```

## Why the Command Engine Is Unchanged

The Command Engine expects a **normalized command string**, not raw natural language. By normalizing text *before* the engine, we avoid changing:

- `CommandEngine`
- `CommandParser`
- `CommandRegistry`
- `PluginManager`
- Any plugin implementation

The NLP layer is a **replaceable adapter** at the service boundary.

## Extension Point: `LanguageProcessor`

All processors implement the same protocol:

```python
class LanguageProcessor(Protocol):
    def process(self, raw_text: str) -> str: ...
```

The current implementation is `RuleBasedLanguageProcessor` (deterministic, no external services).

## Replacing or Extending with AI (Future Sprints)

Because `CommandService` depends on `LanguageProcessor` — not on the rule-based class — AI can be introduced without modifying the Command Engine.

### Option A — Full replacement

```python
class AILanguageProcessor:
    def process(self, raw_text: str) -> str:
        # Call local model or intent classifier
        return "open notepad"  # must still return normalized command strings
```

Wire it in `dependencies.py`:

```python
def get_language_processor() -> LanguageProcessor:
    return AILanguageProcessor(model=...)
```

### Option B — Hybrid (recommended for production)

```python
class HybridLanguageProcessor:
    def __init__(self, rules: RuleBasedLanguageProcessor, ai: AILanguageProcessor):
        self._rules = rules
        self._ai = ai

    def process(self, raw_text: str) -> str:
        try:
            return self._rules.process(raw_text)
        except AmbiguousCommandError:
            return self._ai.process(raw_text)
```

Rules handle common, deterministic cases fast and offline. AI handles ambiguous or novel phrasing.

### Option C — AI as fallback enricher

Keep rules as primary. If the engine returns `404 CommandNotSupported`, retry with AI-normalized text. This requires changes only in `CommandService`, still not in `CommandEngine`.

## Contract for AI Implementations

Any future AI processor **must** return strings compatible with `CommandParser`:

- Format: `"<action> <target>"`
- Example valid outputs: `"open chrome"`, `"open task manager"`
- Lowercase normalized text is recommended (the rule pipeline already produces this)

## Testing Strategy

- **Unit tests** per NLP module (`tests/backend/test_nlp_*.py`)
- **Integration tests** via `POST /command` with conversational input
- AI processors can be tested against the same `LanguageProcessor` contract using mock model outputs

## Constraints (Sprint 5)

- No LLMs or external AI services
- No changes to Command Engine or Plugin Manager
- Pure Python standard library (`re`, string operations)
