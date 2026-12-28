#!/usr/bin/env python3
"""Colours of menus and dialogs on Linux (SWELL):  python3 swell/build.py  ->  dist/libSwell-classic.colortheme, dist/libSwell-dark13.colortheme
REAPER reads the file as `libSwell-user.colortheme` in its resource folder, once at start. The file replaces REAPER's own one completely, so sizes and fonts are in it too."""

import os, sys

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, ROOT + "/theme")
from kit import Ctx, mix, lighten, darken

# like the rest of the look; REAPER brings it along in its Plugins folder. If it is missing, REAPER
# takes another font
FACE = os.environ.get("REAPERTINO_UI_FONT", "Inter")
# as wide as REAPER's own Liberation Sans at 13 (the median of its texts is 1.6 % narrower), so
# labels fit
SIZE = 12
SIZES = f"""default_font_face {FACE}
default_font_size {SIZE}
menubar_height 17
menubar_font_size 12
menubar_spacing_width 8
menubar_margin_width 6
scrollbar_width 11
scrollbar_min_thumb_height 20
combo_height 20
"""


def table(v):
    p = Ctx(v).p
    d = v == "dark13"
    W, K = (255, 255, 255), (0, 0, 0)
    g = lambda n: (n,) * 3
    # Logic 13, sampled from the pictures of its settings, "Bounce in Place", list editors and menus
    # in Apple's guide. Logic 11 has no such pictures there: the same order of lightness on its
    # lighter grey
    if d:
        face, btn, field, off, line, box = g(37), g(53), g(23), g(31), g(53), g(58)
        text = g(222)
        dim = g(124)
        lst, hdr, hline, htext = g(23), g(32), g(56), g(170)
        menu, mline, mdim = g(61), g(88), g(128)
        groove = g(24)
        thumb = g(112)
        knob = g(223)
    else:
        face, btn, field, off, line, box = g(62), g(87), g(41), g(56), g(80), g(98)
        text = g(232)
        dim = g(162)
        lst, hdr, hline, htext = g(47), g(66), g(88), g(210)
        menu, mline, mdim = g(56), g(84), g(136)
        groove = g(36)
        thumb = g(124)
        knob = g(200)
    accent = (0, 122, 255) if d else (38, 104, 176)  # check marks, menus
    # selected row of a list, selected tab (and entry of a tree), the row while another part has the
    # keys
    row, tab, row_off = (
        ((0, 60, 100), (0, 104, 180), (0, 46, 76))
        if d
        else ((38, 104, 176), (38, 104, 176), (38, 72, 110))
    )
    marked = (63, 99, 140) if d else (62, 110, 168)  # selected text
    # three pixels around the part that has the keys. SWELL mixes it 3:1 with what is below, that
    # gives Logic's #276691
    ring = (42, 126, 183) if d else (70, 130, 196)
    return [
        ("window", None),
        ("_3dface", face),
        ("_3dshadow", line),
        ("_3dhilight", line),
        ("_3ddkshadow", darken(face, 0.6)),
        ("button: flat, as in Logic. shadow and hilight are also the edge of a check box", None),
        ("button_bg", btn),
        ("button_text", text),
        ("button_text_disabled", dim),
        ("button_shadow", lighten(btn, 0.05)),
        ("button_hilight", lighten(btn, 0.05)),
        (
            "check boxes, radio buttons. fg is the cross, and the ring and the dot of a radio button",
            None,
        ),
        ("checkbox_text", text),
        ("checkbox_text_disabled", dim),
        ("checkbox_fg", W),
        ("checkbox_inter", accent),
        ("checkbox_bg", box),
        ("scroll bars", None),
        ("scrollbar", thumb),
        ("scrollbar_fg", thumb),
        ("scrollbar_bg", lst),
        ("edit fields", None),
        ("edit_cursor", W),
        ("edit_bg", field),
        ("edit_bg_disabled", off),
        ("edit_text", text),
        ("edit_text_disabled", dim),
        ("edit_bg_sel", marked),
        ("edit_text_sel", W),
        ("edit_hilight", line),
        ("edit_shadow", line),
        ("tool tips", None),
        ("info_bk", menu),
        ("info_text", text),
        (
            "menus. hilight is the frame and the upper line of a separator, shadow its lower line: only one, as in Logic",
            None,
        ),
        ("menu_bg", menu),
        ("menu_shadow", menu),
        ("menu_hilight", mline),
        ("menu_text", (228, 228, 228)),
        ("menu_text_disabled", mdim),
        ("menu_bg_sel", accent),
        ("menu_text_sel", W),
        ("menu_scroll", lighten(menu, 0.3)),
        ("menu_scroll_arrow", W),
        ("menu_submenu_arrow", text),
        ("menu_submenu_arrow_sel", W),
        (
            "menu bar: continues the control bar, like the title bar in Logic. The open menu has a grey field, as on a Mac",
            None,
        ),
        ("menubar_bg", p["bar"]),
        ("menubar_text", (230, 230, 230) if d else (30, 30, 30)),
        ("menubar_text_disabled", mix(p["bar"], W if d else K, 0.47)),
        ("menubar_bg_sel", g(75) if d else accent),
        ("menubar_text_sel", W),
        ("sliders, progress", None),
        ("trackbar_track", groove),
        ("trackbar_mark", dim),
        ("trackbar_knob", knob),
        ("progress", accent),
        ("labels, combo boxes. bg2 is the field of a box that takes text", None),
        ("label_text", text),
        ("label_text_disabled", dim),
        ("combo_text", text),
        ("combo_text_disabled", dim),
        ("combo_bg", btn),
        ("combo_bg2", field),
        ("combo_shadow", lighten(btn, 0.05)),
        ("combo_hilight", lighten(btn, 0.05)),
        ("combo_arrow", text),
        ("combo_arrow_press", W),
        ("lists", None),
        ("listview_bg", lst),
        ("listview_bg_sel", row),
        ("listview_text", text),
        ("listview_text_sel", W),
        ("listview_bg_sel_inactive", row_off),
        ("listview_text_sel_inactive", W),
        ("listview_grid", lighten(lst, 0.045)),
        ("listview_shadow", line),
        ("listview_hilight", line),
        ("listview_hdr_arrow", text),
        ("listview_hdr_shadow", hline),
        ("listview_hdr_hilight", hdr),
        ("listview_hdr_bg", hdr),
        ("listview_hdr_text", htext),
        ("trees", None),
        ("treeview_text", text),
        ("treeview_bg", lst),
        ("treeview_bg_sel", tab),
        ("treeview_text_sel", W),
        ("treeview_bg_sel_inactive", row_off),
        ("treeview_text_sel_inactive", W),
        ("treeview_arrow", htext),
        ("treeview_shadow", line),
        ("treeview_hilight", line),
        ("tabs, groups, focus", None),
        ("tab_shadow", g(72) if d else g(100)),
        ("tab_hilight", g(72) if d else g(100)),
        ("tab_text", text),
        ("focusrect", accent),
        ("group_text", text),
        ("group_shadow", face),
        ("group_hilight", lighten(line, 0.06)),
        ("focus_hilight", ring),
    ]


