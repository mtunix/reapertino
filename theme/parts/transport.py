"""The control bar and the menu bar of the Tracks area (REAPER's transport), docked at the top of the main window.

Control bar, groups from the left: views, editors, transport, LCD, modes, count-in + metronome, project windows. On narrow windows the outer groups disappear.
Below it the row that Logic has above the tracks: menus and view buttons at the left, tools in the middle, snap, drag and zoom at the right. It is part of the
transport because only here a row can follow the width of the window and show values ("1/16 Note"); a toolbar of REAPER can do neither.
REAPER cannot tell a theme whether an action is on. `menus/reapertino_control_bar_state.lua` therefore writes the states into the theme parameters
of STATES and VALUES; without it these buttons work but always look switched off. Play, pause, record and cycle need no script (without it, play stays lit while paused)."""

import math, os
from PIL import ImageFont
from kit import FONTS, mix, lighten, darken
from parts import icons

H, ROW = 50, 35  # height of the control bar and of the row below it
LCD_Y, LCD_H = 4, 42
TEMPO, SIG, CHEV = 56, 56, 15  # widths inside the LCD
# width of the position for each value of SHORT; more for bars from 1000 on and beats from 10 on
STATUS = (236, 104, 152, 144, 128, 128, 144)
# REAPER sizes the position text by the width of its element, not by the font. A negative margin
# pretends a larger one, and what sticks out is cut off: so the
# hundredths behind the beat disappear. All characters of Noto Mono have one width (in Inter the 1
# is narrow), so every bar number can end at the same place, with
# dim zeros in front of it, as in Logic. It has a single weight too: REAPER asks for bold here, and
# most other fonts get much too heavy then.
# theme parameter: 1 = paused. REAPER keeps its play button lit then, Logic does not
PAUSED = "lgPaused"
# 1 = the position is bars.beats.hundredths: big digits, small LCD, no hundredths; 2 = the same with
# hundredths; 3 = time, 4 = seconds, 5 = samples,
SHORT = "lgShortPosition"
# 6 = SMPTE, 0 = something else, or the helper script does not run
UNITS = ["POSITION", 0, 0, "TIME", "SECONDS", "SAMPLES", "SMPTE"]
# how many characters the bar number has, 1 = one of them is a minus, 1 = the beat has two digits
DIGITS, MINUS, BEAT2 = "lgBarDigits", "lgBarMinus", "lgBeatDigits"
# key of the project: 0 = C major ... 11 = B major, 12 = C minor ... 23 = B minor
KEY = "lgKey"
KEYS = [
    n + q
    for q in ("maj", "min")
    for n in (
        "C",
        "Db" if q == "maj" else "C#",
        "D",
        "Eb",
        "E",
        "F",
        "F#",
        "G",
        "Ab" if q == "maj" else "G#",
        "A",
        "Bb",
        "B",
    )
]
# 1 = on Windows, where install.py puts Lucida Console in place of Noto Mono: it has less room above
# its digits, and REAPER makes them larger
TALL = "lgTallDigits"
BASE, GRID, DRAG = "lgTimebase", "lgGrid", "lgDrag"
BASES = ["BEATS", "TIME"]  # what happens to regions when the tempo changes. Logic has KEEP here
GRIDS = [
    "Grid",
    "Bar",
    "1/1 Note",
    "1/2 Note",
    "1/4 Note",
    "1/8 Note",
    "1/16 Note",
    "1/32 Note",
    "1/64 Note",
    "1/128 Note",
    "1/2 Triplet",
    "1/4 Triplet",
    "1/8 Triplet",
    "1/16 Triplet",
    "1/32 Triplet",
    "Frames",
    "Own Value",
]
DRAGS = ["Overlap", "No Overlap", "X-Fade", "Shuffle", "Shuffle All"]
# button: icon, action, accessibility text, theme parameter that shows its state
VIEWS = [
    (
        "library",
        "_RSREAPERTINO_LIBRARY",
        "Library: sounds, plug-ins, channel strip settings",
        "lgLibrary",
    ),
    (
        "inspector",
        "_RSREAPERTINO_INSPECTOR",
        "Inspector: region, track and channel strips",
        "lgInspector",
    ),
    ("help", 40605, "Action list, key commands", "lgActions"),
    ("toolbar", 41297, "Show or hide the toolbar", "lgToolbar"),
]
# REAPER's own buttons show the state, but some work differently from Logic's (and from our keys):
# play ignores the cycle, stop jumps back, record wants an armed
# track, rewind goes to the start. So a see-through button with our command lies on top of them
OVER = {
    "rew": ("_RSREAPERTINO_REWIND", "Rewind by a bar"),
    "fwd": ("_RSREAPERTINO_FORWARD", "Forward by a bar"),
    "stop": ("_RSREAPERTINO_STOP", "Stop, again: go to the start"),
    "play": ("_RSREAPERTINO_PLAY_ONLY", "Play"),
    "rec": ("_RSREAPERTINO_RECORD", "Record"),
}
PENCIL = ("pencil", 40153, "Open the MIDI editor", "lgEditor")
EDITORS = [
    (
        "smart",
        "_RSREAPERTINO_SMART",
        "Smart Controls: the most important knobs of the track",
        "lgSmart",
    ),
    ("mixer", 40078, "Mixer", "lgMixer"),
]
MODE = [
    (
        "replace",
        "_RSREAPERTINO_REPLACE",
        "Replace: new recordings cut away what lies under them",
        "lgReplace",
    ),
    ("tuner", "_RSREAPERTINO_TUNER", "Tuner for the selected audio track", "lgTuner"),
    ("solo", 40340, "Clear all solos", "lgSolo"),
]
CLICK = [
    ("count", "_SWS_AWCOUNTRECTOG", "Count-in before recording", "lgCountIn"),
    ("metro", 40364, "Metronome", "lgMetronome"),
]
RIGHT = [
    (
        "list",
        "_RSREAPERTINO_LISTS",
        "List editors: events, markers, tempo, time signatures",
        "lgLists",
    ),
    ("notes", "_S&M_SHOWNOTESHELP", "Note pad: notes of the project", "lgNotes"),
    ("loop", "_RSREAPERTINO_LOOPS", "Loops", "lgLoops"),
    ("files", "_RSREAPERTINO_PROJECT_BAY", "Project bay", "lgBay"),
]
# the row above the tracks: icon, action, text, parameter, size of the icon
T_VIEW = [
    ("grid", 40145, "Show the grid", "lgGridLines", 14),
    ("rows", 40651, "Show names on regions", "lgNames", 15),
]
T_AUTO = [
    (
        "automation",
        "_RSREAPERTINO_AUTOMATION_VIEW",
        "Show automation of all tracks",
        "lgAutomation",
        16,
    ),
    ("crossfade", 40041, "Crossfade regions that overlap", "lgCrossfade", 14),
]
T_CATCH = [("catch", 40036, "Catch playhead: the view follows during playback", "lgCatch", 14)]
T_TOOLS = [
    ("pointer", "_RSREAPERTINO_TOOL_POINTER", "Pointer tool", "lgPointer", 13),
    ("marquee", 42616, "Marquee tool: drag in the arrange view selects", "lgMarquee", 12),
    ("razor", 42618, "Razor tool: drag in the arrange view marks a range", "lgRazor", 14),
]
T_SNAP = [("power", 1157, "Snap on or off", "lgSnap", 14)]
T_WAVE = [
    ("wave", "_RSREAPERTINO_WAVEFORM_ZOOM", "Waveform zoom: show quiet audio larger", "lgWave", 15)
]
T_FIT = [
    ("fitv", 40110, "Tracks as low as possible, again: back", None, 13),
    ("fith", 40295, "Show the whole project", None, 13),
]
# arrows, zoom out, zoom in
T_ZOOM = [("zoomv", 40112, 40111, "tracks"), ("zoomh", 1011, 1012, "time")]
MENUS = [
    ("Edit", "_RSREAPERTINO_MENU_EDIT", 53),
    ("Functions", "_RSREAPERTINO_MENU_FUNCTIONS", 85),
    ("View", "_RSREAPERTINO_MENU_VIEW", 58),
]
STATES = [
    b[3]
    for g in (
        VIEWS,
        [PENCIL],
        EDITORS,
        MODE,
        CLICK,
        RIGHT,
        T_VIEW,
        T_AUTO,
        T_CATCH,
        T_TOOLS,
        T_SNAP,
        T_WAVE,
    )
    for b in g
    if b[3]
] + [PAUSED, MINUS, BEAT2]
# parameter: largest value
VALUES = {
    SHORT: len(UNITS) - 1,
    DIGITS: 6,
    KEY: 23,
    BASE: 1,
    GRID: len(GRIDS) - 1,
    DRAG: len(DRAGS) - 1,
}


