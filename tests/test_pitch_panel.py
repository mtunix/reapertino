#!/usr/bin/env python3
"""The Pitch side of the Flex panel (scripts/reapertino_panel_pitch.lua) with real mouse and keys. What comes out is read from the take: its text and the undo step.
python3 tests/test_pitch_panel.py hands      drag, fine, snap off, handles, several, rubber band, right-click menu, Escape
python3 tests/test_pitch_panel.py keys       arrows, Q, Delete, Select All, undo, what goes on to REAPER
python3 tests/test_pitch_panel.py settings   Correct, Steady, scale, the sliders of a note, typed values, Alt-click, Flex Pitch off
python3 tests/test_pitch_panel.py regions    several regions, none, MIDI, locked, chords, the switch to Time and back, removing
python3 tests/test_pitch_panel.py echo       what is refused as several notes: the button that shows its notes all the same
python3 tests/test_pitch_panel.py tabs       another project in front, while a note is dragged or the ear is busy
python3 tests/test_pitch_panel.py look [classic|dark13] [scale]   the colours, a corrected region, windows from wide to tiny. REAPERTINO_PICTURES=folder keeps the pictures"""

import math, os, re, struct, sys, time, wave
from common import *
from test_steps import picture, unlike
from test_pitch_region import two_voices, voice, NOTES, SONG, SONG_LENGTH, SCR_DIR as _

PART = (sys.argv + ["hands"])[1]
VAR = (sys.argv + [""] * 2)[2] or "dark13"
SCALE = float((sys.argv + [""] * 3)[3] or 1)
OUT = os.environ.get("REAPERTINO_PICTURES")
X0, Y0, SIDE, KEYS, EDGE = 235, 687, 250, 34, 14
# where the panel ends: before 7.68 a little outside the screen, see STRIP in common.py
RIGHT = 1920 + STRIP
INFO = """local r=reaper local it=r.GetSelectedMediaItem(0,0) or r.GetMediaItem(0,0) local tk=r.GetActiveTake(it) return (r.Undo_CanUndo2(0) or "-").."#"..r.TakeFX_GetCount(tk).."#"..select(2,r.GetSetMediaItemTakeInfo_String(tk,"P_EXT:reapertino_pitch","",false))"""


class Panel:
    def __init__(s, T, r):
        s.T, s.r = T, r
        r.close_about()
        s.k = Keys(r.d, r)
        s.len = 4.2

    def open(s):
        s.r.lua(
            'reaper.SetExtState("ReaPertino","flex_mode","pitch",true) local c=reaper.NamedCommandLookup("_RSREAPERTINO_FLEX") if reaper.GetToggleCommandState(c)~=1 then reaper.Main_OnCommand(c,0) end'
        )
        time.sleep(2)

    def region(s, more="", n=1):
        f = s.r.dir + "/voice.wav"
        if not os.path.exists(f):
            voice(f)
        s.r.lua(
            """local r=reaper while r.CountTracks(0)>0 do r.DeleteTrack(r.GetTrack(0,0)) end for i=1,%d do r.InsertTrackAtIndex(i-1,true) local t=r.GetTrack(0,i-1) r.GetSetMediaTrackInfo_String(t,"P_NAME","Voice "..i,true) r.SetTrackColor(t,r.ColorToNative(70,140,230)|0x1000000) local it=r.AddMediaItemToTrack(t) local k=r.AddTakeToMediaItem(it)
          r.SetMediaItemTake_Source(k,r.PCM_Source_CreateFromFile([[%s]])) r.SetMediaItemInfo_Value(it,"D_LENGTH",4.2) r.SetMediaItemInfo_Value(it,"B_LOOPSRC",0) r.SetMediaItemSelected(it,true) %s end r.SetOnlyTrackSelected(r.GetTrack(0,0)) r.SetEditCurPos(0,false,false) r.UpdateArrange() r.Undo_OnStateChangeEx2(0,"base",-1,-1)"""
            % (n, f, more)
        )
        time.sleep(1.4)

    def info(s):
        u, fx, t = s.r.lua(INFO).split("#", 2)
        return u, int(fx), t

    def undo(s):
        return s.info()[0]

    def notes(s):
        """[{p, to, t0, t1, vib, gain, form}] in semitones, None: untouched"""
        t = s.info()[2]
        if not t:
            return []
        o = []
        for x in t.split("|")[-1].split(","):
            q = x.split(":")
            o.append(
                {
                    k: (int(q[i]) / 1e4 if len(q) > i and q[i] else None)
                    for i, k in enumerate(("p", "to", "t0", "t1", "vib", "gain", "form"), 2)
                }
                | {"steady": int(q[10]) / 1e4 if len(q) > 10 and q[10] else None}
            )
        return o

    def set(s):
        return (
            dict(x.split("=") for x in s.info()[2].split("|")[-2].split(";")) if s.info()[2] else {}
        )

    def x(s, t):
        return int(X0 + SIDE + KEYS + EDGE + t * (RIGHT - X0 - SIDE - KEYS - 2 * EDGE) / s.len)

    def rows(
        s,
    ):  # the voice goes from 57.3 to 64.35: the view shows 57 to 65 and two more at each side, at most 22 pixels for each
        lh = 378 - 36 - 22 - 17
        h = min(22, max(9, lh / (65 - 57 + 4)))
        return Y0 + 36 + 22, h, (65 + 57) / 2 + lh / h / 2

    def y(s, p):
        a, h, top = s.rows()
        return round(a + (top - p) * h)

    def at(s, i):
        a, b, p = NOTES[i]
        return s.x((a + b) / 2 + 0.02), s.y(p)


