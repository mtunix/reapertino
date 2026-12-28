"""Everything that is rarely seen. Nothing here is Logic's, it only has to fit in. With this part the theme needs no file of REAPER's
own theme.

    regions             rank, time base and volume knob
    inline editor       the small MIDI editor inside a region, and the colours of notes in the score
    automation          of the whole project
    sliders             for pan, width and play rate, where a layout has no room for knobs
    monitor FX          the buttons of the monitoring plug-ins
    transport           basis of the tempo, time base
    info tiles          REAPER shows them in the track list while something is changed
    colours             keys of the .ReaperTheme file that Logic has nothing for"""

import math

import kit
from kit import (
    BLACK,
    CLEAR,
    ROUND_LEFT,
    ROUND_RIGHT,
    SCALES,
    WHITE,
    border,
    darken,
    draw_mode,
    font_file,
    hsv,
    lighten,
    mix,
    shade,
)
from parts import icons
from parts.arrange import NOTE_BORDER, NOTE_MAP_SIZE, note_hues
from PIL import Image, ImageFont

# Pictures that the theme does not have on purpose. tests/test_theme.py reads this list
UNUSED = [
    "dropdownBg_h",
    "dropdownBg_v",
    "tcp_display",
    "tcp_labelBlock_bg",
    "tcp_labelBlock_bg_sel",
    "tcp_pinned",
    "tcp_selectionDot",
    "tcp_selectionDot_sel",
    "tcp_width_knob_small-04",
    # only the layout of REAPER's own theme has them, no program part asks for them
    "track_recmode_in_ol",
    "track_recmode_off_ol",
    "track_recmode_out_ol",
    "transRateFaderBg",
    "transSectionBg",
    "unhidden",
]

DARK_INK = (20, 20, 20)


def build(c):
    for name in UNUSED:
        c.files[name + ".png"] = None
    # regions
    region_rank_and_time_base(c)  # item_rank*, item_timebase_*
    region_volume_knob(c)  # item_volknob
    stack_shadow(c)  # folder_start
    # inline editor and score
    inline_editor_buttons(c)  # midi_inline_*
    inline_editor_scrollbar(c)  # midi_inline_scroll*
    score_colours(c)  # midi_score_colormap
    # tracks and transport
    project_automation(c)  # global_*
    pan_sliders(c)  # mcp_panbg, mcp_panthumb, ... and the same with tcp
    volume_knob(c)  # tcp_vol_knob_*
    monitor_fx(c)  # monitor_fx_*
    tempo_basis(c)  # transport_basis_*, transport_tap
    time_base(c)  # transport_timebase_*
    play_rate(c)  # transport_playspeedthumb, transport_knob_bg_small
    info_tiles(c)  # tcp_infoblock_*
    empty_pictures(c)
    # colours
    colours(c)
    wiring(c)
    groups(c)
    lanes_and_pins(c)
    free_font(c)


# ---------------- Small helpers ----------------


def symmetric_shade(colour, state, amount=0.14):
    """as much lighter under the mouse as darker while pressed"""
    return shade(colour, state, amount, amount)


def ink_on(colour):
    """black or white, whichever can be read on this colour"""
    return DARK_INK if sum(colour) > 430 else WHITE


def draw_capsule(pen, x0, y0, x1, y1, colour):
    pen.rect(x0, y0, x1, y1, colour, r=(y1 - y0) / 2)


def draw_fitting_text(pen, x, y, text, size, room, ink):
    """a text that gets smaller when it is wider than room"""
    width = ImageFont.truetype(font_file(), 100).getlength(text) * size / 100
    pen.text(x, y, text, size * min(1, room / width), ink)


