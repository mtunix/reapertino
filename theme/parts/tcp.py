"""Track headers (track panel) and master track header.

Rows, in 100% units:   h < 38     one row: buttons, name, volume pill (as Logic does with low tracks)
                       h 38..65   name above, M S R I and pill below, pan knob at the right
                       h >= 66    a third row: automation mode, FX, routing, phase, record input
                       h >= 100   FX, send and parameter slots below that (when switched on in REAPER's options)
The rows stand in the middle of the track. All sizes are measured in Apple's pictures. Stacks: Logic 13 paints the header of a stack and a band beside its tracks
in the colour of the selection, which here has a colour of its own to tell them apart, Logic 11 a line beside them. Icon and name move to the right when the project has stacks, and stand in one line in all tracks.

Volume and level: in Logic the level runs through the middle of the pill, behind the round thumb. REAPER draws a meter after everything else and always opaque, so
it would cut the thumb. That is why the level is a line at the lower edge inside the pill, and the thumb ends where the line begins."""

import math
from PIL import Image
import kit
from kit import mix, lighten, darken
from parts import symbols

CLEAR = (0, 0, 0, 0)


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


# Logic's slider groove
def pill(c):
    return look(c)["well"]


# dark13: the blue of the mixer
def fx_blue(c):
    return (0, 100, 179) if c.variant == "dark13" else c.p["slot_fx"]


NOCOLOR = (128, 134, 140)  # stripe and tile of tracks without a colour, the same as in the mixer


# ---------- images ----------
def buttons(c, name, w, h, draw, ol=True):
    """three states; the matching overlay of Default 7 is blanked"""
    c.states(name + ".png", w, h, draw)
    if ol:
        c.states(name + "_ol.png", w, h, lambda d, u, i: None)


BH = 17  # height of buttons, pill and tile


def key(
    c,
    name,
    text,
    w=18,
    h=BH,
    side="lr",
    fill=None,
    fg=None,
    size=10.5,
    sep=False,
    cut=False,
    updown=False,
):
    """a flat Logic button; side: which ends are round. No fill = translucent, so it also fits the lighter selected header."""
    p = c.p
    L = look(c)

    def f(d, u, i):
        if fill:
            q = (lighten(fill, 0.14) if i == 1 else darken(fill, 0.18) if i == 2 else fill) + (255,)
        else:
            q = (255, 255, 255, L["off"][i])
        co = ("l" in side, "r" in side, "r" in side, "l" in side)
        d.rect(0, 0, w, h, q, r=4, corners=co)
        if sep:
            d.rect(w - 1, 4, w, h - 4, L["sep"])
        if text:
            d.text(w / 2 - (5 if updown else 0), h / 2 + 0.3, text, size, fg or p["text"])
        if cut:
            d.line([(4, h / 2), (w - 4, h / 2)], fg or p["text"], 1)
        if updown:
            chevrons(d, w - 9, h / 2, mix(fg or p["text"], fill or L["well"], 0.45))

    buttons(c, name, w, h, f)


def chevrons(d, x, y, q):
    """the two small arrows of a pop-up menu, their middle at x,y"""
    for s in (-1, 1):
        d.line([(x - 2.4, y + s * 1.9), (x, y + s * 4.3), (x + 2.4, y + s * 1.9)], q, 1.2)


T = 11  # round thumb of the pills


def cap(c, d, u, h=BH):
    """round slider thumb in the middle of a picture as high as the pill, on whole pixels: a lighter edge and a dark rim that sets it off from the groove"""
    H, s = round(h * u), round(T * u)
    y = (H - s) // 2 / u
    s /= u
    m = look(c)["thumb"]
    d.oval(0, y, s, y + s, (0, 0, 0, 120))
    d.oval(0.5, y + 0.5, s - 0.5, y + s - 0.5, lighten(m, 0.16))
    d.oval(1.1, y + 1.3, s - 1.1, y + s - 1, m)


