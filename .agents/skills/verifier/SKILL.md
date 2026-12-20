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

Check the target project policy and applicable client instructions before starting. Where owner-only audit rules apply, leave the PR audit to the audit owner named in the target project policy or applicable client instructions (or flag the gap and leave the audit to the project owner if unclear), even if an automated reviewer is available.

## Workflow

1. **Stay strictly read-only**: Do not edit files, commit, push, or merge. Report concrete findings with exact `file:line` references.
2. **Inspect the real branch diff**: Run `git status -sb`, `git diff --stat <default-branch>...HEAD`, and `git diff <default-branch>...HEAD`, then audit every hunk against `.agents/agents/verifier.md` (including its Anti-Reward-Hacking Rubric) and `.agents/skills/pr-reviewer/SKILL.md`.
3. **Verify independently**: Resolve the verification commands and working directories from the target’s current instructions. Check referenced files and prerequisites. If an input is missing or ambiguous, identify the gap and mark that verification incomplete. Run the resolved checks yourself when permitted and report the actual commands, working directories, output, exit status, pass/fail counts where reported, and what was not verified here.

## Required Output

Follow the exact output format defined in `.agents/agents/verifier.md`, including `Verdict`, **Model Used** (exact model ID plus the reasoning level that actually ran, for example `grok-4.7[effort=xhigh]`), the single decisive **`Recommendation:`** line, `Verification Boundary Summary`, and the inline **5-Line Plain-English Decision Box** (normal inline Markdown bullets — never inside a fenced code block).