def contrast(a, b):
    def l(c):
        r = [x / 255 for x in c]
        r = [x / 12.92 if x <= 0.03928 else ((x + 0.055) / 1.055) ** 2.4 for x in r]
        return 0.2126 * r[0] + 0.7152 * r[1] + 0.0722 * r[2]

    x, y = sorted((l(a), l(b)))
    return (y + 0.05) / (x + 0.05)


PAIRS = [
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
WEAK = [
    ("menu_text_sel", "menu_bg_sel"),
    ("button_text_disabled", "button_bg"),
    ("edit_text_disabled", "edit_bg_disabled"),
    ("menu_text_disabled", "menu_bg"),
    ("label_text_disabled", "_3dface"),
    ("menubar_text_disabled", "menubar_bg"),
]


def main(out=ROOT + "/dist"):
    os.makedirs(out, exist_ok=True)
    # with REAPER at hand: check that it knows all names
    lib = os.path.expanduser(os.environ.get("REAPER_DIR") or "~/.local/opt/REAPER") + "/libSwell.so"
    so = open(lib, "rb").read() if os.path.exists(lib) else None
    for v in ("classic", "dark13"):
        t = table(v)
        c = {k: x for k, x in t if x}
        bad = [k for k in c if so and b"\0" + k.encode() + b"\0" not in so]
        assert not bad, bad
        for need, pairs in ((4.5, PAIRS), (2.6, WEAK)):
            for a, b in pairs:
                assert contrast(c[a], c[b]) >= need, (v, a, b, round(contrast(c[a], c[b]), 2))
        f = f"{out}/libSwell-{v}.colortheme"
        open(f, "w").write(
            f"; ReaPertino for REAPER, variant {v}. Generated by swell/build.py\n"
            + SIZES
            + "".join(f"; {k}\n" if x is None else f"{k} #%02X%02X%02X\n" % tuple(x) for k, x in t)
        )
        print(f)


if __name__ == "__main__":
    main(*sys.argv[1:2])
