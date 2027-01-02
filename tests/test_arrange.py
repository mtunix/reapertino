#!/usr/bin/env python3
"""The Tracks area looks like Logic's: regions in exactly the track colour with a small dark gap, no notes behind a name, a light title band on selected regions, muted regions dark in their colour, grid lines also over the regions, a ruler of Logic's height with a cycle strip that is yellow only while the cycle is on.
python3 tests/test_arrange.py [classic|dark13] [file for a picture]"""

from common import *
from PIL import Image

VAR = (sys.argv + ["dark13"])[1]
COL = [(30, 110, 200), (28, 161, 166), (29, 158, 103), (200, 70, 170)]
SCENE = """local r=reaper r.PreventUIRefresh(1) for i=r.CountTracks(0)-1,0,-1 do r.DeleteTrack(r.GetTrack(0,i)) end r.SetCurrentBPM(0,120,false)
for i,c in ipairs{%s} do r.InsertTrackAtIndex(i-1,true) r.SetMediaTrackInfo_Value(r.GetTrack(0,i-1),"I_CUSTOMCOLOR",r.ColorToNative(c[1],c[2],c[3])|0x1000000) r.SetMediaTrackInfo_Value(r.GetTrack(0,i-1),"I_HEIGHTOVERRIDE",44) end
local function midi(t,a,z,name,sel,mute) local it=r.CreateNewMIDIItemInProj(r.GetTrack(0,t),a,z) local k=r.GetActiveTake(it)
  for n=0,(z-a)*4-1 do for p=36,84,2 do r.MIDI_InsertNote(k,false,false,n*480,n*480+470,0,p,90,true) end end r.MIDI_Sort(k)
  r.GetSetMediaItemTakeInfo_String(k,"P_NAME",name,true) r.SetMediaItemSelected(it,sel or false) if mute then r.SetMediaItemInfo_Value(it,"B_MUTE",1) end return it end
midi(0,0,4,"MMMMMMMM") midi(0,4,8,"Next") midi(1,0,4,"MMMMMMMM",true) midi(2,0,4,"MMMMMMMM",false,true)
local it=r.CreateNewMIDIItemInProj(r.GetTrack(0,3),0,8) r.GetSetMediaItemTakeInfo_String(r.GetActiveTake(it),"P_NAME","",true) r.SetMediaItemSelected(it,false)
r.GetSet_LoopTimeRange(true,true,4,8,false) r.SetOnlyTrackSelected(r.GetTrack(0,1)) r.SetEditCurPos(30,false,false) r.PreventUIRefresh(-1)
r.GetSet_ArrangeView2(0,true,0,0,0,20) r.TrackList_AdjustWindows(false) r.UpdateArrange() return 1""" % ",".join(
    "{%d,%d,%d}" % c for c in COL
)


def near(a, b, t=3):
    return max(abs(p - q) for p, q in zip(a, b)) <= t


