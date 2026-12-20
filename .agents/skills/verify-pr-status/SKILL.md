---
name: verify-pr-status
description: MANDATORY BEFORE MENTIONING ANY PR AS OPEN OR UNMERGED — ACTIVATE this skill immediately before stating any PR is open, pending, or unmerged, recommending reviewing or merging a PR, listing open PRs, or planning next steps that depend on a PR. Runs live gh pr view/list (or scripts/check_pr_status.py) on the current turn so you never falsely mention an already-merged or draft PR. Do not use for general Git questions, GitLab/Bitbucket, or editing a PR when merge status is not being cited.
compatibility: Requires gh CLI authenticated against GitHub (Python 3.12+ for bundled helper script).
---

# Verify Live PR Status Before Citing Unmerged PRs

Never rely on conversation memory, `.agents/HANDOFF.md`, or an earlier turn's tool output to claim that a Pull Request is still open or unmerged. Users frequently merge PRs between turns without announcing it; a ~1-second live check prevents stale "merge PR #X" prompts and plans built on outdated branch state.

## Workflow Checklist

- [ ] **Step 1**: Identify every PR number / repo slug you are about to mention as open, pending, or unmerged.
- [ ] **Step 2**: Run a live GitHub check on the **current turn** (prefer `scripts/check_pr_status.py` for multi-PR or CI-aware checks).
- [ ] **Step 3**: Apply the Decision Matrix below (`MERGED`, `CLOSED`, `OPEN` ready vs. `DRAFT`, or `UNVERIFIED`).
- [ ] **Step 4 (Antigravity only)**: Clean up any stale actionable `.url.json` bookmark cards for PRs that are now `MERGED` or `CLOSED`.

---

## Step 1: Run Live GitHub Checks on the Current Turn

Resolve `<skill-dir>` from the loaded skill location. If the bundled helper or its Python prerequisite is unavailable, use the direct `gh` fallback.

### Default: Bundled Multi-PR & 403-Safe Helper Script
Queries `state`, `isDraft`, `mergedAt`, `mergeCommit`, and (for open PRs) live Actions runs via `gh run list`—avoiding `statusCheckRollup` GraphQL `403` errors on scoped tokens:

- **Cloud Linux / macOS**:
  ```bash
  # Check specific PRs across one or multiple repos
  python3 <skill-dir>/scripts/check_pr_status.py 12 tash-agentic/Grok-Agent-Center#1 --json

  # List all currently open PRs in the current repo (or pass --repo owner/repo)
  python3 <skill-dir>/scripts/check_pr_status.py --open --json
  ```
- **Windows PowerShell**:
  ```powershell
  python <skill-dir>\scripts\check_pr_status.py 12 tash-agentic/Grok-Agent-Center#1 --json
  python <skill-dir>\scripts\check_pr_status.py --open --json
  ```

### Direct `gh` Fallback (Single Quick Check)
- **Cloud Linux / macOS**:
  ```bash
  gh pr view <number> --json number,state,isDraft,mergedAt,mergeCommit,headRefOid,url
  gh pr view <number> --repo <owner>/<repo> --json number,state,isDraft,mergedAt,url
  gh pr list --state open --json number,title,isDraft,headRefName,url
  ```
- **Windows PowerShell**:
  ```powershell
  gh pr view <number> --json number,state,isDraft,mergedAt,mergeCommit,headRefOid,url
  gh pr list --state open --json number,title,isDraft,headRefName,url
  ```

---

## Step 2: Decision Matrix (Act on the Live Result)

| Live State | Required Agent Action |
|---|---|
| **`MERGED`** | Do **not** tell the user to merge it or list it as pending. Acknowledge it as landed (`mergedAt` / merge SHA), fetch `origin/<default-branch>` before cutting any new branch, and, in Antigravity only, delete any stale actionable `.url.json` card for that PR. |
| **`CLOSED` (unmerged)** | Report it as closed without assuming its commits reached the default branch. In Antigravity only, remove any stale `.url.json` card. |
| **`OPEN` + `isDraft: true` (`DRAFT`)** | Report it explicitly as a **Draft PR**—never ask the user to merge a Draft PR without first marking it ready for review. |
| **`OPEN` + `isDraft: false`** | Safe to cite as open/unmerged on this turn. Include live CI run conclusion from `gh run list` when recommending review or merge. |
| **Offline / `gh` error** | Explicitly state that live PR status could not be verified instead of asserting the PR is still unmerged. |

---

## Gotchas

- **`statusCheckRollup` fails with GraphQL `403` on fine-grained / project-scoped tokens**: In cloud Antigravity VMs, `gh pr view --json statusCheckRollup` returns `Resource not accessible by integration`. Never include `statusCheckRollup` in `gh pr view`; instead query `headRefOid` and run `gh run list --repo <owner>/<repo> --commit <headRefOid> --json databaseId,name,status,conclusion,url` (handled automatically by `scripts/check_pr_status.py`).
- **Draft PRs report `state: "OPEN"`**: Always inspect `isDraft` alongside `state` so you never prompt the user to merge a work-in-progress draft.
- **Silent 301 repo renames**: If a cross-repo lookup returns `404` or redirects unexpectedly, verify the live slug via `cctl discover` (or `gh repo list`) rather than trusting cached repo names.
- **Antigravity only — stale `.url.json` cards linger in chat sidebars**: When a previously bookmarked PR flips to `MERGED` or `CLOSED`, delete its `.url.json` file from `<Artifact Directory Path>/` so old review cards do not clutter the workspace.
- **Passive skill triggering is not a hard hook**: Keep the companion Tier-1 imperative bullet in `AGENTS.md` (and `standards/fragments/git-and-review.md` v2) so agents check live PR state even on brief closing replies.

---

## Bundled Resources

| Path | When to Run |
|---|---|
| `scripts/check_pr_status.py` | Run in Step 1 (`--json`, `--open`, `--repo`, `--no-ci`) for multi-PR, cross-repo, draft-aware, and 403-safe CI status checks |
