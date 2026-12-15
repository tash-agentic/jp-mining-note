---
name: jpmn-card-change
description: End-to-end workflow for editing jp-mining-note card templates, Jinja partials, SCSS stylesheets, JS modules, overrides, or lookup buttons. Use whenever changing anything under src/, overrides/, config/, media/, or tools/make.py and tools/install.py.
---

# JP Mining Note Card Change Workflow

Follow this procedure for every change to card HTML, Jinja macros, SCSS, JS modules, overrides, or lookup-button assets.

## 1. Put Changes in the Right Place

- **Templates & JS modules**: Edit under `src/jp-mining-note/` or `src/modules/`.
- **Personal overrides** (e.g., `custom_back_buttons.html`, `custom_back_features.js`, `frequent_mixups.html`): Edit under `overrides/jp-mining-note/`.
  - **Footgun**: `overrides/*` is gitignored except `.gitkeep`. If you create a **new** file under `overrides/`, stage it with `git add -f <path>` and verify it appears in `git status`.
- **Stylesheets**:
  - Personal overrides & button styles → `src/scss/extra/style.scss`
  - Responsive layout (`<=850px` sentence join, `.tap-tooltips`) → `src/scss/responsive/style.scss`
  - Pitch accent colors & classes (`.pitchoverline`, `.downstep`, `.high`, `.high_drop`) → `src/scss/base/common.scss`
- **Lookup buttons & media**:
  - Use `{{ T("text:Word") }}` or `{{ T("text:Sentence") }}` and hide the button when empty.
  - Keep the icon filename identical in `overrides/jp-mining-note/partials/custom_back_buttons.html`, `media/`, and `NOTE_DATA["media-install"]["static"]` in `tools/note_files.py`.
  - Never re-add KOTU.
- **Never edit the committed release snapshot directly** (`jp-mining-note/*.html`, `jp-mining-note/style.css`) and **never commit `make.py --to-release`**.

## 2. Check Load-Bearing Invariants Before Editing

If touching any of these areas, read the matching section in `.agents/references/architecture-invariants.md` first:
- Narrow-screen sentence join (`@property --sentence-join-size`)
- AnkiConnect XHR (no `Content-Type` header; probe scoped to `kanji-hover` and `word-indicators` only; settled `同`/`漢`/`読` queries)
- Pitch classes (keep legacy + AJT classes; color bold targets only; small-kana mora folding)
- `#pa-silence-audio` / `PASilence` (do not touch)

## 3. Build, Test & Inspect

Run from `tools/`:
```bash
python3 make.py
python3 -m pytest ./tests -v
```
- Add or update unit/invariant tests under `tools/tests/` covering the new behavior.
- Confirm `git status` shows **zero** modified files under `jp-mining-note/` (the release snapshot).

## 4. Report Honestly & Hand Over Windows Install Command

In your summary and PR description:
- **Verified here**: `make.py`, `pytest`, CI status (and any browser check if applicable).
- **Not verified here**: Desktop Anki, Kioku, AnkiMobile, AnkiDroid (never claim device acceptance from a browser fixture).
- Give the user the single-line PowerShell install command for after they pull/merge on Windows:
  ```powershell
  Push-Location tools; ..\.venv\Scripts\python.exe make.py; ..\.venv\Scripts\python.exe install.py --from-build --update; Pop-Location
  ```
- Wait for explicit user approval before merging to `master` (`git merge --no-ff`, never squash, include `Co-authored-by: tash-agentic <tashhhhhh@users.noreply.github.com>`).
