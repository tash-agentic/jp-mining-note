#!/usr/bin/env python3
"""Portable change-aware Stop hook wrapper for Codex.

Checks `git status --porcelain` first and skips verification when the working
tree is clean or when `stop_hook_active` is true (preventing continuation loops).
Resolves the repository's verification entrypoint in priority order:
  1. `scripts/verify.py`
  2. `tests/test_repo_invariants.py` (directly runnable or via pytest)
  3. `tools/tests/test_repo_invariants.py` (directly runnable or via pytest)

Exits 0 with no stdout when the turn may stop. On verification failure it writes
the reason to stderr, prints `{"decision": "block", "reason": "..."}` to stdout,
and exits 2.
"""

from __future__ import annotations

import json
import os
import subprocess
import sys
from collections.abc import Callable, Sequence
from pathlib import Path
from typing import Any

REPO_ROOT = Path(__file__).resolve().parents[2]
ProcessRunner = Callable[[Sequence[str], Path], subprocess.CompletedProcess[str]]


def _resolve_python(repo_root: Path, cwd: Path | None = None) -> str:
    roots = [cwd, repo_root] if cwd is not None and cwd != repo_root else [repo_root]
    for root in roots:
        bin_dir = root / ".venv" / ("Scripts" if os.name == "nt" else "bin")
        candidates = (
            [bin_dir / "python.exe", bin_dir / "python"]
            if os.name == "nt"
            else [bin_dir / "python", bin_dir / "python3"]
        )
        for candidate in candidates:
            if candidate.is_file():
                return str(candidate)
    return sys.executable


def _default_runner(cmd: Sequence[str], cwd: Path) -> subprocess.CompletedProcess[str]:
    try:
        return subprocess.run(
            list(cmd),
            cwd=cwd,
            capture_output=True,
            text=True,
            encoding="utf-8",
            errors="replace",
            check=False,
        )
    except FileNotFoundError as exc:
        return subprocess.CompletedProcess(
            args=list(cmd),
            returncode=127,
            stdout="",
            stderr=f"Missing required executable: {cmd[0]} ({exc})",
        )


def has_working_tree_changes(
    repo_root: Path,
    *,
    runner: ProcessRunner = _default_runner,
) -> bool:
    """Return True when git reports any tracked or untracked non-ignored changes."""
    proc = runner(["git", "--no-optional-locks", "status", "--porcelain"], repo_root)
    if proc.returncode != 0:
        # Fail closed when git status itself fails inside a repo checkout.
        return True
    return bool(proc.stdout.strip())


def _is_directly_runnable(path: Path) -> bool:
    text = path.read_text(encoding="utf-8", errors="replace")
    return 'if __name__ == "__main__":' in text or "if __name__ == '__main__':" in text


def _has_pytest(python_bin: str, cwd: Path, runner: ProcessRunner) -> bool:
    return runner([python_bin, "-m", "pytest", "--version"], cwd).returncode == 0


def resolve_verify_command(
    repo_root: Path,
    *,
    runner: ProcessRunner = _default_runner,
) -> tuple[list[str], Path, str] | None:
    """Return `(cmd, cwd, label)` for the highest-priority verification check, or None."""
    verify_path = repo_root / "scripts" / "verify.py"
    if verify_path.is_file():
        return ([_resolve_python(repo_root), str(verify_path)], repo_root, "scripts/verify.py")

    root_invariants = repo_root / "tests" / "test_repo_invariants.py"
    if root_invariants.is_file():
        py = _resolve_python(repo_root)
        if _is_directly_runnable(root_invariants):
            return ([py, str(root_invariants)], repo_root, "tests/test_repo_invariants.py")
        if _has_pytest(py, repo_root, runner):
            return (
                [py, "-m", "pytest", str(root_invariants), "-q"],
                repo_root,
                "pytest tests/test_repo_invariants.py",
            )

    tools_invariants = repo_root / "tools" / "tests" / "test_repo_invariants.py"
    if tools_invariants.is_file():
        tools_dir = repo_root / "tools"
        py = _resolve_python(repo_root, tools_dir)
        if _is_directly_runnable(tools_invariants):
            return ([py, str(tools_invariants)], tools_dir, "tools/tests/test_repo_invariants.py")
        if _has_pytest(py, tools_dir, runner):
            return (
                [py, "-m", "pytest", "tests/test_repo_invariants.py", "-q"],
                tools_dir,
                "pytest tools/tests/test_repo_invariants.py",
            )
        return None

    return None


def _truncate_output(stdout: str, stderr: str, *, max_chars: int = 1200) -> str:
    combined = "\n".join(part.strip() for part in (stdout, stderr) if part.strip()).strip()
    if len(combined) <= max_chars:
        return combined
    return "...(truncated)...\n" + combined[-max_chars:]


def evaluate_stop_hook(
    payload: dict[str, Any],
    *,
    repo_root: Path = REPO_ROOT,
    runner: ProcessRunner = _default_runner,
) -> dict[str, str]:
    """Compute the Codex Stop hook decision."""
    if payload.get("stop_hook_active") is True:
        return {"decision": "allow"}

    if not has_working_tree_changes(repo_root, runner=runner):
        return {"decision": "allow"}

    target = resolve_verify_command(repo_root, runner=runner)
    if target is None:
        return {"decision": "allow"}

    cmd, cwd, label = target
    proc = runner(cmd, cwd)
    if proc.returncode == 0:
        return {"decision": "allow"}

    excerpt = _truncate_output(proc.stdout, proc.stderr)
    reason = (
        f"Verification check ({label}) failed on modified workspace files. "
        f"Fix all failures and re-run {label} before finishing."
    )
    if excerpt:
        reason = f"{reason}\n\n{excerpt}"
    return {"decision": "block", "reason": reason}


def _read_stdin_payload() -> dict[str, Any]:
    if sys.stdin is None or sys.stdin.isatty():
        return {}
    raw = sys.stdin.read().strip()
    if not raw:
        return {}
    try:
        parsed = json.loads(raw)
    except json.JSONDecodeError:
        return {}
    return parsed if isinstance(parsed, dict) else {}


def main() -> int:
    decision = evaluate_stop_hook(
        _read_stdin_payload(),
        repo_root=REPO_ROOT,
        runner=_default_runner,
    )
    if decision.get("decision") == "block":
        print(decision.get("reason", ""), file=sys.stderr, flush=True)
        print(json.dumps(decision), flush=True)
        return 2
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
