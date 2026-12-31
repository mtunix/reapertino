"""Pictures of the mixer: channel strips and master strip, built after Logic's. Where they stand is written in theme/rtconfig/7-mixer.txt,
the sizes in theme/rtconfig/2-look-*.txt. The colours are in the section [mixer] of the palettes.

A strip from top to bottom: Audio FX button, input, inserts, sends, output, automation mode, icon, pan, number fields, fader with scale
and meter, R I, M S, name.

Three widths: normal, "Narrow" and "Wide". Each has its own folder of pictures, because the buttons contain text and must not be
stretched. So nearly everything here is drawn for one Strip, that is for one width.

Fader and meter: as in Logic they have one length at every height of the mixer, and nothing stands beside them. A higher mixer shows more
rows above them. Above the fader are two number fields as wide as the buttons M and S: volume at the left, peak at the right. REAPER writes
the peak into the top of the meter, and draws a meter always opaque and above everything else. So the meter is as wide as the peak field,
and its picture holds all that Logic shows there: the field, the space below it, the numbers, and the dark block with the two bars. With
one length each pixel of the picture is one pixel of the screen.

The panels (panels/build.py) use the fader cap, the knobs and look() from here."""

import math

import kit
from kit import CLEAR, ROUND_LEFT, ROUND_RIGHT, WHITE, border, darken, lighten, mix, pixels, shade
from PIL import Image, ImageDraw

SLOT_HEIGHT = 16  # a row of the plug-ins, sends and parameters
GAP = 3  # between two fields or buttons side by side
MASTER_WIDTH = 104
WIDE_FROM = 70  # strips from this width on have the long texts and the buttons side by side

# Range of all meters in dB, set by install.py. The 18 dB above 0 are the place of the peak field and the space below it
MAX_DB, MIN_DB = 18, 62
# Without install.py the range is REAPER's own, and there is only a third of that place: see Meter.alone
MAX_DB_ALONE = 6
METER_HEIGHT = 140  # from the peak field to the lower end of the bars

INK_ON_YELLOW = (20, 20, 20)  # S when it is on


def look(c):
    """What differs between the two looks: the colours of the section [mixer] in the palette, and

    edge            True in Classic: buttons have a dark edge, the number fields a light one
    radius          of the corners
    button_height   also of the number fields
    left, right     margins of a strip
    widths          of a strip: normal, narrow, wide. So that a field has an odd number of pixels, as the meter
    number_size     of the numbers beside the meter
    cap_height, cap_width, cap_line     the fader cap with its shadow, and the row of its line
    empty           colour of an empty slot, only for the panels

    These sizes are also in theme/rtconfig/2-look-*.txt: both must be changed together."""
    if c.variant == "classic":
        sizes = dict(
            edge=True,
            radius=3,
            button_height=17,
            left=5,
            right=6,
            widths=(72, 50, 104),
            number_size=7.2,
            cap_height=38,
            cap_width=15,
            cap_line=17,
            empty=(80, 80, 80),
        )
    else:
        sizes = dict(
            edge=False,
            radius=5,
            button_height=18,
            left=4,
            right=4,
            widths=(77, 49, 105),
            number_size=7.8,
            cap_height=33,
            cap_width=17,
            cap_line=15,
            empty=(30, 30, 30),
        )
    return {**c.mixer, **sizes}


def build(c):
    for folder, width in zip(("", "narrow", "wide"), look(c)["widths"]):
        strip = Strip(c, folder, width)
        # buttons
        mute_and_solo(strip)  # mcp_mute_*, mcp_solo_*, mcp_solodefeat_on
        record_arm(strip)  # mcp_recarm_*
        monitoring(strip)  # mcp_monitor_*
        phase(strip)  # mcp_phase_*
        fx(strip)  # mcp_fx_*
        automation_mode(strip)  # mcp_env*
        output(strip)  # mcp_io*, lg_mcp_out*
        record_input(strip)  # mcp_recmode_*, mcp_recinput, lg_mcp_inbg
        stereo_and_mono(strip)  # mcp_stereo, mcp_mono
        stack_arrow(strip)  # mcp_folder_*, mcp_fcomp_*
        # slots
        fx_slots(strip)  # mcp_fxlist_*, mcp_master_fxlist_*
        empty_slots(strip)  # lg_mcp_slot_*
        send_slots(strip)  # mcp_sendlist_*
        parameter_slots(strip)  # mcp_fxparm_*
        # knobs, fader, meter
        knobs(strip)  # mcp_pan_knob_*, mcp_vol_knob_*, mcp_send_knob_*, ...
        fader_cap(strip)  # mcp_volthumb, mcp_master_volthumb
        fader_groove(strip)  # mcp_volbg, mcp_master_volbg
        meter(strip)  # mcp_vu, mcp_master_vu, meter_*_v*
        # the rest
        number_field(strip)  # lg_mcp_box
        backgrounds(strip)  # mcp_iconbg*, mcp_extmixbg*, ...
        mixer_menu(strip)  # mixer_menu
        unused(strip)  # empty pictures
    colours(c)


# ---------------- One width of the strips ----------------


