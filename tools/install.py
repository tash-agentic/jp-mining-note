from __future__ import annotations

"""
https://github.com/Ajatt-Tools/AnkiNoteTypes/blob/main/antp/updater.py
https://github.com/FooSoft/anki-connect#model-actions
updateModelTemplates
"""

import os
import re
import sys
import base64
import argparse
import datetime
import traceback

from dataclasses import dataclass
from typing import Any, Dict, List

import utils
from utils import invoke

import action_runner as ar


FRONT_FILENAME = "front.html"
BACK_FILENAME = "back.html"
CSS_FILENAME = "style.css"
TIME_FORMAT = "%Y-%m-%d-%H-%M-%S"


def built_css_path(search_folder: str, note_id: str) -> str:
    return os.path.join(search_folder, note_id, CSS_FILENAME)


def missing_from_build_message(css_path: str) -> str:
    """
    `--from-build` reads templates that `make.py` writes. That folder is not in git.
    """
    return (
        "Cannot install from the build folder because this file does not exist:\n"
        f"    {css_path}\n"
        "\n"
        "The build folder is created by tools/make.py and is not stored in git.\n"
        "From the repository root, build first, then install:\n"
        "\n"
        "    python tools/make.py\n"
        "    python tools/install.py --from-build --update --install-options\n"
    )


def ensure_from_build_exists(search_folder: str, note_id: str) -> None:
    css_path = built_css_path(search_folder, note_id)
    if os.path.isfile(css_path):
        return
    print(missing_from_build_message(css_path), file=sys.stderr)
    raise SystemExit(1)


VERB_FIELD = "isVerb"


def field_index_to_add(existing_fields: list[str], field_name: str) -> int | None:
    """
    Append a field that the note does not have yet.
    None means the field is already on the note.
    """
    if field_name in existing_fields:
        return None
    return len(existing_fields)


def ensure_model_field(model_name: str, field_name: str) -> None:
    existing = invoke("modelFieldNames", modelName=model_name)
    index = field_index_to_add(existing, field_name)
    if index is None:
        return
    invoke(
        "modelFieldAdd",
        modelName=model_name,
        fieldName=field_name,
        index=index,
    )
    print(f"Added field `{field_name}` to {model_name}.")

# Anki accepts these in templates even when they are not note fields.
ANKI_SPECIAL_FIELDS = frozenset(
    {
        "Card",
        "CardFlag",
        "Deck",
        "FrontSide",
        "Subdeck",
        "Tags",
        "Type",
    }
)

# {{Field}}, {{#Field}}, {{^Field}}, {{/Field}}, {{filter:Field}}, {{filter::Field}}
_FIELD_REF = re.compile(
    r"\{\{\s*([#/^]?)\s*(?:[A-Za-z0-9_]+:{1,2})?([A-Za-z0-9_]+)\s*\}\}"
)


def referenced_fields(html: str) -> set[str]:
    return {match.group(2) for match in _FIELD_REF.finditer(html)}


def omit_missing_note_fields(html: str, note_fields: set[str]) -> tuple[str, set[str]]:
    """
    Drop template references to fields that are not on the installed note.

    Anki refuses updateModelTemplates when a card template names a field the
    note type does not have. Fields the note has moved past stay off the note;
    the template follows the note.
    """
    missing = referenced_fields(html) - (set(note_fields) | set(ANKI_SPECIAL_FIELDS))
    for field in sorted(missing):
        html = _remove_field_references(html, field)

    leftover = referenced_fields(html) & missing
    if leftover:
        raise Exception(
            "Could not remove missing fields from the card template: "
            + ", ".join(sorted(leftover))
        )
    return html, missing


def _remove_field_references(html: str, field: str) -> str:
    """
    Remove one field from nested Anki conditionals.

    {{#Field}} means "show when filled". A missing field is never filled, so
    that branch is deleted. {{^Field}} means "show when empty". A missing
    field is always empty, so that branch is kept and only its tags are
    removed. Innermost blocks are peeled first so an inner {{/Field}} is not
    mistaken for the close of an outer block.
    """
    name = re.escape(field)
    no_nested = r"(?:(?!\{\{\s*[#^/]\s*" + name + r"\s*\}\}).)*?"
    positive = re.compile(
        r"\{\{\s*#\s*" + name + r"\s*\}\}" + no_nested + r"\{\{\s*/\s*" + name + r"\s*\}\}",
        re.DOTALL,
    )
    negative = re.compile(
        r"\{\{\s*\^\s*"
        + name
        + r"\s*\}\}("
        + no_nested
        + r")\{\{\s*/\s*"
        + name
        + r"\s*\}\}",
        re.DOTALL,
    )
    previous = None
    while previous != html:
        previous = html
        html = positive.sub("", html)
        html = negative.sub(r"\1", html)
    bare = re.compile(r"\{\{\s*(?:[A-Za-z0-9_]+:{1,2})?" + name + r"\s*\}\}")
    return bare.sub("", html)