def draw_note(pen, x, y, ink, kind="quarter", dotted=False):
    """a single note, x, y: the middle of its head"""
    if kind == "half":
        pen.oval(x - 2.6, y - 2, x + 2.6, y + 2, None, ink, 1.2)
    else:
        pen.oval(x - 2.6, y - 2, x + 2.6, y + 2, ink)
    pen.rect(x + 1.7, y - 9.5, x + 2.7, y, ink)
    if kind == "eighth":
        icons.ln(pen, [(x + 2.3, y - 9.2), (x + 5, y - 6.6), (x + 5, y - 4)], ink, 1.1)
    if dotted:
        icons.dot(pen, x + 5.6, y + 0.6, 0.95, ink)


def draw_clock(pen, x, y, r, ink):
    icons.ring(pen, x, y, r, ink, 1.2)
    icons.ln(pen, [(x, y - r * 0.55), (x, y), (x + r * 0.45, y + r * 0.2)], ink, 1.2)


def slider_thumb(c, name, width, height, draw):
    """The thumb of a slider. Its border has another meaning than the one of kit.border(): only the two lower corners are marked."""
    for scale in SCALES:
        image = c._render(width, height, scale, lambda im, f: draw(kit.Pen(im, f)))
        framed = Image.new("RGBA", (image.width + 2, image.height + 2))
        framed.paste(image, (1, 1))
        framed.putpixel((0, framed.height - 1), kit.PINK)
        framed.putpixel((framed.width - 1, framed.height - 1), kit.PINK)
        c._put(name, scale, framed)


# ---------------- Regions ----------------


def region_button(c, name, draw_sign, fill=None):
    """a small button on a region: draw_sign(pen, ink). Without fill it is light and translucent"""
    colour = fill or (238, 238, 238)
    opacity = (170, 215, 240) if fill else (120, 190, 225)

    def draw(pen, scale, state):
        pen.rect(0, 0, 14, 14, (*colour, opacity[state]), r=3)
        draw_sign(pen, ink_on(colour))

    c.hidpi_states(name + ".png", 14, 14, draw)


def region_rank_and_time_base(c):
    p = c.p

    def draw_line(pen, ink):
        icons.ln(pen, [(4, 7), (10, 7)], ink, 1.5)

    def draw_up(pen, ink):
        icons.ln(pen, [(7, 11), (7, 5)], ink, 1.4)
        icons.head(pen, 7, 2.6, -90, ink, 3.2)

    def draw_down(pen, ink):
        icons.ln(pen, [(7, 3), (7, 9)], ink, 1.4)
        icons.head(pen, 7, 11.4, 90, ink, 3.2)

    def draw_beat(pen, ink):
        draw_note(pen, 6.2, 10.6, ink)

    def draw_time(pen, ink):
        draw_clock(pen, 7, 7, 4.3, ink)

    region_button(c, "item_rank", draw_line)
    region_button(c, "item_rank_up", draw_up, p["slot_read"])
    region_button(c, "item_rank_down", draw_down, p["rec"])
    region_button(c, "item_timebase_beat", draw_beat)
    region_button(c, "item_timebase_beat_on", draw_beat, p["accent"])
    region_button(c, "item_timebase_time", draw_time)
    region_button(c, "item_timebase_time_on", draw_time, p["accent"])


def region_volume_knob(c):
    def draw(pen, state):
        """in a box of 16 x 20"""
        colour = symmetric_shade((214, 214, 214), state, 0.25)
        pen.oval(1.5, 3.5, 14.5, 16.5, colour, (60, 60, 60, 150), 0.8)
        pen.rect(7.4, 4.6, 8.6, 9.6, (40, 40, 40))

    normal, large = [], []
    for state in range(3):
        normal.append(c._render(16, 20, 1, lambda im, f: draw(kit.Pen(im, f), state)))
        # the large picture is not twice as large: 24 x 28, so the drawing is 1.4 times as large and a little further right
        large.append(
            c._render(
                24, 28, 1, lambda im, f: draw(kit.Pen(im, f * 1.4, left=1 / 1.4 * 1.2), state)
            )
        )
    c.files["item_volknob.png"] = kit.join(normal)
    c.files["item_volknob_hidpi.png"] = kit.join(large)


