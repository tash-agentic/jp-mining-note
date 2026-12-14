---
name: pr-reviewer
description: Fresh-context adversarial PR and diff review checklist verifying changes against AGENTS.md invariants, test and lint coverage, security hygiene, and git/verification rules. Use inside a fresh-context Verifier subagent (or before opening/merging any PR).
---

# PR Reviewer (Fresh-Context Verification Checklist)

Run this checklist in a fresh context (ideally via a read-only `verifier` subagent using `.agents/agents/verifier.md`) before opening or merging a PR.

## Step 1: Identify Repo Context & Inspect Diff

Read `AGENTS.md` first to confirm the repository's default branch (`main` or `master`), required verification commands, and domain-specific invariants. Then inspect the working tree and diff from the repository root (substituting `<default-branch>`):

```bash
git status -sb
git diff --stat <default-branch>...HEAD
git diff <default-branch>...HEAD
```

## Step 2: Run Verification Checklist

Check every item explicitly and cite `file:line` for any violation:

1. **Always-on agent config & budgets (`AGENTS.md`)**:
   - `AGENTS.md` stays `<=150` lines with no shadowing `CLAUDE.md`.
   - Every referenced `.agents/` path exists; `.agents/HANDOFF.md` (if modified) satisfies the `<=120`-line schema and queue contract.
2. **Repo-specific load-bearing invariants**:
   - Audit the diff against every bullet under `## Load-Bearing Invariants` in `AGENTS.md` and any task-relevant `.agents/references/` or `.agents/skills/` checklists.
3. **Tests, linters & build**:
   - Run the repository's full verification commands documented in `AGENTS.md` (e.g., `pytest`, linters, typecheckers, workflow linters, build scripts) and verify new behavior has matching test coverage.
4. **Security & secret hygiene**:
   - No hardcoded API keys, tokens, credentials, or machine-specific local paths committed in scripts, registries, or configs.
   - Any automation or SDK agent changes respect PR-gated mutation rules and least-privilege / deny-by-default policies.
5. **Diff cleanliness & portability**:
   - No accidental untracked artifacts, generated snapshots, or symlinks that break Windows checkouts.
   - If the repo maintains canonical/mirror pairs (such as `standards/` and `.agents/`), confirm parity holds.
6. **Honest verification, merge discipline & merge-vs-verify recommendation**:
   - PR description separates what ran and passed here from what was not verified (other OSes, target devices, live external APIs).
   - Never merge into `<default-branch>` without explicit user approval; use `--no-ff` merge commit conventions when merging.
   - Classify the PR into **strictly one** decisive recommendation plus a 1-line why:
     - **`Ready to merge (skip extra verification)`** — ONLY when all 3 hold: (1) diff touches only low-risk non-runtime files (Markdown docs, skills, `README.md`, comments, or adding a simple test check—no runtime code, hooks, `.github/workflows/`, or dependencies); (2) local checks (`scripts/verify.py` / repo tests) and GitHub CI are already green on the final commit; (3) no edits occurred after the last passing check and no unverified device/OS behavior is involved.
     - **`Verify before merging`** (`Run /verifier` or `Test manually on <target>`) — whenever ANY of these hold: (1) touches runtime code (`src/`, `tools/`, add-on JS/HTML/SCSS/Python), CLI/sync logic, auto-merge gates, hooks, `.github/workflows/`, or dependencies; (2) spans multiple modules/subsystems or fixes a tricky bug/edge case; (3) any commit happened after the last test run, CI is not green yet, or behavior depends on an environment unavailable here (e.g., Windows PowerShell, Desktop Anki, Kioku).

## Step 3: Report Verdict

Return:
- **Verdict**: `APPROVE` or `CHANGES REQUIRED`
- **Recommendation**: strictly one of `Recommendation: Ready to merge (skip extra verification) — <1-line why>` or `Recommendation: Verify before merging (Run /verifier | Test manually on <target>) — <1-line why>`
- **Blocking Findings**: bullet list (`file:line` + invariant violated + concrete fix)
- **Non-Blocking Suggestions**: optional improvements
- **Verified Checks**: exact commands run and pass counts