class Strip:
    def __init__(self, c, folder, width):
        self.c = c
        self.p = c.p
        self.look = look(c)
        self.folder = folder  # of its pictures
        self.width = width
        self.wide = width >= WIDE_FROM
        self.inner = (
            width - self.look["left"] - self.look["right"]
        )  # width of a button over the whole strip
        self.half = (self.inner - GAP) // 2  # width of M and S
        self.button_height = self.look["button_height"]
        self.text_size = 11 if self.wide else 10.5
        self.slot_radius = min(self.look["radius"], 3.5)

    # ---- pictures in the folder of this width, see kit.Ctx

    def img(self, name, width, height, draw, nine=None):
        self.c.img(name, width, height, draw, nine, self.folder)

    def states(self, name, width, height, draw, count=3, vertical=False, nine=None):
        self.c.states(name, width, height, draw, count, vertical, nine, self.folder)

    def empty(self, name, width, height, count=1, nine=None):
        self.c.empty(name, width, height, count, nine, self.folder)

    # ---- what buttons are made of

    def plate(self, pen, width, height, fill, state=0, radius=None, corners=None):
        """The plate of a button. fill: its colour, or None for a grey one. Those are translucent white, so they get lighter on a
        selected strip, as in Logic. In Classic a plate has a dark lower edge and a light upper one."""
        look = self.look
        radius = look["radius"] if radius is None else radius

        def box(top, bottom, colour):
            pen.rect(0, top, width, bottom, colour, radius, corners=corners)

        if fill is None:
            opacity = (23, 40, 10)[state]
            if look["edge"]:
                box(0, height, (0, 0, 0, 70))
                box(0, height - 0.7, (*WHITE, opacity + 20))
                box(0.7, height - 0.7, (*WHITE, opacity))
            else:
                box(0, height, (*WHITE, opacity - 3))
            return

        fill = shade(fill, state, 0.10)
        if look["edge"]:
            box(0.5, height, (*darken(look["strip"], 0.35), 190))
            box(0, height - 0.5, lighten(fill, 0.16))
            box(0.6, height - 0.5, fill)
        else:
            box(0, height, fill)

    def button(
        self, name, width, text=None, fill=None, ink=None, size=11, corners=None, draw_sign=None
    ):
        """fill, ink: colours of the plate and of the text. draw_sign(pen) draws something on it"""
        height = self.button_height
        ink = ink or self.look["text"]

        def draw(pen, scale, state):
            self.plate(pen, width, height, fill, state, corners=corners)
            if text:
                pen.text(width / 2, height / 2, text, size, ink)
            if draw_sign:
                draw_sign(pen)

        self.states(name, width, height, draw)


# ---------------- M S R I ----------------


def mute_and_solo(strip):
    p = strip.p
    width = strip.half
    y = strip.button_height / 2

    def draw_red_line(pen):
        pen.line([(width / 2 - 7, y), (width / 2 + 7, y)], p["rec"], 1.6)

    strip.button("mcp_mute_off.png", width, "M", size=11.5)
    strip.button("mcp_mute_on.png", width, "M", p["mute"], size=11.5)
    strip.button("mcp_solo_off.png", width, "S", size=11.5)
    strip.button("mcp_solo_on.png", width, "S", p["solo"], INK_ON_YELLOW, size=11.5)
    # not muted when another track is solo
    strip.button("mcp_solodefeat_on.png", width, "S", size=11.5, draw_sign=draw_red_line)


def record_arm(strip):
    """R is the left half of a pair. auto: armed as long as the track is selected. norec: armed, but only for monitoring"""
    red = strip.p["rec"]
    pale = mix(red, strip.look["btn"], 0.45)
    width = strip.half // 2 + 1

    def draw_dot(pen):
        pen.oval(width - 5, 2, width - 2.5, 4.5, red)

    def button(name, fill=None, draw_sign=None):
        strip.button(
            f"mcp_recarm_{name}.png", width, "R", fill, corners=ROUND_LEFT, draw_sign=draw_sign
        )

    button("off")
    button("on", red)
    button("norec", pale)
    button("auto", draw_sign=draw_dot)
    button("auto_on", red)
    button("auto_norec", pale)


