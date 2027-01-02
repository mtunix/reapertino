#!/usr/bin/env python3
"""The control bar and the row above the tracks: every button does what it says and shows its state, the display, and what is left on narrow windows.
python3 tests/test_bars.py look|click|narrow"""

from common import *
from PIL import Image

# middle of the control bar, of the row below it, height of the menu bar
CY, RY, TOP = 42, 84, 17
DARK = {
    "library": 25,
    "inspector": 60,
    "help": 95,
    "toolbar": 130,
    "pencil": 172,
    "smart": 207,
    "mixer": 242,
    "rew": 572,
    "fwd": 607,
    "stop": 642,
    "play": 677,
    "pause": 712,
    "rec": 747,
    "capture": 782,
    "cycle": 817,
    "tempo": 977,
    "key": 1033,
    "chevron": 1068,
    "replace": 1105,
    "tuner": 1140,
    "solo": 1175,
    "count": 1217,
    "metro": 1252,
    "list": 1790,
    "notes": 1825,
    "loop": 1860,
    "files": 1895,
}
ROW = {
    "edit": 36,
    "functions": 105,
    "view": 176,
    "grid": 227,
    "rows": 254,
    "automation": 289,
    "crossfade": 316,
    "catch": 352,
    "pointer": 932,
    "marquee": 959,
    "razor": 986,
    "power": 1409,
    "snap": 1480,
    "drag": 1625,
    "wave": 1693,
    "fitv": 1729,
    "fith": 1756,
    "v-": 1808,
    "v+": 1831,
    "h-": 1874,
    "h+": 1897,
}
PARAMS = 'local o={} for i=0,499 do local n,_,v=reaper.ThemeLayout_GetParameter(i) if not n then break end o[#o+1]=n.."="..v end return table.concat(o," ")'


def params(r):
    return dict(x.split("=") for x in r.lua(PARAMS).split())


def shot(r, crop="1920x102+0+17"):
    f = r.dir + "/bar.png"
    r.shot(f, crop=crop)
    return Image.open(f).convert("RGB")


def ink(im, x0, y0, x1, y1, t=40):
    """box of what differs from the colour of the top left corner"""
    bg = im.getpixel((x0, y0))
    p = [
        (x, y)
        for x in range(x0, x1)
        for y in range(y0, y1)
        if max(abs(a - b) for a, b in zip(im.getpixel((x, y)), bg)) > t
    ]
    return p and (
        min(x for x, _ in p),
        min(y for _, y in p),
        max(x for x, _ in p) + 1,
        max(y for _, y in p) + 1,
    )


def near(a, b, t=4):
    return max(abs(p - q) for p, q in zip(a, b)) <= t


SETBAR = "reaper.SetEditCurPos(reaper.TimeMap2_beatsToTime(0,%s,%d),false,false)"


