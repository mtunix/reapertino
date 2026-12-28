"""Toolbars and the generic buttons in REAPER's windows (gen_*: MIDI editor, media explorer, routing, item properties). Flat buttons in the look of Logic's menu bar row. The plates are half transparent white, so they fit both variants and any background.
Images here are the built-in toolbar icons of REAPER; the own toolbars get theirs from menus/build.py with the same functions."""

from kit import lighten, darken, mix
from parts import icons

# cell size, top and bottom edge of the plate. Logic has 21 px; with 22 the icons stand on whole
# pixels
S = 30
TOP, BOT = 4, 26
INK = (238, 238, 238)
BLUE = (39, 110, 184)
GREEN = (38, 140, 58)
AMBER = (178, 136, 40)
YELLOW = (196, 174, 34)
PURPLE = (126, 47, 174)
RED = (196, 44, 40)
GREY = (255, 255, 255, 150)
# normal, mouse over. REAPER applies the alpha twice: 114 gives #474747 -> #5A5A5A
PLATE = ((255, 255, 255, 114), (255, 255, 255, 134))
PLATE13 = ((255, 255, 255, 89), (255, 255, 255, 112))  # Logic 13: #363636


def faces(variant):
    return PLATE13 if variant == "dark13" else PLATE


LINE = (255, 255, 255, 122)  # between two buttons of a group in Logic 13


def plate(d, i, w=S, pos="s", on=BLUE, force_on=False, face=PLATE):
    """button plate, state i (0 normal, 1 mouse over, 2 on or pressed). pos: s single, l/m/r left, middle, right part of a group. face: colours of the states 0 and 1"""
    x0 = 1 if pos in "sl" else 0
    x1 = w - 1 if pos in "sr" else w
    lit = i == 2 or force_on
    f = (on if i != 1 else lighten(on, 0.12) if len(on) == 3 else on) if lit else face[i]
    new = face is PLATE13
    c = (True,) * 4 if new and lit else (pos in "sl", pos in "sr", pos in "sr", pos in "sl")
    d.rect(x0, TOP, x1, BOT, f, 5 if any(c) else 0, corners=c)
    if pos in "mr" and not lit:
        d.rect(0, 10, 1, 20, LINE) if new else d.rect(0, TOP, 1, BOT, (0, 0, 0, 20))
    return f


def button(d, i, name, pos="s", on=BLUE, w=S, ink=None, force_on=False, size=16, face=PLATE):
    back = plate(d, i, w, pos, on, force_on, face)
    dark = (i == 2 or force_on) and on == YELLOW
    icons.draw(
        d,
        name,
        (w - size) / 2 + {"l": 1, "r": -1}.get(pos, 0),
        (S - size) / 2,
        ink or ((30, 28, 8) if dark else INK),
        size,
        back,
    )


BUILTIN = {
    "load": "folder",
    "save": "save",
    "new": "new",
    "projprop": "info",
    "undo": "undo",
    "redo": "redo",
    "revert": "undo",
    "replacemode": "pencil",
    "midi_step": "step",
    "midi_mode_piano_roll": "keys",
    "midi_mode_named_notes": "drum",
    "midi_mode_event_list": "events",
    "midi_mode_musical_notation": "score",
}
# the buttons of the media explorer: REAPER takes them from Data/toolbar_icons when the theme has none
EXPLORER = {
    "autoplay": "autoplay",
    "start_on_bar": "onbar",
    "pitch_detect": "pitch",
    "properties_for_current_media": "info",
    "tempo_match": "metro",
    "tempo_match_double": "double",
    "tempo_match_half": "half",
    "preserve_pitch_tempo_matching": "pitchlock",
}
TOGGLE = {
    "envitem": "automation",
    "filter": "filter",
    "grid": "grid",
    "group": "group",
    "lock": "lock",
    "metro": "metro",
    "midi_itemsel": "region",
    "midi_tracksel": "list",
    "quant": "quant",
    "relsnap": "relsnap",
    "snap": "snap",
    "xfade": "crossfade",
    "razor": "razor",
    "marquee_cursor_selection": "marquee",
}


