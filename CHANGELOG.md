# Changelog

Racchha AI is in **0.x development**. There is no numbered public release yet. This file records architecture milestones that exist in the current codebase.

## Unreleased (0.x)

Phase 0–2E foundation complete. This is **not** version 1.0 and **not** production-ready.

### Phase 0 — Typed action foundation

- Typed `ComputerAction` schema
- Action validator and safety policy (allowlists, forbidden parameters, goal size limits)
- Structured goal actions instead of free-form shell

### Phase 1 — Computer Control Layer

- Application launching for allowlisted Windows apps
- Window focus / minimize / maximize / close / restore
- Keyboard keys, hotkeys, and text typing
- Explorer path navigation
- UI Automation element actions (click, double-click, right-click, select)
- Goal planner and goal executor wired through CommandService
- Legacy plugin execute path preserved

### Phase 2A — Perception

- Rich `ObservationSnapshot` (foreground window, window list, bounded UIA tree, filesystem context)
- Window, UIA, and filesystem collectors
- Compact observation summaries

### Phase 2B — Semantic UI discovery

- `ElementDiscoveryService` over observed UI trees
- Semantic `UiSelector` matching (name, control type, match mode, visibility/enabled flags)
- Discovery used before UI actions instead of hardcoded coordinates

### Phase 2C — Observe → Act → Observe

- Per-step pre- and post-observation
- Verification against post-action state
- Fail-fast when observation is unusable for UI actions
- Step audit records

### Phase 2D — Computer and browser context

- Compact `ComputerContext` and `GoalContext` on the session
- Observation-driven context updates without storing full UI trees
- Browser URL/title remembered in computer context
- Gemini prompt receives compact computer, browser, and goal context for follow-up references

### Phase 2E — Bounded replanning

- `PlanningProvider` / Gemini replan JSON parsing
- `ReplanPolicy` attempt, action-count, and timeout budgets
- GoalExecutor recovery loop: observe → act → observe → verify → replan when allowed
- Every replanned action re-validated by the same safety validator

### Application shell (ongoing)

- Electron + React + Vite desktop UI
- FastAPI backend
- Speech recognition and TTS pipelines
- Chrome DevTools Protocol infrastructure for browser workflows
- Gemini intent resolution with fallback

## Not in this changelog

Phase 3 (Windows system controls such as brightness/volume/media), vision/OCR, and unlimited autonomous loops are **not implemented**.
