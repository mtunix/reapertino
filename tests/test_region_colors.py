#!/usr/bin/env python3
"""A waveform can be seen on every region: selected or not, on tracks with and without a colour, installed as a whole or only the theme file in a REAPER with its own settings.
A selected region has no box behind its name.   python3 tests/test_region_colors.py [classic|dark13] [file for a picture]"""

import math, struct, wave
from common import *
from PIL import Image

VAR = (sys.argv + ["dark13"])[1]
COL = (30, 110, 200)
# (track has a colour, region is selected)
ROWS = [(c, s) for c in (False, True) for s in (True, False)]
SCENE = """local r=reaper for i,w in ipairs{%s} do r.InsertTrackAtIndex(i-1,true) local t=r.GetTrack(0,i-1) r.SetMediaTrackInfo_Value(t,"I_HEIGHTOVERRIDE",90)
if w[1] then r.SetMediaTrackInfo_Value(t,"I_CUSTOMCOLOR",r.ColorToNative(%d,%d,%d)|0x1000000) end
local it=r.AddMediaItemToTrack(t) local k=r.AddTakeToMediaItem(it) r.SetMediaItemTake_Source(k,r.PCM_Source_CreateFromFile(r.GetResourcePath().."/tone.wav")) r.SetMediaItemInfo_Value(it,"D_LENGTH",4)
r.GetSetMediaItemTakeInfo_String(k,"P_NAME","MMMMMMMM",true) r.SetMediaItemSelected(it,w[2]) end
r.SetEditCurPos(30,false,false) r.GetSet_ArrangeView2(0,true,0,0,0,10) r.TrackList_AdjustWindows(false) r.UpdateArrange() r.Main_OnCommand(40047,0) return 1""" % (
    (",".join("{%s,%s}" % (str(c).lower(), str(s).lower()) for c, s in ROWS),) + COL
)


def light(c):
    return sum(
        w * ((v / 255 + 0.055) / 1.055) ** 2.4 if v > 10 else 0
        for w, v in zip((0.2126, 0.7152, 0.0722), c)
    )


def contrast(a, b):
    a, b = sorted((light(a), light(b)))
    return (b + 0.05) / (a + 0.05)


def look(T, name, r, theme=None):
    with wave.open(r.dir + "/tone.wav", "wb") as f:
        f.setnchannels(1)
        f.setsampwidth(2)
        f.setframerate(8000)
        f.writeframes(
            b"".join(struct.pack("<h", int(16000 * math.sin(i * 0.5))) for i in range(32000))
        )
    with r:
        r.close_about()
        if theme:
            r.install_theme(theme)
        r.lua(SCENE, timeout=30)
        time.sleep(2)
        _, x0, top = edges(r)
        f = r.dir + "/regions.png"
        r.shot(f)
        im = Image.open(f).convert("RGB")
        z = float(r.lua("return reaper.GetHZoomLevel()"))
        X = lambda t: int(x0 + t * z)
        if len(sys.argv) > 2:
            im.save(f"{sys.argv[2]}-{name}.png")
        for i, (colour, sel) in enumerate(ROWS):
            # there the settings of REAPER decide what takes the colour of the track
            if theme and colour:
                continue
            y = top + int(
                float(
                    r.lua(f'return reaper.GetMediaTrackInfo_Value(reaper.GetTrack(0,{i}),"I_TCPY")')
                )
            )
            what = f"{name}, {'selected' if sel else 'not selected'}, track {'with' if colour else 'without'} a colour"
            # the colour of most rows around the waveform: more than the title band and the edges
            # have
            col = [im.getpixel((X(1.1), yy)) for yy in range(y + 17, y + 86)]
            tone = im.getpixel((X(1.1), y + 53))
            rest = [c for c in col if max(abs(a - b) for a, b in zip(c, tone)) > 12]
            body = max(set(rest), key=rest.count) if rest else tone
            body = body if rest.count(body) >= 10 else tone
            T.check(
                what + ": the waveform stands out",
                contrast(body, tone) >= 2,
                (body, tone, round(contrast(body, tone), 2)),
            )
            # REAPER's own setting has the name above the region
            if theme:
                continue
            # the most frequent colour: grid lines cross the region
            most = lambda a, b: (lambda q: max(set(q), key=q.count))(
                [im.getpixel((x, y + 2)) for x in range(a, b)]
            )
            name, band = most(X(0) + 9, X(0) + 60), most(X(1), X(1.5))
            T.check(
                what + ": no box behind the name",
                max(abs(a - b) for a, b in zip(name, band)) <= 3,
                (name, band),
            )
            ink = [
                im.getpixel((x, yy))
                for yy in range(y + 3, y + 12)
                for x in range(X(0) + 6, X(0) + 60)
            ]
            T.check(
                what + ": the name can be read",
                max(contrast(q, band) for q in ink) >= 4.5,
                round(max(contrast(q, band) for q in ink), 2),
            )


def main():
    T = Report("region colours " + VAR)
    look(T, "installed", installed(0, variant=VAR))
    look(
        T,
        "theme only",
        lab(1),
        f"{ROOT}/dist/ColorThemes/ReaPertino{'Dark13' if VAR == 'dark13' else 'Classic'}.ReaperThemeZip",
    )
    return T.end()


if __name__ == "__main__":
    sys.exit(main())
