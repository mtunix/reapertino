"""Pictures of REAPER's toolbars (toolbar_*), of the buttons in its windows (gen_*: MIDI editor, media explorer, routing, item properties)
and of the track list in the piano roll (table_*). They look like the row of buttons above Logic's tracks.

These are the buttons that REAPER brings along. The toolbars of ReaPertino get theirs from menus/build.py, which uses plate(), button()
and the colours at the top from here. The icons are in icons.py."""

from kit import WHITE, darken, draw_mode, lighten, mix, shade
from parts import icons

CELL = 30  # width and height of a toolbar button
S = CELL  # its name in menus/build.py
# Top and bottom edge of the plate in it. Logic has 21 px, with 22 the icons stand on whole pixels
TOP, BOTTOM = 4, 26

INK = (238, 238, 238)  # icons
INK_ON_LIGHT = (30, 28, 8)  # icons on yellow

# plates of buttons that are on
BLUE = (39, 110, 184)
GREEN = (38, 140, 58)
AMBER = (178, 136, 40)
YELLOW = (196, 174, 34)
PURPLE = (126, 47, 174)
RED = (196, 44, 40)
GREY = (255, 255, 255, 150)

# Plates of buttons that are off: normal, mouse over. Translucent white, so they fit any background. REAPER applies the opacity twice:
# 114 gives #474747 -> #5A5A5A
PLATE = ((255, 255, 255, 114), (255, 255, 255, 134))
PLATE13 = ((255, 255, 255, 89), (255, 255, 255, 112))  # Logic 13: #363636
# between two buttons of a group in Logic 13 and in Logic 11
LINE13 = (255, 255, 255, 122)
LINE = (0, 0, 0, 20)

INK_ON_COLOUR = (28, 28, 24)  # letters of the buttons in windows, on a light colour


def faces(variant):
    return PLATE13 if variant == "dark13" else PLATE


def build(c):
    toolbar_buttons(c)  # toolbar_<name>, toolbar_blank
    explorer_buttons(c)  # toolbar_ex_*, toolbar_dock_*
    ripple_buttons(c)  # toolbar_ripple_*
    toolbar_colours(c)
    # in windows
    transport_buttons(c)  # gen_play, gen_stop, ...
    track_buttons(c)  # gen_mute_*, gen_solo_*, gen_phase_*, gen_io, ...
    automation_buttons(c)  # gen_env*
    arrow_buttons(c)  # gen_back*, gen_forward*, gen_up*, gen_down*, gen_refresh*
    sliders(c)  # gen_vol*, gen_pan*
    knob(c)  # gen_knob_bg_small
    # track list of the piano roll
    list_letters(c)  # table_mute_*, table_solo_*, table_recarm_*
    list_arrows(c)  # table_expand_*, table_sub_expand_*
    list_icons(c)  # table_visible_*, table_locked_*, table_target_*, table_remove_*


# ---------------- One toolbar button (also for menus/build.py) ----------------


def plate(pen, state, w=CELL, pos="s", on=BLUE, force_on=False, face=PLATE):
    """Draws the plate of a button and returns its colour.

    state     0 normal, 1 mouse over, 2 on or pressed
    w         width
    pos       its place in a group: "l" left, "m" middle, "r" right, "s" a single button
    on        colour when it is on
    force_on  it is on in all three states
    face      colours of the states 0 and 1, see faces()"""
    lit = state == 2 or force_on
    if not lit:
        colour = face[state]
    elif state == 1 and len(on) == 3:
        colour = lighten(on, 0.12)
    else:
        colour = on

    logic13 = face is PLATE13
    round_left = pos in "sl"
    round_right = pos in "sr"
    corners = (round_left, round_right, round_right, round_left)
    if logic13 and lit:  # a pill of its own within the group
        corners = (True, True, True, True)

    x0 = 1 if round_left else 0
    x1 = w - 1 if round_right else w
    pen.rect(x0, TOP, x1, BOTTOM, colour, 5 if any(corners) else 0, corners=corners)
    if pos in "mr" and not lit:
        if logic13:
            pen.rect(0, 10, 1, 20, LINE13)
        else:
            pen.rect(0, TOP, 1, BOTTOM, LINE)
    return colour


def button(
    pen, state, name, pos="s", on=BLUE, w=CELL, ink=None, force_on=False, size=16, face=PLATE
):
    """a plate with the icon `name` from icons.py, `size` large"""
    colour = plate(pen, state, w, pos, on, force_on, face)
    if ink is None:
        lit = state == 2 or force_on
        ink = INK_ON_LIGHT if lit and on == YELLOW else INK
    # at the ends of a group the plate is one pixel narrower
    move = {"l": 1, "r": -1}.get(pos, 0)
    icons.draw(pen, name, (w - size) / 2 + move, (CELL - size) / 2, ink, size, colour)


# ---------------- Toolbars ----------------

# name in REAPER: icon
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
# buttons with two pictures, on and off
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