def images(c):
    p = c.p
    L = look(c)
    txt = p["text"]
    ink = (24, 24, 24)
    W = (255, 255, 255)
    blue = fx_blue(c)
    off = L["off"]
    for s, n in (("off", None), ("on", p["mute"])):
        key(c, f"track_mute_{s}", "M", side="l", sep=not n, fill=n, fg=n and W)
    for s, n in (("off", None), ("on", p["solo"])):
        key(c, f"track_solo_{s}", "S", side="r", fill=n, fg=n and ink)
    key(c, "tcp_solodefeat_on", "S", side="r", fill=mix(p["solo"], p["button"], 0.45), fg=ink)
    red = L["red"]
    key(c, "track_recarm_off", "R", side="l", sep=True)
    key(c, "track_recarm_on", "R", side="l", fill=p["rec"], fg=W)
    key(c, "track_recarm_auto", "R", side="l", sep=True, fg=red)
    key(c, "track_recarm_auto_on", "R", side="l", fill=p["rec"], fg=W)
    key(c, "track_recarm_norec", "R", side="l", fill=darken(p["rec"], 0.45), fg=(255, 170, 165))
    key(c, "track_recarm_auto_norec", "R", side="l", sep=True, fg=(200, 130, 126))
    key(c, "track_monitor_off", "I", side="r")
    # calm: only the letter changes, as in Logic (2 px wide, or the colour does not show)
    for n, q in (("on", L["orange"]), ("auto", mix(L["orange"], p["button"], 0.45))):
        buttons(
            c,
            "track_monitor_" + n,
            18,
            BH,
            lambda d, u, i, q=q: (
                d.rect(
                    0, 0, 18, BH, (255, 255, 255, off[i]), r=4, corners=(False, True, True, False)
                ),
                d.rect(8, 5, 10, 13, q),
            ),
        )
    # FX button with power switch, automation mode, routing, phase
    key(c, "track_fx_norm", "FX", 22, BH, "l", blue, W, 9.5)
    key(c, "track_fx_empty", "FX", 22, BH, "l", size=9.5, sep=True)
    key(c, "track_fx_dis", "FX", 22, BH, "l", fg=p["text_dim"], size=9.5, sep=True, cut=True)
    key(c, "track_fx_in_norm", "IN FX", 34, BH, "lr", blue, W, 9)
    key(c, "track_fx_in_empty", "IN FX", 34, BH, "lr", size=9)

    def power(col, fill):
        def f(d, u, i):
            q = (
                (
                    (lighten(fill, 0.14) if i == 1 else darken(fill, 0.18) if i == 2 else fill)
                    + (255,)
                )
                if fill
                else (255, 255, 255, off[i])
            )
            d.rect(0, 0, 16, BH, q, r=4, corners=(False, True, True, False))
            d.arc(4.2, 4.7, 11.8, 12.3, -55, 235, col, 1.2)
            d.rect(7.4, 3.9, 8.6, 8.4, col)

        return f

    for o in "hv":
        buttons(c, f"track_fxon_{o}", 16, BH, power(W, blue))
        buttons(c, f"track_fxoff_{o}", 16, BH, power(p["text_dim"], None))
        buttons(c, f"track_fxempty_{o}", 16, BH, power(p["text_dim"], None))
    # automation modes: the same colours as in the mixer (mcp.py), taken from Apple's pictures
    green = (103, 232, 125)
    for n, t, q, g in (
        ("", "Trim", None, None),
        ("_read", "Read", None, green),
        ("_touch", "Touch", (183, 142, 44), W),
        ("_latch", "Latch", (189, 102, 23), W),
        ("_preview", "Preview", mix(p["mute"], p["button"], 0.3), W),
        ("_write", "Write", (190, 40, 36), W),
    ):
        key(c, "track_env" + n, t, 60, BH, "lr", q, g, 10, updown=True)
    for a in ("", "_r", "_s", "_s_r"):
        for dis in ("", "_dis"):

            def f(d, u, i, a=a, dis=dis):
                d.rect(0, 0, 28, BH, (255, 255, 255, off[i]), r=4)
                d.text(14, 8.8, "I/O", 9.5, p["text_dim"] if dis else txt)
                if "_r" in a:
                    d.oval(2.5, 2.5, 5.5, 5.5, p["play"])
                if "_s" in a:
                    d.oval(22.5, 2.5, 25.5, 5.5, p["accent"])
                if dis:
                    d.line([(6, 12.5), (22, 4.5)], (255, 120, 110), 1)

            buttons(c, "track_io" + a + dis, 28, BH, f)

    def phase(on):
        def f(d, u, i):
            q = ((lighten(p["input"], 0.14 * (i == 1))) + (255,)) if on else (255, 255, 255, off[i])
            g = W if on else txt
            d.rect(0, 0, 18, BH, q, r=4)
            d.oval(5.2, 4.7, 12.8, 12.3, None, g, 1.1)
            d.line([(4.6, 13), (13.4, 4)], g, 1.1)

        return f

    # freeze: Logic's snowflake, blue when the track is frozen with its plug-ins, as REAPER does it
    def flake(on):
        def f(d, u):
            g = W if on else txt
            d.rect(0, 0, 18, BH, blue if on else (255, 255, 255, off[0]), r=4)
            x, y = 9, 8.5
            for a in range(0, 360, 60):
                p = lambda r, b=0: (
                    x + r * math.sin(math.radians(a + b)),
                    y - r * math.cos(math.radians(a + b)),
                )
                v, z = p(4)
                d.line([(x, y), p(6.5)], g, 1)
                [
                    d.line(
                        [
                            (v, z),
                            (
                                v + 1.8 * math.sin(math.radians(a + b)),
                                z - 1.8 * math.cos(math.radians(a + b)),
                            ),
                        ],
                        g,
                        0.7,
                    )
                    for b in (-60, 60)
                ]

        return f

    # one state: pictures without an action
    for n in (0, 1):
        c.img("reapertino_freeze" + "_on" * n + ".png", 18, BH, flake(n))
    # only shows the mouse
    c.states(
        "reapertino_freeze_do.png",
        18,
        BH,
        lambda d, u, i: (
            i and d.rect(0, 0, 18, BH, (255, 255, 255, 26) if i == 1 else (0, 0, 0, 60), r=4)
        ),
    )
    buttons(c, "track_phase_norm", 18, BH, phase(0))
    buttons(c, "track_phase_inv", 18, BH, phase(1))
    key(c, "track_mono", "Mono", 34, BH, "lr", p["accent"], W, 9.5)
    key(c, "track_stereo", "Mono", 34, BH, "lr", size=9.5)
    # volume pill: groove, transparent slider background, round thumb
    c.img(
        "reapertino_pill.png",
        24,
        BH,
        lambda d, u: d.rect(0, 0, 24, BH, L["well"], r=BH / 2),
        (10, 8, 10, 8),
    )
    c.img("tcp_volbg.png", 24, BH, lambda d, u: None)
    c.img("tcp_volthumb.png", T, BH, lambda d, u: cap(c, d, u))
    # meter: strip of 8 bands (unlit, lit | unlit, lit second colour | record armed | clipped), drawn along the pill
    g, y, r = (75, 217, 100), (240, 212, 48), (240, 120, 36)

    def strip(d, u):
        for b in range(8):
            for x in range(128):
                t = x / 127
                q = (
                    g
                    if t < 0.66
                    else mix(g, y, (t - 0.66) / 0.12)
                    if t < 0.78
                    else y
                    if t < 0.92
                    else r
                )
                d.rect(x, b * 4, x + 1, b * 4 + 4, q if b % 2 else CLEAR)  # unlit is clear

    c.img("meter_strip_h.png", 128, 32, strip)
    c.img("meter_strip_h_rms.png", 128, 32, strip)
    # gain reduction: only in the mixer, as in Logic
    c.img("meter_strip_h_gr.png", 128, 8, lambda d, u: d.rect(0, 0, 128, 8, L["well"]))
    for n in ("meter_bg_h.png", "meter_bg_tcp.png"):
        c.img(n, 8, 8, lambda d, u: d.rect(0, 0, 8, 8, L["well"]))
    for n in ("meter_ol_h.png", "meter_ol_tcp.png"):
        c.img(n, 8, 8, lambda d, u: None)
    c.img("meter_clip_h.png", 8, 4, lambda d, u: d.rect(4, 0, 8, 4, (232, 70, 56)))
    # REAPER would paint these unscaled over the mixer meter too
    for n in ("mute", "foldermute", "automute", "unsolo", "solodim"):
        c.img(f"meter_{n}.png", 16, 16, lambda d, u: None)
    # pan knob: 49 frames, arc from the centre to the value
    knob(c, "tcp_pan_knob_stack.png")
    knob(c, "tcp_wid_knob_stack.png")
    for n in ("tcp_pan_knob_small.png", "tcp_width_knob_small.png"):
        c.img(n, 24, 24, lambda d, u: None)

    # folders: disclosure triangle, folder role button, frame around a stack
    def chev(kind):
        def f(d, u, i):
            q = (txt if i else mix(txt, p["text_dim"], 0.3)) + (255,)
            if kind == "open":
                d.line([(4.5, 6.5), (9, 11), (13.5, 6.5)], q, 1.6)
            elif kind == "small":
                d.line([(4.5, 5), (9, 9.5), (13.5, 5)], q, 1.6)
                d.line([(5, 13), (13, 13)], q, 1.4)
            else:
                d.line([(7, 4.5), (11.5, 9), (7, 13.5)], q, 1.6)

        return f

    for n, q in (
        ("track_fcomp_off", "open"),
        ("track_fcomp_small", "small"),
        ("track_fcomp_tiny", "closed"),
    ):
        c.states(n + ".png", 18, 18, chev(q))

    def role(kind):
        def f(d, u, i):
            q = (txt if i else p["text_dim"]) + (255 if kind or i else 120,)
            d.rect(3, 4, 8, 7, q, r=1)
            d.rect(3, 5.5, 15, 13, q, r=1.5)
            if kind == "last":
                d.poly([(6, 7.5), (12, 7.5), (9, 11.5)], p["header"] + (255,))

        return f

    for n, q in (("off", ""), ("on", "on"), ("last", "last")):
        c.states(f"track_folder_{n}.png", 18, 16, role(q))
    for n, q in zip(("", "_sel"), L["frame"]):
        c.img(
            f"reapertino_frame{n}.png",
            24,
            24,
            lambda d, u, q=q: d.rect(0, 0, 24, 24, q, r=6),
            (7, 7, 7, 7),
        )
    # the first track of a stack has a round corner
    if L["band"]:
        c.img(
            "reapertino_corner.png",
            7,
            7,
            lambda d, u: (d.rect(0, 0, 7, 7, L["band"]), d.rect(0, 0, 14, 14, CLEAR, r=7)),
        )
    # icons, one set for each background: header, selected header, frame of a stack. The mixer uses
    # the first two (mcp.py), or its own second one
    for suf, bg in grounds(c) + ([("_strip", p["icon_strip"])] if "icon_strip" in p else []):
        for n in symbols.ART:
            for k in kit.SCALES:
                c._put(f"reapertino_sym{suf}_{n}.png", k, symbols.picture(n, bg, k))
        for n in symbols.MIXER if "_st" not in suf else ():
            for k in kit.SCALES:
                c._put(f"reapertino_sym{suf}_m_{n}.png", k, symbols.picture(n, bg, k, True))
    fade(c, "reapertino_fade.png", p["header"])
    fade(c, "reapertino_fade_sel.png", p["header_sel"])
    if L["band"]:
        fade(c, "reapertino_fade_band.png", L["band"])
    c.img(
        "tcp_recinput.png", 24, BH, lambda d, u: d.rect(0, 0, 24, BH, L["well"], r=4), (6, 6, 6, 6)
    )
    for n in ("tcp_namebg", "tcp_main_namebg", "tcp_main_namebg_sel"):
        c.img(n + ".png", 12, 12, lambda d, u: None)

    # line between pinned tracks (master) and the rest, with a small grip centred under the pan
    # knobs
    def divider(more):
        def f(d, i):
            d.rect(0, 0, 44, 10, p["header_line"])
            g = txt if i else p["text_dim"]
            [d.rect(16, 3 + 3 * j, 28, 4 + 3 * j, g) for j in range(2)]
            if more:
                d.rect(0, 0, 44, 1, p["accent"])

        return f

    # only the part left of the grip stretches
    for n, m in (("tcp_pinned_divider", 0), ("tcp_pinned_divider_overflow", 1)):
        marked(c, n, 44, 10, divider(m), (2, 0, 32, 0))
    # with the line between tracks
    for n, q in (("tcp_iconbg", p["header"]), ("tcp_iconbgsel", p["header_sel"])):
        c.img(
            n + ".png",
            6,
            6,
            lambda d, u, q=q: (d.rect(0, 0, 6, 6, q), d.rect(0, 5, 6, 6, p["header_line"])),
            (1, 1, 1, 2),
        )
    for n in ("toosmall_b.png", "toosmall_r.png"):
        c.img(n, 8, 8, lambda d, u: None)


