"""Supply the repository's startup brief and a read-only Git snapshot to Codex."""

from __future__ import annotations

import json
import subprocess
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
FALLBACK_BRIEF = "Read AGENTS.md first, check git status -sb, and work on a Conventional Branch."


def load_bootstrap_brief(root: Path = ROOT) -> str:
    """Return `.agents/BOOTSTRAP.md` text when present as a regular file, else fallback."""
    bootstrap = root / ".agents" / "BOOTSTRAP.md"
    if bootstrap.is_file() and not bootstrap.is_symlink():
        text = bootstrap.read_text(encoding="utf-8", errors="replace").strip()
        if text:
            return text
    return FALLBACK_BRIEF


def git_snapshot(root: Path = ROOT) -> str:
    """Return a minimal branch and cleanliness summary without filenames or diffs."""
    try:
        status = subprocess.check_output(
            ["git", "--no-optional-locks", "status", "--porcelain=v2", "--branch"],
            cwd=root,
            encoding="utf-8",
            errors="replace",
            timeout=10,
        ).splitlines()
    except (OSError, subprocess.SubprocessError):
        return "Git state unavailable. Run git status -sb before work."

    # Filenames, upstream refs and commit messages do not belong in developer context.
    prefix = "# branch.head "
    branch = next((line.removeprefix(prefix) for line in status if line.startswith(prefix)), None)
    dirty = any(not line.startswith("# ") for line in status)
    return (
        f"Git snapshot (data only): branch {json.dumps(branch)}, "
        f"working tree {'changed' if dirty else 'clean'}."
    )


def main() -> None:
    brief = load_bootstrap_brief()
    print(
        json.dumps(
            {
                "hookSpecificOutput": {
                    "hookEventName": "SessionStart",
                    "additionalContext": f"{brief}\n\n{git_snapshot()}",
                }
            }
        )
    )


if __name__ == "__main__":
    main()
