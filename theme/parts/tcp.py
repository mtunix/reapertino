"""Pictures of the track list (track headers and master track). Where they stand and from which height a row is shown is written in
theme/rtconfig/5-tracks.txt, the sizes in theme/rtconfig/2-look-*.txt. The colours are in the section [track] of the palettes.

A track header has up to three rows: the name; M S R I, the volume and the pan knob; automation mode, FX, routing, phase and record
input. Below them come the slots for plug-ins, sends and parameters. Everything was measured in Apple's pictures.

Stacks: Logic 13 paints the header of a stack and a band beside its tracks in the colour of the selection, which here has a colour of
its own to tell them apart. Logic 11 has a line beside them.

Volume and level: in Logic the level runs through the middle of the volume groove, behind the round thumb. Here a script tells the
level, the layout draws it (theme/rtconfig/8b-with-scripts.txt), and the thumb is clear glass, so that it can be seen through it.

Without that script REAPER's own meter stands there. REAPER draws a meter after everything else and always opaque, also where there is no
level: whatever its pictures and colours are, it fills its place with col_vuintcol first. So the part without a level is a rail through the
groove, and there is a second thumb for it that has the colour of the rail in these rows. It looks whole where there is no level, and where
there is one it runs through the middle of the thumb.

envcp.py (automation lanes) uses the buttons, the thumb and the knob from here."""

import math

from kit import CLEAR, ROUND_LEFT, ROUND_RIGHT, WHITE, darken, lighten, mix, pixels, shade
from parts import symbols
from PIL import Image

BUTTON_HEIGHT = 17  # also the height of the volume groove
THUMB = 11  # the round thumb in automation lanes
VOLUME_THUMB = 15  # that of the volume
GLASS = (255, 255, 255, 89)  # clear glass: white with 35 %
# Where the colours of the level change, as a part of its whole length. The first two are also in theme/rtconfig/8b-with-scripts.txt
GREEN_ENDS_AT, ZERO_DB_AT, YELLOW_ENDS_AT = 0.66, 0.78, 0.92
# rows of REAPER's own meter in pixels of the screen, for each scale. The same as levelHeight in theme/rtconfig/5-tracks.txt
LEVEL_ROWS = {1: 6, 1.25: 7, 1.5: 9, 2: 12}
KNOB = 22  # the pan knob
SMALL_KNOB = 18  # in a slot
SMALL_KNOB_MARGIN = 1.5
KNOB_STATES = 49  # an odd number, so that one of them is the middle
KNOB_TURN = 143  # degrees from the middle to each end

INK_ON_YELLOW = (24, 24, 24)  # S when it is on


def look(c):
    """What differs between the two looks: the colours of the section [track] in the palette, and
    off: how strong the white of a button is that is off (normal, hover, pressed)
    frame: the frame around the arrow of a stack; Classic has a second one for selected stacks
    band: the band beside the tracks of a stack, only in Dark 13"""
    look = dict(c.track)
    look["frame"] = tuple(c.track[k] for k in ("frame", "frame_sel") if k in c.track)
    if c.variant == "dark13":
        look["off"] = (20, 40, 60)
        look["band"] = c.p["header_stack"]
    else:
        look["off"] = (23, 46, 66)
        look["band"] = None
    return look


def build(c):
    # buttons
    mute_and_solo(c)  # track_mute_*, track_solo_*, tcp_solodefeat_on
    record_arm(c)  # track_recarm_*
    monitoring(c)  # track_monitor_*
    fx(c)  # track_fx_*, and the power switch: track_fxon_*, track_fxoff_*, track_fxempty_*
    automation_mode(c)  # track_env*
    routing(c)  # track_io*
    freeze(c)  # reapertino_freeze*
    alternatives(c)  # reapertino_letter*
    phase(c)  # track_phase_*
    mono(c)  # track_mono, track_stereo
    # volume, level, pan
    volume(c)  # tcp_volthumb, reapertino_thumb_across, reapertino_pill
    level_bars(c)  # reapertino_level_*
    level_meter(c)  # meter_strip_h*, meter_*_h, meter_*_tcp
    pan_and_width(c)  # tcp_pan_knob_*, tcp_wid_knob_*
    # stacks
    stack_arrow(c)  # track_fcomp_*
    stack_role(c)  # track_folder_*
    stack_frame(c)  # reapertino_frame*, reapertino_corner
    # the rest of a header
    track_icons(c)  # reapertino_sym_*
    end_of_name(c)  # reapertino_fade*
    record_input(c)  # tcp_recinput
    master_divider(c)  # tcp_pinned_divider*
    icon_background(c)  # tcp_iconbg*
    slots(c)  # tcp_fxlist_*, tcp_fxparm_*, tcp_sendlist_*, tcp_send_knob_*
    unused(c)  # empty pictures


