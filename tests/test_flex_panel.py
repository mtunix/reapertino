#!/usr/bin/env python3
"""The window of Flex (scripts/reapertino_panel_flex.lua) with real mouse and keys. What comes out is read from the project: stretch markers, undo steps, and the times
at which the hits are heard after REAPER has stretched the region.
  python3 tests/test_flex_panel.py hands [classic]     lines: drag, snap, fine, several, add, remove, reset, cancel, the ruler, zoom
  python3 tests/test_flex_panel.py settings [classic]  quantize, every slider, typed values, A/B, preview while dragging
  python3 tests/test_flex_panel.py keys                arrows, nudge, Delete, Q, Escape, what goes on to REAPER
  python3 tests/test_flex_panel.py menus               every entry of the menus with its effect
  python3 tests/test_flex_panel.py regions             several and grouped regions, loops, MIDI, locked, frozen, missing, no region
  python3 tests/test_flex_panel.py others              what other hands do meanwhile: markers, trimming, moving, deleting, undo, project tabs
  python3 tests/test_flex_panel.py clicks              clicks and drags between the lines, the lane that is heard, commands that come together with a new selection
  python3 tests/test_flex_panel.py long                recordings of minutes: listening, the view from far away, the colours
  python3 tests/test_flex_panel.py several [classic]   many regions selected, not together: one command for all, one of them shown
  python3 tests/test_flex_panel.py along               regions that were flexed together come in by themselves; locks
  python3 tests/test_flex_panel.py fits                the grid that would fit better, no grid at all, very long stretches
  python3 tests/test_flex_panel.py feel                a snare that is always late: Keep the feel, the numbers, the picture, second attacks beside a hit
  python3 tests/test_flex_panel.py players             the microphones of one player stay together, another player is flexed alone; Flex Separately, Flex Together
  python3 tests/test_flex_panel.py tabs                two versions of a song in two tabs or one after the other in one, while a command waits for the ear
  python3 tests/test_flex_panel.py cost                a long recording: listening, at rest, playing, dragging
  python3 tests/test_flex_panel.py look [classic] [1.5]     what is seen agrees with what is heard, sizes from wide to narrow
  python3 tests/test_flex_panel.py notes               a voice that sings from note to note without a break gets a point where each note begins
  python3 tests/test_flex_panel.py playing             the playhead, Catch, a change while it plays"""

import math, re, struct, wave
from collections import Counter
from common import *
from test_steps import MENU, picture, unlike

PART = (sys.argv + ["hands"])[1]
VAR = (sys.argv + [""] * 2)[2] or "dark13"
SCALE = float((sys.argv + [""] * 3)[3] or 1)
OUT = os.environ.get("REAPERTINO_PICTURES")
# the panel in the docker at 1920x1080, with the inspector of the track open
X0, Y0 = 235, 687
# where the panel ends: before 7.68 a little outside the screen, see STRIP in common.py
RIGHT = 1920 + STRIP
# the settings at the left, the space beside the region
SIDE, EDGE = 250, 14
POS, LEN = 2, 4  # the region: two bars at 120
# ms: how far the hits on the eighths are off. The first eighth has no hit, the region begins there
OFF = [20, -15, 4, 0, 30, -25, 8, -12, 18, -6, 24, -32, 3, 14, -20]
HITS = [0.25 * (i + 1) + o / 1000 for i, o in enumerate(OFF)]  # seconds in the file
# ms: a hit this close to its line stays
ENGINE = open(ROOT + "/scripts/reapertino_flex_engine.lua").read()
SETTINGS = open(ROOT + "/scripts/reapertino_flex_memory.lua").read()
LEAVE = int(re.search(r"function memory.defaults\(\).*?leave = (\d+)", SETTINGS, re.S)[1])


def clicks(path, times, dur, sr=48000, ch=1, amp=0.8):
    d = [0.0] * int(dur * sr)
    for k, t in enumerate(times):
        a = round(t * sr)
        for i in range(int(0.03 * sr)):
            if a + i < len(d):
                d[a + i] += (
                    amp
                    * math.exp(-i / (0.004 * sr))
                    * math.sin(2 * math.pi * (1500 + 90 * (k % 16)) * i / sr)
                )
    w = wave.open(path, "wb")
    w.setnchannels(ch)
    w.setsampwidth(2)
    w.setframerate(sr)
    w.writeframes(b"".join(struct.pack("<h", int(max(-1, min(1, x)) * 32000)) * ch for x in d))
    w.close()
    return path


LUA = """local r=reaper local function T(i) return r.GetTrack(0,i-1) end local function I(i) return r.GetMediaItem(0,i-1) end local function K(i) return r.GetActiveTake(I(i)) end
local function clear() while r.CountTracks(0)>0 do r.DeleteTrack(r.GetTrack(0,0)) end end
local function add(f,pos,len,name) local n=r.CountTracks(0) r.InsertTrackAtIndex(n,true) local t=r.GetTrack(0,n) r.GetSetMediaTrackInfo_String(t,"P_NAME",name or "Drums",true) local it=r.AddMediaItemToTrack(t) local k=r.AddTakeToMediaItem(it)
 r.SetMediaItemTake_Source(k,r.PCM_Source_CreateFromFile(f)) r.GetSetMediaItemTakeInfo_String(k,"P_NAME",name or "Drums",true) for a,v in pairs{D_POSITION=pos,D_LENGTH=len,B_LOOPSRC=0,D_FADEINLEN=0,D_FADEOUTLEN=0,D_FADEINLEN_AUTO=0,D_FADEOUTLEN_AUTO=0} do r.SetMediaItemInfo_Value(it,a,v) end return it,k end
local function done() r.SelectAllMediaItems(0,true) if T(1) then r.SetOnlyTrackSelected(T(1)) end r.SetEditCurPos(0,false,false) r.UpdateArrange() r.Undo_OnStateChangeEx2(0,"base",-1,-1) end
local function marks(k) local o={} for i=0,r.GetTakeNumStretchMarkers(k)-1 do local _,p,s=r.GetTakeStretchMarker(k,i) o[#o+1]=string.format("%.6f %.6f",p,s) end return table.concat(o,"|") end
local function heard(i) local it,k=I(i),K(i) local a=r.CreateTakeAudioAccessor(k) local n=math.floor(r.GetMediaItemInfo_Value(it,"D_LENGTH")*48000) local b=r.new_array(4800) local o,quiet={},0
 for p=0,n-1,4800 do b.clear() r.GetAudioAccessorSamples(a,48000,1,p/48000,4800,b) local t=b.table() for i=1,4800 do if math.abs(t[i])>.1 then if p+i-quiet>1500 then o[#o+1]=string.format("%.4f",(p+i)/48000) end quiet=p+i end end end r.DestroyAudioAccessor(a) return table.concat(o," ") end
"""


def near(a, b, by=0.0025):
    return len(a) == len(b) and all(abs(x - y) <= by for x, y in zip(a, b))


class Panel:
    def __init__(s, T, r):
        s.T, s.r = T, r
        r.close_about()
        s.k = Keys(r.d, r)
        r.xkey("focus:REAPER v7")

    def L(s, c, **k):
        return s.r.lua(LUA + c, **k)

    def region(s, times=HITS, pos=POS, len=LEN, more="", **k):
        """one region with clicks at these seconds of its file"""
        f = clicks(
            s.r.dir + f"/c{abs(hash((tuple(times), len))) % 10**9}.wav", times, len + 0.05, **k
        )
        s.L(f"clear() add([[{f}]],{pos},{len}) {more} done()")
        s.pos, s.len = pos, len
        time.sleep(0.6)
        return f

    def open(s):
        s.toggle()
        s.T.until("the panel opens", s.shown, timeout=15)
        time.sleep(1.2)

    def toggle(s):
        s.L('r.Main_OnCommand(r.NamedCommandLookup("_RSREAPERTINO_FLEX"),0)')

    def shown(s):
        return (
            s.L('return r.GetToggleCommandState(r.NamedCommandLookup("_RSREAPERTINO_FLEX"))') == "1"
        )

    def pps(s):
        return (RIGHT - X0 - SIDE - 2 * EDGE) / s.len

    # a time of the project on the screen, when the whole region is shown
    def x(s, t):
        return X0 + SIDE + EDGE + (t - s.pos) * s.pps()

    def y(s, f=0.5):
        return Y0 + 72 + int(280 * f)

    def twice(s, x, y, to=None):
        """a double-click; the second press goes on to "to", without snap"""
        k = s.k
        k.move(x, y)
        time.sleep(0.5)
        k.seen()
        k.button(1, 1)
        time.sleep(0.01)
        k.seen(1)
        k.button(1, 0)
        time.sleep(0.01)
        k.seen(1)
        k.button(1, 1)
        k.seen()
        if to:
            k.raw("Control_L", 1)
            [(k.move(x + (to - x) * i / 10, y), time.sleep(0.03)) for i in range(1, 11)]
            k.seen()
        k.button(1, 0)
        k.raw("Control_L", 0)
        k.seen()

    def undo(s):
        return s.L("return tostring(r.Undo_CanUndo2(0))").replace("ReaPertino: ", "")

    def marks(s, i=1):
        return [tuple(map(float, q.split())) for q in s.L(f"return marks(K({i}))").split("|") if q]

    def at(s, src, i=1):
        """where this second of the file stands, in the region, when it is held: by a marker on it, or by two around it that leave its attack at its own speed"""
        m = s.marks(i)
        q = [p + src - x for p, x in m if abs(x - src) < 0.0025] or [
            p + src - a
            for (p, a), (q_, b) in zip(m, m[1:])
            if a <= src <= b and abs(q_ - p - b + a) < 2e-6
        ]
        return round(q[0], 4 if abs(q[0] - round(q[0], 4)) < 4e-5 else 6) if q else None

    def places(s, src, i=1):
        """where the markers put these seconds of the file, in the region. Between far markers REAPER itself is up to 10 ms off in what is heard"""
        m = s.marks(i)
        return [
            next(
                (
                    p + (x - a) * (q - p) / (b - a)
                    for (p, a), (q, b) in zip(m, m[1:])
                    if a <= x <= b
                ),
                x,
            )
            for x in src
        ]

    def moved(s, src, i=1):
        """how far this second of the file is moved, in ms"""
        m = s.marks(i)
        q = [p - x for p, x in m if abs(x - src) < 0.0025] or [
            p - a
            for (p, a), (q_, b) in zip(m, m[1:])
            if a <= src <= b and abs(q_ - p - b + a) < 2e-6
        ]
        return round(q[0] * 1000, 2) if q else None

    def heard(s, i=1):
        return [float(v) for v in s.L(f"return heard({i})").split()]

    def one(s, what, name, before="base"):
        """exactly one undo step since "before", and undo and redo go there and back"""
        T = s.T
        T.until(f'{what}: one undo step "{name}"', lambda: s.undo() == name, s.undo)
        m = s.marks()
        s.L("r.Undo_DoUndo2(0)")
        T.until(f"{what}: undo goes one step back", lambda: s.undo() == before, s.undo)
        s.L("r.Undo_DoRedo2(0)")
        T.until(f"{what}: redo", lambda: s.marks() == m, lambda: (s.marks(), m))
        time.sleep(0.3)

    def clean(s):
        s.T.check(
            "no error in the panel",
            not s.L('return r.GetExtState("ReaPertinoLive","panel_flex_fault")') and s.shown(),
            s.L('return r.GetExtState("ReaPertinoLive","panel_flex_fault")')[:500],
        )

    # the settings: rows of 24 pixels, a slider of 96
    ROW = {
        k: i
        for i, k in enumerate(
            ["quantize", "strength", "leave"]
            + ["feel"] * ("function F.feel" in ENGINE)
            + ["swing", "sense", "sound"]
        )
    }
    LIMIT = dict(strength=(0, 100), leave=(0, 60), swing=(50, 75), sense=(0, 100))

    def row(s, k):
        return Y0 + 81 + 24 * s.ROW[k]

    def knob(s, k, v):
        a, b = s.LIMIT[k]
        return X0 + 91 + 96 * (v - a) / (b - a)

    def slide(s, k, a, b):
        s.k.drag(s.knob(k, a), s.row(k), s.knob(k, b), s.row(k))

    def type(s, k, text):
        panel_double(s.k, X0 + 215, s.row(k))
        [s.k.press(c) for c in text]
        s.k.press("enter")

    def setting(s, k, i=1):
        t = s.L(
            f'return select(2,r.GetSetMediaItemTakeInfo_String(K({i}),"P_EXT:reapertino_flex","",false))'
        )
        m = re.search(rf"\b{k}=([^;|]*)", t)
        return m[1] if m else None

    def words(s):
        """all that is written in the panel now, with its colour. Only after lab_(True)"""
        s.k.move(5, 5)
        time.sleep(0.3)
        s.L('r.SetExtState("ReaPertinoTest","words","\\n",false)')
        s.k.move(X0 + 30, Y0 + 18)
        time.sleep(0.35)
        s.k.move(5, 5)
        time.sleep(0.35)
        t = s.L(
            'local w=r.GetExtState("ReaPertinoTest","words") r.SetExtState("ReaPertinoTest","words","",false) return w'
        )
        return {
            a: tuple(map(int, b.split()))
            for a, b in (q.split("\t") for q in t.split("\n") if "\t" in q)
        }

    def tip(s, x, y):
        """the text the panel has for the tooltip there. Only after lab_(True)"""
        s.k.move(5, 5)
        time.sleep(0.3)
        s.L('r.SetExtState("ReaPertinoTest","tip","",false)')
        s.k.move(x, y)
        time.sleep(1.5)
        t = s.L('return r.GetExtState("ReaPertinoTest","tip")')
        s.k.move(5, 5)
        return t

    def hold(s, on):
        """it stops listening until hold(False). For all that is tested "while it listens": a fast machine has heard minutes before the test has pressed a button"""
        s.L(f'r.SetExtState("ReaPertinoTest","hold","{"yes" if on else ""}",false)')

    def quantize(s):
        s.k.click(X0 + 430, Y0 + 18)

    def power(s):
        s.k.click(X0 + 369, Y0 + 18)


def lab_(menu=False):
    r = installed(variant=VAR, ini={"dockheight": 398})
    # for Panel.hold()
    f = r.dir + "/" + SCR_DIR + "/reapertino_panel_flex.lua"
    t = open(f).read()
    line = "local function share()"
    assert t.count(line) == 1
    at = t.index("\n", t.index(line))
    open(f, "w").write(
        t[:at]
        + '\n  if r.GetExtState("ReaPertinoTest", "hold") == "yes" then return 0 end'
        + t[at:]
    )
    # a menu does not open but takes the entry the test has named
    if menu:
        f = r.dir + "/" + SCR_DIR + "/reapertino_ui.lua"
        t = open(f).read()
        line = "  local tw = U.width(s, size)\n  font(size)\n  set(c, alpha)\n"
        assert t.count("gfx.showmenu(s)") == 1 and t.count(line) == 1
        # for Panel.words()
        t = t.replace(
            line,
            line
            + '  local W_ = r.GetExtState("ReaPertinoTest", "words"); if W_ ~= "" then r.SetExtState("ReaPertinoTest", "words", W_ .. s .. "\\t" .. string.format("%.0f %.0f %.0f", c[1], c[2], c[3]) .. "\\n", false) end\n',
        )
        open(f, "w").write(
            t.replace("gfx.showmenu(s)", "TESTMENU(s)")
            .replace("local r = reaper\n", "local r = reaper\n" + MENU, 1)
            .replace(
                "function U.tip(id, text)\n",
                'function U.tip(id, text) r.SetExtState("ReaPertinoTest","tip",text,false)\n',
                1,
            )
        )
        # the engine's opinion can be made up: ReaPertinoTest/fit = "loose=1 shift=-25", laid over what F.fit says
        f = r.dir + "/" + SCR_DIR + "/reapertino_flex_engine.lua"
        t = open(f).read()
        assert t.rstrip().endswith("return F")
        open(f, "w").write(
            t.rstrip()[: -len("return F")]
            + """
local r=reaper
local fit_=F.fit function F.fit(d,p) local a,s=fit_(d,p),r.GetExtState("ReaPertinoTest","fit") if s=="" then return a end local o={} for k,v in pairs(a) do o[k]=v end for k,v in s:gmatch("(%w+)=(%S+)") do if v=="no" then o[k]=nil else o[k]=tonumber(v) or v end end return o end
-- and how it sorts three regions that nobody flexed yet. ReaPertinoTest/parts = split: 1 and 2 are one player, 3 another one; maybe: it is in doubt; slow: split, but it takes five seconds to know
local parts_,since=F.parts,setmetatable({},{__mode="k"}) function F.parts(s,h,sec) local how=r.GetExtState("ReaPertinoTest","parts") if how=="" or #s~=3 or not h[1] then return parts_(s,h,sec) end
 for _,it in ipairs(s) do if select(2,r.GetSetMediaItemInfo_String(it,"P_EXT:reapertino_flex_take","",false))~="" or r.GetTakeNumStretchMarkers(r.GetActiveTake(it))>0 then return parts_(s,h,sec) end end
 since[s]=since[s] or r.time_precise() if how=="slow" and sec and r.time_precise()-since[s]<5 then return nil,.5 end
 local two={{s[1],s[2],added={},whole=s},{s[3],added={},whole=s}} s.maybe=nil if how=="maybe" then s.maybe=two return {s} end return two end
F.shift=F.shift or function(l,s) for _,it in ipairs(l) do r.SetMediaItemInfo_Value(it,"D_POSITION",r.GetMediaItemInfo_Value(it,"D_POSITION")-s/1000) end return true end
return F
"""
        )
    return r


