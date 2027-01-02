# Install addons/jpmn_audio_restart.ankiaddon with Tools › Add-ons ›
# Install from file…, then restart. Desktop Anki and Kioku both load it.
# AnkiMobile does not, and the note keeps its normal play buttons there
# because the card templates never require this folder.
#
# A manual press always stops the current clip and starts the one that was
# pressed, from the beginning. The R key, F5, and Kioku's Replay audio
# control use Anki's replay command, and that restarts the side the same way.
# Card-flip autoplay, grading a card, moving to another card (including empty
# audio sides), and leaving the reviewer also unconditionally stop the current
# clip and clear any queued audio regardless of Anki's "Interrupt current audio
# when answering" setting.

from __future__ import annotations

import hashlib
import io
import logging
import json
import os
from pathlib import Path
import re
import tempfile
import time
import zipfile

VERSION = "0.12.0"
LOADED = VERSION
HERE = Path(__file__).resolve().parent
REPO = "tash-agentic/jp-mining-note"
API = f"https://api.github.com/repos/{REPO}/releases"
PACKAGE = "jpmn_audio_restart"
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
MEDIA = {"_editor.css", "_field.css", "_jpmn-options.js", "_silence.wav",
         "_jpdb.png", "_jiten.png", "_nadeshiko.webp", "_NotoSansJP-Regular.otf",
         "_NotoSansJP-Bold.otf", "_NotoSerifJP-Regular.otf", "_NotoSerifJP-Bold.otf"}
LIMIT = 48 * 1024 * 1024
_busy = False


class UnsafeUpdate(Exception):
    pass


def version_key(value):
    match = re.fullmatch(r"(0|[1-9]\d*)\.(0|[1-9]\d*)\.(0|[1-9]\d*)(?:-dev\.([1-9]\d*))?", value)
    if not match:
        raise ValueError("Invalid release version")
    major, minor, patch, dev = match.groups()
    return int(major), int(minor), int(patch), dev is None, int(dev or 0)


def fetch(url):
    from urllib.request import Request, urlopen
    with urlopen(Request(url, headers={"User-Agent": "JP-Mining-Note"}), timeout=15) as response:
        body = response.read(LIMIT + 1)
        if len(body) > LIMIT:
            raise ValueError("Oversize download")
        return body


def latest(channel):
    if channel == "stable":
        from urllib.error import HTTPError
        try:
            releases = [json.loads(fetch(API + "/latest"))]
        except HTTPError as error:
            if error.code == 404:
                return None
            raise
    else:
        releases = []
        for page in range(1, 11):
            batch = json.loads(fetch(API + f"?per_page=100&page={page}"))
            releases.extend(batch)
            if len(batch) < 100:
                break
    candidates = []
    for release in releases:
        tag = release["tag_name"]
        if release["draft"] or not tag.startswith("v"):
            continue
        try:
            key = version_key(tag[1:])
        except ValueError:
            continue
        if release["prerelease"] != (not key[3]) or (channel != "dev" and not key[3]):
            continue
        candidates.append(tag[1:])
    return max(candidates, key=version_key, default=None)


def digest(data):
    return hashlib.sha256(data).hexdigest()


def download(version, name):
    url = f"https://github.com/{REPO}/releases/download/v{version}/{name}"
    expected = fetch(url + ".sha256").decode("ascii").split()
    data = fetch(url)
    if expected != [digest(data), name]:
        raise ValueError("Checksum mismatch")
    with zipfile.ZipFile(io.BytesIO(data)) as z:
        if (len(z.namelist()) != len(set(z.namelist()))
                or sum(i.file_size for i in z.infolist()) > LIMIT):
            raise ValueError("Invalid archive")
        return {name: z.read(name) for name in z.namelist()}


def atomic(path, data):
    with tempfile.NamedTemporaryFile(dir=path.parent, delete=False) as f:
        tmp = Path(f.name)
        try:
            f.write(data)
            f.flush()
            os.fsync(f.fileno())
        except Exception:
            f.close()
            tmp.unlink(missing_ok=True)
            raise
    try:
        os.replace(tmp, path)
    finally:
        tmp.unlink(missing_ok=True)


def install_code(files, version):
    if set(files) != {"__init__.py", "manifest.json", "config.json"}:
        raise ValueError("Unexpected add-on layout")
    manifest = json.loads(files["manifest.json"])
    code = files["__init__.py"]
    if (manifest["version"] != version or manifest["package"] != PACKAGE
            or f'VERSION = "{version}"'.encode() not in code.splitlines()):
        raise ValueError("Wrong add-on")
    compile(code, "__init__.py", "exec")
    # Anki consumes the manifest on install. Only replace executable code.
    # No directory rename, no changes to meta.json or local config.
    target = HERE / "__init__.py"
    atomic(HERE / "user_files" / "previous.py.bak", target.read_bytes())
    atomic(target, code)
    global VERSION
    VERSION = version