def build(c):
    p = c.p
    dark = c.variant == "dark13"
    bar, grp, ink = p["bar"], p["bar_group"], p["bar_icon"]
    W = (255, 255, 255)
    # one button, height of a group, its corners
    CW, GH, R = (35, 32, 16) if dark else (29, 26, 6)
    GY = LCD_Y + (LCD_H - GH) // 2
    # plate of a button that is on: a pill inside the group in Logic 13
    PW, PH, PR = (28, 25, 12.5) if dark else (CW, GH - 2, 5)
    # Logic 13 moved the pencil to the front
    editors = [PENCIL] + EDITORS if dark else EDITORS + [PENCIL]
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
        LCD_H,
        lambda d, u: d.rect(0, 0, 28, LCD_H, p["lcd"], 10 if dark else 5),
        (13, 13, 13, 13),
    )
    purple = ink if dark else p["bar_metro"]
    sel = (119, 119, 119) if dark else mix(grp, (0, 0, 0), 0.42)
    for g in (VIEWS, editors, MODE, RIGHT):
        for n, *_ in g:
            button("cb_" + n, n)
            button(
                f"cb_{n}_on",
                n,
                W if n != "solo" else (30, 30, 10),
                (sel if n not in ("replace",) else (184, 118, 24)) if n != "solo" else p["solo"],
            )
    for n in ("count", "metro"):
        button("cb_" + n, n, purple)
        button(f"cb_{n}_on", n, W, p["bar_metro"])
    button("cb_capture", "capture" if dark else "takes", (255, 77, 68) if dark else recink)
    button("cb_play", "play")
    c.states(
        "cb_chevron.png",
        CHEV,
        LCD_H,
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
                    font=ImageFont.truetype(NOTO, FS * d.f),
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

    for g in (T_VIEW, T_AUTO, T_CATCH, T_TOOLS, T_SNAP, T_WAVE, T_FIT):
        for n, _, _, s, z in g:
            w = TW(g)
            tool("cb_t_" + n, n, w, z)
            # Logic does not light its tools
            if s:
                tool(f"cb_t_{n}_on", n, w, z, blue if g is not T_TOOLS else lighten(face, 0.17))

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

    for n, _, w in MENUS:
        drop("cb_m_" + n.lower(), w, "menu")
    drop("cb_m_snap", 114, "value")
    drop("cb_m_drag", 92, "value")
    for n, *_ in T_ZOOM:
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
    c.head(
        "trans_showborders 0\n"
        + "\n".join(
            f"define_parameter {s} '{s}' 0 0 {n}"
            for s, n in [(s, 1) for s in STATES] + list(VALUES.items()) + [(TALL, 1)]
        )
    )

    # ---- layout
    def col(a, b=None):
        return f"[{a[0]} {a[1]} {a[2]} 255 " + (f"{b[0]} {b[1]} {b[2]} 255]" if b else "0 0 0 0]")

    def walter(k):
        F = {1: 0, 1.5: 5, 2: 10}[k.f]
        HH = H + ROW
        o = [
            "clear trans.*",
            f"set trans.size [{k(1000)} {k(HH)}]",
            f"set trans.size.dockedheight [{k(HH)}]",
            f"set trans.size.minmax [{k(560)} {k(HH)} {k(6000)} {k(HH)}]",
        ]
        front = []

        def add(n, s):
            o.append(f"set {n} {s}")

        def custom(n, label="", cmd=0, desc="", img=""):
            o.append(f"custom trans.custom.{n} '{label}' {cmd} '{desc}' '{img}'")
            front.append("trans.custom." + n)
            return "trans.custom." + n

        flat = lambda e, q: add(e + ".color", f"[0 0 0 0 {q[0]} {q[1]} {q[2]} 255]")
        flat(custom("bg"), bar)
        add("trans.custom.bg", f"[0 0 w {k(H)}]")
        flat(custom("line"), p["bar_line"])
        add("trans.custom.line", f"[0 {k(H - 1)} w {k(1)}]")
        flat(custom("row"), p["tb"])
        add("trans.custom.row", f"[0 {k(H)} w {k(ROW)}]")
        flat(custom("line2"), (28, 28, 28) if dark else (58, 58, 58))
        add("trans.custom.line2", f"[0 {k(HH - 1)} w {k(1)}]")
        gw = lambda g: len(g) * CW

        def switch(e, n, b, img, s):
            """the same element once more, in its colour for "on" """
            e2 = custom(n + "_on", "", b[1], b[2] + " (on)", img + "_on")
            add(e2, f"?{s}{{0}} {e} [0]")
            add(e, f"?{s}{{0}} [0] {e}")

        def group(tag, g, at, show):
            """at(dx,width): WALTER position expression; show: condition prefix, '' = always"""
            w = gw(g)
            add(
                custom("g_" + tag, "", 0, "", "cb_group"),
                f"{show} {at(0, w)} [0]" if show else at(0, w),
            )
            for i, b in enumerate(g):
                pos = at(i * CW, CW)
                e = custom(b[0], "", b[1], b[2], "cb_" + b[0])
                add(e, f"{show} {pos} [0]" if show else pos)
                if b[3]:
                    switch(e, b[0], b, "cb_" + b[0], b[3])

        T = lambda n: ("trans." + n, None)
        full = [
            T("rew"),
            T("fwd"),
            T("stop"),
            T("play"),
            T("pause"),
            T("rec"),
            ("capture", 40211, "Keep the MIDI that was just played", None),
            T("repeat"),
        ]
        slim = [T("rew"), T("fwd"), T("stop"), T("play"), T("rec"), T("repeat")]
        # left margin, gaps between groups, gap beside the LCD
        n8, n6 = len(full) * CW, len(slim) * CW
        X0, G1, G2 = (7, 7, 8) if dark else (11, 20, 13)
        LG = 11 if dark else 10
        a = lambda x0: lambda dx, w: f"[{k(x0 + dx)} {k(GY)} {k(w)} {k(GH)}]"
        rel = lambda x0: lambda dx, w: f"+ [lx{{0}}] [{k(x0 + dx)} {k(GY)} {k(w)} {k(GH)}]"
        rgt = lambda x0: lambda dx, w: f"+ [w] [{k(x0 + dx)} {k(GY)} {k(w)} {k(GH)}]"
        rest = TEMPO + SIG + CHEV
        gv, ge = gw(VIEWS), gw(editors)
        # dw: width of a digit
        dw = DIGIT(k)
        BARS = f"{SHORT}{{0}}>=1 {SHORT}{{0}}<=2"
        # more than three digits
        add("ex", f"{BARS} {DIGITS}{{0}}>3 [{dw}] [0] [0] [0]")
        add("ex", f"{BARS} {DIGITS}{{0}}>4 [{2 * dw}] [ex{{0}}] [ex{{0}}] [ex{{0}}]")
        add("ex", f"{BARS} {DIGITS}{{0}}>5 [{3 * dw}] [ex{{0}}] [ex{{0}}] [ex{{0}}]")
        add("eb", f"{BARS} ?{BEAT2}{{0}} [{dw}] [0] [0] [0]")
        add(
            "sw",
            "".join(f"{SHORT}{{0}}=={i} [{k(x)}] " for i, x in enumerate(STATUS) if i)
            + f"[{k(STATUS[0])}]",
        )
        add("sw", "+ [sw{0}] + [ex{0}] [eb{0}]")
        add("lw", f"+ [sw{{0}}] [{k(rest)}]")
        # window widths at which things fit: all groups, the long transport group, the outer groups
        gc, gm = gw(CLICK), gw(MODE)
        left = X0 + gv + G1 + ge + 14 + n8 + LG
        right = LG + gm + G2 + gc + 14 + gw(RIGHT) + X0
        full_l, slim_l, full_r = (
            X0 + gv + 14 + n8 + LG,
            X0 + gv + 14 + n6 + LG,
            LG + gc + 14 + gw(RIGHT) + X0,
        )
        for n, x in (
            ("n_all", left + right),
            ("n_full", full_l + full_r),
            ("n_outer", slim_l + full_r),
        ):
            add(n, f"+ [lw{{0}}] [{k(x)}]")
        # the display stands in the middle, further right when the groups beside it need that
        add("lm", "- * [w] [0.5] * [lw{0}] [0.5]")
        for n, x in (("ll", left), ("lf", full_l), ("ls", slim_l)):
            add(n, f"lm{{0}}<{k(x)} [{k(x)}] [lm{{0}}]")
        add(
            "lx",
            f"w<n_outer{{0}} [{k(X0 + n6 + LG)}] w<n_full{{0}} [ls{{0}}] w<n_all{{0}} [lf{{0}}] [ll{{0}}]",
        )
        o.append("set fullbar w<n_full{0} [0] [1]")
        ALL, OUTER = "w>=n_all{0}", "w>=n_outer{0}"
        group("views", VIEWS, a(X0), OUTER)
        group("editors", editors, a(X0 + gv + G1), ALL)
        # transport buttons, right aligned to the LCD
        add(
            custom("g_trans", "", 0, "", "cb_group"),
            f"?fullbar{{0}} {rel(-LG - n8)(0, n8)} {rel(-LG - n6)(0, n6)}",
        )
        for i, b in enumerate(full):
            pos = rel(-LG - n8)(i * CW, CW)
            j = next((q for q, s in enumerate(slim) if s[0] == b[0]), None)
            alt = rel(-LG - n6)(j * CW, CW) if j is not None else "[0]"
            e = b[0]
            if b[1]:
                e = custom(b[0], "", b[1], b[2], "cb_" + b[0])
            else:
                front.append(e)
            add(e, f"?fullbar{{0}} {pos} {alt}")
            if e == "trans.play":
                e2 = custom("play", "", 1007, "Play", "cb_play")
                add(e2, f"?{PAUSED}{{0}} {e} [0]")
                add(e, f"?{PAUSED}{{0}} [0] {e}")
            if b[0].startswith("trans.") and b[0][6:] in OVER:
                q = b[0][6:]
                add(custom("do_" + q, "", *OVER[q], "cb_over"), f"?fullbar{{0}} {pos} {alt}")
        # ---- LCD
        add(custom("lcd", "", 0, "", "cb_lcd"), f"[lx{{0}} {k(LCD_Y)} lw{{0}} {k(LCD_H)}]")

        def at(x, y, w, h, sw=True):
            return f"+ [lx{{0}}{' 0 sw{0}' if not sw else ''}] {'+ [sw{0}] ' if sw else ''}[{k(x)} {k(LCD_Y) + k(y)} {k(w)} {k(h)}]"

        def label(n, t, pos, f, rgb, mid=0.5):
            e = custom(n, t)
            add(e, pos)
            add(e + ".color", col(rgb))
            add(e + ".font", f"[{f + F}]")
            add(e + ".margin", f"[0 0 0 0 {mid}]")
            return e

        def field(n, pos, f):
            add(n, pos)
            add(n + ".color", col(p["lcd_text"]))
            add(n + ".font", f"[{f + F}]")
            add(n + ".margin", "[0 0 0 0 0.5]")
            front.append(n)

        # position. One bar number of three digits begins at DX
        size = lambda w, h, low=0: (
            f"- [0 {-k((h - 28) / 2 + low)} 0 {-k((h - 28) / 2 - low)}] + [0 0 {k(w)}] * [-1] [0 0 stw{{0}}]"
        )
        DX, BW, BH = k(12), 340, 34
        both = lambda x, y="[0]": f"{BARS} {x} {y} {y}"
        add("dn", f"{DIGITS}{{0}}==1 [{dw * 2}] {DIGITS}{{0}}==2 [{dw}] [0]")
        for i in (1, 2):
            add(
                custom(f"zero{i}", "", 0, "", f"cb_zero{i}"),
                both(
                    f"{DIGITS}{{0}}=={3 - i} ?{MINUS}{{0}} [0] + [lx{{0}}] [{DX} {k(LCD_Y + 5)} {i * dw} {k(28)}] [0]"
                ),
            )
        # everything up to the beat is visible, with divisions also what comes after it
        add("stx", f"+ [{DX}] [dn{{0}}]")
        add("stw", f"- + + [{dw * 5 + k(1)}] [ex{{0}}] [eb{{0}}] [dn{{0}}]")
        add("stw", f"{SHORT}{{0}}==2 + [{3 * dw}] [stw{{0}}] [stw{{0}}]")
        add(
            "trans.status",
            both(
                f"+ + [lx{{0}}] [stx{{0}}] [0 {k(LCD_Y + 5)} stw{{0}} {k(28)}]",
                f"+ [lx{{0}} 0 sw{{0}}] [{k(8)} {k(LCD_Y + 4)} {-k(16)} {k(26)}]",
            ),
        )
        add("trans.status.color", col(p["lcd_text"], p["lcd"]))
        add(
            "trans.status.margin",
            both(
                f"?{TALL}{{0}} {size(298, 30, -1.2)} {size(BW, BH)}",
                f"{SHORT}{{0}}>=3 - [0 0 sw{{0}}] [0 0 {k(16) + k(250)}] [0 0 0 0]",
            ),
        )
        front.append("trans.status")
        cy = 30.5
        dim = p["lcd_dim"]
        for i, t in enumerate(UNITS):
            if t:
                label(
                    f"l_unit{i}", t, f"{SHORT}{{0}}=={i} {at(9, cy, -16, 11, False)} [0]", 1, dim, 0
                )
        for t, x, more in (
            ("BAR", DX + dw * 1.5, "* [0.5] [ex{0}]"),
            ("BEAT", DX + dw * 4.5, "+ [ex{0}] * [0.5] [eb{0}]"),
            ("DIV", DX + dw * 7, "+ [ex{0}] [eb{0}]"),
        ):
            label(
                "l_" + t.lower(),
                t,
                f"{f'{SHORT}{{0}}==2' if t == 'DIV' else BARS} + + [lx{{0}}] {more} [{int(x - k(20))} {k(LCD_Y) + k(cy)} {k(40)} {k(11)}] [0]"
                + (" [0]" if t != "DIV" else ""),
                1,
                dim,
            )
        for n, x in (("sep1", 0), ("sep2", TEMPO), ("sep3", TEMPO + SIG)):
            e = custom(n)
            add(e, at(x, 7, 1, 28))
            flat(e, p["lcd_line"])
        field("trans.bpm.edit", at(3, 2.5, TEMPO - 5, 15), 4)
        label("l_tempo", "TEMPO", at(3, cy, TEMPO - 5, 11), 1, dim)
        for i, t in enumerate(BASES):
            label(
                f"base{i}", t, f"{BASE}{{0}}=={i} {at(4, 19, TEMPO - 7, 12)} [0]", 1, p["lcd_text"]
            )
        add(
            custom(
                "lcdtempo",
                "",
                "_RSREAPERTINO_MENU_TEMPO",
                "Tempo: tap, time base of the project",
                "cb_lcdfield",
            ),
            at(4, 17, TEMPO - 7, 24),
        )
        # at 100% REAPER draws the time signature 1 px lower than the tempo
        field("trans.curtimesig", at(TEMPO + 3, 6 - (k.f == 1), SIG - 5, 15), 4)
        for i, t in enumerate(KEYS):
            label(
                f"key{i}",
                t,
                f"{KEY}{{0}}=={i} {at(TEMPO + 4, 22, SIG - 7, 15)} [0]",
                4,
                p["lcd_text"],
            )
        add(
            custom("lcdkey", "", "_RSREAPERTINO_LCD_KEY", "Key of the project", "cb_lcdfield"),
            at(TEMPO + 4, 20, SIG - 7, 18),
        )
        add(
            custom(
                "lcdmenu",
                "",
                "_RSREAPERTINO_MENU_LCD",
                "What the display shows, big clock, project settings",
                "cb_chevron",
            ),
            at(TEMPO + SIG, 0, CHEV, LCD_H),
        )
        # right of the LCD
        rl = lambda x0: (
            lambda dx, w: f"+ [lx{{0}}] + [lw{{0}}] [{k(x0 + dx)} {k(GY)} {k(w)} {k(GH)}]"
        )
        group("mode", MODE, rl(LG), ALL)
        dx = f"w>=n_all{{0}} [{k(gm + G2)}] [0]"
        click = lambda x, w: f"+ {rl(LG)(x, w)} {dx}"
        group("click", CLICK, click, "")
        group("right", RIGHT, rgt(-X0 - gw(RIGHT)), OUTER)
        # ---- the row above the tracks
        TY = H + 3
        lw = 9
        RX = 10
        cond = lambda n: f"w>={k(n)}"
        # end of the left part
        ML = sum(m[2] for m in MENUS)
        LE = lw + ML + 8 + 2 * TW(T_VIEW) + 8 + 2 * TW(T_AUTO) + 8 + TW(T_CATCH)
        # widths from the right: snap, drag, zoom to fit
        ZW = 66
        WZ = 2 * ZW + 8
        WR = [29 + 3 + 26 + 3 + 114, 10 + 30 + 92, 8 + TW(T_WAVE) + 8 + 2 * TW(T_FIT)]
        WT = len(T_TOOLS) * TW(T_TOOLS)
        R0 = RX + WZ + sum(WR)
        ALLR = LE + 10 + WT + 10 + R0
        MID = 2 * (R0 + WT // 2 + 10)
        NOZOOM = ALLR - WZ
        NOTOOLS = NOZOOM - WT - 10
        SNAP = LE + 10 + WR[0] + RX
        L_ = lambda x, w: f"[{k(x)} {k(TY)} {k(w)} {k(TH)}]"
        # where the part before the zoom buttons ends, seen from the right edge
        add(
            "zx",
            f"{cond(ALLR)} [{k(-RX - WZ)}] {cond(NOTOOLS)} [{k(-RX)}] [{k(-RX + WR[1] + WR[2])}]",
        )
        R_ = lambda x, w: f"+ + [w] [zx{{0}}] [{k(x)} {k(TY)} {k(w)} {k(TH)}]"

        def part(tag, g, at, show=""):
            w = TW(g)
            say = lambda pos: f"{show} {pos} [0]" if show else pos
            add(custom("tg_" + tag, "", 0, "", "cb_t_group"), say(at(0, w * len(g))))
            for i, b in enumerate(g):
                e = custom("t_" + b[0], "", b[1], b[2], "cb_t_" + b[0])
                add(e, say(at(i * w, w)))
                if b[3]:
                    switch(e, "t_" + b[0], b, "cb_t_" + b[0], b[3])
            # a thin line between two buttons, not beside one that is lit
            for i in range(1, len(g)):
                e = custom(f"td_{tag}{i}")
                flat(e, DIV)
                add(
                    e,
                    "".join(f"?{q[3]}{{0}} [0] " for q in g[i - 1 : i + 1] if q[3])
                    + say(f"+ {at(i * w, 1)} [0 {k(10)} {k(1) - k(1)} {-k(TH - 9)}]"),
                )

        DIV = (80, 80, 80) if dark else (70, 70, 70)

        def text(n, t, pos, x=10, rgb=(224, 224, 224), f=3):
            e = custom(n, t)
            add(e, pos)
            add(e + ".color", col(rgb))
            add(e + ".font", f"[{f + F}]")
            add(e + ".margin", f"[{k(x)} 0 0 0 0]")
            return e

        x = lw
        add(custom("tg_menu", "", 0, "", "cb_t_group"), L_(x, ML))
        for i, (t, cmd, w) in enumerate(MENUS):
            text("mt_" + t.lower(), t, L_(x, w))
            add(custom("m_" + t.lower(), "", cmd, t + " menu", "cb_m_" + t.lower()), L_(x, w))
            if i:
                e = custom(f"td_menu{i}")
                flat(e, DIV)
                add(e, f"[{k(x)} {k(TY + 10)} {k(1)} {k(9)}]")
            x += w
        for tag, g in (("view", T_VIEW), ("auto", T_AUTO), ("catch", T_CATCH)):
            x += 8
            part(tag, g, lambda dx, w, x=x: L_(x + dx, w))
            x += len(g) * TW(g)
        mid = lambda dx, w: f"+ [tx{{0}}] [{k(dx)} {k(TY)} {k(w)} {k(TH)}]"
        add(
            "tx",
            f"{cond(MID)} - * [w] [0.5] [{k(WT / 2)}] + [{k(LE) - k(WT / 2)}] * [0.5] - + [w] [zx{{0}}] [{k(LE + sum(WR))}]",
        )
        part("tools", T_TOOLS, mid, cond(NOZOOM))
        y = -sum(WR)
        text("l_snap", "Snap:", R_(y, 30), 0, (168, 168, 168))
        part("snap", T_SNAP, lambda dx, w, y=y + 32: R_(y + dx, w))
        y += 32 + 26 + 3
        add(custom("tg_grid", "", 0, "", "cb_t_group"), R_(y, 114))
        for i, t in enumerate(GRIDS):
            text(f"grid{i}", t, f"{GRID}{{0}}=={i} {R_(y, 114)} [0]")
        add(custom("m_snap", "", "_RSREAPERTINO_MENU_SNAP", "Snap value", "cb_m_snap"), R_(y, 114))
        y = -sum(WR) + WR[0] + 10
        more = cond(NOTOOLS)
        text("l_drag", "Drag:", f"{more} {R_(y, 30)} [0]", 0, (168, 168, 168))
        y += 30
        add(custom("tg_drag", "", 0, "", "cb_t_group"), f"{more} {R_(y, 92)} [0]")
        for i, t in enumerate(DRAGS):
            text(f"drag{i}", t, f"{DRAG}{{0}}=={i} {more} {R_(y, 92)} [0] [0]")
        add(
            custom(
                "m_drag",
                "",
                "_RSREAPERTINO_MENU_DRAG",
                "What happens when regions overlap",
                "cb_m_drag",
            ),
            f"{more} {R_(y, 92)} [0]",
        )
        y += 92 + 8
        part("wave", T_WAVE, lambda dx, w, y=y: R_(y + dx, w), more)
        y += TW(T_WAVE) + 8
        part("fit", T_FIT, lambda dx, w, y=y: R_(y + dx, w), more)
        zoom = cond(ALLR)
        Z_ = lambda x, w: f"{zoom} + [w] [{k(-RX - 2 * ZW + x)} {k(TY)} {k(w)} {k(TH)}] [0]"
        add(custom("tg_zoom", "", 0, "", "cb_t_well"), Z_(0, 2 * ZW))
        for i, (n, out, into, what) in enumerate(T_ZOOM):
            add(custom(n, "", 0, "", "cb_" + n), Z_(i * ZW + 3, 16))
            add(
                custom(n + "_out", "", out, f"Zoom out ({what})", "cb_z_minus"), Z_(i * ZW + 19, 22)
            )
            add(custom(n + "_in", "", into, f"Zoom in ({what})", "cb_z_plus"), Z_(i * ZW + 42, 22))
        e = custom("td_zoom")
        flat(e, (47, 47, 47) if dark else (74, 74, 74))
        add(e, f"{zoom} + [w] [{k(-RX - ZW)} {k(TY + 9)} {k(1)} {k(11)}] [0]")
        for e in (
            "trans.pause",
            "trans.automode",
            "trans.rate",
            "trans.rate.fader",
            "trans.bpm.tap",
            "trans.timebase",
            "trans.sel",
        ):
            if e not in front:
                add(e, "[0]")
        o.append("front " + " ".join(front))
        return "\n".join(o)

    c.rt(walter)


# width of the buttons of a group in the row above the tracks
def TW(g):
    return {id(T_CATCH): 30, id(T_WAVE): 29, id(T_SNAP): 26}.get(id(g), 27)


# size of the digits of the position, as REAPER chooses it for an element of 340 x 34
FS = 26.8
NOTO = os.path.join(FONTS, "NotoMono-Regular.ttf")


# width of a digit of the position as REAPER draws it
def DIGIT(k):
    return {1: 16, 1.5: 24, 2: 32}[k.f]
