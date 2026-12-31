"""The restart add-on stops the current clip and starts the one just pressed."""

import importlib.util
import json
import sys
import types
import zipfile
from pathlib import Path

import pytest


def load_addon():
    path = (
        Path(__file__).resolve().parents[2]
        / "addons"
        / "jpmn_audio_restart"
        / "__init__.py"
    )
    spec = importlib.util.spec_from_file_location("jpmn_audio_restart", path)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


addon = load_addon()


class Backend:
    def __init__(self, idle=False):
        self.idle = idle
        self._on_done = None
        self.stopped = 0
        self._process = object()
        self._terminate_flag = False

    def get_property(self, name):
        assert name == "idle-active"
        return self.idle

    def stop(self):
        self.stopped += 1


class Player:
    """The part of Anki's queue a manual press relies on."""

    def __init__(self, interrupt=False):
        self.current_player = None
        self.interrupt_current_audio = interrupt
        self._enqueued = []
        self.started = []

    def finish(self):
        self.current_player = None
        self._start_if_idle()

    def _start_if_idle(self):
        if self.current_player is None and self._enqueued:
            tag = self._enqueued.pop(0)
            self.started.append(tag)
            self.current_player = tag

    def play_tags(self, tags):
        self._enqueued = []
        if self.interrupt_current_audio:
            addon.stop_current_if_playing(self)
        self._enqueued = list(tags)
        self._start_if_idle()


def press(player, tag):
    def play(_pycmd, _card):
        player.play_tags([tag])

    addon.play_clicked(player, play, "play:a:0", None)


def test_a_different_button_replaces_the_current_clip():
    player = Player(interrupt=False)
    word = Backend(idle=False)
    word._on_done = player.finish
    player.current_player = word
    player.started.append("word")

    press(player, "sentence")

    assert word.stopped == 1
    assert player.started == ["word"]
    word._on_done()
    assert player.started == ["word", "sentence"]


def test_the_same_button_starts_again_from_the_beginning():
    player = Player(interrupt=False)
    word = Backend(idle=False)
    word._on_done = player.finish
    player.current_player = word
    player.started.append("word")

    press(player, "word")
    word._on_done()

    assert word.stopped == 1
    assert player.started == ["word", "word"]


def test_an_already_idle_player_starts_the_new_clip_immediately():
    player = Player(interrupt=False)
    word = Backend(idle=True)
    word._on_done = player.finish
    player.current_player = word

    press(player, "sentence")

    assert word.stopped == 0
    assert player.current_player == "sentence"
    assert player.started == ["sentence"]


def test_idle_yes_and_no_strings_match_mpv():
    assert addon.idle_value("yes") is True
    assert addon.idle_value("no") is False
    assert addon.idle_value(True) is True
    assert addon.idle_value(False) is False


def test_a_busy_player_is_stopped_and_left_for_its_own_callback():
    player = Player()
    word = Backend(idle=False)
    calls = []
    word._on_done = lambda: calls.append("done")
    player.current_player = word

    addon.stop_current_if_playing(player)

    assert word.stopped == 1
    assert calls == []
    assert player.current_player is word


def test_a_stuck_process_player_with_no_process_is_finished():
    player = Player()

    class ProcessBackend:
        def __init__(self):
            self._process = None
            self._terminate_flag = False
            self._on_done = None
            self.stopped = 0

        def stop(self):
            self.stopped += 1

    backend = ProcessBackend()
    finished = []
    backend._on_done = lambda: finished.append("done") or setattr(
        player, "current_player", None
    )
    player.current_player = backend

    addon.stop_current_if_playing(player)

    assert finished == ["done"]
    assert backend.stopped == 0
    assert player.current_player is None


def test_manual_play_forces_interruption_and_restores_the_setting():
    player = Player(interrupt=False)
    seen = {}

    def play(pycmd, card):
        seen["flag"] = player.interrupt_current_audio
        seen["args"] = (pycmd, card)
        raise RuntimeError("play failed")

    try:
        addon.play_clicked(player, play, "play:a:1", "card")
    except RuntimeError:
        pass

    assert seen["flag"] is True
    assert seen["args"] == ("play:a:1", "card")
    assert player.interrupt_current_audio is False


def test_a_property_error_falls_through_to_stop():
    player = Player()

    class Broken(Backend):
        def get_property(self, name):
            raise RuntimeError("mpv gone")

    backend = Broken(idle=True)
    player.current_player = backend

    addon.stop_current_if_playing(player)

    assert backend.stopped == 1


def test_already_imported_reviewer_receives_the_wrapper():
    original = lambda *args: None

    class Reviewer:
        play_clicked_audio = original

    class Other:
        play_clicked_audio = lambda *args: None

    wrapped = lambda *args: None
    addon.rebind_imported(
        [Reviewer, Other, None], "play_clicked_audio", original, wrapped
    )

    assert Reviewer.play_clicked_audio is wrapped
    assert Other.play_clicked_audio is not wrapped


