---
name: grill-me
description: Run a focused, one-question-at-a-time decision-tree interview to resolve requirements and trade-offs, then hand off a confirmed Locked Decision Brief to /architect. Use when the user invokes /grill-me or wants to stress-test an idea or plan before spec drafting. Do not use to edit files, write code, or draft spec.md directly.
license: Apache-2.0
---

# Grill Me (`/grill-me`)

Read-only decision-tree interview that stress-tests requirements and trade-offs one question at a time, ending with a confirmed **Locked Decision Brief** handed off directly to `/architect`.

## Constraints

- **Strictly read-only throughout**: Never write code, edit files, create commits, push branches, open PRs, or draft `spec.md`—neither during the interview nor after brief confirmation or in follow-up Q&A turns.
- **Verify repository facts silently first**: Read `AGENTS.md`, relevant source files, configs, and live workspace state before asking so you never ask the user about facts already answerable from the repository.
- **Stay in interview scope**: Focus strictly on clarifying intent, scope boundaries, and trade-offs. Leave `spec.md` drafting to `/architect` and pre-code skepticism to `/plan-audit` without duplicating their rules here.

## Interview Mechanics

1. **Treat the plan as a dependency decision tree**: Identify the highest-leverage foundational decisions first (core outcome, boundaries, irreversible choices, major trade-offs). Resolve upstream branches before drilling into dependent sub-branches, and prune branches immediately when an upstream answer makes them moot.
2. **Strictly one question per turn**: Ask exactly one sharp, decision-forcing question per turn. Never dump a multi-question survey.
3. **Include a concrete Recommended answer**: Pair every question with a specific **Recommended answer** and a concise 1–2 sentence rationale grounded in the repository and user constraints.
4. **Update your internal queue dynamically**: Re-rank, add, or drop remaining branches internally after every reply; never re-ask an already-settled branch.
5. **Respect "I don't know"**: When the user says "I don't know" or defers, lock in the recommended default, record any resulting assumption or risk, and move immediately to the next unresolved branch without looping.
6. **Challenge passive rubber-stamping**: If the user repeatedly agrees without engagement—or accepts a high-risk or irreversible trade-off uncritically—briefly surface the sharpest concrete downside or alternative before locking that branch so agreement reflects deliberate intent.

## Architect Handoff

Once every load-bearing branch is resolved (or the user asks to wrap up):

1. **Output a concise Locked Decision Brief** with these exact four sections:
   - **Goal**: Concrete outcome and what success looks like.
   - **Settled Decisions**: Each resolved branch paired with its locked choice and 1-line rationale.
   - **Non-Goals**: Explicit out-of-scope boundaries and forbidden changes.
   - **Constraints & Risks**: Hard repo/runtime constraints, deferred-question assumptions, and key risks.
2. **Wait for explicit user confirmation**: Ask the user to confirm the brief or request changes. If anything changes, revise the brief and re-confirm before handing off.
3. **Output a ready-to-paste `/architect` handoff prompt**: After explicit confirmation, do **not** write code or edit files. Emit **one complete, self-contained fenced `/architect` prompt** carrying the entire verbatim confirmed **Locked Decision Brief** inline so the user can copy it in one click and move straight into `docs/spec.md` authoring on the Architect fast-path. Strictly forbid patchwork placeholders, stubs, summaries, ellipses, or back-references (such as `[Paste ... here]`, `(same as above)`, or `...`) inside the prompt, and wrap the outer handoff block in four-backtick outer fences (`4 backticks`) whenever inner triple-backtick code blocks appear inside the brief:

````markdown
```markdown
/architect Use this confirmed Locked Decision Brief via the /grill-me fast-path (skip re-interviewing settled branches unless live repo inspection reveals a hard technical conflict), write docs/spec.md, and emit the path-linked /plan-audit handoff prompt.

## Locked Decision Brief
### Goal
- <full verbatim confirmed goal items>
### Settled Decisions
- <full verbatim settled choices with 1-line rationale each>
### Non-Goals
- <full verbatim out-of-scope boundaries and forbidden changes>
### Constraints & Risks
- <full verbatim repo/runtime constraints, deferred-question assumptions, and key risks>
```
````
