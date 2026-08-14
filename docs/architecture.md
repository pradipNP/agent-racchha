# Architecture

Racchha is a Windows computer-use assistant. The user speaks or types natural language. The system plans **validated** actions, observes the desktop, acts, verifies, and may replan within strict budgets.

## Current vs planned

**Current (Phase 0–2E, in this repository):**

- Intent resolution (Gemini + fallback)
- Legacy plugin execute path
- Goal planning and GoalExecutor
- Observation, semantic UI discovery, Computer Control Layer
- Compact computer/browser/goal context
- Bounded replanning
- Chrome/CDP infrastructure
- Speech in / TTS out via the Electron app and FastAPI

**Planned (not implemented):**

- Phase 3 Windows system controls (brightness, volume, media, deeper Settings)
- Phase 4 vision / OCR / screenshot fallback
- Unlimited autonomous loops
- “Any application, any website” coverage

Do not read this document as if Phase 3 already exists.

## Pipeline

```
Speech → POST /command → IntentResolver → CommandService
  ├── mode=execute  → TaskPlanner → TaskExecutor → CommandEngine → Plugins
  └── mode=goal     → GoalPlanner → GoalExecutor
                        → Observation → Computer Control Layer → Verify
                        → bounded Replan (optional) → TTS
```

Conversation, clarify, and unsupported modes return speech without computer control.

## Intent layer

`backend/app/core/intent/`

Gemini receives compact session context and a schema for intents. It must not emit Python, PowerShell, CMD, shell, arbitrary executables, or coordinates. For `mode=goal` it emits `goal_actions` that `parse_goal_actions` validates.

Fallback / passthrough resolvers keep the system usable when Gemini is unavailable, with a narrower command set.

**Gemini decides what outcome the user wants. The Computer Control Layer decides how Windows may safely do it.**

Natural language is not a hardcoded command list. The *internal* action vocabulary is allowlisted and validated.

## CommandService

`backend/app/services/command_service.py`

Loads session context, resolves intents, then:

- **Legacy execute path** — registered plugin commands (for example open notepad, some Chrome/CDP workflows).
- **Goal path** — `GoalPlanner` then `GoalExecutor`, updating `ComputerContext` / `GoalContext`.

## Goal planner and executor

`backend/app/core/goal/`

- `GoalPlanner` validates Gemini (or other) `goal_actions` into a `GoalPlan`.
- `GoalExecutor` runs observe → act → observe → verify.
- On failure, `ReplanPolicy` may allow a `PlanningProvider` (Gemini) to propose remaining actions. Those actions are validated again. Budgets: replan attempts, actions per replan, actions per goal, goal timeout.

## Observation

`backend/app/core/observation/`

Collectors capture foreground/window metadata, a bounded UIA tree, and Explorer path when detectable. Summaries are compact. Full trees are for the current step, not long-term chat memory.

## Computer Control Layer

`backend/app/core/computer_control/`

Typed `ComputerAction` values: launch allowlisted apps, window ops, keys/hotkeys, type text, semantic UI clicks, Explorer navigation, wait, inspect UI.

`action_validator.py` and `safety_policy.py` reject forbidden parameter keys (`shell`, `cmd`, `powershell`, coordinates, …) and enforce allowlists.

UIA (`uia_controller.py`, `element_discovery.py`) matches semantic selectors against the observation tree.

## Browser / CDP

`backend/app/core/automation/` and Chrome plugin

Chrome DevTools Protocol infrastructure exists for Racchha-controlled Chrome sessions. Browser URL/title can be mirrored into `ComputerContext`. This is not a rewrite of Chrome internals and is not a guarantee of every website workflow.

## Context

`backend/app/core/context/`

In-memory `SessionContext` holds recent turns, compact `ComputerContext` (active app, Explorer path, last action, last known browser URL/title), and `GoalContext`. Unknown values stay `None`. The system must not invent state.

## Safety validation

Every initial and replanned action goes through the same validator. Contributors must not add an execution path that skips it.

## Frontend

`frontend/` — Electron main/preload, React UI, microphone / push-to-talk / toggle listening, HTTP client to FastAPI. Speech audio is sent to the backend speech routes; commands go to `/command`.
