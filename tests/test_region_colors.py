#!/usr/bin/env python3
"""A waveform can be seen on every region: selected or not, on tracks with and without a colour, installed as a whole or only the theme file in a REAPER with its own settings.
A selected region has no box behind its name. The theme file from ReaPack shows it by a thin outline only: there REAPER writes the name above the region, and Logic's title band would be an empty bar.   python3 tests/test_region_colors.py [classic|dark13] [file for a picture]"""

import io, math, struct, tempfile, wave, zipfile
from common import *

sys.path.insert(0, ROOT)
import install as I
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


def look(T, name, r, theme=None, inside=False):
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
            if theme:
                a = y + (3 if inside else 19)
                bar = [im.getpixel((X(3.7), yy)) for yy in range(a, a + 10)]
                T.check(
                    what + ": no bar at the top",
                    all(max(abs(p - q) for p, q in zip(c, body)) <= 12 for c in bar),
                    (bar[0], body),
                )
            # REAPER's own setting has the name above the region
            if theme and not inside:
                continue
            # the most frequent colour: grid lines cross the region
            most = lambda a, b: (lambda q: max(set(q), key=q.count))(
                [im.getpixel((x, y + 2)) for x in range(a, b)]
            )
            tag, band = most(X(0) + 9, X(0) + 60), most(X(1), X(1.5))
            T.check(
                what + ": no box behind the name",
                max(abs(a - b) for a, b in zip(tag, band)) <= 3,
                (tag, band),
            )
            ink = [
                im.getpixel((x, yy))
                for yy in range(y + 3, y + 12)
                for x in range(X(0) + 6, X(0) + 60)
            ]
            T.check(
                what + ": the name can be read",
                max(contrast(q, band) for q in ink) >= (3 if theme else 4.5),
                round(max(contrast(q, band) for q in ink), 2),
            )


def main():
    T = Report("region colours " + VAR)
    look(T, "installed", installed(0, variant=VAR))
    with (
        tempfile.TemporaryDirectory(prefix="reapertinocolours-") as d
    ):  # the theme for people without our scripts and settings, as ReaPack and "Only the look" install it
        n = "ReaPertino" + ("Dark13" if VAR == "dark13" else "Classic") + ".ReaperThemeZip"
        p = "dist/ColorThemes/" + n
        open(f"{d}/{n}", "wb").write(I.source(p, alone=True))
        parts = lambda b: (lambda z: {i: z.read(i) for i in z.namelist()})(
            zipfile.ZipFile(io.BytesIO(b))
        )
        full, only, alone = (parts(I.source(p, **k)) for k in ({}, {"look": True}, {"alone": True}))
        differ = lambda a, b: sorted(
            i.split("/", 1)[-1] for i in a.keys() | b.keys() if a.get(i) != b.get(i)
        )
        thumbs = [i for i in full if i.endswith(I.THUMB)]
        T.check(
            '"Only the look" of the setup has the pictures and colours of the full theme, but for the thumb of the volume',
            differ(full, only) == sorted(["rtconfig.txt"] + [i.split("/", 1)[-1] for i in thumbs]),
            differ(full, only),
        )
        T.check(
            "... which is the one for REAPER's own meter, in all four scales",
            len(thumbs) == 4
            and all(only[i] == full[i.replace(I.THUMB, I.THUMB_ACROSS)] for i in thumbs),
            thumbs,
        )
        T.check(
            "the file for ReaPack differs from it in selected regions and the meters of the mixer only",
            differ(only, alone)
            == sorted(
                [n[:-3], "rtconfig.txt"]
                + [f"{s}item_bg_sel.png" for s in ("", "150/", "200/")]
                + [
                    f"{width}{s}/{meter}.png".lstrip("/")
                    for width in ("", "narrow", "wide")
                    for s in ("", "125", "150", "200")
                    for meter in ("mcp_vu", "mcp_master_vu")
                ]
            ),
            differ(only, alone),
        )
        ini = lambda q: set(q[n[:-3]].decode().split("\n"))
        ch = sorted(l.split("=")[0] for l in ini(alone) - ini(only))
        T.check(
            "... and in three colours",
            ch == ["col_mi_label_sel", "col_tr1_itembgsel", "col_tr2_itembgsel"],
            ch,
        )
        look(T, "theme only", lab(1), f"{d}/{n}")
        look(
            T,
            "theme only, names inside",
            lab(2, ini={"labelitems2": 1031, "itemlabel_hideheight": 14, "itemicons": 4181}),
            f"{d}/{n}",
            True,
        )
    return T.end()


if __name__ == "__main__":
    sys.exit(main())