def stack_shadow(c):
    def draw(pen, scale):
        pen.vgrad(0, 0, 20, 4, (0, 0, 0, 70), CLEAR)

    c.img("folder_start.png", 20, 4, draw)


# ---------------- The small MIDI editor inside a region ----------------


def inline_editor_buttons(c):
    p = c.p

    def button(name, draw_sign, fill=None):
        name = "midi_inline_" + name
        region_button(c, name, draw_sign, fill)
        c.files[f"200/{name}.png"] = c.files[f"{name}_hidpi.png"]

    def draw_curve(pen, ink):
        """an envelope with two points"""
        icons.ln(pen, [(3, 10), (6, 5), (8.6, 8.4), (11, 4)], ink, 1.2)
        icons.dot(pen, 6, 5, 1.3, ink)
        icons.dot(pen, 8.6, 8.4, 1.3, ink)

    def draw_cross(pen, ink):
        icons.ln(pen, [(4, 4), (10, 10)], ink, 1.5)
        icons.ln(pen, [(10, 4), (4, 10)], ink, 1.5)

    def lens(letter):
        def draw_lens(pen, ink):
            icons.ring(pen, 5.6, 5.6, 3, ink, 1.3)
            icons.ln(pen, [(7.9, 7.9), (10.8, 10.8)], ink, 1.5)
            if letter:
                pen.text(11, 4, letter, 6.5, ink)

        return draw_lens

    def draw_box(pen, ink):
        pen.rect(2.6, 4.8, 11.4, 9.2, ink, r=1)

    def draw_triangle(pen, ink):
        pen.poly([(4, 3), (11, 7), (4, 11)], ink)

    def draw_diamond(pen, ink):
        pen.poly([(7, 2.8), (11.2, 7), (7, 11.2), (2.8, 7)], ink)

    def draw_up_and_down(pen, ink):
        icons.head(pen, 7, 2.6, -90, ink, 3.4)
        icons.head(pen, 7, 11.4, 90, ink, 3.4)

    button("ccwithitems_off", draw_curve)
    button("ccwithitems_on", draw_curve, p["accent"])
    button("close", draw_cross)
    # which rows are hidden: none, those without a name, those without notes, ...
    button("fold_none", lens(""))
    button("fold_unnamed", lens("n"), p["cycle"])
    button("fold_unused_unnamed", lens("u"), p["input"])
    button("fold_custom_view", lens("c"), p["accent"])
    # the form of the notes
    button("noteview_rect", draw_box)
    button("noteview_triangle", draw_triangle, p["slot_read"])
    button("noteview_diamond", draw_diamond, (150, 90, 210))
    button("scroll", draw_up_and_down)


def inline_editor_scrollbar(c):
    """REAPER wants these for 100 % and 200 % only"""

    def draw_groove(pen, scale, state):
        draw_capsule(pen, 1, 0, 9, 17, (0, 0, 0, 90))

    def draw_thumb(pen, scale, state):
        pen.rect(1, 1, 13, 13, symmetric_shade((200, 200, 200), state, 0.35), r=3)

    for scale in (1, 2):
        groove = c._render_states(10, 17, scale, draw_groove, 1)
        thumb = c._render_states(14, 14, scale, draw_thumb, 3)
        c._put("midi_inline_scrollbar.png", scale, border(groove, (5, 5, 1, 8), scale))
        c._put("midi_inline_scrollthumb.png", scale, border(thumb, (4, 5, 4, 5), scale))


