"""Build from a clean checkout. Run from tools/ with anki installed."""
import hashlib
import json
from pathlib import Path
import re
import subprocess
import sys
import tempfile
import zipfile

from anki.collection import Collection, ExportAnkiPackageOptions
from install import omit_missing_note_fields
from note_files import NOTE_DATA

ROOT = Path(__file__).resolve().parents[1]
ADDON = ROOT / "addons/jpmn_audio_restart"
FIELDS = [
    "Key",
    "Word",
    "WordReading",
    "PAOverride",
    "PAPositions",
    "PADoNotTest",
    "isVerb",
    "PartOfSpeech",
    "WordAudio",
    "SentenceAudio",
    "AIExplanation",
    "QuickDescription",
    "PrimaryDefinition",
    "sankoku8-gpt-5.6-luna",
    "JPDefinition",
    "Sentence",
    "SentenceReading",
    "Picture",
    "SecondaryDefinition",
    "FrequentMixups",
    "IsTargetedSentenceCard",
    "PAOverrideText",
    "WordReadingHiragana",
    "AdditionalNotes",
    "ExtraDefinitions",
    "Comment",
    "JLPT Level",
    "Source",
    "Sibling",
    "Hint",
    "PAShowInfo",
    "Map",
    "IsSentenceCard",
    "SeparateSentenceAudioCard",
    "SeparateWritingCard",
    "PASeparateWordCard",
    "PASeparateSentenceCard",
    "IsHoverCard",
    "IsClickCard",
    "HintNotHidden",
    "PATestOnlyWord",
    "PrimaryDefinitionPicture",
    "AltDisplay",
    "AltDisplayPASentenceCard",
    "PASilence",
    "UtilityDictionaries",
    "AJTWordPitch",
]


def digest(data):
    return hashlib.sha256(data).hexdigest()


def check_version(version):
    if version.partition("-dev.")[0] != (ROOT / "version.txt").read_text(encoding="utf8").strip():
        raise ValueError("Tag must match version.txt")


def addon(path, version):
    check_version(version)
    manifest = json.loads((ADDON / "manifest.json").read_text(encoding="utf8"))
    source = (ADDON / "__init__.py").read_text(encoding="utf8")
    base = (ROOT / "version.txt").read_text(encoding="utf8").strip()
    assert manifest["version"] == base and source.count(f'VERSION = "{base}"') == 1
    source = source.replace(f'VERSION = "{base}"', f'VERSION = "{version}"')
    with zipfile.ZipFile(path, "w", zipfile.ZIP_DEFLATED) as z:
        for name, data in [
            ("__init__.py", source),
            ("manifest.json", json.dumps(dict(manifest, version=version), indent=2) + "\n"),
            ("config.json", (ADDON / "config.json").read_text(encoding="utf8")),
        ]:
            info = zipfile.ZipInfo(name)
            z.writestr(info, data, compress_type=zipfile.ZIP_DEFLATED)


def compile_bundle(version, build_dir):
    config = build_dir / "release_config.py"
    config.write_text((ROOT / "config/example_config.py").read_text(encoding="utf8")
                      + '\nCONFIG["compile-options"]["hardcoded-runtime-options"] = False\n',
                      encoding="utf8")
    subprocess.run([sys.executable, "make.py", "--dev-output-version", version,
                    "--config-file", str(config), "--build-folder", str(build_dir)],
                   cwd=ROOT / "tools", check=True)
    folder = build_dir / NOTE_DATA["id"]
    cards = {}
    for key, card in NOTE_DATA["templates"].items():
        if key == "cloze_deletion":
            continue
        cards[card["name"]] = {}
        for side, filename in [("qfmt", "front.html"), ("afmt", "back.html")]:
            html = (folder / key / filename).read_text(encoding="utf8")
            html, missing = omit_missing_note_fields(html, set(FIELDS))
            if missing - {"PAGraphs"}:
                raise ValueError(missing)
            cards[card["name"]][side] = html
    assert len(set(FIELDS)) == len(FIELDS) == 47
    assert "JP Mining Note: Version " + version in cards["Mining Card"]["qfmt"]
    media = {}
    for group, names in NOTE_DATA["media-install"].items():
        for name in names:
            media[name] = ((ROOT if group == "static" else build_dir) / "media" / name).read_bytes()
    css = (folder / "style.css").read_text(encoding="utf8").rstrip()
    # Anki imports unreferenced template assets only with an underscore prefix.
    for name in list(media):
        if name.endswith(".otf"):
            media["_" + name] = media.pop(name)
            css = css.replace(name, "_" + name)
    stamp = dict(version=version, schema=1, media={k: digest(v) for k, v in media.items()},
                 css=digest(css.encode()), cards=digest(json.dumps(cards, sort_keys=True).encode()))
    css += "\n/* JPMN " + json.dumps(stamp, sort_keys=True) + " */\n/* User overrides */"
    return dict(**stamp, fields=FIELDS, templates=cards, style=css), media


def package(path, bundle, media):
    # Export only a synthetic starter card from a disposable collection.
    with tempfile.TemporaryDirectory() as tmp:
        col = Collection(str(Path(tmp) / "collection.anki2"))
        try:
            model = col.models.new("JP Mining Note")
            for field in FIELDS:
                col.models.add_field(model, col.models.new_field(field))
            for name, sides in bundle["templates"].items():
                template = col.models.new_template(name)
                template.update(sides)
                col.models.add_template(model, template)
            model["css"] = bundle["style"]
            col.models.add_dict(model)
            note = col.new_note(col.models.by_name("JP Mining Note"))
            note["Key"], note["Word"], note["WordReading"] = "jpmn-example", "日本", "日本[にほん]"
            note["Sentence"], note["PrimaryDefinition"] = "日本です。", "Japan"
            col.add_note(note, col.decks.id("JP Mining Note"))
            raw = Path(tmp) / "starter.apkg"
            col.export_anki_package(out_path=str(raw), options=ExportAnkiPackageOptions(legacy=True), limit=None)
            with zipfile.ZipFile(raw) as src, zipfile.ZipFile(path, "w", zipfile.ZIP_DEFLATED) as out:
                for item in src.namelist():
                    if item != "media":
                        out.writestr(item, src.read(item))
                out.writestr("media", json.dumps(dict(enumerate(media))))
                for index, data in enumerate(media.values()):
                    out.writestr(str(index), data)
        finally:
            col.close()


def build(tag, out):
    if not re.fullmatch(r"v(?:0|[1-9]\d*)(?:\.(?:0|[1-9]\d*)){2}(?:-dev\.[1-9]\d*)?", tag):
        raise ValueError("Expected vX.Y.Z or vX.Y.Z-dev.N")
    version = tag[1:]
    check_version(version)
    out.mkdir(parents=True, exist_ok=True)
    with tempfile.TemporaryDirectory() as tmp:
        bundle, media = compile_bundle(version, Path(tmp))
    package(out / f"jp-mining-note-{tag}.apkg", bundle, media)
    companion = out / "jpmn_audio_restart.ankiaddon"
    addon(companion, version)
    archive = out / "jpmn-templates.zip"
    with zipfile.ZipFile(archive, "w", zipfile.ZIP_DEFLATED) as z:
        z.writestr("model.json", json.dumps(bundle))
        for name, data in media.items():
            z.writestr(name, data)
    for file in [archive, companion]:
        file.with_suffix(file.suffix + ".sha256").write_text(f"{digest(file.read_bytes())}  {file.name}\n")


if __name__ == "__main__":
    build(sys.argv[1], Path(sys.argv[2]).resolve())