@dataclass(frozen=True)
class CardTemplate:
    name: str
    front: str
    back: str
    add_if_missing: bool = False


def partition_card_templates(
    templates: List[CardTemplate], existing_names: set[str]
) -> tuple[List[CardTemplate], List[CardTemplate], List[CardTemplate]]:
    """
    Split build templates into update, add, and skip.

    Cards already on the note are updated. Cards marked add_if_missing are
    created when the note does not have them. Every other missing card,
    including Cloze Deletion, stays off the note.
    """
    to_update: List[CardTemplate] = []
    to_add: List[CardTemplate] = []
    to_skip: List[CardTemplate] = []
    for template in templates:
        if template.name in existing_names:
            to_update.append(template)
        elif template.add_if_missing:
            to_add.append(template)
        else:
            to_skip.append(template)
    return to_update, to_add, to_skip


@dataclass(frozen=True)
class NoteType:
    name: str
    css: str
    templates: List[CardTemplate]


@dataclass(frozen=True)
class MediaFile:
    name: str
    contents: str


def add_args(parser: argparse.ArgumentParser):
    group = parser.add_argument_group(title="install")
    group.add_argument("--install-options", action="store_true")
    group.add_argument(
        "-u",
        "--update",
        action="store_true",
        help="updates the note instead of installing it",
    )
    group.add_argument(
        "--from-build",
        action="store_true",
        help="installs files directly from the build folder, "
        "rather than the release files",
    )

    group.add_argument(
        "--dev-ignore-note-changes",
        action="store_true",
        help="(dev option) bypasses the note changes section",
    )

    group.add_argument(
        "--no-backup",
        type=str,
        default=None,
        help="Doesn't make a backup for your card. "
        "Note that it's still highly recommended to backup your cards the normal way (through Anki). "
        "This way of backing up is primarily for debugging purposes, and in case someone accidentally "
        "overwrites their note type.",
    )

    group.add_argument(
        "--ignore-order",
        action="store_true",
        help="Ignores the order of the fields list when updating. Adds the field to the end of the "
        "field list rather than in its designated spot. Ignores all MoveField actions.",
    )


