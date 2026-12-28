"""Everything that is rarely seen: volume pill and names inside a region, the info tiles of the track list, tempo basis, monitor FX, the small MIDI editor inside
a region, and the colours of REAPER windows that Logic does not have. Nothing here is Logic's, it only has to fit in. With this part the theme needs no file of REAPER's own theme."""

import colorsys, math
from PIL import Image, ImageFont
from kit import SCALES, mix, lighten, darken, border
import kit
from parts import icons
from parts.arrange import dm

W = (255, 255, 255)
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


# normal, mouse over, pressed
def lit(i, c, a=0.14):
    return lighten(c, a) if i == 1 else darken(c, a) if i == 2 else c


def cap(d, x0, y0, x1, y1, c):
    d.rect(x0, y0, x1, y1, c, r=(y1 - y0) / 2)


def fit(d, x, y, t, size, room, c):
    """text that gets smaller when it is wider than room"""
    f = ImageFont.truetype(kit.font(500), 100)
    w = f.getlength(t) * size / 100
    d.text(x, y, t, size * min(1, room / w), c)


def thumb(im):
    """frame of a slider's thumb: only the two lower corners are marked"""
    o = Image.new("RGBA", (im.width + 2, im.height + 2))
    o.paste(im, (1, 1))
    o.putpixel((0, o.height - 1), kit.PINK)
    o.putpixel((o.width - 1, o.height - 1), kit.PINK)
    return o


def quarter(d, x, y, c, kind="quarter", dotted=False):
    """a single note, x,y = middle of its head"""
    if kind == "half":
        d.oval(x - 2.6, y - 2, x + 2.6, y + 2, None, c, 1.2)
    else:
        d.oval(x - 2.6, y - 2, x + 2.6, y + 2, c)
    d.rect(x + 1.7, y - 9.5, x + 2.7, y, c)
    if kind == "eighth":
        icons.ln(d, [(x + 2.3, y - 9.2), (x + 5, y - 6.6), (x + 5, y - 4)], c, 1.1)
    if dotted:
        icons.dot(d, x + 5.6, y + 0.6, 0.95, c)


def clock(d, x, y, r, c, lw=1.2):
    icons.ring(d, x, y, r, c, lw)
    icons.ln(d, [(x, y - r * 0.55), (x, y), (x + r * 0.45, y + r * 0.2)], c, lw)


