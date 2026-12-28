#!/usr/bin/env python3
"""Pictures and colours of the panels (inspector, library):  python3 panels/build.py [folder [classic|dark13]]  ->  dist/panels/, dist/panels-dark13/

  look.lua       colours of this look, and where each picture stands in the sheets
  sheet-100.png  all pictures for 100% (sheet-150.png, sheet-200.png). A panel loads one sheet only, the one of its scale

Fader cap and knobs are the pictures of the mixer (theme/parts/mcp.py), colours come from the same place, so a strip in the inspector looks like a strip in the
mixer. The icons are those of the control bar and toolbars (theme/parts/icons.py), the instruments those of the track list."""

import importlib.util, io, math, os, sys

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(HERE)
sys.path.insert(0, ROOT + "/theme")
sys.dont_write_bytecode = True
from PIL import Image
import kit
from kit import Ctx, SCALES, mix, lighten, darken
from parts import icons, mcp, symbols

WIDTH = 1024  # of a sheet at 100%
ICONS = dict(
    stereo=15,
    mono=15,
    plus=10,
    trash=13,
    filter=13,
    speaker=13,
    wave=13,
    midiin=13,
    keys=13,
    fx=13,
    files=13,
    folder=13,
    lock=11,
    bounce=12,
    library=14,
    inspector=14,
    eye=13,
    info=13,
)

# icons of the library, after those of Logic's browser: {name: (width, height, drawing)}
W = (255, 255, 255)
HOLE = (0, 0, 0, 0)
ln, ring, dot, frame, curve, bez = (
    icons.ln,
    icons.ring,
    icons.dot,
    icons.frame,
    icons.curve,
    icons.bez,
)


def b_grid(d):
    [frame(d, x, y, x + 4, y + 4, W, 1, 1) for x in (0, 5) for y in (0, 5)]


def b_wave(d):
    [
        d.rect(2 * i, 5.5 - h, 2 * i + 1, 5.5 + h, W, 0.5)
        for i, h in enumerate((1.5, 3.5, 5.5, 2.5, 4.5, 1.5))
    ]


def b_keys(d):
    d.rect(0, 0, 11, 10, W, 1.7)
    [d.rect(x, 0, x + 1, 6, HOLE) for x in (2, 5, 8)]
    [d.rect(x + 0.25, 6, x + 0.75, 10, HOLE) for x in (2, 5, 8)]


def b_knob(d):
    d.oval(0.2, 0.2, 10.8, 10.8, W)
    d.rect(4.95, 1.1, 6.05, 4.6, HOLE, 0.5)


def b_folder(d):
    ln(
        d,
        [
            (0.8, 8.5),
            (0.5, 8.2),
            (0.5, 0.8),
            (0.8, 0.5),
            (4, 0.5),
            (5.2, 1.5),
            (10.9, 1.5),
            (11.5, 2.1),
            (11.5, 8.2),
            (11.2, 8.5),
            (0.8, 8.5),
        ],
        W,
        1,
    )
    d.rect(2, 3, 10, 4, W)


def b_link(d):
    # two rings of a chain, each a long round box turned by 45 degrees, open where the other one
    # goes over it
    for x, y, gap in ((8.5, 4.5, (100, 175)), (4.5, 8.5, (-80, -5))):
        q = [
            (x + 1.5 * math.copysign(1, math.cos(t)) + 2.7 * math.cos(t), y + 2.7 * math.sin(t))
            for t in (math.radians(a) for a in range(gap[1], gap[0] + 361, 5))
        ]
        ln(d, icons.rot(q, -45, x, y), W, 1.15)


def b_replace(d):
    ln(
        d,
        [(11.6, 2.7), (12.4, 3.4), (12.4, 9.6), (11.7, 10.4), (4, 10.4), (3.3, 9.7), (3.3, 9.2)],
        W,
        1.1,
    )
    d.rect(0, 0, 10.4, 8.2, W, 1.6)
    ln(d, [(2.6, 4.1), (7.4, 4.1)], HOLE, 1.05)
    ln(d, [(5.6, 2.2), (7.6, 4.1), (5.6, 6)], HOLE, 1.05)


