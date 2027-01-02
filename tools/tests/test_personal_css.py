from pathlib import Path

from tools.note_files import NOTE_DATA
from tools.make import css_folders_with_personal


def test_personal_stylesheet_is_appended_when_a_local_config_omits_it():
    folders = css_folders_with_personal(["base", "responsive", "dictionaries"])

    assert folders == ["base", "responsive", "dictionaries", "extra"]


def test_personal_stylesheet_stays_where_the_config_placed_it():
    folders = css_folders_with_personal(
        ["base", "extra", "responsive", "dictionaries"]
    )

    assert folders == ["base", "extra", "responsive", "dictionaries"]


def test_flags_are_hidden_only_on_card_fronts():
    folder = Path(__file__).resolve().parents[1] / "build" / NOTE_DATA["id"]
    for card in NOTE_DATA["templates"]:
        front = (folder / card / "front.html").read_text(encoding="utf8")
        back = (folder / card / "back.html").read_text(encoding="utf8")
        assert front.count("<style>\n#_flag { display: none;}\n</style>") == 1, card
        assert "#_flag" not in back, card
