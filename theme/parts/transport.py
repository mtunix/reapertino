"""Pictures of the control bar and of the row below it (REAPER's transport). Where they stand, what they do and when they are shown
is written in theme/rtconfig/8-transport.txt.

REAPER takes most pictures by their file name (transport_play.png). Those that begin with cb_ are our own: "cb_<icon>.png" and "cb_<icon>_on.png"."""

import math
import os

from kit import FONTS, darken, lighten, mix
from parts import icons
from PIL import ImageFont

DISPLAY_HEIGHT = 42
DISPLAY_MENU_WIDTH = 15

# Icons of the control bar that have a second picture for "on".
BAR_ICONS = "library inspector help toolbar smart mixer pencil replace tuner solo list notes loop files".split()

# Icons of the row below: (icon, size of the icon, width of the button)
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

# The digits of the position. REAPER sizes the text by its element, and all characters of Noto Mono have one width, so every bar number can
# end at the same place, with dim zeros in front of it (these are pictures). The font has a single weight, too: REAPER asks for bold here,
# and most other fonts get much too heavy then.
DIGIT_FONT = os.path.join(FONTS, "NotoMono-Regular.ttf")
DIGIT_SIZE = 26.8  # as REAPER chooses it for an element of 340 x 34


def build(c):
    p = c.p
    dark = c.variant == "dark13"
    grp, ink = p["bar_group"], p["bar_icon"]
    W = (255, 255, 255)
    # one button, height of a group, its corners
    CW, GH, R = (35, 32, 16) if dark else (29, 26, 6)
    # plate of a button that is on: a pill inside the group in Logic 13
    PW, PH, PR = (28, 25, 12.5) if dark else (CW, GH - 2, 5)
    # ---- images
    hover = lambda i: W + ([0, 26, 48][i],) if dark else (0, 0, 0, [0, 22, 44][i])

    def plate(d, i, fill, w, on):
        x = (w - PW) / 2 if w != CW or dark else 0
        y = (GH - PH) / 2
        if on:
            d.rect(x, y, x + PW, y + PH, [fill, lighten(fill, 0.12), darken(fill, 0.18)][i], PR)
        elif i:
            d.rect(x, y, x + PW, y + PH, hover(i), PR)

    def cell(d, i, name, ink, fill=None, w=CW):
        """one button state; fill = colour of the switched-on plate"""
        plate(d, i, fill, w, bool(fill))
        back = (
            [fill, lighten(fill, 0.12), darken(fill, 0.18)][i]
            if fill
            else mix(grp, W if dark else (0, 0, 0), [0, 0.10, 0.19][i])
        )
        icons.draw(d, name, (w - 18) / 2, (GH - 18) / 2, ink, 18, back)

    def button(img, name, ink=ink, fill=None, w=CW):
        c.states(img + ".png", w, GH, lambda d, u, i: cell(d, i, name, ink, fill, w))

    red, on = p["rec"], p["bar_play"]
    recink = (208, 44, 38) if not dark else (255, 77, 68)
    button("transport_home", "rew")
    button("transport_end", "fwd")
    button("transport_previous", "rew")
    button("transport_next", "fwd")
    button("transport_stop", "stop")
    button("transport_pause", "pause")
    button("transport_pause_on", "pause", W, mix(on, (120, 120, 120), 0.35))
    button("transport_play", "play")
    button("transport_play_on", "play", W, on)
    button("transport_play_sync", "play", p["accent"])
    button("transport_play_sync_on", "play", W, p["accent"])
    button("transport_record", "rec", recink)
    button("transport_record_on", "rec", W, red)

    def rec(img, kind, ink, fill=None):
        def f(d, u, i):
            plate(d, i, fill, CW, bool(fill))
            x, y = (CW - 18) / 2, (GH - 18) / 2
            icons.dot(d, x + 9, y + 9, 4.2, ink)
            if kind == "loop":
                for s in (0, 180):
                    pts = [(3.4, 2), (1.2, 2), (1.2, 16), (3.4, 16)]
                    icons.ln(d, [(x + a, y + b) for a, b in icons.rot(pts, s)], ink, 1.4)
            else:
                icons.frame(d, x + 1.4, y + 2.6, x + 16.6, y + 15.4, ink, 2, 1.4)

        c.states(img + ".png", CW, GH, f)

    for k in ("loop", "item"):
        rec(f"transport_record_{k}", k, recink)
        rec(f"transport_record_{k}_on", k, W, red)
    button("transport_repeat_off", "cycle")
    button("transport_repeat_on", "cycle", (40, 30, 8), p["cycle"])
    for n in ("play", "play_sync", "record", "record_item", "record_loop"):
        c.img(f"transport_{n}_ol.png", CW * 3, GH, lambda d, u: None)

    def capsule(d, u):
        if not dark:
            d.rect(0, 0, 40, GH, grp, R)
            return
        # Logic 13: a glass pill. A light line along the top and the bottom that ends in the round
        # sides, below it a soft glow
        w, h = d.im.size
        q = d.f
        px = d.im.load()
        rr = h / 2
        for y in range(h):
            dy = y + 0.5 - rr
            for x in range(w):
                dx = min(0, x + 0.5 - rr) + max(0, x + 0.5 - (w - rr))
                e = math.hypot(dx, dy)
                t = (rr - e) / q
                if t < 0:
                    continue
                up = (abs(dy) / max(e, 1e-6)) ** 3
                l = up * ((0.25 if dy < 0 else 0.145) if t < 1 else 0.05 * math.exp(-(t - 1) / 1.6))
                px[x, y] = mix(grp, W, l) + (255,)

    # nothing, until the mouse is over it
    c.states(
        "cb_over.png",
        CW,
        GH,
        lambda d, u, i: (
            d.rect((CW - PW) / 2, (GH - PH) / 2, (CW + PW) / 2, (GH + PH) / 2, hover(i), PR)
            if i
            else None
        ),
    )
    c.img("cb_group.png", 40, GH, capsule, (int(R) + 2, GH // 2 - 1, int(R) + 2, GH // 2 - 1))
    c.img(
        "cb_lcd.png",
        28,
        DISPLAY_HEIGHT,
        lambda d, u: d.rect(0, 0, 28, DISPLAY_HEIGHT, p["lcd"], 10 if dark else 5),
        (13, 13, 13, 13),
    )
    purple = ink if dark else p["bar_metro"]
    sel = (119, 119, 119) if dark else mix(grp, (0, 0, 0), 0.42)
    lit = {"solo": p["solo"], "replace": (184, 118, 24)}
    for n in BAR_ICONS:
        button("cb_" + n, n)
        button(f"cb_{n}_on", n, (30, 30, 10) if n == "solo" else W, lit.get(n, sel))
    for n in ("count", "metro"):
        button("cb_" + n, n, purple)
        button(f"cb_{n}_on", n, W, p["bar_metro"])
    button("cb_capture", "capture" if dark else "takes", (255, 77, 68) if dark else recink)
    button("cb_play", "play")
    c.states(
        "cb_chevron.png",
        DISPLAY_MENU_WIDTH,
        DISPLAY_HEIGHT,
        lambda d, u, i: icons.ln(
            d, [(3.4, 18.8), (7.4, 22.8), (11.4, 18.8)], [p["lcd_text"], W, p["lcd_dim"]][i], 1.7
        ),
    )
    # REAPER stretches it
    c.states(
        "cb_lcdfield.png",
        20,
        14,
        lambda d, u, i: d.rect(1, 0, 19, 14, W + (26 * i,), 3) if i else None,
    )
    zero = (34, 37, 39) if dark else (53, 57, 65)
    for n in (1, 2):
        c.img(
            f"cb_zero{n}.png",
            16 * n,
            28,
            lambda d, u, n=n: [
                d.d.text(
                    tuple(d.q(16 * i + 0.5, 22.3)),
                    "0",
                    font=ImageFont.truetype(DIGIT_FONT, DIGIT_SIZE * d.f),
                    fill=zero + (255,),
                    anchor="ls",
                )
                for i in range(n)
            ],
        )
    # ---- the row above the tracks: cells of 29 px (comfortable to hit), the plates in them are 21 px high as in Logic
    TH, PY = 29, 4
    face, back = ((54, 54, 54), p["tb"]) if dark else ((88, 88, 88), p["tb"])
    blue = p["tb_on"]
    tint = (224, 224, 224)
    tr = 5 if dark else 4
    well = (30, 30, 30) if dark else (60, 60, 60)
    P = lambda d, x0, x1, f: d.rect(x0, PY, x1, PY + 21, f, tr)
    c.img("cb_t_group.png", 20, TH, lambda d, u: P(d, 0, 20, face), (8, 13, 8, 13))
    c.img("cb_t_well.png", 20, TH, lambda d, u: P(d, 0, 20, well), (8, 13, 8, 13))

    def tool(img, name, w, size, on=None):
        def f(d, u, i):
            b = (
                [on, lighten(on, 0.12), darken(on, 0.18)][i]
                if on
                else mix(face, W, [0, 0.10, 0.18][i])
            )
            if on or i:
                P(d, 0, w, b if on else W + ([0, 26, 46][i],))
            icons.draw(d, name, (w - size) / 2, (TH - size) / 2, W if on else tint, size, b)

        c.states(img + ".png", w, TH, f)

    for n, size, width in ROW_SWITCHES + ROW_TOOLS + ROW_BUTTONS:
        tool("cb_t_" + n, n, width, size)
    for n, size, width in ROW_SWITCHES:
        tool(f"cb_t_{n}_on", n, width, size, blue)
    for n, size, width in ROW_TOOLS:  # Logic does not light its tools
        tool(f"cb_t_{n}_on", n, width, size, lighten(face, 0.17))

    def drop(img, w, kind):
        """a text button: the text is drawn by REAPER"""

        def f(d, u, i):
            if i:
                P(d, 0, w, W + ([0, 26, 46][i],))
            if kind == "menu":
                icons.ln(
                    d,
                    [(w - 18.4, PY + 9), (w - 15, PY + 12.4), (w - 11.6, PY + 9)],
                    tint if dark else (170, 170, 170),
                    1.3,
                )
            else:
                for s in (-1, 1):
                    icons.ln(
                        d,
                        [
                            (w - 14.2, PY + 10.5 + s * 1.6),
                            (w - 11.4, PY + 10.5 + s * 4.4),
                            (w - 8.6, PY + 10.5 + s * 1.6),
                        ],
                        tint,
                        1.3,
                    )

        c.states(img + ".png", w, TH, f)

    for n, w in MENU_WIDTHS.items():
        drop("cb_m_" + n, w, "menu")
    drop("cb_m_snap", 114, "value")
    drop("cb_m_drag", 92, "value")
    for n in ("zoomv", "zoomh"):
        c.img(
            f"cb_{n}.png",
            16,
            TH,
            lambda d, u, n=n: icons.draw(
                d, n, 1.5, (TH - 13) / 2, tint if dark else (170, 170, 170), 13
            ),
        )
    for n in ("minus", "plus"):
        c.states(
            f"cb_z_{n}.png",
            22,
            TH,
            lambda d, u, i, n=n: (
                P(d, 1, 21, W + ([0, 30, 52][i],)) if i else None,
                icons.draw(d, n + "thin", 4, (TH - 14) / 2, tint, 14),
            ),
        )
    # text fields that REAPER draws itself
    for n in ("transport_bpm_bg", "transport_group_bg", "transport_edit_bg"):
        c.img(n + ".png", 8, 8, lambda d, u: d.rect(0, 0, 8, 8, p["lcd"]), (3, 3, 3, 3))
    c.font("trans_font", 20, "Noto Mono", 400)
    c.color("col_trans_bg", p["lcd"])
    c.color("col_trans_fg", p["lcd_text"])
    c.color("col_transport_editbk", p["lcd"])
