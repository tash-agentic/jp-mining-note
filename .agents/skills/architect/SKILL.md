---
name: architect
description: Scope an ambiguous request and draft a lean spec.md sized as 1-3 independent Vertical Jump PRs before writing code. Use when the user invokes /architect or asks to design, scope, or plan a task. Do not use to edit production code or merge branches.
license: Apache-2.0
---

# Architect (`/architect`)

Thin slash-command entry point for read-only task scoping and lean `spec.md` authoring.

## Sources of Truth (Read First)

Do not rely on memory or prior summaries—read these files before scoping:

1. `AGENTS.md` — confirm the default branch, load-bearing invariants, and verification commands.
2. `.agents/agents/architect.md` — canonical Architect constraints, scoping discipline, and required output format.
3. `templates/spec.md` — lean spec template (`Goal`, `Non-Goals`, `Files in Scope`, `Verification Command`).
4. `.agents/references/multi-agent-architecture.md` — `/goal`-first vs. 3-agent `/swarm` selection rules for the Build Launch Package.

## Workflow

1. **Stay strictly read-only**: Inspect the live repository tree to ground file paths and invariants; never edit production code, commit, push, or merge.
2. **Fast-Path from `/grill-me`**: When the user provides a confirmed `grill-me` **Locked Decision Brief**, skip redundant clarifying questions on already-settled branches (ask at most 1 follow-up only if inspecting the live repository uncovers a hard technical conflict), and proceed straight to drafting `spec.md` from `templates/spec.md`, checking invariants, appending the 5-line **Build Launch Package**, and handing off to `/plan-audit`.
3. **Follow `.agents/agents/architect.md`**: Otherwise, ask focused single clarifying questions only when requirements are ambiguous, then draft a lean `spec.md` from `templates/spec.md` sized as 1–3 independent Vertical Jump PRs.
4. **Hand off to `/plan-audit`**: Route the draft `spec.md` to `.agents/agents/plan-auditor.md` in a fresh read-only context before implementation begins.

## Required Output

Follow the exact 5-part output format defined in `.agents/agents/architect.md`.