def close(a, b, e=0.02):
    return a is not None and abs(a - b) <= e


def hands(T, r):
    p = Panel(T, r)
    k = p.k
    p.region()
    p.open()
    a, h, _ = p.rows()
    x, y = p.at(1)
    k.drag(x, y, x, y - round(2 * h))
    T.until("dragged by two: on the note", lambda: p.notes() and p.notes()[1]["to"] == 62, p.notes)
    T.check("one step, one effect", p.info()[:2] == ("ReaPertino: Move note", 1), p.info())
    T.check(
        "the others are as they were",
        all(n["to"] is None for i, n in enumerate(p.notes()) if i != 1),
        p.notes(),
    )
    k.press("cmd+z", 0.2)
    T.until("undone", lambda: p.info()[1:] == (0, ""), p.info)
    k.drag(x, y, x, y - round(1.5 * h), ("cmd",))
    T.until("Ctrl: free", lambda: p.notes() and close(p.notes()[1]["to"], 61.3, 0.12), p.notes)
    k.press("cmd+z", 0.2)
    time.sleep(0.6)
    # a handle: the note under the mouse, then the point below its middle
    b = max(7, min(20, round(h) - 1))
    low = y - b // 2 + b + 6
    k.move(x, y)
    k.seen()
    k.drag(p.x(1.05), low, p.x(1.05), low + 34)
    T.until(
        "the handle for the vibrato",
        lambda: p.notes() and p.notes()[1]["vib"] is not None and p.notes()[1]["vib"] < 0.4,
        p.notes,
    )
    T.check("named so", p.undo() == "ReaPertino: Vibrato of note", p.undo())
    k.press("cmd+z", 0.2)
    time.sleep(0.6)
    k.move(x, y)
    k.seen()
    k.drag(p.x(0.8) + 3, low, p.x(0.8) + 3, low - 40)
    T.until(
        "the handle for the loudness",
        lambda: p.notes() and close(p.notes()[1]["gain"], 5, 0.6),
        p.notes,
    )
    k.press("cmd+z", 0.2)
    time.sleep(0.6)
    up = y - b // 2 - 6
    k.move(x, y)
    k.seen()
    k.drag(p.x(1.05), up, p.x(1.05), up - 30)
    T.until(
        "the handle for fine pitch",
        lambda: p.notes() and close(p.notes()[1]["to"], 60.05, 0.06),
        p.notes,
    )
    k.press("cmd+z", 0.2)
    time.sleep(0.6)
    # several, with a rubber band around the first two
    k.drag(p.x(0.1), p.y(62.5), p.x(1.1), p.y(56.2))
    k.seen()
    x0, y0 = p.at(0)
    k.drag(x0, y0, x0, y0 - round(h))
    T.until(
        "two at once",
        lambda: p.notes() and p.notes()[0]["to"] == 58 and p.notes()[1]["to"] == 61,
        p.notes,
    )
    T.check("named so", p.undo() == "ReaPertino: Move notes", p.undo())
    k.press("cmd+z", 0.2)
    time.sleep(0.6)
    # Escape in the middle of a drag
    k.move(x, y)
    k.seen()
    k.button(1, 1)
    k.seen()
    k.move(x, y - 40)
    k.seen()
    k.press("escape")
    k.button(1, 0)
    k.seen()
    T.check("Escape takes a drag back", p.info()[2] == "", p.info())
    panel_double(k, x, y)
    k.seen()
    T.check("a double-click on an untouched note does nothing", p.info()[2] == "", p.info())


