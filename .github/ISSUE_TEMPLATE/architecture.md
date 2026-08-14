---
name: Architecture proposal
about: Discuss a design change before implementing it
title: "[architecture] "
labels: ["architecture"]
---

## Context

Which part of the pipeline is involved (intent, command service, goal loop, observation, CCL, context, replan, plugins, frontend)?

## Current behavior

## Proposed design

Describe interfaces, data flow, and how safety validation still applies.

## Alternatives considered

## Risks

- Safety / validation bypass risk:
- Backward compatibility:
- Test impact:

## Acceptance criteria for a follow-up implementation

- [ ] Design is documented
- [ ] No arbitrary shell or coordinate execution is introduced
- [ ] Existing Phase 0–2E behavior remains intact unless an explicit, reviewed change is required
