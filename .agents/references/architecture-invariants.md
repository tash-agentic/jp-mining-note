# Architecture Invariants & Key File Map

On-demand technical reference migrated from the original fork handoff. Load this file when editing templates, SCSS, JS modules, build/install scripts, or the audio add-on.

## 1. Source, Build, Snapshot & Installer Mechanics

- `tools/make.py` compiles Jinja templates under `src/` (with higher-priority overrides in `overrides/`) and SCSS via Dart Sass into `build/` (when run from `tools/`, into `tools/build/`).
- `tools/install.py --from-build --update` pushes the built templates, CSS, and media to the running Anki profile over AnkiConnect (`updateModelTemplates`, `updateModelStyling`, `storeMediaFile`). Never pass `--no-backup` (and note the installer's `backup/` folder backs up the note template/CSS/media, not your full Anki collection).
- Committed `jp-mining-note/*.html` and `jp-mining-note/style.css` are a release snapshot and are **not** updated by editing `src/` or `overrides/`. Installing without `--from-build` installs the stale snapshot and drops personal source-only features (such as the Jiten button and extra button CSS).
- `config/config.py` is gitignored (copied once from `config/example_config.py`). `css_folders_with_personal()` in `tools/make.py` ensures `"extra"` is appended whenever `src/scss/extra/style.scss` exists, protecting users with an older local `config/config.py`.
- `overrides/*` is gitignored except `overrides/.gitkeep`. Tracked overrides can be edited normally; any **new** file under `overrides/` requires `git add -f`.
- `tools/install.py` ensures `isVerb` exists (`ensure_model_field`), strips references to fields missing on the target note (`omit_missing_note_fields`), updates existing cards, creates `add-if-missing` cards (`Sentence Audio`, `WriteTheWordYouHear`), and skips other absent cards (like `Cloze Deletion Card`).
- Do **not** commit `make.py --to-release`: it injects `"extra"` into compile-options comments, mixes personal CSS into the snapshot, and can create `jp-mining-note/sentence_audio/` and `jp-mining-note/write_the_word/`.

## 2. Narrow-Screen Sentence Joining (`<=850px`)

- Below `850px`, `src/scss/responsive/style.scss` hides `br` inside `.full-sentence`, makes `.center-box-1.full-sentence > .center-box-2` a centered block, and applies `overflow-wrap: anywhere` to `#full_sentence` and `#full_sentence_front`.
- Texthooker sentences often emit one `<div>` or `<p>` per line; converting those to `display: inline` turns inter-element newlines into visible spaces.
- The fix zeroes `font-size: 0` on the container and restores child text size via `font-size: var(--sentence-join-size)`.
- `--sentence-join-size` **must** remain a registered `@property` with `syntax: "<length>"` set to `1em` on the container before `font-size: 0` applies. An untyped custom property re-resolves `1em` against the zeroed parent and collapses text to `0px`.
- Wider viewports preserve stored line breaks. `full-sentence` also wraps `.center-box-1` on the front (`src/jp-mining-note/partials/full_sentence_front.html`).

## 3. Related-Card Live Lookups & Tap Tooltips

- Kanji hover and word indicators (`同`, `漢`, `読`) are live AnkiConnect POST requests to `http://127.0.0.1:8765` with **no `Content-Type` header** (setting one turns the XHR non-simple and can fail CORS preflight in Anki's webview).
- `jpmnAnkiConnectReady` (`src/modules/anki-connect-actions/probe.js`):
  - If `enable-ankiconnect-features` is `true`, resolves immediately.
  - If `false` (when AnkiDroid/AnkiMobile set `.mobile`), probes `{"action": "version", "version": 6}` with an `800ms` timeout and caches the promise. Kioku runs AnkiConnect and often omits `.mobile`, so this probe enables related-card lists there while degrading cleanly on AnkiMobile/AnkiDroid.
  - `isMobile()` checks `document.documentElement.classList.contains("mobile")`, not viewport width.
- **Scoped probe**: Only `kanji-hover` and `word-indicators` use `jpmnAnkiConnectReady`. `src/modules/customize-open-fields/main.js` **must** remain behind the raw `enable-ankiconnect-features` option so AnkiMobile/AnkiDroid do not hang (`check-duplicate-key` was removed).
- **Settled match queries** (do not change):
  - Kanji hover: other `Mining Card` notes whose `Word` contains that kanji and whose reading differs.
  - `同` (`same_word_indicator`): same `Word` and same `WordReadingHiragana`.
  - `漢` (`same_kanji_indicator`): same `Word`, different `WordReadingHiragana`.
  - `読` (`same_reading_indicator`): different `Word`, same `WordReadingHiragana`.
  - Card type string is hard-coded `'Mining Card'`; limits stay `2` oldest reviewed, `2` newest reviewed, `2` new; list rendering must not depend on `guiBrowse`.
- **Tap tooltips (`src/modules/tooltip-builder/tap.js`)**:
  - `jpmnUseTapTooltips()` is true when `isMobile()`, `(hover: none)`, or `(max-width: 850px)`. Kanji hover mode 1 auto-fires only on touch/mobile (`isMobile()` or `(hover: none)`); narrow desktop windows (`<=850px` with hover) keep mode 1 deferral with first-click forwarding on `#dh_reading` under `.tap-tooltips`, and pitch inside lists displays without a second hover. Wide desktop windows keep hover.
  - `jpmnPlaceTapTooltip` clamps panels into the viewport via `translateX` / `translateY`. `.tap-tooltips` rules must set the wrapper background to transparent (overriding the 620px `#FF0000` debug hover-bridge color) and `.hover-tooltip` to `width: 100%`, placed outside the 620px media query so specificity wins.
  - Normalize non-`Element` click targets (text nodes) via `parentElement` so the click handler never throws and leaves panels stuck open.

## 4. Audio Restart Add-on (`addons/jpmn_audio_restart/`)

- `{{WordAudio}}` and `{{SentenceAudio}}` compile to Anki replay buttons; filenames are stripped before the webview sees the card, and `pycmd('play:a:N')` invokes `play_clicked_audio`. Card JS cannot play files directly.
- `__init__.py` patches `AVPlayer._stop_if_playing` and `AVPlayer.clear_queue_and_maybe_interrupt`, wraps `AVPlayer.play_tags`, `aqt.sound.play_clicked_audio`, and `aqt.reviewer.replay_audio` (target-guarded with `_jpmn_audio_restart_wrapped`), and registers `reviewer_did_answer_card` and `reviewer_will_end` via non-iterable `hook._hooks` idempotency (`_jpmn_audio_restart_hook`).
- Because reviewer, previewer, and card layout import `play_clicked_audio` / `replay_audio` by name at import time, `rebind_imported` walks `sys.modules` to rebind all references.
- Keep the add-on as a single `__init__.py` (Anki loads the folder as a top-level module; relative imports can fail).
- Manual presses and replays keep `play_clicked` (forcing `interrupt_current_audio = True` inside `try`/`finally`). Card transitions (`AVPlayer.play_tags`, `clear_queue_and_maybe_interrupt`, `reviewer_did_answer_card`, `reviewer_will_end`) unconditionally call `stop_and_clear()`, which clears `_enqueued` first and delegates to `stop_current_if_playing()` using a module-level in-flight `_stopping_on_done` guard (no persistent attributes on singleton `MpvManager`) to prevent ADR-007 stale `idle-active` races.
- `stop_current_if_playing`: if `mpv` is already idle, sending `stop` does not emit a new idle event and `current_player` stays stuck forever. When idle, clear `_on_done` and call it once **without** also calling `stop()`. `idle_value()` strictly accepts `True`, `1`, `"yes"`, `"true"`, `"1"` (never raw `bool("no")`).
- Wrapping `replay_audio` covers `R`, `F5`, and Kioku's Gamepad `replay` action (`Reviewer.replayAudio`).
- Leave `#pa-silence-audio` / `PASilence` (`_silence.wav`) in `src/jp-mining-note/main/front.html` and `src/jp-mining-note/main/js/front.js` untouched.
- Never gate card HTML on the add-on (AnkiMobile does not load `addons21` Python).
- `addons/jpmn_audio_restart.ankiaddon` must be a flat zip containing only `__init__.py`, `manifest.json` and `config.json` at the archive root (no parent directory, no `__pycache__`). Kioku `<0.2.12` greys out `.ankiaddon` in Install from file; manual fallback is placing all three files in `Files > On My iPhone > Kioku > Anki2/addons21/jpmn_audio_restart/`.

## 5. Pitch Accent & Auto-Kifuku

- Pitch palette variables live in `src/scss/base/common.scss`: `--text-heiban` (blue), `--text-atamadaka` (red), `--text-nakadaka` (orange), `--text-odaka` (green), `--text-kifuku` (purple).
- `paintDisplay` (`src/modules/auto-pitch-accent/main.js`) adds `pa-word-highlight-*` and `pa-sentence-highlight-*`. Sentence coloring targets `b` inside `.highlight-bold` only—never paint the entire sentence.
- Current AJT Japanese (pitch style `"none"`) emits `.high` and `.high_drop`; legacy cards use `.pitchoverline` and `.downstep`. Both sets are styled in `src/scss/base/common.scss`. `.low` and `.low_rise` intentionally stay unmarked.
- `src/modules/auto-pitch-accent/kifuku.js`: `jpmnMoraCount` folds small kana into the previous mora; penultimate-mora accents on verbs color as kifuku; any non-empty `isVerb` field marks a verb (ignoring `PartOfSpeech`); `PartOfSpeech` patterns match whole tokens, not prefixes.

## 6. Lookup Buttons & Custom Back Features

- `overrides/jp-mining-note/partials/custom_back_buttons.html` is included from `src/jp-mining-note/base_back.html` after the backside, so every card extending `base_back.html` gets Nadeshiko, JPDB, and Jiten.
- Each widget reads `{{ T("text:Word") }}` or `{{ T("text:Sentence") }}` and hides when empty.
- Jiten URL: `https://jiten.moe/parse?text=` + `encodeURIComponent(sentence)`; icon is `media/_jiten.png` (listed in `tools/note_files.py`).
- `overrides/jp-mining-note/partials/custom_back_features.js` strips furigana (`rt`, `rp`, `.ajt__info_popup`) when copying the back-side sentence on desktop and prevents furigana pollution in mobile native text selection.

## 7. Key File Map

| Path | Responsibility |
|---|---|
| `tools/make.py` | `Generator`, `css_folders_with_personal` |
| `tools/install.py` | `NoteUpdater`, `MediaInstaller`, `ensure_model_field`, `omit_missing_note_fields`, `partition_card_templates` |
| `tools/note_files.py` | `NOTE_DATA` card templates (`main`, `pa_sent`, `pa_word`, `cloze_deletion`, `sentence_audio`, `write_the_word`), build pipeline, static media list |
| `config/example_config.py` | Committed compile options, `css-folders`, `templates-override-folder` |
| `config/jpmn_opts.jsonc` | Runtime options, keybinds, `enable-ankiconnect-features` |
| `src/jp-mining-note/base_back.html` | Base back template including `custom_back_buttons.html` |
| `overrides/jp-mining-note/partials/custom_back_buttons.html` | Nadeshiko, JPDB, Jiten lookup widgets |
| `overrides/jp-mining-note/partials/custom_back_features.js` | Desktop copy-without-furigana & mobile clean furigana observer |
| `src/scss/extra/style.scss` | Personal type sizes and lookup button styles |
| `src/scss/responsive/style.scss` | `@property --sentence-join-size`, `<=850px` sentence join, `.tap-tooltips` |
| `src/scss/base/common.scss` | Pitch palette, `.pitchoverline`, `.downstep`, `.high`, `.high_drop` |
| `src/modules/auto-pitch-accent/main.js` | `paintDisplay`, `applyPAColorTags`, `JPMNAutoPA` |
| `src/modules/auto-pitch-accent/kifuku.js` | `jpmnMoraCount`, `jpmnIsVerb`, `jpmnIsAutoKifuku` |
| `src/modules/anki-connect-actions/probe.js` | `jpmnProbeAnkiConnect`, `jpmnAnkiConnectReady` |
| `src/modules/kanji-hover/main.js` | `JPMNKanjiHover.runMode` |
| `src/modules/word-indicators/main.js` | `JPMNSameReadingIndicator` (`同`/`漢`/`読` queries) |
| `src/modules/tooltip-builder/tap.js` | `jpmnUseTapTooltips`, `jpmnPlaceTapTooltip`, `jpmnInstallTapTooltips` |
| `src/modules/tooltip-builder/main.js` | `buildCardDiv` (skips hover-only pitch when `tap-tooltips` active) |
| `src/modules/customize-open-fields/main.js` | Raw AnkiConnect gate (intentionally skips probe) |
| `src/jp-mining-note/main/front.html`, `src/jp-mining-note/main/js/front.js` | `#pa-silence-audio` handling |
| `addons/jpmn_audio_restart/__init__.py` | `idle_value`, `backend_is_idle`, `stop_current_if_playing`, `stop_and_clear`, `play_clicked`, `rebind_imported`, `_install_replay`, `_install_transition_stop` |
| `addons/jpmn_audio_restart.ankiaddon` | Flat zip archive of the add-on |
| `tools/tests/test_audio_restart.py` | Player queue state machine & `.ankiaddon` zip byte verification |
| `tools/tests/test_jiten_button.py` | Button order, label, URL, `_jiten.png` sync |
| `tools/tests/test_personal_css.py` | `css_folders_with_personal` |
| `tools/tests/test_repo_invariants.py` | Agent-config budget/spec checks & cross-file structural invariants |
