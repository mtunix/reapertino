#!/usr/bin/env python3
"""Colours of menus and dialogs on Linux, where REAPER draws them itself (its library SWELL):

  python3 swell/build.py   ->  dist/libSwell-classic.colortheme, dist/libSwell-dark13.colortheme

REAPER reads the file as `libSwell-user.colortheme` in its resource folder, once at start. The file
replaces REAPER's own one completely, so sizes and fonts are in it too.

To change a colour, change it in LOOKS. entries() says which part of a window gets which colour.
"""

import os
import sys

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, ROOT + "/theme")

from kit import Ctx, darken, lighten, mix  # noqa: E402

# ---------------- Settings ----------------

# like the rest of the look; REAPER brings it along in its Plugins folder. If it is missing, REAPER
# takes another font
FONT = os.environ.get("REAPERTINO_UI_FONT", "Inter")
# as wide as REAPER's own Liberation Sans at 13 (the median of its texts is 1.6 % narrower), so
# labels fit
FONT_SIZE = 12

SIZES = f"""default_font_face {FONT}
default_font_size {FONT_SIZE}
menubar_height 17
menubar_font_size 12
menubar_spacing_width 8
menubar_margin_width 6
scrollbar_width 11
scrollbar_min_thumb_height 20
combo_height 20
"""

WHITE = (255, 255, 255)
BLACK = (0, 0, 0)


def grey(level):
    return (level, level, level)


# Dark 13: Logic 13, sampled from the pictures of its settings, "Bounce in Place", list editors and
# menus in Apple's guide. Classic: Logic 11 has no such pictures there, so it has the same order of
# lightness on its lighter grey
LOOKS = {
    "dark13": {
        # windows
        "window": grey(37),
        "line": grey(53),
        "text": grey(222),
        "weak text": grey(124),
        "button": grey(53),
        "check box": grey(58),
        "field": grey(23),
        "disabled field": grey(31),
        "selected text": (63, 99, 140),
        "check mark": (0, 122, 255),  # also a selected entry of a menu
        "tab edge": grey(72),
        # three pixels around the part that has the keys. SWELL mixes it 3:1 with what is below,
        # that gives Logic's #276691
        "focus ring": (42, 126, 183),
        # sliders and scroll bars
        "slider groove": grey(24),
        "slider knob": grey(223),
        "scroll bar": grey(112),
        # lists and trees
        "list": grey(23),
        "list header": grey(32),
        "list header line": grey(56),
        "list header text": grey(170),
        "selected row": (0, 60, 100),
        "selected row, keys elsewhere": (0, 46, 76),
        "selected tree entry": (0, 104, 180),
        # menus
        "menu": grey(61),
        "menu line": grey(88),
        "menu weak text": grey(128),
        "menu bar text": grey(230),
        "menu bar weak text": WHITE,  # mixed into the menu bar, see entries()
        "menu bar open": grey(75),
    },
    "classic": {
        # windows
        "window": grey(62),
        "line": grey(80),
        "text": grey(232),
        "weak text": grey(162),
        "button": grey(87),
        "check box": grey(98),
        "field": grey(41),
        "disabled field": grey(56),
        "selected text": (62, 110, 168),
        "check mark": (38, 104, 176),
        "tab edge": grey(100),
        "focus ring": (70, 130, 196),
        # sliders and scroll bars
        "slider groove": grey(36),
        "slider knob": grey(200),
        "scroll bar": grey(124),
        # lists and trees
        "list": grey(47),
        "list header": grey(66),
        "list header line": grey(88),
        "list header text": grey(210),
        "selected row": (38, 104, 176),
        "selected row, keys elsewhere": (38, 72, 110),
        "selected tree entry": (38, 104, 176),
        # menus
        "menu": grey(56),
        "menu line": grey(84),
        "menu weak text": grey(136),
        "menu bar text": grey(30),
        "menu bar weak text": BLACK,
        "menu bar open": (38, 104, 176),
    },
}

# ---------------- The file ----------------


