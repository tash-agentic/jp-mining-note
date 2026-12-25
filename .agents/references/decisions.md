# Architectural Decisions & Rejected Approaches (ADR Log)

Append-only record of settled decisions and rejected approaches. Consult this before proposing refactors so we do not re-attempt known dead ends.

---

## Rejected Approaches (Do Not Re-Propose)

### ADR-001: Clamping mobile sentences to 4, 6, or 8 lines
- **Status**: Rejected
- **Why**: Overflow on narrow screens was caused by the longest stored line expanding `.center-box-2 { display: inline-block }`, not by line count. Joining stored lines under `<=850px` solves the root cause.

### ADR-002: Joining sentence lines with `font-size: 0` and an untyped CSS custom property
- **Status**: Rejected
- **Why**: An untyped custom property carrying `1em` re-resolves against the parent's `font-size: 0`, collapsing children to `0px`. Use the registered `@property --sentence-join-size` (`syntax: "<length>"`) plus `text-align: center` on the joined box.

### ADR-003: Precomputing a related-card index or changing `同`/`漢`/`読` match queries
- **Status**: Rejected
- **Why**: Related cards failed on Kioku solely because of the `.mobile` AnkiConnect gate and hover-only UI. Probing `127.0.0.1:8765` and adding tap tooltips fixed it without duplicating Anki's index or altering settled queries.

### ADR-004: Enabling `enable-ankiconnect-features` globally for `.mobile` clients
- **Status**: Rejected
- **Why**: AnkiDroid and AnkiMobile do not run AnkiConnect and would hang on startup actions (`customize-open-fields`; `check-duplicate-key` has since been removed). Keep the narrow `jpmnAnkiConnectReady` probe scoped strictly to `kanji-hover` and `word-indicators`.

### ADR-005: Forking existing third-party Anki audio add-ons
- **Status**: Rejected
- **Why**: *Replay buttons on card* (`498789867`) is obsolete; *Don't Stop Currently Played Audio* preserves audio across flip; *No Sound Fix* replaces the backend in a Windows-specific way unsuitable for Kioku; *Advanced MPV* and *Progressive Reveal* do not restart on button press. None clear a stuck idle `current_player`.

### ADR-006: Playing audio files from card JavaScript or requiring the audio add-on in card HTML
- **Status**: Rejected
- **Why**: Anki strips filenames before rendering the card webview, and AnkiMobile cannot load `addons21` Python. Card templates must keep standard Anki replay buttons so AnkiMobile retains playback without the add-on.

### ADR-007: Calling both `_on_done()` and `mpv` `stop` when already idle
- **Status**: Rejected
- **Why**: Sending `stop` after manually invoking `_on_done()` causes a delayed idle callback that clears `current_player` while the newly started clip is still playing.

### ADR-008: Committing full `make.py --to-release` snapshots for small edits
- **Status**: Rejected
- **Why**: `--to-release` rewrites the upstream snapshot with personal CSS, compile-options comments, and `add-if-missing` card folders, creating noisy diffs. Edit `src/`/`overrides/`, build into `build/`, and install with `--from-build`.

### ADR-009: KOTU lookup button
- **Status**: Removed intentionally
- **Why**: Removed by user preference. Do not re-add KOTU to `custom_back_buttons.html` or `media/`.

---

## Active Architecture Decisions

### ADR-010: Single canonical `AGENTS.md` (<=150 lines) + 4-Tier Compaction-Proof Memory
- **Date**: 2026-12-04
- **Decision**: Use a single root `AGENTS.md` (no `CLAUDE.md` shadow file), capped at `<=150` lines and enforced in `tools/tests/test_repo_invariants.py`. Move deep specs into `.agents/references/`, repeatable procedures into `.agents/skills/*/SKILL.md`, multi-agent roles into `.agents/agents/`, and enforceable invariants into pytest + GitHub Actions CI.
- **Why**: 2026 empirical evaluations (ETH Zurich, "Catastrophic Remembering") show bloated instruction files reduce task success and raise token cost while rules without rationale accumulate indefinitely. Separating tiers keeps always-on context lean and makes critical invariants compaction-proof.

### ADR-011: Bounded `.agents/HANDOFF.md` + Write-Ahead Question Queuing (Instead of `STATE.md`)
- **Date**: 2026-12-05
- **Decision**: Store ephemeral session-to-session and pre-compaction state in `.agents/HANDOFF.md` (`<=120` lines, enforced by `test_repo_invariants.py`), written to disk *before* prompting the user with `pending_questions: true` so unanswered `never-forget` / critical-detail questions automatically re-prompt next session. Do not use `STATE.md`.
- **Why**: `STATE.md` in GSD/`kata` tracks CLI-managed milestone/phase progress bars (`Phase 03/06`), whereas 2026 `session-handoff` and `before-compact` workflows pair permanent `AGENTS.md` with ephemeral `HANDOFF.md`. Write-ahead persistence ensures UI bugs, timeouts, or sudden session exits never drop state or user review questions.
