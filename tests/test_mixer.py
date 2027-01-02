#!/usr/bin/env python3
"""The channel strips look like Logic's at every height: two number fields of one size exactly above M and S, their digits on one line, the same with a gain reduction meter, nothing on top of each other.
python3 tests/test_mixer.py [classic|dark13] [folder for a picture of all heights]"""

from common import *
from PIL import Image

HEIGHTS = (130, 165, 190, 215, 250, 275, 300, 350, 380, 410, 440, 540, 700, 1000)
# colour of the fields, width of a strip, left margin, width of a field
VAR = (sys.argv + ["dark13"])[1]
WELL, WIDTH, X, HALF = {"classic": ((57, 57, 57), 72, 5, 29), "dark13": ((22, 22, 22), 77, 4, 33)}[
    VAR
]


def near(a, b, t=2):
    return max(abs(p - q) for p, q in zip(a[:3], b)) <= t


def field(im, x0, bottom):
    """rows (top, end) of the volume field: the lowest place where at least a fifth of its width is dark in 7 rows or more (digits never fill more)"""
    dark = lambda y: (
        sum(near(im.getpixel((x0 + x, y)), WELL) for x in range(X, X + HALF)) >= HALF / 5
    )
    y = bottom - 1
    while y > 0:
        e = y
        while y >= 0 and dark(y):
            y -= 1
        if e - y >= 7:
            return y + 1, e + 1
        y -= 1


def edges(im, x0, y):
    """dark parts of a row, seen from the left edge of the strip"""
    o = []
    on = False
    for x in range(WIDTH):
        d = near(im.getpixel((x0 + x, y)), WELL, 3)
        if d and not on:
            o.append([x, x + 1])
        elif d:
            o[-1][1] = x + 1
        on = d
    return o


def lowest(im, x0, y0, y1, ok):
    """last row with a pixel of the digits"""
    r = [y for y in range(y0, y1) for x in range(x0, x0 + HALF) if ok(im.getpixel((x, y)))]
    return max(r, default=None)