def keys(T, r):
    p = Panel(T, r)
    k = p.k
    p.region()
    p.open()
    x, y = p.at(1)
    k.click(x, y)
    T.check("a click only selects", p.info() == ("base", 0, ""), p.info())
    k.press("up")
    k.press("up")
    T.until("two up, one step", lambda: p.notes() and p.notes()[1]["to"] == 62, p.notes)
    T.check("one undo step", p.undo() == "ReaPertino: Move note", p.undo())
    k.press("cmd+z", 0.2)
    T.until("one Undo for both", lambda: p.info()[2] == "", p.info)
    # cents and semitones one right after the other, before the first is written
    for first, then, want in (
        ("shift+up", "up", 61),
        ("up", "shift+up", 61.1),
    ):
        k.press(first, seen=False)
        k.press(then, seen=False)
        T.until(
            f"{first}, then {then}: each does its own",
            lambda: p.notes() and close(p.notes()[1]["to"], want, 0.002),
            p.notes,
        )
        for _ in range(2):
            k.press("cmd+z", 0.2)
        T.until("two steps, two Undos", lambda: p.info()[1:] == (0, ""), p.info)
        k.click(x, y)
    k.press("right")
    k.press("alt+up", 0.15)
    k.press("alt+up", 0.15)
    T.until(
        "Alt: cents, on the next note",
        lambda: p.notes() and close(p.notes()[2]["to"], p.notes()[2]["p"] + 0.02, 0.002),
        p.notes,
    )
    k.press("delete")
    T.until(
        "Delete: as sung, the region stays",
        lambda: p.notes() and p.notes()[2]["to"] is None,
        p.notes,
    )
    T.check("the region is there", r.lua("return reaper.CountMediaItems(0)") == "1")
    k.press("q")
    T.until("Q corrects all", lambda: p.set().get("correct") == "100", p.info)
    k.press("q")
    T.until("Q again: off", lambda: p.set().get("correct") == "0", p.info)
    k.press("cmd+a", 0.2)
    k.press("down")
    T.until("all notes down", lambda: all(n["to"] is not None for n in p.notes()), p.notes)
    k.press("escape")
    k.press("space")
    time.sleep(0.5)
    T.check("Space plays", r.lua("return reaper.GetPlayState()") == "1")
    k.press("space")