def stamp(css):
    base, marker, rest = css.partition("\n/* JPMN ")
    raw, end, overrides = rest.partition(" */\n/* User overrides */")
    if not marker or not end:
        raise UnsafeUpdate("Unmanaged or edited styling. Automatic replacement is disabled.")
    info = json.loads(raw)
    if info["schema"] != 1 or digest(base.encode()) != info["css"]:
        raise UnsafeUpdate("Schema or managed CSS changed. Review before updating.")
    return info, overrides


def card_hash(cards):
    return digest(json.dumps(cards, sort_keys=True).encode())


def inspect_model(model):
    info, overrides = stamp(model["css"])
    names = [f["name"] for f in model["flds"]]
    if (model["type"] != 0 or not all(isinstance(n, str) for n in names)
            or len({n.casefold() for n in names}) != len(names)):
        raise UnsafeUpdate("Local field layout differs. Manual migration may require a full sync.")
    missing = [f for f in FIELDS if f not in names]
    if missing:
        shown = ", ".join(missing[:5]) + ("..." if len(missing) > 5 else "")
        raise UnsafeUpdate(
            f"Missing mandatory fields ({shown}). Update stopped. Manual migration may require a full sync."
        )
    current = {t["name"]: {s: t[s] for s in ("qfmt", "afmt")} for t in model["tmpls"]}
    if len(current) != len(model["tmpls"]) or card_hash(current) != info["cards"]:
        raise UnsafeUpdate("Local card edits detected. No templates replaced.")
    version_key(info["version"])
    return info, overrides


def apply_model(col, files, version, backups):
    model = col.models.by_name("JP Mining Note")
    if not model:
        return False
    bundle = json.loads(files["model.json"])
    warning = "Field or card layout changed. Update stopped. A manual migration may require a full sync."
    if (bundle.get("schema") != 1 or bundle.get("requires_full_sync", False)
            or bundle.get("fields") != FIELDS):
        raise UnsafeUpdate(warning)
    old, overrides = inspect_model(model)
    if version_key(old["version"]) >= version_key(version):
        return False
    incoming, _ = stamp(bundle["style"])
    cards = bundle["templates"]
    if list(cards) != [t["name"] for t in model["tmpls"]]:
        raise UnsafeUpdate(warning)
    if (incoming["version"] != version or bundle["version"] != version
            or incoming["cards"] != card_hash(cards) or set(incoming["media"]) != MEDIA
            or set(files) != MEDIA | {"model.json"}):
        raise ValueError("Invalid template bundle")
    updated = json.loads(json.dumps(model))
    updated["css"] = bundle["style"] + overrides
    for template in updated["tmpls"]:
        for side in ("qfmt", "afmt"):
            template[side] = cards[template["name"]][side]
    changes = {}
    for name in MEDIA:
        path = Path(col.media.dir()) / name
        if path.is_symlink() or digest(files[name]) != incoming["media"][name]:
            raise ValueError("Invalid media")
        previous = path.read_bytes() if path.exists() else None
        if previous == files[name]:
            continue
        if previous is not None and digest(previous) != old["media"].get(name):
            if name == "_jpmn-options.js" or name.endswith(".css"):
                continue
            raise UnsafeUpdate("Local media conflict. Update stopped.")
        changes[path] = previous
    backups.mkdir(parents=True, exist_ok=True)
    folder = Path(tempfile.mkdtemp(prefix=f"{model['id']}-", dir=backups))
    atomic(folder / "model.json", json.dumps(model).encode())
    for path, previous in changes.items():
        if previous is not None:
            atomic(folder / path.name, previous)
    written = []
    try:
        for path in changes:
            atomic(path, files[path.name])
            written.append(path)
        # Anki commits this single non-structural operation transactionally.
        col.models.update_dict(updated)
    except Exception:
        errors = []
        for path in reversed(written):
            try:
                if changes[path] is None:
                    path.unlink()
                else:
                    atomic(path, changes[path])
            except OSError:
                errors.append(path.name)
        if errors:
            raise UnsafeUpdate(f"Media restoration incomplete. Backups in {folder}")
        raise
    return True


def retrieve(channel, installed):
    version = latest(channel)
    if not version:
        return None
    newer = version_key(version)
    code = download(version, PACKAGE + ".ankiaddon") if newer > version_key(VERSION) else None
    bundle = download(version, "jpmn-templates.zip") if not code and installed and newer > version_key(installed) else None
    return version, code, bundle


