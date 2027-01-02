#!/usr/bin/env python3
"""The track headers and automation lanes look like Logic's: everything centred by its ink, one column for icons and names, one middle line for buttons, pill and
pan knob, the level inside the pill, nothing cut off at any height, stacks, the empty area below the tracks.
  python3 tests/test_headers.py [classic|dark13] [folder for pictures]"""

from common import *
from PIL import Image

import re

sys.path.insert(0, ROOT + "/theme")
from kit import Ctx
from parts import symbols, tcp

VAR = (sys.argv + ["dark13"])[1]
OUT = sys.argv[2] if len(sys.argv) > 2 else None
C = Ctx(VAR)
L = tcp.look(C)
with open(f"{ROOT}/theme/rtconfig/2-look-{VAR}.txt") as f:
    SIZES = {name: int(size) for name, size in re.findall(r"(?m)^def (\w+)\s+(\d+)$", f.read())}
S = SIZES["NUMBER_COLUMN"]
# seen from the number column: middle of the icon, the same in a project with stacks, left edge of the name, the same with stacks
ICON = [
    SIZES[name] - S
    for name in ("ICON_MIDDLE_FLAT", "ICON_MIDDLE_STACKS", "NAME_LEFT_FLAT", "NAME_LEFT_STACKS")
]
HEAD, SEL, DARK = C.p["header"], C.p["header_sel"], VAR == "dark13"
W = 408  # width of the track list
HEIGHTS = (24, 26, 30, 34, 37, 38, 41, 44, 50, 58, 65, 66, 71, 72, 80, 99, 100, 130, 200)
TREE = [
    ("Drums", 1),
    ("Kick", 0),
    ("Percussion stack", 1),
    ("Shaker", 0),
    ("Tambourine loop with a long name, much longer than the header is wide in REAPER", -2),
    ("Lead Vocals", 0),
    ("Synths", 1),
    ("Pad", 0),
    ("Bass", -1),
    ("Guitar", 0),
]
COL = [
    (200, 60, 60),
    (41, 124, 166),
    (41, 124, 166),
    (27, 163, 82),
    (27, 163, 82),
    (71, 73, 213),
    (160, 40, 160),
    (160, 40, 160),
    (150, 150, 150),
    (41, 124, 166),
]
LUA = """local r=reaper;local function T(i) return r.GetTrack(0,i-1) end
local function make(l) for i=r.CountTracks(0),1,-1 do r.DeleteTrack(T(i)) end for i,x in ipairs(l) do r.InsertTrackAtIndex(i-1,false) local t=T(i) r.GetSetMediaTrackInfo_String(t,"P_NAME",x[1],true)
  r.SetMediaTrackInfo_Value(t,"I_FOLDERDEPTH",x[2]) r.SetMediaTrackInfo_Value(t,"I_HEIGHTOVERRIDE",x[3]) r.SetTrackColor(t,r.ColorToNative(x[4],x[5],x[6])) end r.TrackList_AdjustWindows(false) r.UpdateArrange() end
"""
near = lambda a, b, t=6: max(abs(p - q) for p, q in zip(a, b)) <= t