def test_replay_restarts_the_side_from_the_beginning():
    player = Player(interrupt=False)
    sentence = Backend(idle=False)
    sentence._on_done = player.finish
    player.current_player = sentence
    player.started.append("sentence")

    def replay(card, question_side):
        assert card == "card"
        assert question_side is False
        player.play_tags(["sentence", "word"])

    addon.play_clicked(player, replay, "card", False)
    sentence._on_done()

    assert sentence.stopped == 1
    assert player.started == ["sentence", "sentence"]
    assert player._enqueued == ["word"]
    assert player.interrupt_current_audio is False


def test_an_imported_replay_command_receives_the_wrapper():
    original = lambda *args: None

    class Reviewer:
        replay_audio = original

    class Previewer:
        replay_audio = original

    wrapped = lambda *args: None
    addon.rebind_imported([Reviewer, Previewer], "replay_audio", original, wrapped)

    assert Reviewer.replay_audio is wrapped
    assert Previewer.replay_audio is wrapped


def test_ankiaddon_package_is_a_flat_zip_of_the_source():
    root = Path(__file__).resolve().parents[2]
    source = root / "addons" / "jpmn_audio_restart"
    package = root / "addons" / "jpmn_audio_restart.ankiaddon"

    def normalize_newlines(data: bytes) -> bytes:
        return data.replace(b"\r\n", b"\n")

    with zipfile.ZipFile(package) as archive:
        assert archive.namelist() == ["__init__.py", "manifest.json", "config.json"]
        assert json.loads(archive.read("config.json")) == {"auto_update": True, "update_channel": "stable"}
        assert normalize_newlines(archive.read("__init__.py")) == normalize_newlines(
            (source / "__init__.py").read_bytes()
        )
        assert normalize_newlines(archive.read("manifest.json")) == normalize_newlines(
            (source / "manifest.json").read_bytes()
        )
        manifest = json.loads(archive.read("manifest.json"))

    assert manifest["package"] == "jpmn_audio_restart"
    assert manifest["name"] == "JP Mining Note: Restart Audio"


class DeferredIdleBackend:
    """Models real singleton MpvManager + Qt event-loop idle-active delivery."""

    def __init__(self, idle=False):
        self.idle = idle
        self._on_done = None
        self.stopped = 0
        self.pending_idle_callbacks = []

    def get_property(self, name):
        assert name == "idle-active"
        return self.idle

    def play(self, _tag, on_done):
        self.idle = False
        self._on_done = on_done

    def stop(self):
        self.stopped += 1
        self.idle = True

        def deliver_idle():
            callback = self._on_done
            if callable(callback):
                callback()

        self.pending_idle_callbacks.append(deliver_idle)

    def flush_one_idle(self):
        assert self.pending_idle_callbacks
        callback = self.pending_idle_callbacks.pop(0)
        callback()

    def flush_all_idle(self):
        while self.pending_idle_callbacks:
            self.flush_one_idle()


class FakeHook:
    """Non-iterable hook matching Anki's generated aqt.gui_hooks classes."""

    def __init__(self):
        self._hooks = []

    def append(self, callback):
        self._hooks.append(callback)

    def fire(self, *args, **kwargs):
        for callback in list(self._hooks):
            callback(*args, **kwargs)