def b_filter(d):
    [d.rect(a, y, 11 - a, y + 1, W, 0.5) for a, y in ((0, 0), (1.5, 3), (3, 6))]


def b_heart(d):
    d.poly(
        bez((5.5, 9.8), (1.2, 6.6), (-1.2, 3.4), (1.1, 1.2))
        + bez((1.1, 1.2), (2.6, -0.2), (4.6, 0.4), (5.5, 2.1))
        + bez((5.5, 2.1), (6.4, 0.4), (8.4, -0.2), (9.9, 1.2))
        + bez((9.9, 1.2), (12.2, 3.4), (9.8, 6.6), (5.5, 9.8)),
        W,
    )


def b_hollow(d):
    ln(
        d,
        bez((5.5, 9.2), (1.6, 6.3), (-0.4, 3.5), (1.4, 1.6))
        + bez((1.4, 1.6), (2.8, 0.3), (4.6, 0.8), (5.5, 2.6))
        + bez((5.5, 2.6), (6.4, 0.8), (8.2, 0.3), (9.6, 1.6))
        + bez((9.6, 1.6), (11.4, 3.5), (9.4, 6.3), (5.5, 9.2)),
        W,
        1,
    )


def b_person(d):
    dot(d, 4.5, 2.3, 2.2, W)
    d.poly(bez((0, 9), (0, 6), (2, 5.1), (4.5, 5.1)) + bez((4.5, 5.1), (7, 5.1), (9, 6), (9, 9)), W)


def b_chev(d):
    ln(d, [(0.6, 0.6), (4, 3.9), (7.4, 0.6)], W, 1.1)


def b_more(d):
    ln(d, [(0.8, 0.8), (4.2, 4), (0.8, 7.2)], W, 1.1)


def b_lens(d):
    ring(d, 4.2, 4.2, 3.7, W, 1)
    ln(d, [(7, 7), (10, 10)], W, 1.15)


def b_plus(d):
    d.rect(4, 0, 5, 9, W, 0.5)
    d.rect(0, 4, 9, 5, W, 0.5)


def b_dots(d):
    [dot(d, x, 1.5, 1.2, W) for x in (1.5, 5.5, 9.5)]


def b_options(d):
    ring(d, 6, 6, 5.2, W, 1)
    [dot(d, x, 6, 0.85, W) for x in (3.5, 6, 8.5)]


def b_revert(d):
    ln(
        d,
        [(2.2, 3.6), (7.4, 3.6)]
        + curve(
            lambda t: (7.4 + 3.1 * math.cos(t), 6.7 + 3.1 * math.sin(t)),
            -math.pi / 2,
            math.pi / 2,
            16,
        )
        + [(3.6, 9.8)],
        W,
        1.15,
    )
    ln(d, [(3.7, 0.9), (1, 3.6), (3.7, 6.3)], W, 1.15)


def b_save(d):
    ln(
        d,
        [
            (3.4, 4.4),
            (1.4, 4.4),
            (0.8, 5),
            (0.8, 10.4),
            (1.4, 11),
            (9.6, 11),
            (10.2, 10.4),
            (10.2, 5),
            (9.6, 4.4),
            (7.6, 4.4),
        ],
        W,
        1.1,
    )
    ln(d, [(5.5, 0.8), (5.5, 7.6)], W, 1.1)
    ln(d, [(3.4, 5.6), (5.5, 7.7), (7.6, 5.6)], W, 1.1)


def b_cross(d):
    d.oval(0, 0, 11, 11, W)
    ln(d, [(3.6, 3.6), (7.4, 7.4)], HOLE, 1.1)
    ln(d, [(7.4, 3.6), (3.6, 7.4)], HOLE, 1.1)


def b_close(d):
    ln(d, [(0.8, 0.8), (7.2, 7.2)], W, 1.15)
    ln(d, [(7.2, 0.8), (0.8, 7.2)], W, 1.15)


def _tile(d):
    d.rect(0, 0, 13, 13, (50, 50, 50), 3.4)


def b_tile_sound(d):
    _tile(d)
    d.rect(3, 3, 10, 10, (100, 216, 77), 1)
    [d.rect(x, 3, x + 1, 7.4, (50, 50, 50)) for x in (4, 6, 8)]
    [d.rect(x + 0.4, 7, x + 0.6, 10, (50, 50, 50)) for x in (4, 6, 8)]


