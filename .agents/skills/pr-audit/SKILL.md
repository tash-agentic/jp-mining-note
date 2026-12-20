---
name: pr-audit
description: Run a fresh read-only post-test PR audit verifying the branch diff against spec.md and AGENTS.md and outputting a 5-Line Plain-English Decision Box. Use when the user invokes /pr-audit or asks for a final pre-PR or merge-readiness audit. Do not use to edit code or merge.
license: Apache-2.0
---

# PR Audit (`/pr-audit`)

Thin slash-command entry point for a fresh-context, read-only post-test PR audit paired with the canonical PR review checklist.

## Sources of Truth (Read First)

Do not rely on memory or prior summaries—read these files before inspecting the diff:

1. `AGENTS.md` — confirm the default branch, load-bearing invariants, and verification commands.
2. `.agents/agents/pr-auditor.md` — canonical PR Auditor constraints, verification boundary rules, and required output format.
3. `.agents/skills/pr-reviewer/SKILL.md` — canonical PR and diff review checklist.
4. `.agents/agents/verifier.md` — canonical Anti-Reward-Hacking Rubric for diff inspection.

Check the target project policy and applicable client instructions before starting. Where owner-only audit rules apply, leave the PR audit to the audit owner named in the target project policy or applicable client instructions (or flag the gap and leave the audit to the project owner if unclear), even if an automated reviewer is available.

## Workflow

1. **Stay strictly read-only in a fresh context**: Never edit files, commit, push, or merge.
2. **Inspect diff and spec**: Run `git status -sb`, `git diff --stat <default-branch>...HEAD`, and `git diff <default-branch>...HEAD`, then verify that the branch diff matches the active repo-root `spec.md` using `.agents/agents/pr-auditor.md` and `.agents/skills/pr-reviewer/SKILL.md`. If the active spec is missing, report the gap and leave spec-to-diff verification incomplete.
3. **Verify independently**: Resolve the verification commands and working directories from the target’s current instructions. Check referenced files and prerequisites. If an input is missing or ambiguous, identify the gap and mark that verification incomplete. Run the resolved checks yourself when permitted and report the actual commands, working directories, output, exit status, pass/fail counts where reported, and what was not verified here.

## Required Output

Follow the exact output format defined in `.agents/agents/pr-auditor.md`, including **Model Used** (exact model ID plus the reasoning level that actually ran, for example `grok-4.7[effort=xhigh]`), the single decisive **`Recommendation:`** line, and the inline **5-Line Plain-English Decision Box** (normal Markdown bullets — never inside a fenced code block).
