"""Exercise the actual Anki backend without opening a user profile."""
from pathlib import Path
import json
import os
import sys
from concurrent.futures import Future
from types import SimpleNamespace
from urllib.error import HTTPError
import zipfile
import pytest
from .test_audio_restart import addon as a


def test_channels(monkeypatch):
    def release(tag):
        return dict(tag_name=tag, draft=False, prerelease="-dev." in tag)

    stable = release("v0.12.0")
    releases = [release("v0.12.0-dev.9"), stable, release("v0.13.0-dev.2"),
                release("v0.13.0-dev.10"), release("v0.11.0.4")]
    monkeypatch.setattr(a, "fetch", lambda url: json.dumps(stable if url.endswith("/latest") else releases))
    assert a.latest("stable") == "0.12.0"
    assert a.latest("dev") == "0.13.0-dev.10"
    releases.append(release("v0.13.0"))
    assert a.latest("dev") == "0.13.0"


def test_corrupt_download(monkeypatch):
    monkeypatch.setattr(a, "fetch", lambda url: b"invalid")
    with pytest.raises(ValueError, match="Checksum"):
        a.download("0.12.0", "jpmn-templates.zip")


def test_locked_code(tmp_path, monkeypatch):
    monkeypatch.setattr(a, "VERSION", "0.11.0")
    monkeypatch.setattr(a, "HERE", tmp_path)
    (tmp_path / "user_files").mkdir()
    code = tmp_path / "__init__.py"
    code.write_bytes(b"old")
    meta = tmp_path / "meta.json"
    meta.write_bytes(b'{"config":{"update_channel":"dev"}}')
    files = {"manifest.json": b'{"package":"jpmn_audio_restart","version":"1.0.0"}',
             "config.json": b"{}", "__init__.py": b'VERSION = "1.0.0"'}
    replace = a.os.replace

    def locked(src, dst):
        if dst == code:
            raise PermissionError
        replace(src, dst)

    with monkeypatch.context() as patch:
        patch.setattr(a.os, "replace", locked)
        with pytest.raises(PermissionError):
            a.install_code(files, "1.0.0")
    assert code.read_bytes() == b"old"
    a.install_code(files, "1.0.0")
    assert code.read_bytes() == files["__init__.py"]
    monkeypatch.setattr(a, "latest", lambda channel: "1.0.0")
    assert a.retrieve("stable", None) == ("1.0.0", None, None)
    assert (tmp_path / "user_files/previous.py.bak").read_bytes() == b"old"
    assert json.loads(meta.read_bytes())["config"]["update_channel"] == "dev"