def hands(T):
    with lab_() as r:
        p = Panel(T, r)
        k = p.k
        p.region()
        p.open()
        T.check(
            "looking changes nothing: no undo step, no markers",
            p.undo() == "base" and not p.marks(),
            p.undo(),
        )
        T.check(
            "the test hears the hits where the file has them",
            near(p.heard(), HITS, 0.001),
            p.heard(),
        )
        # hit i from 0
        X = lambda i, ms=0: p.x(POS + HITS[i] + ms / 1000)
        ms = lambda px_: px_ / p.pps() * 1000
        # with snap: 20 ms late, dragged to the line at .25
        k.drag(X(0), p.y(), X(0, -17), p.y())
        T.until("a line dragged near the grid jumps on it", lambda: p.at(HITS[0]) == 0.25, p.marks)
        T.check(
            "that hit is heard on the beat, the others where they were",
            near(p.heard(), [0.25] + HITS[1:]),
            p.heard(),
        )
        p.one("drag", "Move hit")
        T.check("the edges are held", p.marks()[0] == (0, 0) and p.marks()[-1] == (4, 4), p.marks())
        # without snap: exactly as far as the mouse
        k.drag(X(4), p.y(), X(4) - 9, p.y(), ("cmd",))
        T.until(
            "Ctrl: as far as the mouse goes, no snapping",
            lambda: abs((p.at(HITS[4]) or 9) - (HITS[4] - ms(9) / 1000)) < 0.0006,
            lambda: (p.at(HITS[4]), HITS[4] - ms(9) / 1000),
        )
        p.one("free", "Move hit", "Move hit")
        k.drag(X(8), p.y(), X(8) - 60, p.y(), ("shift",))
        T.until(
            "Shift: a tenth of the way",
            lambda: abs((p.at(HITS[8]) or 9) - (HITS[8] - ms(6) / 1000)) < 0.0006,
            lambda: (p.at(HITS[8]), HITS[8] - ms(6) / 1000),
        )
        # a limit
        k.drag(X(12), p.y(), X(13) + 80, p.y(), ("cmd",))
        T.until(
            "a hit cannot pass its neighbour: 10 ms stay between them",
            lambda: p.at(HITS[12]) and 0.0098 < HITS[13] - p.at(HITS[12]) < 0.0999,
            lambda: (p.at(HITS[12]), HITS[13]),
        )
        k.press("cmd+z")
        T.until(
            "Ctrl+Z: REAPER undoes it",
            lambda: p.at(HITS[12]) is None or abs(p.at(HITS[12]) - HITS[12]) < 1e-4,
            p.marks,
        )
        # back to automatic
        a = p.at(HITS[4])
        panel_double(k, p.x(POS + a), p.y())
        T.until(
            "a double-click brings the hit back",
            lambda: p.at(HITS[4]) is None or abs(p.at(HITS[4]) - HITS[4]) < 1e-4,
            lambda: p.at(HITS[4]),
        )
        T.check("it is one step", p.undo() == "Reset hit", p.undo())
        k.click(p.x(POS + p.at(HITS[8])), p.y(), ("alt",))
        T.until(
            "so does Alt-click",
            lambda: p.at(HITS[8]) is None or abs(p.at(HITS[8]) - HITS[8]) < 1e-4,
            lambda: p.at(HITS[8]),
        )
        k.click(p.x(POS + 0.25), p.y(), ("alt",))
        T.until(
            "and when nothing is moved any more there are no markers left",
            lambda: not p.marks(),
            p.marks,
        )
        T.check("all hits are heard where they were", near(p.heard(), HITS, 0.001), p.heard())
        # a click is no drag
        p.region()
        k.click(X(3), p.y())
        time.sleep(0.5)
        T.check("a click on a line only selects it", p.undo() == "base" and not p.marks(), p.undo())
        # a point of one's own
        x = int(p.x(POS + 1.1))
        at = (x - X0 - SIDE - EDGE) / p.pps()
        p.twice(x, p.y(), x + 20)
        T.until(
            "a double-click beside the lines sets a point, dragged at once it moves",
            lambda: p.at(at) and abs(p.at(at) - at - ms(20) / 1000) < 0.0006,
            lambda: (at, p.marks()),
        )
        p.one("own point", "Add flex point")
        T.check("its neighbours stay", near(p.heard(), HITS), p.heard())
        k.move(x + 20, p.y())
        panel_double(k, x + 20, p.y())
        T.until("a double-click takes it away again", lambda: not p.marks(), p.marks)
        T.check("one step", p.undo() == "Remove flex point", p.undo())
        # several together
        p.region()
        k.drag(p.x(POS + 0.9), p.y(0.3), p.x(POS + 1.9), p.y(0.6), ("shift",))
        time.sleep(0.3)
        T.check(
            "choosing with a frame writes nothing", p.undo() == "base" and not p.marks(), p.undo()
        )
        k.drag(X(4), p.y(), X(4) + 12, p.y(), ("cmd",))
        want = [h + (ms(12) / 1000 if 0.9 < h < 1.9 else 0) for h in HITS]
        T.until(
            "the chosen hits (4 of them) move together, the others stay",
            lambda: near(p.heard(), want),
            lambda: (p.heard(), want),
        )
        p.one("several", "Move hits")
        p.region()
        k.click(X(2), p.y())
        k.click(X(6), p.y(), ("shift",))
        k.drag(X(6), p.y(), X(6) + 15, p.y(), ("cmd",))
        want = [h + (ms(15) / 1000 if i in (2, 6) else 0) for i, h in enumerate(HITS)]
        T.until(
            "Shift-click adds a hit to the chosen ones",
            lambda: near(p.heard(), want),
            lambda: (p.heard(), want),
        )
        # the dashed line where a hit was
        p.region()
        k.drag(X(4), p.y(), X(4) + 45, p.y(), ("cmd",))
        T.until(
            "a hit is 45 pixels away from its old place",
            lambda: p.moved(HITS[4]) and abs(p.moved(HITS[4]) - ms(45)) < 1,
            p.marks,
        )
        k.drag(X(9), p.y(), X(9) + 30, p.y(), ("cmd",))
        T.until("another one too", lambda: p.moved(HITS[9]), p.marks)
        k.move(5, 5)
        panel_double(k, X(4) + 1, p.y())
        T.until(
            "a double-click on the dashed line of the old place brings the hit back",
            lambda: p.undo() == "Reset hit" and not p.moved(HITS[4]),
            lambda: (p.undo(), p.marks()),
        )
        T.check("only that one", abs(p.moved(HITS[9]) or 0) > 20, p.marks())
        k.click(X(9), p.y(), ("alt",))
        T.until("Alt-click there does the same", lambda: not p.marks(), p.marks)
        p.region()
        p.quantize()
        T.until("quantized", lambda: p.at(HITS[4]) == 1.25, p.marks)
        k.move(5, 5)
        panel_double(k, X(4), p.y())
        time.sleep(0.6)
        T.check(
            "where a quantized hit was a double-click adds no point",
            p.undo() == "Quantize audio" and p.at(HITS[4]) == 1.25,
            p.undo(),
        )
        # Escape in the middle
        p.region()
        for what, x in (("a drag", X(5)), ("a new point", p.x(POS + 1.12))):
            k.move(x, p.y())
            time.sleep(0.6)
            k.seen()
            if what == "a new point":
                k.button(1, 1)
                time.sleep(0.01)
                k.seen(1)
                k.button(1, 0)
                time.sleep(0.01)
                k.seen(1)
            k.button(1, 1)
            k.seen()
            [(k.move(x + d, p.y()), time.sleep(0.04)) for d in range(3, 40, 4)]
            k.seen()
            T.check(
                f"{what}: while it lasts nothing is written",
                p.undo() == "base" and not p.marks(),
                p.undo(),
            )
            k.press("escape")
            k.move(x + 60, p.y())
            k.seen()
            k.button(1, 0)
            time.sleep(0.5)
            T.check(
                f"{what}: Escape drops it",
                p.undo() == "base" and not p.marks(),
                (p.undo(), p.marks()),
            )
        # the ruler, the view
        k.click(p.x(POS + 1.504), Y0 + 36 + 10)
        T.until(
            "a click into the ruler sets the playhead, on the grid",
            lambda: abs(float(p.L("return r.GetCursorPosition()")) - 3.5) < 1e-6,
            lambda: p.L("return r.GetCursorPosition()"),
        )
        T.check("that is no undo step", p.undo() == "base", p.undo())
        x = X(7)
        k.move(x, p.y())
        k.raw("Control_L", 1)
        for _ in range(4):
            k.button(4, 1)
            k.button(4, 0)
            k.seen()
        k.raw("Control_L", 0)
        time.sleep(0.5)
        z = 1.25**4
        k.drag(x, p.y(), x + 40, p.y(), ("cmd",))
        T.until(
            "Ctrl-wheel zooms at the mouse: the line is still under it, 40 pixels are less time now",
            lambda: p.at(HITS[7]) and abs(p.at(HITS[7]) - HITS[7] - ms(40) / z / 1000) < 0.001,
            lambda: (p.at(HITS[7]), HITS[7] + ms(40) / z / 1000),
        )
        k.click(RIGHT - 188, Y0 + 18)
        time.sleep(0.3)
        p.clean()


def settings(T):
    with lab_() as r:
        p = Panel(T, r)
        k = p.k
        p.region()
        p.open()
        x = lambda i: p.at(HITS[i])
        grid = [0.25 * (i + 1) for i in range(15)]
        lay = lambda l, s=1: [
            g + o / 1000 if abs(o) <= l else g + o / 1000 * (1 - s) for g, o in zip(grid, OFF)
        ]
        p.quantize()
        T.until(
            "Quantize: all hits further off than the usual few ms go to the line, the others stay",
            lambda: near(p.heard(), lay(LEAVE)),
            lambda: (p.heard(), lay(LEAVE)),
        )
        p.one("quantize", "Quantize audio")
        T.check(
            "the grid is 1/16",
            p.setting("grid") == "1/16" and p.setting("quantize") == "yes",
            p.setting("grid"),
        )
        # preview: the picture changes while the mouse is down, the project does not
        a = p.marks()
        lane = (X0 + SIDE + 20, Y0 + 80, 1900, Y0 + 350)
        k.move(X0 + 20, Y0 + 50)
        time.sleep(0.5)
        s0 = picture(r, lane)
        k.move(p.knob("strength", 100), p.row("strength"))
        time.sleep(0.2)
        k.button(1, 1)
        k.seen()
        for v in range(100, 48, -3):
            k.move(p.knob("strength", v), p.row("strength"))
            time.sleep(0.03)
        k.seen()
        s1 = picture(r, lane)
        T.check("a slider that is held shows what will come", unlike(s0, s1) > 500, unlike(s0, s1))
        T.check("and writes nothing", p.marks() == a and p.undo() == "Quantize audio", p.undo())
        k.button(1, 0)
        T.until("released: one step", lambda: p.undo() == "Flex strength", p.undo)
        s = int(p.setting("strength"))
        T.check("about half", 45 <= s <= 55, s)
        T.until(
            "the hits are half as far off",
            lambda: near(p.heard(), lay(LEAVE, s / 100)),
            lambda: (p.heard(), lay(LEAVE, s / 100)),
        )
        k.move(X0 + 20, Y0 + 50)
        k.seen()
        time.sleep(0.5)
        T.check(
            "and the picture is the one of the preview",
            unlike(picture(r, lane), s1) < 60,
            unlike(picture(r, lane), s1),
        )
        k.move(p.knob("strength", s), p.row("strength"))
        time.sleep(0.2)
        k.button(1, 1)
        k.seen()
        k.move(p.knob("strength", 10), p.row("strength"))
        k.seen()
        k.press("escape")
        k.button(1, 0)
        time.sleep(0.5)
        T.check(
            "Escape takes a slider back",
            p.setting("strength") == str(s) and p.undo() == "Flex strength",
            (p.setting("strength"), p.undo()),
        )
        p.type("strength", "100")
        T.until(
            "a double-click on the number types it",
            lambda: p.setting("strength") == "100" and near(p.heard(), lay(LEAVE)),
            lambda: (p.setting("strength"), p.heard()),
        )
        p.type("leave", "0")
        T.until("Leave alone off: every hit is on its line", lambda: near(p.heard(), grid), p.heard)
        p.type("leave", "22")
        T.until(
            "22 ms: only the four that are further off move",
            lambda: near(p.heard(), lay(22)),
            lambda: (p.heard(), lay(22)),
        )
        k.click(p.knob("leave", 22), p.row("leave"), ("alt",))
        T.until(
            "Alt-click: the usual value again",
            lambda: p.setting("leave") == str(LEAVE),
            lambda: p.setting("leave"),
        )
        # A/B
        q = p.marks()
        u = p.undo()
        p.power()
        T.until(
            "Flex off: the region as it was, without markers",
            lambda: not p.marks() and near(p.heard(), HITS, 0.001),
            p.heard,
        )
        T.check("one step", p.undo() == "Flex off", p.undo())
        p.power()
        T.until("Flex on: all as before", lambda: p.marks() == q, p.marks)
        T.check("one step", p.undo() == "Flex on", p.undo())
        # by hand stays by hand
        k.drag(p.x(POS + grid[4]), p.y(), p.x(POS + grid[4]) + 40, p.y(), ("cmd",))
        T.until(
            "a hit moved by hand",
            lambda: x(4) and abs(x(4) - grid[4] - 40 / p.pps()) < 0.001,
            lambda: x(4),
        )
        w = x(4)
        p.type("strength", "60")
        time.sleep(0.6)
        T.check("stays where the hand put it", x(4) and abs(x(4) - w) < 1e-4, (x(4), w))
        p.type("strength", "100")
        p.quantize()
        T.until(
            "Quantize off: only what the hand did is left",
            lambda: near(p.heard(), [w if i == 4 else h for i, h in enumerate(HITS)]),
            p.heard,
        )
        T.check("one step", p.undo() == "Quantize off", p.undo())
        # swing: the second sixteenth at 60 % of two steps, 150 ms after the eighth
        p.region([h + d for h in (0.5, 1, 1.5, 2, 2.5, 3) for d in (0, 0.15 + 0.02)])
        p.type("swing", "60")
        T.until(
            "Swing 60 %: the offbeats go to 150 ms after the eighth",
            lambda: near(p.heard(), [h + d for h in (0.5, 1, 1.5, 2, 2.5, 3) for d in (0, 0.15)]),
            p.heard,
        )
        T.check("one step", p.undo() == "Flex swing", p.undo())
        # number of hits
        p.region()
        p.quantize()
        n = len(p.marks())
        p.slide("sense", 50, 2)
        T.until(
            "fewer hits",
            lambda: p.setting("sense") and int(p.setting("sense")) < 8,
            lambda: p.setting("sense"),
        )
        T.check("one step", p.undo() == "Flex hits", p.undo())
        p.clean()


def keys(T):
    with lab_() as r:
        # the playhead at the beginning, the keyboard in the panel
        p = Panel(T, r)
        k = p.k
        p.region()
        p.open()
        k.click(p.x(POS + 0.03), Y0 + 36 + 10)
        time.sleep(0.3)
        k.click(p.x(POS + HITS[1]), p.y())
        k.press("right")
        k.press("alt+right")
        k.press("alt+right")
        k.press("alt+right")
        T.until(
            "Right: the next hit. Alt+Right three times: 3 ms later",
            lambda: p.moved(HITS[2]) == 3,
            p.marks,
        )
        p.one("nudge", "Nudge hit")
        k.press("left")
        k.press("left")
        k.press("alt+shift+left")
        T.until(
            "Left twice, Alt+Shift+Left: that one 10 ms earlier",
            lambda: p.moved(HITS[0]) == -10,
            p.marks,
        )
        k.press("alt+right")
        k.press("q")
        T.until(
            "Q right after a nudge: both are written, in this order",
            lambda: p.setting("quantize") == "yes",
            p.undo,
        )
        T.check(
            "two steps",
            p.undo() == "Quantize audio" and p.moved(HITS[0]) == -9,
            (p.undo(), p.at(HITS[0])),
        )
        k.press("q")
        T.until("Q again: off", lambda: p.setting("quantize") == "no")
        k.press("delete")
        T.until(
            "Delete: a moved hit goes back",
            lambda: p.undo() == "Reset hit" and not p.moved(HITS[0]),
            p.undo,
        )
        m = p.marks()
        k.press("delete")
        T.until(
            "Delete once more: its point goes away", lambda: p.undo() == "Remove flex point", p.undo
        )
        k.press("delete")
        k.press("backspace")
        k.press("escape")
        k.press("delete")
        k.press("cmd+backspace")
        time.sleep(0.5)
        T.check(
            "Delete and Backspace never reach the region or the track",
            p.L('return r.CountTracks(0).." "..r.CountMediaItems(0)') == "1 1",
            p.undo(),
        )
        k.press("cmd+a")
        k.press("alt+right")
        T.until(
            "Ctrl+A: all hits, 1 ms later",
            lambda: sum(abs(a - b - 0.001) < 1e-5 for a, b in p.marks()) >= 13,
            p.marks,
        )
        T.check("Ctrl+A is not one for the project", p.undo() == "Nudge hits", p.undo())
        k.press("space")
        T.until("Space plays", lambda: p.L("return r.GetPlayState()") == "1")
        k.press("space")
        T.until("and stops", lambda: p.L("return r.GetPlayState()") == "0")
        k.press("cmd+z")
        T.until("Ctrl+Z undoes", lambda: p.undo() != "Nudge hits", p.undo)
        T.check(
            "the keyboard is still in the panel",
            p.L(
                "return tostring(r.BR_Win32_GetWindowText and select(2,r.BR_Win32_GetWindowText(r.BR_Win32_GetFocus())))"
            )
            == "Flex",
            p.L("return tostring(select(2,r.BR_Win32_GetWindowText(r.BR_Win32_GetFocus())))"),
        )
        p.L("r.SelectAllMediaItems(0,false) r.SetEditCurPos(20,false,false)")
        time.sleep(0.5)
        k.press("delete")
        time.sleep(0.4)
        T.check(
            "without a region: Delete does nothing either",
            p.L('return r.CountTracks(0).." "..r.CountMediaItems(0)') == "1 1",
        )
        p.clean()
        p.region()
        time.sleep(1)
        k.click(p.x(POS + HITS[1]), p.y())
        k.press("q")
        T.until("quantized again", lambda: p.setting("quantize") == "yes")
        m = p.marks()
        for where, go in (
            ("in the panel", lambda: None),
            (
                "in the main window",
                lambda: p.L("r.SetCursorContext(0) r.BR_Win32_SetFocus(r.GetMainHwnd())"),
            ),
        ):
            go()
            time.sleep(0.2)
            k.press("ctrl+f")
            T.until(
                f"Super+F {where}: Flex off, the region is as it was",
                lambda: p.undo() == "Flex off" and not p.moved(HITS[0]),
                lambda: (p.undo(), p.marks()),
            )
            k.press("ctrl+f")
            T.until(
                "... and on: the same markers again",
                lambda: p.undo() == "Flex on" and p.marks() == m,
                lambda: (p.undo(), p.marks()),
            )
        p.toggle()
        T.until("the panel is closed", lambda: not p.shown())
        time.sleep(1.2)
        u = p.undo()
        k.press("ctrl+f")
        T.until("Super+F without the panel opens it", p.shown, timeout=10)
        time.sleep(1.5)
        T.check("... and changes nothing", p.undo() == u and p.marks() == m, (u, p.undo()))