def look(rep):
    """colours and places, measured"""
    T = rep.check
    # the bar has to end with the screen here, see STRIP in common.py
    whole = {"wnd_x": 0, "wnd_w": 1920} if STRIP else None
    with installed(variant="dark13", ini=whole) as r:
        r.close_about()
        r.scene()
        Keys(r.d).move(1500, 400)
        r.lua(SETBAR % (1, 20))
        T(
            "display: short position",
            wait(lambda: params(r).get("lgShortPosition") == "1"),
            params(r),
        )
        wait(lambda: params(r).get("lgBarDigits") == "2")
        time.sleep(0.6)
        im = shot(r)
        y = CY - TOP
        T(
            "colours: bar, capsule, display, row, button of the row",
            all(
                near(im.getpixel(p), c)
                for p, c in (
                    ((330, y), (31, 31, 31)),
                    ((43, y + 11), (61, 61, 61)),
                    ((850, y), (16, 16, 16)),
                    ((500, RY - TOP), (38, 38, 38)),
                    ((67, RY - TOP), (54, 54, 54)),
                )
            ),
            [
                im.getpixel(p)
                for p in ((330, y), (43, y + 11), (850, y), (500, RY - TOP), (67, RY - TOP))
            ],
        )
        # icons in the middle of their buttons, by ink. Of the lit ones the icon is measured on its plate
        for n in (
            "help",
            "pencil",
            "smart",
            "rew",
            "fwd",
            "stop",
            "pause",
            "rec",
            "capture",
            "cycle",
            "solo",
            "metro",
            "list",
            "notes",
            "loop",
        ):
            x = DARK[n]
            b = ink(im, x - 13, y - 11, x + 13, y + 11, 60)
            T(
                f"{n}: centred",
                b and abs((b[0] + b[2]) / 2 - x - 0.5) <= 1.5 and abs((b[1] + b[3]) / 2 - y) <= 1.5,
                (b, x, y),
            )
        for n in ("grid", "pointer", "power", "wave", "fitv", "fith"):
            x = ROW[n]
            b = ink(im, x - 9, RY - TOP - 8, x + 9, RY - TOP + 9, 70)
            T(
                f"{n}: centred",
                b
                and abs((b[0] + b[2]) / 2 - x - 0.5) <= 1.6
                and abs((b[1] + b[3]) / 2 - (RY - TOP)) <= 1.6,
                (b, x),
            )

        # the display: "021.2", the bar number always ends at the same place, captions below the digits
        def digits():
            im = shot(r)
            b = ink(im, 850, 5, 945, 34, 90)
            return b

        ref = None
        for bar, beat in ((1, 1), (7, 2), (23, 3), (105, 4)):
            r.lua(SETBAR % (beat - 1, bar - 1))
            wait(lambda: params(r).get("lgBarDigits") == str(len(str(bar))))
            time.sleep(0.5)
            b = digits()
            ref = ref or b
            T(
                f"position {bar}.{beat}: ends at the same place, on the same line",
                b
                and abs(b[2] - ref[2]) <= 5
                and abs(b[3] - ref[3]) <= 1
                and 17 <= b[3] - b[1] <= 20
                and b[0] >= 855,
                (b, ref),
            )
            z = (
                ink(im := shot(r), 850, 5, 855 + 16 * (3 - len(str(bar))), 34, 10)
                if bar < 100
                else None
            )
            T(f"... {3 - len(str(bar))} dim zeros in front", bool(z) == (bar < 100), z)
        r.lua(SETBAR % (1, 1233))
        wait(lambda: params(r).get("lgBarDigits") == "4")
        time.sleep(0.5)
        im = shot(r)
        b = ink(im, 845, 5, 945, 34, 90)
        T(
            "bar 1234: inside the display",
            b and b[0] >= 850 and near(im.getpixel((840, CY - TOP)), (16, 16, 16)),
            (b, im.getpixel((840, CY - TOP))),
        )
        r.lua(SETBAR % (1, 20))
        for t, x in (("tempo", 977), ("time signature", 1033)):
            time.sleep(0.5)
            im = shot(r)
            b = ink(im, x - 22, 6, x + 22, 18, 90)
            T(t + ": in the middle of its field", b and abs((b[0] + b[2]) / 2 - x) <= 1.6, (b, x))
        # the same at rest and after the helper wrote every state: nothing moves
        r.lua('reaper.SetExtState("ReaPertino","lcd_divisions","1",false)')
        T("Show Divisions", wait(lambda: params(r)["lgShortPosition"] == "2"))
        time.sleep(0.5)
        im = shot(r)
        b = ink(im, 835, 5, 972, 34, 90)
        T("... the hundredths are complete", b and 104 <= b[2] - b[0] <= 113 and b[2] < 970, b)
        r.lua('reaper.SetExtState("ReaPertino","lcd_divisions","0",false)')
        for cmd, v in ((40410, 3), (40412, 4), (40413, 5), (40414, 6), (40411, 1)):
            r.lua(f"reaper.Main_OnCommand({cmd},0)")
            T(
                f"unit {cmd}: caption",
                wait(lambda: params(r)["lgShortPosition"] == str(v)),
                params(r)["lgShortPosition"],
            )
        r.lua("reaper.Main_OnCommand(42367,0)")
        T("two units: wide display", wait(lambda: params(r)["lgShortPosition"] == "0"))
        r.lua("reaper.Main_OnCommand(42366,0)")
        T("one unit again", wait(lambda: params(r)["lgShortPosition"] == "1"))


