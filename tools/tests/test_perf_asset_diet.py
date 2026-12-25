"""Tests for PR 1 (feat/perf-asset-diet): asset diet, CSS hygiene, icon sync, and img-utils."""

import base64
import json
import re
import struct
import subprocess
import sys
from pathlib import Path

import pytest

from tools import install, utils

ROOT = Path(__file__).resolve().parents[2]
TOOLS_DIR = ROOT / "tools"


def _read_image_dimensions(path: Path) -> tuple[int, int]:
    data = path.read_bytes()
    if data.startswith(b"\x89PNG\r\n\x1a\n"):
        width, height = struct.unpack(">II", data[16:24])
        return width, height
    if data[:4] == b"RIFF" and data[8:12] == b"WEBP":
        chunk_type = data[12:16]
        if chunk_type == b"VP8X":
            width = 1 + int.from_bytes(data[24:27], "little")
            height = 1 + int.from_bytes(data[27:30], "little")
            return width, height
        if chunk_type == b"VP8L":
            bits = int.from_bytes(data[21:25], "little")
            return (bits & 0x3FFF) + 1, ((bits >> 14) & 0x3FFF) + 1
        if chunk_type == b"VP8 ":
            width = struct.unpack("<H", data[26:28])[0] & 0x3FFF
            height = struct.unpack("<H", data[28:30])[0] & 0x3FFF
            return width, height
    raise AssertionError(f"Unsupported image format for {path}")


def _build_with_example_config(build_dir: Path) -> Path:
    completed = subprocess.run(
        [
            sys.executable,
            "make.py",
            "-c",
            str(ROOT / "config" / "example_config.py"),
            "-f",
            str(build_dir),
        ],
        cwd=str(TOOLS_DIR),
        capture_output=True,
        text=True,
        encoding="utf-8",
    )
    assert completed.returncode == 0, completed.stdout + "\n" + completed.stderr
    return build_dir


def test_build_asset_diet_and_compressed_no_bom_css(tmp_path):
    build_dir = _build_with_example_config(tmp_path / "build")
    note_dir = build_dir / "jp-mining-note"

    css_path = note_dir / "style.css"
    raw_css = css_path.read_bytes()
    assert not raw_css.startswith(b"\xef\xbb\xbf"), "style.css must not start with UTF-8 BOM"
    assert not raw_css.startswith(b"@charset"), "style.css must not emit @charset"
    assert not (note_dir / "style.css.map").exists(), "style.css.map must not be generated"

    css_text = raw_css.decode("utf-8")
    assert "\n" not in css_text.strip(), "style.css should be compressed"
    assert "opacity:100" not in css_text, "keyframes opacity must use 1, not 100"
    for required_selector in (
        ".glossary-primary-definition-right:not(:empty)",
        ".glossary-primary-definition-right--float",
        ".glossary-primary-definition-right-img",
    ):
        assert required_selector in css_text

    front_html = (note_dir / "main" / "front.html").read_text(encoding="utf-8")
    assert "JPMNImgUtils" not in front_html
    assert "Persistence" not in front_html

    back_html = (note_dir / "main" / "back.html").read_text(encoding="utf-8")
    for forbidden in (
        "_jpmn-options.js",
        "_field.css",
        "_editor.css",
        "check-duplicate-key",
        "_icon_jpdb_",
        "_icon_jisho_",
        "_icon_image_",
        "nsfw-blur",
        "primary_definition_picture_bottom",
        "Persistence",
    ):
        assert forbidden not in back_html, f"Unexpected {forbidden!r} in main/back.html"

    assert 'id="primary_definition_picture"' in back_html
    assert 'id="dh_img_container"' in back_html


def test_note_updater_read_css_strips_utf8_bom(tmp_path):
    css_path = tmp_path / "jp-mining-note" / "style.css"
    css_path.parent.mkdir(parents=True)
    css_path.write_bytes(b"\xef\xbb\xbf.card{color:red;}")

    updater = install.NoteUpdater(str(tmp_path), utils.Config({"id": "jp-mining-note"}))
    assert updater.read_css() == ".card{color:red;}"