def menus(T):
    with lab_(True) as r:
        p = Panel(T, r)
        k = p.k
        p.region()
        p.open()
        X = lambda i: p.x(POS + HITS[i])

        def pick(x, y, entry, right=False):
            p.L(
                f'r.SetExtState("ReaPertinoTest","menu","",false) r.SetExtState("ReaPertinoTest","pick","{entry}",false)'
            )
            k.move(x, y)
            time.sleep(0.25)
            b = 3 if right else 1
            k.button(b, 1)
            k.seen()
            k.button(b, 0)
            k.seen()
            time.sleep(0.3)
            return p.L('return r.GetExtState("ReaPertinoTest","menu")')

        Edit = lambda e: pick(X0 + 30, Y0 + 18, e)
        Fn = lambda e: pick(X0 + 95, Y0 + 18, e)
        View = lambda e: pick(X0 + 175, Y0 + 18, e)
        hit = lambda i, e: pick(X(i), p.y(), e, True)
        hit(0, "Quantize Only This Hit")
        T.until(
            "right-click: only this hit goes to its line",
            lambda: near(p.heard(), [0.25] + HITS[1:]),
            p.heard,
        )
        p.one("one hit", "Quantize hit")
        hit(4, "Leave This Hit Alone")
        T.until("Leave This Hit Alone is a step", lambda: p.undo() == "Leave hit alone", p.undo)
        p.quantize()
        T.until(
            "Quantize passes it by", lambda: p.moved(HITS[4]) == 0 and p.at(HITS[5]) == 1.5, p.marks
        )
        p.quantize()
        time.sleep(0.4)
        hit(4, "Reset")
        T.until("Reset", lambda: p.undo() == "Reset hit", p.undo)
        hit(6, "Remove Point")
        T.until("Remove Point", lambda: p.undo() == "Remove flex point", p.undo)
        p.quantize()
        T.until(
            "a removed point is not quantized",
            lambda: p.setting("quantize") == "yes" and p.at(HITS[6]) is None,
            p.marks,
        )
        p.quantize()
        time.sleep(0.4)
        m = pick(p.x(POS + 1.1), p.y(), "Add Flex Point Here", True)
        T.until(
            "beside the lines: Add Flex Point Here",
            lambda: p.undo() == "Add flex point",
            lambda: (p.undo(), m),
        )
        Edit("Reset All Hits")
        T.until(
            "Reset All Hits: nothing by hand is left",
            lambda: not p.marks() and p.undo() == "Reset all hits",
            p.undo,
        )
        Edit("Select All Hits")
        Edit("Quantize Selected Hits")
        T.until(
            "Select All Hits, Quantize Selected Hits: all on the grid",
            lambda: near(p.heard(), [0.25 * (i + 1) for i in range(15)]),
            p.heard,
        )
        Edit("Reset Selected Hits")
        T.until("Reset Selected Hits", lambda: near(p.heard(), HITS, 0.001), p.heard)
        Edit("Deselect All")
        Edit("Select Hits That Are Off")
        Edit("Remove Selected Points")
        p.quantize()
        T.until(
            "Select Hits That Are Off: those further off than 10 ms. Without them there is nothing to move",
            lambda: p.setting("quantize") == "yes" and near(p.heard(), HITS, 0.001),
            p.heard,
        )
        p.region()
        Fn("Quantize/1/8 Note")
        T.until(
            "Functions > Quantize > 1/8 Note quantizes at once",
            lambda: p.setting("grid") == "1/8" and p.setting("quantize") == "yes",
            p.undo,
        )
        p.one("grid", "Quantize audio")
        Fn("Quantize/1/8 Triplet")
        T.until("1/8 Triplet", lambda: p.setting("grid") == "1/8T")
        Fn("Quantize/Off")
        T.until("Off", lambda: p.setting("quantize") == "no" and p.setting("grid") == "1/8T")
        Fn("Sound/Tonal: " + SOUNDS["Tonal"])
        T.until(
            "Sound: Tonal is written into the take",
            lambda: (
                int(float(p.L('return r.GetMediaItemTakeInfo_Value(K(1),"I_STRETCHFLAGS")'))) & 7
                == 2
            ),
            p.undo,
        )
        T.check("one step", p.undo() == "Flex sound", p.undo())
        Fn("Flex")
        T.until("Flex off", lambda: p.undo() == "Flex off", p.undo)
        Fn("Flex")
        T.until("and on", lambda: p.undo() == "Flex on", p.undo)
        Fn("Remove Flex from Region")
        T.until(
            "Remove Flex: no markers, no memory, the sound as before",
            lambda: (
                not p.marks()
                and p.setting("grid") is None
                and int(float(p.L('return r.GetMediaItemTakeInfo_Value(K(1),"I_STRETCHFLAGS")')))
                & 7
                == 0
            ),
            p.undo,
        )
        T.check("one step", p.undo() == "Remove flex", p.undo())
        pick(X0 + 165, p.row("quantize"), "1/4 Note")
        T.until("the field Quantize at the left", lambda: p.setting("grid") == "1/4", p.undo)
        pick(X0 + 165, p.row("sound"), "Rhythmic: " + SOUNDS["Rhythmic"])
        T.until(
            "the field Sound",
            lambda: (
                int(float(p.L('return r.GetMediaItemTakeInfo_Value(K(1),"I_STRETCHFLAGS")'))) & 7
                == 4
            ),
        )
        # the grid for dragging is another one: hit 0 near 1/16 lines only
        p.region()
        pick(X0 + 610, Y0 + 18, "1/4 Note")
        k.drag(X(0), p.y(), p.x(POS + 0.25) + 1, p.y())
        T.until(
            "Snap 1/4 Note: the line at an eighth does not pull",
            lambda: p.at(HITS[0]) and p.at(HITS[0]) != 0.25,
            p.marks,
        )
        pick(X0 + 610, Y0 + 18, "As Quantize")
        k.drag(X(2), p.y(), X(2) - 2, p.y())
        time.sleep(0.3)
        k.drag(X(2), p.y(), X(2) - 6, p.y())
        T.until("As Quantize: it does", lambda: p.at(HITS[2]) == 0.75, p.marks)
        u = p.undo()
        a = picture(r, (X0, Y0 + 40, X0 + 240, Y0 + 350))
        View("Settings")
        time.sleep(0.4)
        T.check(
            "View > Settings hides the left side",
            unlike(a, picture(r, (X0, Y0 + 40, X0 + 240, Y0 + 350))) > 2000,
        )
        View("Settings")
        for e in ("How Far Hits Are Off", "Where Hits Were", "Catch Playhead", "Zoom to Fit"):
            a = picture(r, (X0 + 250, Y0, 1920, Y0 + 375))
            m = View(e)
            k.move(5, 5)
            time.sleep(0.4)
            b = picture(r, (X0 + 250, Y0, 1920, Y0 + 375))
            T.check(
                f"View > {e}", e in m and (unlike(a, b) > 25 or e == "Zoom to Fit"), unlike(a, b)
            )
            View(e) if e != "Zoom to Fit" else None
        T.check("the view is no undo step", p.undo() == u, p.undo())
        p.clean()


def regions(T):
    with lab_() as r:
        p = Panel(T, r)
        k = p.k
        f = p.region()
        p.open()
        g = clicks(r.dir + "/room.wav", [h - 1 for h in HITS if 1 < h < 3], 2.05, amp=0.5)

        def empty():
            """no line and no wave: they are at least 100 pixels tall, a sentence is not"""
            k.move(5, 5)
            time.sleep(0.5)
            i = picture(r, (X0 + 300, Y0 + 90, 1860, Y0 + 330)).convert("L")
            w, h = i.size
            d = i.tobytes()
            return not any(sum(d[y * w + x] > 100 for y in range(h)) > 100 for x in range(w))

        T.check("a region is shown with its lines", not empty())
        # three microphones: the second begins later in its file, the third covers only a part
        three = f'clear() add([[{f}]],2,4,"Kick") add([[{f}]],2,4,"Snare") r.SetMediaItemTakeInfo_Value(K(2),"D_STARTOFFS",0) add([[{g}]],3,2,"Room") '
        p.L(three + "done()")
        time.sleep(1)
        p.quantize()
        grid = [0.25 * (i + 1) if abs(o) > LEAVE else h for i, (o, h) in enumerate(zip(OFF, HITS))]
        T.until(
            "three selected regions: the first is quantized",
            lambda: near(p.heard(1), grid),
            lambda: p.heard(1),
        )
        T.check("the second is the same to the sample", p.marks(1) == p.marks(2), p.marks(2))
        want = [g_ - 1 for g_, h in zip(grid, HITS) if 1 < h < 3 and g_ < 3]
        T.until(
            "the short one has its part of it: in phase",
            lambda: near(p.heard(3), want),
            lambda: (p.heard(3), want),
        )
        p.one("all", "Quantize audio")
        p.L(three + "r.SelectAllMediaItems(0,true) r.Main_OnCommand(40032,0) done()")
        time.sleep(1)
        p.quantize()
        T.until(
            "a group: all of its regions move",
            lambda: near(p.heard(1), grid) and p.marks(1) == p.marks(2) and near(p.heard(3), want),
            lambda: (p.heard(1), p.marks(1), p.heard(3)),
        )
        p.L(three + "done() r.SelectAllMediaItems(0,false) r.SetMediaItemSelected(I(1),true)")
        time.sleep(1)
        p.quantize()
        T.until(
            "without a group only the selected one",
            lambda: near(p.heard(1), grid),
            lambda: (p.heard(1), p.marks(1), p.undo()),
        )
        T.check("the others are untouched", not p.marks(2) and not p.marks(3), p.marks(2))
        p.L(
            three
            + "done() r.SelectAllMediaItems(0,false) r.SetEditCurPos(3,false,false) r.SetOnlyTrackSelected(T(2))"
        )
        time.sleep(1)
        p.quantize()
        T.until(
            "nothing selected: the region under the playhead on the selected track",
            lambda: near(p.heard(2), grid) and not p.marks(1),
            lambda: p.heard(2),
        )
        # a loop: two rounds of two seconds
        h = clicks(r.dir + "/loop.wav", [0.27, 0.5, 0.98, 1.52], 2)
        p.L(f'clear() add([[{h}]],2,4) r.SetMediaItemInfo_Value(I(1),"B_LOOPSRC",1) done()')
        time.sleep(1)
        p.quantize()
        T.until(
            "a loop: the hits of the second round are quantized too",
            lambda: near(p.heard(), [0.25, 0.5, 1, 1.5, 2.25, 2.5, 3, 3.5]),
            p.heard,
        )
        # REAPER gives a new region the address of a deleted one: its hits must be those of its own file
        a, b = [0.3, 0.8, 1.3], [0.55, 1.05, 1.55, 2.05]
        fa, fb = clicks(r.dir + "/one.wav", a, 2.5), clicks(r.dir + "/two.wav", b, 2.5)
        bad = []
        for i in range(8):
            # both files lie 50 ms behind their lines
            q, h = ((fa, a), (fb, b))[i % 2]
            p.L(f"clear() add([[{q}]],2,2.5) done()")
            time.sleep(0.5)
            p.quantize()
            time.sleep(0.5)
            m = p.heard()
            h = [v - 0.05 for v in h]
            if not p.marks() or not near(m, h):
                bad.append((i, m, h))
        T.check(
            "eight regions one after the other, two files: each is quantized by its own hits",
            not bad,
            bad,
        )
        p.region()
        p.L("r.Main_OnCommand(40440,0)")
        time.sleep(0.8)
        T.check("media offline: a sentence", empty())
        p.quantize()
        time.sleep(0.3)
        T.check("nothing is written", p.undo() == "base" and not p.marks(), p.undo())
        p.L("r.Main_OnCommand(40439,0)")
        time.sleep(1)
        T.check("online again: the region is back", not empty())
        # two microphones in one stereo file, and a region plays one of them (Mono left, Mono right)
        left, right = [0.27, 0.77, 1.27, 1.77], [0.53, 1.03, 1.53, 2.03]
        q = [wave.open(clicks(f"{r.dir}/{n}.wav", h, 2.5)) for n, h in (("l", left), ("r", right))]
        both = [struct.unpack(f"<{w.getnframes()}h", w.readframes(w.getnframes())) for w in q]
        w = wave.open(r.dir + "/both.wav", "wb")
        w.setparams((2, 2, 48000, 0, "NONE", ""))
        w.writeframes(b"".join(struct.pack("<hh", *v) for v in zip(*both)))
        w.close()
        MODE = 'r.SetMediaItemTakeInfo_Value(K(1),"I_CHANMODE",%d) r.UpdateArrange()'
        p.L(f"clear() add([[{r.dir}/both.wav]],2,2.5) {MODE % 3} done()")
        time.sleep(1)
        moved = lambda hits: all(p.moved(h) for h in hits)
        rests = lambda hits: not any(any(abs(x - h) < 0.003 for _, x in p.marks()) for h in hits)
        p.quantize()
        T.until(
            "a region that plays the left side: only the hits of that side",
            lambda: moved(left) and rests(right),
            p.marks,
        )
        p.L("r.Undo_DoUndo2(0) " + MODE % 4)
        time.sleep(1)
        p.quantize()
        T.until(
            "the other side is chosen while the panel is open: only its hits",
            lambda: moved(right) and rests(left),
            p.marks,
        )
        # what cannot be shown or changed
        p.L(
            "clear() r.InsertTrackAtIndex(0,true) local it=r.CreateNewMIDIItemInProj(T(1),2,4,false) done()"
        )
        time.sleep(0.8)
        T.check("a MIDI region: a sentence, no waveform", empty())
        p.quantize()
        k.click(p.x(3.1), p.y())
        time.sleep(0.3)
        T.check("clicks do nothing", p.undo() == "base", p.undo())
        p.L("clear() done()")
        time.sleep(0.8)
        T.check("an empty project: a sentence", empty())
        p.region()
        p.L('r.SetMediaItemInfo_Value(I(1),"C_LOCK",1)')
        time.sleep(0.6)
        T.check("a locked region is shown", not empty())
        p.quantize()
        p.type("strength", "50")
        k.drag(p.x(POS + HITS[0]), p.y(), p.x(POS + HITS[0]) + 30, p.y(), ("cmd",))
        time.sleep(0.4)
        T.check("but not changed", not p.marks() and p.undo() == "base", p.undo())
        p.L('r.SetMediaItemInfo_Value(I(1),"C_LOCK",0)')
        time.sleep(0.6)
        p.quantize()
        T.until("unlocked: it can be", lambda: bool(p.marks()))
        p.region()
        p.L(
            'r.SetMediaTrackInfo_Value(T(1),"I_FREEZECOUNT",0) r.SelectAllMediaItems(0,true) r.SetOnlyTrackSelected(T(1)) r.Main_OnCommand(41223,0)',
            timeout=60,
        )
        time.sleep(1.5)
        z = p.L('return r.GetMediaTrackInfo_Value(T(1),"I_FREEZECOUNT")')
        u = p.undo()
        p.quantize()
        time.sleep(0.5)
        T.check(
            "a frozen track stays as it is",
            z == "1.0" and p.undo() == u and not p.marks(),
            (z, p.undo()),
        )
        d = clicks(r.dir + "/gone.wav", HITS, 4.05)
        t = r.dir + "/gone.rpp"
        p.L(f"clear() add([[{d}]],2,4) done() r.Main_SaveProjectEx(0,[[{t}]],0)")
        os.remove(d)
        [os.remove(r.dir + "/" + q) for q in os.listdir(r.dir) if q.startswith("gone.wav")]
        p.L(f"r.defer(function() r.Main_openProject([[noprompt:{t}]]) end)")
        T.until(
            "REAPER asks for the file", lambda: "Replace missing" in str(r.windows()), timeout=15
        )
        time.sleep(0.5)
        k.click(361, 331)
        T.until("and tells it once more", lambda: "Load Warning" in str(r.windows()))
        time.sleep(0.5)
        r.xkey("focus:Project Load Warning")
        k.press("enter")
        T.until("loaded", lambda: "Load Warning" not in str(r.windows()))
        time.sleep(2)
        T.check(
            "the file is missing: a sentence, no waveform",
            p.L("r.SelectAllMediaItems(0,true) return r.CountMediaItems(0)") == "1" and empty(),
        )
        p.quantize()
        time.sleep(0.3)
        T.check("and nothing is written", not p.marks())
        p.clean()


def others(T):
    with lab_() as r:
        p = Panel(T, r)
        k = p.k
        p.region()
        p.open()
        p.quantize()
        T.until("quantized", lambda: len(p.marks()) > 10, p.marks)
        q = p.heard()
        TAB = lambda i: p.L(f'r.SelectProjectInstance((r.EnumProjects({i},"")))')
        down = lambda x, y=None: (
            k.move(x, y or p.y()),
            time.sleep(0.2),
            k.button(1, 1),
            k.seen(),
            [(k.move(x + d, y or p.y()), time.sleep(0.04)) for d in range(3, 31, 3)],
            k.seen(),
        )
        bar = lambda: picture(r, (X0 + 260, Y0 + 38, 1900, Y0 + 60))
        # trimming and splitting keep it
        p.L('r.BR_SetItemEdges(I(1),2.6,6) r.Undo_OnStateChangeEx2(0,"trim",4,-1)')
        time.sleep(0.8)
        T.check(
            "trimmed: no banner, the settings are still there",
            p.setting("quantize") == "yes" and near(p.heard(), [h - 0.6 for h in q if h > 0.6]),
            p.heard(),
        )
        p.pos, p.len = 2.6, 3.4
        p.type("leave", "0")
        T.until(
            "a change goes on from there: all hits on the grid",
            lambda: near(p.heard(), [0.25 * (i + 1) - 0.6 for i in range(2, 15)]),
            p.heard,
        )
        # the markers are changed by somebody else
        p.region()
        p.quantize()
        T.until("quantized", lambda: len(p.marks()) > 10)
        b0 = bar()
        p.L(
            'r.DeleteTakeStretchMarkers(K(1),0,r.GetTakeNumStretchMarkers(K(1))) r.SetTakeStretchMarker(K(1),-1,0,0) r.SetTakeStretchMarker(K(1),-1,2.04,2) r.SetTakeStretchMarker(K(1),-1,4,4) r.UpdateItemInProject(I(1)) r.Undo_OnStateChangeEx2(0,"other",4,-1)'
        )
        time.sleep(1.2)
        f = lambda s: s * 1.02 if s < 2 else 2.04 + (s - 2) * 0.98
        T.check("markers changed elsewhere: a banner", unlike(b0, bar()) > 2000, unlike(b0, bar()))
        T.check("nothing is overwritten", len(p.marks()) == 3 and p.undo() == "other", p.undo())
        k.drag(p.x(POS + f(HITS[3])), p.y(), p.x(POS + f(HITS[3])) + 16, p.y(), ("cmd",))
        want = [f(h) + (16 / p.pps() if i == 3 else 0) for i, h in enumerate(HITS)]
        T.until(
            "a drag starts from these markers",
            lambda: near(p.places(HITS), want, 0.0006),
            lambda: (p.places(HITS), want),
        )
        # moved on the time line: the grid is another one now
        p.region()
        p.quantize()
        T.until("quantized", lambda: len(p.marks()) > 10)
        m = p.marks()
        p.L(
            'r.SetMediaItemInfo_Value(I(1),"D_POSITION",2.04) r.UpdateArrange() r.Undo_OnStateChangeEx2(0,"moved",4,-1)'
        )
        time.sleep(1)
        T.check("a moved region keeps its sound", p.marks() == m)
        k.click(RIGHT - 9 - 30, Y0 + 36 + 13)
        want = [
            min((0.125 * j - 0.04 for j in range(1, 34)), key=lambda g: abs(g - h)) for h in HITS
        ]
        want = [h if abs(w - h) <= LEAVE / 1000 else w for w, h in zip(want, HITS)]
        T.until(
            "until Update: on the grid again",
            lambda: near(p.heard(), want),
            lambda: (p.heard(), want),
        )
        T.check("one step", p.undo() == "Update flex", p.undo())
        # deleted, undone, changed under the hand
        p.region()
        down(p.x(POS + HITS[5]))
        p.L("r.DeleteTrackMediaItem(T(1),I(1)) r.UpdateArrange()")
        time.sleep(0.4)
        k.button(1, 0)
        time.sleep(0.4)
        T.check(
            "the region is deleted during a drag: the panel lives on",
            p.shown() and p.undo() == "base",
            p.undo(),
        )
        p.region()
        down(p.x(POS + HITS[5]))
        p.L('r.SetMediaItemInfo_Value(I(1),"D_POSITION",3) r.UpdateArrange()')
        time.sleep(0.4)
        k.button(1, 0)
        time.sleep(0.4)
        T.check("moved during a drag: the drag is dropped", not p.marks(), p.marks())
        p.L("r.DeleteTrack(T(1))")
        time.sleep(0.5)
        T.check("the track is deleted", p.shown())
        # another project comes in front
        p.region()
        down(p.x(POS + HITS[5]))
        p.L("r.Main_OnCommand(40859,0)")
        time.sleep(0.8)
        k.button(1, 0)
        time.sleep(0.4)
        a = p.L("return r.CountTracks(0)")
        TAB(0)
        time.sleep(0.6)
        T.check(
            "another tab during a drag: it is written where it began",
            a == "0" and p.undo() == "Move hit" and len(p.marks()) >= 3,
            (a, p.undo(), p.marks()),
        )
        TAB(1)
        time.sleep(0.4)
        p.region()
        p.quantize()
        T.until("the other project has its own", lambda: p.undo() == "Quantize audio", p.undo)
        TAB(0)
        time.sleep(0.6)
        T.check("the first is untouched", p.undo() == "Move hit", p.undo())
        p.L("r.Undo_DoUndo2(0)")
        time.sleep(0.6)
        T.check("undo is shown", not p.marks())
        k.drag(p.x(POS + HITS[0]), p.y(), p.x(POS + HITS[0]) - 12, p.y())
        T.until("and the lines are where the hits are", lambda: p.at(HITS[0]) == 0.25, p.marks)
        # closing in the middle of a nudge
        k.press("alt+right")
        p.toggle()
        T.until("closed", lambda: not p.shown())
        T.until(
            "what the arrow keys moved is written",
            lambda: p.at(HITS[0]) and abs(p.at(HITS[0]) - 0.251) < 1e-5,
            p.marks,
        )
        p.toggle()
        T.until("open again", p.shown, timeout=15)
        time.sleep(1)
        T.check("it reads what is there", p.at(HITS[0]) and abs(p.at(HITS[0]) - 0.251) < 1e-5)
        p.clean()