def grounds(c):
    """(ending of the names, colour) of what icons stand on"""
    p = c.p
    f = look(c)["frame"]
    return [
        ("", p["header"]),
        ("_sel", p["header_sel"]),
        ("_st", f[0]),
        *(("_st_sel", q) for q in f[1:]),
    ]


KNOB = 22


def knob(c, name, arc=(82, 212, 100), n=49, s=KNOB, pad=0):
    """dark open ring, in it the value from the centre; the knob with a pointer"""
    L = look(c)
    m = s / 2
    z = (s - 2 * pad) / 22

    def f(d, u, i):
        t = i / (n - 1) * 2 - 1
        a = t * 143
        R = m - pad
        b = 3.3 * z
        r = 7.5 * z
        box = (m - R, m - R, m + R, m + R)
        d.arc(*box, 127, 413, L["ring"], b)
        if abs(t) > 0.001:
            x, y = sorted((-90, -90 + a))
            d.arc(*box, x, y, arc, b)
        else:
            d.arc(*box, -93, -87, arc, b)
        k = L["knob"]
        d.oval(m - r, m - r, m + r, m + r, lighten(k, 0.16))
        d.oval(m - r + 0.6, m - r + 0.8, m + r - 0.6, m + r - 0.5, k)
        q = math.radians(a - 90)
        d.line(
            [
                (m + math.cos(q) * 3.2 * z, m + math.sin(q) * 3.2 * z),
                (m + math.cos(q) * 7.2 * z, m + math.sin(q) * 7.2 * z),
            ],
            L["point"],
            1.3,
        )

    c.vstack(name, s, s, f, n)