def main():
    T = Report("headers " + VAR)
    ck = T.check
    with installed(0, variant=VAR) as r:
        r.close_about()
        r.scene(mixer=False)
        run = lambda c: r.lua(LUA + c)
        count = [0]

        def make(rows):
            run(
                "make{"
                + ",".join('{"%s",%d,%d,%d,%d,%d}' % (n, d, h, *c) for n, d, h, c in rows)
                + "}"
            )
            time.sleep(2)

        def grab():
            count[0] += 1
            f = f"{OUT or r.dir}/headers-{VAR}-{count[0]}.png"
            r.shot(f)
            return Image.open(f).convert("RGB")

        make([(n, d, 48, c) for (n, d), c in zip(TREE, COL)])
        run(
            'r.SetOnlyTrackSelected(T(6)) for i=1,10 do r.TrackFX_AddByName(T(i),"ReaEQ",false,-1) end'
        )
        time.sleep(0.6)
        im = grab()
        px = im.load()
        x0, y0 = next(
            (x, y)
            for y in range(80, 400)
            for x in range(600)
            if px[x, y] == COL[0] and px[x + 4, y + 20] == COL[0]
        )
        y0 -= int(float(run('return r.GetMediaTrackInfo_Value(T(1),"I_TCPY")')))

        def rows():
            v = [
                int(float(x))
                for x in run(
                    'local o={} for i=1,r.CountTracks(0) do o[#o+1]=r.GetMediaTrackInfo_Value(T(i),"I_TCPY") o[#o+1]=r.GetMediaTrackInfo_Value(T(i),"I_TCPH") end return table.concat(o," ")'
                ).split()
            ]
            return [(y0 + a, b) for a, b in zip(v[::2], v[1::2])]

        def ink(box, bg, t=40):
            """(x0, y0, x1, y1) of what is not background, from the corner of the header"""
            a = [
                (x, y)
                for x in range(box[0], box[2])
                for y in range(box[1], box[3])
                if not near(px[x, y], bg, t)
            ]
            return a and (
                min(x for x, _ in a),
                min(y for _, y in a),
                max(x for x, _ in a) + 1,
                max(y for _, y in a) + 1,
            )

        mid = lambda b, i: (b[i] + b[i + 2]) / 2

        def common(n, y, h, bg, m, name=True):
            """what is the same in all tracks that have two rows: m = levels of stacks in the project"""
            by = y + (h - 44) // 2 + 22
            xb = x0 + S + (ICON[2] if not m else ICON[3] + 11 * m)
            ok = 1
            q = ink(
                (x0 + (6 if DARK else 1), y + 2, x0 + S - 1, y + h - 2),
                bg[1] if DARK else px[x0 + 1, y + 3],
                # the smaller letters of REAPER before 7.70 are fainter, on grey most of all
                90 if VERSION >= 7070 else 70,
            )
            ck(
                n + ": the number stands in the middle",
                q
                and abs(mid(q, 1) - y - h / 2) <= 1
                and abs(mid(q, 0) - x0 - (S + (5 if DARK else 0)) / 2) <= 1.1,
                (q, y, h),
            )
            for i, l in enumerate("MS RI"):
                if l == " ":
                    continue
                bx = xb + (0, 18, 0, 42, 60)[i]
                f = px[bx + 3, by + 3]
                q = ink((bx + 4, by + 1, bx + 15, by + 16), f, 60)
                ck(
                    f"{n}: {l} in the middle of its button",
                    q and abs(mid(q, 0) - bx - 9) <= 1 and abs(mid(q, 1) - by - 8.5) <= 1,
                    (q, bx, by),
                )
                ck(
                    f"{n}: {l}: 17 px high",
                    near(px[bx + 9, by], f, 14)
                    and near(px[bx + 9, by + 16], f, 14)
                    and not near(px[bx + 9, by - 1], f, 5)
                    and not near(px[bx + 9, by + 17], f, 5),
                    [px[bx + 9, by + j] for j in (-1, 0, 16, 17)],
                )
            pr = x0 + W - 37
            pl = pr - 111
            well = L["well"]
            row = [near(px[x, by + 4], well, 2) for x in range(pl - 3, pr + 3)]
            ck(
                n + ": the pill is 111 wide and ends 6 px beside the knob",
                row[8] and not row[0] and not row[-1] and row[-10],
                row,
            )
            ck(
                n + ": the pill is as high as the buttons",
                near(px[pl + 20, by], well, 2)
                and near(px[pl + 20, by + 16], well, 2)
                and not near(px[pl + 20, by - 1], well, 2)
                and not near(px[pl + 20, by + 17], well, 2),
            )
            q = ink((pl + 30, by, pr - 9, by + 17), well, 30)
            ck(
                n + ": the thumb is on the middle line and whole, also where the rail is",
                q and abs(q[1] - by - 1) <= 1 and abs(q[3] - by - 16) <= 1,
                (q, by),
            )
            q = ink((pr + 2, by - 3, x0 + W - 2, min(by + 20, y + h - 1)), bg[0], 12)
            ck(
                n + ": the pan knob is on the middle line, 9 px from the edge",
                q and abs(mid(q, 0) - (x0 + W - 20)) <= 1 and abs(q[1] - by + 3) <= 1,
                (q, by),
            )
            if name:
                q = ink((xb - 2, y + 1, xb + 150, by - 1), bg[0], 90)
                ck(
                    n + ": the name begins at the left edge of M",
                    q and abs(q[0] - xb) <= 2,
                    (q, xb),
                )
                ck(n + ": the name is not cut off", q and q[1] >= y + 2 and q[3] <= by - 1, q)
            return by, xb

        # stacks
        R = rows()
        names = [n for n, _ in TREE]
        depth = [0, 1, 1, 2, 2, 0, 0, 1, 1, 0]
        stack = {0, 2, 6}
        ic = []
        for i, (y, h) in enumerate(R):
            bg = (
                SEL if i == 5 else tuple(C.p["header_stack"]) if DARK and i in stack else HEAD,
                SEL if i == 5 else HEAD,
            )
            by, xb = common(names[i][:16], y, h, bg, 2)
            ck(
                f"{names[i][:16]}: the background",
                px[x0 + W - 3, y + 4] == tuple(bg[0]),
                px[x0 + W - 3, y + 4],
            )
            f = bg[0] if i not in stack else L["frame"][0]
            cx = x0 + S + ICON[1] + 22
            q = ink((cx - 14, y + 8, cx + 14, y + h - 8), f, 50)
            ic.append(mid(q, 0) if q else 0)
            ck(
                f"{names[i][:16]}: the icon is beside the middle of the track",
                q and abs(mid(q, 1) - y - h / 2) <= 2.5,
                (q, y, h),
            )
            if i in stack:
                fx = x0 + S + (7 if DARK else 8) + 11 * depth[i]
                q = ink((fx + 2, y + 8, fx + 17, y + h - 8), f, 60)
                ck(
                    f"{names[i][:16]}: the arrow is in the middle of its place",
                    q and abs(mid(q, 0) - fx - 9) <= 1 and abs(mid(q, 1) - y - h / 2) <= 1.5,
                    (q, fx),
                )
                ck(
                    f"{names[i][:16]}: the frame has the same space above and below",
                    px[fx + 15, y + 3] != px[fx + 15, y + 6]
                    or px[fx + 15, y + 2] != px[fx + 15, y + 5],
                    [px[fx + 15, y + j] for j in range(8)],
                )
            if DARK and depth[i] and i not in stack:
                e = x0 + S + 1 + 11 * depth[i]
                ck(
                    f"{names[i][:16]}: the band of the stack beside it",
                    px[e - 2, y + 20] == tuple(L["band"]) and px[e + 1, y + 20] == tuple(HEAD),
                    (px[e - 2, y + 20], px[e + 1, y + 20]),
                )
                ck(
                    f"{names[i][:16]}: "
                    + ("round corner, it is the first" if i - 1 in stack else "no corner"),
                    (px[e, y] != tuple(HEAD)) == (i - 1 in stack),
                    px[e, y],
                )
        # a stack, a track and a selected one can be told apart, also when the selected one is a
        # stack or stands in one and is ready to record
        clear = lambda a, b: abs(a[0] - b[0])
        run(
            'r.SetOnlyTrackSelected(T(3)) r.SetTrackSelected(T(2),true) r.SetMediaTrackInfo_Value(T(2),"I_RECARM",1)'
        )
        time.sleep(0.6)
        im2 = grab()
        qx = im2.load()
        g = [qx[x0 + W - 3, R[i][0] + 4] for i in range(len(R))]
        ck("a selected stack has the colour of the selection", g[2] == tuple(SEL), g[2])
        ck("... a selected track in a stack too, ready to record", g[1] == tuple(SEL), g[1])
        ck(
            "selected and not selected: clearly different, stacks and tracks",
            min(clear(g[a], g[b]) for a in (1, 2) for b in range(len(R)) if b not in (1, 2)) >= 25,
            g,
        )
        if DARK:
            ck("a stack looks different from its tracks", clear(g[0], g[3]) >= 8, (g[0], g[3]))
            e = x0 + S + 1 + 11
            ck(
                "the band of the stack beside a selected track keeps its colour",
                qx[e - 2, R[1][0] + 20] == tuple(L["band"])
                and qx[e + 1, R[1][0] + 20] == tuple(SEL),
                (qx[e - 2, R[1][0] + 20], qx[e + 1, R[1][0] + 20]),
            )
            ck("... with its round corner", qx[e, R[1][0]] != tuple(SEL), qx[e, R[1][0]])
        run('r.SetMediaTrackInfo_Value(T(2),"I_RECARM",0) r.SetOnlyTrackSelected(T(6))')
        ck("all icons stand in one column", max(ic) - min(ic) <= 2.5, ic)
        q = [px[x0 + W - 3 - j, R[4][0] + 10] for j in range(6)]
        ck("a long name fades out before the edge", all(near(c, HEAD, 30) for c in q), q)
        # below the tracks: nothing
        y = R[-1][0] + R[-1][1] + 3
        q = {px[x, z] for x in range(x0 + 2, x0 + W - 4) for z in range(y, min(y + 60, y0 + 700))}
        ck("nothing stands below the tracks", len(q) == 1, len(q))
        # a line for the level, inside the pill, also with a compressor
        run(
            'for i=1,3 do r.SetMediaTrackInfo_Value(T(i),"I_FOLDERDEPTH",0) end r.TrackFX_AddByName(T(2),"ReaComp",false,-1) for i=1,2 do r.TrackFX_AddByName(T(i),"JS: Tone Generator",false,-1) end r.OnPlayButton()'
        )
        time.sleep(2)
        im = grab()
        px = im.load()
        run("r.OnStopButton()")
        lev = []
        for i, (y, h) in enumerate(rows()[:2]):
            by = y + (h - 44) // 2 + 22
            pl = x0 + W - 37 - 111
            g = [
                (x, z)
                for x in range(pl - 2, pl + 113)
                for z in range(y + 1, y + h - 1)
                if px[x, z][1] > 170 and px[x, z][0] < 140 and px[x, z][2] < 150
            ]
            lev.append(len(g))
            ck(
                f"level of a track {'with' if i else 'without'} a compressor",
                len(g) > 8
                and {z - by for _, z in g} == set(range(6, 11))
                and min(x for x, _ in g) >= pl + 7,
                (len(g), {z - by for _, z in g}),
            )
        # every height
        for part in (HEIGHTS[:12], HEIGHTS[12:16], HEIGHTS[16:]):
            make([(f"Kick {h}", 0, h, COL[1]) for h in part])
            im = grab()
            px = im.load()
            for h, (y, g) in zip(part, rows()):
                if g != h:
                    ck(f"{h} px: REAPER gives this height", False, g)
                    continue
                if 38 <= h < 66:
                    common(f"{h} px", y, h, (HEAD, HEAD), 0)
                q = ink((x0 + S + 2, y, x0 + S + ICON[2] - 3, y + h - 1), HEAD, 50)
                ck(
                    f"{h} px: the icon is whole",
                    q and q[1] >= y and q[3] <= y + h - 1 and q[3] - q[1] >= 19,
                    (q, y),
                )
                q = ink((x0 + S + ICON[2], y, x0 + W - 150, y + h - 1), HEAD, 60)
                ck(
                    f"{h} px: nothing touches the edges",
                    q and q[1] >= y + 2 and q[3] <= y + h - 3,
                    (q, y, h),
                )
                if h < 38:
                    xb = x0 + S + ICON[2]
                    q = [
                        ink((xb + a, y + h // 2 - 7, xb + b, y + h // 2 + 6), f, 110)
                        for a, b, f in ((86, 94, HEAD), (4, 15, px[xb + 3, y + h // 2]))
                    ]
                    ck(
                        f"{h} px: name and buttons on one line",
                        all(q) and abs(mid(q[0], 1) - mid(q[1], 1)) <= 1.1,
                        q,
                    )
        # automation lanes
        make([("Kick", 0, 48, COL[1])])
        run("""r.SetOnlyTrackSelected(T(1)) r.Main_OnCommand(40406,0) r.Main_OnCommand(40407,0) for _,n in ipairs{"Volume","Pan"} do local e=r.GetTrackEnvelopeByName(T(1),n)
          local ok,c=r.GetEnvelopeStateChunk(e,"",false) c=c:gsub("ACT %d","ACT 1"):gsub("VIS %d %d","VIS 1 1") r.SetEnvelopeStateChunk(e,c,false) end r.TrackList_AdjustWindows(false)""")
        time.sleep(1)
        im = grab()
        px = im.load()
        for i, (n, col) in enumerate((("Volume", (247, 227, 48)), ("Pan", (40, 232, 76)))):
            v = run(
                f'local e=r.GetTrackEnvelopeByName(T(1),"{n}") return r.GetEnvelopeInfo_Value(e,"I_TCPY").." "..r.GetEnvelopeInfo_Value(e,"I_TCPH")'
            ).split()
            y = y0 + rows()[0][0] - y0 + int(float(v[0]))
            h = int(float(v[1]))
            xb = x0 + S + ICON[2]
            top = next((z for z in range(y, y + h) if near(px[xb + 30, z], L["well"], 2)), 0)
            ck(
                f"{n}: the name field is in the middle of the lane, 17 px high",
                near(px[xb + 30, top + 16], L["well"], 2)
                and not near(px[xb + 30, top + 17], L["well"], 2)
                and abs(top + 8.5 - y - h / 2) <= 1,
                (top, y, h),
            )
            q = ink((x0 + S + 2, y + 1, xb - 6, y + h - 2), HEAD, 60)
            ck(
                f"{n}: the cross stands in the column of the icons",
                q and abs(mid(q, 0) - x0 - S - ICON[0]) <= 1 and abs(mid(q, 1) - top - 8.5) <= 1,
                q,
            )
            q = ink((xb + 20, top + 2, xb + 80, top + 15), L["well"], 90)
            ck(
                f"{n}: the name is in the middle of its field",
                q and abs(q[1] - top - 4.5) <= 1.6,
                (q, top),
            )
            if DARK:
                ck(
                    f"{n}: its colour",
                    any(
                        near(px[x, z], col, 30)
                        for x in range(q[0], q[2])
                        for z in range(q[1], q[3])
                    ),
                    q,
                )
        # the same icon in the mixer, in the middle of the strip
        r.lua(
            "reaper.SetOnlyTrackSelected(reaper.GetMasterTrack(0)) reaper.Main_OnCommand(40078,0)"
        )
        time.sleep(0.8)
        r.lua("reaper.Main_OnCommand(40083,0)")
        time.sleep(0.6)
        r.lua(
            'reaper.BR_Win32_SetWindowPos(reaper.BR_Win32_GetMixerHwnd(),"HWND_TOP",0,0,700,560,0)'
        )
        time.sleep(0.8)
        im = grab()
        px = im.load()
        w = 77 if DARK else 72
        k = min(
            255 / COL[1][2],
            symbols.MIN / (0.299 * COL[1][0] + 0.587 * COL[1][1] + 0.114 * COL[1][2]),
        )
        c = tuple(round(k * v) for v in COL[1])
        q = [(x, y) for x in range(w - 1) for y in range(200, 400) if near(px[x, y], c, 12)]
        ck("mixer: the icon of the track, in its bright colour", len(q) > 60, len(q))
        if q:
            ck(
                "mixer: in the middle of the strip",
                abs((min(x for x, _ in q) + max(x for x, _ in q) + 1) / 2 - (w - 1) / 2) <= 1
                and max(y for _, y in q) - min(y for _, y in q) < 22,
                (min(q), max(q)),
            )
    return T.end()


if __name__ == "__main__":
    sys.exit(main())
