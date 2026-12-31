"""What install tells the user: one line for each entry of a file, about what happens to it in the
end.

folder is always the Folder of install.py, the resource folder with the changes that are planned.
"""

import os
import re

from installer.merge import STAYS, SWITCHED, Note, key_entries, same_setting
from installer.names import FILE, INI_FILE, KEY_FILE, MOUSE_FILE
from installer.text import Ini


# REAPER writes this into reaper-mouse.ini at its first start, so it is nobody's own mouse action:
# [(section, key, value)]
WRITTEN_BY_REAPER = [("MM_CTX_MIDI_NOTE_CLK", "mm_4", "2 m")]


def text(rel, note):
    """a note as one line. rel: the file it is about"""
    return str(note) if note.what == rel else f"{rel}: {note}"


def install_messages(folder, merged, undone, extra_keys, olds):
    """(one line for each entry: what happens to it in the end; [[message, path]] of versions of the
    user that are only in a backup)"""
    messages = {place: text(place[0], note) for place, note in merged.notes.items()}
    kept = [entry for manifest in olds for entry in manifest.get("kept", [])]
    keys_that_come_again = key_entries(extra_keys)
    for (rel, entry), (note, manifest) in undone.items():
        if rel == KEY_FILE and (entry in keys_that_come_again or entry.startswith("ACT ")):
            continue
        is_ours = (rel, entry) in merged.ours
        if note.text == SWITCHED and not is_ours:
            continue
        if value_changes(folder, rel, entry) and ((rel, entry) not in messages or note.value):
            messages[rel, entry] = text(rel, note_of_user_change(folder, rel, note, is_ours))
        if note.lost:
            backup = os.path.join(manifest["dir"], "before", rel)
            kept.append([text(rel, note), backup])
            if (rel, entry) in messages:
                messages[rel, entry] += (
                    f". Your version from before the first installation is only in {backup}"
                )
    for f in merged.files:
        if f["kind"] == "settings":
            note = replaced_settings(f, messages)
            if note:
                messages[f["path"], note.entry] = text(f["path"], note)
    for note in moved_dockers(folder):
        messages[INI_FILE, note.entry] = text(INI_FILE, note)
    return messages.values(), kept


def ini_value(content, entry):
    """entry: "section/key", as Settings.ids() names it"""
    return Ini(content).get(*entry.split("/", 1))


def value_changes(folder, rel, entry):
    """is this entry different after the installation? Only known for settings, for all others the
    answer is yes"""
    if rel not in (INI_FILE, MOUSE_FILE) or "/" not in entry:
        return True
    return ini_value(folder.disk(rel), entry) != ini_value(folder.read(rel), entry)


def note_of_user_change(folder, rel, note, is_ours):
    """The user changed an entry after the last installation. What does the new one do with it?"""
    if note.text == SWITCHED:
        value = ini_value(folder.read(rel), note.entry)
        return Note(note.entry, note.what, f"(your change) is set back to {value}")
    if is_ours and note.text.startswith(STAYS):
        return Note(note.entry, note.what, "(your change) is replaced, uninstall brings it back")
    if is_ours and note.value:
        return Note(note.entry, note.what, "is replaced")
    return note


def replaced_settings(f, messages):
    """one note for all preferences of the user that are replaced. f: a file of the manifest"""
    replaced = []
    for section, key, ours, before, bits_on, _, *bits_off in f["record"]:
        if not (before or "").strip() or key == "lastthemefn5":
            continue
        if same_setting(key, before.strip(), ours):
            continue
        if (section, key, before.strip()) in WRITTEN_BY_REAPER:
            continue
        # switching single bits is no replacement
        if bits_on or bits_off:
            continue
        if (f["path"], f"{section}/{key}") not in messages:
            name = key if section == "reaper" else f"[{section}] {key}"
            replaced.append(f"{name}={before} -> {ours}")
    if not replaced:
        return None
    what = "settings" if f["path"] == INI_FILE else "mouse actions"
    verb = "is" if len(replaced) == 1 else "are"
    names = ", ".join(replaced[:12]) + (" ..." if len(replaced) > 12 else "")
    return Note(
        "*",
        f"{len(replaced)} of your {what}",
        f"{verb} replaced (kept in the backup): {names}",
    )


def moved_dockers(folder):
    """notes when the user has windows of his own in the dockers that become the inspector and the
    library"""
    now, new = Ini(folder.disk(INI_FILE)), Ini(folder.read(INI_FILE))
    places = now.section("REAPERdockpref")
    if not places:
        return []
    notes = []
    for docker, side, panel in ((1, "left", "the inspector"), (2, "right", "the library")):
        key = f"dockermode{docker}"
        if now.get("reaper", key) == new.get("reaper", key):
            continue
        # window=0.5 docker
        windows = [
            line.split("=", 1)[0]
            for line in now.lines[places[0] : places[1]]
            if re.search(rf"=\s*\S+\s+{docker}\s*$", line) and not line.startswith(FILE)
        ]
        if windows:
            text_of_note = (
                f"for {panel}, and your windows in it move along: {', '.join(windows)}. "
                "Uninstall puts them back"
            )
            notes.append(
                Note(f"docker{docker}", f"docker {docker} moves to the {side}", text_of_note)
            )
    return notes
