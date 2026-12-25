"""Deterministic guardrails for agent configuration and load-bearing fork invariants."""

import re
from pathlib import Path

import pytest
import yaml

ROOT = Path(__file__).resolve().parents[2]
SKILL_NAME_RE = re.compile(r"^[a-z0-9]+(?:-[a-z0-9]+)*$")
IMG_SRC_RE = re.compile(r'<img\b[^>]*\bsrc="([^"]+)"')
AGENT_REF_RE = re.compile(r"`(\.agents/[A-Za-z0-9_./-]+)`")
OPTIONAL_AGENT_REFS = frozenset({".agents/HANDOFF.md"})
HANDOFF_SECTIONS = (
    "## Do-Not-Compact Anchors",
    "## Pending Questions (Re-prompt on Next Turn)",
    "## Immediate Next-Session To-Do",
    "## Active Context & Last Verified State",
    "## Exact Resume Command",
)


def _parse_frontmatter(md_path_or_text: Path | str) -> tuple[dict, str]:
    if isinstance(md_path_or_text, Path):
        label = str(md_path_or_text)
        text = md_path_or_text.read_text(encoding="utf-8")
    else:
        label = "<markdown>"
        text = md_path_or_text
    assert text.startswith("---\n"), f"{label} must start with YAML frontmatter"
    _, fm_text, body = text.split("---\n", 2)
    data = yaml.safe_load(fm_text)
    assert isinstance(data, dict), f"{label} frontmatter must be a mapping"
    return data, body


def validate_handoff_markdown(text: str) -> None:
    lines = text.splitlines()
    assert len(lines) <= 120, f".agents/HANDOFF.md has {len(lines)} lines; keep <= 120"

    fm, body = _parse_frontmatter(text)
    for str_key in ("updated", "branch", "head"):
        val = fm.get(str_key)
        assert isinstance(val, str) and val.strip(), (
            f"Missing/empty {str_key} in HANDOFF.md"
        )
    pending = fm.get("pending_questions")
    assert isinstance(pending, bool), "pending_questions in HANDOFF.md must be a boolean"

    matches = []
    for heading in HANDOFF_SECTIONS:
        match = re.search(rf"^{re.escape(heading)}\s*$", body, flags=re.MULTILINE)
        assert match is not None, f"HANDOFF.md missing required section: {heading}"
        matches.append(match)

    positions = [m.start() for m in matches]
    assert positions == sorted(
        positions
    ), "HANDOFF.md sections must stay in exact priority order"

    pending_block = body[matches[1].end() : matches[2].start()]
    queued_items = re.findall(r"^\s*-\s*\[\?\]\s+\S+", pending_block, flags=re.MULTILINE)

    if pending:
        assert queued_items, (
            "pending_questions is true, so Pending Questions must list at least one '- [?] ...' item"
        )
    else:
        assert not queued_items, (
            "pending_questions is false, so Pending Questions must not contain unanswered '- [?] ...' items"
        )


def test_agents_md_exists_within_line_budget_and_not_shadowed():
    agents_md = ROOT / "AGENTS.md"
    assert agents_md.is_file()
    lines = agents_md.read_text(encoding="utf-8").splitlines()
    assert len(lines) <= 150, f"AGENTS.md has {len(lines)} lines; keep it <= 150"
    claude_md = ROOT / "CLAUDE.md"
    if claude_md.exists() or claude_md.is_symlink():
        assert claude_md.is_file() and not claude_md.is_symlink(), (
            "CLAUDE.md must be a real file, not a symlink"
        )
        claude_text = claude_md.read_text(encoding="utf-8")
        assert claude_text.strip(), "CLAUDE.md must not be blank"
        assert len(claude_text.splitlines()) <= 5, "CLAUDE.md must stay <= 5 lines"
        assert "AGENTS.md" in claude_text, "CLAUDE.md must reference AGENTS.md"


def test_agents_md_local_references_exist():
    text = (ROOT / "AGENTS.md").read_text(encoding="utf-8")
    refs = sorted(set(AGENT_REF_RE.findall(text)))
    assert refs, "AGENTS.md should link to on-demand .agents/ references and skills"
    for rel in refs:
        clean_rel = rel.rstrip("/")
        target = ROOT / clean_rel
        if clean_rel in OPTIONAL_AGENT_REFS:
            assert target.parent.is_dir(), f"Missing parent dir for optional ref: {rel}"
        else:
            assert target.exists(), f"AGENTS.md references missing path: {rel}"


def test_agent_skills_follow_open_spec():
    skills_dir = ROOT / ".agents" / "skills"
    assert skills_dir.is_dir()
    skill_dirs = sorted(p for p in skills_dir.iterdir() if p.is_dir())
    names = {p.name for p in skill_dirs}
    assert {"never-forget", "session-handoff", "session-resume"} <= names

    for skill_dir in skill_dirs:
        skill_md = skill_dir / "SKILL.md"
        assert skill_md.is_file(), f"Missing SKILL.md in {skill_dir}"
        lines = skill_md.read_text(encoding="utf-8").splitlines()
        assert len(lines) <= 500, f"{skill_md} exceeds 500-line skill budget"

        fm, body = _parse_frontmatter(skill_md)
        name = fm.get("name")
        desc = fm.get("description")
        assert name == skill_dir.name, f"{skill_md} name must match directory name"
        assert isinstance(name, str) and 1 <= len(name) <= 64
        assert SKILL_NAME_RE.match(name), f"Invalid skill name: {name}"
        assert isinstance(desc, str) and 1 <= len(desc.strip()) <= 1024
        assert body.strip(), f"{skill_md} body must not be empty"