def cost(T):
    """4 minutes in stereo with 500 hits"""
    with lab_() as r:
        # no mixer beside it: its meters cost more than this panel
        p = Panel(T, r)
        k = p.k
        R = __import__("random").Random(5)
        h = [0.5 * (i + 1) + R.gauss(0, 0.012) for i in range(498)]
        p.region(h, len=250, ch=2, amp=0.7)
        p.L("if r.GetToggleCommandState(40078)==1 then r.Main_OnCommand(40078,0) end")
        time.sleep(0.5)
        t0 = time.time()
        p.toggle()
        T.until("the panel opens", p.shown, timeout=15)
        # what this thread has worked itself, to the nanosecond: other programs do not count
        f = lambda: int(open(f"/proc/{r.pid}/task/{r.pid}/schedstat").read().split()[0]) / 1e7
        # a core with little to do slows down, and the same work takes twice the time. So this
        # thread stays on one core, and a process that only gets what nobody else wants keeps that
        # core awake
        import subprocess

        awake = None
        try:
            c = sorted(os.sched_getaffinity(0))[-1 - int(r.d[1:]) % 2]
            os.sched_setaffinity(r.pid, {c})
            awake = subprocess.Popen(
                [
                    sys.executable,
                    "-c",
                    f"import os\nos.sched_setaffinity(0,{{{c}}});os.sched_setscheduler(0,os.SCHED_IDLE,os.sched_param(0));me=os.getppid()\nwhile os.getppid()==me:\n for _ in range(9**6): pass",
                ]
            )
        except (OSError, AttributeError) as e:
            print("  the clock of the core is not held:", e)

        def use(s):
            a = f()
            t = time.time()
            time.sleep(s)
            return (f() - a) / (time.time() - t)

        def play(s):
            p.L("r.SetEditCurPos(3,false,false) r.OnPlayButton()")
            time.sleep(1)
            v = use(s)
            p.L("r.OnStopButton() r.SetEditCurPos(3,false,false)")
            time.sleep(0.5)
            return v

        k.move(5, 5)
        # the picture of the timing has its colours
        ready = lambda: any(
            max(c) - min(c) > 60
            for c in picture(r, (X0 + 20, Y0 + 240, X0 + 230, Y0 + 350)).getdata()
        )
        T.until("it has listened to 4 minutes", ready, timeout=40)
        print(f"  listening and opening: {time.time() - t0:.1f} s")
        p.quantize()
        T.until(
            "all hits are found and quantized, those on their line need no marker",
            lambda: len(p.marks()) > 350,
            lambda: len(p.marks()),
            20,
        )
        n = len(p.marks())
        x = p.knob("strength", 100)
        p.L(
            "_n,_w,_run=0,0,true local a=os.clock() local function g() local b=os.clock() _n=_n+1 _w=math.max(_w,b-a) a=b if _run then r.defer(g) end end r.defer(g)"
        )
        k.move(x, p.row("strength"))
        time.sleep(0.3)
        k.button(1, 1)
        k.seen()
        p.L("_n,_w=0,0")
        t = time.time()
        for i in range(60):
            k.move(x - (i % 30) * 2 - 6, p.row("strength"))
            time.sleep(0.03)
        t = time.time() - t
        a, b = map(float, p.L('return _n.." ".._w*1000').split())
        k.button(1, 0)
        time.sleep(0.8)
        T.check(
            f"{n} markers: dragging a slider goes {a / t:.0f} rounds a second, at most {b:.0f} ms of work in one",
            a / t > 10 and b < 110,
            (a / t, b),
        )
        p.L("_run=false")
        # with the panel and with an empty window in its place, or the tracks would be taller and
        # cost more. In turns in the same REAPER, the best of three: a busy machine makes everything
        # dearer, never cheaper
        l = dict(rest=[], fit=[], near=[], none=[], quiet=[])
        for _ in range(3):
            k.move(5, 5)
            time.sleep(1)
            l["rest"].append(use(3))
            l["fit"].append(play(4))
            # zoomed in: the line moves in each round, the view goes on with it
            a_ = picture(r, (X0 + SIDE, Y0 + 72, 1900, Y0 + 360))
            k.click(X0 + 1600, Y0 + 18)
            k.move(5, 5)
            time.sleep(0.4)
            T.check(
                "zoomed in", unlike(a_, picture(r, (X0 + SIDE, Y0 + 72, 1900, Y0 + 360))) > 5000
            )
            l["near"].append(play(4))
            p.toggle()
            T.until("closed", lambda: not p.shown())
            time.sleep(1)
            p.L('gfx.init("Empty",900,300,1)')
            time.sleep(1.5)
            l["quiet"].append(use(3))
            l["none"].append(play(4))
            p.L("gfx.quit()")
            time.sleep(1)
            p.toggle()
            T.until("open again", lambda: p.shown() and ready(), timeout=40)
        m = {k_: min(v) for k_, v in l.items()}
        print(
            f"  {n} markers. At rest {m['rest']:.1f} %, without the panel {m['quiet']:.1f} %. Playing {m['fit']:.1f} %, zoomed in {m['near']:.1f} %, without {m['none']:.1f} %. Dragging a slider: {a / t:.0f} rounds a second, the longest {b:.0f} ms",
            {k_: [round(q, 1) for q in v] for k_, v in l.items()},
        )
        for name, a_, b_, most in (
            ("at rest", "rest", "quiet", 3),
            ("playing", "fit", "none", 6),
            ("playing, zoomed in", "near", "none", 6),
        ):
            T.check(
                f"{name}: {m[a_]:.1f} % of a core, without the panel {m[b_]:.1f} %",
                m[a_] - m[b_] < most,
                l,
            )
        if awake:
            awake.kill()
            awake.wait()
        p.clean()


def look(T):
    r = installed(
        variant=VAR, ini={"dockheight": round(398 * SCALE)}, scale=SCALE if SCALE != 1 else None
    )
    with r:
        p = Panel(T, r)
        p.region()
        p.open()
        k = p.k
        tag = f"{VAR}-{round(SCALE * 100)}"

        def shot(name):
            k.move(5, 5)
            time.sleep(0.5)
            i = picture(r)
            OUT and i.save(f"{OUT}/{tag}-{name}.png")
            return i

        played = shot("played")
        if SCALE == 1:
            # Time and the buttons that are on, in the bar at the top
            bar = played.crop((X0, Y0, 1920, Y0 + 36))
            blues = Counter(c for c in bar.getdata() if c[2] > c[0] + 60)
            blue = (52, 110, 182) if VAR == "classic" else (0, 104, 181)
            T.check(
                "what is on has the blue of the other panels",
                blues and blues.most_common(1)[0][0] == blue,
                blues.most_common(3),
            )
        # on the screen, not only as a text for the toolkit: it has to come although nothing is
        # drawn while the mouse rests
        if SCALE == 1:
            box = (X0 + 430, Y0 + 18, X0 + 760, Y0 + 70)
            pic = lambda: picture(r, box).convert("L").tobytes()
            new = lambda: sum(abs(a - b) > 40 for a, b in zip(pic(), was))
            k.move(X0 + 369, Y0 + 18)
            time.sleep(0.35)
            was = pic()
            time.sleep(1.6)
            n = new()
            T.check("the mouse rests on a button: the tip appears", n > 400, n)
            time.sleep(1.5)
            n = new()
            T.check("and it stays", n > 400, n)
            k.move(5, 5)
            time.sleep(0.8)
            n = new()
            T.check("the mouse goes away: the tip too", n < 100, n)
        # the wave is drawn where the sound is: a click fades for 7 pixels behind its line
        if SCALE == 1:

            def tall(t):
                i = picture(r, (0, Y0 + 72, 1920, Y0 + 361)).convert("L")
                x = int(p.x(POS + t)) + 3
                return sum(i.getpixel((x, 145 + d)) > 120 for d in range(-14, 15))

            k.move(5, 5)
            p.quantize()
            T.until("quantized", lambda: len(p.marks()) > 10)
            k.move(5, 5)
            time.sleep(0.5)
            h = p.heard()
            far = [i for i, o in enumerate(OFF) if abs(o) >= 20]
            there = [tall(h[i]) for i in far]
            gone = [tall(HITS[i]) for i in far if OFF[i] > 0]
            T.check("the wave stands where the hit is heard now", min(there) >= 8, there)
            T.check("and not where it was", max(gone) <= 5, gone)
            i = picture(r, (X0 + SIDE, Y0 + 59, 1920, Y0 + 71))
            q = list(i.getdata())
            mint, blue = (
                sum(g > r_ + 15 and g > b + 4 and g > 90 for r_, g, b in q),
                sum(b > r_ + 60 and b > g + 30 for r_, g, b in q),
            )
            T.check(
                "small arrows between the handles tell pulled from squeezed too",
                mint > 40 and blue > 40,
                (mint, blue),
            )
            shot("quantized")
        # a long file that REAPER has never seen: its peaks are made only now
        q = r.dir + "/tone.wav"
        w = wave.open(q, "wb")
        w.setnchannels(2)
        w.setsampwidth(2)
        w.setframerate(48000)
        one = b"".join(
            struct.pack("<hh", v, v)
            for v in (int(20000 * math.sin(2 * math.pi * 200 * i / 48000)) for i in range(48000))
        )
        w.writeframes(one * 400)
        w.close()

        def filled():
            i = picture(r, (X0 + 400, Y0 + 100, 1800, Y0 + 330)).convert("L").tobytes()
            return sum(v > 95 for v in i) / len(i)

        if SCALE == 1:
            p.L(f"clear() add([[{q}]],2,400) done()")
            k.move(5, 5)
            T.until(
                "a long new file: the wave appears by itself", lambda: filled() > 0.5, filled, 30
            )
            p.region()
        for w, h in ((1500, 420), (900, 300), (620, 260), (420, 220), (300, 160)):
            p.toggle()
            T.until("closed", lambda: not p.shown())
            p.L(
                f'r.SetExtState("ReaPertino","place_flex","0 {round(w * SCALE)} {round(h * SCALE)} 150 150",true)'
            )
            p.toggle()
            T.until(
                f"a window of {w} x {h}",
                lambda: p.shown() and "'Flex'" in str(r.windows()),
                lambda: r.windows(),
                15,
            )
            time.sleep(1.2)
            i = shot(f"{w}").crop(
                (150, 150, min(1920, 150 + round(w * SCALE)), min(1080, 150 + round(h * SCALE)))
            )
            c = len(set(i.getdata()))
            T.check(f"{w} x {h} shows something", c > 60, c)
        p.clean()


def clicks_(T):
    with lab_() as r:
        p = Panel(T, r)
        k = p.k
        f = p.region()
        p.open()
        X = lambda i: p.x(POS + HITS[i])
        gap = p.x(POS + 1.12)
        sees = lambda: p.L(
            "return tostring(select(2,r.BR_Win32_GetWindowText(r.BR_Win32_GetFocus())))"
        )
        k.click(gap, p.y())
        time.sleep(1)
        T.check(
            "a click between the lines changes nothing: no undo step, no markers",
            p.undo() == "base" and not p.marks(),
            (p.undo(), p.marks()),
        )
        T.check("it gives the keyboard to the panel", sees() == "Flex", sees())
        k.click(X(3), p.y())
        k.click(gap, p.y())
        time.sleep(0.6)
        k.press("alt+right")
        time.sleep(0.8)
        T.check("and deselects: nothing is left for the arrow keys", p.undo() == "base", p.undo())
        k.drag(p.x(POS + 0.9), p.y(0.3), p.x(POS + 1.9), p.y(0.6))
        time.sleep(0.3)
        T.check(
            "a drag between the lines draws a frame, that is no change",
            p.undo() == "base",
            p.undo(),
        )
        k.press("alt+right")
        T.until(
            "the four hits in the frame are chosen",
            lambda: (
                [p.moved(h) for h in HITS[3:7]] == [1] * 4
                and not p.moved(HITS[2])
                and not p.moved(HITS[7])
            ),
            p.marks,
        )
        p.region()
        p.twice(gap, p.y())
        T.until("a double-click adds a point", lambda: p.undo() == "Add flex point", p.undo)
        T.check("nothing moves by that", near(p.heard(), HITS, 0.001), p.heard())
        k.press("alt+right")
        T.until(
            "it stands where the mouse was, and is chosen: the arrow key moves it",
            lambda: p.moved((int(gap) - X0 - SIDE - EDGE) / p.pps()) == 1,
            p.marks,
        )
        # commands that come in the same moment as another selection
        two = f'clear() add([[{f}]],2,4,"A") add([[{f}]],2,4,"B") done() '
        one = lambda i: (
            f"r.SelectAllMediaItems(0,false) r.SetMediaItemSelected(I({i}),true) r.UpdateArrange() "
        )
        p.L(two + one(1))
        time.sleep(1)
        p.quantize()
        T.until("A is quantized", lambda: len(p.marks(1)) > 9)
        p.L(one(2))
        time.sleep(1)
        p.quantize()
        T.until("B is quantized", lambda: len(p.marks(2)) > 9)
        on = [True, True]
        bad = []
        for n in range(12):
            i = n % 2
            p.L(
                one(i + 1)
                + 'r.SetExtState("ReaPertinoLive","FlexPower",tostring(r.time_precise()),false)'
            )
            on[i] = not on[i]
            time.sleep(0.5)
            now = [len(p.marks(j)) > 9 for j in (1, 2)]
            if now != on:
                bad.append((n, now, on))
                on = now
        T.check(
            "12 times another region selected and Flex on or off in the same moment: always the one selected now",
            not bad,
            bad,
        )
        bad = []
        if not all(on):
            p.L(two + one(1))
            time.sleep(0.8)
            p.quantize()
            time.sleep(0.6)
        k.click(p.x(3.12), p.y())
        q = [p.setting("quantize", i) == "yes" for i in (1, 2)]
        for n in range(8):
            i = n % 2
            p.L(one(i + 1))
            k.press("q")
            q[i] = not q[i]
            time.sleep(0.6)
            now = [p.setting("quantize", j) == "yes" for j in (1, 2)]
            if now != q:
                bad.append((n, now, q))
                q = now
        T.check("8 times another region and the key Q right after it: the same", not bad, bad)
        # fixed lanes: the first plays, then the second
        for plays in (0, 1):
            p.L(
                f'clear() local a=add([[{f}]],2,4,"LANE 1") local t=T(1) r.SetMediaTrackInfo_Value(t,"I_FREEMODE",2) local b=r.AddMediaItemToTrack(t) local e=r.AddTakeToMediaItem(b) r.SetMediaItemTake_Source(e,r.PCM_Source_CreateFromFile([[{f}]])) r.GetSetMediaItemTakeInfo_String(e,"P_NAME","LANE 2",true) r.SetMediaItemInfo_Value(b,"D_POSITION",2) r.SetMediaItemInfo_Value(b,"D_LENGTH",4) r.SetMediaItemInfo_Value(b,"I_FIXEDLANE",1) r.UpdateTimeline() r.SetMediaTrackInfo_Value(t,"C_LANEPLAYS:{plays}",1) done() r.SelectAllMediaItems(0,false) r.SetEditCurPos(3,false,false)'
            )
            time.sleep(1)
            p.quantize()
            time.sleep(0.8)
            v = p.L(
                'local o={} for i=1,2 do o[i]=r.GetTakeName(K(i)).." "..math.floor(r.GetMediaItemInfo_Value(I(i),"C_LANEPLAYS")).." "..(r.GetTakeNumStretchMarkers(K(i))>9 and "flexed" or "as it was") end return table.concat(o,", ")'
            )
            w = (
                "LANE 1 1 flexed, LANE 2 0 as it was"
                if plays == 0
                else "LANE 1 0 as it was, LANE 2 1 flexed"
            )
            T.check(
                f"lane {plays + 1} is heard, nothing is selected: Quantize takes that lane",
                v == w,
                v,
            )
        p.clean()


def eyes(c, kind):
    """a colour as people see it (Lab), also those who are blind for red, green or blue (Machado 2009)"""
    M = dict(
        all=((1, 0, 0), (0, 1, 0), (0, 0, 1)),
        red=(
            (0.152286, 1.052583, -0.204868),
            (0.114503, 0.786281, 0.099216),
            (-0.003882, -0.048116, 1.051998),
        ),
        green=(
            (0.367322, 0.860646, -0.227968),
            (0.280085, 0.672501, 0.047413),
            (-0.01182, 0.04294, 0.968881),
        ),
        blue=(
            (1.255528, -0.076749, -0.178779),
            (-0.078411, 0.930809, 0.147602),
            (0.004733, 0.691367, 0.3039),
        ),
    )[kind]
    l = [(v / 255) / 12.92 if v <= 10 else ((v / 255 + 0.055) / 1.055) ** 2.4 for v in c]
    a, b, d = (max(0, min(1, sum(m * v for m, v in zip(row, l)))) for row in M)
    f = lambda t: t ** (1 / 3) if t > 0.008856 else 7.787 * t + 16 / 116
    x, y, z = (
        f((0.4124 * a + 0.3576 * b + 0.1805 * d) / 0.9505),
        f(0.2126 * a + 0.7152 * b + 0.0722 * d),
        f((0.0193 * a + 0.1192 * b + 0.9505 * d) / 1.089),
    )
    return 116 * y - 16, 500 * (x - y), 200 * (y - z)