def test_lookup_icons_are_48x48():
    for name in ("_nadeshiko.webp", "_jpdb.png", "_jiten.png"):
        assert _read_image_dimensions(ROOT / "media" / name) == (48, 48), name


def test_static_media_allowlist_and_selective_binary_safe_updates(tmp_path, monkeypatch):
    assert install.STATIC_MEDIA_UPDATE_ALLOWLIST == frozenset(
        {"_nadeshiko.webp", "_jpdb.png", "_jiten.png"}
    )

    static_dir = tmp_path / "static"
    backup_dir = tmp_path / "backup"
    static_dir.mkdir()

    font_bytes = b"\x00\x01font-data"
    icon_bytes = b"\x89PNG\r\n\x1a\nnew-icon\xff\xfe"
    old_icon_bytes = b"\x89PNG\r\n\x1a\nold-icon\x80\xff\xfe"

    (static_dir / "NotoSansJP-Regular.otf").write_bytes(font_bytes)
    (static_dir / "_jpdb.png").write_bytes(icon_bytes)
    (static_dir / "_jiten.png").write_bytes(icon_bytes)
    (static_dir / "_nadeshiko.webp").write_bytes(b"RIFF\x00\x00\x00\x00WEBP\xff")

    calls: list[tuple[str, dict]] = []
    remote: dict[str, bytes] = {
        "NotoSansJP-Regular.otf": b"\x00\x01older-font",
        "_jpdb.png": icon_bytes,  # unchanged
        "_jiten.png": old_icon_bytes,  # changed, non-UTF-8 binary
        # _nadeshiko.webp intentionally missing
    }

    def fake_invoke(action, **params):
        calls.append((action, params))
        if action == "getMediaFilesNames":
            name = params["pattern"]
            return [name] if name in remote else []
        if action == "retrieveMediaFile":
            name = params["filename"]
            if name not in remote:
                return False
            return base64.b64encode(remote[name]).decode("ascii")
        if action == "storeMediaFile":
            remote[params["filename"]] = base64.b64decode(params["data"])
            return params["filename"]
        raise AssertionError(f"Unexpected AnkiConnect action: {action}")

    monkeypatch.setattr(install, "invoke", fake_invoke)

    installer = install.MediaInstaller(str(tmp_path / "build_media"), str(static_dir), str(backup_dir))

    # Non-allowlisted existing font must never be retrieved or re-uploaded
    installer.install("NotoSansJP-Regular.otf", static=True, backup=True)
    assert [c[0] for c in calls] == ["getMediaFilesNames"]
    calls.clear()

    # Matching allowlisted icon must skip backup and upload
    installer.install("_jpdb.png", static=True, backup=True)
    assert [c[0] for c in calls] == ["getMediaFilesNames", "retrieveMediaFile"]
    assert not (backup_dir / "_jpdb.png").exists()
    calls.clear()

    # Changed allowlisted icon must back up raw non-UTF-8 bytes and upload
    installer.install("_jiten.png", static=True, backup=True)
    assert [c[0] for c in calls] == [
        "getMediaFilesNames",
        "retrieveMediaFile",
        "storeMediaFile",
    ]
    assert (backup_dir / "_jiten.png").read_bytes() == old_icon_bytes
    assert remote["_jiten.png"] == icon_bytes
    calls.clear()

    # Missing allowlisted icon must upload without retrieveMediaFile or backup
    installer.install("_nadeshiko.webp", static=True, backup=True)
    assert [c[0] for c in calls] == ["getMediaFilesNames", "storeMediaFile"]
    assert not (backup_dir / "_nadeshiko.webp").exists()
    calls.clear()

    # Standalone backup() must write raw non-UTF-8 bytes cleanly
    remote["_jiten.png"] = b"\xff\xfe\xfd\x80binary"
    installer.backup("_jiten.png")
    assert (backup_dir / "_jiten.png").read_bytes() == b"\xff\xfe\xfd\x80binary"


