# Roadmap

Racchha is building toward a general-purpose Windows computer-use assistant. Completed phases are in the current tree. Later phases are **not** implemented.

## Completed

- [x] Phase 0 — Typed action foundation and validation
- [x] Phase 1 — Computer Control Layer
- [x] Phase 2A — Perception / rich observation
- [x] Phase 2B — Semantic UI discovery
- [x] Phase 2C — Observe → Act → Observe
- [x] Phase 2D — Computer + browser context
- [x] Phase 2E — Bounded observe → act → observe → verify → replan

## Upcoming

### Phase 3 — Windows system controls

- [ ] Brightness
- [ ] Volume
- [ ] Media controls
- [ ] Broader Windows Settings automation
- [ ] Advanced Explorer operations

These need typed actions, safety policy, observation/verification, and tests — not unrestricted shell.

### Phase 4 — Vision

- [ ] Screenshot understanding
- [ ] OCR
- [ ] Visual fallback when UIA is insufficient
- [ ] Better recovery when the UI tree is empty or misleading

### Phase 5 — Advanced browser / desktop workflows

- [ ] Unified browser + desktop goals
- [ ] Cross-application workflows
- [ ] Stronger CDP action coverage without rewriting Chrome internals

### Phase 6 — Stronger agent behavior

- [ ] Better planning quality
- [ ] Better recovery within bounded budgets
- [ ] Longer-running tasks with clearer context
- [ ] More applications via allowlisted, validated actions

## Explicitly not planned as “just run a shell”

Arbitrary PowerShell/CMD, coordinate spray-clicking, and IoT are out of scope. See [SECURITY.md](../SECURITY.md).