def marked(c, name, w, h, draw, nine, vertical=False):
    """three button states with stretch marks, side by side or stacked"""
    for k in kit.SCALES:
        one = [c._render(w, h, k, lambda im, f, i=i: draw(kit.Pen(im, f), i)) for i in range(3)]
        a, b = one[0].size
        o = Image.new("RGBA", (a, b * 3) if vertical else (a * 3, b))
        [o.paste(x, (0, b * i) if vertical else (a * i, 0)) for i, x in enumerate(one)]
        c._put(name + ".png", k, kit.border(o, nine, k))


# FX, send and parameter slots
def slots(c, name, h, draw, nine):
    marked(c, name, 40, h, draw, nine, True)


def fade(c, name, bg):
    """the background colour fading in from the left: lies over the end of a name that is too long"""
    for k in kit.SCALES:  # set pixel by pixel: scaling down would shift the colour by a shade
        im = Image.new("RGBA", (round(10 * k), round(16 * k)))
        for x in range(im.width):
            im.paste(
                tuple(bg) + (round(255 * min(1, (x + 1) / (im.width - 1.5 * k))),),
                (x, 0, x + 1, im.height),
            )
        c._put(name, k, im)


def slot_images(c):
    p = c.p
    by = mix(p["button"], p["header"], 0.35)
    off = mix(p["rec"], p["header"], 0.65)

    def full(col, a=255):
        def f(d, i):
            d.rect(
                0,
                0,
                40,
                17,
                (lighten(col, 0.12 * (i == 1)) if col else (255, 255, 255))
                + (a if col else (14, 36, 52)[i],),
                r=3,
            )

        return f

    for n, q in (("norm", fx_blue(c)), ("byp", by), ("off", off), ("empty", None)):
        slots(c, "tcp_fxlist_" + n, 18, full(q), (4, 4, 4, 4))
        slots(c, "tcp_fxparm_fx_" + n, 18, full(q), (4, 4, 4, 4))
        slots(c, "tcp_fxparm_" + n, 18, full(q and mix(q, p["header"], 0.55)), (4, 4, 22, 4))
    for t in ("", "2"):
        for n, q in (
            ("norm", fx_blue(c)),
            ("mute", by),
            ("midihw", mix(p["metronome"], p["header"], 0.2)),
            ("empty", None),
        ):
            slots(c, f"tcp_sendlist_{n}{t}", 18, full(q), (4, 4, 22, 4))
        c.img(f"tcp_sendlist_meter{t}.png", 8, 8, lambda d, u: None)
        knob(c, f"tcp_send_knob_stack{t}.png", (255, 255, 255), 49, 18, 1.5)
    knob(c, "tcp_fxparm_knob_stack.png", (255, 255, 255), 49, 18, 1.5)
    c.img("tcp_fxlist_bg.png", 8, 8, lambda d, u: None)
    c.img("tcp_fxparm_bg.png", 8, 8, lambda d, u: None)


# ---------- layout ----------
PILL, DEEP = 111, 4  # longest pill; levels of nested stacks that move to the right


def build(c):
    images(c)
    slot_images(c)
