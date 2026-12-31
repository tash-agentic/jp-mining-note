# AGENTS.md

Personal fork of `Aquafina-water-bottle/jp-mining-note` (Anki Japanese sentence-mining note type).
Reviewed on **desktop Anki** and **Kioku** (desktop Anki in a phone webview). **AnkiMobile** and **AnkiDroid** do not run this repo's Python add-on or AnkiConnect.

## Commands

- **Cloud Linux build & test** (run from `tools/`):
  - `python3 make.py` — compiles `src/` + `overrides/` + SCSS into gitignored `tools/build/`
  - `python3 -m pytest ./tests -v` — runs unit tests, `.ankiaddon` zip check, and repo invariant tests
- **Windows PowerShell** (classic PowerShell executes pasted newlines separately; give `;`-separated one-liners from repo root, Python `3.15.2` in `.venv`, Dart Sass on `PATH`):
  - Build & test: `Push-Location tools; ..\.venv\Scripts\python.exe make.py; ..\.venv\Scripts\python.exe -m pytest .\tests; Pop-Location`
  - Install into open Anki (AnkiConnect `http://127.0.0.1:8765`, **never** pass `--no-backup`): `Push-Location tools; ..\.venv\Scripts\python.exe install.py --from-build --update; Pop-Location`
- **Toolchain floor**: Python `3.12+` (never direct Windows users to 3.11.10+ source-only releases), **Dart Sass** (`sass --version` must work; `common.scss` uses `@use "sass:math"` and `math.unit`), and **Node.js** (`node --version` on `PATH`; `test_auto_kifuku.py`, `test_jiten_button.py`, and `test_jpdb_button.py` shell out to `node`). Do not recreate the user's Windows `.venv` unless install fails.

## Load-Bearing Invariants (Rule + Why)

