"""Menus and toolbars of ours that the user changed: what happens to them when the installation is
replaced or removed.

folder is always the Folder of install.py, the resource folder with the changes that are planned.
"""

import re

from installer.merge import Menus, Note
from installer.names import INI_FILE, MENU_FILE, renamed
from installer.text import Ini, closed, join, lines


def menu_edits(folder, olds):
    """after undo_all: {name: [our text, your older text or None]} of the menus and toolbars that
    came from this project and were changed by the user"""
    records = []
    for manifest in olds:
        for f in manifest["files"]:
            if f["kind"] == "menus":
                ours = {name.lower(): text for name, text in f["record"]["mine"]}
                replaced = {name.lower(): text for name, text in f["record"]["gone"]}
                records.append((ours, replaced, manifest.get("edited", {})))
    edits = {}
    for name, menu in Menus.split(folder.read(MENU_FILE)):
        key = (name or "").lower()
        for ours, replaced, edited_before in records:
            if key not in edited_before and key not in ours:
                continue
            our_text, older_text = edited_before.get(key) or ("", replaced.get(key))
            if older_text and Menus.same(menu, older_text.splitlines()):
                continue
            # it may have come from several versions of ours: all texts one after the other, each
            # once
            texts = [edits[key][0]] if key in edits else []
            texts += [renamed(our_text), renamed(ours.get(key, ""))]
            edits[key] = ["".join(dict.fromkeys(texts)), older_text]
    return edits


def is_menu(name):
    return bool(name) and "toolbar" not in name.lower()


def is_translated(folder):
    """does this REAPER speak another language?"""
    language = Ini(folder.read(INI_FILE)).get("reaper", "langpack") or ""
    return language.strip().lower().endswith(".reaperlangpack")


def menu_bar(folder, want, edits):
    """(want without the menus that must not come, notes).

    Who has menus of his own, or a translated REAPER, keeps all of that: then only the toolbars
    come. A menu of ours that the user changed (edits) stays, the others come."""
    present = [name for name, _ in Menus.split(folder.read(MENU_FILE)) if is_menu(name)]
    of_user = [name for name in present if name.lower() not in edits]
    translated = is_translated(folder)
    our_menus_come = False
    notes = []
    for name in present:
        if name.lower() in edits:
            text = "was changed by you and stays, so it does not get the new version"
            notes.append(Note(name.lower(), Menus.word(name), text))
    result = []
    for rel, kind, data in want:
        if kind == "menus":
            sections = Menus.split(data)
            menus = [name for name, _ in sections if is_menu(name)]
            our_menus_come = bool(menus) and not of_user and not translated
            skipped = {name.lower() for name in (present if our_menus_come else menus)}
            if skipped:
                kept = [menu for name, menu in sections if (name or "").lower() not in skipped]
                data = join([line for menu in kept for line in menu])
            left_out = [n for n in menus if n.lower() in skipped and n not in present]
            if left_out:
                reason = f"you have menus of your own: {', '.join(of_user)}"
                if translated:
                    reason = "REAPER is translated"
                what = f"{len(left_out)} menus of this project"
                notes.append(Note("left out", what, f"are left out, because {reason}"))
        elif rel == INI_FILE and our_menus_come:
            data = [without_default_menu(setting) for setting in data]
        result.append((rel, kind, data))
    return result, notes


def without_default_menu(setting):
    """Our Edit and Item menus are REAPER's own with the commands of our keys, so "Include default
    menu as submenu" (bit 1 of custommenu) is not needed"""
    section, key, value, how = setting
    return [section, key, value, "bits5-9"] if key == "custommenu" else setting


# Windows of REAPER for floating toolbars -> the number of the toolbar that such a window shows at
# first. Only those with a menu of ours: toolbars 2 to 6 and MIDI toolbars 1 to 5. The key toolbar:N
# in reaper.ini says when window N shows another one
MENU_WINDOWS = {2: 1, 3: 2, 4: 3, 5: 4, 6: 5, 9: 8, 10: 9, 11: 10, 12: 11, 25: 23}
LAST_WINDOW = 28


def close_menu_windows(folder, want):
    """want, with the floating toolbars closed that would show one of our menus as a heap of text
    buttons. That happens to a toolbar of the user that was open and is replaced by ours"""
    if not any(kind == "menus" for _, kind, _ in want):
        return want
    ini = Ini(folder.read(INI_FILE))
    closing = []
    for window in range(1, LAST_WINDOW + 1):
        section = f"toolbar:{window}"
        shown = ini.get("reaper", section) or str(MENU_WINDOWS.get(window, ""))
        is_menu_of_ours = shown.strip() in map(str, MENU_WINDOWS.values())
        if is_menu_of_ours and (ini.get(section, "wnd_vis") or "").strip() == "1":
            closing.append([section, "wnd_vis", 0, "set"])
    return [(rel, kind, data + closing if rel == INI_FILE else data) for rel, kind, data in want]


def count_dead(folder, menu):
    """how many entries of a menu or toolbar need a script or a picture of this project that is
    gone"""
    dead = set()
    for line in menu:
        script = re.match(r"item_(\d+)=_(?:RSREAPERTINO|RSLOGIC)", line)
        picture = re.match(r"icon_(\d+)=((?:reapertino|logic)_.*?)\s*$", line)
        if script:
            dead.add(script[1])
        elif picture and folder.read("Data/toolbar_icons/" + picture[2]) is None:
            dead.add(picture[1])
    return len(dead)


def dead_text(count):
    return f"has {count} entries of this project that no longer work or have no picture"


def dead_menus(folder, olds, undone):
    """uninstall: a menu or toolbar of ours in which the user only removed or moved something goes
    too. One with own things stays and is named in undone. Returns the names of those that went"""
    edits = menu_edits(folder, olds)
    result = []
    went = []
    for name, menu in Menus.split(folder.read(MENU_FILE)):
        key = (name or "").lower()
        dead = count_dead(folder, menu)
        our_text, older_text = edits.get(key, ("", None))
        our_things = Menus.things(our_text.splitlines())
        if dead and our_text and Menus.things(map(renamed, menu)) <= our_things:
            menu = closed(lines(older_text.encode("latin-1"))) if older_text else []
            went.append(name)
            text = "goes. You had only removed or moved entries of this project"
            if older_text:
                text += ", your older one is back"
            # its place in the list of messages is behind the others
            undone.pop((MENU_FILE, key), None)
            undone[MENU_FILE, key] = (Note(key, Menus.word(name), text), olds[0])
        elif dead:
            lost = False
            manifest = olds[0]
            if (MENU_FILE, key) in undone:
                note, manifest = undone[MENU_FILE, key]
                lost = note.lost
            text = "stays and " + dead_text(dead)
            undone[MENU_FILE, key] = (Note(key, "your " + Menus.word(name), text, lost), manifest)
        result += menu
    if went:
        content = join(result)
        folder.write(MENU_FILE, content if content.strip() else None)
    return went