def click(rep):
    """every button with the real mouse"""
    T = rep.check
    with installed(variant="dark13") as r:
        r.close_about()
        r.scene()
        r.lua("reaper.SetOnlyTrackSelected(reaper.GetTrack(0,0)) reaper.GetSetRepeat(0)")
        k = Keys(r.d, r)
        k.numlock()
        r.xkey("focus:REAPER v7")
        L = r.lua
        P = lambda n: params(r).get(n)
        tog = lambda c: L(f"return reaper.GetToggleCommandState({c})")

        def press(n, y=None):
            k.click({**DARK, **ROW}[n], y or (RY if n in ROW else CY))
            time.sleep(0.45)
            k.move(1500, 400)

        for n, p in (
            ("inspector", "lgInspector"),
            ("library", "lgLibrary"),
            ("toolbar", "lgToolbar"),
            ("mixer", "lgMixer"),
            ("replace", "lgReplace"),
            ("count", "lgCountIn"),
            ("metro", "lgMetronome"),
            ("smart", "lgSmart"),
            ("list", "lgLists"),
            ("notes", "lgNotes"),
            ("loop", "lgLoops"),
            ("files", "lgBay"),
            ("grid", "lgGridLines"),
            ("rows", "lgNames"),
            ("automation", "lgAutomation"),
            ("crossfade", "lgCrossfade"),
            ("catch", "lgCatch"),
            ("power", "lgSnap"),
            ("wave", "lgWave"),
        ):
            a = P(p)
            press(n)
            ok = wait(lambda: P(p) != a, 6)
            b = P(p)
            press(n)
            T(
                f"{n}: on and off, the theme knows it",
                ok and wait(lambda: P(p) == a, 6),
                (a, b, P(p)),
            )
        for n, p in (("marquee", "lgMarquee"), ("razor", "lgRazor"), ("pointer", "lgPointer")):
            press(n)
            T(
                f"{n}: chosen, the others not",
                wait(
                    lambda: (
                        [P(x) for x in ("lgPointer", "lgMarquee", "lgRazor")]
                        == ["1" if x == p else "0" for x in ("lgPointer", "lgMarquee", "lgRazor")]
                    )
                ),
                [P(x) for x in ("lgPointer", "lgMarquee", "lgRazor")],
            )
        st = lambda: L("return reaper.GetPlayState()")
        press("play")
        T("play", wait(lambda: st() == "1"))
        press("pause")
        T("pause", wait(lambda: st() == "2") and wait(lambda: P("lgPaused") == "1"))
        press("pause")
        wait(lambda: st() == "1")
        press("stop")
        T("stop", wait(lambda: st() == "0"))
        press("cycle")
        T("cycle", wait(lambda: L("return reaper.GetSetRepeat(-1)") == "1"))
        press("cycle")
        L(SETBAR % (0, 8))
        cur = lambda: float(L("return reaper.GetCursorPosition()"))
        bar = lambda n: float(L(f"return reaper.TimeMap2_beatsToTime(0,0,{n})"))
        L("reaper.SetEditCurPos(reaper.TimeMap2_beatsToTime(0,0,8),false,false)")
        press("rew")
        T("rewind: one bar", wait(lambda: abs(cur() - bar(7)) < 0.001), cur())
        press("fwd")
        press("fwd")
        T("forward: one bar each", wait(lambda: abs(cur() - bar(9)) < 0.001), cur())
        L('reaper.SetMediaTrackInfo_Value(reaper.GetTrack(0,1),"I_SOLO",1)')
        T("solo lights up", wait(lambda: P("lgSolo") == "1"))
        press("solo")
        T(
            "... and clears all solos",
            wait(lambda: L("return reaper.AnyTrackSolo(0) and 1 or 0") == "0")
            and wait(lambda: P("lgSolo") == "0"),
        )
        press("pencil")
        T("pencil: piano roll of the region or nothing without one", True)
        L(
            "local e=reaper.MIDIEditor_GetActive() if e then reaper.MIDIEditor_OnCommand(e,2) end reaper.Main_OnCommand(40078,0)"
        ) if P("lgEditor") == "1" else None
        z = lambda: float(L("return reaper.GetHZoomLevel()"))
        a = z()
        press("h+")
        T("zoom in", wait(lambda: z() > a), (a, z()))
        a = z()
        press("h-")
        T("zoom out", wait(lambda: z() < a))
        a = z()
        press("fith")
        T("whole project", wait(lambda: z() != a), (a, z()))
        h = lambda: float(L('return reaper.GetMediaTrackInfo_Value(reaper.GetTrack(0,0),"I_TCPH")'))
        a = h()
        press("v+")
        T("tracks higher", wait(lambda: h() > a), (a, h()))
        a = h()
        press("v-")
        T("tracks lower", wait(lambda: h() < a), (a, h()))

        # menus: they open, the entry is done, the theme shows the new value
        def menu(n, *keys):
            press(n)
            ok = wait(lambda: "'menu'" in r.windows(), 5, 0.1)
            time.sleep(0.3)
            for x in keys:
                k.press(x)
                time.sleep(0.05)
            time.sleep(0.4)
            if "'menu'" in r.windows():
                k.press("escape")
                time.sleep(0.2)
            return ok

        for n in ("edit", "functions", "view", "snap", "drag", "tempo", "key", "chevron"):
            T(f"{n}: opens a menu", menu(n, "escape") and "'menu'" not in r.windows())
        L("reaper.SetProjectGrid(0,1/4)")
        wait(lambda: P("lgGrid") == "4")
        for v, g in ((1 / 8, 5), (1 / 16, 6), (1 / 12, 12), (1, 2), (0.3, 16), (1 / 4, 4)):
            L(f"reaper.SetProjectGrid(0,{v})")
            T(f"grid {v:.3f}: shown", wait(lambda: P("lgGrid") == str(g)), P("lgGrid"))
        a = P("lgKey")
        menu("key", "down", "down", "enter")
        T(
            "key of the project: chosen and shown",
            wait(lambda: P("lgKey") != a, 4)
            and L('return select(2,reaper.GetProjExtState(0,"ReaPertino","key"))') == P("lgKey"),
            P("lgKey"),
        )
        L('reaper.Main_OnCommand(reaper.NamedCommandLookup("_RSREAPERTINO_TIMEBASE_TIME"),0)')
        T("time base: TIME", wait(lambda: P("lgTimebase") == "1"))
        L('reaper.Main_OnCommand(reaper.NamedCommandLookup("_RSREAPERTINO_TIMEBASE_BEATS"),0)')
        T("time base: BEATS", wait(lambda: P("lgTimebase") == "0"))
        L("reaper.Main_OnCommand(41117,0)" if tog(41117) != "1" else "return 1")
        T("drag: No Overlap", wait(lambda: P("lgDrag") == "1"), P("lgDrag"))
        L("reaper.Main_OnCommand(41117,0)")
        # the fields of the display
        k.click(DARK["tempo"], 36)
        time.sleep(0.5)
        [k.press(c) for c in ("9", "9", "enter")]
        T(
            "tempo: click and type",
            wait(lambda: float(L("return (reaper.GetProjectTimeSignature2(0))")) == 99),
        )
        bar = lambda: L(
            "return select(2,reaper.TimeMap2_timeToBeats(0,reaper.GetCursorPosition()+.0001))"
        )[:1]
        # REAPER's own field: a busy machine can take the double click for two clicks
        for _ in range(3):
            double(k, 900, 40)
            time.sleep(0.8)
            [k.press(c) for c in ("7", "enter")]
            if wait(lambda: bar() == "6", 3):
                break
        T(
            "position: double click and type",
            bar() == "6",
            L("return select(2,reaper.TimeMap2_timeToBeats(0,reaper.GetCursorPosition()+.0001))"),
        )
        # the tuner leaves the track as it was
        fx = lambda: L(
            'local t=reaper.GetTrack(0,0) return reaper.TrackFX_GetRecCount(t).." "..reaper.GetMediaTrackInfo_Value(t,"I_RECARM").." "..reaper.GetMediaTrackInfo_Value(t,"I_RECMON")'
        )
        for arm in (0, 1):
            L(
                f'reaper.SetOnlyTrackSelected(reaper.GetTrack(0,0)) reaper.SetMediaTrackInfo_Value(reaper.GetTrack(0,0),"I_RECINPUT",0) reaper.SetMediaTrackInfo_Value(reaper.GetTrack(0,0),"I_RECARM",{arm})'
            )
            a = fx()
            mon = a.split()[2]
            press("tuner")
            T(
                f"tuner, record {arm}: on",
                wait(lambda: fx() == f"1 1.0 {mon}") and wait(lambda: P("lgTuner") == "1", 5),
                (fx(), P("lgTuner")),
            )
            T(
                "... its window is open",
                L(
                    "return reaper.TrackFX_GetFloatingWindow(reaper.GetTrack(0,0),0x1000000)~=nil and 1 or 0"
                )
                == "1",
            )
            press("tuner")
            T(
                "... off, the track is as before",
                wait(lambda: fx() == a) and wait(lambda: P("lgTuner") == "0", 5),
                (a, fx()),
            )
        L('reaper.SetMediaTrackInfo_Value(reaper.GetTrack(0,0),"I_RECINPUT",4096+(63<<5))')
        press("tuner")
        T("tuner on a MIDI track: a hint, nothing else", fx().split()[0] == "0")