def score_colours(c):
    """Notes in the score: dark enough for white paper, the selected ones (lower half) brighter. The columns are explained at
    note_colours() in arrange.py"""
    image = Image.new("RGBA", NOTE_MAP_SIZE)
    for x, hue in enumerate(note_hues(lambda velocity: 250 - velocity * 250 / 127)):
        if hue is None:
            normal, selected = (30, 30, 30), c.p["accent"]
        else:
            normal, selected = hsv(hue, 0.85, 0.42), hsv(hue, 0.9, 0.78)
        for y in range(image.height):
            colour = normal if y <= NOTE_BORDER else selected
            image.putpixel((x, y), (*colour, 255))
    c.files["midi_score_colormap.png"] = image


# ---------------- Automation, sliders, knobs ----------------

LATCH = (168, 98, 232)


def automation_colours(c):
    """by the names that REAPER has for the modes. None: as grey as other buttons"""
    p = c.p
    return {
        "off": None,
        "trim": None,
        "read": p["slot_read"],
        "touch": p["cycle"],
        "latch": LATCH,
        "write": p["rec"],
        "preview": p["accent"],
        "bypass": p["rec"],
    }


def project_automation(c):
    """the button for all tracks at once"""
    grey = c.p["button"]
    for mode, colour in automation_colours(c).items():
        fill = mix(grey, colour, 0.55) if colour else grey

        def draw(pen, scale, state):
            draw_capsule(pen, 2, 8, 56, 28, symmetric_shade(fill, state))
            icons.draw(pen, "automation", 7, 11.5, WHITE, 13)
            draw_fitting_text(pen, 38, 18.4, mode.capitalize(), 10.5, 30, WHITE)

        c.states(f"global_{mode}.png", 58, 36, draw)


def pan_sliders(c):
    """pan and width as sliders, only when the layout has no room for knobs"""
    p = c.p

    def draw_groove(pen, scale):
        pen.rect(0, 2.5, 56, 7.5, p["well"], r=2.5)
        pen.rect(27.5, 1, 28.5, 9, (*p["text_dim"], 150))

    def draw_thumb(pen):
        pen.oval(1.5, 3.5, 11.5, 13.5, p["knob"], darken(p["knob"], 0.5), 0.8)

    for panel in ("mcp", "tcp"):
        for what in ("pan", "width"):
            c.img(f"{panel}_{what}bg.png", 56, 10, draw_groove, nine=(6, 1, 6, 1))
            slider_thumb(c, f"{panel}_{what}thumb.png", 13, 17, draw_thumb)


def volume_knob(c):
    """the volume of a track as a knob"""
    colour = c.p["knob"]

    def draw_plain(pen, scale):
        pen.oval(2, 2, 22, 22, colour, darken(colour, 0.5), 1)

    def draw(pen, scale, state):
        angle = math.radians(-135 + 270 * state / 24)  # 0 is up
        x, y = math.sin(angle), math.cos(angle)
        icons.dot(pen, 10, 10, 7.6, colour)
        icons.ln(pen, [(10 + 3 * x, 10 - 3 * y), (10 + 6.4 * x, 10 - 6.4 * y)], DARK_INK, 1.5)

    c.img("tcp_vol_knob_small.png", 24, 24, draw_plain, nine=(3, 3, 3, 3))
    c.vstack("tcp_vol_knob_stack.png", 20, 20, draw, 25)


# ---------------- Monitor FX and transport ----------------


def monitor_fx(c):
    """a button with the text, and beside it the power switch"""
    p = c.p
    for name, fill in (
        ("off", p["button"]),
        ("on", p["slot_fx"]),
        ("byp", mix(p["rec"], p["button"], 0.35)),
    ):

        def draw(pen, scale, state):
            pen.rect(0, 0, 60, 16, symmetric_shade(fill, state), r=5, corners=ROUND_LEFT)
            draw_fitting_text(pen, 30, 8.3, "Monitor FX", 9.5, 52, WHITE)

        def draw_power(pen, scale, state):
            pen.rect(0, 0, 16, 16, symmetric_shade(fill, state), r=5, corners=ROUND_RIGHT)
            pen.rect(0, 2, 0.8, 14, (0, 0, 0, 90))
            icons.draw(pen, "power", 3, 3, WHITE, 10)

        c.states(f"monitor_fx_{name}.png", 60, 16, draw)
        c.states(f"monitor_fx_byp_{name}.png", 16, 16, draw_power)