def check(manual=False):
    global _busy
    from aqt import mw
    from aqt.utils import showInfo, showWarning
    if _busy or not mw.col:
        return
    if LOADED != VERSION:
        if manual:
            showInfo("Restart to finish updating JP Mining Note.")
        return
    col = mw.col
    settings = mw.addonManager.getConfig(PACKAGE) or {}
    channel = "dev" if settings.get("update_channel") == "dev" else "stable"
    state = HERE / "user_files"
    state.mkdir(exist_ok=True)
    last = state / (digest(str(col.path).encode()) + "-" + channel + "-" + LOADED)
    if not manual and (not settings.get("auto_update", True) or
                       (last.exists() and 0 <= time.time() - last.stat().st_mtime < 86400)):
        return
    model = col.models.by_name("JP Mining Note")
    installed = None
    reason = ""
    if model:
        try:
            installed = inspect_model(model)[0]["version"]
        except UnsafeUpdate as error:
            reason = str(error)
        except (KeyError, TypeError, ValueError):
            reason = "Invalid template metadata. Templates left unchanged."

    def done(future):
        global _busy
        try:
            result = future.result()
            if mw.col is not col:
                return
            if not result:
                last.touch()
                if manual:
                    showInfo(f"No {channel} release available. " + reason)
                return
            version, code, bundle = result
            if code:
                # The new module must validate its own bundle after restart.
                install_code(code, version)
                showInfo("Restart to finish updating JP Mining Note. " + reason)
                return
            if bundle and apply_model(col, bundle, version, state / "backups"):
                mw.reset()
            last.touch()
            if manual:
                showInfo(f"JP Mining Note {version}. Check complete. " + reason)
        except UnsafeUpdate as error:
            last.touch()
            warned = last.with_name(last.name + ".warning")
            message = str(error)
            key = digest((version + message).encode())
            if manual or not warned.exists() or warned.read_text() != key:
                showWarning(message)
                atomic(warned, key.encode())
        except Exception:
            logging.exception("JP Mining Note update failed")
            if manual:
                showWarning("JP Mining Note update failed. Check connectivity and release files.")
        finally:
            _busy = False

    _busy = True
    try:
        mw.taskman.run_in_background(lambda: retrieve(channel, installed), done)
    except Exception:
        _busy = False
        raise


def start_updater():
    from aqt import gui_hooks, mw

    def safe_check(*_, manual=False):
        try:
            check(manual)
        except Exception:
            logging.exception("JP Mining Note check could not start")
            if manual:
                from aqt.utils import showWarning
                showWarning("JP Mining Note could not start the update check.")

    gui_hooks.profile_did_open.append(safe_check)
    action = mw.form.menuTools.addAction("Check for Updates (JP Mining Note)")
    action.triggered.connect(lambda *_: safe_check(manual=True))


try:
    start_updater()
except ImportError:
    logging.debug("Anki updater hooks unavailable")
except Exception:
    logging.exception("JP Mining Note updater unavailable")


import sys
from typing import Any, Callable

_stopping_on_done: Callable[..., Any] | None = None


def idle_value(value: Any) -> bool:
    """mpv reports idle-active as a bool or as yes/no."""
    if isinstance(value, str):
        return value.strip().lower() in {"yes", "true", "1"}
    return value is True or value == 1


def backend_is_idle(player: Any) -> bool:
    """True when this backend has already finished and will not report it again."""
    get_property = getattr(player, "get_property", None)
    if callable(get_property):
        try:
            return idle_value(get_property("idle-active"))
        except Exception:
            return False
    if hasattr(player, "_terminate_flag") and getattr(player, "_process", None) is None:
        return True
    return False


def stop_current_if_playing(av_player: Any) -> None:
    """Stop the current clip, or finish it immediately when the backend is already idle.

    Anki leaves current_player set until the backend says it went idle. A stop
    sent to an already-idle mpv does not send that signal again, so the next
    clip stays queued forever. Finishing here lets that clip start.

    When a stop is already in flight for this playback, skip duplicate stops
    and wait for mpv's queued idle-active callback instead of synchronously
    finishing current_player.
    """
    global _stopping_on_done
    current = av_player.current_player
    if current is None:
        _stopping_on_done = None
        return
    on_done = getattr(current, "_on_done", None)
    if on_done is not None and on_done is _stopping_on_done:
        return
    if backend_is_idle(current):
        _stopping_on_done = None
        if callable(on_done):
            current._on_done = None
            on_done()
        else:
            av_player.current_player = None
        return
    if callable(on_done):
        fired = False

        def finish_after_stop(*args: Any, **kwargs: Any) -> Any:
            nonlocal fired
            global _stopping_on_done
            if fired:
                return None
            fired = True
            if _stopping_on_done is finish_after_stop:
                _stopping_on_done = None
            if getattr(current, "_on_done", None) is finish_after_stop:
                current._on_done = None
            return on_done(*args, **kwargs)

        current._on_done = finish_after_stop
        _stopping_on_done = finish_after_stop
        try:
            current.stop()
        except Exception:
            if getattr(current, "_on_done", None) is finish_after_stop:
                current._on_done = on_done
            if _stopping_on_done is finish_after_stop:
                _stopping_on_done = None
            raise
    else:
        _stopping_on_done = None
        current.stop()


