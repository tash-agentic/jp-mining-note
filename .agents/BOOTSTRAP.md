# Cold-Start Bootstrap

Portable entry brief for Antigravity, Codex, Claude Code, and Cursor.

1. Read `AGENTS.md` first (rules, invariants, commands, and on-demand routing index).
2. Check `git status -sb` and work on a Conventional Branch — never push or merge to the default branch without explicit approval.
3. Run `gh pr list --state open` before citing unmerged pull requests.
4. For non-trivial work, use the target's local playbook (typically `.agents/references/multi-agent-architecture.md`, with `/` or `$` invocation where supported) and `templates/spec.md` when available, writing active task specs to `docs/spec.md` (with no template, write Goal, Non-Goals, Files in Scope, and Verification Command into `docs/spec.md`).
5. With no local launch guidance, state mode, environment, reasoning, after-build check, and rationale in plain text. Default to one sequential task in the available environment, reasoning suited to the work, and the target's checks and review policy. Apply owner-only audit restrictions first. Fallback guidance grants no authority.
6. Resolve the command and working directory from the target's current instructions and check prerequisites. Record the check when planning. When permitted to execute it, report the actual output and exit status. If the command, working directory, or prerequisites are missing or ambiguous, report the gap and leave verification incomplete.
