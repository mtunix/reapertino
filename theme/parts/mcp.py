"""Mixer: channel strip (mcp.*) and master strip (master.mcp.*), built after Logic's. From top to bottom:
Audio FX button, input, inserts, sends, output, automation mode, icon, pan, number fields, fader with scale and meter, R I, M S, name.

As in Logic the fader has one length (H) at every height of the mixer, and nothing stands beside it: a higher mixer shows more rows above it, a lower one fewer.
Two number fields as wide as the buttons M and S: volume at the left, peak at the right. REAPER writes the peak number into the top of the meter and draws a
meter always opaque and above everything else. So the meter is as wide as the peak field, and its picture holds all that Logic shows there: the field, the
space below it, the numbers and the dark block with the two bars. With one length each pixel of the picture is one pixel of the screen.

Three widths: the default, "Narrow" and "Wide". Each width has its own image folder, because the button images contain text and must not be stretched.
Fader ticks are separate elements placed by formula, so they stay sharp and stay true at every height."""

import kit
from kit import lighten, darken, mix, border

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
    """What differs between the two looks: the colours of the section [mixer] in the palette, and

    edge        True in Classic: buttons have a dark edge, the number fields a light one
    r           radius of the corners
    bh          height of buttons and fields
    x, end      margins at the left and right
    widths      of a strip: normal, narrow, wide. So that a field has an odd number of pixels, as the meter
    num         size of the numbers beside the meter
    th, tw, mid fader cap with its shadow: height, width, and the row of its line

    These sizes are also in theme/rtconfig/2-look-*.txt: both must be changed together."""
    if c.variant == "classic":
        sizes = dict(edge=True, r=3, bh=17, x=5, end=6, widths=(72, 50, 104), num=7.2)
        cap = dict(th=38, tw=15, mid=17)
    else:
        sizes = dict(edge=False, r=5, bh=18, x=4, end=4, widths=(77, 49, 105), num=7.8)
        cap = dict(th=33, tw=17, mid=15)
    return {**c.mixer, **sizes, **cap}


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