def b_tile_fx(d):
    _tile(d)
    d.oval(2.3, 2.3, 10.7, 10.7, (58, 132, 250))
    d.rect(6, 2.6, 7, 6, (50, 60, 78))


def b_tile_set(d):
    _tile(d)
    [
        (
            d.rect(3, y, 10, y + 1, (236, 176, 64), 0.5),
            dot(d, x, y + 0.5, 1.5, (236, 176, 64)),
            dot(d, x, y + 0.5, 0.6, (50, 50, 50)),
        )
        for x, y in ((8, 3), (5, 6), (8, 9))
    ]


BROWSER = dict(
    grid=(9, 9, b_grid),
    wave=(11, 11, b_wave),
    keys=(11, 10, b_keys),
    knob=(11, 11, b_knob),
    folder=(12, 9, b_folder),
    link=(13, 13, b_link),
    replace=(13, 11, b_replace),
    filter=(11, 7, b_filter),
    heart=(11, 10, b_heart),
    hollow=(11, 10, b_hollow),
    person=(9, 9, b_person),
    chev=(8, 5, b_chev),
    more=(5, 8, b_more),
    lens=(11, 11, b_lens),
    plus=(9, 9, b_plus),
    dots=(11, 3, b_dots),
    options=(12, 12, b_options),
    revert=(11, 11, b_revert),
    save=(11, 12, b_save),
    cross=(11, 11, b_cross),
    close=(8, 8, b_close),
    tile_sound=(13, 13, b_tile_sound),
    tile_fx=(13, 13, b_tile_fx),
    tile_set=(13, 13, b_tile_set),
)


