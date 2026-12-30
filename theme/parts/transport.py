"""Pictures of the control bar and of the row below it (REAPER's transport). Where they stand, what they do and when they are shown
is written in theme/rtconfig/8-transport.txt.

REAPER takes some pictures by their name (transport_play.png). Those that begin with cb_ are our own:

    cb_<icon>.png, cb_<icon>_on.png         buttons of the control bar, the icons are in icons.py
    cb_t_<icon>.png, cb_t_<icon>_on.png     buttons in the row below
    cb_m_<name>.png                         menus in the row below, REAPER writes the text
    cb_group.png, cb_t_group.png            the plate behind a group of buttons"""

import math
import os

from kit import BLACK, FONTS, WHITE, darken, lighten, mix, shade
from parts import icons

DISPLAY_HEIGHT = 42
DISPLAY_MENU_WIDTH = 15

# ---- the control bar

# Icons of the control bar that have a second picture for "on".
BAR_ICONS = "library inspector help toolbar smart mixer pencil replace tuner solo list notes loop files".split()
BAR_ICON_SIZE = 18
SKIP = (
    226,
    112,
    46,
)  # Skip Cycle, as the strip in the ruler: STRIP_SKIP in menus/reapertino_control_bar_state.lua

# ---- the row below: cells of 29 px, comfortable to hit, and in them plates of 21 px as in Logic
ROW_HEIGHT = 29
ROW_PLATE_TOP, ROW_PLATE_HEIGHT = 4, 21

# (icon, size of the icon, width of the button)
ROW_SWITCHES = [
    ("grid", 14, 27),
    ("rows", 15, 27),
    ("automation", 16, 27),
    ("crossfade", 14, 27),
    ("catch", 14, 30),
    ("power", 14, 26),
    ("wave", 15, 29),
]
ROW_TOOLS = [("pointer", 13, 27), ("marquee", 12, 27), ("razor", 14, 27)]
ROW_BUTTONS = [("fitv", 13, 27), ("fith", 13, 27)]  # never "on"
MENU_WIDTHS = {"edit": 53, "functions": 85, "view": 58}
VALUE_WIDTHS = {"snap": 114, "drag": 92}
ROW_INK = (224, 224, 224)

# The digits of the position. REAPER sizes the text by its element, and all characters of Noto Mono have one width, so every bar number can
# end at the same place, with dim zeros in front of it (these are pictures). The font has a single weight, too: REAPER asks for bold here,
# and most other fonts get much too heavy then.
DIGIT_FONT = os.path.join(FONTS, "NotoMono-Regular.ttf")
DIGIT_SIZE = 26.8  # as REAPER chooses it for an element of 340 x 34


def build(c):
    bar = Bar(c)
    transport_buttons(c, bar)  # transport_home, _play, _stop, _pause, _record, _repeat, ...
    record_mode_buttons(c, bar)  # transport_record_loop, transport_record_item
    bar_buttons(c, bar)  # cb_<icon>, cb_over
    bar_group(c, bar)  # cb_group
    display(c)  # cb_lcd, cb_chevron, cb_lcdfield
    display_zeros(c)  # cb_zero1, cb_zero2

    row = Row(c)
    row_plates(c, row)  # cb_t_group, cb_t_well
    row_buttons(c, row)  # cb_t_<icon>
    row_menus(c, row)  # cb_m_<name>
    row_zoom(c, row)  # cb_zoomv, cb_zoomh, cb_z_minus, cb_z_plus

    text_fields(c)  # transport_*_bg


# ---------------- Control bar ----------------


