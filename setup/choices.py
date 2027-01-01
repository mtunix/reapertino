"""What can be chosen in the setup window, and what it says about the choice. All but LEVELS belongs to
the first page."""

import install as I
from installer.names import LIBRARY

# After Logic 13, and after Logic 11 and 12
LOOKS = {"dark13": "Dark 13", "classic": "Classic"}

# (option of install.py, name, what it does: see text_of_part())
PARTS = [
    ("panels", "Buttons and panels", "{library}, Inspector, Smart Controls, Step Sequencer ..."),
    ("keys", "Key commands", "About 365 keys as in Logic 13"),
    ("mouse", "Mouse actions", "Clicking and dragging as in Logic"),
    ("menus", "Menus and toolbars", "Sorted as in Logic"),
    ("prefs", "Behaviour of REAPER", "Playback, recording and piano roll work as in Logic"),
]

# The description of the keys for the classic look: there the version of Logic can be chosen
CLASSIC_KEYS = "About 365 keys"


def text_of_part(part, look):
    """what a part does, in this look"""
    if part == "keys" and look == "classic":
        return CLASSIC_KEYS
    text = next(text for option, _, text in PARTS if option == part)
    return text.format(library=LIBRARY[look])


# The three starting points: (id, name, the parts that are on)
SETS = [
    ("all", "Like Logic", {"panels", "keys", "mouse", "menus", "prefs"}),
    ("panels", "Look and panels", {"panels"}),
    ("look", "Only the look", set()),
]

# The second page: how the track headers show the level. BEHIND is the option --level of install.py,
# ACROSS is --no-level. (value, name, what it means)
BEHIND, ACROSS = "behind", "across"
LEVELS = [
    (
        BEHIND,
        "Behind the round thumb",
        "As in Logic. ReaPertino draws the level itself, which takes more processing power while "
        "tracks sound.",
    ),
    (
        ACROSS,
        "Across the round thumb",
        "REAPER's own meter. It takes less processing power, but REAPER draws it on top of "
        "everything.",
    ),
]

# Where in the preview something comes or goes with these parts: (left, top, right, bottom) in
# thousandths of its width. The previews are the pictures setup/<look>-<all, panels or look>.png
CHANGES = {
    "dark13": {
        "panels": [
            (5, 6, 60, 33),
            (151, 6, 178, 33),
            (596, 6, 634, 33),
            (644, 6, 694, 33),
            (730, 6, 760, 33),
            (883, 6, 993, 33),
            (8, 44, 163, 64),
            (219, 44, 240, 64),
            (468, 44, 490, 64),
            (606, 44, 697, 64),
            (703, 44, 802, 64),
            (809, 44, 833, 64),
            (322, 138, 341, 434),
            (1, 72, 184, 634),
        ],
        "menus": [(188, 72, 381, 117)],
    },
    "classic": {
        "panels": [
            (8, 9, 57, 32),
            (116, 9, 141, 32),
            (545, 6, 592, 33),
            (600, 9, 646, 32),
            (677, 9, 703, 32),
            (898, 9, 992, 32),
            (8, 44, 163, 64),
            (219, 44, 240, 64),
            (468, 44, 490, 64),
            (606, 44, 697, 64),
            (703, 44, 802, 64),
            (809, 44, 833, 64),
            (334, 138, 352, 434),
            (1, 72, 184, 634),
        ],
        "menus": [(188, 72, 381, 117)],
    },
}


def set_of(parts):
    """the id of the starting point with exactly these parts, "" when there is none"""
    return next((name for name, _, its_parts in SETS if its_parts == parts), "")


def picture_of(parts):
    """which preview shows these parts"""
    if "panels" not in parts:
        return "look"
    return "all" if "menus" in parts else "panels"


def follow(part, parts):
    """after the user switched this part on or off: what calls our scripts cannot be there without
    them. Returns (the parts that are on now, None or a message about what else changed). Messages
    are as in meaning()"""
    names = {option: name for option, name, _ in PARTS}
    need_scripts = [option for option in names if option in I.SCRIPTED]
    if part in need_scripts and part in parts and "panels" not in parts:
        text = f"{names[part]} need its scripts to work."
        return parts | {"panels"}, (True, "Also switched on: Buttons and panels", text)
    lost = [option for option in need_scripts if option in parts]
    if part == "panels" and part not in parts and lost:
        title = "Also switched off: " + ", ".join(names[option] for option in lost)
        text = "They need the scripts of Buttons and panels. Yours stay as they are."
        return parts - set(lost), (True, title, text)
    return parts, None


def about_keys(logic):
    """the message after the user chose this version of Logic"""
    other = next(version for version in I.CLASSIC_KEY_MAPS if version != logic)
    differ = "Undo History and the zoom of single tracks"
    return False, f"Keys as in Logic {logic}", f"Only six differ from Logic {other}: {differ}."


def meaning(parts, look):
    """what this choice means in this look: (is it a warning, a title, a text)"""
    if "panels" not in parts:
        text = (
            f"{LIBRARY[look]}, Inspector, Smart Controls, the lists, the menus and the freeze "
            "button need scripts, so they are left out. All other buttons work, but they do not "
            "light up when something is on."
        )
        return True, "Part of the control bar disappears", text
    names = {"keys": "keys", "mouse": "mouse actions", "menus": "menus", "prefs": "settings"}
    replaced = [name for part, name in names.items() if part in parts]
    kept = [name for part, name in names.items() if part not in parts]
    keeps = f"Your own {in_words(kept)} stay as they are." if kept else ""
    if not replaced:
        return False, "REAPER works as you know it", f"All buttons and panels work. {keeps}"
    title = "All buttons and panels work" if kept else "REAPER works like Logic"
    text = (
        f"The {in_words(replaced)} of Logic replace yours. "
        f"Yours come back when you remove ReaPertino. {keeps}"
    )
    return False, title, text.strip()


def in_words(names):
    """a, b and c"""
    if len(names) == 1:
        return names[0]
    return ", ".join(names[:-1]) + " and " + names[-1]
