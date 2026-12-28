"""Mixer: channel strip (mcp.*) and master strip (master.mcp.*), built after Logic's. From top to bottom:
Audio FX button, input, inserts, sends, output, automation mode, icon, pan, number fields, fader with scale and meter, R I, M S, name.

As in Logic the fader has one length (H) at every height of the mixer, and nothing stands beside it: a higher mixer shows more rows above it, a lower one fewer.
Two number fields as wide as the buttons M and S: volume at the left, peak at the right. REAPER writes the peak number into the top of the meter and draws a
meter always opaque and above everything else. So the meter is as wide as the peak field, and its picture holds all that Logic shows there: the field, the
space below it, the numbers and the dark block with the two bars. With one length each pixel of the picture is one pixel of the screen.

Three widths: the default, "Narrow" and "Wide". Each width has its own image folder, because the button images contain text and must not be stretched.
Fader ticks are separate elements placed by formula, so they stay sharp and stay true at every height."""

import math
import kit
from kit import lighten, darken, mix, border
from parts import symbols

# REAPER's fader law, measured with reaper.DB2SLIDER (0..1000 for -inf..+12 dB)
LAW = {
    12: 1000,
    9: 924.5,
    6: 852.29,
    3: 782.76,
    0: 716,
    -3: 652.84,
    -6: 592.85,
    -9: 536.1,
    -12: 483.95,
    -15: 435.38,
    -18: 390.8,
    -24: 313.3,
    -30: 250.09,
    -36: 199.6,
    -42: 158.9,
    -48: 126.3,
    -60: 79.48,
    -150: 0,
}
MAJOR = {12, 6, 0, -6, -12, -24, -42, -150}
ROW = 16  # slot row height
# height of a meter from the peak field to the lower end of the bars. The master has a line with the
# RMS value below it
H, RMS = 140, 12
LOWER = ((186, 120), (166, 100), (146, 66))  # strips lower than the first number have a shorter one
LOW = 112  # height of the lowest strip
# range of all meters, see install.py: the 18 dB above 0 are the place of the peak field and the
# space below it
MAXDB, MINDB = 18, 62
# tile of tracks without a colour, the same as in the track list. The name bar is the same grey, in
# dark13 darker so that the white name reads well
NOCOLOR = (128, 134, 140)


def look(c):
    """colours per variant that the palette does not hold"""
    p = c.p
    if c.variant == "classic":
        return dict(
            strip=(87, 87, 87),
            sel=(115, 115, 115),
            sep=(70, 70, 70),
            btn=(102, 102, 102),
            btnsel=(130, 130, 130),
            r=3,
            edge=True,
            fx=(38, 110, 183),
            green=(83, 216, 106),
            touch=(183, 142, 44),
            latch=(189, 102, 23),
            write=(190, 40, 36),
            well=(57, 57, 57),
            empty=(80, 80, 80),
            bar=(48, 48, 48),
            text=(240, 240, 240),
            dim=(170, 170, 170),
            knob=(134, 134, 134),
            bh=17,
            x=5,
            end=6,
            widths=(72, 50, 104),
            num=7.2,
            ring=(57, 57, 57),
            pointer=(10, 10, 10),
            name=NOCOLOR,
            master=(164, 26, 136),
            read=(103, 232, 125),
            th=38,
            tw=15,
            mid=17,
        )
    return dict(
        strip=(38, 38, 38),
        sel=(64, 64, 64),
        sep=(60, 60, 60),
        btn=(55, 55, 55),
        btnsel=(74, 75, 77),
        r=5,
        edge=False,
        fx=(0, 100, 179),
        green=(0, 213, 68),
        touch=(183, 142, 44),
        latch=(189, 102, 23),
        # th, tw, mid: fader cap with shadow, row of its line. bh: height of buttons and fields,
        # x, end: margins left and right. Widths so that a field has an odd number of pixels, as
        # the meter
        write=(190, 40, 36),
        well=(22, 22, 22),
        empty=(30, 30, 30),
        bar=(17, 17, 18),
        text=(240, 240, 240),
        dim=(150, 150, 150),
        knob=(104, 104, 104),
        bh=18,
        x=4,
        end=4,
        widths=(77, 49, 105),
        num=7.8,
        ring=(8, 8, 8),
        pointer=(240, 240, 240),
        name=(100, 105, 110),
        master=(177, 0, 137),
        read=(0, 200, 70),
        th=33,
        tw=17,
        mid=15,
    )


GAP = 3  # between two fields or buttons side by side
# width of the gain reduction meter at the right edge: the odd pixel, so that it takes nothing from
# the bars
GR = 1


def peak(H):
    """height of the part of a meter above 0 dB, H screen pixels high without the RMS line (measured). REAPER writes the peak number into its middle"""
    return int(H * (MAXDB + 0.1) / (MAXDB + MINDB + 0.1)) + 1