def tempo_basis(c):
    """The note that the tempo counts, "♩ =". Under the mouse it becomes the button "Tap" """
    p = c.p

    def button(name, kind=None, dotted=False):
        """without a kind of note it is always "Tap" """

        def draw(pen, scale, state):
            pen.rect(1, 1, 59, 19, symmetric_shade(p["lcd"], state, 0.12), r=5)
            if state or not kind:
                ink = WHITE if state else p["lcd_text"]
                draw_fitting_text(pen, 30, 10.3, "Tap", 11, 50, ink)
            else:
                draw_note(pen, 22, 14, p["lcd_text"], kind, dotted)
                pen.text(39, 10, "=", 12, p["lcd_label"])

        c.states(name + ".png", 60, 20, draw)

    for kind in ("eighth", "quarter", "half"):
        button("transport_basis_" + kind, kind)
        button(f"transport_basis_{kind}_dotted", kind, dotted=True)
    button("transport_tap")


def time_base(c):
    """a clock above a note, the active one is white"""
    p = c.p

    def button(name, clock_ink, note_ink):
        def draw(pen, scale, state):
            pen.rect(1, 4, 15, 32, symmetric_shade(p["bar_group"], state, 0.12), r=4)
            draw_clock(pen, 8, 11.5, 3.9, clock_ink)
            draw_note(pen, 7.4, 27.6, note_ink)

        c.states(name, 16, 36, draw)

    button("transport_timebase_beat.png", clock_ink=p["lcd_dim"], note_ink=WHITE)
    button("transport_timebase_time.png", clock_ink=WHITE, note_ink=p["lcd_dim"])


def play_rate(c):
    knob = c.p["knob"]

    def draw_background(pen, scale):
        pen.oval(2, 2, 34, 34, c.p["well"])

    def draw_thumb(pen):
        pen.oval(6, 6, 21, 21, knob, darken(knob, 0.5), 1)
        pen.rect(13, 7.5, 14, 13, DARK_INK)

    c.img("transport_knob_bg_small.png", 36, 36, draw_background, nine=(1, 1, 1, 1))
    slider_thumb(c, "transport_playspeedthumb.png", 27, 27, draw_thumb)


# ---------------- Info tiles of the track list ----------------


def info_tiles(c):
    """Flat capsules with a text. The colour says what it is about."""
    automation_tiles(c)
    routing_tiles(c)
    state_tiles(c)
    recording_tiles(c)
    value_tiles(c)


def info_tile(c, name, text, colour=None, draw_sign=None, strong=False):
    """strong: the tile has the full colour, else it is a dark shade of it. draw_sign(pen, ink) draws something at the left"""
    p = c.p
    if not colour:
        fill, ink = p["button"], p["text"]
    elif strong:
        fill, ink = colour, ink_on(colour)
    else:
        fill, ink = mix(p["header"], colour, 0.32), lighten(colour, 0.45)
    room_for_sign = 8 if draw_sign else 0

    def draw(pen, scale):
        pen.rect(1, 2, 59, 18, fill, r=5)
        if draw_sign:
            draw_sign(pen, ink)
        room = 52 - 2 * room_for_sign
        draw_fitting_text(pen, 30 + room_for_sign, 10.3, text, 9.5, room, ink)

    c.img(f"tcp_infoblock_{name}.png", 60, 20, draw)


