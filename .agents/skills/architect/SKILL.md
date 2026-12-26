---
name: architect
description: Scope an ambiguous request and draft a lean spec.md sized as 1-3 independent Vertical Jump PRs before writing code. Use when the user invokes /architect or asks to design, scope, or plan a task. Do not use to edit production code or merge branches.
license: Apache-2.0
---

# Architect (`/architect`)

Thin slash-command entry point for read-only task scoping and lean `spec.md` authoring.

## Sources of Truth (Read First)

Do not rely on memory or prior summaries—read the target instructions and role before scoping, then check for its planning inputs:

1. `AGENTS.md` — confirm the default branch, load-bearing invariants, and verification commands.
2. `.agents/agents/architect.md` — canonical Architect constraints, scoping discipline, and required output format.
3. The target’s spec template (typically `templates/spec.md`) — lean spec structure (`Goal`, `Non-Goals`, `Files in Scope`, `Verification Command`).
4. The target’s launch guidance and local playbook (typically `.agents/references/multi-agent-architecture.md`) — selection rules for the Build Launch Package. Use the Architect role’s inline fallback when a template or launch guidance is absent.

## Workflow

1. **Stay strictly read-only**: Inspect the live repository tree to ground file paths and invariants; never edit production code, commit, push, or merge.
2. **Fast-Path from `/grill-me`**: When the user provides a confirmed `grill-me` **Locked Decision Brief**, skip redundant clarifying questions on already-settled branches (ask at most 1 follow-up only if inspecting the live repository uncovers a hard technical conflict), and proceed straight to drafting from the target’s `templates/spec.md` or the inline fallback, checking invariants, appending the 5-line **Build Launch Package**, and handing off to `/plan-audit`.
3. **Follow `.agents/agents/architect.md`**: Otherwise, ask focused single clarifying questions only when requirements are ambiguous, then draft a lean spec using the same template or fallback sized as 1–3 independent Vertical Jump PRs.
4. **Hand off to `/plan-audit`**: Emit one complete, self-contained, zero-placeholder fenced `/plan-audit` handoff prompt embedding the full verbatim draft `spec.md` inline (no placeholders, stubs, ellipses, or back-references; wrap in four-backtick outer fences whenever the spec contains triple-backtick code blocks) per `.agents/agents/architect.md` for a fresh read-only `/plan-audit` with `.agents/agents/plan-auditor.md` before implementation. Follow the target’s policy on who may run it. If the required route is unavailable, report the gap with the handoff.

## Required Output

Follow the exact 5-part output format defined in `.agents/agents/architect.md`.