# ---------------- Buttons in general ----------------


def buttons(c, name, width, height, draw):
    """Three states of a button. REAPER can lay a second picture over each button (_ol). Its own theme has shadows and texts there,
    so ours is empty."""
    c.states(name + ".png", width, height, draw)
    c.empty(name + "_ol.png", width, height, 3)


def plate(c, state, fill=None, lighter=0.14, darker=0.18):
    """The colour of a button. Without fill (it is off) it is translucent white, so it fits the lighter header of a selected track, too."""
    if fill is None:
        return (*WHITE, look(c)["off"][state])
    return shade(fill, state, lighter, darker)


def text_button(
    c,
    name,
    text,
    width=18,
    corners=None,
    fill=None,
    ink=None,
    size=10.5,
    line=False,
    struck=False,
    menu=False,
):
    """A button with a text.

    corners     the round ones: ROUND_LEFT, ROUND_RIGHT, or None for all
    fill, ink   colours of the button and of the text. Without them it is a button that is off
    line        a line at the right edge, when the next button touches it
    struck      a line through the text
    menu        the two small arrows of a pop-up menu at the right"""
    colours = look(c)
    ink = ink or c.p["text"]
    height = BUTTON_HEIGHT

    def draw(pen, scale, state):
        pen.rect(0, 0, width, height, plate(c, state, fill), r=4, corners=corners)
        if line:
            pen.rect(width - 1, 4, width, height - 4, colours["sep"])
        pen.text(width / 2 - (5 if menu else 0), height / 2 + 0.3, text, size, ink)
        if struck:
            pen.line([(4, height / 2), (width - 4, height / 2)], ink, 1)
        if menu:
            menu_arrows(pen, width - 9, height / 2, mix(ink, fill or colours["well"], 0.45))

    buttons(c, name, width, height, draw)


def menu_arrows(pen, x, y, ink):
    """the two small arrows of a pop-up menu, x, y: their middle"""
    pen.line([(x - 2.4, y - 1.9), (x, y - 4.3), (x + 2.4, y - 1.9)], ink, 1.2)
    pen.line([(x - 2.4, y + 1.9), (x, y + 4.3), (x + 2.4, y + 1.9)], ink, 1.2)


def power_sign(pen, x, ink):
    """x: its middle"""
    pen.arc(x - 3.8, 4.7, x + 3.8, 12.3, -55, 235, ink, 1.2)
    pen.rect(x - 0.6, 3.9, x + 0.6, 8.4, ink)


# ---------------- M S R I ----------------


def mute_and_solo(c):
    p = c.p
    text_button(c, "track_mute_off", "M", corners=ROUND_LEFT, line=True)
    text_button(c, "track_mute_on", "M", corners=ROUND_LEFT, fill=p["mute"], ink=WHITE)
    text_button(c, "track_solo_off", "S", corners=ROUND_RIGHT)
    text_button(c, "track_solo_on", "S", corners=ROUND_RIGHT, fill=p["solo"], ink=INK_ON_YELLOW)
    # not muted when another track is solo
    safe = mix(p["solo"], p["button"], 0.45)
    text_button(c, "tcp_solodefeat_on", "S", corners=ROUND_RIGHT, fill=safe, ink=INK_ON_YELLOW)


def record_arm(c):
    """auto: armed as long as the track is selected. norec: armed, but only for monitoring"""
    red = c.p["rec"]

    def button(name, **colours):
        text_button(c, "track_recarm_" + name, "R", corners=ROUND_LEFT, **colours)

    button("off", line=True)
    button("on", fill=red, ink=WHITE)
    button("auto", line=True, ink=look(c)["red"])
    button("auto_on", fill=red, ink=WHITE)
    button("norec", fill=darken(red, 0.45), ink=(255, 170, 165))
    button("auto_norec", line=True, ink=(200, 130, 126))


