#!/usr/bin/env python3
"""The piano roll looks and opens like Logic's: colours of rows, notes, selected and muted notes, keys; no lane on opening, grid 1/16, the buttons for Collapse Mode and MIDI Draw show their state,
the view follows the selected region.
  python3 tests/test_piano.py [classic|dark13] [folder for pictures]"""

from common import *
from PIL import Image

# right end and top of the note area at 1920 x 1080 with a docker of 398 px
VAR = (sys.argv + ["dark13"])[1]
X1, Y0 = 1902, 793
ROWS = {"dark13": ((35, 35, 35), (14, 14, 14)), "classic": ((45, 45, 45), (35, 35, 35))}[VAR]
BLUE = {"dark13": (0, 104, 183), "classic": (39, 110, 184)}[VAR]
# Logic 13, measured
VEL = {
    11: (64, 65, 179),
    32: (65, 149, 179),
    64: (63, 179, 102),
    80: (109, 179, 66),
    97: (180, 167, 64),
    113: (179, 108, 67),
    127: (255, 51, 50),
}
near = lambda a, b, t=6: max(abs(p - q) for p, q in zip(a[:3], b)) <= t


def main():
    var = VAR
    out = sys.argv[2] if len(sys.argv) > 2 else None
    T = Report("piano " + var)
    with installed(0, variant=var, ini={"dockheight": 398}, size=(1920, 1080)) as r:
        r.close_about()
        k = Keys(r.d)
        k.move(1500, 2)
        run = lambda *c: (
            r.lua(
                "local e=reaper.MIDIEditor_GetActive() "
                + " ".join(f"reaper.MIDIEditor_OnCommand(e,{x})" for x in c)
                + " return 1"
            ),
            time.sleep(0.6),
        )
        chunk = lambda name: [
            l.split()[1:]
            for l in r.lua(
                'local _,c=reaper.GetItemStateChunk(reaper.GetSelectedMediaItem(0,0),"",false) return c'
            ).split("\n")
            if l.startswith(name + " ")
        ]
        light = lambda s: float(
            r.lua(
                f'return reaper.GetToggleCommandStateEx(32060,reaper.NamedCommandLookup("_RSREAPERTINO_MIDI_{s}_MIDI"))'
            )
        )

        def shot(n):
            f = f"{out or r.dir}/piano-{var}-{n}.png"
            k.move(1500, 2)
            time.sleep(0.4)
            r.shot(f)
            return Image.open(f).convert("RGB")

        # one bar for each velocity, on the C E G D ... of one octave; a second region far away
        r.lua(
            """reaper.Main_OnCommand(40001,0) local t=reaper.GetTrack(0,0) for b=0,1 do local p=b*120 local it=reaper.CreateNewMIDIItemInProj(t,p,p+8) local tk=reaper.GetActiveTake(it) local v={%s} local q={0,4,7,2,9,5,11}
          for i=1,7 do reaper.MIDI_InsertNote(tk,false,false,(i-1)*960,(i-1)*960+960,0,60+q[i],v[i],true) end reaper.MIDI_Sort(tk) reaper.SetMediaItemSelected(it,b==0) end reaper.Main_OnCommand(40153,0) return 1"""
            % ",".join(map(str, VEL))
        )
        time.sleep(1.8)
        E = edges(r)[0] - 8
        X0 = E + 171
        lane = chunk("VELLANE")
        view = chunk("CFGEDITVIEW")[0]
        h = int(view[3])
        grid = float(chunk("CFGEDIT")[0][11])
        T.check("opens without a lane", all(int(l[1]) <= 20 for l in lane), lane)
        T.check("grid 1/16", grid == 0.25, grid)
        T.check("keys 5 to 10 px high", 5 <= h <= 10, h)
        T.check("MIDI Draw off, Collapse Mode off", (light("DRAW"), light("COLLAPSE")) == (0, 0))
        run(*[40111] * max(0, 12 - h))
        view = chunk("CFGEDITVIEW")[0]
        h = int(view[3])
        im = shot("notes")
        z = float(view[1])
        start = float(view[0])
        top = None
        at = lambda tick: X0 + round((tick - start) * z)
        # the notes: for every bar the rows of its colour
        rows = {}
        for i, (v, c) in enumerate(VEL.items()):
            x = at(i * 960 + 480)
            ys = [y for y in range(Y0, 1016) if near(im.getpixel((x, y)), c)]
            rows[v] = ys
            T.check(
                f"velocity {v}: colour of Logic",
                len(ys) >= h - 3,
                (c, ys, [im.getpixel((x, y)) for y in ys[:1]]),
            )
            if ys:
                T.check(
                    f"velocity {v}: dark border",
                    all(sum(im.getpixel((x, y))) < sum(c) * 0.75 for y in (ys[0] - 1, ys[-1] + 1)),
                    (im.getpixel((x, ys[0] - 1)), im.getpixel((x, ys[-1] + 1))),
                )
        # rows of white and black keys beside a note: C (white), one row higher C sharp (black)
        c = rows[11][len(rows[11]) // 2]
        x = at(2 * 960 + 30)
        T.check("row of a white key", near(im.getpixel((x, c)), ROWS[0], 3), im.getpixel((x, c)))
        T.check(
            "row of a black key", near(im.getpixel((x, c - h)), ROWS[1], 3), im.getpixel((x, c - h))
        )
        T.check(
            "white key neutral and light",
            min(im.getpixel((E + 112, c))) >= 185
            and max(im.getpixel((E + 112, c))) - min(im.getpixel((E + 112, c))) <= 8,
            im.getpixel((E + 112, c)),
        )
        T.check(
            "black key",
            near(im.getpixel((E + 42, c - h)), (35, 35, 35), 4),
            im.getpixel((E + 42, c - h)),
        )
        bar, div = (sum(im.getpixel((at(t), c))[:3]) / 3 for t in (3840, 3840 + 240))
        T.check(
            "bar line stronger than the division, both quiet",
            ROWS[0][0] + 45 > bar > div > ROWS[0][0] + 5,
            (bar, div),
        )
        # selected and muted
        r.lua(
            "local tk=reaper.MIDIEditor_GetTake(reaper.MIDIEditor_GetActive()) reaper.MIDI_SetNote(tk,3,true) reaper.MIDI_SetNote(tk,4,nil,true) return 1"
        )
        time.sleep(0.6)
        im = shot("selected")
        ys = rows[80]
        x = at(3 * 960 + 480)
        m = ys[len(ys) // 2]
        T.check(
            "selected: light fill, border in the colour of the velocity",
            min(im.getpixel((x, m))) >= 180 and near(im.getpixel((x, ys[0] - 1)), VEL[80], 14),
            (im.getpixel((x, m)), im.getpixel((x, ys[0] - 1))),
        )
        ys = rows[97]
        p = im.getpixel((at(4 * 960 + 480), ys[len(ys) // 2]))
        T.check("muted: grey", max(p) - min(p) <= 6 and 100 < p[0] < 150, p)
        # the two buttons run scripts and show their state
        T.check(
            "MIDI Draw button is off",
            not near(im.getpixel((E + 416, 695)), BLUE, 12),
            im.getpixel((E + 416, 695)),
        )
        k.click(E + 428, 705)
        time.sleep(2)
        T.check(
            "MIDI Draw opens the lane",
            any(int(l[1]) > 20 for l in chunk("VELLANE")) and light("DRAW") == 1,
            (chunk("VELLANE"), light("DRAW")),
        )
        im = shot("lane")
        T.check(
            "its button is lit",
            near(im.getpixel((E + 416, 695)), BLUE, 12),
            im.getpixel((E + 416, 695)),
        )
        k.click(E + 428, 705)
        time.sleep(2)
        T.check(
            "and closes it",
            all(int(l[1]) <= 20 for l in chunk("VELLANE")) and light("DRAW") == 0,
            chunk("VELLANE"),
        )
        k.click(E + 383, 705)
        time.sleep(1.5)
        T.check("Collapse Mode on", light("COLLAPSE") == 1)
        im = shot("collapsed")
        T.check(
            "its button is lit",
            near(im.getpixel((E + 371, 695)), BLUE, 12),
            im.getpixel((E + 371, 695)),
        )
        k.click(E + 383, 705)
        time.sleep(1.5)
        T.check("Collapse Mode off", light("COLLAPSE") == 0)
        # another region
        r.lua(
            "reaper.SelectAllMediaItems(0,false) reaper.SetMediaItemSelected(reaper.GetTrackMediaItem(reaper.GetTrack(0,0),1),true) reaper.UpdateArrange() return 1"
        )
        time.sleep(2)
        v = chunk("CFGEDITVIEW")[0]
        a = (0 - float(v[0])) * float(v[1])
        T.check("the view follows the selected region", -5 <= a <= 400, (a, v))
    return T.end()


if __name__ == "__main__":
    sys.exit(main())
