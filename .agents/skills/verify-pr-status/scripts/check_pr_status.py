#!/usr/bin/env python3
"""Check live GitHub PR merge, draft, and CI run status without GraphQL statusCheckRollup 403s.

Pure Python 3.12+ standard library wrapping the authenticated `gh` CLI.
Strictly non-interactive, cross-platform (Linux/macOS/Windows), and agent-friendly:
structured JSON on stdout with `--json`, diagnostics on stderr.

Exit codes:
  0 - All requested PRs queried cleanly
  1 - One or more `gh` CLI queries failed (network, auth, or unknown PR)
  2 - Invalid CLI arguments or target syntax
"""

from __future__ import annotations

import argparse
import json
import re
import subprocess
import sys
from dataclasses import asdict, dataclass, field
from typing import Any

PR_URL_RE = re.compile(r"^https?://github\.com/([A-Za-z0-9_.-]+/[A-Za-z0-9_.-]+)/pull/(\d+)/?$")
REPO_PR_RE = re.compile(r"^([A-Za-z0-9_.-]+/[A-Za-z0-9_.-]+)#(\d+)$")
PLAIN_PR_RE = re.compile(r"^#?(\d+)$")
PR_FIELDS = "number,state,isDraft,title,headRefName,headRefOid,mergedAt,mergeCommit,url"
OPEN_LIST_FIELDS = "number,state,isDraft,title,headRefName,headRefOid,url"
RUN_FIELDS = "databaseId,name,status,conclusion,url"


@dataclass(frozen=True)
class PrTarget:
    """Normalized Pull Request reference."""

    number: int
    repo: str | None = None


@dataclass
class PrStatusResult:
    """Structured live status for a single Pull Request."""

    repo: str | None
    number: int
    state: str
    effective_status: str
    is_draft: bool = False
    title: str = ""
    head_ref: str = ""
    head_sha: str = ""
    merged_at: str | None = None
    merge_commit: str | None = None
    url: str = ""
    ci_runs: list[dict[str, Any]] = field(default_factory=list)
    ci_note: str | None = None
    error: str | None = None


def parse_pr_target(raw: str, *, default_repo: str | None = None) -> PrTarget:
    """Parse `12`, `#12`, `owner/repo#12`, or a GitHub PR URL into a PrTarget."""
    token = raw.strip()
    if match := PR_URL_RE.match(token):
        return PrTarget(repo=match.group(1), number=int(match.group(2)))
    if match := REPO_PR_RE.match(token):
        return PrTarget(repo=match.group(1), number=int(match.group(2)))
    if match := PLAIN_PR_RE.match(token):
        return PrTarget(repo=default_repo, number=int(match.group(1)))
    raise ValueError(
        f"Invalid PR target {raw!r}; expected <number>, #<number>, <owner>/<repo>#<number>, "
        "or https://github.com/<owner>/<repo>/pull/<number>."
    )


def _run_gh(args: list[str]) -> subprocess.CompletedProcess[str]:
    try:
        return subprocess.run(
            ["gh", *args],
            capture_output=True,
            text=True,
            encoding="utf-8",
            errors="replace",
            check=False,
        )
    except OSError as exc:
        return subprocess.CompletedProcess(
            args=["gh", *args],
            returncode=127,
            stdout="",
            stderr=str(exc),
        )


def _derive_effective_status(state: str, *, is_draft: bool) -> str:
    upper = state.upper()
    if upper == "OPEN" and is_draft:
        return "DRAFT"
    return upper


def _fetch_ci_runs(repo: str | None, head_sha: str) -> tuple[list[dict[str, Any]], str | None]:
    if not head_sha:
        return [], None
    cmd = ["run", "list", "--commit", head_sha, "--limit", "10", "--json", RUN_FIELDS]
    if repo:
        cmd.extend(["--repo", repo])
    proc = _run_gh(cmd)
    if proc.returncode != 0:
        detail = (proc.stderr or proc.stdout).strip() or "gh run list failed"
        return [], f"CI lookup unavailable: {detail}"
    try:
        parsed = json.loads(proc.stdout or "[]")
    except json.JSONDecodeError as exc:
        return [], f"CI lookup JSON parse error: {exc}"
    if not isinstance(parsed, list):
        return [], None
    return [dict(item) for item in parsed if isinstance(item, dict)], None