class Bar:
    """Sizes and colours of the buttons in the control bar, and the function that all of them are drawn with. A button that is on, or
    under the mouse, has a plate. In Logic 13 it is a pill, smaller than the button."""

    def __init__(self, c):
        self.c = c
        self.logic13 = c.variant == "dark13"
        if self.logic13:
            self.width, self.height, self.radius = (
                35,
                32,
                16,
            )  # a button; the radius is that of its group
            self.plate_width, self.plate_height, self.plate_radius = 28, 25, 12.5
        else:
            self.width, self.height, self.radius = 29, 26, 6
            self.plate_width, self.plate_height, self.plate_radius = 29, 24, 5
        self.ink = c.p["bar_icon"]
        self.record_ink = (255, 77, 68) if self.logic13 else (208, 44, 38)

    def draw_plate(self, pen, state, fill=None):
        """fill: the button is on"""
        if fill:
            colour = shade(fill, state, 0.12)
        elif state == 0:
            return
        elif self.logic13:
            colour = (*WHITE, (0, 26, 48)[state])
        else:
            colour = (*BLACK, (0, 22, 44)[state])
        x = (self.width - self.plate_width) / 2
        y = (self.height - self.plate_height) / 2
        pen.rect(x, y, x + self.plate_width, y + self.plate_height, colour, self.plate_radius)

    def background(self, state, fill=None):
        """the colour behind an icon"""
        if fill:
            return shade(fill, state, 0.12)
        return mix(self.c.p["bar_group"], WHITE if self.logic13 else BLACK, (0, 0.10, 0.19)[state])

    def button(self, name, icon, ink=None, fill=None):
        ink = ink or self.ink

        def draw(pen, scale, state):
            self.draw_plate(pen, state, fill)
            x = (self.width - BAR_ICON_SIZE) / 2
            y = (self.height - BAR_ICON_SIZE) / 2
            icons.draw(pen, icon, x, y, ink, BAR_ICON_SIZE, self.background(state, fill))

        self.c.states(name + ".png", self.width, self.height, draw)


def transport_buttons(c, bar):
    """the buttons that REAPER's transport has"""
    p = c.p
    green = p["bar_play"]
    bar.button("transport_home", "rew")
    bar.button("transport_end", "fwd")
    bar.button("transport_previous", "rew")
    bar.button("transport_next", "fwd")
    bar.button("transport_stop", "stop")
    bar.button("transport_pause", "pause")
    bar.button("transport_pause_on", "pause", WHITE, mix(green, (120, 120, 120), 0.35))
    bar.button("transport_play", "play")
    bar.button("transport_play_on", "play", WHITE, green)
    bar.button("transport_play_sync", "play", p["accent"])
    bar.button("transport_play_sync_on", "play", WHITE, p["accent"])
    bar.button("transport_record", "rec", bar.record_ink)
    bar.button("transport_record_on", "rec", WHITE, p["rec"])
    bar.button("transport_repeat_off", "cycle")
    bar.button("transport_repeat_on", "cycle", (40, 30, 8), p["cycle"])
    # REAPER lays these over the buttons
    for name in ("play", "play_sync", "record", "record_item", "record_loop"):
        c.empty(f"transport_{name}_ol.png", bar.width * 3, bar.height)


def record_mode_buttons(c, bar):
    """recording only in the time selection: a dot in brackets, only in the selected regions: a dot in a frame"""

    def draw_brackets(pen, x, y, ink):
        for angle in (0, 180):
            bracket = icons.rot([(3.4, 2), (1.2, 2), (1.2, 16), (3.4, 16)], angle)
            icons.ln(pen, [(x + dx, y + dy) for dx, dy in bracket], ink, 1.4)

    def draw_frame(pen, x, y, ink):
        icons.frame(pen, x + 1.4, y + 2.6, x + 16.6, y + 15.4, ink, 2, 1.4)

    def button(name, draw_around, ink, fill=None):
        def draw(pen, scale, state):
            bar.draw_plate(pen, state, fill)
            x = (bar.width - BAR_ICON_SIZE) / 2
            y = (bar.height - BAR_ICON_SIZE) / 2
            icons.dot(pen, x + 9, y + 9, 4.2, ink)
            draw_around(pen, x, y, ink)

        c.states(name + ".png", bar.width, bar.height, draw)

    button("transport_record_loop", draw_brackets, bar.record_ink)
    button("transport_record_loop_on", draw_brackets, WHITE, c.p["rec"])
    button("transport_record_item", draw_frame, bar.record_ink)
    button("transport_record_item_on", draw_frame, WHITE, c.p["rec"])


def bar_buttons(c, bar):
    """the buttons that ReaPertino adds"""
    p = c.p
    grey = (119, 119, 119) if bar.logic13 else darken(p["bar_group"], 0.42)
    for icon in BAR_ICONS:
        bar.button("cb_" + icon, icon)
        ink, fill = WHITE, grey
        if icon == "solo":
            ink, fill = (30, 30, 10), p["solo"]
        elif icon == "replace":
            fill = (184, 118, 24)
        bar.button(f"cb_{icon}_on", icon, ink, fill)

    # count-in and metronome
    for icon in ("count", "metro"):
        bar.button("cb_" + icon, icon, bar.ink if bar.logic13 else p["bar_metro"])
        bar.button(f"cb_{icon}_on", icon, WHITE, p["bar_metro"])

    bar.button("cb_capture", "capture" if bar.logic13 else "takes", bar.record_ink)
    bar.button("cb_play", "play")
    bar.button("cb_skip", "skip", (40, 30, 8), SKIP)

    def draw_over(pen, scale, state):
        bar.draw_plate(pen, state)

    # nothing, until the mouse is over it
    c.states("cb_over.png", bar.width, bar.height, draw_over)