def entries(variant):
    """[(SWELL's name, colour)] in the order of the file. A text without a colour is a comment"""
    look = LOOKS[variant]
    menu_bar = Ctx(variant).p["bar"]  # of the palette of the theme
    window, line = look["window"], look["line"]
    text, weak = look["text"], look["weak text"]
    button, field = look["button"], look["field"]
    button_edge = lighten(button, 0.05)
    accent = look["check mark"]
    menu = look["menu"]
    a_list = look["list"]
    header = look["list header"]
    return [
        ("window", None),
        ("_3dface", window),
        ("_3dshadow", line),
        ("_3dhilight", line),
        ("_3ddkshadow", darken(window, 0.6)),
        #
        ("button: flat, as in Logic. shadow and hilight are also the edge of a check box", None),
        ("button_bg", button),
        ("button_text", text),
        ("button_text_disabled", weak),
        ("button_shadow", button_edge),
        ("button_hilight", button_edge),
        #
        (
            "check boxes, radio buttons. fg is the cross, and the ring and the dot of a radio button",
            None,
        ),
        ("checkbox_text", text),
        ("checkbox_text_disabled", weak),
        ("checkbox_fg", WHITE),
        ("checkbox_inter", accent),
        ("checkbox_bg", look["check box"]),
        #
        ("scroll bars", None),
        ("scrollbar", look["scroll bar"]),
        ("scrollbar_fg", look["scroll bar"]),
        ("scrollbar_bg", a_list),
        #
        ("edit fields", None),
        ("edit_cursor", WHITE),
        ("edit_bg", field),
        ("edit_bg_disabled", look["disabled field"]),
        ("edit_text", text),
        ("edit_text_disabled", weak),
        ("edit_bg_sel", look["selected text"]),
        ("edit_text_sel", WHITE),
        ("edit_hilight", line),
        ("edit_shadow", line),
        #
        ("tool tips", None),
        ("info_bk", menu),
        ("info_text", text),
        #
        (
            "menus. hilight is the frame and the upper line of a separator, shadow its lower line: "
            "only one, as in Logic",
            None,
        ),
        ("menu_bg", menu),
        ("menu_shadow", menu),
        ("menu_hilight", look["menu line"]),
        ("menu_text", grey(228)),
        ("menu_text_disabled", look["menu weak text"]),
        ("menu_bg_sel", accent),
        ("menu_text_sel", WHITE),
        ("menu_scroll", lighten(menu, 0.3)),
        ("menu_scroll_arrow", WHITE),
        ("menu_submenu_arrow", text),
        ("menu_submenu_arrow_sel", WHITE),
        #
        (
            "menu bar: continues the control bar, like the title bar in Logic. The open menu has a "
            "grey field, as on a Mac",
            None,
        ),
        ("menubar_bg", menu_bar),
        ("menubar_text", look["menu bar text"]),
        ("menubar_text_disabled", mix(menu_bar, look["menu bar weak text"], 0.47)),
        ("menubar_bg_sel", look["menu bar open"]),
        ("menubar_text_sel", WHITE),
        #
        ("sliders, progress", None),
        ("trackbar_track", look["slider groove"]),
        ("trackbar_mark", weak),
        ("trackbar_knob", look["slider knob"]),
        ("progress", accent),
        #
        ("labels, combo boxes. bg2 is the field of a box that takes text", None),
        ("label_text", text),
        ("label_text_disabled", weak),
        ("combo_text", text),
        ("combo_text_disabled", weak),
        ("combo_bg", button),
        ("combo_bg2", field),
        ("combo_shadow", button_edge),
        ("combo_hilight", button_edge),
        ("combo_arrow", text),
        ("combo_arrow_press", WHITE),
        #
        ("lists", None),
        ("listview_bg", a_list),
        ("listview_bg_sel", look["selected row"]),
        ("listview_text", text),
        ("listview_text_sel", WHITE),
        ("listview_bg_sel_inactive", look["selected row, keys elsewhere"]),
        ("listview_text_sel_inactive", WHITE),
        ("listview_grid", lighten(a_list, 0.045)),
        ("listview_shadow", line),
        ("listview_hilight", line),
        ("listview_hdr_arrow", text),
        ("listview_hdr_shadow", look["list header line"]),
        ("listview_hdr_hilight", header),
        ("listview_hdr_bg", header),
        ("listview_hdr_text", look["list header text"]),
        #
        ("trees", None),
        ("treeview_text", text),
        ("treeview_bg", a_list),
        ("treeview_bg_sel", look["selected tree entry"]),
        ("treeview_text_sel", WHITE),
        ("treeview_bg_sel_inactive", look["selected row, keys elsewhere"]),
        ("treeview_text_sel_inactive", WHITE),
        ("treeview_arrow", look["list header text"]),
        ("treeview_shadow", line),
        ("treeview_hilight", line),
        #
        ("tabs, groups, focus", None),
        ("tab_shadow", look["tab edge"]),
        ("tab_hilight", look["tab edge"]),
        ("tab_text", text),
        ("focusrect", accent),
        ("group_text", text),
        ("group_shadow", window),
        ("group_hilight", lighten(line, 0.06)),
        ("focus_hilight", look["focus ring"]),
    ]