def stop_and_clear(av_player: Any) -> None:
    """Clear queued clips and stop any active player regardless of interrupt setting."""
    if hasattr(av_player, "_enqueued"):
        av_player._enqueued = []
    stop_current_if_playing(av_player)


def play_clicked(
    av_player: Any, play: Callable[..., Any], *args: Any, **kwargs: Any
) -> Any:
    """Run one manual play with interruption forced on, then restore the setting."""
    saved = av_player.interrupt_current_audio
    av_player.interrupt_current_audio = True
    try:
        return play(*args, **kwargs)
    finally:
        av_player.interrupt_current_audio = saved


def rebind_imported(
    modules: Any, name: str, original: Callable[..., Any], wrapped: Callable[..., Any]
) -> None:
    """Point modules that already imported `name` at the wrapper."""
    for module in modules:
        if module is None:
            continue
        try:
            current = getattr(module, name, None)
        except Exception:
            continue
        if current is original:
            setattr(module, name, wrapped)


def _hook_callbacks(hook: Any) -> Any:
    existing = getattr(hook, "_hooks", None)
    if existing is not None:
        return existing
    if isinstance(hook, (list, tuple)):
        return hook
    return ()


def _register_hook(hook: Any, hook_name: str, callback: Callable[..., Any]) -> None:
    if hook is None or not callable(getattr(hook, "append", None)):
        return
    if any(
        getattr(cb, "_jpmn_audio_restart_hook", None) == hook_name
        for cb in _hook_callbacks(hook)
    ):
        return
    callback._jpmn_audio_restart_hook = hook_name
    hook.append(callback)


def _install_transition_stop(av_player: Any) -> None:
    """Stop audio immediately on card grade or when leaving the reviewer."""
    try:
        import aqt.gui_hooks as gui_hooks
    except ImportError:
        return

    def on_answer(*_args: Any) -> None:
        stop_and_clear(av_player)

    def on_will_end() -> None:
        stop_and_clear(av_player)

    _register_hook(
        getattr(gui_hooks, "reviewer_did_answer_card", None),
        "reviewer_did_answer_card",
        on_answer,
    )
    _register_hook(
        getattr(gui_hooks, "reviewer_will_end", None),
        "reviewer_will_end",
        on_will_end,
    )


def install() -> None:
    try:
        import aqt.sound as sound
    except ImportError:
        return
    if not hasattr(sound, "AVPlayer") or not hasattr(sound, "play_clicked_audio"):
        return

    sound.AVPlayer._stop_if_playing = stop_current_if_playing
    if hasattr(sound.AVPlayer, "clear_queue_and_maybe_interrupt"):
        sound.AVPlayer.clear_queue_and_maybe_interrupt = stop_and_clear

    original_play_tags = getattr(sound.AVPlayer, "play_tags", None)
    if callable(original_play_tags) and not getattr(
        original_play_tags, "_jpmn_audio_restart_wrapped", False
    ):

        def wrapped_play_tags(
            self: Any,
            *args: Any,
            _original: Callable[..., Any] = original_play_tags,
            **kwargs: Any,
        ) -> Any:
            stop_and_clear(self)
            return _original(self, *args, **kwargs)

        wrapped_play_tags._jpmn_audio_restart_wrapped = True
        sound.AVPlayer.play_tags = wrapped_play_tags

    original = sound.play_clicked_audio
    if not getattr(original, "_jpmn_audio_restart_wrapped", False):

        def wrapped(
            pycmd: str, card: Any, _original: Callable[..., Any] = original
        ) -> Any:
            return play_clicked(sound.av_player, _original, pycmd, card)

        wrapped._jpmn_audio_restart_wrapped = True
        sound.play_clicked_audio = wrapped
        rebind_imported(
            list(sys.modules.values()), "play_clicked_audio", original, wrapped
        )
    _install_replay(sound.av_player)
    _install_transition_stop(sound.av_player)


def _install_replay(av_player: Any) -> None:
    """R, F5, and Kioku's Replay audio all call aqt.reviewer.replay_audio."""
    try:
        import aqt.reviewer as reviewer
    except ImportError:
        return
    original = getattr(reviewer, "replay_audio", None)
    if not callable(original) or getattr(
        original, "_jpmn_audio_restart_wrapped", False
    ):
        return

    def wrapped(
        card: Any, question_side: bool, _original: Callable[..., Any] = original
    ) -> Any:
        return play_clicked(av_player, _original, card, question_side)

    wrapped._jpmn_audio_restart_wrapped = True
    reviewer.replay_audio = wrapped
    rebind_imported(list(sys.modules.values()), "replay_audio", original, wrapped)


install()