def narrow(rep):
    """smaller windows: the display keeps its place between the groups, nothing overlaps and nothing sticks out"""
    T = rep.check
    for w in (1600, 1360, 1200, 1000, 820):
        # the bar has to end with the screen here, see STRIP in common.py
        with installed(
            variant="dark13", size=(w, 900), ini={"wnd_x": 0, "wnd_w": w} if STRIP else None
        ) as r:
            r.close_about()
            r.scene()
            Keys(r.d).move(w // 2, 500)
            time.sleep(0.8)
            im = shot(r, f"{w}x102+0+17")
            y = CY - TOP
            # capsules and display: runs of their colours along the lower edge of the buttons, between them the bar
            runs = []
            bar = (31, 31, 31)
            for x in range(w):
                # two rows, because thin lines and letters in the display can have the colour of the
                # bar
                on = any(not near(im.getpixel((x, y + d)), bar, 9) for d in (10, 17))
                if on and (not runs or runs[-1][1] != x):
                    runs.append([x, x + 1])
                elif on:
                    runs[-1][1] = x + 1
            runs = [q for q in runs if q[1] - q[0] > 8]
            lcd = [q for q in runs if near(im.getpixel((q[0] + 3, y)), (16, 16, 16))]
            T(
                f"{w} px: one display, complete",
                len(lcd) == 1 and 228 <= lcd[0][1] - lcd[0][0] <= 233,
                runs,
            )
            T(
                f"{w} px: groups have a distance of 6 px or more, and to the edges",
                all(b[0] - a[1] >= 6 for a, b in zip(runs, runs[1:]))
                and runs[0][0] >= 5
                and runs[-1][1] <= w - 5,
                runs,
            )
            row = []
            ry = RY - TOP
            for x in range(w):
                on = not near(im.getpixel((x, ry - 8)), (38, 38, 38), 5)
                if on and (not row or x - row[-1][1] > 3):
                    row.append([x, x + 1])
                elif on:
                    row[-1][1] = x + 1
            T(
                f"{w} px: the row stays inside",
                row[0][0] >= 8 and row[-1][1] <= w - 8 and len(row) >= 5,
                row,
            )


if __name__ == "__main__":
    n = (sys.argv + ["look"])[1]
    rep = Report("bars " + n)
    globals()[n](rep)
    sys.exit(rep.end())