def install_fake_aqt(
    monkeypatch,
    *,
    interrupt=False,
    early_return_empty=False,
    include_gui_hooks=True,
    include_hooks=("reviewer_did_answer_card", "reviewer_will_end"),
):
    monkeypatch.setattr(addon, "_stopping_on_done", None)

    class FakeAVPlayer:
        def __init__(self, backend):
            self._backend = backend
            self.current_player = None
            self.interrupt_current_audio = interrupt
            self._enqueued = []
            self.started = []

        def _stop_if_playing(self):
            current = self.current_player
            if current is not None:
                current.stop()

        def clear_queue_and_maybe_interrupt(self):
            self._enqueued = []
            if self.interrupt_current_audio:
                self._stop_if_playing()

        def _on_done(self):
            self.current_player = None
            self._start_if_idle()

        def _start_if_idle(self):
            if self.current_player is None and self._enqueued:
                tag = self._enqueued.pop(0)
                self.started.append(tag)
                self.current_player = self._backend
                self._backend.play(tag, self._on_done)

        def play_tags(self, tags):
            if early_return_empty and not tags:
                return
            self.clear_queue_and_maybe_interrupt()
            self._enqueued = list(tags)
            self._start_if_idle()

    backend = DeferredIdleBackend(idle=False)
    player = FakeAVPlayer(backend)

    aqt_mod = types.ModuleType("aqt")
    sound_mod = types.ModuleType("aqt.sound")
    sound_mod.AVPlayer = FakeAVPlayer
    sound_mod.av_player = player
    sound_mod.play_clicked_audio = lambda pycmd, card: player.play_tags([pycmd])

    reviewer_mod = types.ModuleType("aqt.reviewer")
    reviewer_mod.replay_audio = lambda card, question_side: player.play_tags(
        ["replay"]
    )

    aqt_mod.sound = sound_mod
    aqt_mod.reviewer = reviewer_mod

    monkeypatch.setitem(sys.modules, "aqt", aqt_mod)
    monkeypatch.setitem(sys.modules, "aqt.sound", sound_mod)
    monkeypatch.setitem(sys.modules, "aqt.reviewer", reviewer_mod)

    gui_hooks_mod = None
    if include_gui_hooks:
        gui_hooks_mod = types.ModuleType("aqt.gui_hooks")
        for hook_name in include_hooks:
            setattr(gui_hooks_mod, hook_name, FakeHook())
        aqt_mod.gui_hooks = gui_hooks_mod
        monkeypatch.setitem(sys.modules, "aqt.gui_hooks", gui_hooks_mod)
    else:
        monkeypatch.delitem(sys.modules, "aqt.gui_hooks", raising=False)

    addon.install()
    return {
        "aqt": aqt_mod,
        "sound": sound_mod,
        "reviewer": reviewer_mod,
        "gui_hooks": gui_hooks_mod,
        "AVPlayer": FakeAVPlayer,
        "player": player,
        "backend": backend,
    }


@pytest.mark.parametrize("interrupt", [False, True])
def test_front_to_back_multi_clip_autoplay_stops_once_without_truncation(
    monkeypatch, interrupt
):
    env = install_fake_aqt(monkeypatch, interrupt=interrupt)
    player = env["player"]
    backend = env["backend"]

    player.play_tags(["front"])
    assert player.started == ["front"]
    assert backend.stopped == 0

    player.play_tags(["word", "sentence"])
    assert backend.stopped == 1
    assert player.current_player is backend
    assert player.started == ["front"]
    assert player._enqueued == ["word", "sentence"]

    backend.flush_one_idle()
    assert player.started == ["front", "word"]
    assert player._enqueued == ["sentence"]
    assert player.current_player is backend
    assert backend.idle is False
    assert backend.pending_idle_callbacks == []

    backend._on_done()
    assert player.started == ["front", "word", "sentence"]
    assert player._enqueued == []


@pytest.mark.parametrize("interrupt", [False, True])
def test_grade_then_next_card_sends_one_stop_and_avoids_stale_idle_race(
    monkeypatch, interrupt
):
    env = install_fake_aqt(monkeypatch, interrupt=interrupt)
    player = env["player"]
    backend = env["backend"]
    gui_hooks = env["gui_hooks"]

    player.play_tags(["card_a_back"])
    assert player.started == ["card_a_back"]

    gui_hooks.reviewer_did_answer_card.fire("reviewer", "card_a", 3)
    player.play_tags(["card_b_front"])

    assert backend.stopped == 1
    assert player.current_player is backend
    assert player.started == ["card_a_back"]
    assert player._enqueued == ["card_b_front"]

    backend.flush_one_idle()
    assert player.started == ["card_a_back", "card_b_front"]
    assert player.current_player is backend
    assert backend.idle is False
    assert backend.pending_idle_callbacks == []


@pytest.mark.parametrize("early_return_empty", [True, False])
def test_empty_audio_transition_stops_active_clip_and_clears_queue(
    monkeypatch, early_return_empty
):
    env = install_fake_aqt(
        monkeypatch, interrupt=False, early_return_empty=early_return_empty
    )
    player = env["player"]
    backend = env["backend"]

    player.play_tags(["prev_clip"])
    player._enqueued = ["stale_queued"]

    player.play_tags([])
    assert backend.stopped == 1
    assert player._enqueued == []

    backend.flush_one_idle()
    assert player.current_player is None
    assert player.started == ["prev_clip"]


def test_reviewer_will_end_stops_active_clip_and_clears_queue(monkeypatch):
    env = install_fake_aqt(monkeypatch, interrupt=False)
    player = env["player"]
    backend = env["backend"]
    gui_hooks = env["gui_hooks"]

    player.play_tags(["active_clip"])
    player._enqueued = ["queued_clip"]

    gui_hooks.reviewer_will_end.fire()
    assert backend.stopped == 1
    assert player._enqueued == []

    backend.flush_one_idle()
    assert player.current_player is None
    assert player.started == ["active_clip"]