def _build_result_from_payload(
    payload: dict[str, Any],
    *,
    repo: str | None,
    include_ci: bool,
) -> PrStatusResult:
    state = str(payload.get("state") or "UNKNOWN").upper()
    is_draft = bool(payload.get("isDraft", False))
    head_sha = str(payload.get("headRefOid") or "")
    url = str(payload.get("url") or "")
    inferred_repo = repo
    if inferred_repo is None and url:
        if match := PR_URL_RE.match(url):
            inferred_repo = match.group(1)

    merge_commit_obj = payload.get("mergeCommit")
    merge_sha = (
        str(merge_commit_obj.get("oid"))
        if isinstance(merge_commit_obj, dict) and merge_commit_obj.get("oid")
        else None
    )

    ci_runs: list[dict[str, Any]] = []
    ci_note: str | None = None
    if include_ci and state == "OPEN" and head_sha:
        ci_runs, ci_note = _fetch_ci_runs(inferred_repo, head_sha)

    return PrStatusResult(
        repo=inferred_repo,
        number=int(payload.get("number", 0)),
        state=state,
        effective_status=_derive_effective_status(state, is_draft=is_draft),
        is_draft=is_draft,
        title=str(payload.get("title") or ""),
        head_ref=str(payload.get("headRefName") or ""),
        head_sha=head_sha,
        merged_at=str(payload["mergedAt"]) if payload.get("mergedAt") else None,
        merge_commit=merge_sha,
        url=url,
        ci_runs=ci_runs,
        ci_note=ci_note,
    )


def check_pr_target(target: PrTarget, *, include_ci: bool = True) -> PrStatusResult:
    """Query a single PR via `gh pr view` (without GraphQL statusCheckRollup)."""
    cmd = ["pr", "view", str(target.number), "--json", PR_FIELDS]
    if target.repo:
        cmd.extend(["--repo", target.repo])
    proc = _run_gh(cmd)
    if proc.returncode != 0:
        detail = (proc.stderr or proc.stdout).strip() or f"gh pr view exited {proc.returncode}"
        return PrStatusResult(
            repo=target.repo,
            number=target.number,
            state="ERROR",
            effective_status="UNVERIFIED",
            error=detail,
        )
    try:
        payload = json.loads(proc.stdout)
    except json.JSONDecodeError as exc:
        return PrStatusResult(
            repo=target.repo,
            number=target.number,
            state="ERROR",
            effective_status="UNVERIFIED",
            error=f"Invalid JSON from gh pr view: {exc}",
        )
    if not isinstance(payload, dict):
        return PrStatusResult(
            repo=target.repo,
            number=target.number,
            state="ERROR",
            effective_status="UNVERIFIED",
            error="Unexpected non-object JSON payload from gh pr view",
        )
    return _build_result_from_payload(payload, repo=target.repo, include_ci=include_ci)


def list_open_prs(
    *,
    repo: str | None = None,
    limit: int = 30,
    include_ci: bool = True,
) -> tuple[list[PrStatusResult], str | None]:
    """List currently open PRs via `gh pr list --state open`."""
    cmd = ["pr", "list", "--state", "open", "--limit", str(limit), "--json", OPEN_LIST_FIELDS]
    if repo:
        cmd.extend(["--repo", repo])
    proc = _run_gh(cmd)
    if proc.returncode != 0:
        detail = (proc.stderr or proc.stdout).strip() or f"gh pr list exited {proc.returncode}"
        return [], detail
    try:
        items = json.loads(proc.stdout or "[]")
    except json.JSONDecodeError as exc:
        return [], f"Invalid JSON from gh pr list: {exc}"
    if not isinstance(items, list):
        return [], "Unexpected non-list JSON payload from gh pr list"
    results = [
        _build_result_from_payload(dict(item), repo=repo, include_ci=include_ci)
        for item in items
        if isinstance(item, dict)
    ]
    return results, None


