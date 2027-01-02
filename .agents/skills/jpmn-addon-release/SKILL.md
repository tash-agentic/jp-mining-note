---
name: jpmn-addon-release
description: Workflow and invariants for modifying addons/jpmn_audio_restart/ and rebuilding the flat addons/jpmn_audio_restart.ankiaddon package. Use whenever changing Anki/Kioku audio playback restart behavior or packaging the add-on.
---

# JP Mining Note Audio Add-on Release Workflow

Use this skill whenever editing `addons/jpmn_audio_restart/` or rebuilding `addons/jpmn_audio_restart.ankiaddon`.

## 1. Preserve Add-on Invariants

Read Section 4 of `.agents/references/architecture-invariants.md` before changing playback logic:
- **Single module**: Keep all add-on Python code in `addons/jpmn_audio_restart/__init__.py` (Anki loads add-on directories as top-level modules; relative imports can fail).
- **Rebind imported callables**: Patch `AVPlayer._stop_if_playing` and `AVPlayer.clear_queue_and_maybe_interrupt`, wrap `AVPlayer.play_tags`, `aqt.sound.play_clicked_audio`, and `aqt.reviewer.replay_audio` with target-based `_jpmn_audio_restart_wrapped` guards, call `rebind_imported` across `sys.modules`, and register `reviewer_did_answer_card` / `reviewer_will_end` deduplicated via `hook._hooks` (`_jpmn_audio_restart_hook`) — never iterate `aqt.gui_hooks` objects directly.
- **Strict idle handling**: `idle_value()` must only accept `True`, `1`, `"yes"`, `"true"`, `"1"` (never `bool("no")`). When `backend_is_idle(current)` is true, clear `_on_done` and invoke it once **without** also calling `current.stop()`.
- **Scoped interruption & transition cutoff**: Manual presses and replays keep `play_clicked` (`interrupt_current_audio = True` inside `try`/`finally`), while card transitions unconditionally call `stop_and_clear()` (clearing `_enqueued` first, then `stop_current_if_playing()`). Guard in-flight stops with module-level `_stopping_on_done` (never attach persistent attributes to singleton `current_player` / `MpvManager`) and roll back on `stop()` errors to prevent ADR-007 stale `idle-active` races.
- **No template coupling**: Never touch `#pa-silence-audio` / `PASilence` and never make card templates depend on this add-on (AnkiMobile does not load `addons21` Python).

## 2. Rebuild the Flat `.ankiaddon` Package

AnkiWeb and local **Tools > Add-ons > Install from file…** reject zips that wrap files in a parent directory or include `__pycache__`. Rebuild `addons/jpmn_audio_restart.ankiaddon` from the repository root with:

```bash
python3 -c '
import zipfile
from pathlib import Path
src = Path("addons/jpmn_audio_restart")
out = Path("addons/jpmn_audio_restart.ankiaddon")
with zipfile.ZipFile(out, "w", compression=zipfile.ZIP_DEFLATED) as zf:
    for name in ("__init__.py", "manifest.json", "config.json"):
        zf.write(src / name, arcname=name)
'
```

## 3. Verify

Run from `tools/`:
```bash
python3 -m pytest ./tests/test_audio_restart.py ./tests/test_repo_invariants.py -v
```
Confirm `test_ankiaddon_package_is_a_flat_zip_of_the_source` passes (exact archive root members `["__init__.py", "manifest.json", "config.json"]` matching source bytes).

## 4. User Device Reminder

Note sync does **not** sync add-ons and `make.py` does **not** build/install `.ankiaddon`. Remind the user:
- **Desktop Anki & Kioku `>=0.2.12`**: Tools > Add-ons > Install from file… -> `addons/jpmn_audio_restart.ankiaddon`, then restart (close Kioku from app switcher on iPhone).
- **Kioku `<0.2.12` fallback**: Place `__init__.py`, `manifest.json` and `config.json` in `Files > On My iPhone > Kioku > Anki2/addons21/jpmn_audio_restart/`.
- **Not verified here**: Live playback on desktop Anki, Kioku, or AnkiMobile.
