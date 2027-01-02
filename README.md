# jp-mining-note

## Install and update

For a **new profile**, download the starter deck and Restart Audio add-on from
[GitHub Releases](https://github.com/tash-agentic/jp-mining-note/releases/latest).
Import the .apkg once, install the .ankiaddon from file and restart. No AnkiWeb
ID or GitHub credentials are needed. Never import the starter deck over an existing
mining collection. Existing unmarked templates require a separate migration.

The add-on checks once a day per profile on startup. Use **Tools > Check for Updates
(JP Mining Note)** at any time. In the add-on configuration, set `auto_update` to
`false` for manual checks only or change `update_channel` from `stable` to `dev`
to receive development builds and newer stable releases. Restart after code updates so the new add-on can check the template bundle. With automatic checks disabled, run the manual check again after restart.
Switching to stable waits for the next newer stable version.

Release cards load runtime settings from `_jpmn-options.js`. Put custom styling below `/* User overrides */`. Edited runtime options, media CSS and extra personal fields are preserved. Edits to managed card HTML or CSS, missing mandatory fields, unfamiliar card layouts and schema changes block automatic replacement. Model snapshots and changed media are kept under the add-on's `user_files/backups` folder. Close Anki before restoring files.
The updater trusts the GitHub repository and its release publishers. Checksums
detect corrupted downloads and do not authenticate a compromised publisher.

### Release maintainers

From tools with Python 3.12, requirements.txt, anki==26.11 and Dart Sass installed,
run `python release.py v0.12.0-dev.1 ../dist` to rehearse locally. The starter
schema is pinned in [the packager](tools/release.py). Its 47 mandatory fields and five card
types define the public release baseline (extra personal fields are allowed anywhere in a
user's note type and preserved across updates), separate from the old 38-field example deck.
Tag tested commits on dev with vX.Y.Z-dev.N for prereleases and the approved
commit on master with vX.Y.Z for stable. The workflow publishes five files.
Test the dev package on a disposable profile on Desktop and Kioku before stable.
Check tap, replay, flip, grade and exit with overlapping audio, then verify
the updated model syncs without a full upload and local options remain intact.

This repository is a personal fork of [Aquafina-water-bottle/jp-mining-note](https://github.com/Aquafina-water-bottle/jp-mining-note).
The original is an Anki card template for studying Japanese.
This fork keeps that note and changes the pitch display, the phone layout, the related-card lists, and audio playback.

The picture below is the original note's example.

[![Example of the original jp-mining-note](https://github.com/Aquafina-water-bottle/jp-mining-note/raw/master/docs/docs/assets/nisemono_readme.png)](https://github.com/Aquafina-water-bottle/jp-mining-note/raw/master/docs/docs/assets/nisemono_readme.png)


# What this fork changes

## Pitch accent

The reading, the pitch display, and the overline take the color of the pitch type: heiban blue, atamadaka red, nakadaka orange, odaka green, and kifuku purple.
Bold target words in the sentence and in definitions use that same color.
Current AJT Japanese pitch classes are drawn the same way as the older `pitchoverline` and downstep classes, and both sets of classes stay on the card.

## Phone and Kioku

On a narrow screen, 850px and below, the stored sentence lines join into one centered paragraph.
Wider layouts keep the stored line breaks.

A tap opens the related Mining cards: words that share a kanji, words with the same spelling and a different reading, and homophones.
The list opens when AnkiConnect answers at `127.0.0.1:8765`, which is how it works in Kioku.
A wide desktop window still opens those lists on hover.
AnkiMobile and AnkiDroid leave the lists closed, because they do not run AnkiConnect. The card itself still shows.

## Audio

A play button, the R key, and Kioku's Replay audio control stop the current clip and start the requested audio from the beginning.
That behavior lives in the add-on **JP Mining Note: Restart Audio**, because the card template cannot own Anki's player.
Desktop Anki and Kioku load it. AnkiMobile keeps its own player, and the note does not depend on the add-on.

Install [`addons/jpmn_audio_restart.ankiaddon`](https://github.com/tash-agentic/jp-mining-note/raw/master/addons/jpmn_audio_restart.ankiaddon) with Tools › Add-ons › Install from file…, then restart.
On iPhone, close Kioku from the app switcher and open it again.
The note build does not compile or install this add-on.

## Lookups and extra cards

Every card back has a Nadeshiko button that searches the word, a JPDB button that searches the sentence, and a Jiten button that opens that sentence on jiten.moe.

Two extra card types are added when the note does not already have them:

- **Sentence Audio**, whose front reads "JP Sentence Audio Card"
- **WriteTheWordYouHear**, whose front reads "Write the word you hear"


# Original note

The documentation, the example picture, and the demos below are Aquafina's. They describe the original template.

## Get started

See the original documentation [here](https://aquafina-water-bottle.github.io/jp-mining-note/).

## Demos

<details>
<summary><i>GUI (click here)</i></summary>
<video src="https://user-images.githubusercontent.com/17107540/187550103-7e50c317-9074-4c7c-a499-fa4ddc89e419.mp4"></video>
</details>

<details>
<summary><i>Fields (click here)</i></summary>
<video src="https://user-images.githubusercontent.com/17107540/192704142-d8587e82-3c90-4754-a23d-7b7ffff9a164.mp4"></video>
</details>

<details>
<summary><i>Card Creation (click here)</i></summary>
<video src="https://user-images.githubusercontent.com/17107540/192704164-dd075092-58da-4964-9ddf-d89627f60d3c.mp4"></video>
</details>


# License

MIT, the same license as the original note.