def monitoring(c):
    """When it is on, only the letter changes, as in Logic. It is 2 px wide, or the colour does not show."""
    orange = look(c)["orange"]
    text_button(c, "track_monitor_off", "I", corners=ROUND_RIGHT)
    for name, ink in (("on", orange), ("auto", mix(orange, c.p["button"], 0.45))):

        def draw(pen, scale, state):
            pen.rect(0, 0, 18, BUTTON_HEIGHT, plate(c, state), r=4, corners=ROUND_RIGHT)
            pen.rect(8, 5, 10, 13, ink)

        buttons(c, "track_monitor_" + name, 18, BUTTON_HEIGHT, draw)


# ---------------- The other buttons ----------------


def fx(c):
    blue = c.track["fx"]
    dim = c.p["text_dim"]
    text_button(c, "track_fx_norm", "FX", 22, ROUND_LEFT, blue, WHITE, 9.5)
    text_button(c, "track_fx_empty", "FX", 22, ROUND_LEFT, size=9.5, line=True)
    text_button(c, "track_fx_dis", "FX", 22, ROUND_LEFT, ink=dim, size=9.5, line=True, struck=True)
    # plug-ins of the input
    text_button(c, "track_fx_in_norm", "IN FX", 34, fill=blue, ink=WHITE, size=9)
    text_button(c, "track_fx_in_empty", "IN FX", 34, size=9)

    # the power switch at the right of the FX button
    def power(name, ink, fill=None):
        def draw(pen, scale, state):
            pen.rect(0, 0, 16, BUTTON_HEIGHT, plate(c, state, fill), r=4, corners=ROUND_RIGHT)
            power_sign(pen, 8, ink)

        # REAPER has two names: for a switch beside the button, and for one below it
        buttons(c, name + "_h", 16, BUTTON_HEIGHT, draw)
        buttons(c, name + "_v", 16, BUTTON_HEIGHT, draw)

    power("track_fxon", WHITE, blue)
    power("track_fxoff", dim)
    power("track_fxempty", dim)


def automation_mode(c):
    """the same colours as in the mixer (mcp.py), taken from Apple's pictures"""
    colours = look(c)

    def button(name, text, fill=None, ink=None):
        text_button(c, "track_env" + name, text, 60, fill=fill, ink=ink, size=10, menu=True)

    button("", "Trim")
    button("_read", "Read", ink=colours["read"])
    button("_touch", "Touch", colours["touch"], WHITE)
    button("_latch", "Latch", colours["latch"], WHITE)
    button("_preview", "Preview", mix(c.p["mute"], c.p["button"], 0.3), WHITE)
    button("_write", "Write", colours["write"], WHITE)


def routing(c):
    """a dot at the left: the track receives something, at the right: it has sends. _dis: it does not go to the master"""
    p = c.p
    for dots in ("", "_r", "_s", "_s_r"):
        for ending in ("", "_dis"):

            def draw(pen, scale, state):
                pen.rect(0, 0, 28, BUTTON_HEIGHT, plate(c, state), r=4)
                pen.text(14, 8.8, "I/O", 9.5, p["text_dim"] if ending else p["text"])
                if "_r" in dots:
                    pen.oval(2.5, 2.5, 5.5, 5.5, p["play"])
                if "_s" in dots:
                    pen.oval(22.5, 2.5, 25.5, 5.5, p["accent"])
                if ending:
                    pen.line([(6, 12.5), (22, 4.5)], (255, 120, 110), 1)

            buttons(c, "track_io" + dots + ending, 28, BUTTON_HEIGHT, draw)


def draw_mouse(pen, scale, state):
    """a button that only shows the mouse, over a picture without an action"""
    if state:
        veil = (255, 255, 255, 26) if state == 1 else (0, 0, 0, 60)
        pen.rect(0, 0, 18, BUTTON_HEIGHT, veil, r=4)


