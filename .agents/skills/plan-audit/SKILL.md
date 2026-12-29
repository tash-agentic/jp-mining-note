---
name: plan-audit
description: Run a fresh read-only skeptical audit of docs/spec.md or an implementation plan against the live repository before any code is written. Use when the user invokes /plan-audit or asks to audit a spec or plan. Do not use to edit code or commit changes.
license: Apache-2.0
---

# Plan Audit (`/plan-audit`)

Thin slash-command entry point for a fresh-context, read-only pre-code audit of `docs/spec.md` or an implementation plan.

## Sources of Truth (Read First)

Do not rely on memory or prior summaries—read the target instructions and role before auditing the plan, then check for the target’s template and on-disk spec:

1. `AGENTS.md` — confirm the default branch, load-bearing invariants, and verification commands.
2. `.agents/agents/plan-auditor.md` — canonical Plan Auditor constraints, 3-cycle revision cap, and required verdict format.
3. `docs/spec.md` — the active draft spec on disk (if missing, report the gap and return `CHANGES REQUIRED`).
4. The target’s spec template (typically `templates/spec.md`). If absent, check `docs/spec.md` against the four inline headings: `Goal`, `Non-Goals`, `Files in Scope`, and `Verification Command`.

## Workflow

1. **Stay strictly read-only in a fresh context**: Never edit files, commit, push, or merge.
2. **Audit against the live tree**: Read `docs/spec.md` directly from disk. Confirm the target’s documented verification command and working directory against its current instructions. Check referenced files and prerequisites. Report missing or ambiguous inputs as incomplete verification and do not execute the check as part of planning. Follow `.agents/agents/plan-auditor.md` to cross-check every path, symbol, assumption, invariant, scope boundary, and verification command in `docs/spec.md` or the plan against the real repository.
3. **Enforce the revision cap**: Cite exact `file:line` references for every finding and cap revisions at 3 cycles before escalating unresolved trade-offs to the human owner.

## Required Output

Follow the exact 4-part output format defined in `.agents/agents/plan-auditor.md`. When **Verdict** is `APPROVE`, include one complete, copy-pasteable, zero-placeholder fenced builder handoff prompt that points directly to `docs/spec.md` on disk (do not paste or embed the full `docs/spec.md` body inline; no placeholders, stubs, ellipses, or back-references; wrap in four-backtick outer fences whenever inner triple-backtick code blocks are present) directly above the 5-line Build Launch Package per `.agents/agents/plan-auditor.md`.