def settings(T, r):
    p = Panel(T, r)
    k = p.k
    p.region()
    p.open()
    sx, sw = X0 + 12 + 74 + 5, 250 - 24 - 74 - 46 - 10
    h = 24
    y = Y0 + 36 + 8 + 25 + 12

    def slide(n, v, mods=()):
        k.drag(sx, round(y + n * h), sx + round(sw * v), round(y + n * h), mods)
        k.seen()

    slide(1, 0.5)
    T.until("Correct", lambda: 47 <= float(p.set().get("correct", 0)) <= 53, p.info)
    T.check("one step", p.undo() == "ReaPertino: Correct pitch", p.undo())
    T.check("the slider leaves Steady alone", p.set().get("steady") == "0", p.info())
    slide(2, 0.6)
    T.until("Steady", lambda: 57 <= float(p.set().get("steady", 0)) <= 63, p.info)
    k.click(sx + sw // 2, y + h, ("alt",))
    T.until("Alt-click: back to 0", lambda: p.set().get("correct") == "0", p.info)
    k.click(X0 + 663 - 235, Y0 + 18)
    T.until("the button", lambda: float(p.set().get("correct", 0)) > 40, p.info)
    k.click(X0 + 604 - 235, Y0 + 18)
    T.until(
        "Flex Pitch off: no effect, all is remembered",
        lambda: p.info()[1] == 0 and p.set().get("on") == "no",
        p.info,
    )
    k.click(X0 + 604 - 235, Y0 + 18)
    T.until("and on", lambda: p.info()[1] == 1 and p.set().get("on") == "yes", p.info)
    k.click(*p.at(3))
    panel_double(k, X0 + 12 + 226 - 20, y + 4 * h + 6)
    k.press("5")
    k.press("0")
    k.press("enter")
    T.until("vibrato typed", lambda: close(p.notes()[3]["vib"], 0.5), p.notes)
    T.check("Enter did not reach REAPER", r.lua("return reaper.GetPlayState()") == "0")
    # Steady for the selected note only, 0 too, and back to what all others have
    was = p.set().get("steady")
    slide(5.25, 0.8)
    T.until("Steady of one note", lambda: 75 <= (p.notes()[3].get("steady") or 0) <= 85, p.notes)
    T.check(
        "one step, the others stay",
        p.undo() == "ReaPertino: Steady notes"
        and all(n.get("steady") is None for i, n in enumerate(p.notes()) if i != 3)
        and p.set().get("steady") == was,
        (p.undo(), p.notes()),
    )
    slide(5.25, 0)
    T.until("0 for one note counts", lambda: p.notes()[3].get("steady") == 0, p.notes)
    k.click(sx + sw // 2, y + 5 * h + 6, ("alt",))
    T.until("Alt-click: as all others", lambda: p.notes()[3].get("steady") is None, p.notes)
    if OUT:
        k.click(*p.at(3))
        k.move(5, 5)
        time.sleep(0.6)
        picture(r).save(OUT + "/steady-note.png")
    # Correct brings a little Steady along, and takes it away again
    p.region()
    time.sleep(1)
    b = lambda: k.click(X0 + 663 - 235, Y0 + 18)
    b()
    T.until(
        "Correct comes with Steady 30",
        lambda: (p.set().get("correct"), p.set().get("steady")) == ("100", "30"),
        p.info,
    )
    b()
    T.until(
        "off: both", lambda: (p.set().get("correct"), p.set().get("steady")) == ("0", "0"), p.info
    )
    b()
    T.until(
        "on again", lambda: (p.set().get("correct"), p.set().get("steady")) == ("100", "30"), p.info
    )
    k.click(sx + sw // 2, y + 2 * h, ("alt",))
    T.until("Steady at 0 by hand", lambda: p.set().get("steady") == "0", p.info)
    b()
    T.until("off", lambda: p.set().get("correct") == "0", p.info)
    b()
    T.until(
        "stays at 0",
        lambda: (p.set().get("correct"), p.set().get("steady")) == ("100", "0"),
        p.info,
    )


def regions(T, r):
    p = Panel(T, r)
    k = p.k
    p.region(n=2)
    p.open()
    time.sleep(1)
    k.press("q") if k.move(*p.at(1)) else k.click(X0 + 663 - 235, Y0 + 18)
    both = 'local r=reaper local o={} for i=0,1 do o[#o+1]=select(2,r.GetSetMediaItemTakeInfo_String(r.GetActiveTake(r.GetMediaItem(0,i)),"P_EXT:reapertino_pitch","",false)):match("correct=(%d+)") or "-" end return table.concat(o," ")'
    T.until("two regions, one command", lambda: r.lua(both) == "100 100", lambda: r.lua(both))
    T.check("one step", p.undo() == "ReaPertino: Correct pitch", p.undo())
    power = both.replace("correct=(%d+)", "[|;]on=(%a+)")
    k.click(X0 + 369, Y0 + 18)
    T.until("off, both", lambda: r.lua(power) == "no no", lambda: r.lua(power))
    k.press("q", 0.15)
    T.until(
        "a new setting switches both on again",
        lambda: r.lua(power) == "yes yes",
        lambda: r.lua(power),
    )
    [(k.press("cmd+z", 0.2), time.sleep(0.7)) for _ in range(2)]
    T.until(
        "undone: as it was",
        lambda: r.lua(both) == "100 100" and r.lua(power) == "yes yes",
        lambda: (r.lua(both), r.lua(power)),
    )
    # Update is for what was changed: another region that is off stays off
    pickone = lambda *l: (
        r.lua(
            "local r=reaper r.SelectAllMediaItems(0,false) "
            + " ".join(f"r.SetMediaItemSelected(r.GetMediaItem(0,{i}),true)" for i in l)
            + " r.UpdateArrange()"
        ),
        time.sleep(1.2),
    )
    pickone(1)
    k.click(X0 + 369, Y0 + 18)
    T.until("the second one is off", lambda: r.lua(power) == "yes no", lambda: r.lua(power))
    r.lua(
        'local r=reaper r.SetMediaItemTakeInfo_Value(r.GetActiveTake(r.GetMediaItem(0,0)),"D_PITCH",1.3) r.UpdateArrange()'
    )
    pickone(0, 1)
    u = p.undo()
    k.click(1880, Y0 + 36 + 13)
    T.until("Update", lambda: p.undo() == "ReaPertino: Update Flex Pitch", lambda: (u, p.undo()))
    T.check(
        "the other one is still off",
        r.lua(power) == "yes no"
        and r.lua("return reaper.TakeFX_GetCount(reaper.GetActiveTake(reaper.GetMediaItem(0,1)))")
        == "0",
        r.lua(power),
    )
    [(k.press("cmd+z", 0.2), time.sleep(0.7)) for _ in range(2)]
    T.until("undone, both on", lambda: r.lua(power) == "yes yes", lambda: (p.undo(), r.lua(power)))
    k.click(514, Y0 + 18)
    time.sleep(1.5)
    k.click(560, Y0 + 18)
    time.sleep(1)
    T.check("Time and back changes nothing", p.undo() == "ReaPertino: Correct pitch", p.undo())
    p.region('r.SetMediaItemInfo_Value(it,"C_LOCK",1)')
    k.click(X0 + 663 - 235, Y0 + 18)
    k.seen()
    T.check("locked: nothing happens", p.info() == ("base", 0, ""), p.info())
    p.region('r.SetMediaItemInfo_Value(it,"D_POSITION",300)')
    r.lua("reaper.SelectAllMediaItems(0,false)")
    time.sleep(0.8)
    k.click(X0 + 663 - 235, Y0 + 18)
    T.check("no region: nothing to click", p.undo() == "base", p.undo())
    # two singers in one stereo file, and a region plays one of them (Mono left, Mono right)
    other = two_voices(r.dir + "/two.wav")
    p.region(
        f'r.SetMediaItemTake_Source(k,r.PCM_Source_CreateFromFile([[{r.dir}/two.wav]])) r.SetMediaItemTakeInfo_Value(k,"I_CHANMODE",3)'
    )
    sung = lambda: [round(n["p"], 1) for n in p.notes()]
    k.click(X0 + 663 - 235, Y0 + 18)
    T.until(
        "a region that plays the left side: only its singer",
        lambda: sung() == [round(n[2], 1) for n in NOTES],
        sung,
    )
    r.lua(
        'local r=reaper r.Undo_DoUndo2(0) r.SetMediaItemTakeInfo_Value(r.GetActiveTake(r.GetMediaItem(0,0)),"I_CHANMODE",4) r.UpdateArrange()'
    )
    time.sleep(2)
    k.click(X0 + 663 - 235, Y0 + 18)
    T.until(
        "the other side is chosen while the panel is open: only the other singer",
        lambda: sung() == [n[2] for n in other],
        sung,
    )
    # the edge is pulled out while the panel is open, but not so far that the ear has to hear more
    song = voice(r.dir + "/song.wav", SONG, SONG_LENGTH)
    p.region(
        f'r.SetMediaItemTake_Source(k,r.PCM_Source_CreateFromFile([[{song}]])) r.SetMediaItemInfo_Value(it,"D_LENGTH",2.1)'
    )

    def shift(time):
        return float(
            r.lua(
                f"local r=reaper local e=r.TakeFX_GetEnvelope(r.GetActiveTake(r.GetMediaItem(0,0)),0,0,false) return e and select(2,r.Envelope_Evaluate(e,{time},0,0)) or 0"
            )
        )

    def pull(length):
        r.lua(
            f'local r=reaper r.Undo_BeginBlock() r.SetMediaItemInfo_Value(r.GetMediaItem(0,0),"D_LENGTH",{length}) r.UpdateArrange() r.Undo_EndBlock("Longer",-1)'
        )
        time.sleep(1.2)

    k.click(X0 + 663 - 235, Y0 + 18)
    T.until("a part of a song, corrected", lambda: abs(shift(0.6) + 0.3) < 0.02, lambda: shift(0.6))
    pull(3.95)
    k.click(X0 + 663 - 235, Y0 + 18)
    T.until("pulled out, then Correct off", lambda: shift(0.6) == 0, lambda: shift(0.6))
    k.click(X0 + 663 - 235, Y0 + 18)
    T.until("... and on again", lambda: abs(shift(0.6) + 0.3) < 0.02, lambda: shift(0.6))
    pull(5.9)
    T.until(
        "pulled out once more: the notes that were not heard before are corrected too",
        lambda: abs(shift(5.1) - 0.3) < 0.02,
        lambda: shift(5.1),
    )


def echo(T, r):
    """speech in a room that rings sounds like several notes and is refused, but the user may say that it is one voice"""
    import random
    from test_pitch_ear import N, room, sing, write, SR as sr

    p = Panel(T, r)
    k = p.k
    p.region()
    R = random.Random(3)
    f = r.dir + "/ringing.wav"
    x = sing(
        [
            N(
                56 + R.uniform(-2, 2),
                R.choice((0.12, 0.16, 0.2)),
                R.choice((None, "t", "s", "n")),
                drift=(R.uniform(-1, 2), R.uniform(-3, 0)),
                glide=0.08,
            )
            for _ in range(24)
        ],
        seed=4,
        jitter=15,
        breath=0.2,
    )[0]
    write(f, [room(x, sr, 0.8, 0.8)])
    r.lua(
        'local r=reaper local it=r.GetMediaItem(0,0) r.SetMediaItemTake_Source(r.GetActiveTake(it),r.PCM_Source_CreateFromFile([[%s]])) r.SetMediaItemInfo_Value(it,"D_LENGTH",%.3f) r.UpdateArrange() r.Undo_OnStateChangeEx2(0,"base",-1,-1)'
        % (f, len(x) / sr)
    )
    p.open()
    time.sleep(2.5)
    shot = lambda n: OUT and (k.move(5, 5), time.sleep(0.5), picture(r).save(f"{OUT}/{n}.png"))
    correct = lambda: k.click(X0 + 663 - 235, Y0 + 18)
    shot("echo-refused")
    correct()
    time.sleep(0.5)
    T.check("several notes: Correct does nothing", p.info() == ("base", 0, ""), p.info())
    k.click(1077, Y0 + 259)
    time.sleep(2)
    T.check("to look at them changes nothing", p.info() == ("base", 0, ""), p.info())
    shot("echo-shown")
    correct()
    T.until(
        "its notes are there and can be corrected",
        lambda: p.undo() == "ReaPertino: Correct pitch" and len(p.notes()) > 8,
        p.info,
    )
    r.lua("reaper.SelectAllMediaItems(0,false) reaper.UpdateArrange()")
    time.sleep(1)
    r.lua("reaper.SetMediaItemSelected(reaper.GetMediaItem(0,0),true) reaper.UpdateArrange()")
    time.sleep(1.5)
    n = len(p.notes())
    correct()
    T.until(
        "who has notes is not refused again",
        lambda: "correct=0" in p.info()[2] and len(p.notes()) == n,
        p.info,
    )


def tabs(T, r):
    """another project comes to the front, in the middle of work too"""
    p = Panel(T, r)
    k = p.k
    cmd = lambda c: (r.lua(f"reaper.Main_OnCommand({c},0)"), time.sleep(0.8))
    tab = lambda i: (
        r.lua(f'local r=reaper r.SelectProjectInstance(r.EnumProjects({i},""))'),
        time.sleep(1.2),
    )
    r.lua('reaper.SetExtState("ReaPertino","flex_mode","time",true)')
    p.region()
    r.lua(
        'local c=reaper.NamedCommandLookup("_RSREAPERTINO_FLEX") if reaper.GetToggleCommandState(c)~=1 then reaper.Main_OnCommand(c,0) end'
    )
    time.sleep(2)
    k.click(X0 + 325, Y0 + 18)
    time.sleep(2)
    T.check(
        "Pitch, by the switch",
        r.lua('return reaper.GetExtState("ReaPertino","flex_mode")') == "pitch",
    )
    cmd(40859)
    p.region()
    time.sleep(2.5)
    a, h, _ = p.rows()
    x, y = p.at(1)
    k.drag(x, y, x, y - round(2 * h))
    T.until(
        "a second project: a dragged note is written there",
        lambda: p.notes() and p.notes()[1]["to"] == 62,
        p.notes,
    )
    tab(0)
    T.check("the first one is as it was", p.info()[2] == "", p.info())
    x, y = p.at(1)
    k.click(x, y)
    k.press("up", 0.15)
    tab(1)
    T.check(
        "a key just before the change: not in the second one", p.notes()[1]["to"] == 62, p.notes()
    )
    tab(0)
    T.until("but in the first", lambda: p.notes() and p.notes()[1]["to"] == 61, p.notes)
    panel_double(k, X0 + 12 + 226 - 20, Y0 + 81 + 24)
    k.press("5")
    k.press("0")
    tab(1)
    T.check("typed, no Enter, another project: not there", p.set().get("correct") == "0", p.set())
    tab(0)
    T.until("but where it was typed", lambda: p.set().get("correct") == "50", p.set)
    k.press("cmd+z", 0.2)
    time.sleep(0.8)
    # away while it listens to a long file, and back
    q = f"{r.dir}/round.wav"
    if not os.path.exists(q):
        with wave.open(r.dir + "/voice.wav") as w:
            f, d = w.getparams(), w.readframes(w.getnframes())
        with wave.open(q, "wb") as w:
            w.setparams(f)
            [w.writeframes(d) for _ in range(60)]
    r.lua(
        f'local r=reaper local it=r.GetMediaItem(0,0) r.SetMediaItemTake_Source(r.GetActiveTake(it),r.PCM_Source_CreateFromFile([[{q}]])) r.SetMediaItemInfo_Value(it,"D_LENGTH",250) r.UpdateArrange()'
    )
    time.sleep(0.9)
    tab(1)
    tab(0)
    k.click(1500, 1000)
    k.press("q", 0.15)
    T.until(
        "it listens on and corrects all",
        lambda: len(p.notes()) > 300 and p.set().get("correct") == "100",
        lambda: (len(p.notes()), p.set()),
        60,
    )
    f = r.lua('return reaper.GetExtState("ReaPertinoLive","panel_flex_fault")')
    T.check("no error in the panel", not f, f[:400])


def look(T, r):
    p = Panel(T, r)
    k = p.k
    tag = f"{VAR}-{round(SCALE * 100)}"
    S = lambda v: round(v * SCALE)
    toggle = lambda: r.lua(
        'reaper.Main_OnCommand(reaper.NamedCommandLookup("_RSREAPERTINO_FLEX"),0)'
    )
    shown = lambda: (
        r.lua(
            'return reaper.GetToggleCommandState(reaper.NamedCommandLookup("_RSREAPERTINO_FLEX"))'
        )
        == "1"
    )

    def shot(name):
        k.move(5, 5)
        time.sleep(0.5)
        i = picture(r)
        OUT and i.save(f"{OUT}/{tag}-{name}.png")
        return i

    p.region()
    p.open()
    time.sleep(1)
    a = shot("sung")
    k.click(1500, 1000)
    k.press("q")
    T.until("corrected", lambda: p.set().get("correct") == "100", p.info)
    b = shot("corrected")
    T.check("one sees that it is corrected", unlike(a, b) > 1000, unlike(a, b))
    for w, h in ((1500, 420), (900, 300), (620, 260), (420, 220), (300, 160)):
        toggle()
        T.until("closed", lambda: not shown())
        r.lua(f'reaper.SetExtState("ReaPertino","place_flex","0 {S(w)} {S(h)} 100 100",true)')
        toggle()
        T.until(
            f"a window of {w} x {h}",
            lambda: shown() and "'Flex'" in str(r.windows()),
            lambda: r.windows(),
            15,
        )
        time.sleep(1.2)
        i = shot(str(w)).crop((100, 100, min(1920, 100 + S(w)), min(1080, 100 + S(h))))
        c = len(i.getcolors(1 << 24))
        T.check(f"{w} x {h} shows something", c > 60, c)
    f = r.lua('return reaper.GetExtState("ReaPertinoLive","panel_flex_fault")')
    T.check("no error in the panel", not f, f[:400])


if __name__ == "__main__":
    T = Report("pitch panel " + PART)
    if PART == "look":
        with installed(
            variant=VAR, ini={"dockheight": round(398 * SCALE)}, scale=SCALE if SCALE != 1 else None
        ) as r:
            look(T, r)
        sys.exit(T.end())
    with installed(ini={"dockheight": 398}) as r:
        {
            "hands": hands,
            "keys": keys,
            "settings": settings,
            "regions": regions,
            "echo": echo,
            "tabs": tabs,
        }[PART](T, r)
    sys.exit(T.end())