def freeze(c):
    """Logic's snowflake, blue when the track is frozen with its plug-ins, as REAPER does it. REAPER has no such button: the layout
    shows a picture without an action, and over it a button that only shows the mouse."""

    def snowflake(pen, x, y, ink):
        def at(distance, angle, from_x=x, from_y=y):
            """the point in this direction, 0 is up"""
            angle = math.radians(angle)
            return from_x + distance * math.sin(angle), from_y - distance * math.cos(angle)

        for angle in range(0, 360, 60):
            pen.line([(x, y), at(6.5, angle)], ink, 1)
            fork = at(4, angle)
            for turn in (-60, 60):
                pen.line([fork, at(1.8, angle + turn, *fork)], ink, 0.7)

    def picture(name, fill, ink):
        def draw(pen, scale):
            pen.rect(0, 0, 18, BUTTON_HEIGHT, plate(c, 0, fill), r=4)
            snowflake(pen, 9, 8.5, ink)

        c.img(name, 18, BUTTON_HEIGHT, draw)

    picture("reapertino_freeze.png", None, c.p["text"])
    picture("reapertino_freeze_on.png", c.track["fx"], WHITE)
    c.states("reapertino_freeze_do.png", 18, BUTTON_HEIGHT, draw_mouse)


def alternatives(c):
    """The letter of the active track alternative in a frame, three dots for one with a name of its own. The layout puts a button on top."""

    def frame(pen):
        pen.rect(0.5, 0.5, 17.5, BUTTON_HEIGHT - 0.5, None, r=4, line=(*c.p["text"], 150), lw=1)

    def letter(name):
        def draw(pen, scale):
            frame(pen)
            pen.text(9, 8.8, name, 10.5, c.p["text"])

        c.img(f"reapertino_letter_{name.lower()}.png", 18, BUTTON_HEIGHT, draw)

    def dots(pen, scale):
        frame(pen)
        for x in (5, 9, 13):
            pen.oval(x - 1, 7.5, x + 1, 9.5, c.p["text"])

    for name in "ABCDEF":
        letter(name)
    c.img("reapertino_letter_other.png", 18, BUTTON_HEIGHT, dots)
    c.states("reapertino_letter_do.png", 18, BUTTON_HEIGHT, draw_mouse)


def phase(c):
    def button(name, fill, ink):
        def draw(pen, scale, state):
            pen.rect(0, 0, 18, BUTTON_HEIGHT, plate(c, state, fill, darker=0), r=4)
            pen.oval(5.2, 4.7, 12.8, 12.3, None, ink, 1.1)
            pen.line([(4.6, 13), (13.4, 4)], ink, 1.1)

        buttons(c, name, 18, BUTTON_HEIGHT, draw)

    button("track_phase_norm", None, c.p["text"])
    button("track_phase_inv", c.p["input"], WHITE)


def mono(c):
    """of the master"""
    text_button(c, "track_mono", "Mono", 34, fill=c.p["accent"], ink=WHITE, size=9.5)
    text_button(c, "track_stereo", "Mono", 34, size=9.5)


# ---------------- Volume, level, pan ----------------


def volume(c):
    """the groove is a picture of the layout, REAPER only moves the thumb"""
    c.img("tcp_volthumb.png", VOLUME_THUMB, BUTTON_HEIGHT, volume_thumb)
    # with --no-level install.py puts this one in its place
    c.img(
        "reapertino_thumb_across.png",
        VOLUME_THUMB,
        BUTTON_HEIGHT,
        lambda pen, scale: volume_thumb_across(c, pen, scale),
    )
    c.empty("tcp_volbg.png", 24, BUTTON_HEIGHT)
    groove(c, "reapertino_pill.png")


def groove(c, name):
    well = look(c)["well"]
    radius = BUTTON_HEIGHT / 2

    def draw(pen, scale):
        pen.rect(0, 0, 24, BUTTON_HEIGHT, well, r=radius)

    c.img(name, 24, BUTTON_HEIGHT, draw, nine=(10, 8, 10, 8))


def thumb(c, pen, scale):
    """The round thumb of a slider in the middle of a picture as high as the groove, on whole pixels of the screen: a lighter edge, and
    a dark rim that sets it off from the groove."""
    height = pixels(BUTTON_HEIGHT, scale)
    size = pixels(THUMB, scale)
    top = (height - size) // 2 / scale
    size /= scale
    colour = look(c)["thumb"]
    pen.oval(0, top, size, top + size, (0, 0, 0, 120))
    pen.oval(0.5, top + 0.5, size - 0.5, top + size - 0.5, lighten(colour, 0.16))
    pen.oval(1.1, top + 1.3, size - 1.1, top + size - 1, colour)