class Meter:
    """places in screen pixels for one width, scale k: x left edge, w width, c one channel, n fields"""

    def __init__(s, L, W, k, master=False):
        s.k = k
        s.wide = W >= 70
        s.master = master and s.wide
        gap, x = GAP, L["x"]
        s.gap = k(gap)
        s.W = 104 if s.master else W
        right = s.W - L["end"]
        cw = W - x - L["end"]
        s.cw = cw
        s.half = (cw - gap) // 2
        # width of a number field
        s.field = (right - x - 2 * gap) // 3 if s.master else s.half if s.wide else 27
        # q: height of the digits, they stand in the middle of the field
        s.a = peak(k(H))
        s.fh = k(L["bh"])
        s.H = k(H)
        s.bar = k(4)
        q = (8, 11, 15)[(1, 1.5, 2).index(k.f)]
        s.t = s.text(s.H) + 1 - q - (s.fh - q) // 2
        if s.master:
            f = k(s.field)
            s.f = f
            s.c = (2 * f + 3 * s.gap - 2) // 2
            s.w = 2 * s.c + 2
        elif s.wide:
            s.f = k(s.field)
            s.c = (s.f + 2 * s.gap - 1) // 2
            s.w = 2 * s.c + 1
        # not thinner: REAPER draws very narrow meters without their picture
        else:
            s.c = k(7)
            s.w = 2 * s.c + 1
            s.f = s.w - 2 * k(2)
        s.x = (
            k(right) + s.gap - (2 * s.f + 3 * s.gap if s.master else s.f + 2 * s.gap)
            if s.wide
            else k(right + 2) - s.w
        )

    def text(s, H):
        """row of the last line of the digits of the peak number, from the top of the meter"""
        z = (1, 1.5, 2).index(s.k.f)
        return (8, 12, 16)[z] + max(0, (peak(H) - (11, 16, 21)[z]) // 2)


def images(c, L, W, sub, put):
    """put(name,w,h,draw,n=1,vertical=False,nine=None)"""
    M1 = Meter(L, W, kit.Scale(1))
    cw, half = M1.cw, M1.half
    p = c.p
    R = L["r"]
    BH = L["bh"]
    TH, TW, MID = L["th"], L["tw"], L["mid"]

    def cutout(d, x0, y0, x1, y1, r):
        from PIL import Image, ImageDraw

        m = Image.new("L", d.im.size, 0)
        ImageDraw.Draw(m).rounded_rectangle(
            (x0 * d.f, y0 * d.f, x1 * d.f - 1, y1 * d.f - 1), r * d.f, fill=255
        )
        d.im.paste((0, 0, 0, 0), (0, 0), m)

    def pill(d, w, h, col, i=0, r=None, x=0, y=0, corners=None):
        r = R if r is None else r
        # grey buttons are translucent white: they get lighter on a selected strip, as in Logic
        if col == L["btn"]:
            v = (23, 40, 10)[i]
            if L["edge"]:
                d.rect(x, y, x + w, y + h, (0, 0, 0, 70), r, corners=corners)
                d.rect(x, y, x + w, y + h - 0.7, (255, 255, 255, v + 20), r, corners=corners)
                d.rect(x, y + 0.7, x + w, y + h - 0.7, (255, 255, 255, v), r, corners=corners)
            else:
                d.rect(x, y, x + w, y + h, (255, 255, 255, v - 3), r, corners=corners)
            return
        col = lighten(col, 0.10) if i == 1 else darken(col, 0.18) if i == 2 else col
        if L["edge"]:
            d.rect(x, y + 0.5, x + w, y + h, darken(L["strip"], 0.35) + (190,), r, corners=corners)
            d.rect(x, y, x + w, y + h - 0.5, lighten(col, 0.16), r, corners=corners)
            d.rect(x, y + 0.6, x + w, y + h - 0.5, col, r, corners=corners)
        else:
            d.rect(x, y, x + w, y + h, col, r, corners=corners)

    def button(name, w, h, t, col, fg, size=11, weight=500, glyph=None, corners=None):
        def dr(d, u, i):
            pill(d, w, h, col, i, corners=corners)
            if t:
                d.text(w / 2, h / 2, t, size, fg, weight)
            if glyph:
                glyph(d, w, h, fg)

        put(name, w, h, dr, 3)

    B, T = L["btn"], L["text"]
    black = (20, 20, 20)
    # M S R I
    button("mcp_mute_off.png", half, BH, "M", B, T, 11.5)
    button("mcp_mute_on.png", half, BH, "M", p["mute"], T, 11.5)
    button("mcp_solo_off.png", half, BH, "S", B, T, 11.5)
    button("mcp_solo_on.png", half, BH, "S", p["solo"], black, 11.5)

    def sd(d, w, h, fg):
        d.line([(w / 2 - 7, h / 2), (w / 2 + 7, h / 2)], p["rec"], 1.6)

    button("mcp_solodefeat_on.png", half, BH, "S", B, T, 11.5, glyph=sd)
    a = half // 2 + 1
    b = half - a
    lc = ["top-left"]
    LEFT = (True, False, False, True)
    RIGHT = (False, True, True, False)

    def auto(d, w, h, fg):
        d.oval(w - 5, 2, w - 2.5, 4.5, p["rec"])

    for n, col, g in (
        ("off", B, None),
        ("on", p["rec"], None),
        ("norec", mix(p["rec"], B, 0.45), None),
        ("auto", B, auto),
        ("auto_on", p["rec"], None),
        ("auto_norec", mix(p["rec"], B, 0.45), None),
    ):
        button(f"mcp_recarm_{n}.png", a, BH, "R", col, T, 11, glyph=g, corners=LEFT)
    for n, fg in (("off", T), ("on", p["input"]), ("auto", mix(p["input"], B, 0.45))):
        button(
            f"mcp_monitor_{n}.png",
            b,
            BH,
            "I" if n == "off" else "",
            B,
            fg,
            11,
            corners=RIGHT,
            glyph=None
            if n == "off"
            else (lambda d, w, h, fg: d.rect(w / 2 - 1, h / 2 - 4, w / 2 + 1, h / 2 + 4, fg)),
        )

    # polarity: quiet until used
    def phase(on):
        def g(d, u, i):
            q = (p["input"] + (255,)) if on else L["text"] + ((62, 130, 170)[i],)
            w = 17
            y = BH / 2
            d.oval(4, y - 4.5, 13, y + 4.5, None, q, 1.3)
            d.line([(4.2, y + 4.7), (12.8, y - 4.7)], q, 1.3)

        return g

    put("mcp_phase_norm.png", 17, BH, phase(0), 3)
    put("mcp_phase_inv.png", 17, BH, phase(1), 3)
    # wide buttons
    s = 11 if W >= 70 else 10.5
    fxl = "Audio FX" if W >= 70 else "FX"
    button("mcp_fx_norm.png", cw, BH, fxl, B, T, s)
    button("mcp_fx_empty.png", cw, BH, fxl, B, mix(B, black, 0.75) if L["edge"] else L["dim"], s)

    def strike(d, w, h, fg):
        d.line([(8, h / 2), (w - 8, h / 2)], fg, 1)

    button("mcp_fx_dis.png", cw, BH, fxl, mix(B, L["strip"], 0.6), L["dim"], s, glyph=strike)
    button("mcp_fx_in_norm.png", 17, BH, "FX", L["fx"], T, 9)
    button("mcp_fx_in_empty.png", 17, BH, "FX", B, L["dim"], 9)
    for n, t, col, fg in (
        ("", "Trim", B, T),
        ("_read", "Read", B, L["read"]),
        ("_touch", "Touch", L["touch"], T),
        ("_latch", "Latch", L["latch"], T),
        ("_write", "Write", L["write"], T),
        ("_preview", "Preview" if W >= 70 else "Prev", mix(p["mute"], B, 0.3), T),
    ):
        button(f"mcp_env{n}.png", cw, BH, t, col, fg, s)
    out = "Stereo Out" if W >= 70 else "Out"
    for rs in ("", "_s", "_r", "_s_r"):
        for dis in ("", "_dis"):

            def g(d, w, h, fg, rs=rs):
                # a small dot in the corner: something is sent to this track. Its own sends are
                # listed above
                if "_r" in rs:
                    d.oval(2.4, 2.4, 5.2, 5.2, L["green"])

            # its text lies below the translucent button, because a member of a stack has another
            # one
            if not dis:
                button(f"mcp_io{rs}.png", cw, BH, None, B, T, s, glyph=g)
                continue

            def off(d, u, i, g=g):  # opaque: hides that text
                d.rect(0, 0, cw, BH, mix(L["strip"], (255, 255, 255), (0.09, 0.17, 0.04)[i]), R)
                d.text(cw / 2, BH / 2, "No Out" if W >= 70 else "Off", s, L["dim"], 500)
                g(d, cw, BH, L["dim"])

            put(f"mcp_io{rs}_dis.png", cw, BH, off, 3)
    for n, t in (("out", out), ("outst", "Stack"), ("outm", "Output" if W >= 70 else "Out")):
        put(
            f"lg_mcp_{n}.png",
            cw,
            BH,
            lambda d, u, i, t=t: d.text(
                cw / 2, BH / 2, t, min(s, 10.5) if len(t) > 8 and cw < 65 else s, T, 500
            ),
        )

    # record mode button: Logic's input format button (two rings) with the mode as colour
    def rings(col, n=2):
        def g(d, w, h, fg):
            if n == 2:
                d.oval(w / 2 - 6, h / 2 - 3.6, w / 2 + 1.2, h / 2 + 3.6, None, col, 1.2)
                d.oval(w / 2 - 1.2, h / 2 - 3.6, w / 2 + 6, h / 2 + 3.6, None, col, 1.2)
            else:
                d.oval(w / 2 - 3.6, h / 2 - 3.6, w / 2 + 3.6, h / 2 + 3.6, None, col, 1.2)

        return g

    button("mcp_recmode_in.png", 17, BH, None, B, T, glyph=rings(T), corners=LEFT)
    button("mcp_recmode_out.png", 17, BH, None, B, T, glyph=rings(p["input"]), corners=LEFT)
    button("mcp_recmode_off.png", 17, BH, None, B, T, glyph=rings(L["dim"], 1), corners=LEFT)
    put("mcp_recinput.png", cw - 18, BH, lambda d, u, i: None)
    iw = cw - 18 if W >= 70 else cw
    put(
        "lg_mcp_inbg.png",
        iw,
        BH,
        lambda d, u, i: pill(d, iw, BH, B, corners=RIGHT) if W >= 70 else pill(d, iw, BH, B),
    )
    button("mcp_stereo.png", cw, BH, None, B, T, glyph=rings(T))
    button("mcp_mono.png", cw, BH, None, B, T, glyph=rings(p["input"], 1))

    # folder: the small arrow above the name of a track stack
    def chev(up, al):
        def g(d, u, i):
            q = T + ((al, 255, 255)[i],)
            y = (6.5, 3.5) if up else (3.5, 6.5)
            d.line([(6, y[0]), (9.5, y[1]), (13, y[0])], q, 1.5)

        return g

    put("mcp_folder_on.png", 19, 10, chev(1, 210), 3)
    put("mcp_folder_last.png", 19, 10, lambda d, u, i: None, 3)
    put("mcp_fcomp_off.png", 19, 10, chev(1, 210), 3)
    put("mcp_fcomp_tiny.png", 19, 10, chev(0, 210), 3)

    # slots
    def slot(col):
        return lambda d, u, i: pill(d, cw, ROW - 1, col, i, min(R, 3.5))

    for m in ("mcp_", "mcp_master_"):
        put(m + "fxlist_norm.png", cw, ROW, slot(L["fx"]), 3, True, (4, 4, 4, 4))
        put(m + "fxlist_byp.png", cw, ROW, slot(B), 3, True, (4, 4, 4, 4))
        put(
            m + "fxlist_off.png",
            cw,
            ROW,
            slot(mix(p["rec"], L["strip"], 0.72)),
            3,
            True,
            (4, 4, 4, 4),
        )
        put(
            m + "fxlist_empty.png",
            cw,
            ROW,
            lambda d, u, i: d.rect(0, 0, cw, ROW - 1, T + ((0, 28, 45)[i],), R),
            3,
            True,
            (4, 4, 4, 4),
        )
    well = lambda d, u, i: d.rect(0, 0, cw, 24, (0, 0, 0, 24 if L["edge"] else 55), R + 1)
    put("mcp_fxlist_bg.png", cw, 24, well, 1, False, (6, 6, 6, 6))
    put("mcp_sendlist_bg.png", cw, 24, lambda d, u, i: None, 1, False, (6, 6, 6, 6))
    put("mcp_fxparm_bg.png", cw, 24, lambda d, u, i: None, 1, False, (6, 6, 6, 6))
    # REAPER always draws a line (30 % of the text colour) over a used send, 71.6 % from the left.
    # No setting removes it. So the pill ends there and
    # the line, darkened by the picture below it, is its soft right edge. In narrow strips the knob picture covers it
    tick = lambda u: (int(0.7165 * round(cw * u)) - (u == 2)) / u
    sw = cw - ROW - 2 if W < 70 else tick(1)

    def parm(col):
        return lambda d, u, i: pill(d, cw - ROW - 2, ROW - 1, col, i, min(R, 3.5))

    def send(col, text):
        def g(d, u, i):
            if W < 70:
                return pill(d, sw, ROW - 1, col, i, min(R, 3.5))
            x = tick(u)
            pill(d, x, ROW - 1, col, i, min(R, 3.5), corners=(True, False, False, True))
            v = (
                mix(L["strip"], (255, 255, 255), 0.09)
                if col == B
                else lighten(col, 0.10)
                if i == 1
                else darken(col, 0.18)
                if i == 2
                else col
            )
            v = mix(v, L["strip"], 0.35)
            d.rect(x, 0.5, x + 1 / u, 2, v)
            d.rect(
                x,
                2,
                x + 1 / u,
                ROW - 1,
                tuple(max(0, round((a - 0.297 * b) / 0.703)) for a, b in zip(v, text)),
            )

        return g

    # wide pictures: scaled as a whole when a scroll bar takes some width, as the line
    for n, col in (
        ("norm", L["fx"]),
        ("midihw", mix(p["metronome"], L["strip"], 0.2)),
        ("mute", B),
    ):
        put(
            f"mcp_sendlist_{n}.png",
            cw,
            ROW,
            send(col, L["dim"] if n == "mute" else T),
            3,
            True,
            (1, 4, 1, 4) if W >= 70 else (4, 4, ROW + 6, 4),
        )
    put(
        "mcp_sendlist_empty.png",
        cw,
        ROW,
        lambda d, u, i: d.rect(
            0, 0, sw, ROW - 1, (0, 0, 0, 16 if L["edge"] else 45) if i == 0 else T + (35,), R
        ),
        3,
        True,
        (4, 4, ROW + 6, 4),
    )
    for n, col in (
        ("norm", B),
        ("byp", mix(B, L["strip"], 0.5)),
        ("off", mix(p["rec"], L["strip"], 0.72)),
        ("empty", None),
    ):
        put(
            f"mcp_fxparm_{n}.png",
            cw,
            ROW,
            (parm(col) if col else lambda d, u, i: None),
            3,
            True,
            (4, 4, ROW + 6, 4),
        )

    # knobs
    def knob(size, ring, n, mid=True):
        a0, a1 = -225, 45

        def g(d, u, i):
            t = i / (n - 1)
            an = a0 + (a1 - a0) * t
            c0 = size / 2
            import math

            d.arc(0.5, 0.5, size - 0.5, size - 0.5, a0 + 15, a1 - 15, L["ring"], ring)
            if mid:
                if abs(t - 0.5) > 0.001:
                    d.arc(
                        0.5,
                        0.5,
                        size - 0.5,
                        size - 0.5,
                        min(-90, an),
                        max(-90, an),
                        L["green"],
                        ring,
                    )
                else:
                    d.line([(c0, 0.8), (c0, ring + 0.3)], L["green"], 0.9)
            elif t > 0:
                d.arc(
                    0.5,
                    0.5,
                    size - 0.5,
                    size - 0.5,
                    a0 + 15,
                    max(a0 + 16, min(a1 - 15, an)),
                    L["green"],
                    ring,
                )
            q = ring + 0.7
            d.oval(q, q + 0.6, size - q, size - q + 0.6, (0, 0, 0, 60))
            d.oval(q, q, size - q, size - q, lighten(L["knob"], 0.25))
            d.oval(q + 0.5, q + 0.7, size - q - 0.5, size - q - 0.2, L["knob"])
            ra = math.radians(an)
            x, y = math.cos(ra), math.sin(ra)
            r1 = c0 - q - 1.4
            r0 = r1 - (5 if size > 26 else 3)
            d.line(
                [(c0 + x * r0, c0 + y * r0), (c0 + x * r1, c0 + y * r1)],
                L["pointer"],
                1.9 if size > 26 else 1.3,
            )

        return g

    for nm in ("mcp_pan_knob_stack.png", "mcp_wid_knob_stack.png"):
        put(nm, 36, 36, knob(36, 4, 101), 101, True)
    put("mcp_vol_knob_stack.png", 36, 36, knob(36, 4, 101), 101, True)
    small = knob(ROW - 0.5, 2.2, 61, False)

    def sendknob(d, u, i):
        # covers REAPER's line, see send(). The faint area keeps its edges from getting dark
        if W < 70:
            d.rect(0, 0, ROW, ROW, L["strip"] + (3,))
            d.rect(2, 0.5, 6, ROW, L["strip"])
        small(d, u, i)

    put("mcp_send_knob_stack.png", ROW, ROW, sendknob, 61, True)
    put("mcp_fxparm_knob_stack.png", ROW, ROW, small, 61, True)

    # fader
    def thumb(d, u, i):
        w, h = TW, TH
        x0, x1 = 0.5, w - 0.5
        y1 = h - 3
        for q in range(3):
            d.rect(
                x0 - 0.5 + q * 0.3,
                3 + q * 0.6,
                x1 + 0.5 - q * 0.3,
                h - q * 0.7,
                (0, 0, 0, 45 if L["edge"] else 22),
                2.5 if L["edge"] else 4,
            )
        if not L["edge"]:
            cutout(d, 0, 0, w, y1, 4)
        if L["edge"]:
            d.vgrad(x0, 0, x1, y1, (168, 171, 172), (125, 127, 127), 1.3)
            for j in range(6):  # ridges: dark at the top half, light in the lower half
                g1 = 124 + j * 7
                g2 = 158 + j * 9
                yy = 6 + j * 2
                d.rect(x0, yy, x1, yy + 1.55, (g1, g1, g1))
                zz = 19.2 + j * 1.9
                d.rect(x0, zz, x1, zz + 1.35, (g2, g2 + 2, g2 + 3))
                d.rect(x0, yy + 1.55, x1, yy + 2, (g1 - 16,) * 3)
                d.rect(x0, zz + 1.35, x1, zz + 1.9, (g2 - 16,) * 3)
            d.rect(x0, 1, x1, 5.3, (182, 186, 187))
            d.rect(x0, 0, x1, 1.2, (150, 152, 152), 1)
            d.rect(x0, 5.3, x1, 6, (120, 122, 122))
            d.rect(x0, y1 - 5.2, x1, y1 - 0.8, (134, 136, 136))
            d.rect(x0, y1 - 6, x1, y1 - 5.2, (208, 212, 213))
            d.rect(x0, 17.2, x1, 18.4, (45, 45, 45))
            d.rect(x0, 18.4, x1, 19, (200, 203, 204))
        else:
            # translucent: ticks and groove shine through
            d.rect(0, 0, w, y1, (0, 0, 0, 120), 4)
            cutout(d, 0.5, 0.5, w - 0.5, y1 - 0.5, 3.6)
            d.rect(0.5, 0.5, w - 0.5, y1 - 0.5, (255, 255, 255, 97), 3.6)
            d.rect(3, 0.5, w - 3, 1.3, (255, 255, 255, 60))
            d.rect(0.5, MID - 1, w - 0.5, MID, (255, 255, 255))

    for m in ("mcp_", "mcp_master_"):
        put(m + "volthumb.png", TW, TH, thumb)
        put(
            m + "volbg.png",
            TW,
            40,
            lambda d, u, i: d.rect(
                TW / 2 - 1.5, 0, TW / 2 + 1.5, 40, L["well"] if L["edge"] else (10, 10, 10), 1.5
            ),
        )
        # REAPER leaves out the last column of the cap: give it an empty one, and the groove too, so
        # that both stay in line
        for n, h in (("volthumb.png", TH), ("volbg.png", 40)):
            for k in kit.SCALES:
                f = (sub if k == 1 else f"{sub.rstrip('/')}{round(k * 100)}/") + m + n
                im = c.files[f]
                o = kit.Image.new("RGBA", (im.width + 1, im.height))
                o.paste(im, (0, 0))
                c.files[f] = border(o, (2, 4, 3, 4), k) if n == "volbg.png" else o
    # Meter: a drawing of the whole element in screen pixels, cut into the pictures that REAPER
    # wants. REAPER draws meters above everything else and always
    # opaque, so it holds the strip colour too; that is why a selected strip keeps the normal colour there.
    # The top 32 rows of a picture are the part above 0 dB, the rest are the bars (measured). REAPER
    # takes one place per screen pixel (its left edge) and blends
    # about two image pixels around it. So each screen pixel gets several image pixels, half of them before that place.
    top, mid, g = (
        ((235, 90, 40), (254, 212, 0), (60, 205, 85))
        if L["edge"]
        else ((255, 140, 0), (254, 212, 0), L["green"])
    )
    box = L["well"]
    S = L["strip"]
    file = lambda n, k: (sub if k == 1 else f"{sub.rstrip('/')}{round(k * 100)}/") + n
    Im = kit.Image
    mark = mix(S, T, 0.68)
    dash = mix(S, T, 0.42)

    def ramp(t):
        return (
            mix(top, mid, t / 0.03)
            if t < 0.03
            else mid
            if t < 0.07
            else mix(mid, g, (t - 0.07) / 0.15)
            if t < 0.22
            else g
        )

    def drawing(k, lit, master):
        m = Meter(L, W, kit.Scale(k), master)
        n = m.bar
        e = 1 if m.master else 0
        mitte = e + m.c
        o = Im.new("RGBA", (m.w, m.H), S + (255,))

        def layer(f):
            z = 8
            b = Im.new("RGBA", (m.w * z, m.H * z), (0, 0, 0, 0))
            pen = kit.Pen(b, z * k)
            f(pen)
            o.alpha_composite(b.resize(o.size, Im.BOX))

        px = lambda v: v / k  # screen pixels for the pen
        lamp = mix(box, p["rec"], 0.85) if lit and not m.wide else box
        xs = (
            [e + m.gap - e, e + m.gap - e + m.f + m.gap]
            if m.master
            else [m.gap if m.wide else round(2 * k)]
        )
        layer(
            lambda d: [
                d.rect(px(x), px(m.t), px(x + m.f), px(m.t + m.fh), lamp, R if m.wide else 2.5)
                for x in xs
            ]
        )
        b0, b1 = mitte - n - 2 * int(k), mitte + n + int(k)  # the dark block
        layer(
            lambda d: d.rect(
                px(b0), px(m.a - int(k)), px(b1), px(m.H), box if not L["edge"] else L["bar"], 1.5
            )
        )
        bars = m.H - m.a
        pix = o.load()
        if lit:
            for y in range(m.a, m.H):
                q = tuple(ramp((y - m.a) / bars)) + (255,)
                for x in [*range(mitte - n - int(k), mitte - int(k)), *range(mitte, mitte + n)]:
                    pix[x, y] = q
        if m.wide:
            for v in range(0, MINDB - 1, 3):
                y = m.a + round(bars * v / MINDB)
                long = v % 6 == 0
                for x in range(b0 - round(k * (2.4 if long else 1)), b0):
                    for j in range(int(k)):
                        pix[x, min(m.H - 1, y + j)] = dash + (255,)
                if long:
                    layer(
                        lambda d: d.text(
                            px(b0) - 2.6, px(y + 0.5 * int(k)), str(v), L["num"], mark, 500, "rm"
                        )
                    )
        return m, o

    # Beside a gain reduction meter REAPER draws a cell of c pixels with c-1. So the columns of a
    # picture serve two cases: the places that REAPER takes for c pixels
    # hold the drawing as it is, those for c-1 pixels the same without one column (left cell: one of
    # the dash before the bars) or moved by one (right end of the field)
    # Not larger than necessary: REAPER unpacks every picture when it starts
    Y = 4

    def sheet(im, a, drop, X=8):
        """one cell of a drawing in the form of a meter picture. drop: this column is left out beside a gain reduction meter. None: the right cell, whose field then starts one pixel later"""
        c, h = im.size
        n = X * c
        q = n / (c - 1)
        both = [(X * p, p, p) for p in range(c)] + [
            (
                q * p,
                p if drop is None or p < drop else p + 1,
                p if drop is not None else max(0, p - 1),
            )
            for p in range(c - 1)
        ]

        def take(im, which, shift):
            o = Im.new("RGBA", (n, im.height))
            for x in range(n):
                e = min(both, key=lambda e: abs(e[0] - shift - x))
                o.paste(im.crop((e[which], 0, e[which] + 1, im.height)), (x, 0))
            return o

        up = im.crop((0, 0, c, a))
        up = take(up if a == 32 else up.resize((c, 32), Im.BOX), 2, 0)
        dn = take(im.crop((0, a, c, h)), 1, 0.5)
        big = dn.resize((n, (h - a) * Y), Im.NEAREST)
        o = Im.new("RGBA", (n, 32 + (h - a) * Y))
        o.paste(big, (0, 32))
        o.paste(big.crop((0, Y // 2, n, (h - a) * Y)), (0, 32))
        o.paste(up, (0, 0))
        return o

    for k in kit.SCALES:
        for master in (False, True):
            m, off = drawing(k, False, master)
            on = drawing(k, True, master)[1]
            e = 1 if m.master else 0
            x_ = 4 if m.master or k > 1.5 else 8
            cells = [
                sheet(
                    im.crop((e + m.c * i, 0, e + m.c * (i + 1), m.H)),
                    m.a,
                    (m.c - m.bar - 4 * int(k) if m.wide else m.c // 2) if i == 0 else None,
                    x_,
                )
                for im in (off, on)
                for i in (0, 1)
            ]
            cw_ = m.c * x_
            r = cells[0].height
            # RMS L, peak L, peak R, RMS R, and the same lit. The RMS cells are 1 px wide, see
            # vu.rmsdiv
            if m.master:
                o = Im.new("RGBA", (cw_ * 8, r), S + (255,))
                for i in range(4):
                    o.paste(cells[i], (cw_ * (1, 2, 5, 6)[i], 0))
            else:
                o = Im.new("RGBA", (cw_ * 4, r))
                [o.paste(q, (cw_ * i, 0)) for i, q in enumerate(cells)]
            c.files[file("mcp_master_vu.png" if master else "mcp_vu.png", k)] = o
            if master and not m.master:
                c.files[file("mcp_master_vu.png", k)] = o
            # between the cells and the gain reduction meter
            if not master:
                for n in ("meter_bg_v.png", "meter_bg_mcp.png"):
                    c.files[file(n, k)] = Im.new("RGBA", (4, 64), S + (255,))
        # gain reduction: unlit, lit
        o = Im.new("RGBA", (8, m.H * 4), S + (255,))
        o.paste((168, 92, 230, 255), (4, 0, 8, m.H * 4))
        c.files[file("meter_strip_v_gr.png", k)] = o
        c.files[file("meter_bg_mcp_master.png", k)] = Im.new("RGBA", (4, 212), S + (255,))
        # these would win over mcp_vu
        for n in ("meter_strip_v.png", "meter_strip_v_rms.png"):
            c.files[file(n, k)] = None
    none = lambda d, u, i: None
    put("meter_ol_v.png", 8, 8, none)
    put("meter_clip_v.png", 16, 8, none)
    put("meter_clip_v_rms.png", 16, 8, none)
    put("meter_clip_v_rms2.png", 16, 8, none)
    put(
        "lg_mcp_box.png",
        16,
        16,
        lambda d, u, i: d.rect(0, 0, 16, 16, L["well"], R),
        1,
        False,
        (6, 6, 6, 6),
    )
    for nm in (
        "mcp_bg",
        "mcp_bgsel",
        "mcp_mainbg",
        "mcp_mainbgsel",
        "mcp_folderbg",
        "mcp_folderbgsel",
        "mcp_namebg",
        "mcp_main_namebg",
        "mcp_main_namebg_sel",
        "mcp_idxbg",
        "mcp_idxbg_sel",
        "mcp_vol_label",
        "mcp_pan_label",
        "mcp_wid_label",
        "mcp_pan_knob_small",
        "mcp_pan_knob_large",
        "mcp_width_knob_small",
        "mcp_width_knob_large",
    ):
        put(nm + ".png", 6, 6, none)
    for nm in ("mcp_iconbg", "mcp_mainiconbg", "mcp_extmixbg", "mcp_mainextmixbg"):
        put(nm + ".png", 6, 6, lambda d, u, i: d.rect(0, 0, 6, 6, L["strip"]))
        put(nm + "sel.png", 6, 6, lambda d, u, i: d.rect(0, 0, 6, 6, L["sel"]))
    put("mcp_sendlist_meter.png", 8, 8, none)
    # the master shows it as wide as its volume field
    put(
        "mixer_menu.png",
        half,
        BH,
        lambda d, u, i: (
            pill(d, half, BH, B, i),
            [
                d.rect(
                    int(half / 2) - 7,
                    BH // 2 - 4 + j * 3,
                    int(half / 2) + 5,
                    BH // 2 - 3 + j * 3,
                    T,
                )
                for j in range(3)
            ],
        ),
        3,
        nine=(half // 2 + 6, 6, 6, 6),
    )


def col(c, a=255):
    return " ".join(map(str, c)) + f" {a}"


def strip(c, L, W, k, master=False):
    """WALTER code of a strip. Bottom up: name, M S, R I, meter with the fields, then the rows for which the strip is high enough"""
    TH, TW, MID = L["th"], L["tw"], L["mid"]
    BH = L["bh"]
    wide = W >= 70
    m = Meter(L, W, k, master)
    W0 = W
    W = m.W
    P = "master.mcp" if master else "mcp"
    o = [f"clear {P}.*"]
    S = o.append
    cw, half = m.cw, m.half
    x1 = L["x"] + (W - W0) // 2
    x2 = x1 + cw - half
    f = k.font
    R = BH + 4

    def custom(n, img=None):
        S(f"custom {P}.custom.{n}" + (f" '' 0 '' '{img}'" if img else ""))

    def at(n, cond, x, y, w, h):
        """element n at x,y(variable),w,h when cond (variable name) is not zero"""
        S(
            f"set {P}.{n} "
            + (f"?{cond}{{0}} " if cond else "")
            + f"+ [{k(x)} 0 {k(x + w) - k(x)} {h if isinstance(h, str) else k(h)}] [0 {y}]"
            + (" [0]" if cond else "")
        )

    S(f"set {P}.size [{k(W)} {k(400)} {k(W)} {k(LOW)}]")
    # hh: the scroll bar below the strips makes them lower than the master. It leaves the same space
    # at its lower end, so that all rows stand on one line (lgBar, in pixels:
    # reapertino_control_bar_state.lua)
    S("set hh - h lgBar" if master else "set hh h")
    S(f"set low hh{{0}}<{k(440)} 1 0")
    # rows, bottom up. v* = shown or not, y* = top edge
    name, gap = (20, 22), 3
    bottom = name[0] + gap + BH + 5
    S(f"set hName ?low{{0}} {k(name[0])} {k(name[1])}")
    S("set yName - hh hName")
    S(f"set yMS - yName {k(BH + gap)}")
    S(f"set yRI - yMS {k(BH + 2)}")
    need = bottom + BH + 2 + H
    S(f"set vRI hh{{0}}>={k(need)} 1 0")
    S(f"set yFB - ?vRI{{0}} yRI yMS {k(5)}")
    S(f"set mtH {k(H)}")
    for h_, H_ in LOWER:
        S(f"set mtH hh{{0}}<{k(h_)} {k(H_)} .")
    # what stands above the field, in the order of its appearance. Below 'ext' the Audio FX button
    # stands for the lists of inserts and sends
    S("set wantExt mcp_wantextmix")
    pan = 38
    t0 = need + pan
    ext = t0 + 2 * R + 57
    for n, q in (
        ("Pan", t0),
        ("Out", t0 + 2 * R),
        ("Env", t0 + 3 * R),
        ("In", t0 + 3 * R + 92),
        ("Ico", t0 + 3 * R + 120),
    ):
        S(f"set v{n} hh{{0}}>={k(q)} 1 0")
    S(f"set vExt ?wantExt{{0}} hh{{0}}>={k(ext)} 1 0 0")
    S(f"set vFx hh{{0}}>={k(t0 + R)} 1 0")
    S(f"set vFx ?vExt{{0}} hh{{0}}>={k(520)} 1 0 .")
    # places of box and digits, all seen from the top of the meter
    S("set yM - yFB mtH")
    for i, H_ in enumerate([H] + [b for _, b in LOWER]):
        a = peak(k(H_))
        top, bot = (
            (m.t, m.t + m.fh)
            if H_ == H
            else ((round if H_ > 66 else math.ceil)(m.t * a / m.a), round((m.t + m.fh) * a / m.a))
        )
        for n, v in (("mtA", a), ("boxT", top), ("boxB", bot), ("txt", m.text(k(H_)))):
            S(f"set {n} " + (f"mtH{{0}}=={k(H_)} {v} ." if i else str(v)))
    S(f"set yVol + yM boxT")
    S("set bh - boxB boxT")
    S(f"set yBar + yM mtA")
    S("set barH - mtH mtA")
    S(f"set yPan - yM {k(36)}")
    S(f"set yIco - ?vPan{{0}} yPan yM * vIco {k(28)}")
    S(f"set yEnv - yIco * vEnv {k(R)}")
    S(f"set yOut - yEnv * vOut {k(R)}")
    S(f"set extH ?vExt{{0}} - - - yOut * vIn {k(R)} * vFx {k(R)} {k(9)} 0")
    S(f"set yExt - yOut ?vExt{{0}} + extH {k(5)} 0")
    S(f"set yIn - yExt * vIn {k(R)}")
    S(f"set yFx - yIn * vFx {k(R)}")
    # rows
    at("fx", "vFx", x1, "yFx", cw, BH)
    if master:
        at("mono", "vIn", x1, "yIn", cw, BH)
    else:
        custom("inbg", "lg_mcp_inbg")
        ix, iw = (x1 + 18, cw - 18) if wide else (x1, cw)
        at("custom.inbg", "vIn", ix, "yIn", iw, BH)
        at("recinput", "vIn", ix, "yIn", iw, BH)
        if wide:
            at("recmode", "vIn", x1, "yIn", 17, BH)
        else:
            S(f"set {P}.recmode [0]")
        S(f"set {P}.recinput.color [{col(L['text'])} 0 0 0 0]")
        S(f"set {P}.recinput.font [{f(3 if wide else 2)}]")
        S(f"set {P}.recinput.margin [{k(3)} 0 {k(2)} 0 0.5]")
    S(f"set {P}.extmixer.mode [1]")
    at("extmixer.position", "vExt", x1, "yExt", cw + 2, "extH{0}")
    S(f"set {P}.fxlist.font [{f(2)} {k(ROW)} {k(cw)} {k(cw)}]")
    S(f"set {P}.fxlist.margin [{k(3)} 0 {k(3)} 0 0.5 0 0 0]")
    # wide: the pill ends 9 px before the knob, see send()
    S(f"set {P}.sendlist.font [{f(2)} {k(ROW)} {k(cw)} {k(cw)}]")
    S(f"set {P}.sendlist.margin [{k(3)} 0 {k(12 if cw > 90 else 3)} 0 0.5 0 0 0]")
    S(f"set {P}.fxparm.font [{f(2)} {k(ROW)} {k(cw)} {k(cw)}]")
    S(f"set {P}.fxparm.margin [{k(3)} 0 0 0 0 0 0 0]")
    if master:
        custom("out", "lg_mcp_outm")
        at("custom.out", "vOut", x1, "yOut", cw, BH)
    else:
        custom("out", "lg_mcp_out")
        custom("outst", "lg_mcp_outst")
        S("set vSt folderdepth>0 0 vOut")
        at("custom.out", "vSt", x1, "yOut", cw, BH)
        S("set vSt folderdepth>0 vOut 0")
        at("custom.outst", "vSt", x1, "yOut", cw, BH)
    at("io", "vOut", x1, "yOut", cw, BH)
    at("env", "vEnv", x1, "yEnv", cw, BH)
    # icon: a box in the track colour behind the pictures of the track list (tcp.py) with their
    # holes, on the same two backgrounds
    ix = (W - 1 - 28) / 2
    S(symbols.decode(master))
    pic = lambda n, cond: S(f"set {P}.custom.{n} {cond} + [{k(ix)} 0 {k(28)} {k(22)}] [0 yIco] [0]")
    for suf, sel in (("", "!"), ("_sel", "?")):
        S(f"set v_sym{suf} {sel}track_selected vIco 0")
        for i, n in enumerate(symbols.ART):
            if master and n != "audio":
                continue
            custom(
                f"sym{suf}_{n}",
                f"reapertino_sym{'_strip' if suf and 'icon_strip' in c.p else suf}_{'m_' if n in symbols.MIXER else ''}{n}",
            )
            pic(f"sym{suf}_{n}", f"!v_sym{suf}{{0}} [0] lg_key{{0}}=={i + 1}")
    custom("tile")
    pic("tile", "?vIco{0}")
    S(symbols.tile_color(f"{col((255, 80, 220) if master else NOCOLOR)}"))
    S(f"set {P}.custom.tile.color " + (f"[0 0 0 0 {col((255, 80, 220))}]" if master else "lg_tile"))
    # pan, and width for stereo and dual pan
    px = (W - 1 - 36) / 2
    if wide:
        S(
            f"set {P}.pan ?vPan{{0}} + [0 yPan] trackpanmode>=5 [{k(px - 16)} {k(2)} {k(33)} {k(33)}] [{k(px)} 0 {k(36)} {k(36)}] [0]"
        )
        S(
            f"set {P}.width ?vPan{{0}} trackpanmode>=5 + [0 yPan] [{k(px + 19)} {k(2)} {k(33)} {k(33)}] [0] [0]"
        )
    else:
        S(f"set {P}.pan ?vPan{{0}} + [0 yPan] [{k(px)} 0 {k(36)} {k(36)}] [0]")
    S(f"set {P}.pan.fadermode [1]")
    S(f"set {P}.width.fadermode [1]")
    S(f"set {P}.pan.label [0]")
    S(f"set {P}.width.label [0]")
    for e in ("pan", "width", "volume"):
        S(f"set {P}.{e}.color [0 0 0 0 0 0 0 0]")
    # number fields: the left one is a box of its own, the right one is part of the meter
    x0 = k(L["x"])
    z = (1, 1.5, 2).index(k.f)
    dig = (10, 15, 20)[z]
    custom("vbox", "lg_mcp_box")
    S(f"set {P}.custom.vbox [{x0} yVol {k(m.field)} bh]")
    # its digits stand on one line with the peak number
    S(f"set {P}.volume.label + + [{x0} yM {k(m.field)} {k(14)}] [0 txt] [0 {-dig}]")
    S(f"set {P}.volume.label.color [{col(L['text'])} 0 0 0 0]")
    S(f"set {P}.volume.label.font [{f(2 if wide else 1)}]")
    S(f"set {P}.volume.label.margin [0 0 0 0 0.5]")
    over = ["custom.vbox", "volume.label"]
    # a low master: the RMS value moves up, 5 px are free above M and S
    S(f"set rmH {f'?vRI{{0}} {k(RMS)} {k(5)}' if master else 0}")
    S(f"set {P}.meter + [{m.x} yM {m.w} mtH] [0 0 0 rmH]")
    S(
        f"set {P}.meter.readout.color [{col(L['read'])} {col((255, 112, 100) if L['edge'] else (255, 84, 74))}]"
        if wide
        else f"set {P}.meter.readout.color [0 0 0 0 0 0 0 0]"
    )
    S(f"set {P}.meter.vu.div [0 -2 -3 {GR}]")  # -3: no space before the gain reduction meter
    if master:
        S(f"set {P}.meter.vu.rmsdiv [0 -200]")
    for e in ("lit", "unlit"):
        for t in ("top", "bottom"):
            S(f"set {P}.meter.scale.color.{e}.{t} [0 0 0 0 0 0 0 0]")
    S(f"set {P}.meter.rmsreadout.color [{col(L['dim'] if wide else L['strip'])}]")
    # fader: its groove starts below the field and ends a little below the bars. The ticks stand at its left
    ticks = []
    fades = []
    gx = L["x"] + (15.5 + max(0, (W0 - 76) // 2.6) if wide else 13)
    fx = gx - TW / 2
    S("set yF + yM boxB")
    S(f"set yF + yF {k(1)}")
    S(f"set fH - + yFB {k(3)} yF")
    for db, s in LAW.items():
        n = "t" + str(db).replace("-", "m")
        ticks.append(n)
        big = db in MAJOR
        l = 9 if big else 4
        # .21: REAPER rounds the place of the fader cap at 0 dB a little lower, measured
        custom(n)
        S(
            f"set tY + + yF {k(MID) - (1 if not L['edge'] else 0) - (0.21 if db == 0 else 0):g} * {1 - s / 1000:.4f} - fH {k(TH)}"
        )
        at("custom." + n, "" if big else "vRI", gx - 1.5 - l, "tY", l, "1")
        S(
            f"set {P}.custom.{n}.color [0 0 0 0 {col((246, 246, 246) if db == 0 else L['text'], 255 if db == 0 else 90 if not L['edge'] else 120)}]"
        )
    S(f"set {P}.volume [{k(fx)} yF {k(TW) + 1} fH]")
    S(f"set {P}.volume.fadermode [-1]")
    # buttons
    at("mute", "", x1, "yMS", half, BH)
    at("solo", "", x2, "yMS", half, BH)
    # the RMS value takes the right side
    if master:
        at("menubutton", "vRI", L["x"] if wide else x2, "yRI", m.field - 1 if wide else half, BH)
    else:
        a = half // 2 + 1
        at("recarm", "vRI", x2, "yRI", a, BH)
        at("recmon", "vRI", x2 + a, "yRI", half - a, BH)
        at("phase", "vRI", L["x"] - 1, "yRI", 17, BH)
        S(f"set {P}.phase folderstate==1 {'.' if wide else '[0]'} {P}.phase")
        S(f"set yFo + yRI {k((BH - 10) / 2)}")
        at("folder", "vRI", L["x"] + (15 if wide else 0), "yFo", 19, 10)
        # a thin line above the names holds a track stack together
        S(f"set brX folderstate==1 {k(5)} 0")
        S(f"set brR folderstate<0 {k(W - 6)} {k(W)}")
        S("set brW - brR brX")
        S(f"set brY - yName {k(2)}")
        custom("br")
        S(
            f"set {P}.custom.br folderstate==1 [brX brY brW {k(1)}] folderdepth>0 [brX brY brW {k(1)}] [0]"
        )
        S(f"set {P}.custom.br.color [0 0 0 0 {col(L['text'], 110)}]")
    # name. dark13: always white, and the track colour gets darker where white would not be readable, as in Logic 13
    custom("name")
    S(f"set {P}.custom.name [0 yName {k(W - 1)} hName]")
    S("set lum + * 0.3 trackcolor_r + * 0.59 trackcolor_g * 0.11 trackcolor_b")
    if L["edge"]:
        S("set lgR trackcolor_r")
        S("set lgG trackcolor_g")
        S("set lgB trackcolor_b")
    else:
        S("set lgF 1")
        for q in range(156, 256, 6):
            S(f"set lgF lum{{0}}>{q} {round(154 / (q + 3), 3)} .")
        for a in "RGB":
            S(f"set lg{a} * lgF trackcolor_{a.lower()}")
    base = col(L["master"] if master else L["name"])
    S(f"set {P}.custom.name.color ?trackcolor_valid [0 0 0 0 lgR lgG lgB 255] [0 0 0 0 {base}]")
    S(f"set {P}.label [0 yName {k(W - 1)} hName]")
    S(f"set {P}.label.font [{f(2)}]")
    S(f"set {P}.label.margin [{k(1)} 0 {k(1)} 0 0.5]")
    white = "[255 255 255 255 0 0 0 0]"
    S(
        f"set {P}.label.color "
        + (
            f"?trackcolor_valid lum{{0}}>150 [18 18 18 255 0 0 0 0] {white} {white}"
            if L["edge"]
            else white
        )
    )
    if master:  # REAPER calls it MASTER, Logic Stereo Out
        # it may stand at the right of the tracks
        custom("sepl")
        S(f"set {P}.custom.sepl [0 0 {k(1)} h]")
        S(f"set {P}.custom.sepl.color [0 0 0 0 {col(L['sep'])}]")
        S(f"custom {P}.custom.title 'Stereo Out' 0 'Stereo Out: the master track'")
        S(f"set {P}.custom.title [0 yName {k(W - 1)} hName]")
        S(f"set {P}.custom.title.font [{f(2)}]")
        S(f"set {P}.custom.title.margin [{k(1)} 0 {k(1)} 0 0.5]")
        S(f"set {P}.custom.title.color [{col((255, 255, 255))} 0 0 0 0]")
        S(f"set {P}.label [0]")
    # long names fade out in the last 2 pixels, REAPER would cut them
    for i, a in enumerate((130, 215)):
        n = f"fade{i}"
        fades.append(n)
        custom(n)
        S(f"set {P}.custom.{n} [{k(W - 3 + i)} yName {k(W - 2 + i) - k(W - 3 + i)} hName]")
        S(
            f"set {P}.custom.{n}.color ?trackcolor_valid [0 0 0 0 lgR lgG lgB {a}] [0 0 0 0 {col(L['master'] if master else L['name'], a)}]"
        )
    # background: declared last = drawn first
    # a selected strip keeps the normal colour behind fields, fader and meter, because meters are
    # opaque: REAPER fills them with its own colours where a picture is transparent
    S(f"set pnH + mtH {k(3)}")
    custom("panel")
    S(f"set {P}.custom.panel ?track_selected{{0}} [0 yM {k(W - 1)} pnH] [0]")
    S(f"set {P}.custom.panel.color [0 0 0 0 {col(L['strip'])}]")
    custom("bg")
    S(f"set {P}.custom.bg [0 0 w h]")
    S(
        f"set {P}.custom.bg.color ?track_selected [0 0 0 0 {col(L['sel'])}] [0 0 0 0 {col(L['strip'])}]"
    )
    custom("sep")
    S(f"set {P}.custom.sep [{k(W - 1)} 0 {k(W) - k(W - 1)} h]")
    S(f"set {P}.custom.sep.color [0 0 0 0 {col(L['sep'])}]")
    for e in (
        ["io", "custom.sep"]
        + ([] if master else ["custom.br"])
        + over
        + ["custom." + t for t in ticks]
        + ["volume", "custom.vbox", "volume.label", "custom.name", "label"]
        + (["custom.title", "custom.sepl"] if master else [])
        + ["custom." + t for t in fades]
        + ["extmixer"]
        + ([] if master else ["folder", "custom.inbg", "recmode", "recinput"])
    ):
        S(f"front {P}.{e}")
    return "\n".join(o)


def build(c):
    L = look(c)
    WIDTHS = tuple(zip(("", "Narrow", "Wide"), L["widths"]))
    for name, W in WIDTHS:
        sub = (name.lower() + "/") if name else ""

        def put(n, w, h, draw, count=1, vertical=False, nine=None):
            for k in kit.SCALES:
                one = [
                    c._render(w, h, k, lambda im, f, i=i: draw(kit.Pen(im, f), k, i))
                    for i in range(count)
                ]
                a, b = one[0].size
                im = one[0]
                if count > 1:
                    im = kit.Image.new("RGBA", (a, b * count) if vertical else (a * count, b))
                    for i, x in enumerate(one):
                        im.paste(x, (0, b * i) if vertical else (a * i, 0))
                if nine:
                    im = border(im, nine, k)
                c.files[(f"{sub}" if k == 1 else f"{sub.rstrip('/')}{round(k * 100)}/") + n] = im

        images(c, L, W, sub, put)
        for n in (
            "mcp_env",
            "mcp_env_read",
            "mcp_env_touch",
            "mcp_env_latch",
            "mcp_env_write",
            "mcp_env_preview",
            "mcp_io",
            "mcp_io_s",
            "mcp_io_r",
            "mcp_io_s_r",
            "mcp_io_dis",
            "mcp_io_s_dis",
            "mcp_io_r_dis",
            "mcp_io_s_r_dis",
            "mcp_mono",
            "mcp_stereo",
            "mcp_phase_norm",
            "mcp_phase_inv",
            "mixer_menu",
        ):
            # Default 7 has shadows and captions in these overlays
            put(n + "_ol.png", 9, 9, lambda d, u, i: None)
    c.head(
        "define_parameter lgBar 'lgBar' 0 0 64\n"
        + "mcp_showborders 0\nmcp_voltext_flags 5 5\nmcp_master_voltext_flags 5 5\nmcp_min_height 180 80\nmcp_vupeakheight 1\nmcp_mastervupeakheight 1\nmcp_vol_zeroline 00000000\nmcp_master_vol_zeroline 00000000\nmcp_pan_zeroline 00000000"
    )

    def rt(k):
        both = lambda W: strip(c, L, W, k) + "\n" + strip(c, L, W, k, True)
        o = ["; ---- mixer ----", both(WIDTHS[0][1])]
        if k.f == 1:
            for n, W in WIDTHS[1:]:
                o += [f'Layout "{n}" "{n.lower()}"', both(W), "EndLayout"]
        # we are inside build.py's Layout "150%": close it, add ours, open it again
        else:
            o.append("EndLayout")
            for n, W in WIDTHS[1:]:
                o += [f'Layout "{n} {k}%" "{n.lower()}{k}"', both(W), "EndLayout"]
            o.append(f'Layout "{k}%" "{k}"')
        return "\n".join(o)

    c.rt(rt)
    if len(kit.SCALES) > 1:
        c.head(
            "\n".join(
                f"layout_dpi_translate '{n}' {a} '{n} {b}%'"
                for n, _ in WIDTHS[1:]
                for a, b in ((1.34, 150), (1.74, 200))
            )
        )
    w = L["text"]
    for a, v in (
        ("col_mixerbg", L["strip"] if L["edge"] else (24, 25, 27)),
        ("mcp_fx_normal", w),
        ("mcp_fx_bypassed", L["dim"] if not L["edge"] else (215, 215, 215)),
        ("mcp_fx_offlined", (225, 150, 145)),
        ("mcp_sends_normal", w),
        ("mcp_sends_muted", L["dim"]),
        ("mcp_send_midihw", w),
        ("mcp_sends_levels", L["green"]),
        ("mcp_fxparm_normal", w),
        ("mcp_fxparm_bypassed", L["dim"]),
        ("mcp_fxparm_offlined", (225, 150, 145)),
        ("mcp_list_scrollbar", (160, 160, 160)),
        ("mcp_list_scrollbar_mouseover", (200, 200, 200)),
    ):
        c.color(a, v)
    c.raw("send_meter_tint_mode", 0x20000)
    # REAPER's MIDI activity would be a green smudge beside the bars
    c.color("col_vumidi", L["strip"])
    # REAPER darkens this to 36.5 % for a line below the master's bars: invisible. All meters have
    # pictures, nothing else uses it
    c.color("col_vubot", tuple(min(255, round(v / 0.365)) for v in L["strip"]))