def build(c):
    p = c.p
    ink, dim, B, well = p["text"], p["text_dim"], p["button"], p["well"]
    auto = {
        "off": dim,
        "trim": dim,
        "read": p["slot_read"],
        "touch": p["cycle"],
        "latch": (168, 98, 232),
        "write": p["rec"],
        "preview": p["accent"],
        "bypass": p["rec"],
    }
    on = lambda q: (20, 20, 20) if sum(q) > 430 else W

    def single(name, w, h, draw, ks, n=1, nine=None):
        """ks: {folder and name of the file: scale}, for pictures that REAPER wants in other sizes than the usual three"""
        for f, k in ks.items():
            one = [c._render(w, h, k, lambda im, s: draw(kit.Pen(im, s), k, i)) for i in range(n)]
            o = Image.new("RGBA", (one[0].width * n, one[0].height))
            for i, x in enumerate(one):
                o.paste(x, (x.width * i, 0))
            c.files[f.replace("*", name)] = border(o, nine, k) if nine else o

    both = lambda name, draw, inline=False: single(
        name,
        14,
        14,
        draw,
        {"*.png": 1, "*_hidpi.png": 2, **({"200/*.png": 2} if inline else {})},
        3,
    )
    for n in UNUSED:
        c.files[n + ".png"] = None

    # ---- regions: rank, time base, volume knob
    def tile(sign, on_=None):
        def f(d, u, i):
            q = on_ or (238, 238, 238)
            d.rect(
                0, 0, 14, 14, q + ([170, 215, 240][i],) if on_ else q + ([120, 190, 225][i],), r=3
            )
            sign(d, (20, 20, 20) if sum(q) > 430 else W)

        return f

    def arrow(up):
        return lambda d, g: (
            icons.ln(d, [(7, 11), (7, 5)] if up else [(7, 3), (7, 9)], g, 1.4),
            icons.head(d, 7, 2.6 if up else 11.4, -90 if up else 90, g, 3.2),
        )

    both("item_rank", tile(lambda d, g: icons.ln(d, [(4, 7), (10, 7)], g, 1.5)))
    both("item_rank_up", tile(arrow(1), p["slot_read"]))
    both("item_rank_down", tile(arrow(0), p["rec"]))
    beat = lambda d, g: quarter(d, 6.2, 10.6, g)
    time = lambda d, g: clock(d, 7, 7, 4.3, g)
    for n, q in (("", None), ("_on", p["accent"])):
        both("item_timebase_beat" + n, tile(beat, q))
        both("item_timebase_time" + n, tile(time, q))

    def volknob(d, u, i):
        h = 20
        d.oval(
            1.5,
            h / 2 - 6.5,
            14.5,
            h / 2 + 6.5,
            lit(i, (214, 214, 214), 0.25),
            (60, 60, 60, 150),
            0.8,
        )
        d.rect(7.4, h / 2 - 5.4, 8.6, h / 2 - 0.4, (40, 40, 40))

    single("item_volknob", 16, 20, volknob, {"*.png": 1}, 3)
    c.files["item_volknob_hidpi.png"] = Image.new("RGBA", (72, 28))
    for i in range(3):
        c.files["item_volknob_hidpi.png"].paste(
            c._render(
                24, 28, 1, lambda im, s: volknob(kit.Pen(im, s * 1.4, 1 / 1.4 * 1.2, 0), 1, i)
            ),
            (24 * i, 0),
        )
    c.img("folder_start.png", 20, 4, lambda d, u: d.vgrad(0, 0, 20, 4, (0, 0, 0, 70), (0, 0, 0, 0)))
    # ---- the small MIDI editor inside a region
    lens = lambda d, g, k: (
        icons.ring(d, 5.6, 5.6, 3, g, 1.3),
        icons.ln(d, [(7.9, 7.9), (10.8, 10.8)], g, 1.5),
        k and d.text(11, 4, k, 6.5, g),
    )
    dia = lambda d, g: d.poly([(7, 2.8), (11.2, 7), (7, 11.2), (2.8, 7)], g)
    tri = lambda d, g: d.poly([(4, 3), (11, 7), (4, 11)], g)

    def points(d, g):
        icons.ln(d, [(3, 10), (6, 5), (8.6, 8.4), (11, 4)], g, 1.2)
        icons.dot(d, 6, 5, 1.3, g)
        icons.dot(d, 8.6, 8.4, 1.3, g)

    inline = dict(
        ccwithitems_off=(points, None),
        ccwithitems_on=(points, p["accent"]),
        close=(
            lambda d, g: (
                icons.ln(d, [(4, 4), (10, 10)], g, 1.5),
                icons.ln(d, [(10, 4), (4, 10)], g, 1.5),
            ),
            None,
        ),
        fold_none=(lambda d, g: lens(d, g, ""), None),
        fold_unnamed=(lambda d, g: lens(d, g, "n"), p["cycle"]),
        fold_unused_unnamed=(lambda d, g: lens(d, g, "u"), p["input"]),
        fold_custom_view=(lambda d, g: lens(d, g, "c"), p["accent"]),
        noteview_rect=(lambda d, g: d.rect(2.6, 4.8, 11.4, 9.2, g, r=1), None),
        noteview_triangle=(tri, p["slot_read"]),
        noteview_diamond=(dia, (150, 90, 210)),
        scroll=(
            lambda d, g: (icons.head(d, 7, 2.6, -90, g, 3.4), icons.head(d, 7, 11.4, 90, g, 3.4)),
            None,
        ),
    )
    for n, (sign, q) in inline.items():
        both("midi_inline_" + n, tile(sign, q), True)
    single(
        "midi_inline_scrollbar",
        10,
        17,
        lambda d, u, i: cap(d, 1, 0, 9, 17, (0, 0, 0, 90)),
        {"*.png": 1, "200/*.png": 2},
        1,
        (5, 5, 1, 8),
    )
    for f, k in (("midi_inline_scrollthumb.png", 1), ("200/midi_inline_scrollthumb.png", 2)):
        o = Image.new("RGBA", (round(42 * k), round(14 * k)))
        for i in range(3):
            o.paste(
                c._render(
                    14,
                    14,
                    k,
                    lambda im, s: kit.Pen(im, s).rect(
                        1, 1, 13, 13, lit(i, (200, 200, 200), 0.35), r=3
                    ),
                ),
                (round(14 * k) * i, 0),
            )
        c.files[f] = border(o, (4, 5, 4, 5), k)
    # notes in the score: dark enough for white paper, the selected ones (lower half) brighter.
    # Columns as in midi_note_colormap: pitch, velocity, none, channel
    hsv = lambda h, s, v: tuple(round(x * 255) for x in colorsys.hsv_to_rgb(h % 360 / 360, s, v))
    m = Image.new("RGBA", (157, 130))
    cols = (
        [i * 30 for i in range(12)]
        + [250 - v * 250 / 127 for v in range(128)]
        + [None]
        + [(i * 5 + 6) % 16 * 22.5 for i in range(16)]
    )
    for x, h in enumerate(cols):
        for y in range(130):
            m.putpixel(
                (x, y),
                (
                    ((30, 30, 30) if y < 65 else p["accent"])
                    if h is None
                    else hsv(h, 0.85, 0.42)
                    if y < 65
                    else hsv(h, 0.9, 0.78)
                )
                + (255,),
            )
    c.files["midi_score_colormap.png"] = m
    # ---- automation of the whole project
    for n, q in auto.items():

        def f(d, u, i, q=q, n=n):
            cap(d, 2, 8, 56, 28, lit(i, mix(B, q, 0.55) if q != dim else B))
            icons.draw(d, "automation", 7, 11.5, W, 13)
            fit(d, 38, 18.4, n.capitalize(), 10.5, 30, W)

        c.states(f"global_{n}.png", 58, 36, f)
    # ---- pan and width as sliders (only when the layout has no room for knobs)
    for a in ("mcp", "tcp"):
        for n in ("panbg", "widthbg"):
            c.img(
                f"{a}_{n}.png",
                56,
                10,
                lambda d, u: (
                    d.rect(0, 2.5, 56, 7.5, well, r=2.5),
                    d.rect(27.5, 1, 28.5, 9, dim + (150,)),
                ),
                (6, 1, 6, 1),
            )
        for n in ("panthumb", "widththumb"):
            for k in SCALES:
                c._put(
                    f"{a}_{n}.png",
                    k,
                    thumb(
                        c._render(
                            13,
                            17,
                            k,
                            lambda im, s: kit.Pen(im, s).oval(
                                1.5, 3.5, 11.5, 13.5, p["knob"], darken(p["knob"], 0.5), 0.8
                            ),
                        )
                    ),
                )
    c.img(
        "tcp_vol_knob_small.png",
        24,
        24,
        lambda d, u: d.oval(2, 2, 22, 22, p["knob"], darken(p["knob"], 0.5), 1),
        (3, 3, 3, 3),
    )

    def stack(d, u, i):
        a = math.radians(-135 + 270 * i / 24)
        icons.dot(d, 10, 10, 7.6, p["knob"])
        icons.ln(
            d,
            [
                (10 + 3 * math.sin(a), 10 - 3 * math.cos(a)),
                (10 + 6.4 * math.sin(a), 10 - 6.4 * math.cos(a)),
            ],
            (20, 20, 20),
            1.5,
        )

    c.vstack("tcp_vol_knob_stack.png", 20, 20, stack, 25)
    c.img("tcp_idxbg_sel.png", 8, 8, lambda d, u: None)
    for n in ("in", "off", "out"):
        c.states(f"track_recmode_{n}.png", 42, 20, lambda d, u, i: None)
    # ---- monitor FX
    for n, q in (("off", B), ("on", p["slot_fx"]), ("byp", mix(p["rec"], B, 0.35))):
        c.states(
            f"monitor_fx_{n}.png",
            60,
            16,
            lambda d, u, i, q=q: (
                d.rect(0, 0, 60, 16, lit(i, q), r=5, corners=(True, False, False, True)),
                fit(d, 30, 8.3, "Monitor FX", 9.5, 52, W),
            ),
        )
    for n, q in (("off", B), ("on", p["slot_fx"]), ("byp", mix(p["rec"], B, 0.35))):
        c.states(
            f"monitor_fx_byp_{n}.png",
            16,
            16,
            lambda d, u, i, q=q: (
                d.rect(0, 0, 16, 16, lit(i, q), r=5, corners=(False, True, True, False)),
                d.rect(0, 2, 0.8, 14, (0, 0, 0, 90)),
                icons.draw(d, "power", 3, 3, W, 10),
            ),
        )

    # ---- transport: basis of the tempo, tap, time base, play rate
    def basis(kind, dotted):
        def f(d, u, i):
            d.rect(1, 1, 59, 19, lit(i, p["lcd"], 0.12), r=5)
            if i or not kind:
                fit(d, 30, 10.3, "Tap", 11, 50, W if i else p["lcd_text"])
            else:
                quarter(d, 22, 14, p["lcd_text"], kind, dotted)
                d.text(39, 10, "=", 12, p["lcd_label"])

        return f

    for k_ in ("eighth", "quarter", "half"):
        for e, t in (("", False), ("_dotted", True)):
            c.states(f"transport_basis_{k_}{e}.png", 60, 20, basis(k_, t))
    c.states("transport_tap.png", 60, 20, basis(None, False))

    def base(b):
        return lambda d, u, i: (
            d.rect(1, 4, 15, 32, lit(i, p["bar_group"], 0.12), r=4),
            clock(d, 8, 11.5, 3.9, W if not b else p["lcd_dim"]),
            quarter(d, 7.4, 27.6, W if b else p["lcd_dim"]),
        )

    c.states("transport_timebase_beat.png", 16, 36, base(True))
    c.states("transport_timebase_time.png", 16, 36, base(False))
    c.img(
        "transport_knob_bg_small.png", 36, 36, lambda d, u: d.oval(2, 2, 34, 34, well), (1, 1, 1, 1)
    )
    for k in SCALES:
        c._put(
            "transport_playspeedthumb.png",
            k,
            thumb(
                c._render(
                    27,
                    27,
                    k,
                    lambda im, s: (
                        kit.Pen(im, s).oval(6, 6, 21, 21, p["knob"], darken(p["knob"], 0.5), 1),
                        kit.Pen(im, s).rect(13, 7.5, 14, 13, (20, 20, 20)),
                    ),
                )
            ),
        )

    # ---- info tiles of the track list: a flat capsule, the colour says what it is about
    def info(name, text, q=None, sign=None, strong=False):
        def f(d, u):
            bg = q if q and strong else mix(p["header"], q, 0.32) if q else B
            fg = on(q) if q and strong else lighten(q, 0.45) if q else ink
            d.rect(1, 2, 59, 18, bg, r=5)
            x = 0
            if sign:
                sign(d, fg)
                x = 8
            fit(d, 30 + x, 10.3, text, 9.5, 52 - 2 * x, fg)

        c.img(f"tcp_infoblock_{name}.png", 60, 20, f)

    line = lambda d, g: icons.draw(d, "automation", 4, 4.5, g, 11)
    for n, t, q, s in (
        ("env", "Trim", None, 0),
        ("env_read", "Read", auto["read"], 0),
        ("env_touch", "Touch", auto["touch"], 0),
        ("env_touched", "Touch", auto["touch"], 1),
        ("env_latch", "Latch", auto["latch"], 0),
        ("env_latched", "Latch", auto["latch"], 1),
        ("env_write", "Write", auto["write"], 0),
        ("env_preview", "Preview", auto["preview"], 0),
        ("env_preview_latched", "Preview", auto["preview"], 1),
    ):
        info(n, t, q, line, s)
    out = lambda d, g: icons.head(d, 13.5, 10, 0, g, 4.5)
    into = lambda d, g: icons.head(d, 5.5, 10, 180, g, 4.5)
    two = lambda d, g: (icons.head(d, 14, 7, 0, g, 3.4), icons.head(d, 5, 13.4, 180, g, 3.4))
    for n, t, s in (
        ("io", "Output", out),
        ("io_r", "Out, Receive", two),
        ("io_s", "Out, Send", out),
        ("io_s_r", "Out, S, R", two),
        ("io_refer_r", "Receive", into),
        ("io_refer_s", "Send", out),
        ("io_refer_s_r", "Send, Rec.", two),
    ):
        info(n, t, None, s)
    for n, t, s in (
        ("io_dis", "No Output", None),
        ("io_r_dis", "Receive", into),
        ("io_s_dis", "Send", out),
        ("io_s_r_dis", "Send, Rec.", two),
    ):
        info(n, t, p["cycle"], s)
    info("mute", "Muted", p["mute"], None, True)
    info("foldermute", "Stack Muted", p["mute"])
    info("automute", "Auto Mute", p["rec"], None, True)
    info("notsolo", "Not Solo", p["mute"])
    info("solo_soloinplace", "Solo", p["solo"], None, True)
    info("solo_solodefeat", "Solo Safe", p["solo"])
    info("hidden_override", "Hidden", p["accent"])
    info("pinned_override", "Pinned", p["accent"])
    info("phase_normal", "Phase")
    info(
        "phase_invert",
        "Phase",
        p["accent"],
        lambda d, g: (
            icons.ring(d, 9, 10, 3.6, g, 1.2),
            icons.ln(d, [(5.6, 13.6), (12.4, 6.4)], g, 1.2),
        ),
        True,
    )
    dot = lambda d, g: icons.dot(d, 9.5, 10, 3.4, g)
    for n, t, s in (
        ("input", "Input", dot),
        ("midi_overdub", "Overdub", dot),
        ("midi_replace", "Replace", dot),
        ("norec", "Monitor Only", None),
        ("output_postfade", "Output", dot),
        ("output_prefade", "Pre Fader", dot),
    ):
        info("recarm_" + n, t, p["rec"], s)
    for e, q in (("", None), ("_on", p["accent"])):
        info("timebase_beat" + e, "Beats", q, lambda d, g: quarter(d, 9, 14, g))
        info("timebase_time" + e, "Time", q, lambda d, g: clock(d, 9.5, 10, 4, g))
    c.img("tcp_infoblock_bg.png", 60, 20, lambda d, u: d.rect(1, 2, 59, 18, B, r=5), (2, 2, 2, 2))
    for n in ("vol", "pan", "panl", "panr", "width"):
        c.img(
            f"tcp_infoblock_{n}_bg.png",
            60,
            20,
            lambda d, u, n=n: (
                d.rect(1, 2, 59, 18, B, r=5),
                n != "vol"
                and d.rect(
                    *{
                        "pan": (29.5, 3.5, 30.5, 6),
                        "panl": (3, 5, 4.5, 15),
                        "panr": (55.5, 5, 57, 15),
                        "width": (20, 15.5, 40, 16.5),
                    }[n],
                    dim,
                ),
            ),
        )
    colours(c)