def volume_thumb(pen, scale):
    """As in Logic: a disc of clear glass, so that the level behind it can be seen, with a bright rim. The colours are measured in the
    picture of Apple's guide, "Set track volume levels"."""
    radius = pixels(VOLUME_THUMB, scale) / scale / 2
    middle = pixels(BUTTON_HEIGHT, scale) / scale / 2
    for inset, colour in ((0, (0, 0, 0, 90)), (0.5, (255, 255, 255, 110)), (1, GLASS)):
        pen.oval(
            inset, middle - radius + inset, 2 * radius - inset, middle + radius - inset, colour
        )


def volume_thumb_across(c, pen, scale):
    """Round, and bright at the top and at the bottom. The rows in the middle, where REAPER draws the level over it, have the colour of
    the rail, so that the rail does not cut it."""
    rail, edge = look(c)["rail"], look(c)["thumb_edge"]
    radius = pixels(VOLUME_THUMB, scale) / scale / 2
    groove_rows = pixels(BUTTON_HEIGHT, scale)
    middle = groove_rows / scale / 2
    level_top = (groove_rows - LEVEL_ROWS[scale]) // 2 / scale
    level_bottom = level_top + LEVEL_ROWS[scale] / scale
    slope = (radius - LEVEL_ROWS[scale] / scale / 2) * 0.75
    row = 1 / pen.factor
    # the rows leave fine gaps, and a level behind the thumb must not shine through
    pen.oval(0, middle - radius, 2 * radius, middle + radius, edge)
    for i in range(math.floor((middle - radius) / row), math.ceil((middle + radius) / row)):
        top = i * row
        height = top + row / 2 - middle
        half = math.sqrt(max(0, radius**2 - height**2))
        beside_level = max(0, level_top - top, top + row - level_bottom)
        brightness = min(1, beside_level / slope)
        colour = mix(rail, edge, brightness)
        pen.rect(radius - half, top, radius + half, top + row, colour)


def level_bars(c):
    """For the level behind the thumb: the green part with its round start, and the change from green to yellow. The layout makes them as
    long as the level is, the part above 0 dB has one colour and needs no picture."""
    colours = look(c)
    low, middle = colours["meter_low"], colours["meter_mid"]
    height = 5
    width = 32
    # the picture ends at ZERO_DB_AT. What is left of GREEN_ENDS_AT lies behind the green part
    first_yellow = 27

    def draw_low(pen, scale):
        pen.rect(0, 0, 12, pixels(height, scale) / scale, low, r=2.2, corners=ROUND_LEFT)

    def draw_rise(pen, scale):
        for x in range(width):
            colour = mix(low, middle, max(0, (x - first_yellow) / (width - first_yellow)))
            # each column goes on to the end, the next ones cover the rest: no gaps at 125 %
            pen.rect(x, 0, width, 8, colour)

    c.img("reapertino_level_low.png", 12, height, draw_low, nine=(4, 2, 4, 2))
    c.img("reapertino_level_rise.png", width, 8, draw_rise)


def level_meter(c):
    """REAPER's own meter. It takes the level from a strip of eight bands, 4 px high each: unlit and lit, the same in a second colour, for
    an armed track, and clipped. Unlit is clear, because the rail is below it."""
    colours = look(c)
    low, middle, high = colours["meter_low"], colours["meter_mid"], colours["meter_high"]
    rail = colours["rail"]
    length = 128

    def colour_at(position):
        """position: 0 is the left end of the meter, 1 the right one"""
        if position < GREEN_ENDS_AT:
            return low
        if position < ZERO_DB_AT:
            return mix(low, middle, (position - GREEN_ENDS_AT) / (ZERO_DB_AT - GREEN_ENDS_AT))
        if position < YELLOW_ENDS_AT:
            return middle
        return high

    def draw(pen, scale):
        for x in range(length):
            colour = colour_at(x / (length - 1))
            # At 125 % a column of one unit is only one pixel wide. There each goes on to the end, the next ones cover the rest of it.
            right = length if scale == 1.25 else x + 1
            for band in (1, 3, 5, 7):
                pen.rect(x, band * 4, right, band * 4 + 4, colour)

    c.img("meter_strip_h.png", length, 32, draw)
    c.img("meter_strip_h_rms.png", length, 32, draw)
    # gain reduction: only in the mixer, as in Logic
    c.img("meter_strip_h_gr.png", length, 8, lambda pen, scale: pen.rect(0, 0, length, 8, rail))
    for name in ("meter_bg_h.png", "meter_bg_tcp.png"):
        c.img(name, 8, 8, lambda pen, scale: pen.rect(0, 0, 8, 8, rail))
    for name in ("meter_ol_h.png", "meter_ol_tcp.png"):
        c.empty(name, 8, 8)
    c.img("meter_clip_h.png", 8, 4, lambda pen, scale: pen.rect(4, 0, 8, 4, (232, 70, 56)))
    # signs for a muted track. REAPER would paint them over the meter of the mixer, too, and not scaled
    for name in ("mute", "foldermute", "automute", "unsolo", "solodim"):
        c.empty(f"meter_{name}.png", 16, 16)