def picture(c, name, icon, face, on=None, force_on=False):
    on = on or c.p["tb_on"]

    def draw(pen, state, width):
        button(pen, state, icon, on=on, w=width, force_on=force_on, face=face)

    c.toolbar_states(f"toolbar_{name}.png", CELL, CELL, draw)


def toggle(c, name, icon, face, on=None):
    picture(c, name + "_off", icon, face, on)
    picture(c, name + "_on", icon, face, on, force_on=True)


def toolbar_buttons(c):
    face = faces(c.variant)

    def draw_blank(pen, state, width):
        """REAPER draws it under every button, so it is empty, except for text buttons that are switched on"""
        if state == 2:
            pen.rect(2, TOP + 1, width - 2, BOTTOM - 1, (255, 255, 255, 130), 4)

    c.toolbar_states("toolbar_blank.png", CELL, CELL, draw_blank)
    for name, icon in BUILTIN.items():
        picture(c, name, icon, face)
    for name, icon in TOGGLE.items():
        toggle(c, name, icon, face, PURPLE if name == "metro" else None)


def explorer_buttons(c):
    """REAPER applies the opacity only once in the media explorer, so these plates are opaque"""
    colour = window_button(c)
    face = (colour, lighten(colour, 0.14))
    picture(c, "ex_insert_open", "insert", face)
    for name, icon in EXPLORER.items():
        toggle(c, "ex_" + name, icon, face)
    toggle(c, "dock", "dock", face)


def ripple_buttons(c):
    """off, one track, all tracks"""
    face = faces(c.variant)
    picture(c, "ripple_off", "ripple", face, BLUE)  # pressed; not the colour of the palette
    picture(c, "ripple_one", "ripple", face, force_on=True)
    picture(c, "ripple_all", "ripple", face, AMBER, force_on=True)


def toolbar_colours(c):
    c.color("col_toolbar_text", INK)
    c.color("col_toolbar_text_on", WHITE)
    c.color("col_toolbar_frame", c.p["tb"])
    c.color("toolbararmed_color", RED)
    c.raw("toolbararmed_drawmode", draw_mode(0.55))


# ---------------- Buttons in windows ----------------


def window_button(c):
    """colour of a button in dialogs and in the bar of the piano roll, as light as those beside it"""
    return (92, 92, 94) if c.variant == "classic" else (56, 56, 56)


def small_button(c, name, icon=None, text=None, ink=INK, fill=None, size=20):
    """an opaque button of size x size, with an icon or a text"""
    fill = fill or window_button(c)
    icon_size = 14

    def draw(pen, scale, state):
        colour = shade(fill, state, 0.14, 0.2)
        pen.rect(1, 1, size - 1, size - 1, colour, 4)
        if icon:
            corner = (size - icon_size) / 2
            icons.draw(pen, icon, corner, corner, ink, icon_size, colour)
        if text:
            pen.text(size / 2, size / 2 + 0.1, text, 11 if len(text) == 1 else 8.6, ink)

    c.states(f"gen_{name}.png", size, size, draw)


def transport_buttons(c):
    green = c.p["bar_play"]

    def button(name, icon, **colours):
        small_button(c, name, icon, size=24, **colours)

    button("home", "rew")
    button("end", "fwd")
    button("stop", "stop")
    button("play", "play")
    button("play_on", "play", fill=green)
    button("pause", "pause")
    button("pause_on", "pause", fill=mix(green, (120, 120, 120), 0.35))
    button("repeat_off", "cycle")
    button("repeat_on", "cycle", ink=(40, 30, 8), fill=c.p["cycle"])


def track_buttons(c):
    p = c.p
    small_button(c, "mute_off", text="M")
    small_button(c, "mute_on", text="M", ink=INK_ON_COLOUR, fill=p["mute"])
    small_button(c, "solo_off", text="S")
    small_button(c, "solo_on", text="S", ink=INK_ON_COLOUR, fill=p["solo"])
    small_button(c, "mono", "mono", ink=INK_ON_COLOUR, fill=p["input"])
    small_button(c, "stereo", "stereo")
    small_button(c, "phase_norm", "phase")
    small_button(c, "phase_inv", "phase", fill=p["accent"])
    small_button(c, "io", "route")
    small_button(c, "midi_off", "midi")
    small_button(c, "midi_on", "midi", fill=p["bar_play"])


def automation_buttons(c):
    p = c.p
    small_button(c, "env", text="T")
    small_button(c, "env_read", text="R", fill=p["slot_read"])
    small_button(c, "env_touch", text="T", ink=INK_ON_COLOUR, fill=p["solo"])
    small_button(c, "env_latch", text="L", ink=INK_ON_COLOUR, fill=p["input"])
    small_button(c, "env_write", text="W", fill=p["rec"])
    small_button(c, "env_preview", text="P", fill=p["accent"])