def test_stuck_idle_backend_on_transition_clears_queue_first_and_starts_next(
    monkeypatch,
):
    env = install_fake_aqt(monkeypatch, interrupt=False)
    player = env["player"]
    backend = env["backend"]

    done_calls = []

    def stuck_on_done():
        done_calls.append("done")
        player._on_done()

    backend.idle = True
    backend._on_done = stuck_on_done
    player.current_player = backend
    player._enqueued = ["stale_queued"]

    addon.stop_and_clear(player)
    assert backend.stopped == 0
    assert done_calls == ["done"]
    assert player.current_player is None
    assert player.started == []

    backend.idle = True
    backend._on_done = stuck_on_done
    player.current_player = backend
    player._enqueued = ["another_stale_queued"]

    player.play_tags(["next_clip"])
    assert backend.stopped == 0
    assert done_calls == ["done", "done"]
    assert player.started == ["next_clip"]
    assert player.current_player is backend
    assert backend.idle is False


def test_raising_stop_restores_on_done_and_clears_guard_for_recovery(monkeypatch):
    monkeypatch.setattr(addon, "_stopping_on_done", None)

    class FlakyBackend(Backend):
        def __init__(self):
            super().__init__(idle=False)
            self.fail_next = True

        def stop(self):
            self.stopped += 1
            if self.fail_next:
                self.fail_next = False
                raise RuntimeError("mpv ipc error")

    player = Player(interrupt=False)
    backend = FlakyBackend()
    calls = []

    def original_on_done():
        calls.append("done")
        player.current_player = None

    backend._on_done = original_on_done
    player.current_player = backend

    with pytest.raises(RuntimeError, match="mpv ipc error"):
        addon.stop_current_if_playing(player)

    assert backend.stopped == 1
    assert backend._on_done is original_on_done
    assert addon._stopping_on_done is None

    addon.stop_current_if_playing(player)
    assert backend.stopped == 2
    assert callable(backend._on_done)
    assert backend._on_done is not original_on_done

    # Also verify recovery when backend becomes idle after a failed stop.
    backend._on_done()
    assert calls == ["done"]
    assert addon._stopping_on_done is None

    backend.fail_next = True
    backend.idle = False
    backend._on_done = original_on_done
    player.current_player = backend

    with pytest.raises(RuntimeError, match="mpv ipc error"):
        addon.stop_current_if_playing(player)

    assert backend._on_done is original_on_done
    assert addon._stopping_on_done is None

    backend.idle = True
    addon.stop_current_if_playing(player)
    assert calls == ["done", "done"]
    assert player.current_player is None


def test_install_is_idempotent_on_non_iterable_hooks_and_handles_missing_hooks(
    monkeypatch,
):
    env = install_fake_aqt(monkeypatch)
    gui_hooks = env["gui_hooks"]
    av_player_cls = env["AVPlayer"]
    sound_mod = env["sound"]
    reviewer_mod = env["reviewer"]

    with pytest.raises(TypeError):
        iter(gui_hooks.reviewer_did_answer_card)
    with pytest.raises(TypeError):
        iter(gui_hooks.reviewer_will_end)

    first_play_tags = av_player_cls.play_tags
    first_play_clicked = sound_mod.play_clicked_audio
    first_replay = reviewer_mod.replay_audio

    addon.install()

    assert av_player_cls.play_tags is first_play_tags
    assert sound_mod.play_clicked_audio is first_play_clicked
    assert reviewer_mod.replay_audio is first_replay
    assert len(gui_hooks.reviewer_did_answer_card._hooks) == 1
    assert len(gui_hooks.reviewer_will_end._hooks) == 1

    # Missing aqt.gui_hooks module no-ops cleanly while patching AVPlayer + wrappers.
    missing_mod_env = install_fake_aqt(monkeypatch, include_gui_hooks=False)
    assert getattr(
        missing_mod_env["AVPlayer"].play_tags, "_jpmn_audio_restart_wrapped", False
    )
    assert getattr(
        missing_mod_env["sound"].play_clicked_audio,
        "_jpmn_audio_restart_wrapped",
        False,
    )
    assert getattr(
        missing_mod_env["reviewer"].replay_audio, "_jpmn_audio_restart_wrapped", False
    )

    # Missing individual hook attributes no-op cleanly while patching AVPlayer + wrappers.
    missing_hooks_env = install_fake_aqt(monkeypatch, include_hooks=())
    assert getattr(
        missing_hooks_env["AVPlayer"].play_tags, "_jpmn_audio_restart_wrapped", False
    )
    assert getattr(
        missing_hooks_env["sound"].play_clicked_audio,
        "_jpmn_audio_restart_wrapped",
        False,
    )
    assert getattr(
        missing_hooks_env["reviewer"].replay_audio, "_jpmn_audio_restart_wrapped", False
    )