- **Edit source, never the snapshot**: Edit `src/` or `overrides/`, build into `build/`, and install with `--from-build`. Do **not** commit `make.py --to-release` (it mixes personal CSS, compile-options comments, and `add-if-missing` folders into the upstream snapshot).
- **Force-add new overrides**: `overrides/*` is gitignored except `.gitkeep` — `git add -f` any new file under `overrides/` or it never reaches other machines.
- **Keep `css_folders_with_personal()` in `tools/make.py`**: Local `config/config.py` is gitignored and may be stale; this safeguard ensures `src/scss/extra/style.scss` still compiles.
- **Sentence join (`<=850px`)**: Keep `@property --sentence-join-size` (`syntax: "<length>"`) and centering in `src/scss/responsive/style.scss` — an untyped custom property re-resolves `1em` against `font-size: 0` and collapses text to `0px`.
- **AnkiConnect & related cards**: Never set a `Content-Type` header on card XHRs (triggers CORS preflight failures in Anki's webview). Only `kanji-hover` and `word-indicators` use `jpmnAnkiConnectReady` (`probe.js`); keep `customize-open-fields` on the raw option so AnkiMobile/AnkiDroid never hang (`check-duplicate-key` was removed). Do not alter the settled `同`/`漢`/`読` queries.
- **Pitch accent**: Keep both legacy (`.pitchoverline`, `.downstep`) and current AJT (`.high`, `.high_drop`) classes in `src/scss/base/common.scss` (older cards still use legacy markup). Color bold targets, not whole sentences. Fold small kana in `jpmnMoraCount` (`kifuku.js`).
- **Audio restart add-on**: Lives in `addons/jpmn_audio_restart/` because Anki strips audio filenames before the webview sees the card. Keep it a single `__init__.py`, rebind `play_clicked_audio` and `replay_audio` across `sys.modules`, never send `stop` after `_on_done` on an idle `mpv`, never touch `PASilence`, and never gate card HTML on the add-on. Rebuild `addons/jpmn_audio_restart.ankiaddon` as a flat zip (no parent folder, no `__pycache__`).
- **Lookup buttons**: Nadeshiko, JPDB, and Jiten live in `overrides/jp-mining-note/partials/custom_back_buttons.html` using `T("text:...")` and hide when empty. Keep icon filenames identical across the partial, `media/`, and `tools/note_files.py` (`_jiten.png`). **Never re-add KOTU** (removed intentionally).

## Git, Review & Device-Claim Policy

- **Branching**: Work on Conventional Branches (`feat/...`, `fix/...`, `chore/...`, or an exact name if the user gives one).
- **Windows workspaces**: Reserve the main project's parent directory for projects and the user's personal folders. Unless the user explicitly chooses another location, never create agent files or folders beside projects. Put external development workspaces, including Git worktrees, in dedicated subfolders under `C:\worktrees` outside `_artifacts`.
- **Windows agent output**: Unless the user explicitly chooses another location, put scratch files, evidence, logs, screenshots, disposable test profiles, temporary packages, backups and extra planning notes under `C:\worktrees\_artifacts\<project>\<YYYY-MM-DD_task>\`. Use the repository name and a short Windows-safe task name. Use a unique suffix for repeat or parallel runs. Never overwrite another run. Apply this even to one file and to output paths passed to tools.
- **Exceptions and retention**: Keep project-defined locations for deliverables, builds, active specs and handoffs. Normal OS temporary storage is fine for transient work. Treat old paths as read-only references for new runs. Record useful retained evidence paths in local notes or handoffs. Never automatically delete retained evidence or previous task folders.
- **Merging**: **Never merge to `master` until the user explicitly approves.** Merge with `git merge --no-ff` (never squash), commit message `merge: <what landed>` with a short body and `Co-authored-by: tash-agentic <tashhhhhh@users.noreply.github.com>`.
- **Device claims**: Always separate what ran here (`make.py`, `pytest`, CI) from what did not (user's desktop Anki, Kioku, AnkiMobile, AnkiDroid). Never claim device acceptance from a browser fixture.

## Context, Memory & Multi-Agent Rules

- **Plan in chat, not question widgets**: When planning, always present the proposed plan and numbered default/alternative choices directly in chat text first rather than sending an interactive question widget (`ask_question` modals can bug out in the UI and block the session). Always flip `requestFeedback: false` on completed/approved plan artifacts so mobile clients do not keep popping up stale feedback widgets.
- **Cloud startup network**: Keep Turbo mode enabled (or allowlist `pypi.org`, `files.pythonhosted.org`, `registry.npmjs.org`) so `.agents/environment.json` does not fail DNS resolution on cold start in fresh cloud VMs.
<!-- control-center:fragment id="memory-and-compaction" version="4" -->
- **Named skills**: Resolve the requested name against installed, permitted skills. Prefer native discovery and read the skill instructions on demand. When native discovery is unavailable and these rules are reachable, read the permitted local `.agents/skills/<name>/SKILL.md` directly. An explicit disable takes precedence over file access. Report the restriction and stop the request. Do not load, invoke, or recreate the disabled workflow by hand, through another copy, or through another role. If the permitted skill is missing, report the gap.
- **Strict `<=150`-line budget** on `AGENTS.md`; `CLAUDE.md` is allowed only as a bounded `<=5`-line real-file pointer referencing `AGENTS.md` (zero duplicated rules). Graduate enforceable rules into automated invariant tests first; put deep specs in `.agents/references/` and workflows in `.agents/skills/`.
- **"Never forget" trigger**: When the user asks to remember a rule permanently, invoke `.agents/skills/never-forget/SKILL.md` (never leave durable rules only in chat).
- **Session handoff & on-demand resume**: Before ending/pausing a session, run `.agents/skills/session-handoff/SKILL.md` (write-ahead `.agents/HANDOFF.md` `<=120` lines). Do NOT auto-run `.agents/skills/session-resume/SKILL.md` on Turn 1 or session start; invoke it only when the user explicitly runs `/session-resume` or asks to resume/restore a prior session.
<!-- /control-center:fragment -->
- **Subagent context firewall**: Delegate broad codebase/web exploration to read-only `researcher` subagents; run a fresh-context `verifier` before opening non-trivial PRs. Prefer lean CLIs (`gh`, `git`, `pytest`, `sass`, `node`) over heavy MCP servers.

## Routing Index (Load On Demand)

| Need | Path |
|---|---|
| Active ephemeral session state & anti-compaction anchors | `.agents/HANDOFF.md` |
| Subsystem deep specs & full file map | `.agents/references/architecture-invariants.md` |
| Rejected approaches & ADRs | `.agents/references/decisions.md` |
| Multi-agent orchestration & scaling roadmap | `.agents/references/multi-agent-architecture.md` |
| Subagent role prompts (`researcher`, `implementer`, `verifier`, `memory-steward`) | `.agents/agents/` |
| Lock a rule into durable memory ("never forget") | `.agents/skills/never-forget/SKILL.md` |
| Post-fix / post-PR memory distillation & pruning | `.agents/skills/memory-capture/SKILL.md` |
| Card template, SCSS, override, or lookup-button edits | `.agents/skills/jpmn-card-change/SKILL.md` |
| Audio-restart add-on edits & `.ankiaddon` packaging | `.agents/skills/jpmn-addon-release/SKILL.md` |
| End-of-session wrap-up & pre-compaction state saver | `.agents/skills/session-handoff/SKILL.md` |
| On-demand session restore, drift check, anchor restore & queued question triage | `.agents/skills/session-resume/SKILL.md` |
| Fresh-context PR & invariant review checklist | `.agents/skills/pr-reviewer/SKILL.md` |
