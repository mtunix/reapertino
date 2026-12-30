"""Pictures of the automation lanes below a track (envelope panels). Where they stand is written in theme/rtconfig/6-envelopes.txt.

After Logic: name and value in dark fields with coloured text, and a white cross at the left that hides the lane. REAPER's lanes can do
more, so there are also a power switch at the left end of the name, a slider under the volume of the track, a record button under its pan
knob, and buttons for learning a controller and for modulation. Buttons, thumb and knob are those of the track headers (tcp.py)."""

import math

from kit import ROUND_LEFT, ROUND_RIGHT, WHITE, mix, pixels
from parts.tcp import (
    BUTTON_HEIGHT,
    KNOB,
    THUMB,
    buttons,
    fade,
    groove,
    knob,
    look,
    plate,
    power_sign,
    text_button,
    thumb,
)


def build(c):
    power(c)  # envcp_bypass_*
    arm(c)  # envcp_arm_*
    learn(c)  # envcp_learn*
    modulation(c)  # envcp_parammod*
    hide(c)  # envcp_hide
    slider(c)  # envcp_fader*, reapertino_pill_env
    name_and_value(c)  # reapertino_env_*, reapertino_fade_env
    knob(c, "envcp_knob_stack.png")
    background(c)  # envcp_bg*
    c.empty("envcp_knob_small.png", KNOB, KNOB)
    c.empty("envcp_namebg.png", 12, 12)


# ---------------- Buttons ----------------


def power(c):
    """blue while the envelope works. REAPER calls that "bypass off" """

    def button(name, fill, ink):
        def draw(pen, scale, state):
            colour = plate(c, state, fill, 0.12, 0)
            pen.rect(0, 0, 18, BUTTON_HEIGHT, colour, r=4, corners=ROUND_LEFT)
            power_sign(pen, 9, ink)

        buttons(c, name, 18, BUTTON_HEIGHT, draw)

    button("envcp_bypass_off", c.track["fx"], WHITE)
    button("envcp_bypass_on", None, c.p["text_dim"])


def arm(c):
    """a dot: moves of the fader are written into this envelope"""
    red = c.p["rec"]

    def button(name, fill, ink):
        def draw(pen, scale, state):
            pen.rect(0, 0, 18, BUTTON_HEIGHT, plate(c, state, fill, 0.12, 0), r=4)
            pen.oval(5.5, 5, 12.5, 12, ink)

        buttons(c, name, 18, BUTTON_HEIGHT, draw)

    button("envcp_arm_off", None, mix(red, WHITE, 0.15))
    button("envcp_arm_on", red, WHITE)


def learn(c):
    text_button(c, "envcp_learn", "L", corners=ROUND_LEFT, size=10, line=True)
    text_button(c, "envcp_learn_on", "L", corners=ROUND_LEFT, fill=c.p["accent"], size=10)


def modulation(c):
    """a wave"""
    wave = []
    for i in range(41):
        x = i * 0.25
        wave.append((4 + x, 8.5 - 3 * math.sin(x / 10 * 2 * math.pi)))

    def button(name, fill):
        def draw(pen, scale, state):
            colour = plate(c, state, fill, 0, 0)
            pen.rect(0, 0, 18, BUTTON_HEIGHT, colour, r=4, corners=ROUND_RIGHT)
            pen.line(wave, c.p["text"], 1.2)

        buttons(c, name, 18, BUTTON_HEIGHT, draw)

    button("envcp_parammod", None)
    button("envcp_parammod_on", c.p["accent"])


def hide(c):
    """a round button with a cross, on whole pixels of the screen"""
    normal = WHITE if c.variant == "dark13" else (225, 225, 225)
    colours = (normal, WHITE, (190, 190, 190))

    def draw(pen, scale, state):
        size = pixels(13, scale) / scale
        left = (18 - size) / 2
        top = (BUTTON_HEIGHT - size) / 2
        pen.oval(left, top, left + size, top + size, colours[state])
        x = left + size / 2
        y = top + size / 2
        pen.line([(x - 2.6, y - 2.6), (x + 2.6, y + 2.6)], c.p["header"], 1.3)
        pen.line([(x - 2.6, y + 2.6), (x + 2.6, y - 2.6)], c.p["header"], 1.3)

    buttons(c, "envcp_hide", 18, BUTTON_HEIGHT, draw)


# ---------------- Slider and fields ----------------


def slider(c):
    """as the volume of a track: the groove is a picture of the layout"""
    c.img("envcp_fader.png", THUMB, BUTTON_HEIGHT, lambda pen, scale: thumb(c, pen, scale))
    c.empty("envcp_faderbg.png", 24, BUTTON_HEIGHT)
    groove(c, "reapertino_pill_env.png")


def name_and_value(c):
    well = look(c)["well"]

    def field(name, radius):
        def draw(pen, scale):
            pen.rect(0, 0, 24, BUTTON_HEIGHT, well, r=radius)

        c.img(name, 24, BUTTON_HEIGHT, draw, nine=(6, 6, 6, 6))

    field("reapertino_env_name.png", 4)
    field("reapertino_env_value.png", 1)
    fade(c, "reapertino_fade_env.png", well)


def background(c):
    c.img("envcp_bg.png", 8, 8, lambda pen, scale: pen.rect(0, 0, 8, 8, c.p["header"]))
    c.img("envcp_bgsel.png", 8, 8, lambda pen, scale: pen.rect(0, 0, 8, 8, c.p["header_sel"]))