def long(T):
    # as panels/build.py does it
    import importlib.util as u

    sys.path.insert(0, ROOT + "/theme")
    q = u.spec_from_file_location("look_of", ROOT + "/panels/parts/flex.py")
    look_of = u.module_from_spec(q)
    q.loader.exec_module(look_of)
    for dark in (True, False):
        c = look_of.colours(dark, None, None)
        tint = lambda n, a=0.2: [x * a + y * (1 - a) for x, y in zip(c[n], c["lane"])]
        for kind in ("all", "red", "green", "blue"):
            d = lambda a, b: math.dist(eyes(a, kind), eyes(b, kind))
            v = (
                d(tint("slow"), tint("quick")),
                min(d(c["slow"], c["off"]), d(c["slow"], c["bad"]), d(c["quick"], c["off"])),
                min(d(tint("slow"), c["lane"]), d(tint("quick"), c["lane"])),
            )
            T.check(
                f"{'dark' if dark else 'classic'}, eyes: {kind}: pulled and squeezed differ, from the warning colours too, and from none",
                v[0] > 8 and v[1] > 30 and v[2] > 8,
                v,
            )
    with lab_() as r:
        p = Panel(T, r)
        k = p.k
        hold = p.hold
        R = __import__("random").Random(7)
        h = [0.2 * (i + 1) + R.gauss(0, 0.012) for i in range(894)]
        p.region([0.5], len=2)
        p.open()
        fs = [
            clicks(r.dir + f"/m{i}.wav", [t + i * 0.001 for t in h], 180, ch=2, amp=0.2 + 0.2 * i)
            for i in range(4)
        ]
        p.pos, p.len = 2, 180
        # the lanes that wait are in the shade, the bars there below 66
        four = (
            "clear() "
            + " ".join(f'add([[{f}]],2,180,"Mic {i + 1}")' for i, f in enumerate(fs))
            + " done()"
        )
        lane = lambda n=0: (X0 + SIDE + 20, Y0 + 72 + 72 * n, 1900, Y0 + 144 + 72 * n)
        bright = lambda b: sum(v > 66 for v in picture(r, b).convert("L").tobytes())
        hold(True)
        p.L(four)
        time.sleep(1.6)
        k.move(5, 5)
        T.check(
            "while it listens the waveforms are there already",
            all(bright(lane(i)) > 1500 for i in range(4)),
            [bright(lane(i)) for i in range(4)],
        )
        p.quantize()
        time.sleep(0.3)
        T.check(
            "Quantize, pressed while it listens, writes nothing yet", p.undo() == "base", p.undo()
        )
        hold(False)
        t0 = time.time()
        T.until(
            "and is done as soon as all is heard",
            lambda: len(p.marks(1)) > 300 and p.undo() == "Quantize audio",
            p.undo,
            40,
        )
        t = time.time() - t0
        print(f"  four microphones, three minutes each: {t:.0f} s")
        T.check("four microphones of three minutes in less than 25 s", t < 25, t)
        # from far away: no lines
        k.move(5, 5)
        time.sleep(0.6)
        i = picture(r, (X0 + SIDE + 20, Y0 + 72, 1900, Y0 + 361)).convert("L")
        w_, h_ = i.size
        d = i.tobytes()
        full = sum(all(d[y * w_ + x] > 60 for y in range(0, h_, 3)) for x in range(w_))
        T.check(
            "hits closer than 5 pixels: no line covers the waveforms (bars may)", full < 100, full
        )
        foot = picture(r, (X0 + SIDE, Y0 + 363, 1920, Y0 + 377)).convert("L")
        cols = [any(foot.getpixel((x, y)) > 110 for y in range(14)) for x in range(foot.size[0])]
        n = sum(cols[x] and not any(cols[max(0, x - 8) : x]) for x in range(len(cols)))
        T.check("and only a few numbers", n < 45, n)
        u, m = p.undo(), p.marks()
        k.click(900, p.y())
        p.twice(900, p.y())
        k.move(5, 5)
        time.sleep(0.7)
        i = picture(r, (X0 + SIDE, Y0 + 76, 1920, Y0 + 84)).convert("L")
        n = sum(all(i.getpixel((x, y)) > 110 for y in range(8)) for x in range(i.size[0]))
        T.check(
            "a double-click goes closer and adds nothing: now there are lines",
            p.undo() == u and p.marks() == m and n >= 15,
            (p.undo(), n),
        )
        # Quantize taken back, and one that was meant for a region that is gone
        g = [clicks(r.dir + f"/n{i}.wav", [t + 0.01 for t in h], 180, ch=2) for i in range(2)]
        hold(True)
        p.L(f"clear() add([[{g[0]}]],2,180) done()")
        time.sleep(0.7)
        p.quantize()
        time.sleep(0.25)
        p.quantize()
        time.sleep(0.3)
        hold(False)
        time.sleep(8)
        T.check(
            "Quantize pressed twice while it listens: taken back",
            p.undo() == "base" and not p.marks(),
            p.undo(),
        )
        hold(True)
        p.L(f"clear() add([[{g[1]}]],2,180) done()")
        time.sleep(0.7)
        p.quantize()
        time.sleep(0.3)
        p.L(f"clear() add([[{fs[0]}]],2,180) done()")
        time.sleep(0.3)
        hold(False)
        time.sleep(8)
        T.check(
            "another region is selected meanwhile: it stays as it is",
            p.undo() == "base" and not p.marks(),
            p.undo(),
        )
        # a short region of a long file: only that part is heard. Then pulled longer
        q = clicks(r.dir + "/ten.wav", [0.25 * i + 0.02 for i in range(1, 2390)], 600)
        p.L(f'clear() add([[{q}]],2,4) r.SetMediaItemTakeInfo_Value(K(1),"D_STARTOFFS",400) done()')
        t0 = time.time()
        p.pos, p.len = 2, 4
        p.quantize()
        T.until(
            "four seconds out of ten minutes",
            lambda: (
                near(p.heard(), [0.25 * i for i in range(16)][1:])
                or near(p.heard(), [0.25 * i for i in range(16)])
            ),
            p.heard,
            10,
        )
        t = time.time() - t0
        T.check("heard at once", t < 3, t)
        p.L(
            'r.SetMediaItemInfo_Value(I(1),"D_LENGTH",20) r.UpdateArrange() r.Undo_OnStateChangeEx2(0,"longer",4,-1)'
        )
        time.sleep(2)
        p.len = 20
        p.type("leave", "4")
        T.until(
            "pulled longer: the new part is heard too",
            lambda: (
                len(p.heard()) >= 78
                and near(
                    [v % 0.25 if v % 0.25 < 0.2 else v % 0.25 - 0.25 for v in p.heard()],
                    [0] * len(p.heard()),
                )
            ),
            p.heard,
            10,
        )
        p.clean()


SOUNDS = dict(
    Precise="best for drums, bass, keys and voices",
    Default="as set in the project settings of REAPER",
    Balanced="for very long stretches",
    Tonal="for held notes, attacks get softer",
    Rhythmic="rougher, attacks get blurred",
)


def lined(hits, pos, step=0.125, leave=LEAVE):
    """hits (seconds in the region) after Quantize: worked out here, not by the engine"""
    o = []
    for h in hits:
        g = round((pos + h) / step) * step
        o.append(h if abs(pos + h - g) * 1000 <= leave else g - pos)
    return o


def green(i):
    return sum(g > 90 and g > a + 40 and g > b + 25 for a, g, b in i.getdata())


def several(T):
    with lab_(True) as r:
        p = Panel(T, r)
        k = p.k
        f = p.region()
        h2 = [0.31, 0.72, 1.02, 1.53, 2.03, 2.27, 2.72, 3.21, 3.52]
        g = clicks(r.dir + "/b.wav", h2, 4.05)
        p.open()
        NEXT, BEFORE = X0 + 860, X0 + 696
        Y = Y0 + 18
        flag = lambda i: (
            int(float(p.L(f'return r.GetMediaItemTakeInfo_Value(K({i}),"I_STRETCHFLAGS")'))) & 7
        )

        def row(n, more="", each_=4):
            """n regions one behind the other on one track, two files in turns. The third lies 50 ms beside its bar"""
            p.L(
                f'clear() add([[{f}]],2,4,"Drums 1") for i=2,{n} do local it=r.AddMediaItemToTrack(T(1)) local q=r.AddTakeToMediaItem(it) r.SetMediaItemTake_Source(q,r.PCM_Source_CreateFromFile(i%2==0 and [[{g}]] or [[{f}]])) r.GetSetMediaItemTakeInfo_String(q,"P_NAME","Drums "..i,true) for a,v in pairs{{D_POSITION=2+{each_}*(i-1)+(i==3 and .05 or 0),D_LENGTH=i==3 and 3.9 or 4,B_LOOPSRC=0,D_FADEINLEN=0,D_FADEOUTLEN=0,D_FADEINLEN_AUTO=0,D_FADEOUTLEN_AUTO=0}} do r.SetMediaItemInfo_Value(it,a,v) end end {more} done()'
            )
            time.sleep(1.2)
            p.pos, p.len = 2, 4

        want = lambda i: lined(
            [h2, HITS][i % 2] if i != 3 else [h for h in HITS if h < 3.9],
            2 + 4 * (i - 1) + (0.05 if i == 3 else 0),
        )
        count = lambda n=20: [len(p.marks(i)) > 5 for i in range(1, n + 1)]
        row(20)
        p.quantize()
        T.until("20 regions in a row: Quantize does all of them", lambda: all(count()), count)
        bad = [i for i in (1, 2, 3, 4, 11, 20) if not near(p.heard(i), want(i))]
        T.check(
            "each one by its own hits and its own place on the grid",
            not bad,
            [(i, p.heard(i), want(i)) for i in bad[:1]],
        )
        T.check("one undo step", p.undo() == "Quantize audio", p.undo())
        p.L("r.Undo_DoUndo2(0)")
        T.until("undone at once", lambda: p.undo() == "base" and not any(count()), count)
        p.L("r.Undo_DoRedo2(0)")
        T.until("redo", lambda: all(count()))
        time.sleep(0.6)
        p.slide("strength", 100, 50)
        T.until(
            "a slider: all 20",
            lambda: (
                len({p.setting("strength", i) for i in range(1, 21)}) == 1
                and 45 <= int(p.setting("strength", 7)) <= 55
            ),
            lambda: [p.setting("strength", i) for i in range(1, 21)],
        )
        T.check("one step", p.undo() == "Flex strength", p.undo())
        s = int(p.setting("strength"))
        q = [a + (b - a) * s / 100 for a, b in zip(h2, want(2))]
        T.check("the second is as far as its slider says", near(p.heard(2), q), (p.heard(2), q))
        p.type("strength", "100")
        T.until(
            "a typed number: all 20",
            lambda: {p.setting("strength", i) for i in range(1, 21)} == {"100"},
        )
        m = [p.marks(i) for i in (1, 2, 20)]
        p.power()
        T.until("Flex off: all 20", lambda: not any(count()), count)
        T.check("one step", p.undo() == "Flex off", p.undo())
        p.power()
        T.until("and on", lambda: [p.marks(i) for i in (1, 2, 20)] == m)

        def pick(x, y, entry):
            p.L(
                f'r.SetExtState("ReaPertinoTest","menu","",false) r.SetExtState("ReaPertinoTest","pick","{entry}",false)'
            )
            k.move(x, y)
            time.sleep(0.25)
            k.button(1, 1)
            k.seen()
            k.button(1, 0)
            k.seen()
            time.sleep(0.3)
            return p.L('return r.GetExtState("ReaPertinoTest","menu")')

        Fn = lambda e: pick(X0 + 95, Y, e)
        t = pick(X0 + 165, p.row("sound"), "Tonal: " + SOUNDS["Tonal"])
        T.until(
            "Sound: all 20",
            lambda: {flag(i) for i in range(1, 21)} == {2},
            lambda: [flag(i) for i in range(1, 21)],
        )
        T.check(
            "the menu says what each sound is for, the best one first",
            t.replace("!", "").split("|") == [f"{a}: {b}" for a, b in SOUNDS.items()],
            t,
        )
        # the hand and the way to the others
        k.click(NEXT, Y)
        time.sleep(0.6)
        p.pos = 6
        a = [p.marks(i) for i in (1, 3)]
        b = p.marks(2)
        k.drag(p.x(6 + want(2)[3]), p.y(), p.x(6 + want(2)[3]) + 25, p.y(), ("cmd",))
        T.until(
            "the arrow shows the next one: a line dragged there moves a hit of the second region",
            lambda: p.marks(2) != b and p.undo() == "Move hit",
            p.undo,
        )
        T.check("and of no other", [p.marks(i) for i in (1, 3)] == a)
        k.click(BEFORE, Y)
        k.click(BEFORE, Y)
        time.sleep(0.6)
        p.pos = 78
        b = p.marks(20)
        k.drag(p.x(78 + want(20)[3]), p.y(), p.x(78 + want(20)[3]) + 25, p.y(), ("cmd",))
        T.until("two back: the last one", lambda: p.marks(20) != b)
        pick(X0 + 175, Y, "Show Next Selected")
        time.sleep(0.5)
        p.pos = 2
        b = p.marks(1)
        k.drag(p.x(2 + want(1)[3]), p.y(), p.x(2 + want(1)[3]) + 25, p.y(), ("cmd",))
        T.until("View > Show Next Selected: around to the first", lambda: p.marks(1) != b)
        m = Fn("Remove Flex from Regions")
        T.until(
            "Remove Flex: all 20 as before",
            lambda: (
                not any(count())
                and {flag(i) for i in range(1, 21)} == {0}
                and p.setting("grid", 9) is None
            ),
            count,
        )
        T.check("one step", p.undo() == "Remove flex", p.undo())
        # the one under the playhead
        row(5)
        p.L("r.SelectAllMediaItems(0,false) r.SetEditCurPos(15,false,false) r.UpdateArrange()")
        time.sleep(0.6)
        p.L("r.SelectAllMediaItems(0,true) r.UpdateArrange()")
        time.sleep(0.8)
        p.pos = 14
        k.drag(p.x(14 + h2[3]), p.y(), p.x(14 + h2[3]) + 25, p.y(), ("cmd",))
        T.until(
            "the playhead stands in the fourth: that one is shown",
            lambda: p.marks(4) and not any(p.marks(i) for i in (1, 2, 3, 5)),
            lambda: count(5),
        )
        # settings of their own
        row(3, "r.SelectAllMediaItems(0,false) r.SetMediaItemSelected(I(2),true)")
        p.L("r.SelectAllMediaItems(0,false) r.SetMediaItemSelected(I(2),true) r.UpdateArrange()")
        time.sleep(0.8)
        Fn("Quantize/1/8 Triplet")
        T.until(
            "the second alone: 1/8 Triplet",
            lambda: p.setting("grid", 2) == "1/8T" and not p.marks(1),
        )
        p.L("r.SelectAllMediaItems(0,true) r.UpdateArrange()")
        time.sleep(0.8)
        p.quantize()
        T.until(
            "all three selected, one is quantized already: Quantize switches the others on, not this one off",
            lambda: [p.setting("quantize", i) for i in (1, 2, 3)] == ["yes"] * 3,
            lambda: [p.setting("quantize", i) for i in (1, 2, 3)],
        )
        p.type("strength", "60")
        T.until(
            "a slider changes only itself: the second keeps its grid",
            lambda: (
                [(p.setting("strength", i), p.setting("grid", i)) for i in (1, 2, 3)]
                == [("60", "1/16"), ("60", "1/8T"), ("60", "1/16")]
            ),
            lambda: [(p.setting("strength", i), p.setting("grid", i)) for i in (1, 2, 3)],
        )
        p.quantize()
        T.until(
            "all are on: Quantize switches all off",
            lambda: [p.setting("quantize", i) for i in (1, 2, 3)] == ["no"] * 3,
        )
        for what, do in (
            ("Quantize", p.quantize),
            ("a slider", lambda: p.slide("strength", 100, 50)),
        ):
            row(3)
            p.L(
                "r.SelectAllMediaItems(0,false) r.SetMediaItemSelected(I(1),true) r.UpdateArrange()"
            )
            time.sleep(0.8)
            Fn("Quantize/1/8 Triplet")
            T.until(
                "the first alone: 1/8 Triplet",
                lambda: p.setting("grid") == "1/8T" and not p.marks(2),
            )
            Fn("Quantize/Off")
            T.until("and off", lambda: p.setting("quantize") == "no")
            p.L("r.SelectAllMediaItems(0,true) r.UpdateArrange()")
            time.sleep(0.8)
            do()
            T.until(
                f"{what}: regions that were never flexed get the grid that is seen",
                lambda: (
                    [(p.setting("quantize", i), p.setting("grid", i)) for i in (1, 2, 3)]
                    == [("yes", "1/8T")] * 3
                ),
                lambda: [(p.setting("quantize", i), p.setting("grid", i)) for i in (1, 2, 3)],
            )
        row(3)
        p.quantize()
        T.until("three are quantized", lambda: all(count(3)))
        Fn("Quantize/Off")
        T.until(
            "Functions > Quantize > Off: all three, one step",
            lambda: not any(count(3)) and p.undo() == "Quantize off",
            lambda: (count(3), p.undo()),
        )
        # one is locked
        area = (X0 + 20, Y0 + 350, X0 + 430, Y0 + 368)
        row(4)
        a = picture(r, area)
        p.quantize()
        T.until("four regions, none is locked", lambda: all(count(4)))
        time.sleep(0.3)
        T.check("no message then", unlike(a, picture(r, area)) < 300, unlike(a, picture(r, area)))
        for lock in (3, 1):  # the second time it is the one that is shown
            row(4, f'r.SetMediaItemInfo_Value(I({lock}),"C_LOCK",1)')
            a = picture(r, area)
            p.quantize()
            T.until(
                f"region {lock} is locked: the others are quantized",
                lambda: (
                    [bool(p.marks(i)) for i in (1, 2, 3, 4)] == [i != lock for i in (1, 2, 3, 4)]
                ),
                lambda: count(4),
            )
            T.check(
                "one step, and the panel says which one was left out",
                p.undo() == "Quantize audio" and unlike(a, picture(r, area)) > 600,
                (p.undo(), unlike(a, picture(r, area))),
            )
            p.quantize()
            T.until(
                "Quantize once more: they are off again",
                lambda: not any(count(4)) and p.undo() == "Quantize off",
                lambda: (count(4), p.undo()),
            )
            p.type("strength", "70")
            T.until(
                "the same with a setting",
                lambda: (
                    [p.setting("strength", i) for i in (1, 2, 3, 4)]
                    == [None if i == lock else "70" for i in (1, 2, 3, 4)]
                ),
                lambda: [p.setting("strength", i) for i in (1, 2, 3, 4)],
            )
            p.slide("strength", 70 if lock == 3 else 100, 30)
            T.until(
                "and with a slider",
                lambda: (
                    all(int(p.setting("strength", i) or 99) < 40 for i in (1, 2, 3, 4) if i != lock)
                    and not p.marks(lock)
                    and p.undo() == "Flex strength"
                ),
                lambda: [p.setting("strength", i) for i in (1, 2, 3, 4)],
            )
        # the first one cannot be flexed at all
        back = "r.SetTakeStretchMarker(K(1),-1,0,0) r.SetTakeStretchMarker(K(1),-1,1,1.5) r.SetTakeStretchMarker(K(1),-1,2,1) "
        why = 'Left out: "Drums 1". The stretch markers of this region play it backwards. Flex cannot work with them.'
        row(6, back)
        T.check(
            "six regions, the first plays backwards: the second is shown",
            {"Drums 2", "2 of 6 selected"} <= set(p.words()),
            list(p.words()),
        )
        m = p.marks(1)
        p.quantize()
        T.until(
            "Quantize changes the five others",
            lambda: count(6) == [False] + [True] * 5,
            lambda: count(6),
        )
        w = p.words()
        T.check(
            "one step, the first is as it was, and the panel says why",
            p.undo() == "Quantize audio" and p.marks(1) == m and why in w,
            (p.undo(), list(w)),
        )
        k.click(BEFORE, Y)
        time.sleep(0.6)
        T.check(
            "the arrow back passes it by",
            {"Drums 6", "6 of 6 selected"} <= set(p.words()),
            list(p.words()),
        )
        pick(X0 + 175, Y, "Show Next Selected")
        time.sleep(0.6)
        T.check(
            "Show Next Selected too",
            {"Drums 2", "2 of 6 selected"} <= set(p.words()),
            list(p.words()),
        )
        p.type("strength", "70")
        T.until(
            "a setting: the five",
            lambda: [p.setting("strength", i) for i in range(1, 7)] == [None] + ["70"] * 5,
            lambda: [p.setting("strength", i) for i in range(1, 7)],
        )
        p.power()
        T.until(
            "Flex off: the five",
            lambda: not any(count(6)) and p.undo() == "Flex off" and p.marks(1) == m,
            p.undo,
        )
        p.L("r.SelectAllMediaItems(0,false) r.SetMediaItemSelected(I(1),true) r.UpdateArrange()")
        time.sleep(0.8)
        T.check("alone it says why", why[21:] in p.words(), list(p.words()))
        row(4)
        p.L("r.SelectAllMediaItems(0,false) r.SetMediaItemSelected(I(2),true) r.UpdateArrange()")
        time.sleep(0.8)
        p.L(back.replace("K(1)", "K(2)") + "r.UpdateArrange()")
        time.sleep(1)
        p.L("r.SelectAllMediaItems(0,true) r.SetEditCurPos(7,false,false) r.UpdateArrange()")
        time.sleep(1)
        T.check(
            "the playhead stands in one that cannot be flexed: another one is shown",
            "1 of 4 selected" in p.words(),
            list(p.words()),
        )
        # verse and chorus of three microphones
        # the regions are numbered track by track: 1 and 2 are the verse and the chorus of the first
        # microphone
        q = [
            clicks(r.dir + f"/mic{i}.wav", [t + i * 0.0005 for t in HITS], 4.05, amp=0.4 + 0.2 * i)
            for i in range(3)
        ]
        p.L(
            "clear() "
            + " ".join(f'add([[{x}]],2,4,"Mic {i + 1}")' for i, x in enumerate(q))
            + " "
            + " ".join(
                f'do local it=r.AddMediaItemToTrack(T({i + 1})) local q=r.AddTakeToMediaItem(it) r.SetMediaItemTake_Source(q,r.PCM_Source_CreateFromFile([[{x}]])) r.SetMediaItemInfo_Value(it,"D_POSITION",6.03) r.SetMediaItemInfo_Value(it,"D_LENGTH",4) end'
                for i, x in enumerate(q)
            )
            + " done()"
        )
        time.sleep(1.2)
        p.quantize()
        T.until(
            "verse and chorus of three microphones: all six",
            lambda: all(count(6)),
            lambda: count(6),
        )
        w = [p.marks(i) for i in range(1, 7)]
        same = lambda a, b: (
            len(a) == len(b)
            and all(abs(x[0] - y[0]) < 2e-4 and abs(x[1] - y[1]) < 2e-4 for x, y in zip(a, b))
        )
        T.check(
            "the microphones of each part stay together to the sample, the two parts are different",
            same(w[0], w[2])
            and same(w[0], w[4])
            and same(w[1], w[3])
            and same(w[1], w[5])
            and not same(w[0], w[1]),
            w[:2],
        )
        T.check("one step", p.undo() == "Quantize audio", p.undo())
        # long files: a command waits for all
        x = [
            clicks(
                r.dir + f"/long{i}.wav",
                [0.25 * j + (0.02 if j % 2 else -0.014) for j in range(1, 470)],
                118,
                ch=2,
            )
            for i in range(3)
        ]
        p.hold(True)
        p.L(
            "clear() "
            + " ".join(f'add([[{f_}]],{2 + 120 * i},118,"Long {i + 1}")' for i, f_ in enumerate(x))
            + " done()"
        )
        time.sleep(0.5)
        p.quantize()
        time.sleep(0.2)
        T.check(
            "three long files: while it listens Quantize writes nothing",
            p.undo() == "base",
            p.undo(),
        )
        p.hold(False)
        T.until(
            "when all three are heard they are quantized together",
            lambda: all(len(p.marks(i)) > 300 for i in (1, 2, 3)),
            lambda: [len(p.marks(i)) for i in (1, 2, 3)],
            60,
        )
        T.check("one step", p.undo() == "Quantize audio", p.undo())
        p.clean()