def colours(c):
    p, L = c.p, mcp.look(c)
    dark = c.variant == "dark13"
    panel = L["strip"] if dark else (78, 78, 78)
    extra = {
        m.PRE + n: v
        for m in features()
        for n, v in (m.colours(dark, L, p) if hasattr(m, "colours") else {}).items()
    }
    return dict(
        extra,
        panel=panel,
        head=(38, 38, 38) if dark else (66, 66, 66),
        line=(18, 18, 18) if dark else (48, 48, 48),
        card=(26, 27, 28) if dark else (84, 84, 84),
        row=(39, 40, 42) if dark else (74, 74, 74),
        # dim, faint: small print that has to be read, 4:1 or more on panel and card
        field=(15, 15, 16) if dark else (56, 56, 56),
        text=L["text"],
        dim=(160, 160, 162) if dark else (208, 208, 208),
        faint=(138, 138, 140) if dark else (190, 190, 190),
        button=L["btn"],
        button_text=L["text"],
        off=(41, 41, 42) if dark else (72, 72, 72),
        off_text=(120, 120, 122) if dark else (160, 160, 160),
        fx=L["fx"],
        instrument=p["slot_instr"] if not dark else (0, 125, 42),
        midifx=(58, 60, 64) if dark else (100, 100, 100),
        read=L["read"],
        touch=L["touch"],
        latch=L["latch"],
        preview=kit.mix(p["mute"], L["btn"], 0.3),
        write=L["write"],
        mute=p["mute"],
        solo=p["solo"],
        rec=p["rec"],
        input=p["input"],
        accent=p["accent"],
        well=L["well"],
        empty=L["empty"],
        groove=L["bar"],
        peak=(0, 213, 68) if dark else L["green"],
        clip=(255, 74, 66),
        # the inspector, measured in Apple's picture. title, sub: headers. value: units and pop-ups.
        # empty: free slots and what is written on them. edge: above the strips
        title=(224, 224, 224) if dark else (184, 184, 184),
        sub=(157, 157, 157) if dark else L["text"],
        value=(169, 169, 170) if dark else L["text"],
        box=(28, 28, 28) if dark else (81, 81, 81),
        stripe=(77, 77, 77),
        rowline=(35, 35, 35) if dark else (81, 81, 81),
        group=(52, 52, 52) if dark else (70, 70, 70),
        entry=(20, 20, 20) if dark else (66, 66, 66),
        empty_text=(112, 112, 112) if dark else (150, 150, 150),
        set_text=(130, 130, 130) if dark else (190, 190, 190),
        seam=(23, 23, 23) if dark else (58, 58, 58),
        edge=(0, 0, 0) if dark else (48, 48, 48),
        split=(62, 62, 62) if dark else (70, 70, 70),
        number_field=(23, 23, 23) if dark else L["well"],
        block=(23, 23, 23) if dark else L["bar"],
        axis=(6, 6, 6) if dark else (30, 30, 30),
        dash=(92, 92, 92) if dark else (140, 140, 140),
        dot=(56, 56, 56) if dark else (112, 112, 112),
        slit=(8, 8, 8) if dark else L["well"],
        gain=(124, 42, 198) if dark else (150, 84, 214),
        top=(255, 140, 0) if dark else (235, 90, 40),
        yellow=(254, 212, 0),
        green=(0, 213, 68) if dark else (60, 205, 85),
        meter=(0, 205, 66) if dark else (61, 214, 88),
        hot=(247, 204, 38),
        over=(255, 120, 30),
        tick=(112, 112, 114) if dark else (150, 150, 150),
        number=(150, 150, 152) if dark else (196, 196, 196),
        # the library, measured in Apple's pictures of the browser (Logic 13) and the library (Logic
        # 11). l_: list; row_a, row_b: stripes; way: chosen on the way to the last column
        b_head=(38, 38, 38) if dark else (49, 49, 49),
        b_line=(26, 26, 26) if dark else (40, 40, 40),
        b_list=(28, 28, 28) if dark else (61, 61, 61),
        row_a=(25, 25, 25) if dark else (61, 61, 61),
        row_b=(20, 20, 20) if dark else (56, 56, 56),
        b_track=(39, 39, 39) if dark else (56, 56, 56),
        b_thumb=(104, 104, 104) if dark else (118, 118, 118),
        b_foot=(34, 34, 34) if dark else (71, 71, 71),
        b_field=(24, 24, 24) if dark else (58, 58, 58),
        b_edge=(47, 47, 47) if dark else (74, 74, 74),
        b_hint=(151, 151, 151) if dark else (140, 140, 140),
        b_text=(219, 219, 219),
        b_path=(153, 153, 153) if dark else (170, 170, 170),
        b_small=(118, 118, 118) if dark else (160, 160, 160),
        b_mark=(149, 149, 149) if dark else (176, 176, 176),
        chosen=(10, 59, 97) if dark else (44, 92, 150),
        way=(57, 57, 57) if dark else (83, 83, 83),
        b_button=(55, 55, 55) if dark else (89, 89, 89),
        b_dead=(45, 45, 45) if dark else (80, 80, 80),
        on=(0, 98, 173) if dark else (52, 110, 182),
        on_text=(216, 231, 242) if dark else (240, 240, 240),
        b_card=(48, 48, 49) if dark else (70, 70, 70),
        b_group=(61, 62, 63) if dark else (84, 84, 84),
        b_tag=(37, 37, 38) if dark else (54, 54, 54),
        t_kind=(152, 60, 185),
        t_kind2=(206, 96, 226),
        t_plug=(35, 153, 65),
        t_plug2=(70, 206, 104),
        t_fx=(179, 149, 0),
        t_fx2=(222, 190, 40),
        t_type=(76, 92, 214),
        t_type2=(130, 143, 255),
        select=(0, 88, 160) if dark else (52, 110, 182),
        hover=(255, 255, 255),
        curve=(0, 198, 236) if dark else (118, 176, 232),
        name=L["name"],
        ring=L["ring"],
        knob=L["knob"],
    )


def frames(im, n):
    """one picture of n stacked frames -> the frames"""
    w, h = im.size
    h //= n
    return [im.crop((0, i * h, w, i * h + h)) for i in range(n)]


def longer(im, k):
    """the fader cap of the inspector is 6 pixels longer than the one of the mixer, in Logic too: repeats rows above and below the line"""
    n = int(3 * k + 0.5)
    a, b = int(6 * k), int(22 * k)
    w, h = im.size
    o = Image.new("RGBA", (w, h + 2 * n))
    y = 0
    for r0, r1 in ((0, a), (a, a + n), (a, b), (b, b + n), (b, h)):
        o.paste(im.crop((0, r0, w, r1)), (0, y))
        y += r1 - r0
    return o