def automation_tiles(c):
    colours = automation_colours(c)

    def draw_curve(pen, ink):
        icons.draw(pen, "automation", 4, 4.5, ink, 11)

    def tile(name, text, colour=None, strong=False):
        info_tile(c, "env" + name, text, colour, draw_curve, strong)

    # strong: it is written at this moment
    tile("", "Trim")
    tile("_read", "Read", colours["read"])
    tile("_touch", "Touch", colours["touch"])
    tile("_touched", "Touch", colours["touch"], strong=True)
    tile("_latch", "Latch", colours["latch"])
    tile("_latched", "Latch", colours["latch"], strong=True)
    tile("_write", "Write", colours["write"])
    tile("_preview", "Preview", colours["preview"])
    tile("_preview_latched", "Preview", colours["preview"], strong=True)


def routing_tiles(c):
    """_s: the track has sends, _r: it receives something, _dis: it does not go to the master"""
    yellow = c.p["cycle"]

    def draw_out(pen, ink):
        icons.head(pen, 13.5, 10, 0, ink, 4.5)

    def draw_in(pen, ink):
        icons.head(pen, 5.5, 10, 180, ink, 4.5)

    def draw_both(pen, ink):
        icons.head(pen, 14, 7, 0, ink, 3.4)
        icons.head(pen, 5, 13.4, 180, ink, 3.4)

    info_tile(c, "io", "Output", None, draw_out)
    info_tile(c, "io_r", "Out, Receive", None, draw_both)
    info_tile(c, "io_s", "Out, Send", None, draw_out)
    info_tile(c, "io_s_r", "Out, S, R", None, draw_both)
    info_tile(c, "io_refer_r", "Receive", None, draw_in)
    info_tile(c, "io_refer_s", "Send", None, draw_out)
    info_tile(c, "io_refer_s_r", "Send, Rec.", None, draw_both)
    info_tile(c, "io_dis", "No Output", yellow)
    info_tile(c, "io_r_dis", "Receive", yellow, draw_in)
    info_tile(c, "io_s_dis", "Send", yellow, draw_out)
    info_tile(c, "io_s_r_dis", "Send, Rec.", yellow, draw_both)


def state_tiles(c):
    p = c.p

    def draw_phase(pen, ink):
        icons.ring(pen, 9, 10, 3.6, ink, 1.2)
        icons.ln(pen, [(5.6, 13.6), (12.4, 6.4)], ink, 1.2)

    def draw_beat(pen, ink):
        draw_note(pen, 9, 14, ink)

    def draw_time(pen, ink):
        draw_clock(pen, 9.5, 10, 4, ink)

    info_tile(c, "mute", "Muted", p["mute"], strong=True)
    info_tile(c, "foldermute", "Stack Muted", p["mute"])
    info_tile(c, "automute", "Auto Mute", p["rec"], strong=True)
    info_tile(c, "notsolo", "Not Solo", p["mute"])
    info_tile(c, "solo_soloinplace", "Solo", p["solo"], strong=True)
    info_tile(c, "solo_solodefeat", "Solo Safe", p["solo"])
    info_tile(c, "hidden_override", "Hidden", p["accent"])
    info_tile(c, "pinned_override", "Pinned", p["accent"])
    info_tile(c, "phase_normal", "Phase")
    info_tile(c, "phase_invert", "Phase", p["accent"], draw_phase, strong=True)
    info_tile(c, "timebase_beat", "Beats", None, draw_beat)
    info_tile(c, "timebase_beat_on", "Beats", p["accent"], draw_beat)
    info_tile(c, "timebase_time", "Time", None, draw_time)
    info_tile(c, "timebase_time_on", "Time", p["accent"], draw_time)


def recording_tiles(c):
    def draw_dot(pen, ink):
        icons.dot(pen, 9.5, 10, 3.4, ink)

    def tile(name, text, draw_sign=draw_dot):
        info_tile(c, "recarm_" + name, text, c.p["rec"], draw_sign)

    tile("input", "Input")
    tile("midi_overdub", "Overdub")
    tile("midi_replace", "Replace")
    tile("norec", "Monitor Only", None)
    tile("output_postfade", "Output")
    tile("output_prefade", "Pre Fader")