def along(T):
    """regions that were flexed together come in by themselves"""
    with lab_(True) as r:
        p = Panel(T, r)
        k = p.k
        f = p.region()
        p.open()
        only = lambda i: (
            p.L(
                f"r.SelectAllMediaItems(0,false) r.SetMediaItemSelected(I({i}),true) r.UpdateArrange()"
            ),
            time.sleep(0.8),
        )
        lane = lambda n: (X0 + SIDE + 20, Y0 + 72 + 72 * n + 20, 1900, Y0 + 72 + 72 * n + 70)
        wave_ = lambda n: sum(v > 105 for v in picture(r, lane(n)).convert("L").tobytes())
        p.L(
            f'clear() add([[{f}]],2,4,"Kick") add([[{f}]],2,4,"Snare") add([[{f}]],2,2,"Hat") add([[{f}]],2,4,"Room") done()'
        )
        time.sleep(1.2)
        p.quantize()
        T.until("four microphones are quantized", lambda: all(p.marks(i) for i in (1, 2, 3, 4)))
        w = p.marks(2)
        T.check(
            "all four are selected: the panel says so",
            "4 regions as one" in p.words(),
            list(p.words()),
        )
        only(2)
        T.check(
            "one is selected: how many more change with it",
            "1 selected, 3 more move along" in p.words(),
            list(p.words()),
        )
        p.power()
        T.until(
            "only the second is selected: Flex off is for all four",
            lambda: not any(p.marks(i) for i in (1, 2, 3, 4)),
            lambda: [len(p.marks(i)) for i in (1, 2, 3, 4)],
        )
        p.power()
        T.until("and on", lambda: all(p.marks(i) for i in (1, 2, 3, 4)) and p.marks(2) == w)
        k.drag(p.x(4), p.y(), p.x(4) + 30, p.y(), ("cmd",))
        T.until(
            "a line dragged there moves the hit in all of them",
            lambda: p.undo() == "Move hit" and p.marks(1) == p.marks(2) == p.marks(4) != w,
            p.undo,
        )
        # the third is only two seconds long: behind its end the lane is as dark as beside the regions
        # between two lines; the edge beside the regions
        k.move(5, 5)
        time.sleep(0.5)
        i = picture(r, (X0, Y0, 1920, Y0 + 375))
        at = lambda x, y: i.getpixel((x, y))
        y = [Y0 + 72 + 72 * n + 60 for n in range(4)]
        # at the right it may be outside the screen, see RIGHT
        x = [int(p.x(5.07)) - X0, SIDE + 5 if STRIP else 1920 - X0 - 5]
        c = [[at(q, v - Y0) for q in x] for v in y]
        T.check(
            "the short region is the third lane; behind its end the lane is empty, no tint and no wave",
            max(abs(a - b) for a, b in zip(*c[2])) < 14
            and all(max(abs(a - b) for a, b in zip(*c[n])) > 14 for n in (0, 1, 3)),
            c,
        )
        # one that came along is locked: said before anybody drags
        bar = lambda: (
            k.move(5, 5),
            time.sleep(0.5),
            picture(r, (X0 + SIDE + 40, Y0 + 37, X0 + SIDE + 700, Y0 + 61)),
        )[2]
        only(1)
        b = bar()
        p.L('r.SetMediaItemInfo_Value(I(4),"C_LOCK",1) r.UpdateArrange()')
        time.sleep(0.8)
        T.check(
            "one of the companions is locked: a banner, before anything is touched",
            unlike(b, bar()) > 1500,
            unlike(b, bar()),
        )
        m = p.marks(1)
        p.quantize()
        time.sleep(0.4)
        T.check("nothing is written", p.marks(1) == m)
        p.L('r.SetMediaItemInfo_Value(I(4),"C_LOCK",0) r.UpdateArrange()')
        time.sleep(0.8)
        T.check("unlocked: the banner is gone", unlike(b, bar()) < 200, unlike(b, bar()))
        # REAPER's own lock settings
        for cmd, what in ((40576, "regions"), (41854, "stretch markers")):
            p.L(
                f"if r.GetToggleCommandState(1135)==0 then r.Main_OnCommand(1135,0) end if r.GetToggleCommandState({cmd})==0 then r.Main_OnCommand({cmd},0) end"
            )
            time.sleep(0.8)
            T.check(
                f"REAPER locks {what}: a banner at once", unlike(b, bar()) > 1500, unlike(b, bar())
            )
            p.L(f"r.Main_OnCommand({cmd},0) r.Main_OnCommand(1135,0)")
            time.sleep(0.8)
            T.check("and it goes away", unlike(b, bar()) < 200, unlike(b, bar()))
        # moved away it is a region of its own
        p.L(
            'r.SetMediaItemInfo_Value(I(4),"D_POSITION",2.5) r.UpdateArrange() r.Undo_OnStateChangeEx2(0,"away",4,-1)'
        )
        time.sleep(0.8)
        m = p.marks(4)
        p.power()
        T.until(
            "one was moved away: it stays out",
            lambda: not p.marks(1) and not p.marks(3) and p.marks(4) == m,
            lambda: [len(p.marks(i)) for i in (1, 2, 3, 4)],
        )
        p.clean()


def fits(T):
    """does the grid fit? 120 bpm: a quarter is .5 s, an eighth triplet .1667 s, a sixteenth .125 s"""
    AMBER = (255, 184, 46)
    with lab_(True) as r:
        p = Panel(T, r)
        k = p.k
        R = __import__("random").Random(3)
        j = lambda: R.gauss(0, 0.003)
        HINT = (X0 + 125, Y0 + 357)
        pic = (X0 + 14, Y0 + 238, X0 + 236, Y0 + 328)
        hint = (X0 + 14, Y0 + 347, X0 + 236, Y0 + 367)
        text = lambda: sum(v > 120 for v in picture(r, hint).convert("L").tobytes())
        rest = lambda: (k.move(5, 5), time.sleep(0.6))
        shuffle = [0.5 * b + x + j() for b in range(16) for x in (0, 1 / 3)][1:]
        p.region(shuffle, len=8)
        p.open()
        rest()
        T.check("a shuffle at 1/16: something is offered below the picture", text() > 150, text())
        T.check("and the picture is not green", green(picture(r, pic)) < 20, green(picture(r, pic)))
        T.check(
            "Quantize is off: it is said in grey",
            max(p.words()["Fits 1/8 Triplet better"]) - min(p.words()["Fits 1/8 Triplet better"])
            < 12,
            p.words().get("Fits 1/8 Triplet better"),
        )
        k.click(*HINT)
        T.until(
            "one click: the grid is 1/8 Triplet, one step",
            lambda: p.setting("grid") == "1/8T" and p.undo() == "Flex grid",
            lambda: (p.setting("grid"), p.undo()),
        )
        T.check(
            "Quantize was off and stays off, nothing moves",
            p.setting("quantize") == "no" and not p.marks() and near(p.heard(), shuffle, 0.001),
            (p.setting("quantize"), p.marks()),
        )
        rest()
        T.check(
            "now it fits: green, and nothing is offered any more",
            green(picture(r, pic)) > 400 and text() < 20,
            (green(picture(r, pic)), text()),
        )
        p.region(shuffle, len=8)
        p.quantize()
        T.until("quantized to 1/16", lambda: p.setting("grid") == "1/16" and len(p.marks()) > 8)
        rest()
        T.check(
            "near to the lines, but still not green",
            green(picture(r, pic)) < 20,
            green(picture(r, pic)),
        )
        T.check(
            "Quantize is on: the better grid is offered in amber",
            p.words().get("Fits 1/8 Triplet better") == AMBER,
            p.words(),
        )
        p.type("leave", "0")
        time.sleep(0.5)
        k.click(*HINT)
        tri = [0.5 * b + x for b in range(16) for x in (0, 1 / 3)][1:]
        T.until(
            "the same click while Quantize is on: all hits on the triplets",
            lambda: near(p.heard(), tri),
            lambda: (p.heard(), tri),
        )
        T.check("one step", p.undo() == "Flex grid", p.undo())
        # a sixteenth swing: the second one of each pair at 62 % of an eighth
        s = [0.25 * i + x + j() / 3 for i in range(16) for x in (0, 0.155)][1:]
        p.region(s)
        rest()
        k.click(*HINT)
        T.until(
            "swung sixteenths: 1/16 with a swing of 60 to 64 %",
            lambda: p.setting("grid") == "1/16" and 60 <= int(p.setting("swing") or 0) <= 64,
            lambda: (p.setting("grid"), p.setting("swing")),
        )
        # none
        x = 0
        w = []
        while len(w) < 26:
            x += R.uniform(0.09, 0.5)
            w.append(x)
        # the same places at nine tenths of the speed: only there an attack can still be heard twice
        SLOW = 'r.SetMediaItemTakeInfo_Value(K(1),"D_PLAYRATE",.9)'
        slow = lambda l, **kw: p.region([v * 0.9 for v in l], more=SLOW, **kw)
        slow(w, len=x + 0.3)
        rest()
        T.check(
            "hits without any time: a sentence, no green",
            text() > 100 and green(picture(r, pic)) < 20,
            (text(), green(picture(r, pic))),
        )
        k.click(*HINT)
        time.sleep(0.4)
        T.check("a click on it does nothing", p.undo() == "base", p.undo())
        # a piece that gets more than 2.1 times as long, and hits without any time
        i = next(i for i in range(5, 20) if w[i + 1] - w[i] > 0.25 and w[i] - w[i - 1] > 0.2)
        sees = lambda: [
            (q, c)
            for q, c in p.words().items()
            if q in ("These hits follow no grid", "Long stretches: use Default")
        ]
        grey = sees()
        a = (RIGHT - X0 - SIDE - 2 * EDGE) / (x + 0.3)
        at = lambda t: X0 + SIDE + EDGE + t * a
        k.drag(at(w[i]), p.y(), at(w[i - 1] + 0.03), p.y(), ("cmd",))
        k.drag(at(w[i + 1]), p.y(), at(w[i + 1] + w[i] - w[i - 1]), p.y(), ("cmd",))
        time.sleep(0.5)
        T.check(
            "no grid, and a very long stretch too: no grid is the more important one",
            [q for q, c in sees()] == ["These hits follow no grid"]
            and p.L('return r.GetMediaItemTakeInfo_Value(K(1),"D_PLAYRATE")') == "0.9",
            (p.marks(), sees()),
        )
        T.check(
            "in grey while Quantize is off",
            len(grey) == 1 and max(grey[0][1]) - min(grey[0][1]) < 12,
            grey,
        )
        p.region(w, len=x + 0.3)
        p.quantize()
        T.until("Quantize all the same", lambda: p.undo() == "Quantize audio" and p.marks(), p.undo)
        T.check("now it is said in amber", sees() == [("These hits follow no grid", AMBER)], sees())

        # what else the engine may say, made up here: one sentence at a time, the most important
        # first, each in its full length
        def says(fit, **k_):
            p.L(
                f'r.SetExtState("ReaPertinoTest","fit","{fit}",false) r.SelectAllMediaItems(0,false) r.UpdateArrange()'
            )
            time.sleep(0.4)
            p.L("r.SelectAllMediaItems(0,true) r.UpdateArrange()")
            time.sleep(0.6)
            w = p.words()
            return [
                q
                for q in w
                if q in ALL or q.startswith(("Fits", "All ", "Soft", "Too", "These", "Long"))
            ]

        early = [0.25 * (i + 1) - 0.025 + R.gauss(0, 0.002) for i in range(15)]
        p.region(early)
        NONE, FIT, ALL_, LOOSE = (
            "These hits follow no grid",
            "Fits 1/8 Triplet better",
            "All 25 ms early: move region",
            "Too loose for 1/16",
        )
        ALL = (NONE, FIT, ALL_, LOOSE)
        for fit, want in (
            ("fit=.8 shift=-25 loose=no better=no", NONE),
            ("fit=.8 better=no shift=-25 loose=1", ALL_),
            ("fit=.2 better=no shift=-25 loose=1", ALL_),
            ("fit=.8 better=no shift=no loose=1", LOOSE),
            ("fit=.2 better=no shift=no loose=no", None),
        ):
            v = says(fit)
            T.check(f"the engine says {fit}: {want or 'nothing'}", v == ([want] if want else []), v)
        says("fit=.2 better=no shift=-25 loose=1")
        m = p.heard()
        k.click(*HINT)
        T.until(
            "one click: the region is 25 ms later, one step",
            lambda: (
                p.undo() == "Move region to grid"
                and abs(float(p.L('return r.GetMediaItemInfo_Value(I(1),"D_POSITION")')) - 2.025)
                < 0.004
            ),
            lambda: (p.undo(), p.L('return r.GetMediaItemInfo_Value(I(1),"D_POSITION")')),
        )
        T.check("nothing is stretched", not p.marks() and near(p.heard(), m, 0.001), p.marks())
        p.L("r.Undo_DoUndo2(0)")
        time.sleep(0.6)
        T.check(
            "undone",
            p.undo() == "base"
            and abs(float(p.L('return r.GetMediaItemInfo_Value(I(1),"D_POSITION")')) - 2) < 1e-9,
            p.undo(),
        )
        # the same while Quantize is on: afterwards the hits still are on the grid of the project,
        # though the region stands elsewhere
        p.quantize()
        T.until("Quantize", lambda: len(p.marks()) > 10)
        pos = lambda: float(p.L('return r.GetMediaItemInfo_Value(I(1),"D_POSITION")'))
        line = lambda: max(
            abs((t + pos()) / 0.125 - round((t + pos()) / 0.125)) * 125 for t in p.places(early)
        )
        k.click(*HINT)
        T.until(
            "Quantize is on: the region moves, one step",
            lambda: p.undo() == "Move region to grid" and abs(pos() - 2.025) < 0.004,
            lambda: (p.undo(), pos()),
        )
        T.check("and every hit is on its line", line() <= LEAVE + 1, line())
        p.L("r.Undo_DoUndo2(0)")
        time.sleep(0.6)
        T.check(
            "that was one step",
            p.undo() == "Quantize audio" and abs(pos() - 2) < 1e-9,
            (p.undo(), pos()),
        )
        f = clicks(r.dir + "/early.wav", early, 4.05)
        p.L(
            f'clear() add([[{f}]],2,4,"A") add([[{f}]],2,4,"B") r.SetExtState("ReaPertinoTest","fit","fit=.2 better=no shift=25",false) done()'
        )
        time.sleep(1.2)
        w = p.words()
        T.check(
            "late, and two regions that belong together",
            "All 25 ms late: move regions" in w,
            list(w),
        )
        # a take that was cut: its pieces touch, so they go together, and one alone would leave a gap
        cut = lambda chosen: (
            p.L(
                f'clear() add([[{f}]],2,4,"A") r.SplitMediaItem(I(1),3.9) r.SetExtState("ReaPertinoTest","fit","fit=.2 better=no shift=25",false) done() r.SelectAllMediaItems(0,false) for i=1,{chosen} do r.SetMediaItemSelected(I(i),true) end r.UpdateArrange()'
            ),
            time.sleep(1.2),
            p.words(),
        )[-1]
        at = lambda: [
            round(float(x), 4)
            for x in p.L(
                'return r.GetMediaItemInfo_Value(I(1),"D_POSITION").." "..r.GetMediaItemInfo_Value(I(2),"D_POSITION")'
            ).split()
        ]
        w = cut(2)
        T.check(
            "two pieces of a cut take, both selected: the button is for both",
            "All 25 ms late: move regions" in w,
            list(w),
        )
        t = p.tip(*HINT)
        T.check("the tip says so", t.endswith("The selected region that touches it goes along"), t)
        k.click(*HINT)
        T.until(
            "one click: both go, no gap, one step",
            lambda: p.undo() == "Move region to grid" and at() == [1.975, 3.875],
            lambda: (p.undo(), at()),
        )
        p.L("r.Undo_DoUndo2(0)")
        time.sleep(0.6)
        T.check("undone: both", p.undo() == "base" and at() == [2, 3.9], (p.undo(), at()))
        p.quantize()
        T.until(
            "Quantize for both",
            lambda: p.undo() == "Quantize audio" and len(p.marks(1)) > 3 and len(p.marks(2)) > 3,
            lambda: (p.undo(), p.marks(1), p.marks(2)),
        )
        k.click(*HINT)
        T.until(
            "Quantize is on: both go, one step",
            lambda: p.undo() == "Move region to grid" and at() == [1.975, 3.875],
            lambda: (p.undo(), at()),
        )
        T.check(
            "and both are still quantized",
            len(p.marks(1)) > 3 and len(p.marks(2)) > 3,
            (p.marks(1), p.marks(2)),
        )
        # until that sentence is gone
        w = cut(1)
        T.check("one of them selected", "All 25 ms late: move region" in w, list(w))
        k.click(*HINT)
        T.until(
            "it stays, and the panel says why",
            lambda: any(x.startswith("It touches the region next to it") for x in p.words()),
            lambda: list(p.words()),
        )
        T.check("nothing has changed", p.undo() == "base" and at() == [2, 3.9], (p.undo(), at()))
        time.sleep(6)
        p.L('r.SetExtState("ReaPertinoTest","fit","",false)')
        # loose, but right
        l = [0.25 * i + R.gauss(0, 0.012) for i in range(1, 16)]
        p.region(l)
        rest()
        T.check(
            "played loosely on the grid: nothing is said, the picture has its colours",
            text() < 20 and green(picture(r, pic)) > 150,
            (text(), green(picture(r, pic))),
        )
        p.region([0.5, 1.02, 1.5])
        rest()
        T.check("three hits: nothing is said", text() < 20, text())
        # pulled very long: the sound
        flag = lambda: (
            int(float(p.L('return r.GetMediaItemTakeInfo_Value(K(1),"I_STRETCHFLAGS")'))) & 7
        )
        p.region([0.5, 1, 2, 2.5, 3])
        k.drag(p.x(POS + 0.5), p.y(), p.x(POS + 0.1), p.y(), ("cmd",))
        T.until("a hit at .1", lambda: p.undo() == "Move hit")
        rest()
        T.check(
            "1 to .1: 1.8 times as long, nothing is said",
            text() < 20 and flag() == 5,
            (text(), flag()),
        )
        k.drag(p.x(POS + 1), p.y(), p.x(POS + 1.4), p.y(), ("cmd",))
        T.until("1.4 to .1: 2.6 times as long", lambda: p.at(1) and p.at(1) > 1.38, p.marks)
        rest()
        T.check(
            "at the speed it was recorded nothing is said: the attack is heard once",
            text() < 20 and flag() == 5,
            (text(), flag()),
        )
        slow([0.5, 1, 2, 2.5, 3])
        k.drag(p.x(POS + 0.5), p.y(), p.x(POS + 0.1), p.y(), ("cmd",))
        T.until("slower, a hit at .1", lambda: p.undo() == "Move hit")
        rest()
        T.check("1 to .1 there: nothing yet", text() < 20 and flag() == 5, (text(), flag()))
        k.drag(p.x(POS + 1), p.y(), p.x(POS + 1.4), p.y(), ("cmd",))
        T.until("1.4 to .1 there", lambda: p.at(0.9) and p.at(0.9) > 1.38 * 0.9, p.marks)
        rest()
        T.check(
            "an attack may be heard twice: it is offered to change the sound", text() > 150, text()
        )
        k.click(*HINT)
        T.until(
            "one click: Default",
            lambda: flag() == 0 and p.undo() == "Flex sound",
            lambda: (flag(), p.undo()),
        )
        rest()
        T.check("nothing is said any more", text() < 20, text())
        p.clean()