def arrow_buttons(c):
    blue = c.p["tb_on"]
    for ending in ("", "_dark"):
        small_button(c, "back" + ending, "left")
        small_button(c, "back_on" + ending, "left", fill=blue)
        small_button(c, "forward" + ending, "right")
        small_button(c, "forward_on" + ending, "right", fill=blue)
        small_button(c, "up" + ending, "up")
        small_button(c, "refresh" + ending, "refresh")
    for direction in ("up", "down"):
        small_button(c, direction + "_arrow", direction)
        small_button(c, direction + "_arrow_on", direction, fill=blue)


def sliders(c):
    well = (24, 24, 24)

    def draw_groove(pen, scale):
        pen.rect(0, 8, 22, 12, well, 2)

    def draw_groove_vertical(pen, scale):
        pen.rect(8, 0, 12, 22, well, 2)

    c.img("gen_volbg_horz.png", 22, 20, draw_groove, nine=(10, 9, 10, 9))
    c.img("gen_panbg_horz.png", 22, 20, draw_groove, nine=(10, 9, 10, 9))
    c.img("gen_volbg_vert.png", 20, 22, draw_groove_vertical, nine=(9, 10, 9, 10))

    # Logic 13 has a light pill of 16 x 12.5, Logic 11 a round thumb
    def draw_round(pen, scale):
        pen.oval(1, 1, 15, 15, (20, 20, 20))
        pen.oval(1.8, 1.8, 14.2, 14.2, (200, 200, 200))

    def draw_pill(pen, scale):
        pen.rect(0, 1.9, 16, 14.1, (223, 223, 223), 6.1)

    def draw_pill_vertical(pen, scale):
        pen.rect(1.9, 0, 14.1, 16, (223, 223, 223), 6.1)

    logic13 = c.variant == "dark13"
    c.img("gen_volthumb_horz.png", 16, 16, draw_pill if logic13 else draw_round)
    c.img("gen_panthumb_horz.png", 16, 16, draw_pill if logic13 else draw_round)
    c.img("gen_volthumb_vert.png", 16, 16, draw_pill_vertical if logic13 else draw_round)


def knob(c):
    colour = c.p["knob"]
    if c.variant == "dark13":
        colour = mix(colour, (112, 112, 112), 0.75)

    def draw(pen, scale):
        pen.oval(0, 1, 16, 17, (20, 20, 20))
        pen.oval(0.8, 1.8, 15.2, 16.2, colour)

    c.img("gen_knob_bg_small.png", 16, 18, draw, nine=(1, 1, 1, 1))


# ---------------- Track list of the piano roll ----------------
# The cells of this list touch each other, so every plate leaves a gap.


def list_shade(colour, state):
    return shade(colour, state, 0.22, 0.14)


def list_letters(c):
    p = c.p

    def cell(name, letter, fill, ink):
        def draw(pen, scale, state):
            pen.rect(1, 1, 15, 15, list_shade(fill, state), 3)
            pen.text(8, 8.1, letter, 10, ink)

        c.states(f"table_{name}.png", 16, 16, draw)

    cell("mute_on", "M", p["mute"], WHITE)
    cell("solo_on", "S", p["solo"], INK_ON_COLOUR)
    cell("recarm_on", "R", p["rec"], WHITE)
    for name, letter in (("mute_off", "M"), ("solo_off", "S"), ("recarm_off", "R")):
        cell(name, letter, p["button"], (214, 214, 214))


def list_arrows(c):
    """closed and open"""

    def cell(name, points, ink):
        def draw(pen, scale, state):
            icons.ln(pen, points, list_shade(ink, state), 1.6)

        c.states(f"table_{name}.png", 16, 16, draw)

    right = [(6.2, 4.2), (10, 8), (6.2, 11.8)]
    down = [(4.2, 6.2), (8, 10), (11.8, 6.2)]
    for start, ink in (("", INK), ("sub_", (176, 176, 178))):
        cell(start + "expand_off", right, ink)
        cell(start + "expand_on", down, ink)


def list_icons(c):
    p = c.p
    background = darken(p["panel"], 0.2)
    grey = p["button"]
    faint = mix(grey, WHITE, 0.12)
    blue = lighten(p["accent"], 0.15)
    red = p["rec"]

    def cell(name, icon, ink, crossed_out=False):
        def draw(pen, scale, state):
            icons.draw(pen, icon, 1.5, 1.5, list_shade(ink, state), 13, background)
            if crossed_out:
                icons.ln(pen, [(9.4, 9.4), (14, 14)], list_shade(red, state), 1.7)
                icons.ln(pen, [(14, 9.4), (9.4, 14)], list_shade(red, state), 1.7)

        c.states(f"table_{name}.png", 16, 16, draw)

    cell("visible_on", "eye", INK)
    cell("visible_partial", "eye", mix(grey, INK, 0.45))
    cell("visible_off", "eye", faint)
    cell("locked_off", "unlock", blue)
    cell("locked_partial", "unlock", mix(grey, blue, 0.5))
    cell("locked_on", "lock", faint)
    cell("target_on", "target", blue)
    cell("target_off", "target", faint)
    cell("target_invalid", "target", faint, crossed_out=True)
    cell("remove_on", "cross", lighten(red, 0.12))
    cell("remove_off", "cross", faint)
