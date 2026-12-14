---
name: session-handoff
description: Crash-safe end-of-session wrap-up and pre-compaction state saver. Writes immediate state, Do-Not-Compact anchors, and queued questions to .agents/HANDOFF.md BEFORE prompting the user, triages permanent rules for never-forget, emits the canonical Build Launch Package, and queues unanswered questions for the next session. Use whenever the user says "wrap up", "end session", "close session", "save state", "session-handoff", "handoff", "handoff pack", or "checkpoint", or before context compaction.
---

# Session Handoff & End-of-Session Wrap-Up

Use this skill whenever ending or pausing a session, switching tools/machines, or shielding an active conversation before context compaction.

## Modes

- **Full Wrap-Up Mode (Default when ending/pausing a session)**: Runs Steps 1 -> 2 -> 3 -> 4 (audit, write-ahead save, plain-text `never-forget`, **Build Launch Package** & critical-detail review, finalize).
- **Quick Pre-Compaction Checkpoint Mode (Mid-session phase switch)**: Runs Steps 1 -> 2 with `pending_questions: false` (unless critical ambiguities exist) to refresh `.agents/HANDOFF.md` without interrupting flow; still emit the **Build Launch Package** (per `AGENTS.md` / `planning-and-ux`) **outside and directly below** any fenced prompt block whenever the user asks for a handoff pack.

---

## Step 1: Audit for Compaction Loss & Permanent Memory Candidates

Inspect the conversation plus read-only git state (`git status -sb && git log -n 5 --oneline`) and extract five buckets:

1. **Do-Not-Compact Anchors** (explicitly targeting the 5 things summarization drops):
   - Exact literals (`branch`, `commit SHA`, `PR #`, `file:line`, numeric thresholds)
   - External mutations already executed (branches pushed, PRs opened/merged, skills saved) so a post-compaction turn never repeats them
   - Dead ends tried and abandoned *this* session (before ADR promotion)
   - Verbatim user corrections/preferences stated in chat not yet locked into `AGENTS.md`
   - Task-scoped behavioral or governance constraints (e.g., "do not touch X until Y is tested")
2. **Candidate Permanent Rules (`never-forget` candidates)**:
   - Standing preferences, repo footguns, or rejected approaches that may belong permanently in Tier 3 (automated tests), Tier 1 (`AGENTS.md`), or Tier 2 (`.agents/references/` / skills). Pair each candidate with its proposed **Tier** and **Why**.
3. **Ambiguous Critical Details**:
   - Any high-impact assumption or unresolved choice where guessing next session would waste work.
4. **Immediate Next-Session To-Do & Verified Ground Truth**:
   - Ordered `[ ]` / `[x]` checklist. **Never** mark `[x]` unless verified by a real command exit code `0`.
5. **Build Launch Package**:
   - Assess item 1 (or the immediate next-session To-Do) and prepare the 5-line **Build Launch Package** (`Mode`, `Environment`, `Model / Reasoning`, `After Build`, `Why`) per the canonical `planning-and-ux` rule in `AGENTS.md`.

---

## Step 2: Write-Ahead Save to `.agents/HANDOFF.md` FIRST (Crash/Timeout Safe)

**CRITICAL**: Write `.agents/HANDOFF.md` (`<=120` lines, overwriting prior ephemeral state) **before** asking the user any questions. If the UI glitches, times out, compacts, or the user closes the window immediately, 100% of state and every pending question are already safely on disk.

Use this exact schema and section order (enforced by the repo's invariant tests):

```markdown
---
updated: "<YYYY-MM-DD>"
branch: "<current-branch>"
head: "<short-sha>"
pending_questions: true # false only when zero [?] items exist below
---

# Session Handoff

## Do-Not-Compact Anchors
- <high-signal constraint, exact literal, completed mutation, or session dead end>

## Pending Questions (Re-prompt on Next Turn)
- [?] <Critical detail question OR "Lock via never-forget (Tier N): <rule> — Why: <rationale>?">
- [?] <Git persistence (if on default branch): keep .agents/HANDOFF.md local on disk, or open a branch/PR?>

## Immediate Next-Session To-Do
- [ ] <ordered actionable next step with exact commands/paths>

## Active Context & Last Verified State
- **Current focus**: <1-2 sentences>
- **Build Launch Package**: <Mode / Environment / Model / After Build + 1-line Why, per AGENTS.md>
- **Verified here**: <exact commands + results>
- **Not verified here**: <untested OSes, devices, or external integrations>

## Exact Resume Command
```bash
<single copy-paste read-only command to verify state on reopen>
```
```

- **Space budget (`<=120` lines)**: If approaching `120` lines, compress `Active Context` prose first—**never** drop `Do-Not-Compact Anchors` or `[?]` items in `Pending Questions`.
- If there are zero questions to ask, set `pending_questions: false` and write `- None.` under `## Pending Questions (Re-prompt on Next Turn)`.

---

## Step 3: Prompt the User for Feedback

After Step 2 is saved on disk, present a concise review following your global user-prompting preferences (e.g., `~/.gemini/AGENTS.md`, falling back to numbered chat text if review artifacts are unavailable):

1. **Critical details check** (if any ambiguity exists, with numbered options & recommended defaults).
2. **`never-forget` candidates**: Numbered list showing `<Rule> -> Proposed Tier + Why` and Approve/Skip choices to lock permanently via `.agents/skills/never-forget/SKILL.md`.
3. **Git persistence choice**:
   - Note that `.agents/HANDOFF.md` is already saved locally on disk (protecting same-session reopen/compaction immediately).
   - List options to leave it local vs. commit & push on a branch/PR (so the default branch never gets unapproved commits, while brand-new chats/machines can pull it).
4. **Build Launch Package**: Emit the 5-line **Build Launch Package** following the canonical `planning-and-ux` rule in `AGENTS.md`, placed **outside and directly below** any copy-pasteable handoff prompt or pack block (never inside the block).

*If the user ends the session or cannot reply*: Do nothing else—`.agents/HANDOFF.md` already has `pending_questions: true`, so these exact `[?]` items will be re-prompted the next time the user explicitly runs `/session-resume`.

---

## Step 4: Finalize When Feedback Arrives

Once the user answers (either right away or the next time they explicitly run `/session-resume`):
1. Clear any open feedback state per global UI preferences.
2. Run `.agents/skills/never-forget/SKILL.md` for each approved permanent item.
3. Update `.agents/HANDOFF.md`:
   - Remove items from `Do-Not-Compact Anchors` that are now permanently encoded in `AGENTS.md` / tests (unless still needed as immediate session context).
   - Set `pending_questions: false` and replace `## Pending Questions (Re-prompt on Next Turn)` body with `- None.`.
4. Verify schema & invariants using the repo's invariant test command documented in `AGENTS.md`.
5. Apply the user's chosen git persistence option (keep local on disk, commit to active feature branch, or open a small handoff PR).