def test_real_collection(tmp_path, monkeypatch):
    pytest.importorskip("anki")
    from anki.collection import Collection, ImportAnkiPackageRequest
    import release

    with pytest.raises(ValueError, match="version.txt"):
        release.build("v9.9.9", tmp_path)
    assert a.FIELDS == release.FIELDS
    first, second = tmp_path / "dev", tmp_path / "stable"
    release.build("v0.12.0-dev.1", first)
    release.build("v0.12.0", second)
    with zipfile.ZipFile(second / "jpmn-templates.zip") as z:
        files = {n: z.read(n) for n in z.namelist()}
    for folder, version in [(first, "0.12.0-dev.1"), (second, "0.12.0")]:
        with zipfile.ZipFile(folder / "jpmn_audio_restart.ankiaddon") as z:
            assert json.loads(z.read("manifest.json"))["version"] == version
    col = Collection(str(tmp_path / "collection.anki2"))
    try:
        col.import_anki_package(ImportAnkiPackageRequest(package_path=str(next(first.glob("*.apkg")))))
        def model():
            return col.models.by_name("JP Mining Note")
        assert len(model()["flds"]) == 47
        field_names = [f["name"] for f in model()["flds"]]
        for expected in ("AIExplanation", "QuickDescription", "sankoku8-gpt-5.6-luna",
                         "JPDefinition", "FrequentMixups", "Comment", "JLPT Level",
                         "Source", "Sibling", "Map"):
            assert expected in field_names
        back_html = model()["tmpls"][0]["afmt"]
        for rendered in ("AIExplanation", "QuickDescription", "FrequentMixups"):
            assert rendered in back_html
        assert col.note_count() == col.card_count() == 1
        assert "日本" in col.get_card(col.find_cards("")[0]).question()
        note = col.get_note(col.find_notes("")[0])
        assert note["WordReading"] == "日本[にほん]"
        # Add personal fields at start, middle, and end plus reorder two mandatory fields.
        m = model()
        for personal in ("PersonalHead", "Flag", "Occ-One-Piece", "am-unknown-morphs"):
            col.models.add_field(m, col.models.new_field(personal))
        by_name = {f["name"]: f for f in m["flds"]}
        m["flds"].remove(by_name["PersonalHead"])
        m["flds"].insert(0, by_name["PersonalHead"])
        m["flds"].remove(by_name["Flag"])
        m["flds"].insert(12, by_name["Flag"])
        idx_a = next(i for i, f in enumerate(m["flds"]) if f["name"] == "Comment")
        idx_b = next(i for i, f in enumerate(m["flds"]) if f["name"] == "Source")
        m["flds"][idx_a], m["flds"][idx_b] = m["flds"][idx_b], m["flds"][idx_a]
        col.models.update_dict(m)
        note = col.get_note(col.find_notes("")[0])
        note["PersonalHead"] = "頭"
        note["Flag"] = "keep-flag"
        note["Occ-One-Piece"] = "42"
        note["am-unknown-morphs"] = "未知"
        note["JLPT Level"] = "N5"
        col.update_note(note)
        expected_flds = [f["name"] for f in model()["flds"]]
        assert len(expected_flds) == 51
        media = Path(col.media.dir())
        assert all((media / name).exists() for name in a.MEDIA)
        opts = media / "_jpmn-options.js"
        opts.write_bytes(b"custom")
        original = model()
        original["css"] += "\n.card {color: red}"
        col.models.update_dict(original)
        def snapshot():
            return (col.db.scalar("select scm from col"), col.db.all("select * from notes"),
                    col.db.all("select * from cards"), model()["flds"])
        before = snapshot()
        backups = tmp_path / "backups"
        def apply():
            return a.apply_model(col, files, "0.12.0", backups)
        bad = dict(json.loads(files["model.json"]), schema=2)
        with pytest.raises(a.UnsafeUpdate):
            a.apply_model(col, dict(files, **{"model.json": json.dumps(bad)}), "0.12.0", backups)
        assert not backups.exists()
        icon = media / "_jiten.png"
        icon.write_bytes(b"local")
        with pytest.raises(a.UnsafeUpdate, match="media conflict"):
            apply()
        assert icon.read_bytes() == b"local"
        assert '_jpmn-options.js' in model()["tmpls"][0]["qfmt"]
        icon.unlink()
        with monkeypatch.context() as patch:
            def fail(_):
                raise RuntimeError("backend unavailable")
            patch.setattr(col.models, "update_dict", fail)
            with pytest.raises(RuntimeError):
                apply()
        assert not icon.exists()
        assert apply()
        assert not apply()
        assert icon.read_bytes() == files[icon.name]
        assert next(backups.glob("*/model.json")).exists()
        assert snapshot() == before
        assert [f["name"] for f in model()["flds"]] == expected_flds
        after_note = col.get_note(col.find_notes("")[0])
        assert after_note["PersonalHead"] == "頭"
        assert after_note["Flag"] == "keep-flag"
        assert after_note["Occ-One-Piece"] == "42"
        assert after_note["am-unknown-morphs"] == "未知"
        assert after_note["JLPT Level"] == "N5"
        assert opts.read_bytes() == b"custom"
        assert model()["css"].endswith(".card {color: red}")
        assert a.stamp(model()["css"])[0]["version"] == "0.12.0"

        # Missing a mandatory field must block updates with a clear warning and no backup.
        broken = model()
        col.models.remove_field(broken, next(f for f in broken["flds"] if f["name"] == "JLPT Level"))
        col.models.update_dict(broken)
        missing_backups = tmp_path / "missing_backups"
        with pytest.raises(a.UnsafeUpdate, match="Missing mandatory fields.*JLPT Level"):
            a.apply_model(col, files, "0.12.0", missing_backups)
        assert not missing_backups.exists()
    finally:
        col.close()

def test_no_stable_release(monkeypatch):
    def missing(url):
        raise HTTPError(url, 404, "Not Found", {}, None)
    monkeypatch.setattr(a, "fetch", missing)
    assert a.latest("stable") is None