def pan_and_width(c):
    knob(c, "tcp_pan_knob_stack.png")
    knob(c, "tcp_wid_knob_stack.png")
    c.empty("tcp_pan_knob_small.png", 24, 24)
    c.empty("tcp_width_knob_small.png", 24, 24)


def knob(c, name, value_colour=None, size=KNOB, margin=0, hidden_at_minimum=False):
    """An open ring that shows the value from the middle on, and in it the knob with a pointer."""
    colours = look(c)
    value_colour = value_colour or colours["pan"]
    middle = size / 2
    ring_radius = middle - margin
    ring_width = 3.3 * knob_zoom(size, margin)
    ring = (
        middle - ring_radius,
        middle - ring_radius,
        middle + ring_radius,
        middle + ring_radius,
    )

    def draw(pen, scale, state):
        if hidden_at_minimum and state == 0:
            return
        value = state / (KNOB_STATES - 1) * 2 - 1  # -1 to 1
        turned = value * KNOB_TURN  # degrees, 0 is up

        pen.arc(*ring, 270 - KNOB_TURN, 270 + KNOB_TURN, colours["ring"], ring_width)
        if abs(value) > 0.001:
            pen.arc(*ring, min(-90, turned - 90), max(-90, turned - 90), value_colour, ring_width)
        else:
            pen.arc(*ring, -93, -87, value_colour, ring_width)
        turning_part(pen, colours, middle, middle, knob_zoom(size, margin), turned)

    c.vstack(name, size, size, draw, KNOB_STATES)


def knob_zoom(size, margin):
    """all sizes in a knob were chosen for the large one"""
    return (size - 2 * margin) / KNOB


def turning_part(pen, colours, x, y, zoom, turned):
    """the knob in the ring, with its pointer. x, y: its middle. turned: degrees, 0 is up"""
    radius = 7.5 * zoom
    pen.oval(x - radius, y - radius, x + radius, y + radius, lighten(colours["knob"], 0.16))
    pen.oval(
        x - radius + 0.6, y - radius + 0.8, x + radius - 0.6, y + radius - 0.5, colours["knob"]
    )
    angle = math.radians(turned - 90)
    pointer = [(x + math.cos(angle) * r * zoom, y + math.sin(angle) * r * zoom) for r in (3.2, 7.2)]
    pen.line(pointer, colours["point"], 1.3)


# ---------------- Stacks (folders) ----------------


def stack_arrow(c):
    """shows the tracks of a stack: all, small or none"""
    p = c.p

    def button(name, arrow, line=None):
        def draw(pen, scale, state):
            ink = p["text"] if state else mix(p["text"], p["text_dim"], 0.3)
            pen.line(arrow, ink, 1.6)
            if line:
                pen.line(line, ink, 1.4)

        c.states(name, 18, 18, draw)

    button("track_fcomp_off.png", [(4.5, 6.5), (9, 11), (13.5, 6.5)])
    button("track_fcomp_small.png", [(4.5, 5), (9, 9.5), (13.5, 5)], [(5, 13), (13, 13)])
    button("track_fcomp_tiny.png", [(7, 4.5), (11.5, 9), (7, 13.5)])