def test_handoff_md_follows_bounded_schema_and_queue_contract():
    handoff_md = ROOT / ".agents" / "HANDOFF.md"
    if handoff_md.exists():
        validate_handoff_markdown(handoff_md.read_text(encoding="utf-8"))


def test_handoff_validator_enforces_schema_budget_order_and_queue():
    queued_doc = """---
updated: "2026-12-05"
branch: "feat/example"
head: "abc1234"
pending_questions: true
---
# Session Handoff
## Do-Not-Compact Anchors
- Anchor 1
## Pending Questions (Re-prompt on Next Turn)
- [?] Lock rule X via never-forget?
## Immediate Next-Session To-Do
- [ ] Next task
## Active Context & Last Verified State
- Verified pytest
## Exact Resume Command
```bash
git status -sb
```
"""
    validate_handoff_markdown(queued_doc)

    # Valid resolved state (pending_questions: false with - None.)
    resolved_doc = queued_doc.replace(
        "pending_questions: true", "pending_questions: false"
    ).replace("- [?] Lock rule X via never-forget?", "- None.")
    validate_handoff_markdown(resolved_doc)

    # Mismatched flag (pending_questions: false while [?] remains) must fail
    with pytest.raises(AssertionError):
        validate_handoff_markdown(
            queued_doc.replace("pending_questions: true", "pending_questions: false")
        )

    # Mismatched flag (pending_questions: true with no [?] item) must fail
    with pytest.raises(AssertionError):
        validate_handoff_markdown(
            queued_doc.replace("- [?] Lock rule X via never-forget?", "- None.")
        )

    # Exceeding 120-line budget must fail
    bloated_doc = resolved_doc + ("\n- extra line" * 120)
    with pytest.raises(AssertionError, match="<= 120"):
        validate_handoff_markdown(bloated_doc)

    # Out-of-order sections must fail
    reordered_doc = """---
updated: "2026-12-05"
branch: "feat/example"
head: "abc1234"
pending_questions: false
---
## Immediate Next-Session To-Do
- [ ] Next task
## Do-Not-Compact Anchors
- Anchor 1
## Pending Questions (Re-prompt on Next Turn)
- None.
## Active Context & Last Verified State
- Verified pytest
## Exact Resume Command
```bash
git status -sb
```
"""
    with pytest.raises(AssertionError, match="priority order"):
        validate_handoff_markdown(reordered_doc)

    # Non-boolean pending_questions must fail
    with pytest.raises(AssertionError, match="boolean"):
        validate_handoff_markdown(
            resolved_doc.replace("pending_questions: false", 'pending_questions: "no"')
        )


def test_agent_role_specs_exist_and_have_required_sections():
    agents_dir = ROOT / ".agents" / "agents"
    expected = ("researcher.md", "implementer.md", "verifier.md", "memory-steward.md")
    for filename in expected:
        path = agents_dir / filename
        assert path.is_file(), f"Missing role spec: {path}"
        content = path.read_text(encoding="utf-8")
        for heading in ("## Purpose", "## Constraints", "## Required Output Format"):
            assert heading in content, f"{path} missing {heading}"


def test_sentence_join_registered_length_property():
    scss = (ROOT / "src" / "scss" / "responsive" / "style.scss").read_text(
        encoding="utf-8"
    )
    assert "@property --sentence-join-size" in scss
    assert 'syntax: "<length>"' in scss


def test_pitch_styles_keep_legacy_and_ajt_classes():
    scss = (ROOT / "src" / "scss" / "base" / "common.scss").read_text(encoding="utf-8")
    for selector in (".pitchoverline", ".downstep", ".high", ".high_drop"):
        assert selector in scss, f"Missing pitch selector {selector} in common.scss"


def test_custom_back_button_icons_synced_and_kotu_absent():
    buttons_html = (
        ROOT / "overrides" / "jp-mining-note" / "partials" / "custom_back_buttons.html"
    ).read_text(encoding="utf-8")
    note_files = (ROOT / "tools" / "note_files.py").read_text(encoding="utf-8")

    assert "kotu" not in buttons_html.lower(), "KOTU was intentionally removed"
    icons = IMG_SRC_RE.findall(buttons_html)
    assert icons, "Expected lookup button icons in custom_back_buttons.html"
    for icon in icons:
        assert (ROOT / "media" / icon).is_file(), f"Missing media/{icon}"
        assert f'"{icon}"' in note_files, f"{icon} missing from tools/note_files.py"


def test_ankiconnect_xhr_omits_content_type_and_probe_is_scoped():
    ac_dir = ROOT / "src" / "modules" / "anki-connect-actions"
    for js_file in sorted(ac_dir.glob("*.js")):
        text = js_file.read_text(encoding="utf-8")
        assert (
            "content-type" not in text.lower()
        ), f"{js_file} must not set Content-Type (breaks Anki webview CORS preflight)"

    customize_path = ROOT / "src" / "modules" / "customize-open-fields" / "main.js"
    customize_text = customize_path.read_text(encoding="utf-8")
    assert (
        "jpmnAnkiConnectReady" not in customize_text
    ), "customize-open-fields must stay behind raw enable-ankiconnect-features"

    assert not (
        ROOT / "src" / "modules" / "check-duplicate-key"
    ).exists(), "check-duplicate-key module was removed"
    for rel in (
        "src/modules/main.html",
        "config/example_config.py",
        "config/jpmn_opts.jsonc",
    ):
        rel_text = (ROOT / rel).read_text(encoding="utf-8")
        assert (
            "check-duplicate-key" not in rel_text
        ), f"check-duplicate-key must be removed from {rel}"