def bar_group(c, bar):
    """the plate behind a group of buttons"""
    colour = c.p["bar_group"]

    def draw_box(pen, scale):
        pen.rect(0, 0, 40, bar.height, colour, bar.radius)

    def draw_glass(pen, scale):
        """Logic 13: a glass pill. A light line runs along the top and the bottom and ends in the round sides, below it is a soft glow.
        Set pixel by pixel in the large image, so it gets smooth edges, too."""
        width, height = pen.image.size
        pixels = pen.image.load()
        radius = height / 2
        for y in range(height):
            dy = y + 0.5 - radius
            for x in range(width):
                # distance from the middle line of the pill, and from there to its edge (in units)
                dx = min(0, x + 0.5 - radius) + max(0, x + 0.5 - (width - radius))
                distance = math.hypot(dx, dy)
                depth = (radius - distance) / pen.factor
                if depth < 0:
                    continue
                if depth >= 1:
                    light = 0.05 * math.exp(-(depth - 1) / 1.6)
                elif dy < 0:
                    light = 0.25
                else:
                    light = 0.145
                upright = (abs(dy) / max(distance, 1e-6)) ** 3  # 1 at the top and the bottom
                pixels[x, y] = (*mix(colour, WHITE, upright * light), 255)

    side = int(bar.radius) + 2
    middle = bar.height // 2 - 1
    draw = draw_glass if bar.logic13 else draw_box
    c.img("cb_group.png", 40, bar.height, draw, nine=(side, middle, side, middle))


# ---------------- Display ----------------


def display(c):
    p = c.p
    radius = 10 if c.variant == "dark13" else 5

    def draw_display(pen, scale):
        pen.rect(0, 0, 28, DISPLAY_HEIGHT, p["lcd"], radius)

    def draw_menu(pen, scale, state):
        ink = (p["lcd_text"], WHITE, p["lcd_dim"])[state]
        icons.ln(pen, [(3.4, 18.8), (7.4, 22.8), (11.4, 18.8)], ink, 1.7)

    def draw_field(pen, scale, state):
        """over a number that can be changed; REAPER stretches it"""
        if state:
            pen.rect(1, 0, 19, 14, (*WHITE, 26 * state), 3)

    c.img("cb_lcd.png", 28, DISPLAY_HEIGHT, draw_display, nine=(13, 13, 13, 13))
    c.states("cb_chevron.png", DISPLAY_MENU_WIDTH, DISPLAY_HEIGHT, draw_menu)
    c.states("cb_lcdfield.png", 20, 14, draw_field)


def display_zeros(c):
    """the dim zeros in front of the bar number, one and two"""
    ink = (34, 37, 39) if c.variant == "dark13" else (53, 57, 65)
    digit_width = 16
    for count in (1, 2):

        def draw(pen, scale):
            for i in range(count):
                pen.text(
                    digit_width * i + 0.5, 22.3, "0", DIGIT_SIZE, ink, anchor="ls", font=DIGIT_FONT
                )

        c.img(f"cb_zero{count}.png", digit_width * count, 28, draw)


# ---------------- The row below the control bar ----------------


class Row:
    """colours of the row, and the plate of its buttons"""

    def __init__(self, c):
        self.logic13 = c.variant == "dark13"
        self.face = (54, 54, 54) if self.logic13 else (88, 88, 88)  # a group of buttons
        self.well = (30, 30, 30) if self.logic13 else (60, 60, 60)  # a field with a value
        self.arrow = ROW_INK if self.logic13 else (170, 170, 170)
        self.radius = 5 if self.logic13 else 4

    def draw_plate(self, pen, x0, x1, colour):
        bottom = ROW_PLATE_TOP + ROW_PLATE_HEIGHT
        pen.rect(x0, ROW_PLATE_TOP, x1, bottom, colour, self.radius)