def stack_role(c):
    """a small folder: the track is a normal one (off), a stack (on), or the last one in a stack"""
    p = c.p
    for name in ("off", "on", "last"):

        def draw(pen, scale, state):
            opacity = 120 if name == "off" and not state else 255
            ink = (*(p["text"] if state else p["text_dim"]), opacity)
            pen.rect(3, 4, 8, 7, ink, r=1)
            pen.rect(3, 5.5, 15, 13, ink, r=1.5)
            if name == "last":
                pen.poly([(6, 7.5), (12, 7.5), (9, 11.5)], p["header"])

        c.states(f"track_folder_{name}.png", 18, 16, draw)


def stack_frame(c):
    """the frame around the arrow, and the round corner where the band beside the tracks of a stack begins"""
    colours = look(c)
    for ending, colour in zip(("", "_sel"), colours["frame"]):

        def draw(pen, scale):
            pen.rect(0, 0, 24, 24, colour, r=6)

        c.img(f"reapertino_frame{ending}.png", 24, 24, draw, nine=(7, 7, 7, 7))

    band = colours["band"]
    if band:

        def draw_corner(pen, scale):
            pen.rect(0, 0, 7, 7, band)
            pen.rect(0, 0, 14, 14, CLEAR, r=7)

        c.img("reapertino_corner.png", 7, 7, draw_corner)


# ---------------- The rest of a header ----------------


def grounds(c):
    """(ending of the names, colour) of what icons stand on: header, selected header, frame of a stack"""
    grounds = [("", c.p["header"]), ("_sel", c.p["header_sel"])]
    frames = look(c)["frame"]
    grounds += zip(("_st", "_st_sel"), frames)
    return grounds


def track_icons(c):
    """One set for each background, see symbols.py. The mixer uses the first two, or its own second one ("_strip"). Its larger tiles
    ("_m_") are made for these three only.

    Narrow and wide strips have their own folders. What is missing there REAPER takes from the pictures for 100 % and makes it larger. So
    from 125 % on the icons of the mixer are in these folders, too."""
    backgrounds = grounds(c)
    if "icon_strip" in c.p:
        backgrounds.append(("_strip", c.p["icon_strip"]))
    in_mixer = ("", "_strip") if "icon_strip" in c.p else ("", "_sel")

    def put(name, scale, picture, folders):
        for folder in folders:
            c._put(name, scale, picture, folder)

    for ending, background in backgrounds:
        for scale in c.scales:
            folders = ("", "narrow", "wide") if scale > 1 and ending in in_mixer else ("",)
            for name in symbols.ART:
                picture = symbols.picture(name, background, scale)
                put(f"reapertino_sym{ending}_{name}.png", scale, picture, folders)
            if ending in ("", "_sel", "_strip"):
                for name in symbols.MIXER:
                    picture = symbols.picture(name, background, scale, mixer=True)
                    put(f"reapertino_sym{ending}_m_{name}.png", scale, picture, folders)


def end_of_name(c):
    fade(c, "reapertino_fade.png", c.p["header"])
    fade(c, "reapertino_fade_sel.png", c.p["header_sel"])
    band = look(c)["band"]
    if band:
        fade(c, "reapertino_fade_band.png", band)


def fade(c, name, background):
    """The colour of the background, fading in from the left. It lies over the end of a name that is too long. Set pixel by pixel:
    scaling down would shift the colour by a shade."""
    for scale in c.scales:
        image = Image.new("RGBA", (pixels(10, scale), pixels(16, scale)))
        for x in range(image.width):
            opacity = round(255 * min(1, (x + 1) / (image.width - 1.5 * scale)))
            image.paste((*background, opacity), (x, 0, x + 1, image.height))
        c._put(name, scale, image)


def record_input(c):
    """the field with the name of the input"""
    well = look(c)["well"]

    def draw(pen, scale):
        pen.rect(0, 0, 24, BUTTON_HEIGHT, well, r=4)

    c.img("tcp_recinput.png", 24, BUTTON_HEIGHT, draw, nine=(6, 6, 6, 6))