def main():
    var = VAR
    T = Report("arrange " + var)
    dark = var == "dark13"
    with installed(0, variant=var) as r:
        r.close_about()
        r.lua(SCENE, timeout=30)
        r.lua("reaper.GetSetRepeat(1) return 1")
        time.sleep(1.5)
        _, LEFT, TOP = edges(r)
        LEFT += 1
        z = float(r.lua("return reaper.GetHZoomLevel()"))
        v = float(r.lua("local a=reaper.GetSet_ArrangeView2(0,false,0,0,0,0) return a"))
        X = lambda t: LEFT - 1 + round((t - v) * z)
        y = [
            TOP
            + int(
                float(
                    r.lua(f'return reaper.GetMediaTrackInfo_Value(reaper.GetTrack(0,{i}),"I_TCPY")')
                )
            )
            for i in range(4)
        ]

        def shot(n):
            f = f"{r.dir}/{n}.png"
            r.shot(f)
            return Image.open(f).convert("RGB")

        a = shot("on")
        r.lua("reaper.GetSetRepeat(0) return 1")
        time.sleep(1.2)
        b = shot("off")
        if len(sys.argv) > 2:
            a.save(sys.argv[2])
        G = lambda x, yy, im=a: im.getpixel((int(x), int(yy)))
        # regions
        mid = (X(0) + X(1)) // 2 + 3
        T.check(
            "a region has the colour of its track",
            near(G(X(3) + 9, y[3] + 20), COL[3]),
            (G(X(3) + 9, y[3] + 20), COL[3]),
        )
        T.check(
            "dark gap below a region of 2 pixels",
            all(max(G(X(3) + 9, y[3] + d)) < 60 for d in (42, 43))
            and near(G(X(3) + 9, y[3] + 41), COL[3]),
            [G(X(3) + 9, y[3] + d) for d in (40, 41, 42, 43)],
        )
        what = "one dark line between two regions"
        if VERSION < 7055:
            T.skip(what, "before 7.55: no dark line between two regions that touch")
        else:
            T.check(
                what,
                sum(max(G(x, y[0] + 3)) < 70 for x in range(X(4) - 3, X(4) + 4)) == 1,
                [G(x, y[0] + 3) for x in range(X(4) - 3, X(4) + 4)],
            )

        def ink(row, h0, h1, ok):
            return [
                (x, yy)
                for yy in range(y[row] + h0, y[row] + h1)
                for x in range(X(0) + 2, X(0) + 60)
                if ok(G(x, yy))
            ]

        white = ink(0, 0, 13, lambda c: min(c) > 240)
        T.check(
            "the name is white and starts 4 to 6 pixels from the left",
            white and 4 <= min(x for x, _ in white) - X(0) - 1 <= 6,
            white and min(x for x, _ in white) - X(0) - 1,
        )
        gaps = [G(x, yy) for yy in range(y[0] + 1, y[0] + 3) for x in range(X(0) + 8, X(0) + 60)]
        T.check(
            "no notes behind the name",
            all(near(c, COL[0]) for c in gaps),
            [c for c in gaps if not near(c, COL[0])][:4],
        )
        notes = ink(0, 16, 40, lambda c: min(c) > 170)
        T.check(
            "notes are drawn in a pale tint",
            len(notes) > 50 and all(G(*q)[2] >= G(*q)[0] for q in notes),
            len(notes),
        )
        band = G(X(3) + 9, y[1] + 2)
        want = tuple(round(c + (s - c) * 0.75) for c, s in zip(COL[1], (176, 180, 184)))
        T.check("selected: a light title band", near(band, want, 6), (band, want))
        rows = [G(X(3) + 9, y[1] + d) for d in range(9, 20)]
        T.check(
            "... that ends after 14 pixels",
            any(near(c, want, 6) for c in rows[2:5])
            and not any(near(c, want, 20) for c in rows[5:]),
            rows,
        )  # notes are drawn over the band, so not every row has its colour
        T.check("... with a dark name", bool(ink(1, 1, 13, lambda c: max(c) < 70)))
        q = [G(x, yy) for yy in range(y[2] + 2, y[2] + 38) for x in range(X(1), X(3))]
        lane = G(X(9) + 7, y[3] + 25)
        want = tuple(round(a * 0.45 + b * 0.55) for a, b in zip(COL[2], lane))
        what = "muted: the region is dark in its own colour"
        if VERSION <= 7042:
            T.skip(what, "In 7.42 and older a muted region is paler")
            # the plate behind its name has the colour
            q = [G(X(0) + 30, yy) for yy in range(y[2] + 1, y[2] + 3)]
        T.check(
            what,
            sum(near(c, want, 6) for c in q) > len(q) * 0.3,
            (sum(near(c, want, 6) for c in q) / len(q), q[0], want),
        )
        T.check(
            "muted: the lane stays as it is",
            near(G(X(9) + 7, y[2] + 25), lane, 2),
            (G(X(9) + 7, y[2] + 25), lane),
        )
        # grid: bar lines over a region and next to it
        w = X(6)
        over = max(sum(G(x, y[3] + 25)) - sum(COL[3]) for x in range(w - 2, w + 3))
        T.check("grid lines cross the regions", over >= 25, over)
        bg = G(X(9) + 7, y[3] + 25)
        T.check("background", near(bg, (20, 20, 20) if dark else G(X(11) + 7, y[3] + 25), 1), bg)
        T.check(
            "lane of the selected track is lighter",
            sum(G(X(9) + 7, y[1] + 20)) > sum(bg),
            (G(X(9) + 7, y[1] + 20), bg),
        )
        # ruler
        strip = lambda im: G(X(5) + 5, TOP - 2, im)
        hue = lambda c: max(c) - min(c)
        T.check(
            "cycle on: yellow strip", hue(strip(a)) > 100 and strip(a)[0] > strip(a)[2], strip(a)
        )
        T.check(
            "cycle off: grey strip, still visible",
            hue(strip(b)) <= 3 and strip(b)[0] > 80,
            strip(b),
        )
        T.check(
            "the strip ends with the cycle",
            near(G(X(9.7), TOP - 2), G(X(9.7), TOP - 12), 2),
            (G(X(9.7), TOP - 2), G(X(9.7), TOP - 12)),
        )
        if dark:
            T.check("ruler colour", near(G(X(9.7), TOP - 12), (20, 20, 20), 1), G(X(9.7), TOP - 12))
        top = next(
            (
                yy
                for yy in range(TOP - 10, TOP - 70, -1)
                if max(G(X(9.7), yy)) != max(G(X(9.7), TOP - 12))
            ),
            None,
        )
        what = "the numbers have a row of 33 to 36 pixels, as in Logic"
        if VERSION < 7062:
            T.skip(what, "the row of the numbers there has another height")
        else:
            T.check(what, top and 33 <= TOP - top - 1 <= 36, top and TOP - top - 1)
        r.lua("reaper.GetSetRepeat(1) return 1")
        time.sleep(1.2)
        T.check("cycle on again: yellow again", near(strip(shot("again")), strip(a), 1))
    return T.end()


if __name__ == "__main__":
    sys.exit(main())
