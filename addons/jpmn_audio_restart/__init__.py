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