def value_tiles(c):
    """REAPER writes a value into these. A small line shows what it is: at the top the middle of the pan, a side, or the width"""

    def tile(name, mark=None):
        def draw(pen, scale):
            pen.rect(1, 2, 59, 18, c.p["button"], r=5)
            if mark:
                pen.rect(*mark, c.p["text_dim"])

        c.img(f"tcp_infoblock_{name}bg.png", 60, 20, draw, nine=None if name else (2, 2, 2, 2))

    tile("")
    tile("vol_")
    tile("pan_", (29.5, 3.5, 30.5, 6))
    tile("panl_", (3, 5, 4.5, 15))
    tile("panr_", (55.5, 5, 57, 15))
    tile("width_", (20, 15.5, 40, 16.5))


def empty_pictures(c):
    c.empty("tcp_idxbg_sel.png", 8, 8)
    for mode in ("in", "off", "out"):
        c.empty(f"track_recmode_{mode}.png", 42, 20, 3)


# ---------------- Colours ----------------


def colours(c):
    p = c.p
    c.raw("col_nodarkmodemiscwnd", 1)
    c.color("col_buttonbg", BLACK)
    c.color("playrate_edited", p["cycle"])
    c.color("col_routingact", p["slot_read"])
    # scrollbars in the lists of plug-ins and sends
    c.raw("tcp_list_scrollbar_mode", draw_mode(0.2))
    c.raw("tcp_list_scrollbar_mouseover_mode", draw_mode(0.5))
    c.raw("mcp_list_scrollbar_mode", draw_mode(0.12))
    c.raw("mcp_list_scrollbar_mouseover_mode", draw_mode(0.5))
    c.color("tcp_list_scrollbar", p["knob"])
    c.color("tcp_list_scrollbar_mouseover", WHITE)


def wiring(c):
    """the wiring diagram of the routing window, the other half of its keys is in arrange.py"""
    p = c.p
    green, red = p["slot_read"], p["rec"]
    c.color("wiring_ticon", p["text_dim"])
    c.color("wiring_recbg", mix(p["header"], red, 0.35))
    c.color("wiring_recv", p["button"])
    c.color("wiring_send", p["button"])
    c.color("wiring_parentwire_border", p["button"])
    c.color("wiring_parentwire_master", p["text"])
    c.color("wiring_parentwire_folder", p["text_dim"])
    c.color("wiring_pin_normal", p["text_dim"])
    c.color("wiring_pin_connected", green)
    c.color("wiring_pin_disconnected", darken(p["header"], 0.3))
    c.color("wiring_horz_col", p["button"])
    c.color("wiring_sendwire", p["slot_send"])
    c.color("wiring_hwoutwire", p["cycle"])
    c.color("wiring_recinputwire", red)
    c.color("wiring_hwout", p["button"])
    c.color("wiring_activity", green)


def groups(c):
    """Track groups: 16 hues that lie far apart, then the same lighter, darker and paler. The numbers of the groups are what counts."""
    c.color("autogroup", WHITE)
    strengths = ((0.75, 0.95), (0.45, 1), (0.8, 0.62), (0.35, 0.72))  # saturation, value
    for group in range(64):
        hue = (group % 16 * 7 % 16) * 360 / 16
        c.color(f"group_{group}", hsv(hue, *strengths[group // 16]))


def lanes_and_pins(c):
    """comping, and pinned tracks that do not fit"""
    c.color("linkedlane_unsynced", c.p["input"])
    c.raw("linkedlane_unsynced_mode", draw_mode(0.6))
    c.color("pinned_track_gap_unreachable", c.p["rec"])
    c.raw("pinned_track_gap_mode", draw_mode(1))


def free_font(c):
    """number 16 of theme/rtconfig, nothing uses it yet"""
    c.font("user_font15", 29)