class NoteUpdater:
    """
    updates (and backs up, if specified) the existing templates and css of the note
    """

    def __init__(
        self,
        input_folder: str,
        note_config: utils.Config,
        backup_folder: str | None = None,
    ):
        self.input_folder = input_folder
        self.backup_folder = backup_folder
        self.note_config = note_config

    def read_css(self) -> str:
        input_path = os.path.join(
            self.input_folder, str(self.note_config("id").item()), CSS_FILENAME
        )
        with open(input_path, encoding="utf-8-sig") as f:
            return f.read()

    def backup(self):
        """
        backs up as the following:

        - backup folder
           L Note name in Anki (e.g. "JP Mining Note")
              L style.css
              L Template name in Anki (e.g. "Mining Card")
                 L front.html
                 L back.html
              ...
        """
        assert self.backup_folder is not None
        model_name = self.note_config("model-name").item()
        if model_name not in invoke("modelNames"):
            print(f"Nothing to backup, {model_name} not installed")
            return

        # helper function to simply write the backup
        def write_backup(folder, file_name, contents):
            path = os.path.join(folder, file_name)
            utils.gen_dirs(path)
            with open(path, "w", encoding="utf-8") as f:
                f.write(contents)

        templates = invoke("modelTemplates", modelName=model_name)
        for card_name, values in templates.items():
            front = values["Front"]
            back = values["Back"]
            folder = os.path.join(self.backup_folder, model_name, card_name)

            write_backup(folder, "front.html", front)
            write_backup(folder, "back.html", back)

        css_contents = invoke("modelStyling", modelName=model_name)["css"]
        folder = os.path.join(self.backup_folder, model_name)
        write_backup(folder, "style.css", css_contents)

    def get_templates(self) -> List[CardTemplate]:
        """
        gets the templates from the JPMN project
        """

        templates = []
        for template_id, template_config in self.note_config("templates").dict_items():
            template_name = template_config("name").item()
            dir_path = os.path.join(
                self.input_folder, str(self.note_config("id").item()), template_id
            )

            with open(os.path.join(dir_path, FRONT_FILENAME), encoding="utf-8") as front:
                front_contents = front.read()
            with open(os.path.join(dir_path, BACK_FILENAME), encoding="utf-8") as back:
                back_contents = back.read()

            templates.append(
                CardTemplate(
                    template_name,
                    front_contents,
                    back_contents,
                    add_if_missing=bool(
                        template_config.get_item_if_exists("add-if-missing", False)
                    ),
                )
            )

        return templates

    def read_model(self) -> NoteType:
        model_name = self.note_config("model-name").item()

        return NoteType(
            name=model_name,
            css=self.read_css(),
            templates=self.get_templates(),
        )

    # taken from https://github.com/Ajatt-Tools/AnkiNoteTypes/blob/main/antp/updater.py
    def format_templates(self, model: NoteType) -> Dict[str, Any]:
        return {
            "model": {
                "name": model.name,
                "templates": {
                    template.name: {"Front": template.front, "Back": template.back}
                    for template in model.templates
                },
            }
        }

    def format_styling(self, model: NoteType) -> Dict[str, Any]:
        return {"model": {"name": model.name, "css": model.css}}

    def _without_missing_fields(
        self, templates: List[CardTemplate], note_fields: set[str]
    ) -> tuple[List[CardTemplate], set[str]]:
        cleaned: List[CardTemplate] = []
        omitted: set[str] = set()
        for template in templates:
            front, missing_front = omit_missing_note_fields(template.front, note_fields)
            back, missing_back = omit_missing_note_fields(template.back, note_fields)
            omitted |= missing_front | missing_back
            cleaned.append(
                CardTemplate(
                    template.name, front, back, add_if_missing=template.add_if_missing
                )
            )
        return cleaned, omitted

    def update(self):
        model = self.read_model()
        existing_names = set(invoke("modelTemplates", modelName=model.name))
        to_update, to_add, to_skip = partition_card_templates(
            model.templates, existing_names
        )
        note_fields = set(invoke("modelFieldNames", modelName=model.name))
        to_update, omitted_update = self._without_missing_fields(to_update, note_fields)
        to_add, omitted_add = self._without_missing_fields(to_add, note_fields)
        omitted = omitted_update | omitted_add
        if omitted:
            print(
                "Omitting template fields that are not on this note: "
                + ", ".join(sorted(omitted))
            )
        if to_skip:
            print(
                "Did not add cards that are not on this note: "
                + ", ".join(template.name for template in to_skip)
            )

        note_id = self.note_config("id").item()
        if to_update:
            updated = NoteType(name=model.name, css=model.css, templates=to_update)
            if invoke("updateModelTemplates", **self.format_templates(updated)) is None:
                print(
                    f"Updated {note_id} templates {[t.name for t in to_update]} successfully."
                )
        for template in to_add:
            invoke(
                "modelTemplateAdd",
                modelName=model.name,
                template={
                    "Name": template.name,
                    "Front": template.front,
                    "Back": template.back,
                },
            )
            print(f"Added {note_id} template '{template.name}' successfully.")
        if invoke("updateModelStyling", **self.format_styling(model)) is None:
            print(f"Updated {note_id} css successfully.")


def b64_decode(contents):
    """
    turns b64 string into string
    """
    return base64.b64decode(contents).decode("utf-8")


def b64_encode(contents):
    """
    turns string into b64 string (as opposed to a binary object)
    """
    return base64.b64encode(contents).decode("utf-8")


STATIC_MEDIA_UPDATE_ALLOWLIST = frozenset(
    {"_nadeshiko.webp", "_jpdb.png", "_jiten.png"}
)