def main():
    var = VAR
    out = sys.argv[2] if len(sys.argv) > 2 else None
    T = Report("mixer " + var)
    sheet = []
    with installed(0, variant=var) as r:
        r.close_about()
        r.scene()
        r.lua("""for i=0,3 do local t=reaper.GetTrack(0,i) for f=reaper.TrackFX_GetCount(t)-1,0,-1 do reaper.TrackFX_Delete(t,f) end reaper.SetMediaTrackInfo_Value(t,"B_MUTE",0) reaper.SetMediaTrackInfo_Value(t,"D_VOL",({0.5,0.5,1,0.1})[i+1]) end
          reaper.TrackFX_AddByName(reaper.GetTrack(0,1),"ReaComp",false,-1) reaper.SetOnlyTrackSelected(reaper.GetTrack(0,2)) reaper.SetEditCurPos(0,false,false) reaper.Main_OnCommand(40083,0)""")
        time.sleep(0.6)
        ok = r.lua("local h=reaper.BR_Win32_GetMixerHwnd() return h and 1 or 0")
        T.check("mixer window", float(ok or 0) == 1, ok)
        for h in HEIGHTS:
            r.lua(
                f'local h=reaper.BR_Win32_GetMixerHwnd() reaper.BR_Win32_SetWindowPos(h,"HWND_TOP",0,0,700,{h},0)'
            )
            time.sleep(0.45)
            f = f"{r.dir}/m{h}.png"
            r.shot(f, crop=f"700x{h}+0+0")
            im = Image.open(f).convert("RGB")
            sheet.append((h, im))
            want = [[X, X + HALF], [X + HALF + 3, X + 2 * HALF + 3]]
            rows = []
            for q, what in ((0, "plain"), (1, "compressor"), (3, "stack")):
                x0 = q * WIDTH
                f = field(im, x0, h - 34)
                n = f"{h} px, {what}"
                if not T.check(n + ": field", bool(f)):
                    continue
                rows.append(f)
                got = edges(im, x0, f[0] + 1)
                # the digits fill the lower fields of very low strips: only the outer edges count
                if h < 215:
                    got = got and [[got[0][0], X + HALF], [X + HALF + 3, got[-1][1]]]
                T.check(
                    n + ": two fields above M and S",
                    len(got) == 2
                    and all(abs(a - b) <= 3 for g, w in zip(got, want) for a, b in zip(g, w)),
                    (got, want),
                )
                white = lowest(im, x0 + X, *f, lambda c: min(c) > 200)
                green = lowest(
                    im, x0 + X + HALF + 3, *f, lambda c: c[1] > 150 and c[0] < 120 and c[2] < 130
                )
                # the line on which both stand, from the lower one of the two
                line = green if VERSION < 7070 else white
                T.check(
                    n + ": both numbers on one line",
                    white is not None
                    and (white == green or VERSION < 7070 and white + 1 == green),
                    (white, green),
                )
                if h >= 215:
                    T.check(
                        n + ": height of the field",
                        f[1] - f[0] == (18 if var == "dark13" else 17),
                        f,
                    )
                    T.check(
                        n + ": digits in the middle",
                        abs((f[0] + f[1] - 1) / 2 - (line - 3.5)) <= 0.5,
                        (f, line),
                    )
            T.check(f"{h} px: one line in all strips", len(set(rows)) == 1, rows)
        # the arrow on the stack "Drum Stack": REAPER answers it only with the option that the installer turns on
        k = Keys(r.d)
        find_arrow = """for y=0,398,2 do for x=231,307,2 do local t,what=reaper.GetThingFromPoint(x,y) if t==reaper.GetTrack(0,3) and what:find("^mcp.folder") then return x+4 ..","..y+4 end end end return "" """
        shown = lambda: r.lua(
            'local n=0 for i=4,6 do if reaper.GetMediaTrackInfo_Value(reaper.GetTrack(0,i),"I_MCPW")>0 then n=n+1 end end return n'
        )
        r.lua(
            'local h=reaper.BR_Win32_GetMixerHwnd() reaper.BR_Win32_SetWindowPos(h,"HWND_TOP",0,0,1200,398,0)'
        )
        time.sleep(0.5)
        place = r.lua(find_arrow)
        if T.check("the stack has an arrow", place != "" and shown() == "3", (place, shown())):
            for what, tracks in (("closes", "0"), ("opens", "3")):
                k.click(*(int(v) for v in place.split(",")))
                time.sleep(0.4)
                T.check(f"a click on the arrow {what} the stack", shown() == tracks, shown())
        # 20 more tracks: the strips get a scroll bar, and the rows of the master go up with theirs
        r.lua(
            'for i=1,20 do reaper.InsertTrackAtIndex(reaper.CountTracks(0),false) end local h=reaper.BR_Win32_GetMixerHwnd() reaper.BR_Win32_SetWindowPos(h,"HWND_TOP",0,0,1200,398,0)'
        )
        time.sleep(1.2)
        f = f"{r.dir}/bar.png"
        r.shot(f, crop="1200x398+0+0")
        im = Image.open(f).convert("RGB")
        mh, th = (
            int(float(r.lua(f'return reaper.GetMediaTrackInfo_Value({t},"I_MCPH")')))
            for t in ("reaper.GetMasterTrack(0)", "reaper.GetTrack(0,0)")
        )
        T.check("a scroll bar makes the strips lower than the master", mh > th, (mh, th))
        name = {"classic": (164, 26, 136), "dark13": (177, 0, 137)}[VAR]
        row = lambda y: sum(near(im.getpixel((x, y)), name, 4) for x in range(1100, 1200))
        bottom = 398 - (mh - th)
        T.check(
            "names of master and tracks on one line",
            row(bottom - 4) > 60 and row(bottom + 4) == 0,
            (row(bottom - 4), row(bottom + 4)),
        )
        T.check(
            "... and the buttons above",
            field(im, 1200 - WIDTH - (27 if WIDTH == 77 else 32), bottom - 34) is not None,
        )
        if out:
            o = Image.new("RGB", (330 * 7 + 10, 1000 + 700), (120, 0, 120))
            x = 0
            yy = 0
            for i, (h, im) in enumerate(sheet):
                if x + 330 > o.width or i == 10:
                    x, yy = 0, (560 if i < 10 else 700)
                o.paste(im.crop((0, 0, 320, h)), (x, yy))
                x += 330
            o.save(out)
    return T.end()


if __name__ == "__main__":
    sys.exit(main())