def monitoring(strip):
    """I is the right half of the pair. When it is on, only the letter changes, drawn as a box: a text would be too thin for a colour"""
    orange = strip.p["input"]
    width = strip.half - (strip.half // 2 + 1)
    x, y = width / 2, strip.button_height / 2

    strip.button("mcp_monitor_off.png", width, "I", corners=ROUND_RIGHT)
    for name, ink in (("on", orange), ("auto", mix(orange, strip.look["btn"], 0.45))):

        def draw_letter(pen):
            pen.rect(x - 1, y - 4, x + 1, y + 4, ink)

        strip.button(f"mcp_monitor_{name}.png", width, corners=ROUND_RIGHT, draw_sign=draw_letter)


# ---------------- The other buttons ----------------


def phase(strip):
    """only the sign, faint until it is used"""
    y = strip.button_height / 2

    def button(name, inks):
        def draw(pen, scale, state):
            pen.oval(4, y - 4.5, 13, y + 4.5, None, inks[state], 1.3)
            pen.line([(4.2, y + 4.7), (12.8, y - 4.7)], inks[state], 1.3)

        strip.states(name, 17, strip.button_height, draw)

    text = strip.look["text"]
    button("mcp_phase_norm.png", [(*text, opacity) for opacity in (62, 130, 170)])
    button("mcp_phase_inv.png", [strip.p["input"]] * 3)


def fx(strip):
    look = strip.look
    width = strip.inner
    text = "Audio FX" if strip.wide else "FX"
    size = strip.text_size
    y = strip.button_height / 2

    def draw_line(pen):
        pen.line([(8, y), (width - 8, y)], look["dim"], 1)

    faint = mix(look["btn"], INK_ON_YELLOW, 0.75) if look["edge"] else look["dim"]
    off = mix(look["btn"], look["strip"], 0.6)
    strip.button("mcp_fx_norm.png", width, text, size=size)
    strip.button("mcp_fx_empty.png", width, text, ink=faint, size=size)
    strip.button("mcp_fx_dis.png", width, text, off, look["dim"], size, draw_sign=draw_line)
    # plug-ins of the input
    strip.button("mcp_fx_in_norm.png", 17, "FX", look["fx"], size=9)
    strip.button("mcp_fx_in_empty.png", 17, "FX", ink=look["dim"], size=9)


def automation_mode(strip):
    look = strip.look
    preview = mix(strip.p["mute"], look["btn"], 0.3)

    def button(name, text, fill=None, ink=None):
        strip.button(f"mcp_env{name}.png", strip.inner, text, fill, ink, strip.text_size)

    button("", "Trim")
    button("_read", "Read", ink=look["read"])
    button("_touch", "Touch", look["touch"])
    button("_latch", "Latch", look["latch"])
    button("_write", "Write", look["write"])
    button("_preview", "Preview" if strip.wide else "Prev", preview)


def output(strip):
    """The text of this button is a picture of the layout (lg_mcp_out...), which lies below it, because a member of a stack has another
    text. When the track goes nowhere (_dis), the button is opaque and hides that text.

    _r: a small dot in the corner, something is sent to this track. Its own sends (_s) are listed above, so they get no sign."""
    look = strip.look
    width, height = strip.inner, strip.button_height

    def draw_dot(pen):
        pen.oval(2.4, 2.4, 5.2, 5.2, look["green"])

    for ending in ("", "_s", "_r", "_s_r"):
        draw_sign = draw_dot if "_r" in ending else None

        def draw_no_output(pen, scale, state):
            fill = mix(look["strip"], WHITE, (0.09, 0.17, 0.04)[state])
            pen.rect(0, 0, width, height, fill, look["radius"])
            text = "No Out" if strip.wide else "Off"
            pen.text(width / 2, height / 2, text, strip.text_size, look["dim"])
            if draw_sign:
                draw_sign(pen)

        strip.button(f"mcp_io{ending}.png", width, draw_sign=draw_sign)
        strip.states(f"mcp_io{ending}_dis.png", width, height, draw_no_output)

    def label(name, text):
        size = strip.text_size
        if len(text) > 8 and width < 65:
            size = min(size, 10.5)

        def draw(pen, scale):
            pen.text(width / 2, height / 2, text, size, look["text"])

        strip.img(name, width, height, draw)

    label("lg_mcp_out.png", "Stereo Out" if strip.wide else "Out")
    label("lg_mcp_outst.png", "Stack")
    label("lg_mcp_outm.png", "Output" if strip.wide else "Out")


def draw_two_rings(pen, x, y, ink):
    """Logic's sign for stereo. x, y: its middle"""
    pen.oval(x - 6, y - 3.6, x + 1.2, y + 3.6, None, ink, 1.2)
    pen.oval(x - 1.2, y - 3.6, x + 6, y + 3.6, None, ink, 1.2)


def draw_one_ring(pen, x, y, ink):
    pen.oval(x - 3.6, y - 3.6, x + 3.6, y + 3.6, None, ink, 1.2)


def record_input(strip):
    """Logic's button for the input format, which here is the record mode: input, output or nothing. Right of it the name of the input"""
    look = strip.look
    height = strip.button_height

    def button(name, draw_rings, ink):
        def draw_sign(pen):
            draw_rings(pen, 17 / 2, height / 2, ink)

        strip.button(name, 17, corners=ROUND_LEFT, draw_sign=draw_sign)

    button("mcp_recmode_in.png", draw_two_rings, look["text"])
    button("mcp_recmode_out.png", draw_two_rings, strip.p["input"])
    button("mcp_recmode_off.png", draw_one_ring, look["dim"])

    # a narrow strip has no room for the button beside the name
    width = strip.inner - 18 if strip.wide else strip.inner
    corners = ROUND_RIGHT if strip.wide else None

    def draw_field(pen, scale):
        strip.plate(pen, width, height, None, corners=corners)

    strip.img("lg_mcp_inbg.png", width, height, draw_field)
    strip.empty("mcp_recinput.png", strip.inner - 18, height)


def stereo_and_mono(strip):
    """of the master"""
    width = strip.inner
    x, y = width / 2, strip.button_height / 2

    def draw_stereo(pen):
        draw_two_rings(pen, x, y, strip.look["text"])

    def draw_mono(pen):
        draw_one_ring(pen, x, y, strip.p["input"])

    strip.button("mcp_stereo.png", width, draw_sign=draw_stereo)
    strip.button("mcp_mono.png", width, draw_sign=draw_mono)


def stack_arrow(strip):
    """the small arrow above the name of a track stack: up when it is open"""

    def button(name, points):
        def draw(pen, scale, state):
            ink = (*strip.look["text"], (210, 255, 255)[state])
            pen.line(points, ink, 1.5)

        strip.states(name, 19, 10, draw)

    up = [(6, 6.5), (9.5, 3.5), (13, 6.5)]
    down = [(6, 3.5), (9.5, 6.5), (13, 3.5)]
    button("mcp_folder_on.png", up)
    button("mcp_fcomp_off.png", up)
    button("mcp_fcomp_tiny.png", down)
    strip.empty("mcp_folder_last.png", 19, 10, 3)


# ---------------- Slots for plug-ins, sends and parameters ----------------


def fx_slots(strip):
    look = strip.look
    width = strip.inner
    offline = mix(strip.p["rec"], look["strip"], 0.72)

    def slot(name, fill):
        def draw(pen, scale, state):
            strip.plate(pen, width, SLOT_HEIGHT - 1, fill, state, strip.slot_radius)

        picture(name, draw)

    def draw_empty(pen, scale, state):
        """only the mouse shows it"""
        fill = (*look["text"], (0, 28, 45)[state])
        pen.rect(0, 0, width, SLOT_HEIGHT - 1, fill, look["radius"])

    def picture(name, draw):
        for start in ("mcp_", "mcp_master_"):
            strip.states(start + name, width, SLOT_HEIGHT, draw, vertical=True, nine=(4, 4, 4, 4))

    slot("fxlist_norm.png", look["fx"])
    slot("fxlist_byp.png", None)
    slot("fxlist_off.png", offline)
    picture("fxlist_empty.png", draw_empty)

    def draw_list(pen, scale):
        shadow = (0, 0, 0, 24 if look["edge"] else 55)
        pen.rect(0, 0, width, 24, shadow, look["radius"] + 1)

    strip.img("mcp_fxlist_bg.png", width, 24, draw_list, nine=(6, 6, 6, 6))


def empty_slots(strip):
    """the names in the empty places for a MIDI effect and the instrument, and the button on top of them. They lie in front of
    REAPER's list, see theme/rtconfig/7b-slots-with-scripts.txt"""
    look = strip.look
    width, height = strip.inner, SLOT_HEIGHT - 1

    def light(pen, strength):
        pen.rect(0, 0, width, height, (*look["text"], strength), strip.slot_radius)

    def name(image, text):
        def draw(pen, scale):
            light(pen, 14)
            pen.text(width / 2, height / 2, text, strip.text_size, look["dim"])

        strip.img(image, width, height, draw)

    name("lg_mcp_slot_midi.png", "MIDI FX")
    name("lg_mcp_slot_inst.png", "Instrument" if strip.wide else "Instr")
    strip.states(
        "lg_mcp_slot.png", width, height, lambda pen, scale, state: light(pen, (0, 22, 36)[state])
    )


def send_slots(strip):
    """REAPER always draws a line (30 % of the text colour) over a used send, 71.6 % from the left. No setting removes it. So the pill
    ends there, and the line, darkened by the picture below it, is its soft right edge. In narrow strips the picture of the knob covers
    the line (see send_knob)."""
    look = strip.look
    width = strip.inner
    height = SLOT_HEIGHT - 1
    LINE_AT = 0.7165
    LINE_OPACITY = 0.297

    def line_start(scale):
        """the place of REAPER's line, a whole pixel of the screen"""
        pixel = int(LINE_AT * pixels(width, scale))
        if scale == 2:
            pixel -= 1
        return pixel / scale

    pill_width = line_start(1) if strip.wide else width - SLOT_HEIGHT - 2

    def draw_right_edge(pen, scale, state, fill, text):
        x = line_start(scale)
        colour = mix(look["strip"], WHITE, 0.09) if fill is None else shade(fill, state, 0.10)
        colour = mix(colour, look["strip"], 0.35)
        # with REAPER's line over it, it has this colour again
        below_line = tuple(
            max(0, round((wanted - LINE_OPACITY * line) / (1 - LINE_OPACITY)))
            for wanted, line in zip(colour, text)
        )
        pen.rect(x, 0.5, x + 1 / scale, 2, colour)
        pen.rect(x, 2, x + 1 / scale, height, below_line)

    def slot(name, fill, text):
        """text: the colour of REAPER's text"""

        def draw(pen, scale, state):
            if strip.wide:
                strip.plate(
                    pen, line_start(scale), height, fill, state, strip.slot_radius, ROUND_LEFT
                )
                draw_right_edge(pen, scale, state, fill, text)
            else:
                strip.plate(pen, pill_width, height, fill, state, strip.slot_radius)

        # Wide pictures are scaled as a whole when a scroll bar takes some width, as the line is
        nine = (1, 4, 1, 4) if strip.wide else (4, 4, SLOT_HEIGHT + 6, 4)
        strip.states(name, width, SLOT_HEIGHT, draw, vertical=True, nine=nine)

    def draw_empty(pen, scale, state):
        if state:
            fill = (*look["text"], 35)
        else:
            fill = (0, 0, 0, 16 if look["edge"] else 45)
        pen.rect(0, 0, pill_width, height, fill, look["radius"])

    slot("mcp_sendlist_norm.png", look["fx"], look["text"])
    slot("mcp_sendlist_midihw.png", mix(strip.p["metronome"], look["strip"], 0.2), look["text"])
    slot("mcp_sendlist_mute.png", None, look["dim"])
    strip.states(
        "mcp_sendlist_empty.png",
        width,
        SLOT_HEIGHT,
        draw_empty,
        vertical=True,
        nine=(4, 4, SLOT_HEIGHT + 6, 4),
    )
    strip.empty("mcp_sendlist_bg.png", width, 24, nine=(6, 6, 6, 6))
    strip.empty("mcp_sendlist_meter.png", 8, 8)


def parameter_slots(strip):
    look = strip.look
    width = strip.inner

    def slot(name, fill):
        def draw(pen, scale, state):
            strip.plate(
                pen, width - SLOT_HEIGHT - 2, SLOT_HEIGHT - 1, fill, state, strip.slot_radius
            )

        picture(name, draw)

    def picture(name, draw):
        nine = (4, 4, SLOT_HEIGHT + 6, 4)
        strip.states(name, width, SLOT_HEIGHT, draw, vertical=True, nine=nine)

    slot("mcp_fxparm_norm.png", None)
    slot("mcp_fxparm_byp.png", mix(look["btn"], look["strip"], 0.5))
    slot("mcp_fxparm_off.png", mix(strip.p["rec"], look["strip"], 0.72))
    picture("mcp_fxparm_empty.png", lambda pen, scale, state: None)
    strip.empty("mcp_fxparm_bg.png", width, 24, nine=(6, 6, 6, 6))


# ---------------- Knobs ----------------


def knobs(strip):
    def draw_pan(pen, scale, state):
        draw_knob(strip.look, pen, 36, 4, state / 100, from_middle=True)

    for name in ("pan", "wid", "vol"):
        strip.states(f"mcp_{name}_knob_stack.png", 36, 36, draw_pan, 101, vertical=True)

    def draw_small(pen, scale, state):
        draw_knob(strip.look, pen, SLOT_HEIGHT - 0.5, 2.2, state / 60, from_middle=False)

    def draw_send(pen, scale, state):
        if not strip.wide:
            # covers REAPER's line, see send_slots(). The faint area keeps its edges from getting dark
            pen.rect(0, 0, SLOT_HEIGHT, SLOT_HEIGHT, (*strip.look["strip"], 3))
            pen.rect(2, 0.5, 6, SLOT_HEIGHT, strip.look["strip"])
        draw_small(pen, scale, state)

    size = SLOT_HEIGHT
    strip.states("mcp_send_knob_stack.png", size, size, draw_send, 61, vertical=True)
    strip.states("mcp_fxparm_knob_stack.png", size, size, draw_small, 61, vertical=True)


def draw_knob(look, pen, size, ring_width, value, from_middle):
    """An open ring that shows the value, and in it the knob with a pointer. value: 0 to 1. from_middle: the ring is empty at the middle,
    as for pan, else at the left end."""
    START, END = -225, 45  # angles of the pointer, 0 is at the right
    RING_START, RING_END = START + 15, END - 15
    large = size > 26
    middle = size / 2
    ring = (0.5, 0.5, size - 0.5, size - 0.5)
    angle = START + (END - START) * value

    pen.arc(*ring, RING_START, RING_END, look["ring"], ring_width)
    if from_middle and abs(value - 0.5) > 0.001:
        pen.arc(*ring, min(-90, angle), max(-90, angle), look["green"], ring_width)
    elif from_middle:
        pen.line([(middle, 0.8), (middle, ring_width + 0.3)], look["green"], 0.9)
    elif value > 0:
        end = max(RING_START + 1, min(RING_END, angle))
        pen.arc(*ring, RING_START, end, look["green"], ring_width)

    # shadow, light edge, knob
    near = ring_width + 0.7
    far = size - near
    pen.oval(near, near + 0.6, far, far + 0.6, (0, 0, 0, 60))
    pen.oval(near, near, far, far, lighten(look["knob"], 0.25))
    pen.oval(near + 0.5, near + 0.7, far - 0.5, far - 0.2, look["knob"])

    x, y = math.cos(math.radians(angle)), math.sin(math.radians(angle))
    outer = middle - near - 1.4
    inner = outer - (5 if large else 3)
    pointer = [(middle + x * inner, middle + y * inner), (middle + x * outer, middle + y * outer)]
    pen.line(pointer, look["pointer"], 1.9 if large else 1.3)


# ---------------- Fader ----------------


def fader_cap(strip):
    draw_cap = draw_cap_classic if strip.look["edge"] else draw_cap_dark13

    def draw(pen, scale):
        draw_cap(strip.look, pen)

    for name in ("mcp_volthumb.png", "mcp_master_volthumb.png"):
        strip.img(name, strip.look["cap_width"], strip.look["cap_height"], draw)
        add_empty_column(strip, name)


def fader_groove(strip):
    look = strip.look
    middle = look["cap_width"] / 2
    colour = look["well"] if look["edge"] else (10, 10, 10)

    def draw(pen, scale):
        pen.rect(middle - 1.5, 0, middle + 1.5, 40, colour, 1.5)

    for name in ("mcp_volbg.png", "mcp_master_volbg.png"):
        strip.img(name, look["cap_width"], 40, draw)
        add_empty_column(strip, name, nine=(2, 4, 3, 4))


def add_empty_column(strip, name, nine=None):
    """REAPER leaves out the last column of the cap: it gets an empty one, and the groove too, so that both stay in line"""
    files = strip.c.files
    for scale in strip.c.scales:
        path = kit.image_path(name, scale, strip.folder)
        image = files[path]
        wider = Image.new("RGBA", (image.width + 1, image.height))
        wider.paste(image, (0, 0))
        files[path] = border(wider, nine, scale) if nine else wider


def draw_cap_shadow(pen, width, height, opacity, radius):
    for i in range(3):
        pen.rect(
            i * 0.3, 3 + i * 0.6, width - i * 0.3, height - i * 0.7, (0, 0, 0, opacity), radius
        )


def draw_cap_classic(look, pen):
    """grey metal with ridges and a dark line in the middle"""
    width, height = look["cap_width"], look["cap_height"]
    left, right = 0.5, width - 0.5
    bottom = height - 3

    def stripe(top, end, colour, r=0):
        pen.rect(left, top, right, end, colour, r)

    draw_cap_shadow(pen, width, height, 45, 2.5)
    pen.vgrad(left, 0, right, bottom, (168, 171, 172), (125, 127, 127), 1.3)
    # ridges: dark in the upper half, light in the lower one, each with a darker line below it
    for i in range(6):
        grey = 124 + i * 7
        top = 6 + i * 2
        stripe(top, top + 1.55, (grey, grey, grey))
        light_grey = 158 + i * 9
        light_top = 19.2 + i * 1.9
        stripe(light_top, light_top + 1.35, (light_grey, light_grey + 2, light_grey + 3))
        stripe(top + 1.55, top + 2, (grey - 16,) * 3)
        stripe(light_top + 1.35, light_top + 1.9, (light_grey - 16,) * 3)
    # upper end
    stripe(1, 5.3, (182, 186, 187))
    stripe(0, 1.2, (150, 152, 152), 1)
    stripe(5.3, 6, (120, 122, 122))
    # lower end
    stripe(bottom - 5.2, bottom - 0.8, (134, 136, 136))
    stripe(bottom - 6, bottom - 5.2, (208, 212, 213))
    # the line
    stripe(17.2, 18.4, (45, 45, 45))
    stripe(18.4, 19, (200, 203, 204))


def draw_cap_dark13(look, pen):
    """a glass pill: ticks and groove shine through"""
    width, height = look["cap_width"], look["cap_height"]
    line = look["cap_line"]
    bottom = height - 3
    draw_cap_shadow(pen, width, height, 22, 4)
    cut_out(pen, 0, 0, width, bottom, 4)
    pen.rect(0, 0, width, bottom, (0, 0, 0, 120), 4)
    cut_out(pen, 0.5, 0.5, width - 0.5, bottom - 0.5, 3.6)
    pen.rect(0.5, 0.5, width - 0.5, bottom - 0.5, (255, 255, 255, 97), 3.6)
    pen.rect(3, 0.5, width - 3, 1.3, (255, 255, 255, 60))
    pen.rect(0.5, line - 1, width - 0.5, line, WHITE)


def cut_out(pen, x0, y0, x1, y1, r):
    """removes what is in this box"""
    hole = Image.new("L", pen.image.size, 0)
    ImageDraw.Draw(hole).rounded_rectangle(
        (x0 * pen.factor, y0 * pen.factor, x1 * pen.factor - 1, y1 * pen.factor - 1),
        r * pen.factor,
        fill=255,
    )
    pen.image.paste(CLEAR, (0, 0), hole)


# ---------------- Meter: where everything is ----------------


def peak(height, max_db=MAX_DB):
    """how many screen pixels of a meter are above 0 dB (measured), when it is `height` high without the RMS line. REAPER writes the peak
    number into the middle of this part"""
    return int(height * (max_db + 0.1) / (max_db + MIN_DB + 0.1)) + 1


class Meter:
    """Places and sizes of a meter in screen pixels, for one width of the strip and one scale. The layout has x and w, too:
    tests/check_layout.py compares them.

    x, w            left edge and width of the whole meter
    height          from the peak field to the lower end of the bars
    above           height of the part above 0 dB: the peak field and the space below it
    channel         width of one of its two halves, left and right
    rms             width of the RMS cells at both sides, only the master has them. As narrow as possible, nothing is shown there
    field_width, field_height, field_top     the peak field
    bar             width of a bar
    alone           for the theme without install.py. REAPER's own range leaves so little room above 0 dB that the field fills all of it.
                    With a range up to +12 or +18 dB, which somebody may have chosen, it gets higher than the field of the volume"""

    def __init__(self, look, strip_width, scale, master=False, alone=False):
        self.wide = strip_width >= WIDE_FROM
        self.master = master
        self.gap = scale(GAP)
        self.bar = scale(4)
        self.height = scale(METER_HEIGHT)
        self.alone = alone
        self.above = peak(self.height, MAX_DB_ALONE if alone else MAX_DB)
        if alone:
            self.field_top = 0
            self.field_height = self.above - 2 * int(scale.factor)
        else:
            self.field_height = scale(look["button_height"])
            self.field_top = self._field_top(scale)

        width = MASTER_WIDTH if self.master and self.wide else strip_width
        right = width - look["right"]
        if self.master and self.wide:  # two fields: a peak for each channel
            self.field_width = scale((right - look["left"] - 2 * GAP) // 3)
            self.rms = 1
            self.channel = (2 * self.field_width + 3 * self.gap - 2) // 2
            self.w = 2 * self.channel + 2
            self.x = scale(right) + self.gap - (2 * self.field_width + 3 * self.gap)
        elif self.wide:
            self.field_width = scale((right - look["left"] - GAP) // 2)
            self.rms = 0
            self.channel = (self.field_width + 2 * self.gap - 1) // 2
            self.w = 2 * self.channel + 1
            self.x = scale(right) + self.gap - (self.field_width + 2 * self.gap)
        else:  # not thinner: REAPER draws very narrow meters without their picture
            self.rms = 1 if self.master else 0
            self.channel = scale(7) - self.rms
            self.w = 2 * scale(7) + 1 - self.rms
            self.field_width = self.w - 2 * scale(2)
            self.x = scale(right + 2) - self.w

    def _field_top(self, scale):
        """so that the digits of the peak number stand in the middle of the field"""
        digit_height = {1: 8, 1.25: 10, 1.5: 11, 2: 15}[scale.factor]
        digits_end = self._digits_end(scale)
        return digits_end + 1 - digit_height - (self.field_height - digit_height) // 2

    def _digits_end(self, scale):
        """row of the last line of the digits that REAPER writes, from the top of the meter (measured)"""
        first, text_height = {1: (8, 11), 1.25: (10, 13), 1.5: (12, 16), 2: (16, 21)}[scale.factor]
        return first + max(0, (self.above - text_height) // 2)


# ---------------- Meter: the drawing ----------------


def bar_colour(look, position):
    """position: 0 is the top of a bar (0 dB), 1 its lower end"""
    high, middle, low = look["meter_high"], look["meter_mid"], look["meter_low"]
    if position < 0.03:
        return mix(high, middle, position / 0.03)
    if position < 0.07:
        return middle
    if position < 0.22:
        return mix(middle, low, (position - 0.07) / 0.15)
    return low


def draw_meter(strip, scale, lit, master, alone):
    """The whole element in screen pixels, unlit or lit. REAPER draws meters above everything else and always opaque, so it holds the
    colour of the strip, too. That is why a selected strip keeps the normal colour there."""
    look = strip.look
    m = Meter(look, strip.width, kit.Scale(scale), master, alone)
    image = Image.new("RGBA", (m.w, m.height), (*look["strip"], 255))
    line = int(scale)  # thickness of thin lines
    middle = m.rms + m.channel
    block_left = middle - m.bar - 2 * line
    block_right = middle + m.bar + line

    draw_peak_fields(strip, scale, image, m, lit)

    def draw_block(pen):
        colour = look["bar"] if look["edge"] else look["well"]
        pen.rect(block_left, m.above - line, block_right, m.height, colour, 1.5 * scale)

    draw_smooth(image, draw_block)

    if lit:
        pixels = image.load()
        columns = [
            *range(middle - m.bar - line, middle - line),
            *range(middle, middle + m.bar),
        ]
        for y in range(m.above, m.height):
            colour = bar_colour(look, (y - m.above) / (m.height - m.above))
            for x in columns:
                pixels[x, y] = (*colour, 255)
    if m.wide:
        draw_numbers(strip, scale, image, m, block_left)
    return image


def draw_smooth(image, draw):
    """draws with smooth edges into a picture whose units are screen pixels"""
    larger = 8
    layer = Image.new("RGBA", (image.width * larger, image.height * larger), CLEAR)
    draw(kit.Pen(layer, larger))
    image.alpha_composite(layer.resize(image.size, Image.BOX))


def draw_peak_fields(strip, scale, image, m, lit):
    """The master has two. In narrow strips the field is a lamp, too: there is no room for lit bars and a number"""
    look = strip.look
    colour = look["well"]
    if lit and not m.wide:
        colour = mix(colour, strip.p["rec"], 0.85)
    radius = look["radius"] if m.wide else 2.5
    if m.master and m.wide:
        lefts = [m.gap, m.gap + m.field_width + m.gap]
    elif m.wide:
        lefts = [m.gap]
    else:
        lefts = [pixels(2, scale)]

    def draw(pen):
        for x in lefts:
            bottom = m.field_top + m.field_height
            pen.rect(x, m.field_top, x + m.field_width, bottom, colour, radius * scale)

    draw_smooth(image, draw)


def draw_numbers(strip, scale, image, m, block_left):
    """a dash for every 3 dB left of the block, and for every 6 dB a longer one with its number. When the field ends right above, the 0
    stands below its dash instead of beside it"""
    look = strip.look
    dash_colour = (*mix(look["strip"], look["text"], 0.42), 255)
    number_colour = mix(look["strip"], look["text"], 0.68)
    line = int(scale)
    pixels = image.load()
    for db in range(0, MIN_DB - 1, 3):
        has_number = db % 6 == 0
        y = m.above + round((m.height - m.above) * db / MIN_DB)
        length = round(scale * (2.4 if has_number else 1))
        for x in range(block_left - length, block_left):
            for row in range(y, y + line):
                pixels[x, min(m.height - 1, row)] = dash_colour
        if has_number:

            def draw(pen):
                x = block_left - 2.6 * scale
                size = look["number_size"] * scale
                middle = 0.5 * line + (size * 0.4 if m.alone and db == 0 else 0)
                pen.text(x, y + middle, str(db), size, number_colour, anchor="rm")

            draw_smooth(image, draw)


# ---------------- Meter: the pictures for REAPER ----------------
# REAPER does not take the drawing as it is. It wants cells side by side, each for one channel: left and right unlit, left and right lit
# (the master has RMS cells beside them). The top 32 rows of a cell are the part above 0 dB, the rest are the bars (measured).
#
# It then scales the cell to the size on the screen: for each screen pixel it takes one place in the picture (that of the left edge of
# the pixel) and blends about two image pixels around it. So that nothing gets blurred, each screen pixel gets several image pixels,
# half of them before that place. Not more than necessary: REAPER unpacks every picture when it starts.

ROWS_ABOVE = 32  # REAPER's number
ROWS_PER_PIXEL = 4


def meter(strip):
    for scale in strip.c.scales:
        for alone in (False, True):
            files = strip.c.alone_files if alone else strip.c.files
            picture = meter_picture(strip, scale, False, alone)
            files[kit.image_path("mcp_vu.png", scale, strip.folder)] = picture
            picture = meter_picture(strip, scale, True, alone)
            files[kit.image_path("mcp_master_vu.png", scale, strip.folder)] = picture
        meter_surroundings(strip, scale)
    for name in ("meter_clip_v", "meter_clip_v_rms", "meter_clip_v_rms2"):
        strip.empty(name + ".png", 16, 8)
    strip.empty("meter_ol_v.png", 8, 8)


def meter_picture(strip, scale, master, alone):
    m = Meter(strip.look, strip.width, kit.Scale(scale), master, alone)
    columns_per_pixel = 4 if m.master or scale > 1.5 else 8
    # beside a gain reduction meter the left cell loses this column: one of a dash, before the bars
    if m.wide:
        spare_column = m.channel - m.bar - 4 * int(scale)
    else:
        spare_column = m.channel // 2

    cells = []
    for lit in (False, True):
        drawing = draw_meter(strip, scale, lit, master, alone)
        middle = m.rms + m.channel
        left = drawing.crop((m.rms, 0, middle, m.height))
        right = drawing.crop((middle, 0, middle + m.channel, m.height))
        cells.append(meter_cell(left, m.above, spare_column, columns_per_pixel))
        cells.append(meter_cell(right, m.above, None, columns_per_pixel))
    if not m.master:
        return kit.join(cells)

    # RMS left, peak left, peak right, RMS right, and the same lit. The RMS cells are 1 px wide, see
    # master.mcp.meter.vu.rmsdiv in the layout
    width, height = cells[0].size
    picture = Image.new("RGBA", (width * 8, height), (*strip.look["strip"], 255))
    for cell, place in zip(cells, (1, 2, 5, 6)):
        picture.paste(cell, (width * place, 0))
    return picture


def meter_cell(drawing, above, spare_column, columns_per_pixel):
    """One cell from the drawing of one channel. `above`: so many of its rows are above 0 dB.

    Beside a gain reduction meter REAPER draws a cell one pixel narrower. So the columns of the picture serve two cases: the places that
    REAPER takes for the full width hold the drawing as it is. Those for the narrower cell hold it without one column. In the left cell
    that is spare_column. In the right cell (spare_column None) it is the last one, and the field starts one pixel later."""
    pixels = drawing.width
    height = drawing.height
    width = columns_per_pixel * pixels

    # (place in the picture, column of the drawing for the bars, column for the part above 0 dB)
    places = [(columns_per_pixel * x, x, x) for x in range(pixels)]
    step = width / (pixels - 1)
    for x in range(pixels - 1):
        if spare_column is None:
            places.append((step * x, x, max(0, x - 1)))
        elif x < spare_column:
            places.append((step * x, x, x))
        else:
            places.append((step * x, x + 1, x))

    def widen(part, use, shift):
        """each column of the picture gets the column of the drawing whose place is nearest. use: 1 for the bars, 2 for above"""
        wide = Image.new("RGBA", (width, part.height))
        for x in range(width):
            nearest = min(places, key=lambda place: abs(place[0] - shift - x))
            column = nearest[use]
            wide.paste(part.crop((column, 0, column + 1, part.height)), (x, 0))
        return wide

    top = drawing.crop((0, 0, pixels, above))
    if above != ROWS_ABOVE:
        top = top.resize((pixels, ROWS_ABOVE), Image.BOX)
    top = widen(top, 2, 0)

    bars = widen(drawing.crop((0, above, pixels, height)), 1, 0.5)
    bars_height = bars.height * ROWS_PER_PIXEL
    bars = bars.resize((width, bars_height), Image.NEAREST)

    cell = Image.new("RGBA", (width, ROWS_ABOVE + bars_height))
    # half a pixel higher, for the blending. The last rows stay from the first time
    cell.paste(bars, (0, ROWS_ABOVE))
    cell.paste(bars.crop((0, ROWS_PER_PIXEL // 2, width, bars_height)), (0, ROWS_ABOVE))
    cell.paste(top, (0, 0))
    return cell


def meter_surroundings(strip, scale):
    """the gain reduction meter at the right edge, one pixel wide, and what is between it and the cells"""
    c = strip.c
    background = (*strip.look["strip"], 255)
    height = kit.Scale(scale)(METER_HEIGHT)

    # left half unlit, right half lit
    reduction = Image.new("RGBA", (8, height * 4), background)
    reduction.paste((168, 92, 230, 255), (4, 0, 8, height * 4))
    c._put("meter_strip_v_gr.png", scale, reduction, strip.folder)

    between = Image.new("RGBA", (4, 64), background)
    c._put("meter_bg_v.png", scale, between, strip.folder)
    c._put("meter_bg_mcp.png", scale, between, strip.folder)
    between = Image.new("RGBA", (4, 212), background)
    c._put("meter_bg_mcp_master.png", scale, between, strip.folder)

    # these would win over mcp_vu
    c._put("meter_strip_v.png", scale, None, strip.folder)
    c._put("meter_strip_v_rms.png", scale, None, strip.folder)


# ---------------- The rest ----------------


def number_field(strip):
    """for the volume"""

    def draw(pen, scale):
        pen.rect(0, 0, 16, 16, strip.look["well"], strip.look["radius"])

    strip.img("lg_mcp_box.png", 16, 16, draw, nine=(6, 6, 6, 6))


def backgrounds(strip):
    """where REAPER's own icons and the extended mixer stand"""

    def picture(name, colour):
        strip.img(name, 6, 6, lambda pen, scale: pen.rect(0, 0, 6, 6, colour))

    for name in ("mcp_iconbg", "mcp_mainiconbg", "mcp_extmixbg", "mcp_mainextmixbg"):
        picture(name + ".png", strip.look["strip"])
        picture(name + "sel.png", strip.look["sel"])


def mixer_menu(strip):
    """three lines. The master shows it as wide as its volume field"""
    look = strip.look
    normal = (look["widths"][0] - look["left"] - look["right"] - GAP) // 2
    width, height = min(strip.half, normal), strip.button_height
    x = width // 2
    top = height // 2 - 4

    def draw(pen, scale, state):
        strip.plate(pen, width, height, None, state)
        for y in (top, top + 3, top + 6):
            pen.rect(x - 7, y, x + 5, y + 1, look["text"])

    right = min(6, width - x - 7)  # a narrow button has no more room beside the lines
    strip.states("mixer_menu.png", width, height, draw, nine=(x + 6, 6, right, 6))


# REAPER lays them over the buttons, its own theme has shadows and texts there
OVERLAYS = """mcp_env mcp_env_read mcp_env_touch mcp_env_latch mcp_env_write mcp_env_preview
    mcp_io mcp_io_s mcp_io_r mcp_io_s_r mcp_io_dis mcp_io_s_dis mcp_io_r_dis mcp_io_s_r_dis
    mcp_mono mcp_stereo mcp_phase_norm mcp_phase_inv mixer_menu""".split()

# The layout draws these things with colours, or not at all
EMPTY = """mcp_bg mcp_bgsel mcp_mainbg mcp_mainbgsel mcp_folderbg mcp_folderbgsel
    mcp_namebg mcp_main_namebg mcp_main_namebg_sel mcp_idxbg mcp_idxbg_sel
    mcp_vol_label mcp_pan_label mcp_wid_label
    mcp_pan_knob_small mcp_pan_knob_large mcp_width_knob_small mcp_width_knob_large""".split()


def unused(strip):
    for name in EMPTY:
        strip.empty(name + ".png", 6, 6)
    for name in OVERLAYS:
        strip.empty(name + "_ol.png", 9, 9)


def colours(c):
    """of the texts that REAPER writes"""
    L = look(c)
    text, dim = L["text"], L["dim"]
    offline = (225, 150, 145)
    c.color("col_mixerbg", L["strip"] if L["edge"] else (24, 25, 27))
    c.color("mcp_fx_normal", text)
    c.color("mcp_fx_bypassed", (215, 215, 215) if L["edge"] else dim)
    c.color("mcp_fx_offlined", offline)
    c.color("mcp_sends_normal", text)
    c.color("mcp_sends_muted", dim)
    c.color("mcp_send_midihw", text)
    c.color("mcp_sends_levels", L["green"])
    c.color("mcp_fxparm_normal", text)
    c.color("mcp_fxparm_bypassed", dim)
    c.color("mcp_fxparm_offlined", offline)
    c.color("mcp_list_scrollbar", (160, 160, 160))
    c.color("mcp_list_scrollbar_mouseover", (200, 200, 200))
    c.raw("send_meter_tint_mode", kit.draw_mode(0))
    # REAPER's MIDI activity would be a green smudge beside the bars
    c.color("col_vumidi", L["strip"])
    # REAPER darkens this to 36.5 % for a line below the master's bars: so it is invisible. All meters have pictures, nothing
    # else uses it
    c.color("col_vubot", tuple(min(255, round(v / 0.365)) for v in L["strip"]))