class MediaInstaller:
    """
    updates (and backs up, if specified) arbitrary media files
    """

    def __init__(self, input_folder: str, static_folder: str, backup_folder: str):
        self.input_folder = input_folder
        self.static_folder = static_folder
        self.backup_folder = backup_folder

    def get_media_file(self, file_name, static=False) -> MediaFile:
        input_folder = self.static_folder if static else self.input_folder

        with open(os.path.join(input_folder, file_name), mode="rb") as f:
            contents = f.read()
        return MediaFile(
            name=file_name, contents=base64.b64encode(contents).decode("utf-8")
        )

    def backup(self, file_name, contents_b64=None):
        # attempts to file from anki
        if contents_b64 is None:
            contents_b64 = invoke("retrieveMediaFile", filename=file_name)
        if not contents_b64:
            # file doesn't exist in the first place, nothing to backup
            print(f"No backup is necessary: `{file_name}` doesn't exist")
            return

        contents = base64.b64decode(contents_b64)

        backup_file_path = os.path.join(self.backup_folder, file_name)
        print(f"Backing up `{file_name}` -> `{os.path.relpath(backup_file_path)}` ...")

        utils.gen_dirs(backup_file_path)
        with open(backup_file_path, mode="wb") as f:
            f.write(contents)

    def format_media(self, media: MediaFile) -> Dict[str, Any]:
        return {
            "filename": media.name,
            "data": media.contents,
        }

    def send_media(self, media: MediaFile):
        if invoke("storeMediaFile", **self.format_media(media)) == media.name:
            print(f"Updated '{media.name}' media file successfully.")

    def media_exists(self, file_name: str):
        return bool(invoke("getMediaFilesNames", pattern=file_name))

    def install_from_list(self, file_list, **kwargs):
        for file in file_list:
            self.install(file, **kwargs)

    def install(self, file_name: str, static=False, backup=False):
        if static:
            # only adds if the media file doesn't already exist,
            # except allowlisted lookup icons which update when bytes differ
            if self.media_exists(file_name):
                if file_name not in STATIC_MEDIA_UPDATE_ALLOWLIST:
                    return
                media = self.get_media_file(file_name, static=True)
                existing_b64 = invoke("retrieveMediaFile", filename=file_name)
                if existing_b64 and base64.b64decode(existing_b64) == base64.b64decode(
                    media.contents
                ):
                    return
                if backup and existing_b64:
                    self.backup(file_name, contents_b64=existing_b64)
                self.send_media(media)
                return
        elif backup and self.media_exists(file_name):
            self.backup(file_name)

        media = self.get_media_file(file_name, static=static)
        self.send_media(media)


def main(args=None):
    utils.assert_ankiconnect_running()

    if args is None:
        args = utils.get_args(utils.add_args, add_args)

    note_config = utils.get_note_config()
    model_name = note_config("model-name").item()

    root_folder = utils.get_root_folder()
    search_folder = args.build_folder if args.from_build else root_folder

    media_folder = os.path.join(search_folder, "media")
    static_folder = os.path.join(root_folder, "media")
    backup_folder = os.path.join(
        root_folder, "backup", datetime.datetime.now().strftime(TIME_FORMAT)
    )
    media_backup_folder = os.path.join(backup_folder, "media")

    backup = not args.no_backup

    if args.from_build:
        ensure_from_build_exists(search_folder, note_config("id").item())

    note_updater = NoteUpdater(search_folder, note_config, backup_folder)
    media_installer = MediaInstaller(media_folder, static_folder, media_backup_folder)

    is_installed = utils.note_is_installed(model_name)
    action_runner = None

    if is_installed:
        if not args.update:
            print(
                f"{model_name} is already installed. Did you mean to update?\n"
                "To update, run `python3 install.py --update`",
            )
            return

        # checks for note changes between versions
        if not args.dev_ignore_note_changes:
            current_ver = ar.Version.from_str(utils.get_version_from_anki(args))
            new_ver = ar.Version.from_str(utils.get_version(args))
            action_runner = ar.ActionRunner(
                current_ver, new_ver, in_order=(not args.ignore_order)
            )  # also verifies field changes

            if action_runner.has_actions():
                if not action_runner.warn():  # == false
                    return

                # must run before the note templates gets updated, in case
                # the new templates use different fields / is otherwise somehow
                # incompatable with the previous model (will raise an error after installing)
                print("Running actions. This may take a while...")
                action_runner.run()

        try:
            if backup:
                print(f"Backing up {model_name}...")
                note_updater.backup()
        except Exception:
            traceback.print_exc()
            print("Cannot backup note, skipping error...")


        print(f"Updating {model_name}...")
        ensure_model_field(model_name, VERB_FIELD)
        note_updater.update()

        for option_file in note_config("media-install", "options").list():
            if args.install_options or not media_installer.media_exists(option_file):
                media_installer.install(option_file, static=False, backup=backup)

    else:
        print(f"Installing {model_name}...")
        version = utils.get_version(args)
        install_path = os.path.join(
            root_folder, "all_versions", f"{version}-jpmn_example_cards.apkg"
        )
        invoke("importPackage", path=install_path)

    media_installer.install_from_list(
        note_config("media-install", "static").list(), static=True, backup=backup
    )

    media_installer.install_from_list(
        note_config("media-install", "dynamic").list(), static=False, backup=backup
    )

    if action_runner is not None and action_runner.has_actions():
        action_runner.post_message()


if __name__ == "__main__":
    main()