def test_img_utils_zero_reflow_primary_zoom_and_modal_reopen(tmp_path):
    build_dir = _build_with_example_config(tmp_path / "build")
    back_html = (build_dir / "jp-mining-note" / "main" / "back.html").read_text(
        encoding="utf-8"
    )
    match = re.search(
        r"(const JPMNImgUtils = \(\(\) => \{.*?\}\)\(\);)",
        back_html,
        flags=re.DOTALL,
    )
    assert match, "Expected JPMNImgUtils in built main/back.html"
    img_utils_src = match.group(1)

    harness = """
const mode = process.argv[1];
let offsetHeightReads = 0;
let timers = [];
let nextTimerId = 1;

function makeClassList(initial = []) {
  const s = new Set(initial);
  return {
    add: (...xs) => xs.forEach((x) => s.add(x)),
    remove: (...xs) => xs.forEach((x) => s.delete(x)),
    contains: (x) => s.has(x),
  };
}

function makeImg(src) {
  return {
    src,
    style: {},
    classList: makeClassList(),
    onclick: null,
  };
}

const modal = { style: { display: "none" }, className: "modal", classList: makeClassList(["modal"]), onclick: null };
const modalImg = { src: "", className: "modal-img", classList: makeClassList(["modal-img"]) };
const dhLeft = { get offsetHeight() { offsetHeightReads++; return 120; } };
const dhRight = { style: {}, classList: makeClassList() };
const dhLeftAudioBtns = { classList: makeClassList() };

const primaryImg = makeImg("primary.png");
const mainImg = makeImg("main.png");
const dhImgContainer = {
  innerHTML: mode === "main" ? '<img src="main.png">' : "",
  classList: makeClassList(),
  getElementsByTagName: (tag) => (tag === "img" && mode === "main" ? [mainImg] : []),
  appendChild: () => {},
};
const primaryDefPic = {
  getElementsByTagName: (tag) => (tag === "img" && mode === "primary" ? [primaryImg] : []),
};

const els = {
  modal,
  bigimg: modalImg,
  dh_left: dhLeft,
  dh_left_audio_buttons: dhLeftAudioBtns,
  dh_right: dhRight,
  dh_img_container: dhImgContainer,
  primary_definition_picture: primaryDefPic,
};

global.document = {
  getElementById: (id) => (id in els ? els[id] : null),
  createElement: () => makeImg(""),
};
global.JPMNLogger = class { warn() {} debug() {} };
global.jpmnViewportWidth = () => 1280;
global.TAGS_LIST = [];
global.parseSetting = (v) => v;
global.setTimeout = (fn, ms) => {
  const id = nextTimerId++;
  timers.push({ id, fn, ms, cleared: false });
  return id;
};
global.clearTimeout = (id) => {
  const t = timers.find((x) => x.id === id);
  if (t) t.cleared = true;
};
""" + img_utils_src + """
const utils = new JPMNImgUtils();
utils.run();

if (mode === "empty" || mode === "primary") {
  if (offsetHeightReads !== 0) {
    throw new Error("Expected 0 offsetHeight reads, got " + offsetHeightReads);
  }
}
if (mode === "primary") {
  primaryImg.onclick();
  if (modal.style.display !== "block" || modalImg.src !== "primary.png") {
    throw new Error("Primary definition picture zoom failed");
  }
  modal.onclick();
  primaryImg.onclick();
  timers.forEach((t) => { if (!t.cleared) t.fn(); });
  if (modal.style.display !== "block") {
    throw new Error("Reopening modal within 200ms was closed by stale timer");
  }
}
if (mode === "main") {
  if (offsetHeightReads !== 1) {
    throw new Error("Expected 1 offsetHeight read for main image, got " + offsetHeightReads);
  }
  mainImg.onclick();
  if (modal.style.display !== "block" || modalImg.src !== "main.png") {
    throw new Error("Main image zoom failed");
  }
}
process.stdout.write(JSON.stringify({ ok: true, offsetHeightReads }));
"""

    for mode in ("empty", "primary", "main"):
        completed = subprocess.run(
            ["node", "-e", harness, mode],
            check=True,
            capture_output=True,
            text=True,
            encoding="utf-8",
        )
        assert json.loads(completed.stdout)["ok"] is True