@pytest.fixture
def host(monkeypatch, tmp_path):
    state = SimpleNamespace(settings={}, info=[], warnings=[], calls=[], model=None, hooks=[])
    def run(job, done):
        result = Future()
        try:
            result.set_result(job())
        except Exception as error:
            result.set_exception(error)
        done(result)
    mw = SimpleNamespace(
        col=SimpleNamespace(path="test", models=SimpleNamespace(by_name=lambda _: state.model)),
        addonManager=SimpleNamespace(getConfig=lambda _: state.settings),
        taskman=SimpleNamespace(run_in_background=run),
        reset=lambda: None,
    )
    monkeypatch.setitem(sys.modules, "aqt", SimpleNamespace(
        mw=mw, gui_hooks=SimpleNamespace(profile_did_open=state.hooks)))
    monkeypatch.setitem(sys.modules, "aqt.utils", SimpleNamespace(
        showInfo=state.info.append, showWarning=state.warnings.append))
    monkeypatch.setattr(a, "HERE", tmp_path)
    monkeypatch.setattr(a, "latest", lambda channel: state.calls.append(channel) or a.VERSION)
    monkeypatch.setattr(a, "download", lambda *args: pytest.fail("unexpected download"))
    return state


def test_startup_and_manual(host, monkeypatch):
    host.settings.update(auto_update=False, update_channel="dev")
    host.model = {"css": "unmanaged"}
    with pytest.raises(AttributeError):
        a.start_updater()  # no Tools menu on this host
    host.hooks[0]()
    assert not host.calls
    host.settings["auto_update"] = True
    host.hooks[0]()
    host.hooks[0]()
    assert host.calls == ["dev"]
    assert not host.info and not host.warnings
    a.check(manual=True)
    assert "Unmanaged" in host.info[-1]
    monkeypatch.setattr(a, "latest", lambda channel: None)
    a.check(manual=True)
    assert "No dev release" in host.info[-1]


def managed():
    cards = {"Mining Card": {"qfmt": "front", "afmt": "back"}}
    stamp = dict(schema=1, version="0.11.0", cards=a.card_hash(cards), css=a.digest(b"base"))
    return dict(type=0, flds=[dict(name=f) for f in a.FIELDS],
                tmpls=[dict(name=k, **v) for k, v in cards.items()],
                css="base\n/* JPMN " + json.dumps(stamp) + " */\n/* User overrides */")


@pytest.mark.parametrize("edit", ["css", "card", "missing_field", "duplicate_field"])
def test_local_changes_skip_bundle(host, edit):
    host.model = managed()
    if edit == "css":
        host.model["css"] = "edited" + host.model["css"]
    elif edit == "card":
        host.model["tmpls"][0]["qfmt"] = "edited"
    elif edit == "missing_field":
        host.model["flds"] = [f for f in host.model["flds"] if f["name"] != "JLPT Level"]
    else:
        host.model["flds"].append(dict(name="key"))
    a.check()
    assert not host.info and not host.warnings
    a.check(manual=True)
    assert len(host.info) == 1 and any(
        word in host.info[0] for word in ("CSS", "card edits", "field layout", "Missing mandatory fields")
    )


def test_extra_personal_fields_allow_bundle(host):
    host.model = managed()
    host.model["flds"].insert(0, dict(name="PersonalHead"))
    host.model["flds"].insert(10, dict(name="Flag"))
    host.model["flds"].append(dict(name="Occ-One-Piece"))
    info, _ = a.inspect_model(host.model)
    assert info["version"] == "0.11.0"


def test_restart_then_bundle(host, monkeypatch):
    host.model = managed()
    downloads = []
    monkeypatch.setattr(a, "latest", lambda channel: "1.0.0")
    monkeypatch.setattr(a, "download", lambda v, name: downloads.append(name) or {"data": True})
    monkeypatch.setattr(a, "install_code", lambda files, v: monkeypatch.setattr(a, "VERSION", v))
    def reject(*args):
        raise a.UnsafeUpdate("requires migration")
    monkeypatch.setattr(a, "apply_model", reject)
    a.check()
    a.check()
    assert downloads == ["jpmn_audio_restart.ankiaddon"]
    assert "Restart" in host.info[-1]
    monkeypatch.setattr(a, "LOADED", "1.0.0")
    a.check()
    assert downloads[-1] == "jpmn-templates.zip"
    for marker in (a.HERE / "user_files").iterdir():
        if not marker.name.endswith(".warning"):
            os.utime(marker, (1, 1))
    a.check()
    assert downloads.count("jpmn-templates.zip") == 2
    assert host.warnings == ["requires migration"]
