---
name: never-forget
description: Deterministically locks durable facts, rules, invariants, and post-task lessons into the right 3-tier scope (Global active-client settings in ~/.gemini/, ~/.codex/, or Cursor User Rules; Pack registry/packs.yaml; or Repo-local tests/AGENTS.md/references) while pruning stale rules so context stays lean. Invoke the skill with / or $ depending on the client. Use whenever the user says "never-forget", "never forget this", "remember this permanently", gives a standing rule, or after solving a tricky bug or finishing a PR before closing or compacting a session.
---

# Never Forget (3-Tier Scoped Memory Lock, Distillation & Pruning)

Use this skill whenever the user gives a standing rule, constraint, or preference that must survive context compaction and future sessions—and proactively after resolving a tricky bug, rejecting a tempting approach, or finishing a PR. Never leave durable rules only in conversation history.

## Step 1: Audit Candidates (Post-Task / Post-PR Mode)

When invoked proactively at the end of a feature, bugfix, or PR, review commits, failed attempts, and user corrections for:
- **New footgun or invariant**: Something that broke unexpectedly or needed a subtle fix.
- **Rejected approach**: An idea ruled out for a concrete reason (prevent future retries).
- **Repeated friction**: A manual step or mistake that happened more than once.
- **Stale or superseded rule**: An existing line in `AGENTS.md` or `.agents/references/` that no longer matches the codebase.

If nothing durable was learned, skip noisy edits and say so.

## Step 2: Apply the 3-Tier Scope Placement Rulebook

Route every rule to the narrowest scope where it applies—**never sync universal personal/workstation habits into downstream repositories**:

1. **Tier A — Global (active client: `~/.gemini/`, `~/.codex/`, or Cursor User Rules) — universal personal & workstation habits (NEVER synced to repos)**
   - **Skill invocation**: Call this skill with `/never-forget` or `$never-forget`, matching the active client (`/` vs `$`).
   - **Global Deterministic Hooks (Antigravity-only: `~/.gemini/config/hooks.json` + `gitleaks`, 0 prompt tokens)**: Universal safety/hygiene checks enforced programmatically on every repo on this machine (blocking direct `git push` to `main`/`master`, pre-commit/pre-push `gitleaks`). Do not copy this Antigravity path into Codex or Cursor.
   - **Global Preferences (Antigravity `~/.gemini/AGENTS.md`, Codex `~/.codex/`, or Cursor User Rules)**: Universal personal workflow, plain-English communication style, AI coding agent UI habits (reviewable `.md` artifacts over modals), and PowerShell `;`-separated one-liners.
   - **Global Personal Skills (Antigravity `~/.gemini/config/skills/<name>/`; other clients keep an equivalent personal skills folder)**: Cross-repo personal authoring workflows (e.g., `create-skill`) copied as real files (never symlinks).
   - **Antigravity-only mechanics**: Cleanup of stale `.url.json` bookmark cards is Antigravity-specific. Do not treat it as a Codex or Cursor rule.
2. **Tier B — Pack (`registry/packs.yaml` + `standards/` in `control-center`) — shared rules for one repository archetype**
   - *Use when*: A rule, guardrail fragment, workflow template, or PR checklist applies to one archetype (`anki-addon`, `custom-fork`, `personal-app`, `business-ops`) rather than every repo or a single repo.
   - *Target*: Update `registry/packs.yaml`, `standards/fragments/<pack>.md`, or `templates/repo-base/` in `control-center` so only repositories in that pack receive it (e.g., `custom-fork` stays ultra-light `minimal`; `business-ops` gets `--dry-run` defaults, free `gitleaks` CI, spend caps, and zero auto-merge).
3. **Tier C — Repo-Local (`tests/`, `AGENTS.md`, `.agents/references/`) — unique to a single project**
   - *Use ONLY when*: The rule is specific to one repository's architecture, commands, invariants, or domain (classify using Step 3 below).
   - Keep repo-specific rules outside `<!-- control-center:fragment ... -->` / `<!-- /control-center:fragment -->` fences in `AGENTS.md`. The next `cctl sync` overwrites fenced blocks. Never delete or unbalance the markers.