table = entries  # the name that the tests use


def file_text(variant):
    lines = [f"; ReaPertino for REAPER, variant {variant}. Generated by swell/build.py\n", SIZES]
    for name, colour in entries(variant):
        if colour is None:
            lines.append(f"; {name}\n")
        else:
            lines.append(f"{name} #%02X%02X%02X\n" % tuple(colour))
    return "".join(lines)


# ---------------- Checks ----------------

# (text, what is behind it)
READABLE = [
    ("button_text", "button_bg"),
    ("button_text", "_3dface"),
    ("checkbox_text", "_3dface"),
    ("edit_text", "edit_bg"),
    ("edit_text_sel", "edit_bg_sel"),
    ("info_text", "info_bk"),
    ("menu_text", "menu_bg"),
    ("menubar_text", "menubar_bg"),
    ("combo_text", "combo_bg"),
    ("listview_text", "listview_bg"),
    ("listview_text_sel", "listview_bg_sel"),
    ("listview_text_sel_inactive", "listview_bg_sel_inactive"),
    ("listview_hdr_text", "listview_hdr_bg"),
    ("treeview_text", "treeview_bg"),
    ("treeview_text_sel", "treeview_bg_sel"),
    ("tab_text", "_3dface"),
    ("group_text", "_3dface"),
]
# disabled texts, and short ones on a strong colour
VISIBLE = [
    ("menu_text_sel", "menu_bg_sel"),
    ("button_text_disabled", "button_bg"),
    ("edit_text_disabled", "edit_bg_disabled"),
    ("menu_text_disabled", "menu_bg"),
    ("label_text_disabled", "_3dface"),
    ("menubar_text_disabled", "menubar_bg"),
]
READABLE_CONTRAST = 4.5
VISIBLE_CONTRAST = 2.6


def contrast(colour, other):
    """1 to 21, as the web guidelines (WCAG 2) count it"""

    def luminance(rgb):
        parts = []
        for level in rgb:
            part = level / 255
            parts.append(part / 12.92 if part <= 0.03928 else ((part + 0.055) / 1.055) ** 2.4)
        return 0.2126 * parts[0] + 0.7152 * parts[1] + 0.0722 * parts[2]

    darker, lighter = sorted((luminance(colour), luminance(other)))
    return (lighter + 0.05) / (darker + 0.05)


def swell_library():
    """the bytes of REAPER's own library, None without a REAPER"""
    folder = os.path.expanduser(os.environ.get("REAPER_DIR") or "~/.local/opt/REAPER")
    if not os.path.exists(folder + "/libSwell.so"):
        return None
    with open(folder + "/libSwell.so", "rb") as f:
        return f.read()


def check(variant, library):
    """REAPER knows all names, and people can read all texts"""
    colours = {name: colour for name, colour in entries(variant) if colour}
    if library:
        unknown = [name for name in colours if b"\0" + name.encode() + b"\0" not in library]
        assert not unknown, unknown
    for least, pairs in ((READABLE_CONTRAST, READABLE), (VISIBLE_CONTRAST, VISIBLE)):
        for text, back in pairs:
            found = contrast(colours[text], colours[back])
            assert found >= least, (variant, text, back, round(found, 2))


def main(out=ROOT + "/dist"):
    os.makedirs(out, exist_ok=True)
    library = swell_library()
    for variant in ("classic", "dark13"):
        check(variant, library)
        path = f"{out}/libSwell-{variant}.colortheme"
        with open(path, "w") as f:
            f.write(file_text(variant))
        print(path)


if __name__ == "__main__":
    main(*sys.argv[1:2])