def feel(T):
    """a drummer: eighths over 16 bars at 120, two and four 18 ms late, all of it loose by 3 ms"""
    with lab_(True) as r:
        # the file begins 20 ms before the first hit
        p = Panel(T, r)
        k = p.k
        R = __import__("random").Random(4)
        beat = lambda i: 18 if i % 8 in (2, 6) else 0
        off = [beat(i) + max(-7, min(7, R.gauss(0, 3))) for i in range(128)]
        h = [0.25 * i + (o + 20) / 1000 for i, o in enumerate(off)]
        play = lambda l=h, pos=1.98: p.region(l, pos=pos, len=32.2)
        play()
        p.open()
        SAY = r"2 and 4 are 1[789] ms late: keep it"
        said = lambda: [x for x in p.words() if re.fullmatch(SAY, x)]
        time.sleep(1)
        T.check("it is offered to keep the feel", len(said()) == 1, list(p.words()))
        late = lambda: [(t - (0.25 * i + 0.02)) * 1000 for i, t in enumerate(p.places(h))]
        mean = lambda l: sum(l) / len(l)
        two = lambda l: [v for i, v in enumerate(l) if i % 8 in (2, 6)]
        rest = lambda l: [v for i, v in enumerate(l) if i % 8 not in (2, 6)]
        p.quantize()
        T.until(
            "Quantize without it: two and four are on the line too, but for a few ms",
            lambda: p.undo() == "Quantize audio" and max(map(abs, two(late()))) <= LEAVE + 1,
            lambda: two(late()),
        )
        p.L("r.Undo_DoUndo2(0)")
        time.sleep(0.8)
        k.click(X0 + 125, Y0 + 357)
        T.until(
            "one click: the feel is kept, Quantize stays off, nothing moves",
            lambda: (
                p.undo() == "Flex feel"
                and p.setting("feel") == "yes"
                and p.setting("quantize") == "no"
                and not p.marks()
            ),
            lambda: (p.undo(), p.setting("feel")),
        )
        T.check("nothing is offered any more", not said())
        p.type("leave", "0")
        T.until(
            "quantized with the feel", lambda: p.setting("quantize") == "yes" and p.marks(), p.undo
        )
        l = late()
        T.check(
            "two and four are 18 ms late, each of them the same",
            abs(mean(two(l)) - 18) < 1.5 and max(two(l)) - min(two(l)) < 1.5,
            (mean(two(l)), min(two(l)), max(two(l))),
        )
        T.check(
            "all others are on the line", max(map(abs, rest(l))) < 2, (min(rest(l)), max(rest(l)))
        )
        w = p.words()
        T.check(
            "the numbers count from the usual place: no hit is off",
            not [x for x in w if re.fullmatch(r"[+-]\d+", x) and abs(int(x)) > 1],
            list(w),
        )
        T.check(
            "and the average too", any(x.endswith("0 ms off their usual place") for x in w), list(w)
        )
        pic = picture(r, (X0 + 14, Y0 + 245, X0 + 236, Y0 + 345))
        T.check(
            "the picture: green, and amber marks at the line and 18 ms beside it",
            green(pic) > 150
            and len(
                {
                    x
                    for x in range(222)
                    if sum(
                        a > 170 and 100 < b < 200 and c < 110 and a > b + 25
                        for a, b, c in (pic.getpixel((x, y)) for y in range(100))
                    )
                    > 30
                }
            )
            >= 2,
            green(pic),
        )
        OUT and picture(r).save(f"{OUT}/{VAR}-feel.png")
        k.click(X0 + 111, p.row("feel"))
        T.until(
            "the switch in the settings: off, all on the line",
            lambda: p.undo() == "Flex feel" and max(map(abs, late())) < 1,
            lambda: (p.undo(), max(map(abs, late()))),
        )
        k.click(X0 + 111, p.row("feel"))
        T.until("and on", lambda: p.setting("feel") == "yes" and mean(two(late())) > 15, p.undo)
        # it listens to 32 seconds first
        early = [
            t - 2 * (v - 0.0) / 1000 if i % 8 in (2, 6) else t
            for i, (t, v) in enumerate(zip(h, off))
        ]
        play(early)
        T.until(
            "the same drummer early",
            lambda: any(
                re.fullmatch(r"2 and 4 are 1[789] ms early: keep it", x) for x in p.words()
            ),
            lambda: list(p.words()),
            timeout=20,
        )
        # flams: a soft second attack 30 ms behind the hit goes with it
        f = [t + 0.02 for i in range(8) for t in (0.5 * i, 0.5 * i + 0.03)]
        path = r.dir + "/flam.wav"
        clicks(path, [0.5 * i + 0.02 + (0.02 if i % 2 else 0) for i in range(8)], 4.3)
        q = wave.open(path)
        d = list(struct.unpack(f"<{q.getnframes()}h", q.readframes(q.getnframes())))
        q.close()
        for i in range(8):
            a = round((0.5 * i + 0.05 + (0.02 if i % 2 else 0)) * 48000)
            for j in range(1400):
                d[a + j] = max(
                    -32000,
                    min(
                        32000,
                        d[a + j]
                        + int(
                            14000 * math.exp(-j / 200) * math.sin(2 * math.pi * 2300 * j / 48000)
                        ),
                    ),
                )
        q = wave.open(path, "wb")
        q.setnchannels(1)
        q.setsampwidth(2)
        q.setframerate(48000)
        q.writeframes(struct.pack(f"<{len(d)}h", *d))
        q.close()
        p.L(f"clear() add([[{path}]],1.98,4.25) done()")
        time.sleep(1.2)
        w = p.words()
        T.check(
            "the second attacks are found too",
            any(x.isdigit() and 12 <= int(x) <= 16 for x in w),
            list(w),
        )
        T.check(
            "the second ones have no number and are no mistake",
            not [x for x in w if re.fullmatch(r"[+-](2[5-9]|3[0-9]|4[0-9]|5[0-9])", x)],
            list(w),
        )
        T.check(
            "the average counts the 8 hits only: half of them 20 ms late",
            any(re.match(r"(9|10|11) ms off on average", x) for x in w),
            list(w),
        )
        p.clean()


def players(T):
    """drums with two microphones and a bass player beside them"""
    with lab_(True) as r:
        p = Panel(T, r)
        k = p.k
        R = __import__("random").Random(6)
        drums = [0.25 * (i + 1) + R.gauss(0, 0.012) for i in range(62)]
        bass = [0.25 * (i + 1) + R.gauss(0, 0.012) for i in range(62)]
        fs = [
            clicks(r.dir + "/kick.wav", drums, 16.05),
            clicks(r.dir + "/over.wav", [t + 0.002 for t in drums], 16.05, amp=0.4),
            clicks(r.dir + "/bass.wav", bass, 16.05),
        ]
        p.region()
        p.open()
        n = ["Kick", "Overhead", "Bass"]
        three = lambda: (
            p.L(
                "clear() " + " ".join(f'add([[{f}]],2,16,"{m}")' for f, m in zip(fs, n)) + " done()"
            ),
            time.sleep(2),
        )
        p.L('r.SetExtState("ReaPertinoTest","parts","split",false)')
        three()
        w = p.words()
        T.check(
            "drums and bass are selected: two that are flexed for themselves",
            "Player 1 of 2" in w
            and "2 regions as one" in w
            and not any("selected" in x for x in w),
            list(w),
        )
        tip = p.tip(X0 + 760, Y0 + 18)
        T.check(
            "the tip has the names of the regions of this player",
            re.match(r"Player 1 of 2:\nKick\nOverhead\n", tip) and "Bass" not in tip,
            tip,
        )
        same = lambda i, j: (
            len(p.marks(i)) == len(p.marks(j))
            and all(abs(a - c) < 2e-4 for (a, _), (c, _) in zip(p.marks(i), p.marks(j)))
        )
        off = lambda i, l: max(abs(q - round(q / 0.125) * 0.125) for q in p.places(l, i)) * 1000
        p.quantize()
        T.until(
            "Quantize: all three",
            lambda: all(len(p.marks(i)) > 20 for i in (1, 2, 3)),
            lambda: [len(p.marks(i)) for i in (1, 2, 3)],
        )
        T.check("one step", p.undo() == "Quantize audio", p.undo())
        T.check(
            "the two microphones have the same time, the bass its own",
            same(1, 2) and not same(1, 3),
        )
        T.check(
            "each player is on the grid by his own hits",
            off(1, drums) <= LEAVE + 1 and off(3, bass) <= LEAVE + 1,
            (off(1, drums), off(3, bass)),
        )

        def pick(entry):
            p.L(
                f'r.SetExtState("ReaPertinoTest","menu","",false) r.SetExtState("ReaPertinoTest","pick","{entry}",false)'
            )
            k.move(X0 + 95, Y0 + 18)
            time.sleep(0.25)
            k.button(1, 1)
            k.seen()
            k.button(1, 0)
            k.seen()
            time.sleep(1.2)
            return p.L('return r.GetExtState("ReaPertinoTest","menu")')

        m = pick("Flex Together")
        T.until(
            "Functions > Flex Together: the bass goes with the drums from now on",
            lambda: same(1, 3) and same(1, 2) and p.marks(1),
            lambda: (p.undo(), m),
        )
        T.check("one step", p.undo() == "Flex together", p.undo())
        w = p.words()
        T.check(
            "they are one now",
            "3 regions as one" in w and not any("Player" in x or "selected" in x for x in w),
            list(w),
        )
        p.L("r.Undo_DoUndo2(0)")
        time.sleep(1)
        T.check("undone: two again", "Player 1 of 2" in p.words(), list(p.words()))
        pick("Flex Separately")
        T.until(
            "Flex Separately: each microphone for itself, one step",
            lambda: p.undo() == "Flex separately",
            p.undo,
        )
        T.check("three now", "Player 1 of 3" in p.words(), list(p.words()))
        p.L("r.SelectAllMediaItems(0,false) r.SetMediaItemSelected(I(2),true) r.UpdateArrange()")
        time.sleep(1)
        m = p.marks(1)
        p.power()
        T.until(
            "the second alone: Flex off is for this one only",
            lambda: p.undo() == "Flex off" and p.marks(1) == m and p.marks(2) != m,
            p.undo,
        )
        # a command in the same moment as the selection
        three()
        p.L("r.SelectAllMediaItems(0,false) r.UpdateArrange()")
        time.sleep(0.6)
        p.L("r.SelectAllMediaItems(0,true) r.UpdateArrange()")
        p.quantize()
        T.until(
            "selected and quantized at once", lambda: all(len(p.marks(i)) > 20 for i in (1, 2, 3))
        )
        T.check("the players are told apart all the same", same(1, 2) and not same(1, 3))
        p.clean()

        # the engine is in doubt, made up here: they stay together, and the panel asks
        def doubt():
            p.L('r.SetExtState("ReaPertinoTest","parts","maybe",false)')
            three()
            return p.words()

        ASK = "Several players: flex separately"
        p.L('r.SetExtState("ReaPertinoTest","fit","fit=.2 better=no shift=-25 loose=1",false)')
        w = doubt()
        T.check(
            "perhaps several players: they stay one, and that is asked before all else",
            ASK in w
            and "3 regions as one" in w
            and not any(x.startswith(("All ", "Too ", "Player")) for x in w),
            list(w),
        )
        says = lambda fit: (
            p.L(
                f'r.SetExtState("ReaPertinoTest","fit","{fit}",false) r.SelectAllMediaItems(0,false) r.UpdateArrange()'
            ),
            time.sleep(0.5),
            p.L("r.SelectAllMediaItems(0,true) r.UpdateArrange()"),
            time.sleep(1),
            p.words(),
        )[-1]
        w = says("fit=.8 better=no")
        T.check(
            "only that there is no grid is more important",
            ASK not in w and "These hits follow no grid" in w,
            list(w),
        )
        p.L('r.SetExtState("ReaPertinoTest","fit","",false)')
        w = doubt()
        tip = p.tip(X0 + 125, Y0 + 357)
        T.check(
            "the tip has the groups",
            tip.startswith("Kick, Overhead\nBass\nClick, and each one gets their own timing."),
            tip,
        )
        k.click(X0 + 125, Y0 + 357)
        T.until("one click: one step", lambda: p.undo() == "Flex separately", p.undo)
        time.sleep(1)
        w = p.words()
        T.check(
            "two players now, the microphones still one, and it is not asked again",
            "Player 1 of 2" in w and "2 regions as one" in w and ASK not in w,
            list(w),
        )
        p.quantize()
        T.until(
            "each one gets their own timing",
            lambda: (
                same(1, 2)
                and len(p.marks(3)) > 20
                and not same(1, 3)
                and off(1, drums) <= LEAVE + 1
                and off(3, bass) <= LEAVE + 1
            ),
            lambda: [len(p.marks(i)) for i in (1, 2, 3)],
        )
        w = p.words()
        T.check("still not asked", ASK not in w and "Player 1 of 2" in w, list(w))
        p.L("r.Undo_DoUndo2(0) r.Undo_DoUndo2(0)")
        time.sleep(1.2)
        w = p.words()
        T.check(
            "undone: one again, and asked again",
            p.undo() == "base" and ASK in w and "3 regions as one" in w,
            (p.undo(), list(w)),
        )
        pick("Flex Together")
        T.until(
            "Flex Together is the other answer, one step",
            lambda: p.undo() == "Flex together",
            p.undo,
        )
        time.sleep(1)
        w = p.words()
        T.check(
            "they stay one, and it is not asked again",
            ASK not in w and "3 regions as one" in w,
            list(w),
        )
        p.L('r.SetExtState("ReaPertinoTest","parts","",false)')
        # it takes the engine a while to compare them: they are shown as one, a command waits and is
        # done for the players
        p.L(
            'clear() r.SetExtState("ReaPertinoTest","parts","slow",false) '
            + " ".join(f'add([[{f}]],2,16,"{m}")' for f, m in zip(fs, n))
            + " done()"
        )
        time.sleep(0.5)
        p.quantize()
        time.sleep(0.3)
        w = p.words()
        T.check(
            "not known yet: one, and Quantize waits",
            "3 regions as one" in w and any("then Quantize" in x for x in w) and p.undo() == "base",
            (p.undo(), list(w)),
        )
        T.until(
            "then it is done for each player, one step",
            lambda: (
                p.undo() == "Quantize audio"
                and same(1, 2)
                and len(p.marks(3)) > 20
                and not same(1, 3)
            ),
            lambda: (p.undo(), [len(p.marks(i)) for i in (1, 2, 3)]),
        )
        time.sleep(0.6)
        w = p.words()
        T.check(
            "and they are shown as two", "Player 1 of 2" in w and "2 regions as one" in w, list(w)
        )
        p.L("clear() " + " ".join(f'add([[{f}]],2,16,"{m}")' for f, m in zip(fs, n)) + " done()")
        time.sleep(0.5)
        p.type("leave", "30")
        T.check("a setting typed meanwhile waits too", p.undo() == "base", p.undo())
        T.until(
            "and is there for each player",
            lambda: p.setting("leave", 1) == "30" and p.setting("leave", 3) == "30",
            lambda: (p.undo(), p.setting("leave", 1), p.setting("leave", 3)),
        )
        time.sleep(0.6)
        T.check("two players", "Player 1 of 2" in p.words(), list(p.words()))
        p.L('r.SetExtState("ReaPertinoTest","parts","",false)')
        # two players, both split twice, the middle pieces selected: still two, and what the hand did stays
        eng = r.dir + "/" + SCR_DIR + "/reapertino_flex_engine.lua"
        p.L(
            f'clear() add([[{fs[0]}]],2,16,"Kick") add([[{fs[2]}]],2,16,"Bass") local F=dofile([[{eng}]]) F.apart{{{{I(1)}},{{I(2)}}}} done()'
        )
        time.sleep(2)
        p.pos, p.len = 2, 16
        p.quantize()
        T.until(
            "two players, quantized",
            lambda: len(p.marks(1)) > 20 and len(p.marks(2)) > 20 and not same(1, 2),
        )
        n = 30
        at = 2 + p.at(drums[n])
        k.drag(p.x(at), p.y(), p.x(at + 0.11), p.y(), ("cmd",))
        T.until(
            "a hit is moved by hand",
            lambda: p.undo() == "Move hit" and abs(p.at(drums[n]) + 2 - at - 0.11) < 0.012,
            lambda: (p.undo(), p.at(drums[n]), at),
        )
        to = 2 + p.at(drums[n])
        p.L(
            "for _,t in ipairs{7.1,13.1} do for i=r.CountMediaItems(0),1,-1 do r.SplitMediaItem(I(i),t) end end r.SelectAllMediaItems(0,false) r.SetMediaItemSelected(I(2),true) r.SetMediaItemSelected(I(5),true) r.UpdateArrange()"
        )
        time.sleep(2)
        w = p.words()
        T.check(
            "the middle pieces of two players are two, not one",
            "Player 1 of 2" in w and not any("as one" in x for x in w),
            list(w),
        )
        there = lambda: [x + 7.1 for x in p.heard(2) if abs(x + 7.1 - to) < 0.003]
        T.check("the hit is heard where the hand put it", len(there()) == 1, (to, p.heard(2)))
        m = p.marks(2)
        p.type("leave", "30")
        T.until(
            "Leave alone: both change",
            lambda: (
                p.setting("leave", 2) == "30" and p.setting("leave", 5) == "30" and p.marks(2) != m
            ),
            lambda: (p.setting("leave", 2), p.setting("leave", 5)),
        )
        T.check("the hit of the hand is still there", len(there()) == 1, (to, p.heard(2)))
        w = p.words()
        T.check("and they are still two", "Player 1 of 2" in w, list(w))
        p.clean()