def _format_ci_summary(res: PrStatusResult) -> str:
    if res.ci_note:
        return res.ci_note
    if not res.ci_runs:
        return "-"
    parts = [
        f"{run.get('name', 'CI')}:{run.get('conclusion') or run.get('status', 'unknown')}"
        for run in res.ci_runs
    ]
    return ", ".join(parts)


def _build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        prog="check_pr_status.py",
        description=(
            "Verify live GitHub PR state (MERGED/OPEN/DRAFT/CLOSED) and Actions CI runs "
            "via `gh` CLI without triggering GraphQL statusCheckRollup 403 errors."
        ),
        epilog=(
            "Examples:\n"
            "  python3 scripts/check_pr_status.py 12 tash-agentic/Grok-Agent-Center#1 --json\n"
            "  python3 scripts/check_pr_status.py --open --repo tash-agentic/control-center"
        ),
        formatter_class=argparse.RawDescriptionHelpFormatter,
    )
    parser.add_argument(
        "targets",
        nargs="*",
        help="PR targets: <number>, #<number>, <owner>/<repo>#<number>, or GitHub PR URL.",
    )
    parser.add_argument(
        "--repo",
        default=None,
        help="Default GitHub repository (owner/repo) for bare PR numbers or --open.",
    )
    parser.add_argument(
        "--open",
        action="store_true",
        dest="list_open",
        help="List all currently open PRs in --repo (or the current repository).",
    )
    parser.add_argument(
        "--no-ci",
        action="store_true",
        help="Skip `gh run list` CI lookups for open PRs.",
    )
    parser.add_argument(
        "--limit",
        type=int,
        default=30,
        help="Maximum open PRs to fetch when using --open (default: 30).",
    )
    parser.add_argument(
        "--json",
        action="store_true",
        dest="as_json",
        help="Emit structured JSON array/object to stdout.",
    )
    return parser


def main(argv: list[str] | None = None) -> int:
    parser = _build_parser()
    args = parser.parse_args(argv)

    if not args.targets and not args.list_open:
        print(
            "Error: specify at least one PR target (e.g. `12` or `owner/repo#1`) or pass `--open`.",
            file=sys.stderr,
        )
        return 2

    parsed_targets: list[PrTarget] = []
    for raw in args.targets:
        try:
            parsed_targets.append(parse_pr_target(raw, default_repo=args.repo))
        except ValueError as exc:
            print(f"Error: {exc}", file=sys.stderr)
            return 2

    include_ci = not args.no_ci
    results: list[PrStatusResult] = []
    errors: list[str] = []

    if args.list_open:
        open_results, list_err = list_open_prs(
            repo=args.repo,
            limit=args.limit,
            include_ci=include_ci,
        )
        results.extend(open_results)
        if list_err:
            errors.append(list_err)

    for target in parsed_targets:
        res = check_pr_target(target, include_ci=include_ci)
        results.append(res)
        if res.error:
            errors.append(f"{res.repo or 'current'}#{res.number}: {res.error}")

    if args.as_json:
        payload = {
            "ok": not errors,
            "count": len(results),
            "errors": errors,
            "pull_requests": [asdict(r) for r in results],
        }
        print(json.dumps(payload, indent=2))
    else:
        if not results and not errors:
            print("No open pull requests found.")
        for res in results:
            label = f"{res.repo}#{res.number}" if res.repo else f"#{res.number}"
            detail = (
                f"mergedAt={res.merged_at}"
                if res.effective_status == "MERGED"
                else f"ci=[{_format_ci_summary(res)}]"
                if res.effective_status in {"OPEN", "DRAFT"}
                else (res.error or res.state)
            )
            print(f"[{res.effective_status}] {label} — {res.title or '(no title)'} ({detail})")
        for err in errors:
            print(f"ERROR: {err}", file=sys.stderr)

    return 0 if not errors else 1


if __name__ == "__main__":
    raise SystemExit(main())