def pictures(c, k):
    """{name: [frames]} for one scale"""
    # its last column is empty, for the mixer only
    pre = "" if k == 1 else f"{round(k * 100)}/"
    cap = c.files[pre + "mcp_volthumb.png"]
    o = {"cap": [cap.crop((0, 0, cap.width - 1, cap.height))]}
    if c.variant == "dark13":
        o["cap"] = [longer(o["cap"][0], k)]
    for name, file in (("knob", "mcp_pan_knob_stack.png"), ("sendknob", "mcp_send_knob_stack.png")):
        im = c.files[pre + file]
        o[name] = frames(im, im.size[1] // im.size[0])
    col = colours(c)
    for n, s in ICONS.items():
        o["i_" + n] = [
            c._render(
                s, s, k, lambda im, f: icons.draw(kit.Pen(im, f), n, 0, 0, (255, 255, 255), s)
            )
        ]
    # small arrows: two chevrons (a menu opens), one (a section opens and closes)
    w = (255, 255, 255)
    o["updown"] = [
        c._render(
            9,
            13,
            k,
            lambda im, f: [
                icons.ln(kit.Pen(im, f), q, w, 1.2)
                for q in ([(1.6, 5), (4.5, 2), (7.4, 5)], [(1.6, 8), (4.5, 11), (7.4, 8)])
            ],
        )
    ]
    o["right"] = [
        c._render(
            7,
            12,
            k,
            lambda im, f: icons.ln(kit.Pen(im, f), [(1.3, 1.7), (5.7, 6), (1.3, 10.3)], w, 1.7),
        )
    ]
    o["down"] = [
        c._render(
            12,
            7,
            k,
            lambda im, f: icons.ln(kit.Pen(im, f), [(1.7, 1.3), (6, 5.7), (10.3, 1.3)], w, 1.7),
        )
    ]
    o["check"] = [
        c._render(
            12,
            12,
            k,
            lambda im, f: icons.ln(kit.Pen(im, f), [(2.6, 6.4), (5, 8.8), (9.6, 3.2)], w, 1.7),
        )
    ]
    o["power"] = [
        c._render(
            13,
            13,
            k,
            lambda im, f: [
                kit.Pen(im, f).arc(2, 2.4, 11, 11.4, -60, 240, w, 1.4),
                icons.ln(kit.Pen(im, f), [(6.5, 1.4), (6.5, 6.2)], w, 1.4),
            ],
        )
    ]
    o["cross"] = [
        c._render(
            12,
            12,
            k,
            lambda im, f: [
                kit.Pen(im, f).oval(0, 0, 12, 12, (255, 255, 255, 90)),
                icons.ln(kit.Pen(im, f), [(3.7, 3.7), (8.3, 8.3)], (20, 20, 20), 1.4),
                icons.ln(kit.Pen(im, f), [(8.3, 3.7), (3.7, 8.3)], (20, 20, 20), 1.4),
            ],
        )
    ]
    o["lens"] = [
        c._render(
            12,
            12,
            k,
            lambda im, f: [
                icons.ring(kit.Pen(im, f), 5, 5, 3.6, w, 1.4),
                icons.ln(kit.Pen(im, f), [(7.7, 7.7), (10.8, 10.8)], w, 1.5),
            ],
        )
    ]
    for n, (bw, bh, f) in BROWSER.items():
        o["b_" + n] = [c._render(bw, bh, k, lambda im, q: f(kit.Pen(im, q)))]
    if c.variant == "classic":  # the large picture above the list
        for key in symbols.ART:
            o["h_" + key] = [symbols.white(key, 3 * k)]
        o["h_wave"] = o["h_audio"]
    pts = [
        (
            6.5 + (5.9 if i % 2 == 0 else 2.6) * math.sin(i * math.pi / 5),
            6.9 - (5.9 if i % 2 == 0 else 2.6) * math.cos(i * math.pi / 5),
        )
        for i in range(10)
    ]
    o["star"] = [c._render(13, 13, k, lambda im, f: kit.Pen(im, f).poly(pts, w))]
    o["dots"] = [
        c._render(
            13,
            5,
            k,
            lambda im, f: [icons.dot(kit.Pen(im, f), x, 2.5, 1.25, w) for x in (2.5, 6.5, 10.5)],
        )
    ]
    # dark ink for the tile in the track colour, and light for lists
    for key in symbols.KEYS:
        im = symbols.flat(key, k)
        o["s_" + key] = [im]
        l = Image.new("RGBA", im.size, (255, 255, 255, 0))
        l.putalpha(im.getchannel("A"))
        o["l_" + key] = [l]
    o["s_wave"] = o["s_audio"]
    o["l_wave"] = o["l_audio"]
    # white, exactly the drawing of the track headers: tint it with the colour of the track
    for key in symbols.ART:
        o["g_" + key] = [symbols.white(key, k)]
    o["g_wave"] = o["g_audio"]
    # each new panel keeps its pictures in a file of its own
    for m in features():
        for n, (bw, bh, f) in getattr(m, "PICTURES", {}).items():
            assert m.PRE + n not in o, n
            o[m.PRE + n] = [c._render(bw, bh, k, lambda im, q: f(kit.Pen(im, q)))]
        for n, fs in (m.more(c, k) if hasattr(m, "more") else {}).items():
            assert m.PRE + n not in o, n
            o[m.PRE + n] = fs
    return o


def features():
    """panels/parts/<panel>.py: PRE = 'sc_' (in front of its names), PICTURES = {name: (width, height, drawing)}, white like BROWSER; colours(dark, L, p) -> {name: (r, g, b)}; more(c, k) -> {name: [frames]}, optional"""
    d = HERE + "/parts"
    o = []
    for f in sorted(os.listdir(d)):
        if f.endswith(".py"):
            sp = importlib.util.spec_from_file_location("panel_" + f[:-3], d + "/" + f)
            m = importlib.util.module_from_spec(sp)
            sp.loader.exec_module(m)
            o.append(m)
    return o


def sheet(c, k):
    """packs the pictures in rows, highest first -> image, {name: (x, y, w, h, frames)}: frames follow each other in x, a new row when the sheet ends"""
    W = round(WIDTH * k)
    x = y = row = 0
    at = {}
    put = []
    P = pictures(c, k)
    for n, fs in sorted(P.items(), key=lambda q: (-q[1][0].size[1], q[0])):
        w, h = fs[0].size
        if len(fs) > 1:  # a knob: starts on its own row
            if x:
                y += row
                x = row = 0
            per = W // w
            at[n] = (0, y, w, h, len(fs), per)
            for i, f in enumerate(fs):
                put.append((f, i % per * w, y + i // per * h))
            y += -(-len(fs) // per) * h
            continue
        if x + w > W:
            y += row
            x = row = 0
        at[n] = (x, y, w, h, 1, 1)
        put.append((fs[0], x, y))
        x += w + 1
        row = max(row, h + 1)
    im = Image.new("RGBA", (W, y + row), (255, 255, 255, 0))
    for f, a, b in put:
        im.paste(f, (a, b))
    return im, at


def main(out=ROOT + "/dist", only=None):
    for v, n in (("classic", ""), ("dark13", "-dark13")):
        if only and v != only:
            continue
        c = Ctx(v)
        mcp.build(c)
        d = f"{out}/panels{n}"
        os.makedirs(d, exist_ok=True)
        t = [
            "-- Colours and pictures of the panels. Written by panels/build.py, do not edit.",
            f'return {{variant="{v}",',
            "colour={"
            + ",".join(f"{a}={{{b[0]},{b[1]},{b[2]}}}" for a, b in colours(c).items())
            + "},",
            "art={",
        ]
        for k in SCALES:
            im, at = sheet(c, k)
            open(f"{d}/sheet-{round(k * 100)}.png", "wb").write(kit.png(im))
            t.append(
                f"[{round(k * 100)}]={{"
                + ",".join(f"{a}={{{','.join(map(str, b))}}}" for a, b in sorted(at.items()))
                + "},"
            )
        t.append("}}")
        open(d + "/look.lua", "w").write("\n".join(t) + "\n")
        print(f"{d}: sheets of {im.size[0]}x{im.size[1]} at 200%, {len(at)} pictures")


if __name__ == "__main__":
    main(*sys.argv[1:3])