def build(c):
    # face: buttons on dialogs and in the bar of the piano roll, as light as those beside them
    p = c.p
    blue = p["tb_on"]
    bar = faces(c.variant)
    face = (92, 92, 94) if c.variant == "classic" else (56, 56, 56)
    # REAPER draws toolbar_blank under every button, so it stays empty except for text buttons that are switched on
    c.states(
        "toolbar_blank.png",
        S,
        S,
        lambda d, u, i: (
            d.rect(2, TOP + 1, S - 2, BOT - 1, (255, 255, 255, 130), 4) if i == 2 else None
        ),
    )
    for n, g in BUILTIN.items():
        c.states(f"toolbar_{n}.png", S, S, lambda d, u, i, g=g: button(d, i, g, on=blue, face=bar))

    def toggle(n, g, on=blue, f=bar):
        c.states(f"toolbar_{n}_off.png", S, S, lambda d, u, i: button(d, i, g, on=on, face=f))
        c.states(
            f"toolbar_{n}_on.png",
            S,
            S,
            lambda d, u, i: button(d, i, g, on=on, force_on=True, face=f),
        )

    for n, g in TOGGLE.items():
        toggle(n, g, PURPLE if n == "metro" else blue)
    # the media explorer applies the alpha once only, so its plates are opaque
    solid = (face, lighten(face, 0.14))
    c.states(
        "toolbar_ex_insert_open.png",
        S,
        S,
        lambda d, u, i: button(d, i, "insert", on=blue, face=solid),
    )
    for n, g in EXPLORER.items():
        toggle("ex_" + n, g, f=solid)
    toggle("dock", "dock", f=solid)
    c.states("toolbar_ripple_off.png", S, S, lambda d, u, i: button(d, i, "ripple", face=bar))
    for n, on in (("one", blue), ("all", AMBER)):
        c.states(
            f"toolbar_ripple_{n}.png",
            S,
            S,
            lambda d, u, i, on=on: button(d, i, "ripple", on=on, force_on=True, face=bar),
        )
    c.color("col_toolbar_text", INK)
    c.color("col_toolbar_text_on", (255, 255, 255))
    c.color("col_toolbar_frame", p["tb"])
    c.color("toolbararmed_color", RED)
    c.raw("toolbararmed_drawmode", 0x20000 | round(0.55 * 256) << 8)

    # ---- generic images: opaque, they sit on dialogs
    def small(name, w, h, ink=INK, fill=None, icon=None, text=None, size=14):
        def f(d, u, i):
            b = fill or face
            b = [b, lighten(b, 0.14), darken(b, 0.2)][i]
            d.rect(1, 1, w - 1, h - 1, b, 4)
            if icon:
                icons.draw(d, icon, (w - size) / 2, (h - size) / 2, ink, size, b)
            if text:
                d.text(w / 2, h / 2 + 0.1, text, 11 if len(text) == 1 else 8.6, ink)

        c.states(f"gen_{name}.png", w, h, f)

    K = (28, 28, 24)
    G = p["bar_play"]
    for n, g, *x in (
        ("home", "rew"),
        ("end", "fwd"),
        ("stop", "stop"),
        ("play", "play"),
        ("play_on", "play", INK, G),
        ("pause", "pause"),
        ("pause_on", "pause", INK, mix(G, (120, 120, 120), 0.35)),
        ("repeat_off", "cycle"),
        ("repeat_on", "cycle", (40, 30, 8), p["cycle"]),
    ):
        small(n, 24, 24, *x, icon=g)
    for n, s, on, ink in (("mute", "M", p["mute"], K), ("solo", "S", p["solo"], K)):
        small(n + "_off", 20, 20, text=s)
        small(n + "_on", 20, 20, ink, on, text=s)
    small("mono", 20, 20, K, p["input"], "mono")
    small("stereo", 20, 20, icon="stereo")
    small("phase_norm", 20, 20, icon="phase")
    small("phase_inv", 20, 20, INK, p["accent"], "phase")
    small("io", 20, 20, icon="route")
    small("midi_off", 20, 20, icon="midi")
    small("midi_on", 20, 20, INK, G, "midi")
    for n, s, f in (
        ("env", "T", None),
        ("env_read", "R", p["slot_read"]),
        ("env_touch", "T", p["solo"]),
        ("env_latch", "L", p["input"]),
        ("env_write", "W", p["rec"]),
        ("env_preview", "P", p["accent"]),
    ):
        small(n, 20, 20, K if s in "TL" and f else INK, f, text=s)
    for n, g in (("back", "left"), ("forward", "right"), ("up", "up"), ("refresh", "refresh")):
        for q in ("", "_dark"):
            small(n + q, 20, 20, icon=g)
    for q in ("", "_dark"):
        small("back_on" + q, 20, 20, INK, blue, "left")
        small("forward_on" + q, 20, 20, INK, blue, "right")
    for n in ("up", "down"):
        small(n + "_arrow", 20, 20, icon=n)
        small(n + "_arrow_on", 20, 20, INK, blue, n)
    for n in ("volbg_horz", "panbg_horz"):
        c.img(
            f"gen_{n}.png",
            22,
            20,
            lambda d, u: d.rect(0, 8, 22, 12, (24, 24, 24), 2),
            (10, 9, 10, 9),
        )
    c.img(
        "gen_volbg_vert.png",
        20,
        22,
        lambda d, u: d.rect(8, 0, 12, 22, (24, 24, 24), 2),
        (9, 10, 9, 10),
    )
    # thumb: Logic 13 has a light pill of 16 x 12.5, Logic 11 a round one
    for n in ("volthumb_horz", "panthumb_horz", "volthumb_vert"):
        x, y = (0, 0) if c.variant != "dark13" else (1.9, 0) if n == "volthumb_vert" else (0, 1.9)
        c.img(
            f"gen_{n}.png",
            16,
            16,
            lambda d, u, x=x, y=y: (
                (d.oval(1, 1, 15, 15, (20, 20, 20)), d.oval(1.8, 1.8, 14.2, 14.2, (200, 200, 200)))
                if not x + y
                else d.rect(x, y, 16 - x, 16 - y, (223, 223, 223), 6.1)
            ),
        )
    k = p["knob"] if c.variant == "classic" else mix(p["knob"], (112, 112, 112), 0.75)
    c.img(
        "gen_knob_bg_small.png",
        16,
        18,
        lambda d, u: (d.oval(0, 1, 16, 17, (20, 20, 20)), d.oval(0.8, 1.8, 15.2, 16.2, k)),
        (1, 1, 1, 1),
    )
    # ---- lists with buttons: the track list of the piano roll. The cells touch each other, so every plate leaves a gap
    btn = p["button"]
    faint = mix(btn, (255, 255, 255), 0.12)
    acc = lighten(p["accent"], 0.15)

    def cell(n, draw):
        """draw(d,shade): shade changes a colour for mouse over and pressed"""
        f = (lambda x: x), (lambda x: lighten(x, 0.22)), (lambda x: darken(x, 0.14))
        c.states(f"table_{n}.png", 16, 16, lambda d, u, i: draw(d, f[i]))

    def key(n, s, fill, ink):
        cell(n, lambda d, f: (d.rect(1, 1, 15, 15, f(fill), 3), d.text(8, 8.1, s, 10, ink)))

    for n, s, on, ink in (
        ("mute", "M", p["mute"], (255, 255, 255)),
        ("solo", "S", p["solo"], K),
        ("recarm", "R", p["rec"], (255, 255, 255)),
    ):
        key(n + "_off", s, btn, (214, 214, 214))
        key(n + "_on", s, on, ink)
    for q, ink in (("", INK), ("sub_", (176, 176, 178))):
        cell(
            q + "expand_off",
            lambda d, f, ink=ink: icons.ln(d, [(6.2, 4.2), (10, 8), (6.2, 11.8)], f(ink), 1.6),
        )
        cell(
            q + "expand_on",
            lambda d, f, ink=ink: icons.ln(d, [(4.2, 6.2), (8, 10), (11.8, 6.2)], f(ink), 1.6),
        )
    cut = darken(p["panel"], 0.2)

    def icon(n, name, ink):
        cell(n, lambda d, f: icons.draw(d, name, 1.5, 1.5, f(ink), 13, cut))

    for n, name, ink in (
        ("visible_on", "eye", INK),
        ("visible_partial", "eye", mix(btn, INK, 0.45)),
        ("visible_off", "eye", faint),
        ("locked_off", "unlock", acc),
        ("locked_partial", "unlock", mix(btn, acc, 0.5)),
        ("locked_on", "lock", faint),
        ("target_on", "target", acc),
        ("target_off", "target", faint),
        ("remove_on", "cross", lighten(p["rec"], 0.12)),
        ("remove_off", "cross", faint),
    ):
        icon(n, name, ink)
    cell(
        "target_invalid",
        lambda d, f: (
            icons.draw(d, "target", 1.5, 1.5, f(faint), 13, cut),
            icons.ln(d, [(9.4, 9.4), (14, 14)], f(p["rec"]), 1.7),
            icons.ln(d, [(14, 9.4), (9.4, 14)], f(p["rec"]), 1.7),
        ),
    )