def master_divider(c):
    """The line between pinned tracks (the master) and the rest, with a small grip centred under the pan knobs. overflow: there are more
    pinned tracks than fit."""
    p = c.p
    for name in ("tcp_pinned_divider", "tcp_pinned_divider_overflow"):

        def draw(pen, scale, state):
            pen.rect(0, 0, 44, 10, p["header_line"])
            ink = p["text"] if state else p["text_dim"]
            pen.rect(16, 3, 28, 4, ink)
            pen.rect(16, 6, 28, 7, ink)
            if name.endswith("overflow"):
                pen.rect(0, 0, 44, 1, p["accent"])

        # only the part left of the grip stretches
        c.states(name + ".png", 44, 10, draw, nine=(2, 0, 32, 0))


def icon_background(c):
    """where REAPER's own track icons stand, with the line between two tracks"""
    p = c.p
    for name, colour in (("tcp_iconbg", p["header"]), ("tcp_iconbgsel", p["header_sel"])):

        def draw(pen, scale):
            pen.rect(0, 0, 6, 6, colour)
            pen.rect(0, 5, 6, 6, p["header_line"])

        c.img(name + ".png", 6, 6, draw, nine=(1, 1, 1, 2))


def unused(c):
    for name in ("tcp_namebg", "tcp_main_namebg", "tcp_main_namebg_sel"):
        c.empty(name + ".png", 12, 12)
    # signs for a track that is too low for its buttons
    c.empty("toosmall_b.png", 8, 8)
    c.empty("toosmall_r.png", 8, 8)


# ---------------- Slots for plug-ins, sends and parameters ----------------


def slots(c):
    p = c.p
    header = p["header"]
    blue = c.track["fx"]
    bypassed = mix(p["button"], header, 0.35)
    offline = mix(p["rec"], header, 0.65)
    midi_hardware = mix(p["metronome"], header, 0.2)
    # so many pixels at the sides keep their size. At the right of sends and parameters stands a small knob
    PLAIN = (4, 4, 4, 4)
    WITH_KNOB = (4, 4, 22, 4)

    def slot(name, colour, nine, knob_below=False):
        """three states, one below the other. An empty slot has no colour"""

        def draw(pen, scale, state):
            if colour:
                fill = shade(colour, state, 0.12, 0)
            else:
                fill = (*WHITE, (14, 36, 52)[state])
            pen.rect(0, 0, 40, 17, fill, r=3)
            if knob_below:
                middle = SMALL_KNOB / 2
                zoom = knob_zoom(SMALL_KNOB, SMALL_KNOB_MARGIN)
                turning_part(pen, look(c), 40 - middle, middle, zoom, -KNOB_TURN)

        c.states(name + ".png", 40, 18, draw, vertical=True, nine=nine)

    # plug-ins, and parameters of plug-ins
    for name, colour in (
        ("norm", blue),
        ("byp", bypassed),
        ("off", offline),
        ("empty", None),
    ):
        slot("tcp_fxlist_" + name, colour, PLAIN)
        slot("tcp_fxparm_fx_" + name, colour, PLAIN)
        slot("tcp_fxparm_" + name, colour and mix(colour, header, 0.55), WITH_KNOB)
    small_knob(c, "tcp_fxparm_knob_stack.png")
    c.empty("tcp_fxlist_bg.png", 8, 8)
    c.empty("tcp_fxparm_bg.png", 8, 8)

    # Sends. The pictures with a 2 at the end are for the column at the right, the others for the list below the buttons.
    # In the column REAPER also draws a faint knob on an empty slot, as if it stood at its minimum. So the picture for the minimum is
    # empty, and the slot of a send has such a knob itself, below the other one.
    for ending in ("", "2"):
        in_column = ending == "2"
        slot(f"tcp_sendlist_norm{ending}", blue, WITH_KNOB, in_column)
        slot(f"tcp_sendlist_mute{ending}", bypassed, WITH_KNOB, in_column)
        slot(f"tcp_sendlist_midihw{ending}", midi_hardware, WITH_KNOB, in_column)
        slot(f"tcp_sendlist_empty{ending}", None, WITH_KNOB)
        small_knob(c, f"tcp_send_knob_stack{ending}.png", hidden_at_minimum=in_column)
        c.empty(f"tcp_sendlist_meter{ending}.png", 8, 8)


def small_knob(c, name, hidden_at_minimum=False):
    knob(c, name, WHITE, SMALL_KNOB, SMALL_KNOB_MARGIN, hidden_at_minimum)