## Step 3: Classify Repo-Local Rules Into the Highest Enforceable Tier

Evaluate top-to-bottom and pick the **first** tier that fits (use two tiers only when a Tier-3 test also needs a 1-line human-readable warning in Tier 1):

1. **Tier 3 — Automated Guardrail (Strongest, 0 prompt tokens)**
   - *Use when*: Checkable programmatically (file presence, forbidden strings, schema validity, parity checks, line budgets, security invariants, build outputs).
   - *Target*: Add an assertion to the repo's invariant or unit test suite (check `AGENTS.md` for the exact path, e.g., `tests/test_repo_invariants.py`).
2. **Tier 1 — Always-On Core (`AGENTS.md`, hard cap `<=150` lines)**
   - *Use when*: Applies to **every** task in this repo (commands, git/merge policy, verification boundaries) OR is a high-blast-radius footgun tests alone cannot prevent.
   - *Target*: Add 1–2 concise, imperative lines in `AGENTS.md` with an explicit **why**.
3. **Tier 2a — Repeatable Workflow Skill (`.agents/skills/<name>/SKILL.md`)**
   - *Use when*: A multi-step procedure or checklist for a specific repo workflow. In `control-center`, keep `standards/skills/` and `.agents/skills/` in byte-identical real-file parity.
4. **Tier 2b — On-Demand Reference or ADR (`.agents/references/`)**
   - *Use when*: Deep subsystem context (`architecture-invariants.md`) OR a settled architectural decision / rejected approach (`decisions.md`).
5. **Tier 4 — Ephemeral Working Memory (`.agents/HANDOFF.md`, local/gitignored)**
   - *Use when*: Only true for an in-flight branch/session. Do **not** put temporary task state into `AGENTS.md`; use GitHub Issues for durable cross-session to-dos.

## Step 4: Attach a Rationale ("Why") & Prune Before Growing

- **Mandatory Why**: Every prose rule added to `AGENTS.md`, the active client's personal rules (`~/.gemini/AGENTS.md`, `~/.codex/`, or Cursor User Rules), a pack fragment, a skill, or `.agents/references/decisions.md` **must** state *why* it exists in one short clause (preventing "Catastrophic Remembering").
- **Prune Before Growing**: Whenever editing `AGENTS.md` or the active client's personal rules (`~/.gemini/AGENTS.md`, `~/.codex/`, or Cursor User Rules):
  - Remove rules now 100% enforced by tests, CI, or `hooks.json` unless a 1-line warning prevents wasted turns.
  - Remove stale point-in-time status notes and move universal personal habits out of repo `AGENTS.md` into the active client's personal folder or settings (`~/.gemini/`, `~/.codex/`, or Cursor User Rules), and archetype-only rules into `registry/packs.yaml` packs.
  - Check line count before saving: never let repo `AGENTS.md` exceed `150` lines—graduate enforceable rules to Tier 3 or demote detail to `.agents/references/` first.

## Step 5: Verify & Emit a Memory Receipt

1. Run the repository's repo-invariant test command documented in `AGENTS.md` (e.g., `pytest tests/test_repo_invariants.py -v`) and confirm exit code `0`.
2. Report a concise **Memory Receipt** back to the user:
   - **Scope & Tier**: Global (active client `~/.gemini/` / `~/.codex/` / Cursor User Rules; Antigravity hooks live only in `~/.gemini/config/hooks.json`), Pack (`registry/packs.yaml` / `standards/`), or Repo-local (Tier 3 / Tier 1 / Tier 2a / Tier 2b / Tier 4)
   - **File**: exact path updated
   - **Rule + Why**: 1-line summary of what was recorded (and anything pruned)
   - **Verification**: `AGENTS.md` line count (`N/150`) and test result
   - **Git reminder**: note whether this is machine-local or should be committed on a branch/PR.