def colours(c):
    p = c.p
    C, R = c.color, c.raw
    K = (0, 0, 0)
    acc = p["accent"]
    green = p["slot_read"]
    red = p["rec"]
    R("col_nodarkmodemiscwnd", 1)
    C("genlist_selfg", W)
    C("col_buttonbg", K)
    C("col_tl_bgsel", W)
    C("playrate_edited", p["cycle"])
    C("selitem_dot", W)
    R("itembg_drawmode", dm(1))
    R("fadearea_drawmode", dm(0))
    C("locked_overlay_col", K)
    C("col_routingact", green)
    C("col_vudoint", K)
    for a, q in (("tcp", 0.2), ("mcp", 0.12)):
        R(a + "_list_scrollbar_mode", dm(q))
        R(a + "_list_scrollbar_mouseover_mode", dm(0.5))
    C("tcp_list_scrollbar", p["knob"])
    C("tcp_list_scrollbar_mouseover", W)
    C("midi_grid2", W)
    C("midi_selbg", W)
    C("midi_gridh", K)
    C("midi_notefg", W)
    C("midi_itemctl", K)
    C("midifont_col_light_unsel", W)
    C("score_fg", K)
    C("col_explorer_sel", W)
    C("explorer_pitchtext", W)
    # wiring diagram of the routing window
    for k, v in dict(
        ticon=p["text_dim"],
        recbg=mix(p["header"], red, 0.35),
        recv=p["button"],
        send=p["button"],
        parentwire_border=p["button"],
        parentwire_master=p["text"],
        parentwire_folder=p["text_dim"],
        pin_normal=p["text_dim"],
        pin_connected=green,
        pin_disconnected=darken(p["header"], 0.3),
        horz_col=p["button"],
        sendwire=p["slot_send"],
        hwoutwire=p["cycle"],
        recinputwire=red,
        hwout=p["button"],
        activity=green,
    ).items():
        C("wiring_" + k, v)
    # groups: 16 hues that lie far apart, then the same lighter, darker and paler. The numbers of
    # the groups are what counts
    C("autogroup", W)
    for i in range(64):
        s, v = ((0.75, 0.95), (0.45, 1), (0.8, 0.62), (0.35, 0.72))[i // 16]
        C(
            f"group_{i}",
            tuple(round(x * 255) for x in colorsys.hsv_to_rgb((i % 16 * 7 % 16) / 16, s, v)),
        )
    C("linkedlane_unsynced", p["input"])
    R("linkedlane_unsynced_mode", dm(0.6))
    C("pinned_track_gap_unreachable", red)
    R("pinned_track_gap_mode", dm(1))
    c.font("user_font15", 29)