def tabs(T):
    """two versions of a song: the regions have the same GUID, and when one is opened after the other in the same tab even the same address"""
    with lab_(True) as r:
        p = Panel(T, r)
        k = p.k
        p.region()
        p.open()
        R = __import__("random").Random(1)
        song = r.dir + "/song.rpp"
        TAB = lambda i: (p.L(f'r.SelectProjectInstance((r.EnumProjects({i},"")))'), time.sleep(0.4))
        new = lambda n: clicks(
            r.dir + f"/take{n}.wav",
            [0.4 * (i + 1) + (0.02 if i % 2 else -0.015) + R.gauss(0, 0.003) for i in range(1700)],
            690,
            sr=24000,
        )
        use = lambda f: p.L(
            f'r.SetMediaItemTake_Source(K(1),r.PCM_Source_CreateFromFile([[{f}]])) r.SelectAllMediaItems(0,true) r.UpdateArrange() r.Undo_OnStateChangeEx2(0,"base",-1,-1)'
        )
        first = clicks(r.dir + "/take0.wav", [0.5, 1], 690, sr=24000)
        p.L(
            f'clear() add([[{first}]],2,680,"Song") done() r.Main_SaveProjectEx(0,[[{song}]],0) r.Main_OnCommand(40859,0) r.Main_openProject([[noprompt:{song}]])',
            timeout=60,
        )
        g = 'return select(2,r.GetSetMediaItemInfo_String(I(1),"GUID","",false))'
        a = p.L(g)
        TAB(0)
        T.check("the same region in two tabs", p.L(g) == a, a)
        # a file for each case: what was heard once is known
        for n, (what, do) in enumerate((("Quantize", p.quantize), ("Flex off", p.power))):
            f = new(n + 1)
            TAB(0)
            if n:
                f0 = f
                p.L("r.Undo_DoUndo2(0)") if p.undo() != "base" else None
            p.hold(True)
            for i in (1, 0):
                TAB(i)
                use(f)
            time.sleep(0.3)
            do()
            time.sleep(0.2)
            T.check(
                f"{what} in the first tab, while it listens: nothing is written yet",
                p.undo() == "base" and any("then " + what in w for w in p.words()),
                (p.undo(), list(p.words())),
            )
            TAB(1)
            T.check(
                "the second tab comes to the front: it says that the command was dropped",
                f"Not done: {what}. Another project came to the front while Flex was listening."
                in p.words(),
                list(p.words()),
            )
            p.hold(False)
            T.until(
                "it has listened", lambda: not any("Listening" in w for w in p.words()), timeout=40
            )
            time.sleep(0.8)
            T.check(
                "the second project stays as it is",
                p.undo() == "base" and not p.marks() and p.setting("grid") is None,
                p.undo(),
            )
            TAB(0)
            time.sleep(1.5)
            T.check(
                "and so does the first: nothing changed, no undo step",
                p.undo() == "base" and not p.marks() and p.setting("grid") is None,
                p.undo(),
            )
            T.until("it is heard", lambda: not any("Listening" in w for w in p.words()), timeout=40)
        p.quantize()
        T.until(
            "Quantize now: at once",
            lambda: p.undo() == "Quantize audio" and len(p.marks()) > 1000,
            p.undo,
        )
        TAB(1)
        T.check("only here", p.undo() == "base" and not p.marks(), p.undo())
        # another version is opened in the same tab, or the same file once more
        import shutil

        other = r.dir + "/other.rpp"
        shutil.copy(song, other)
        for n, (file, says) in enumerate(
            ((other, "Another project file was opened"), (other, "The region got another sound"))
        ):
            p.hold(True)
            use(new(8 + n))
            time.sleep(0.3)
            p.quantize()
            time.sleep(0.2)
            p.L(f"r.Main_openProject([[noprompt:{file}]])", timeout=60)
            T.check(
                f"{['another file is', 'the same file is'][n]} opened in the same tab: the command is dropped too",
                f"Not done: Quantize. {says} while Flex was listening." in p.words(),
                list(p.words()),
            )
            p.hold(False)
            time.sleep(6)
            T.check("and nothing is written", not p.marks() and p.setting("grid") is None, p.undo())
        # saved for the first time meanwhile: that is still the same project
        p.L("r.Main_OnCommand(40859,0)")
        time.sleep(0.4)
        f = new(10)
        p.hold(True)
        p.L(f'add([[{f}]],2,680,"New") done()')
        time.sleep(0.4)
        p.quantize()
        time.sleep(0.2)
        p.L(f"r.Main_SaveProjectEx(0,[[{r.dir}/fresh.rpp]],0)")
        p.hold(False)
        T.until(
            "a new project is saved while it listens: Quantize is done",
            lambda: p.undo() == "Quantize audio" and len(p.marks()) > 1000,
            lambda: (p.undo(), list(p.words())),
            40,
        )
        p.clean()


def notes(T):
    """somebody sings from note to note without a break: nothing gets louder there, and still each note becomes a point"""
    from test_pitch_region import two_voices, voice

    B = [0.3, 0.78, 1.24, 1.79, 2.23, 2.77, 3.26, 3.7]
    N = [
        (a, b, p) for a, b, p in zip(B, B[1:], [57, 59, 61, 62, 64, 62, 59])
    ]  # the notes begin here, up to 40 ms beside the eighths
    with lab_(True) as r:
        p = Panel(T, r)
        k = p.k
        p.region()
        f = voice(r.dir + "/sung.wav", N, LEN + 0.05)
        add = lambda pos: f"add([[{f}]],{pos},{LEN})"

        def fn(e):
            p.L(
                f'r.SetExtState("ReaPertinoTest","menu","",false) r.SetExtState("ReaPertinoTest","pick","{e}",false)'
            )
            k.move(X0 + 95, Y0 + 18)
            time.sleep(0.25)
            k.button(1, 1)
            k.seen()
            k.button(1, 0)
            k.seen()
            time.sleep(0.3)
            return p.L('return r.GetExtState("ReaPertinoTest","menu")')

        near_ = lambda m, b: [x for _, x in m if abs(x - b) < 0.045]
        SET = "Set Hits Where Notes Begin"
        p.L(f"clear() {add(POS)} done()")
        time.sleep(0.6)
        p.open()
        time.sleep(1)
        p.quantize()
        T.until(
            "quantized: without the notes most of them are missed",
            lambda: (
                p.setting("quantize") == "yes"
                and sum(bool(near_(p.marks(), b)) for b in B[1:-1]) <= 2
            ),
            p.marks,
        )
        m = fn(SET)
        T.until(
            "the command is one undo step",
            lambda: p.undo() == "Hits from notes",
            lambda: (p.undo(), m),
            timeout=30,
        )
        T.until(
            "every note has a point where it begins",
            lambda: all(near_(p.marks(), b) for b in B[1:-1]),
            p.marks,
        )
        q = [next(a for a, x in p.marks() if abs(x - b) < 0.045) for b in B[1:-1]]
        T.check(
            "and they are quantized, but for those that are close enough already",
            all(abs(a - round(a / 0.125) * 0.125) <= LEAVE / 1000 + 0.0005 for a in q)
            and sum(abs(a - round(a / 0.125) * 0.125) < 0.0005 for a in q) >= 4,
            q,
        )
        p.one("notes", "Hits from notes", "Quantize audio")
        fn(SET)
        T.until(
            "once more: nothing to add, no undo step",
            lambda: any("Every note has a hit" in w for w in p.words()),
            lambda: list(p.words())[-12:],
        )
        T.check("still the same step", p.undo() == "Hits from notes", p.undo())
        p.L("r.Undo_DoUndo2(0) r.Undo_DoUndo2(0)")
        T.until("undo takes all of it back", lambda: not p.marks(), p.marks)
        p.region()
        time.sleep(0.5)
        fn(SET)
        T.until(
            "clicks are no notes, and it says so",
            lambda: any("No single voice" in w for w in p.words()),
            lambda: list(p.words())[-12:],
        )
        T.check("nothing was written", not p.marks() and p.undo() == "base", p.undo())
        p.L(
            f'clear() {add(POS)} {add(POS + 8)} r.SetMediaItemInfo_Value(I(2),"C_LOCK",1) done() r.SelectAllMediaItems(0,true) r.UpdateArrange()'
        )
        time.sleep(1)
        fn(SET)
        T.until(
            "one of two is locked: it says so",
            lambda: (
                p.undo() == "Hits from notes"
                and any("Left out" in w and "locked" in w for w in p.words())
            ),
            lambda: (p.undo(), list(p.words())[-12:]),
            timeout=20,
        )
        # four seconds of a long file, "loop source" on as REAPER does it: only what is seen is listened to
        with wave.open(f) as w:
            q, d = w.getparams(), w.readframes(w.getnframes())
        with wave.open(r.dir + "/long.wav", "wb") as w:
            w.setparams(q)
            [w.writeframes(d) for _ in range(150)]
        p.L(
            f'clear() add([[{r.dir}/long.wav]],{POS},{LEN}) r.SetMediaItemInfo_Value(I(1),"B_LOOPSRC",1) done()'
        )
        time.sleep(1)
        a = time.time()
        fn(SET)
        T.until(
            "ten minutes of file behind four seconds: no waiting",
            lambda: p.undo() == "Hits from notes",
            p.undo,
            timeout=60,
        )
        T.check("  under 15 seconds", time.time() - a < 15, round(time.time() - a, 1))
        p.L(
            f"clear() {add(POS)} {add(POS + 8)} done() r.SelectAllMediaItems(0,true) r.UpdateArrange()"
        )
        time.sleep(1)
        fn(SET)
        T.until(
            "two regions, one step, both have the points",
            lambda: (
                p.undo() == "Hits from notes"
                and all(
                    (
                        p.L(
                            f'return select(2,r.GetSetMediaItemTakeInfo_String(K({i}),"P_EXT:reapertino_flex","",false))'
                        )
                    ).count("own")
                    >= 5
                    or p.setting("quantize", i)
                    for i in (1, 2)
                )
            ),
            lambda: (
                [p.undo()]
                + [
                    p.L(
                        f'return select(2,r.GetSetMediaItemTakeInfo_String(K({i}),"P_EXT:reapertino_flex","",false))'
                    )[:300]
                    for i in (1, 2)
                ]
            ),
            timeout=30,
        )
        # another singer at the other side of a stereo file, and the region plays only one of them
        two_voices(r.dir + "/two.wav", N)
        p.L(
            f'clear() add([[{r.dir}/two.wav]],{POS},{LEN}) r.SetMediaItemTakeInfo_Value(K(1),"I_CHANMODE",3) done()'
        )
        time.sleep(1)
        p.quantize()
        fn(SET)
        T.until(
            "a region that plays the left side: the notes of its singer",
            lambda: p.undo() == "Hits from notes" and all(near_(p.marks(), b) for b in B[1:-1]),
            lambda: (p.undo(), p.marks()),
            timeout=20,
        )
        p.clean()


def playing(T):
    with lab_() as r:
        p = Panel(T, r)
        k = p.k
        p.region()
        p.open()
        pos = lambda: float(p.L("return r.GetPlayPosition()"))

        def head():
            """columns that are bright all along: the playhead and the lines of the hits"""
            i = picture(r, (X0 + SIDE, Y0 + 90, 1920, Y0 + 130)).convert("L")
            w, h = i.size
            d = i.tobytes()
            return [x for x in range(w) if all(d[y * w + x] > 200 for y in range(h))]

        p.L("r.SetEditCurPos(3.1,false,false)")
        time.sleep(0.5)
        x = round(p.x(3.1)) - X0 - SIDE
        T.check(
            "the playhead stands at the cursor", any(abs(q - x) <= 1 for q in head()), (x, head())
        )
        # zoomed in, the view follows only with Catch
        rule = lambda: picture(r, (X0 + SIDE, Y0 + 363, 1920, Y0 + 377))
        p.L("r.SetEditCurPos(2,false,false)")
        k.move(p.x(2.2), p.y())
        k.raw("Control_L", 1)
        for _ in range(8):
            k.button(4, 1)
            k.button(4, 0)
            k.seen()
        k.raw("Control_L", 0)
        k.move(5, 5)
        time.sleep(0.5)
        a = rule()
        p.L("r.OnPlayButton()")
        time.sleep(2.2)
        b = rule()
        now = pos()
        p.L("r.OnStopButton()")
        T.check(
            "Catch: the view goes on with the playhead",
            now > 3 and unlike(a, b) > 150,
            (now, unlike(a, b)),
        )
        k.click(RIGHT - 160, Y0 + 18)
        k.click(RIGHT - 188, Y0 + 18)
        time.sleep(0.3)
        p.L("r.SetEditCurPos(2,false,false)")
        k.move(p.x(2.2), p.y())
        k.raw("Control_L", 1)
        for _ in range(8):
            k.button(4, 1)
            k.button(4, 0)
            k.seen()
        k.raw("Control_L", 0)
        k.move(5, 5)
        time.sleep(0.5)
        a = rule()
        p.L("r.OnPlayButton()")
        time.sleep(2.2)
        b = rule()
        p.L("r.OnStopButton()")
        T.check("Catch off: it stays", unlike(a, b) == 0, unlike(a, b))
        k.click(RIGHT - 160, Y0 + 18)
        k.click(RIGHT - 188, Y0 + 18)
        time.sleep(0.3)
        # only the playhead moves
        whole = lambda: picture(r, (X0, Y0, 1920, Y0 + 378))
        k.move(5, 5)
        p.L("r.SetEditCurPos(2,false,false)")
        time.sleep(0.5)
        a = whole()
        p.L("r.OnPlayButton()")
        bad = []
        for _ in range(6):
            time.sleep(0.25)
            d = unlike(a, whole())
            bad += [d] if not 100 < d < 2500 else []
        p.L("r.OnStopButton()")
        T.check("while it plays the panel stays as it is, but for the playhead", not bad, bad)
        # a change while it plays
        p.L("r.SetEditCurPos(2,false,false) r.OnPlayButton()")
        time.sleep(0.4)
        p.quantize()
        T.until("Quantize while it plays", lambda: len(p.marks()) > 10)
        T.check("it goes on playing", p.L("return r.GetPlayState()") == "1")
        p.power()
        T.until("A/B while it plays", lambda: not p.marks())
        T.check("it still plays", p.L("return r.GetPlayState()") == "1")
        p.L("r.OnStopButton()")
        p.clean()


def main():
    T = Report("flex panel " + PART)
    dict(
        hands=hands,
        settings=settings,
        keys=keys,
        menus=menus,
        regions=regions,
        others=others,
        cost=cost,
        look=look,
        playing=playing,
        clicks=clicks_,
        long=long,
        several=several,
        along=along,
        fits=fits,
        tabs=tabs,
        feel=feel,
        players=players,
        notes=notes,
    )[PART](T)
    return T.end()


if __name__ == "__main__":
    sys.exit(main())