def row_plates(c, row):
    def draw_group(pen, scale):
        row.draw_plate(pen, 0, 20, row.face)

    def draw_well(pen, scale):
        row.draw_plate(pen, 0, 20, row.well)

    c.img("cb_t_group.png", 20, ROW_HEIGHT, draw_group, nine=(8, 13, 8, 13))
    c.img("cb_t_well.png", 20, ROW_HEIGHT, draw_well, nine=(8, 13, 8, 13))


def row_buttons(c, row):
    def button(name, icon, size, width, fill=None):
        """fill: the button is on"""

        def draw(pen, scale, state):
            if fill:
                background = shade(fill, state, 0.12)
                row.draw_plate(pen, 0, width, background)
            else:
                background = mix(row.face, WHITE, (0, 0.10, 0.18)[state])
                if state:
                    row.draw_plate(pen, 0, width, (*WHITE, (0, 26, 46)[state]))
            x = (width - size) / 2
            y = (ROW_HEIGHT - size) / 2
            icons.draw(pen, icon, x, y, WHITE if fill else ROW_INK, size, background)

        c.states(name + ".png", width, ROW_HEIGHT, draw)

    for icon, size, width in ROW_SWITCHES:
        button("cb_t_" + icon, icon, size, width)
        button(f"cb_t_{icon}_on", icon, size, width, c.p["tb_on"])
    for icon, size, width in ROW_TOOLS:  # Logic does not light its tools
        button("cb_t_" + icon, icon, size, width)
        button(f"cb_t_{icon}_on", icon, size, width, lighten(row.face, 0.17))
    for icon, size, width in ROW_BUTTONS:
        button("cb_t_" + icon, icon, size, width)


def row_menus(c, row):
    """REAPER draws the text, so here are only the arrows, and a plate under the mouse"""

    def button(name, width, draw_arrows):
        def draw(pen, scale, state):
            if state:
                row.draw_plate(pen, 0, width, (*WHITE, (0, 26, 46)[state]))
            draw_arrows(pen, width)

        c.states(f"cb_m_{name}.png", width, ROW_HEIGHT, draw)

    def draw_down(pen, width):
        x = width - 15
        y = ROW_PLATE_TOP + 9
        icons.ln(pen, [(x - 3.4, y), (x, y + 3.4), (x + 3.4, y)], row.arrow, 1.3)

    def draw_up_and_down(pen, width):
        left, middle, right = width - 14.2, width - 11.4, width - 8.6
        y = ROW_PLATE_TOP + 10.5
        up = [(left, y - 1.6), (middle, y - 4.4), (right, y - 1.6)]
        down = [(left, y + 1.6), (middle, y + 4.4), (right, y + 1.6)]
        icons.ln(pen, up, ROW_INK, 1.3)
        icons.ln(pen, down, ROW_INK, 1.3)

    for name, width in MENU_WIDTHS.items():
        button(name, width, draw_down)
    for name, width in VALUE_WIDTHS.items():
        button(name, width, draw_up_and_down)


def row_zoom(c, row):
    """beside the zoom sliders: their signs, and the buttons minus and plus"""
    for icon in ("zoomv", "zoomh"):

        def draw_sign(pen, scale):
            icons.draw(pen, icon, 1.5, (ROW_HEIGHT - 13) / 2, row.arrow, 13)

        c.img(f"cb_{icon}.png", 16, ROW_HEIGHT, draw_sign)

    for name in ("minus", "plus"):

        def draw_button(pen, scale, state):
            if state:
                row.draw_plate(pen, 1, 21, (*WHITE, (0, 30, 52)[state]))
            icons.draw(pen, name + "thin", 4, (ROW_HEIGHT - 14) / 2, ROW_INK, 14)

        c.states(f"cb_z_{name}.png", 22, ROW_HEIGHT, draw_button)


# ---------------- Text fields ----------------


def text_fields(c):
    """REAPER draws these itself"""
    lcd = c.p["lcd"]
    for name in ("transport_bpm_bg", "transport_group_bg", "transport_edit_bg"):
        c.img(
            name + ".png",
            8,
            8,
            lambda pen, scale: pen.rect(0, 0, 8, 8, lcd),
            nine=(3, 3, 3, 3),
        )
    c.font("trans_font", 20, "Noto Mono", 400)
    c.color("col_trans_bg", lcd)
    c.color("col_trans_fg", c.p["lcd_text"])
    c.color("col_transport_editbk", lcd)
