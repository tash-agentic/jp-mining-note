---
name: verifier
description: Run a fresh read-only adversarial branch audit before opening or merging a PR. Use when the user invokes /verifier or asks for an independent pre-PR review of the current branch against the default branch. Do not use to implement fixes or edit code.
license: Apache-2.0
---

# Verifier (`/verifier`)

Thin slash-command entry point for a fresh-context, read-only adversarial audit of the current branch against the repository's default branch.

## Sources of Truth (Read First)

Do not rely on memory or prior summaries—read these files before inspecting the diff:

1. `AGENTS.md` — confirm the default branch (`main` or `master`), load-bearing invariants, and verification commands.
2. `.agents/agents/verifier.md` — canonical role constraints, **Anti-Reward-Hacking Rubric**, and required verdict format.
3. `.agents/skills/pr-reviewer/SKILL.md` — canonical PR and diff review checklist.

## Workflow

1. **Stay strictly read-only**: Do not edit files, commit, push, or merge. Report concrete findings with exact `file:line` references.
2. **Inspect the real branch diff**: Run `git status -sb`, `git diff --stat <default-branch>...HEAD`, and `git diff <default-branch>...HEAD`, then audit every hunk against `.agents/agents/verifier.md` (including its Anti-Reward-Hacking Rubric) and `.agents/skills/pr-reviewer/SKILL.md`.
3. **Verify independently**: Run `python scripts/verify.py` (and any additional verification commands listed in `AGENTS.md`) yourself and record exact pass/fail counts plus what was not verified here.

## Required Output

1. **Verifier Verdict** — follow the exact 4-part output format in `.agents/agents/verifier.md` (`Verdict`, `Blocking Findings`, `Non-Blocking Suggestions`, `Checklist Summary`).
2. **Ready-to-Paste PR Decision Box** — include a concise **5-Line Plain-English Decision Box** ready to paste at the top of the GitHub PR body:
   - **What this changes:** ...
   - **Why it matters:** ...
   - **Risk level:** ...
   - **What could break if wrong:** ...
   - **Proof it works:** ...
