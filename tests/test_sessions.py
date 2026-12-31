#!/usr/bin/env python3
"""Whole sessions with real keys and a real mouse in a real installation (Dark 13).

  test_sessions.py song|takes|regions|piano|mix|library|newtracks        a written session, about 40 steps, then save, restart, open again, compare, undo everything, compare
  test_sessions.py random [--seed N] [--steps 200] [--count K] [--look classic]  steps drawn from all keys, clicks and drags, the panels and the commands
                                                                without a key. A failure is shortened to the steps that matter
  test_sessions.py regression                                   the short lists of steps that failed once
  test_sessions.py all                                          the seven written sessions and the regression list
  test_sessions.py replay '<steps>' [--every N]                a list that random printed, or a file with one; all rules run

A random session is a list of steps, and every step names its place by what is there ("the third region, a quarter of the way in"), not by pixels. So a step means
the same when others before it are left out. After every step cheap rules are checked, after some steps Undo and Redo of everything: see Walk.rules and Walk.thorough."""

from project import *
import argparse, contextlib, json, math, random, re, tempfile
from PIL import ImageGrab

# a session is longer than the 100 MB of the installation reach for Undo; no warning about a full
# disk while recording
INI = {"dockheight": 398, "undomaxmem": 1000, "diskcheck": 0}

# ---- what a session looks at ----
LOOK = r"""
local function area(h) local ok,a,b,c,d=r.BR_Win32_GetWindowRect(h) return string.format("%d %d %d %d",a,b,c,d) end
local function kids(h,f) local c=r.BR_Win32_GetWindow(h,5) while c do if f(c)==true then return true end c=r.BR_Win32_GetWindow(c,2) end end
local function title(h) return select(2,r.BR_Win32_GetWindowText(h)) end
local ids=function(n) return r.NamedCommandLookup("_RSREAPERTINO_"..n) end
function find(want,h) local res kids(h or r.GetMainHwnd(),function(c) if title(c)==want then res=c return true end if title(c)=="REAPER_dock" then res=find(want,c) if res then return true end end end)
  return res or not h and r.BR_Win32_FindWindowEx("0","0","",want,false,true) or nil end
local function seen(h) return h~=nil and r.BR_Win32_IsWindowVisible(h) end
function lamps()                       -- the control bar against REAPER, asked in another way than the helper does where there is one: windows are looked up by their title
  local v={} for i=0,499 do local n,_,x=r.ThemeLayout_GetParameter(i) if not n then break end v[n]=x end
  local ed=r.MIDIEditor_GetActive() local line=false
  for n=-1,r.CountTracks(0)-1 do local t=n<0 and r.GetMasterTrack(0) or r.GetTrack(0,n) for i=0,r.CountTrackEnvelopes(t)-1 do if vis(r.GetTrackEnvelope(t,i))=="1" then line=true end end end
  local b,o=function(x) return x and 1 or 0 end,{}
  local function same(n,want,what) if v[n] and v[n]~=want then o[#o+1]=n.." shows "..tostring(v[n])..", "..what.." is "..want end end
  same("lgInspector",b(find"Inspector"),"the window") same("lgLibrary",b(find"Library"),"the window") same("lgMixer",b(seen(r.BR_Win32_GetMixerHwnd())),"the mixer") same("lgEditor",b(seen(ed)),"the piano roll")
  for n,c in pairs{INSPECTOR="Inspector",LIBRARY="Library",LISTS="List Editors",SMART="Smart Controls",STEPS="Step Sequencer"} do if math.max(0,ts(ids(n)))~=b(find(c)) then o[#o+1]="command "..n.." says "..ts(ids(n))..", the window is "..b(find(c)) end end
  same("lgSolo",b(solos()~=""),"solo") same("lgAutomation",b(line),"a visible line") same("lgPaused",r.GetPlayState()>>1&1,"pause")
  for n,c in pairs{lgMetronome=40364,lgReplace=41186,lgCatch=40036,lgSnap=1157,lgToolbar=41297,lgBay=41157,lgCrossfade=40041,lgMarquee=42616,lgRazor=42618} do same(n,math.max(0,ts(c)),"command "..c) end
  return table.concat(o,"; ")
end
function geo()                         -- where things are on the screen, one per line
  local o={} local function put(...) o[#o+1]=table.concat({...}," ") end local main=r.GetMainHwnd() local arr,rul={}
  kids(main,function(c) local id=r.BR_Win32_GetWindowLong(c,-12) if id==1000 then arr[#arr+1]=area(c) elseif id==1005 then rul=rul or area(c) end end) put("ruler",rul)
  for _,a in ipairs(arr) do if a:match("^%S+ (%S+)")==rul:match("%S+$") or #arr==1 then put("arrange",a) break end end          -- another window may have the same number; the arrange window begins where the ruler ends
  for n,h in pairs{mixer=r.BR_Win32_GetMixerHwnd(),inspector=find"Inspector" or false,library=find"Library" or false,editor=r.MIDIEditor_GetActive() or false,smart=find"Smart Controls" or false,steps=find"Step Sequencer" or false,lists=find"List Editors" or false,flex=find"Flex" or false,live=find"Live Loops" or false,transform=find"MIDI Transform" or false} do if h and seen(h) then put(n,area(h)) end end
  local ed=r.MIDIEditor_GetActive() if ed and seen(ed) then kids(ed,function(c) if r.BR_Win32_GetWindowLong(c,-12)==1001 and seen(c) then put("notes",area(c)) end end) end
  local a,b=r.GetSet_ArrangeView2(0,false,0,0,0,0) local z=r.GetHZoomLevel() put("view",a,z)
  for i=1,r.CountTracks(0) do local t=T(i) local y,h=tv(i,"I_TCPY"),tv(i,"I_TCPH")
    put("track",i,y,h) put("strip",i,tv(i,"I_MCPX"),tv(i,"I_MCPY"),tv(i,"I_MCPW"),tv(i,"I_MCPH"))
    if h>0 then for k=1,r.CountTrackMediaItems(t) do local it=I(i,k) put("region",i,k,P(it),P(it)+L(it),y+r.GetMediaItemInfo_Value(it,"I_LASTY"),r.GetMediaItemInfo_Value(it,"I_LASTH")) end
      for e=0,r.CountTrackEnvelopes(t)-1 do local x=r.GetTrackEnvelope(t,e) if vis(x)=="1" then put("line",i,y+r.GetEnvelopeInfo_Value(x,"I_TCPY"),r.GetEnvelopeInfo_Value(x,"I_TCPH")) end end end end
  return table.concat(o,"\n")
end
function there_and_back(fn,n)          -- n Undos (one without n), fn, as many Redos. Undo and Redo leave no region selected (see O3 in the findings), so the selection comes back by hand: the session goes on as if nobody had looked
  local it,tr,rz_={},{},{} for i=0,r.CountMediaItems(0)-1 do local x=r.GetMediaItem(0,i) if r.IsMediaItemSelected(x) then it[select(2,r.GetSetMediaItemInfo_String(x,"GUID","",false))]=1 end end
  for i=0,r.CountTracks(0) do local t=i==0 and r.GetMasterTrack(0) or T(i) if r.IsTrackSelected(t) then tr[r.GetTrackGUID(t)]=1 end local _,z=r.GetSetMediaTrackInfo_String(t,"P_RAZOREDITS","",false) if z~="" then rz_[r.GetTrackGUID(t)]=z end end
  local a,b,rep=r.GetSet_LoopTimeRange2(0,false,true,0,0,false) rep=r.GetSetRepeatEx(0,-1) local c=r.GetCursorPosition()
  for _=1,n or 1 do r.Undo_DoUndo2(0) end local x=fn() for _=1,n or 1 do r.Undo_DoRedo2(0) end
  for i=0,r.CountMediaItems(0)-1 do local y=r.GetMediaItem(0,i) local on=it[select(2,r.GetSetMediaItemInfo_String(y,"GUID","",false))]~=nil if r.IsMediaItemSelected(y)~=on then r.SetMediaItemSelected(y,on) end end
  for i=0,r.CountTracks(0) do local t=i==0 and r.GetMasterTrack(0) or T(i) local g=r.GetTrackGUID(t) if r.IsTrackSelected(t)~=(tr[g]~=nil) then r.SetTrackSelected(t,tr[g]~=nil) end if (select(2,r.GetSetMediaTrackInfo_String(t,"P_RAZOREDITS","",false)))~=(rz_[g] or "") then r.GetSetMediaTrackInfo_String(t,"P_RAZOREDITS",rz_[g] or "",true) end end
  local a2,b2=r.GetSet_LoopTimeRange2(0,false,true,0,0,false) if a2~=a or b2~=b then r.GetSet_LoopTimeRange2(0,true,true,a,b,false) end if r.GetSetRepeatEx(0,-1)~=rep then r.GetSetRepeatEx(0,rep) end if r.GetPlayState()==0 and r.GetCursorPosition()~=c then r.SetEditCurPos(c,false,false) end r.UpdateArrange()
  return x
end
function look()
  local f=r.BR_Win32_GetFocus() local h,main=f,f==nil for _=1,12 do if not h then break end if h==r.GetMainHwnd() then main=true break end h=r.BR_Win32_GetParent(h) end
  local mode=0 for i=1,r.CountTracks(0) do mode=math.max(mode,r.GetTrackAutomationMode(T(i))) end
  local id=ids"CONTROL_BAR" return table.concat({snap(),lamps(),geo(),tostring(main)..(f and title(f) or ""),r.GetExtState("ReaPertinoLive","Cursor")==tostring(r.GetCursorPosition()) and "1" or "0",r.GetPlayState(),mode,r.GetProjectStateChangeCount(0),r.MIDIEditor_GetActive() and 1 or 0,r.GetGlobalAutomationOverride().." "..ts(40917)},"\1")
end
"""
EXTRA = ("lamps", "geo", "focus", "helper", "play", "mode", "count", "editor", "bypass")
KEYNAME = {" ": "space", "-": "minus", ".": "period", ",": "comma", "/": "slash", "'": "quote"}


def in_order(l):
    """regions that begin at the same time come in any order, and Redo may change it: sorted by their number"""
    o = []
    i = 0
    while i < len(l):
        run = []
        while i < len(l) and l[i] == "<ITEM":
            j = i
            depth = 0
            while True:
                depth += (l[j][:1] == "<") - (l[j] == ">")
                j += 1
                if not depth or j == len(l):
                    break
            run.append(l[i:j])
            i = j
        if run:
            run.sort(
                key=lambda b: (
                    float(b[1].split(" ")[1]),
                    next((x for x in b if x[:5] == "IGUID"), ""),
                )
            )
            o += [x for b in run for x in b]
        else:
            o.append(l[i])
            i += 1
    return o


def parts(t):
    """what LOOK or SNAP returned as a dict. Whether an automation point or automation item is selected goes from "project" to "select": that is no change of the song"""
    v = dict(zip(PARTS + EXTRA, t))
    o = []
    more = []
    # the last digits change when REAPER writes and reads a number, and a plug-in gets the program
    # name "Program 1" when its window opens
    for l in re.sub(
        r"\d+\.\d{9,}",
        lambda m: f"{float(m[0]):.8f}".rstrip("0").rstrip("."),
        v["project"].replace("AFByb2dyYW0gMQAQAAAA", "AAAQAAAA"),
    ).split("\n"):
        n = {"PT": 5, "POOLEDENVINST": 6}.get(l.split(" ", 1)[0])
        if n:
            f = l.split(" ")
            if len(f) > n:
                more.append(" ".join(f[:3]) + " selected " + f[n]) if f[n] != "0" else None
                f[n] = "0"
            while l[:2] == "PT" and len(f) > 4 and f[-1] == "0":
                f.pop()
            l = " ".join(f)
        # the piano roll's own settings, the colour of shared notes and an empty list of plug-ins:
        # REAPER writes them or leaves them out as it likes
        if (
            l.split(" ", 1)[0] in ("KEYSNAP", "TRACKSEL", "LANEREC", "POOLCOLOR")
            or l == ">"
            and o
            and o[-1] == "<FXCHAIN"
            and (o.pop(), 1)
        ):
            continue
        # REAPER makes this empty tempo marker when it shows the tempo track
        if l == "tempo 0.0 0 1e-11":
            continue
        l = re.sub(r"(?<= )-0(?= |$)", "0", l)
        if l[:7] in ("FADEIN ", "FADEOUT"):
            f = l.split(" ")
            # length of the automatic fade: -1 and 0 are both none
            if f[3:] and f[3] == "-1":
                f[3] = "0"
            # the shape of a fade without a length is neither seen nor heard, and Undo does not give
            # it back
            l = f[0] + " none" if f[2:4] == ["0", "0"] else " ".join(f)
        # armed because it is selected
        if l == "AUTO_RECARM 1" and o[-1][:4] == "REC ":
            o[-1] = "REC auto" + o[-1][5:]
        # the locators are no undo step in the installation, like a selection, except those of our
        # commands
        if l.startswith("cycle "):
            v["cycle"] = l
        else:
            o.append(l)
    v["project"] = "\n".join(in_order(o))
    v["select"] += "".join("\n" + l for l in more)
    return v


# shown or hidden tracks: part of the project too, although it looks like a view
def hidden(v):
    return [l for l in v["view"].split("\n") if l.startswith("SHOWINMIX")]


# automation lines on the screen
def shown(v):
    return [l for l in v["view"].split("\n") if l.startswith("VIS")]


class Hands(Keys):
    """quicker than Keys: a session has hundreds of steps. And it knows the windows on the screen"""

    def __init__(s, display):
        super().__init__(display)
        X = s.X
        s.at = (0, 0)
        s.last = 0
        s.sync = lambda n=3: time.sleep(0.07 * n)
        X.XDefaultRootWindow.argtypes = [C.c_void_p]
        X.XDefaultRootWindow.restype = C.c_ulong
        X.XQueryTree.argtypes = [
            C.c_void_p,
            C.c_ulong,
            C.POINTER(C.c_ulong),
            C.POINTER(C.c_ulong),
            C.POINTER(C.POINTER(C.c_ulong)),
            C.POINTER(C.c_uint),
        ]
        X.XFetchName.argtypes = [C.c_void_p, C.c_ulong, C.POINTER(C.c_char_p)]
        X.XFree.argtypes = [C.c_void_p]
        X.XQueryPointer.argtypes = [C.c_void_p, C.c_ulong] + [C.c_void_p] * 7
        X.XGetInputFocus.argtypes = [C.c_void_p, C.POINTER(C.c_ulong), C.POINTER(C.c_int)]
        X.XSetInputFocus.argtypes = [C.c_void_p, C.c_ulong, C.c_int, C.c_ulong]
        X.XRaiseWindow.argtypes = [C.c_void_p, C.c_ulong]
        # a window that closes while we look at it is no reason to end
        s.keep = C.CFUNCTYPE(C.c_int, C.c_void_p, C.c_void_p)(lambda d, e: 0)
        X.XSetErrorHandler.argtypes = [C.c_void_p]
        X.XSetErrorHandler(C.cast(s.keep, C.c_void_p))

    def windows(s):
        a = C.c_ulong()
        b = C.c_ulong()
        ch = C.POINTER(C.c_ulong)()
        n = C.c_uint()
        s.X.XQueryTree(s.d, s.X.XDefaultRootWindow(s.d), a, b, ch, n)
        o = []
        for i in range(n.value):
            t = C.c_char_p()
            s.X.XFetchName(s.d, ch[i], t)
            o.append((ch[i], (t.value or b"").decode(errors="replace")))
            t and s.X.XFree(t)
        if n.value:
            s.X.XFree(ch)
        return o

    def main(s):
        for w, t in s.windows():
            if " - REAPER v7" in t:
                s.X.XRaiseWindow(s.d, w)
                s.X.XSetInputFocus(s.d, w, 2, 0)
                s.X.XSync(s.d, 0)
                return

    def follow(s):
        """the window under the mouse gets the keys, as a click does it with a window manager. The lab has none: with the window of a plug-in open they would stay there"""
        a = C.c_ulong()
        w = C.c_ulong()
        i = [C.c_int() for _ in range(4)]
        m = C.c_uint()
        s.X.XQueryPointer(s.d, s.X.XDefaultRootWindow(s.d), *map(C.byref, (a, w, *i, m)))
        if dict(s.windows()).get(w.value, "") not in ("", "reaper", "menu"):
            s.X.XSetInputFocus(s.d, w.value, 2, 0)
            s.X.XSync(s.d, 0)

    def focus(s):
        """title of the window that gets the keys. There is no window manager in the lab: after a dialog closes, nobody gives them back to REAPER by himself"""
        w = C.c_ulong()
        n = C.c_int()
        s.X.XGetInputFocus(s.d, w, n)
        t = C.c_char_p()
        w.value > 1 and s.X.XFetchName(s.d, w.value, t)
        return (t.value or b"").decode(errors="replace") if w.value > 1 else ""

    def others(s):
        return [t for _, t in s.windows() if t not in ("reaper", "") and " - REAPER v7" not in t]

    def press(s, ch, hold=0.03):
        """the modifiers stay down until REAPER has read the key: it asks for them only then, and on a busy machine Ctrl+Z would become Z (finding L2)"""
        s.down(ch)
        time.sleep(hold)
        if s.m and s.k != "wheel":
            s.raw(XK.get(s.k, s.k), 0)
            s.sync(1)
            s.X.XSync(s.d, 0)
            [s.raw(x, 0) for x in reversed(s.m)]
        else:
            s.up()
        time.sleep(hold)

    def fast(s, ch, n):
        """the same key n times, quicker than REAPER can answer"""
        s.down(ch)
        k = s.k
        for _ in range(n - 1):
            s.raw(XK.get(k, k), 0)
            time.sleep(0.012)
            s.raw(XK.get(k, k), 1)
        time.sleep(0.02)
        s.up()

    def say(s, t):
        for c in t:
            s.press(KEYNAME.get(c, c), 0.02)

    def click(s, x, y, mods=()):
        s.drag(x, y, x, y, mods)

    def drag(s, x, y, x2, y2, mods=(), double=False):
        # two clicks at one place are two clicks, unless they are meant as a double click
        time.sleep(
            max(0, s.last + 0.45 - time.time()) if abs(x - s.at[0]) + abs(y - s.at[1]) < 12 else 0
        )
        s.move(x - 3, y)
        s.move(x, y)
        time.sleep(0.09)
        if s.others():
            s.follow()
        for m in mods:
            s.raw(MOD[m], 1)
        # REAPER asks for the keys when it gets to the click, on a busy machine that is later
        time.sleep(0.04)
        mods and s.sync(1)
        for _ in range(2 if double else 1):
            # a panel looks at the mouse about 30 times in a second, on a busy machine less often
            s.button(1, 1)
            time.sleep(0.05)
            double == "panel" and s.sync(1)
            if (x, y) != (x2, y2):
                d = math.hypot(x2 - x, y2 - y)
                # REAPER measures from where the drag began for it: a jump at the beginning would be
                # lost
                for i in (3, 5, 6):
                    s.move(x + (x2 - x) * min(1, i / d), y + (y2 - y) * min(1, i / d))
                    time.sleep(0.05)
                    s.sync(1)
                for i in range(1, 9):
                    s.move(x + (x2 - x) * i / 8, y + (y2 - y) * i / 8)
                    time.sleep(0.025)

                # it leaves out moves that come too quickly, also the last one: a hand is never
                # still
                for i in (1, 0, 1, 0):
                    time.sleep(0.04)
                    s.move(x2 + i, y2)
                    s.sync(1)
            s.button(1, 0)
            time.sleep(0.05)
            double == "panel" and s.sync(1)
        # a panel is a script of its own and looks at the keys once in a round
        if mods:
            s.sync(2)
        for m in mods:
            s.raw(MOD[m], 0)
        s.at = (x2, y2)
        s.last = time.time()


# ---- random sessions ----
LOOK_TO_TEST = "classic" if "classic" in sys.argv else "dark13"
ROWS = [x for x in B.load("mapping.tsv") if LOOK_TO_TEST in B.KEY_MAPS_OF[x["variant"]]]
# keys that a random session does not press, and why
NEVER = {
    **{
        a: "opens a file dialog or writes files"
        for a in (
            "40022",
            "40025",
            "40015",
            "@export_tracks",
            "@export_all_tracks",
            "40018",
            "40849",
        )
    },
    "40004": "quits REAPER",
    "40860": "closes the project, its Undo is gone",
    "40023": "new project, its Undo is gone",
    "41929": "new project tab: Undo belongs to the other one",
    "40026": "saves, the written sessions do that",
    "40109": "starts another program",
    "40308": "opens the web browser",
    "42411": "starts another program",
    "40346": "full screen needs a window manager",
    "41817": "only with playing; it makes the arrange window move under the mouse",
}
# typed into the field that these open, then Enter
SAY = {
    "@rename_track": "zed",
    "@rename_regions": "zed",
    "@marker_rename": "zed",
    "@marker_goto": "1",
    "40069": "5",
    "40256": "",
    "41067": "",
    **{f"@screenset_{i}": "" for i in range(1, 10)},
}
WEIGHT = {
    "Regions: edit": 5,
    "Regions: select": 3,
    "Takes": 3,
    "Tracks": 3,
    "Automation": 3,
    "Cycle and markers": 2,
    "Play and record": 2,
    "Mixer and plug-ins": 2,
    "Piano roll": 2,
}
LESS = {
    "40072": 0.3,
    "40016": 0.2,
    "40021": 0.2,
    "40605": 0.2,
    "40709": 0.3,
    "@record": 0.5,
    "40211": 0.5,
    "@delete_tracks": 1,
    "40029": 12,
    "40030": 9,
    "@undo": 1,
    "@piano_roll": 8,
    "@focus_next": 4,
    "@automation_view": 6,
    "@delete": 6,
    "@split": 8,
    **{f"@screenset_{i}": 0.1 for i in range(1, 10)},
}
KEYS = [
    (r_["chord"], LESS.get(r_["action"], WEIGHT.get(r_["group"], 1)))
    for r_ in ROWS
    if r_["action"] not in NEVER
]
KEYS = [*KEYS, ("ctrl+left", 0), ("escape", 4)]
ACTION = {}
for r_ in ROWS:
    ACTION.setdefault(r_["chord"], []).append(r_["action"])
# the panels that random sessions open and click into: name of the command, and of the place
PANELS = {
    "FLEX": "flex",
    "LIVE_LOOPS": "live",
    "SMART": "smart",
    "STEPS": "steps",
    "LISTS": "lists",
    "TRANSFORM": "transform",
}
# commands that have no key, only an entry in a menu
COMMANDS = (
    "COPY_SECTION",
    "INSERT_SECTION",
    "ALTERNATIVE_DELETE",
    "ALTERNATIVE_RENAME_BY_REGION",
    "FOLLOW_STACKS",
    "MIDI_OTHER_REGIONS",
    "PLUGINS_SORT",
    "FLEX_POWER",
    "SKIP_CYCLE",
)
# windows that do something with the regions when they are closed with Enter
DIALOGS = ("BOUNCE_REGIONS", "SAMPLER_TRACK", "DRUM_REPLACE")
BAR = {
    "rewind": 571,
    "forward": 606,
    "stop": 641,
    "play": 676,
    "pause": 711,
    "record": 746,
    "replace": 781,
    "cycle": 816,
    "inspector": 60,
    "toolbar": 130,
    "browser": 25,
    "editor": 171,
    "quick": 206,
    "mixer": 241,
    "solo": 1174,
    "metronome": 1252,
    "count": 1217,
    "list": 1790,
    "notes": 1825,
    "autopunch": 1104,
}
ROW = {
    "edit": 34,
    "functions": 103,
    "view": 174,
    "grid": 226,
    "names": 253,
    "automation": 288,
    "fades": 315,
    "catch": 351,
    "pointer": 932,
    "marquee": 959,
    "range": 986,
    "snap": 1408,
    "wave": 1693,
}
# in a track header of normal height
HEAD = {
    "number": (12, 22),
    "name": (140, 11),
    "mute": (98, 31),
    "solo": (116, 31),
    "arm": (140, 31),
    "monitor": (158, 31),
    "fader": (325, 31),
    "pan": (388, 30),
    "icon": (62, 22),
}
# in a mixer strip
STRIP = {
    "slot1": 12,
    "slot2": 28,
    "slot3": 44,
    "send1": 64,
    "auto": 138,
    "pan": 168,
    "fader": 260,
    "arm": 341,
    "mute": 361,
    "name": 383,
}
# the mixer alone below has a strip of tabs there
if VERSION < 7068:
    STRIP = {k: v - (0 if v < 60 else 8 if v < 100 else 15) for k, v in STRIP.items()}


class Walk:
    """takes the steps of a session and checks after each one what has to hold always"""

    def __init__(s, r):
        s.r = r
        s.peeked = False
        s.p = Project(r)
        s.k = Hands(r.d)
        s.n = 0
        s.k.sync = s.sync

    def lua(s, c, t=20):
        """like Lab.lua, but an answer that comes late (a menu was open) is never taken for the next one"""
        s.n += 1
        tag = f"#{s.n}#"
        end = time.time() + t
        v = s.r.lua(
            KIT + SNAP + LOOK + f'local function all() {c}\nend return "{tag}"..tostring((all()))',
            t,
        )
        while not v.startswith(tag):
            a = s.r.dir + "/res.txt"
            os.path.exists(a) and os.remove(a)
            wait(lambda: os.path.exists(a), max(0.1, end - time.time()), 0.03)
            if not os.path.exists(a):
                raise TimeoutError("no answer from REAPER")
            ok, v = open(a).read().split("\n", 1)
            if ok != "OK":
                raise RuntimeError(v)
        return v[len(tag) :]

    def sync(s, n=3):
        for _ in range(n):
            try:
                s.lua("return 1", 1.5)
            # a menu or a window that REAPER waits for
            except TimeoutError:
                return

    def begin(s):
        """the project that every random session starts with: the demo with takes, fades, automation, a locked region and a group"""
        s.r.scene()
        s.k.numlock()
        s.lua(STATES["takes"][1])
        s.lua(STATES["automation"][1])
        s.lua(
            'sel(I(8,1),I(9,2)) r.Main_OnCommand(40032,0) r.SetMediaItemInfo_Value(I(9,1),"C_LOCK",1) sel(I(3,2)) tsel(3) r.SetTrackAutomationMode(T(3),1) r.SetEditCurPos2(0,4,false,false) r.GetSet_ArrangeView2(0,true,0,0,0,26)'
        )
        s.lua(
            'r.Main_OnCommand(41150,0) r.Main_SaveProjectEx(0,os.getenv("RP_OUT").."/base.rpp",0)'
        )
        time.sleep(0.5)
        s.states = s.lua(TOGGLES + "return state()")

    def reset(s):
        """back to the start, whatever the last session left behind"""
        for _ in range(3):
            s.k.press("escape")
        s.lua("if r.GetPlayState()~=0 then r.OnStopButton() end")
        s.tidy()
        s.p._open("base")
        s.lua(TOGGLES + f"back([[{s.states}]])")
        s.k.main()
        s.k.move(1500, 1)
        time.sleep(0.6)
        s.k.press("escape")
        s.now = s.see()
        s.first = s.now["project"]
        return s.now

    def see(s):
        t = s.lua("return look()").split("\1")
        return parts(t)

    def settle(s):
        """waits until REAPER, the panels and the helper have done their part"""
        # the helper looks each 0.15 s, on a busy machine that takes longer
        s.r.rounds(7, 1)
        a = s.see()
        for _ in range(25):
            time.sleep(0.08)
            b = s.see()
            if (
                a["project"] == b["project"]
                and a["undo"] == b["undo"]
                and (a["count"] == b["count"] or b["play"] != "0")
                and not b["lamps"]
            ):
                return b
            a = b
        return b

    def tidy(s):
        """closes the windows that lie over REAPER's own, as somebody would do who goes on working. Docked panels stay"""
        if not s.k.others():
            return []
        s.lua(
            "for i=0,r.CountTracks(0) do local t=i==0 and r.GetMasterTrack(0) or T(i) for f=0,r.TrackFX_GetCount(t)-1 do r.TrackFX_Show(t,f,2) end for f=0,r.TrackFX_GetRecCount(t)-1 do r.TrackFX_Show(t,0x1000000+f,2) end r.TrackFX_Show(t,0,0) end"
        )
        for t in s.k.others():
            s.lua(
                f'local h=r.BR_Win32_FindWindowEx("0","0","",{json.dumps(t)},false,true) if h then r.BR_Win32_SendMessage(h,16,0,0) end'
            )
        time.sleep(0.15)
        left = s.k.others()
        for t in left:
            s.lua(
                f'local h=r.BR_Win32_FindWindowEx("0","0","",{json.dumps(t)},false,true) if h then r.BR_Win32_SendMessage(h,273,2,0) end'
            )
        s.k.main()
        time.sleep(0.1)
        return s.k.others()

    # ---- places ----
    def place(s, p):
        """the point on the screen, or None when there is no such thing now"""
        g = {}
        many = {}
        for l in s.now["geo"].split("\n"):
            n, *v = l.split(" ")
            v = [float(x) for x in v]
            g[n] = v
            many.setdefault(n, []).append(v)
        kind, *a = p
        ar = g["arrange"]
        x0, zoom = g["view"]
        top, bottom = ar[1], ar[3] - 18
        left, right = ar[0], ar[2] - 18

        def inside(x, y):
            return (round(x), round(y)) if left <= x < right and top <= y < bottom else None

        if kind == "region":
            l = [
                v
                for v in many.get("region", [])
                if left + (v[3] - x0) * zoom > left + 8
                and left + (v[2] - x0) * zoom < right - 8
                and top + v[4] + 4 < bottom
                and v[4] + v[5] > 8
                and v[5] > 8
            ]
            if not l:
                return None
            v = l[a[0] % len(l)]
            xa = max(left + 1, left + (v[2] - x0) * zoom)
            xb = min(right - 1, left + (v[3] - x0) * zoom)
            return inside(
                xa + 2 + (xb - xa - 4) * a[1],
                max(top + 1, min(bottom - 1, top + v[4] + 2 + (v[5] - 4) * a[2])),
            )
        if kind == "line":
            l = [
                v
                for v in many.get("line", [])
                if v[2] > 10 and top + v[1] + 5 < bottom and top + v[1] > top - 5
            ]
            if not l:
                return None
            v = l[a[0] % len(l)]
            return inside(left + (right - left) * a[1], top + v[1] + 3 + (v[2] - 6) * a[2])
        if kind in ("lane", "head"):
            l = [
                v
                for v in many.get("track", [])
                if v[2] > 10 and top + v[1] >= top - 2 and top + v[1] + 20 < bottom
            ]
            if not l:
                return None
            v = l[a[0] % len(l)]
            if kind == "lane":
                return inside(left + (right - left) * a[1], top + v[1] + 2 + (v[2] - 4) * a[2])
            dx, dy = HEAD[a[1]]
            return None if v[2] < 40 else (round(left - 416 + dx), round(top + v[1] + dy))
        if kind == "ruler":
            r_ = g["ruler"]
            return round(r_[0] + (r_[2] - r_[0]) * a[0]), round(r_[1] + a[1])
        if kind == "strip":
            if "mixer" not in g:
                return None
            m = g["mixer"]
            l = [
                v
                for v in many.get("strip", [])
                if v[3] > 40 and v[1] >= 0 and m[0] + v[1] + v[3] < m[2] - 110
            ]
            if not l:
                return None
            v = l[a[0] % len(l)]
            return round(
                m[0] + v[1] + (20 if a[1] in ("fader", "mute") else 48 if a[1] == "arm" else 38)
            ), round(m[1] + STRIP[a[1]])
        if kind in ("inspector", "library", "notes", *PANELS.values()):
            if kind not in g:
                return None
            v = g[kind]
            return round(v[0] + 4 + (v[2] - v[0] - 8) * a[0]), round(
                v[1] + 4 + (v[3] - v[1] - 8) * a[1]
            )
        if kind == "bar":
            return BAR[a[0]], 42
        if kind == "row":
            return ROW[a[0]], 84
        raise ValueError(p)

    # ---- one step ----
    def command(s, name):
        """runs one of our commands as an entry of a menu does"""
        try:
            s.lua(f'r.Main_OnCommand(ids"{name}",0)', 8)
        except TimeoutError:  # it waits for an answer
            s.k.press("escape")

    def dialog(s, name, x, y):
        """opens a window of ours, clicks at one place of it and presses Enter. False: it did not open"""
        before = set(s.k.others())
        s.command(name)
        titles = wait(lambda: [t for t in s.k.others() if t not in before], 2, 0.1)
        if not titles:
            return False
        area = s.lua(
            f'local h=r.BR_Win32_FindWindowEx("0","0","",{json.dumps(titles[0])},false,true) return h and area(h) or ""'
        ).split()
        if area:
            left, top, right, bottom = map(int, area)
            s.k.click(round(left + (right - left) * x), round(top + (bottom - top) * y))
            s.sync()
        s.k.press("enter")
        wait(lambda: not set(s.k.others()) - before, 20, 0.1)
        return True

    def do(s, st):
        """takes the step. False: there was nothing at that place"""
        k = s.k
        what = st[0]
        if what == "key":
            k.press(st[1])
            t = st[2] if len(st) > 2 else None
            if t is not None:
                time.sleep(0.25)
                k.say(t)
                k.press("enter")
            return True
        if what == "keys":
            k.press(st[1], 0.9) if st[2] == "held" else k.fast(st[1], st[2])
            return True
        if what == "command":
            s.command(st[1])
            return True
        if what == "dialog":
            return s.dialog(*st[1:])
        if what == "locators":  # in seconds, for places that lie outside of the window
            s.lua(f"r.GetSet_LoopTimeRange2(0,true,true,{st[1]},{st[2]},false)")
            return True
        a = s.place(st[1])
        if not a:
            return False
        if what == "click":
            k.click(*a, st[2])
        elif what == "double":
            k.drag(*a, *a, st[2], double="panel" if st[1][0] == "inspector" else True)
        elif what == "menu":
            k.move(*a)
            time.sleep(0.1)
            k.button(3, 1)
            k.button(3, 0)
            time.sleep(0.3)
            k.press("escape")
        elif what == "drag":
            b = s.place(st[2]) if isinstance(st[2][0], str) else (a[0] + st[2][0], a[1] + st[2][1])
            b = b or (a[0] + 40, a[1])
            k.drag(*a, *b, st[3])
        return True

    # ---- the rules ----
    def space(s):
        """after Escape twice Space plays and stops"""
        a = s.see()
        if int(a["play"]) & 4:
            s.k.press("space")
            time.sleep(0.5)
            a = s.see()
        for want in (0, 1) if int(a["play"]) & 1 else (1, 0):
            s.k.press("space")
            if not wait(lambda: int(s.lua("return r.GetPlayState()")) & 1 == want, 3, 0.05):
                return f'Space does not {"play" if want else "stop"}, the keyboard is with "{s.see()["focus"]}", windows {s.k.others()}'

    def rules(s, st, old):
        """what is wrong after this step: [(rule, text)]"""
        bad = []
        try:
            new = s.settle()
        except TimeoutError as e:
            s.k.press("escape")
            s.k.press("escape")
            try:
                new = s.settle()
                s.k.main()
            except TimeoutError:
                return [
                    ("answer", f"REAPER does not answer after Escape twice: {s.k.others()}")
                ], old
        act = ACTION.get(st[1], [""]) if st[0] in ("key", "keys") else [""]
        walk = [x for x in act if x in ("40029", "40030", "40013", "40014")]
        # joining and normalizing take their time, and the piano roll makes its undo steps a little
        # later
        if old["project"] != new["project"] and new["undo"] == old["undo"] and not walk:
            if wait(
                lambda: (lambda v: v["undo"] != old["undo"] or v["count"] != new["count"])(s.see()),
                6 if {"42460", "42461", "@join"} & {*act} or st[0] == "keys" else 1.5,
                0.1,
            ):
                new = s.settle()
        # bouncing takes its time, Escape would end it
        if any("Render" in t for t in s.k.others()):
            wait(lambda: not any("Render" in t for t in s.k.others()), 40, 0.1)
            new = s.settle()
        w = s.k.others()
        if any("ReaScript" in t or "task control" in t or "console" in t.lower() for t in w):
            bad.append(("error", f"window {w}: " + s.error()))
        if new["lamps"]:
            bad.append(("lamp", new["lamps"]))
        if new["helper"] != "1" and not wait(lambda: s.see()["helper"] == "1", 2, 0.1):
            bad.append(("helper", "the helper script does not follow the playhead"))
        # there_and_back selects the regions again after its Redo, and REAPER gives that to the next
        # command that changes nothing. By hand (Undo, Redo, click) it does not happen
        ours = (
            s.peeked
            and new["undo"].startswith("(Unknown action)")
            and old["project"] == new["project"]
        )
        if new["undo"] != old["undo"]:
            s.peeked = False
        if (
            new["undo"].split("|")[0] in ("(Unknown action)", "ReaScript: Run")
            and new["undo"] != old["undo"]
            and not walk
            and not ours
        ):
            bad.append(
                ("name", f'the step in the undo history is called "{new["undo"].split("|")[0]}"')
            )
        # automation or a recording is being written
        writing = (
            int(old["play"]) | int(new["play"])
            and int(new["mode"]) > 1
            or int(old["play"]) & 4
            or int(new["play"]) & 4
        )
        same = old["project"] == new["project"] and hidden(old) == hidden(new)
        if not walk and not writing and not ours:
            # all automation bypassed, the output in mono: stands in no text
            if old["bypass"] != new["bypass"]:
                pass
            # decided: a step when a line was really switched, REAPER notes it in any case
            elif (
                same
                and re.match(
                    r"ReaPertino: (Show/hide automation|Cycle through used automation)\|",
                    new["undo"],
                )
                and shown(old) != shown(new)
            ):
                pass
            # also when the locators or the view changed: they are no part of the undo history
            elif same and new["undo"] != old["undo"]:
                notes = (
                    [x for x in diff(old, new, "select") if " note " in x]
                    if "1" in (old["editor"], new["editor"])
                    else []
                )
                # a switch pressed twice did change something
                if (
                    not notes
                    and st[0] != "keys"
                    and not (
                        st[0] == "double"
                        and st[1][0] in ("head", "strip", "bar", "row", "inspector")
                    )
                ):
                    bad.append(
                        (
                            "empty step",
                            f"nothing changed, but Undo|Redo was {old['undo']} and is {new['undo']}",
                        )
                    )
            elif (
                not same
                and new["undo"].endswith("|nil")
                and new["undo"] != "nil|nil"
                and (new["undo"] != old["undo"] or new["count"] != old["count"])
            ):
                # a key pressed several times may make as many steps
                for n in range(1, {"keys": 31, "double": 3}.get(st[0], 2)):
                    s.peeked = True
                    back, again = s.lua(f'return there_and_back(snap,{n}).."\2"..snap()').split(
                        "\2"
                    )
                    back, again = parts(back.split("\1")), parts(again.split("\1"))
                    if not diff(old, back) or back["undo"].startswith("nil|"):
                        break
                # the step above is an older one
                if diff(old, back) and new["undo"] == old["undo"] and st[0] != "keys":
                    bad.append(
                        (
                            "no step",
                            "the project changed without an undo step: "
                            + " / ".join(diff(old, new, most=5)),
                        )
                    )
                elif diff(old, back):
                    bad.append(
                        (
                            "undo",
                            f'one Undo of "{new["undo"].split("|")[0]}" does not give back what was there (next: {back["undo"].split("|")[0]}): '
                            + " / ".join(diff(old, back, most=5)),
                        )
                    )
                if diff(new, again):
                    bad.append(
                        (
                            "redo",
                            f'Undo and Redo of "{new["undo"].split("|")[0]}": '
                            + " / ".join(diff(new, again, most=5)),
                        )
                    )
                new = s.see()
            elif not same and (
                new["undo"] == old["undo"] != "nil|nil"
                and new["count"] == old["count"]
                or new["undo"] == "nil|nil"
            ):
                bad.append(
                    (
                        "no step",
                        "the project changed without an undo step: "
                        + " / ".join(diff(old, new, most=5)),
                    )
                )
        if (
            st[0] in ("key", "keys")
            and re.fullmatch(r"alt\+(shift\+)?(up|down|left|right)", st[1])
            and re.search("^marquee", old["select"], re.M)
            and "midi" not in old["focus"].lower()
            and old["project"] != new["project"]
        ):
            bad.append(
                (
                    "marquee",
                    "the key belongs to the marquee, but it changed the project: "
                    + " / ".join(diff(old, new, most=5)),
                )
            )
        if w or not new["focus"].startswith("true"):
            s.k.press("escape")
            s.k.press("escape")
            time.sleep(0.1)
            q = s.space()
            if q:
                bad.append(("keyboard", f"after Escape twice: {q}; windows after the step {w}"))
            left = s.tidy()
            left and bad.append(("window", f"cannot be closed: {left}"))
            new = s.settle()
        return bad, new

    def error(s):
        try:
            return s.lua(
                'local h=r.BR_Win32_FindWindowEx("0","0","","ReaScript console output",false,true) return h and "" or ""'
            )
        except Exception:
            return ""

    def thorough(s, end=False):
        """Space plays; Undo of everything gives the first project, Redo of everything the present one"""
        bad = []
        q = (s.k.press("escape"), s.k.press("escape"), s.space())[2]
        if q:
            bad.append(("keyboard", q))
        s.lua("if r.GetPlayState()~=0 then r.OnStopButton() end")
        new = s.settle()
        s.steps = 0
        if end:
            n = s.lua(
                "local n=0 while r.Undo_CanUndo2(0) and n<2000 do r.Undo_DoUndo2(0) n=n+1 end return n",
                60,
            )
            time.sleep(0.3)
            a = s.see()
            d = diff(dict(project=s.first), a)
            d and bad.append(
                (
                    "undo all",
                    f"{n} steps taken back, but the project is not as at the start: "
                    + " / ".join(d),
                )
            )
            s.lua(
                f"for i=1,{int(float(n))} do if not r.Undo_CanRedo2(0) then break end r.Undo_DoRedo2(0) end",
                60,
            )
            time.sleep(0.3)
            b = s.see()
            d = diff(new, b)
            d and bad.append(("redo all", "the project is not as at the end: " + " / ".join(d)))
            s.steps = n
        s.now = s.see()
        return bad

    def run(s, steps, every=20, say=None, known=lambda st, rule, text: None):
        """takes the steps until one breaks a rule: (number of the step, rule, text), or None"""
        s.reset()
        s.done = 0
        s.peeked = taint = False
        for i, st in enumerate(steps):
            if not s.do(st):
                continue
            s.done += 1
            bad, s.now = s.rules(st, s.now)
            if say:
                say(i, st, s.now, bad)
            for rule, text in bad:
                if not known(st, rule, text):
                    return i, rule, text
                taint = True
            if (i + 1) % every == 0:
                for rule, text in s.thorough():
                    if not known(st, rule, text):
                        return i, rule, text
        for rule, text in s.thorough(True):
            # a known mistake before already explains it
            if taint and rule in ("undo all", "redo all"):
                continue
            if not known(["end"], rule, text):
                return len(steps), rule, text


TOGGLES = """IDS={40364,1157,40036,41186,40078,41297,41157,40326,40041,1156,40310,40311,41117,50124,40605,40377,41589,40251,40768,40906,40271,50125,40072,41046,40145,40651,1155,40070,42618,42616,41077,40075,42323,43485,43487,40076,41819,ids"INSPECTOR",ids"LIBRARY",ids"FLEX",ids"LIVE_LOOPS",ids"SMART",ids"STEPS",ids"LISTS",ids"TRANSFORM",ids"MIDI_OTHER_REGIONS",ids"FOLLOW_STACKS",r.NamedCommandLookup"_S&M_SHOW_NOTES_VIEW",r.NamedCommandLookup"_SWS_AWCOUNTRECTOG"}
function state() local o={} for i,c in ipairs(IDS) do o[i]=ts(c) end return table.concat(o," ") end
function back(s) local i=0 for v in s:gmatch("%S+") do i=i+1 v=math.floor(tonumber(v)) if v>=0 and ts(IDS[i])>=0 and ts(IDS[i])~=v then r.Main_OnCommand(IDS[i],0) end end
  for _,k in ipairs{"zoom","zoomed","nudge","solo"} do r.SetExtState("ReaPertino",k,"",false) end end
"""


def draw(seed, n):
    """the steps of a random session"""
    q = random.Random(seed)
    f = lambda: round(q.random(), 2)
    names, weights = zip(*KEYS)
    mods = lambda *m: q.choices(
        [[], ["shift"], ["alt"], ["cmd"], ["alt", "shift"], ["alt", "cmd"], ["shift", "cmd"]],
        [8, 2, 3, 2, 1, 1, 1],
    )[0]
    o = []
    reg = lambda: [
        "region",
        q.randrange(40),
        q.choice([0.02, 0.25, 0.5, 0.75, 0.98, f()]),
        q.choice([0.1, 0.5, 0.9, f()]),
    ]
    lane = lambda: ["lane", q.randrange(14), f(), f()]

    def some():
        return q.choices(
            [
                lambda: reg(),
                lambda: lane(),
                lambda: ["head", q.randrange(14), q.choice(list(HEAD))],
                lambda: ["ruler", f(), q.choice([62, 48, 24, 8])],
                lambda: ["strip", q.randrange(14), q.choice(list(STRIP))],
                lambda: ["inspector", f(), f()],
                lambda: ["library", f(), f()],
                lambda: ["notes", f(), q.choice([0.12, f(), f()])],
                lambda: ["line", q.randrange(6), f(), f()],
                lambda: ["bar", q.choice(list(BAR))],
                lambda: ["row", q.choice(list(ROW))],
                lambda: [q.choice(list(PANELS.values())), f(), f()],
            ],
            [10, 4, 6, 3, 4, 4, 2, 5, 4, 3, 2, 12],
        )[0]()

    for _ in range(n):
        u = q.random()
        if q.random() < 0.09:
            o.append(
                q.choices(
                    [
                        ["command", q.choice(list(PANELS))],
                        ["command", q.choice(COMMANDS)],
                        ["dialog", q.choice(DIALOGS), f(), f()],
                    ],
                    [4, 4, 1],
                )[0]
            )
        elif u < 0.62:
            ch = q.choices(names, weights)[0]
            t = [SAY[a] for a in ACTION.get(ch, []) if a in SAY]
            o.append(
                ["key", ch, *t[:1]]
                if t or q.random() > 0.12 or "screenset" in ACTION.get(ch, [""])[0]
                else ["keys", ch, q.choice([2, 3, 4, "held"])]
            )
        elif u < 0.78:
            o.append(["click", some(), mods()])
        elif u < 0.83:
            o.append(["double", some(), mods()])
        elif u < 0.85:
            o.append(["menu", some()])
        else:
            a = some()
            to = {
                "region": lambda: q.choice(
                    [lane(), reg(), [q.randrange(-150, 150), q.choice([0, 0, 44, -44])]]
                ),
                "lane": lane,
                "line": lambda: [q.randrange(-90, 90), q.randrange(-20, 20)],
                "ruler": lambda: ["ruler", f(), a[2]],
            }.get(a[0], lambda: [q.randrange(-30, 30), q.randrange(-40, 40)])()
            o.append(["drag", a, to, mods()])
    return o


def told(st):
    """a step in words"""
    m = "+".join(st[-1]) if st[0] in ("click", "double", "drag") and st[-1] else ""
    act = [
        x
        for r_ in ROWS
        if st[0] in ("key", "keys") and r_["chord"] == st[1]
        for x in [r_["action_name"]]
    ]
    if st[0] in ("command", "dialog", "locators"):
        return " ".join(map(str, st))
    if st[0] == "keys":
        return f"{B.linux(st[1])} {'held' if st[2] == 'held' else str(st[2]) + ' times, fast'} ({act[0] if act else ''})"
    return (
        f"{B.linux(st[1])} ({act[0] if act else ''})"
        + (f' and type "{st[2]}"' if len(st) > 2 else "")
        if st[0] == "key"
        else f"{m + '-' if m else ''}{st[0]} {' '.join(map(str, st[1]))}"
        + (f" to {' '.join(map(str, st[2]))}" if st[0] == "drag" else "")
    )


def shorten(w, steps, fault, known, limit=600):
    """leaves out blocks of steps as long as the same rule still fails at the same last step"""
    i, rule, _ = fault
    last = steps[i] if i < len(steps) else None
    l = steps[: i + 1]
    end = time.time() + limit

    def still(x):
        q = w.run(x, known=known)
        return q and q[1] == rule and (last is None or q[0] < len(x) and x[q[0]] == last) and q

    best = fault
    k = 2
    # most mistakes need only the last few steps: begin with these, it is much quicker
    while last is not None and k < len(l) and time.time() < end:
        q = still(l[-k:])
        if q:
            l = l[-k:]
            best = q
            break
        k *= 2
    n = max(1, (len(l) - 1) // 2)
    while time.time() < end:
        j = 0
        cut = False
        while j < len(l) - (last is not None) and time.time() < end:
            x = l[:j] + l[j + n :] if last is None else l[:j] + l[min(j + n, len(l) - 1) :]
            q = still(x)
            if q:
                l = x
                best = q
                cut = True
            else:
                j += n
        if n == 1 and not cut:
            break
        n = max(1, n // 2)
    return l, best


# mistakes that are already written down: (rule, pattern for the step in words, pattern for the
# text, number of the finding). O... = REAPER's own behaviour
KNOWN = [
    (
        "no step",
        "solo",
        r"^the project changed without an undo step: (track \d+: [-+] MUTESOLO [\d ]+( / |$)|\.\.\. \d+ more)+$",
        "O8",
    ),
    (
        "undo",
        "",
        r"^one Undo of [^:]*(next: [^)]*\)): (track \d+: [-+] MUTESOLO [\d ]+( / |$)|\.\.\. \d+ more)+$",
        "O8",
    ),
    # a plug-in keeps something about its window among its settings
    (
        "no step",
        "",
        r"^the project changed without an undo step: (track \d+: [-+] [A-Za-z0-9+/=]{100,}( / |$)|\.\.\. \d+ more)+$",
        "O4",
    ),
    # ... ReaEQ the size of its window, which it does not have yet right after Redo
    (
        "redo",
        "",
        r"^Undo and Redo of [^:]*(: [^:]*)?: ((track \d+|master): [-+] [A-Za-z0-9+/=]{100,}( / |$))+$",
        "O4",
    ),
    ("undo", "", '"(Record|Create) \\w+ envelope.*next: Create', "O7"),
    ("empty step", "", "is Record \\w+ envelope", "O7"),
    ("empty step", "", "is Split at razor edit edges", "O1"),
    (
        "empty step",
        "",
        "is (Razor edit|(Select|Edit) razor edit area|Clear razor edits)\\|nil",
        "O1",
    ),
    # REAPER's own commands on keys, the second name of the marker lanes is that of older ones
    (
        "empty step",
        "",
        "is (Toggle show tempo envelope|(Show/hide|Change) region/marker display|Show/hide project markers/regions|Toggle master track visible|Show/hide all track envelopes)\\|nil$",
        "O9",
    ),
    # there the end of an undo block also saw that something else was selected before
    *(
        [("empty step", "", "is ReaPertino: Time stretch regions to locators", "O9")]
        if VERSION < 7050
        else []
    ),
    ("empty step", "Remove active take from MIDI source data pool", "", "O9"),
    ("empty step", "", "is Close FX", "O4"),
    # REAPER shortens the fades of a region when it reads it again, it sounds the same
    (
        "redo",
        "",
        r"^Undo and Redo of [^:]*(: [^:]*)?: (track \d+: [-+] FADE(IN|OUT) [-\d. ]+( / |$))+$",
        "fades",
    ),
    ("empty step", "Item: Set to default color", "", "O9"),
    # the step comes when REAPER's note about it is closed
    ("no step", "Normalize items using most recent settings", "VOLPAN", "O9"),
    ("empty step", "Explode takes", "", "O5"),
    # a point of a line that comes back to its place
    ("empty step", "(drag|double) line", "is (Edit|Copy points in|Reset) envelope", "O14"),
    ("empty step", "drag region", "is Adjust media item fades", "O14"),
    # with the tempo track comes a tempo marker that stays
    ("undo", "", '"Toggle show tempo envelope"', "O9"),
    # a click into a marquee over a grouped region: two steps of REAPER
    ("undo", "click", "Split at razor edit edges.*next: Removed item groups", "O1"),
    # after an edge was dragged REAPER still has a change in mind, its next own action gets a step
    ("empty step", "Select all inside locators", "is Select items in time selection", "O16"),
    # a new note, and the same one made longer or moved in the same drag
    ("undo", "drag notes", "Insert note.*next: MIDI editor: Insert note", "O15"),
    # a click with modifiers on a fader or a pan that stands there already
    ("undo", "", "next: Change active take", "O6"),
    ("empty step", "Insert tempo/time signature", "", "O11"),
    ("empty step", "click", "is Delete razor edit area", "O13"),
    ("empty step", "click (head|strip)", "is Adjust track (pan|volume)", "O12"),
]
KNOWN_STEPS = {}  # the same for checks of the written sessions: name of the check: finding
# short sessions that failed once: (name, number of the finding while it is open, else '', steps).
# They run always, and one with a number has to fail with it
# a new track first: REAPER drops a step when nothing at all is different from the step before, and
# then a mistake stays hidden
REGRESSION = [
    (
        "locators over an empty place, split and crop there",
        "",
        [
            ["key", "alt+enter"],
            ["key", "ctrl+alt+shift+cmd+i"],
            ["key", "shift+period"],
            ["key", "ctrl+alt+shift+cmd+o"],
            ["key", "alt+cmd+t"],
            ["key", "cmd+backslash"],
            ["key", "alt+cmd+l"],
        ],
    ),
    (
        "unlock a region that is not locked",
        "",
        [["click", ["region", 0, 0.5, 0.5], []], ["key", "ctrl+pageup"]],
    ),
    ("show and hide automation", "", [["key", "a"], ["key", "a"]]),
    (
        "stretch to the locators without a selected region",
        "",
        [["click", ["ruler", 0.81, 8], []], ["key", "alt+cmd+l"]],
    ),
    (
        "paste into the piano roll before any notes were copied",
        "",
        [
            ["key", "p"],
            ["click", ["region", 10, 0.75, 0.9], ["shift", "cmd"]],
            ["key", "shift+tab"],
            ["key", "alt+cmd+s"],
            ["key", "cmd+v"],
        ],
    ),
    (
        "hide the marker lane and the output track, all automation off the screen",
        "O9",
        [
            ["key", "quote"],
            ["key", "quote"],
            ["key", "shift+cmd+m"],
            ["key", "shift+cmd+m"],
            ["key", "a"],
            ["key", "shift+cmd+y"],
        ],
    ),
    (
        "hide a track, then H twice: each one step",
        "",
        [
            ["key", "alt+cmd+a"],
            ["click", ["head", 1, "number"], []],
            ["key", "ctrl+h"],
            ["key", "h"],
            ["key", "h"],
        ],
    ),
    (
        "delete a marquee around a region of a group",
        "",
        [["drag", ["lane", 7, 0.01, 0.3], ["lane", 7, 0.95, 0.6], ["cmd"]], ["key", "delete"]],
    ),
    (
        "select overlapped notes, there are none",
        "",
        [["key", "alt+cmd+up"], ["key", "p"], ["key", "shift+o"]],
    ),
    (
        "unhide all with nothing hidden",
        "",
        [["key", "alt+cmd+a"], ["click", ["head", 1, "number"], []], ["key", "ctrl+shift+h"]],
    ),
    (
        "a new track, M, Undo, rename another track and Escape",
        "",
        [
            ["key", "alt+cmd+a"],
            ["key", "m"],
            ["key", "cmd+z"],
            ["click", ["head", 1, "number"], []],
            ["key", "shift+enter"],
            ["key", "escape"],
        ],
    ),
    (
        "set the locators in five ways",
        "",
        [
            ["key", "alt+cmd+a"],
            ["click", ["head", 1, "number"], []],
            ["drag", ["ruler", 0.2, 62], ["ruler", 0.5, 62], []],
            ["key", "ctrl+alt+cmd+o"],
            ["key", "alt+shift+cmd+period"],
            ["key", "shift+cmd+period"],
            ["key", "u"],
            ["key", "ctrl+alt+c"],
            ["key", "alt+period"],
        ],
    ),
    (
        "a marquee and Escape",
        "",
        [["drag", ["lane", 2, 0.3, 0.3], ["lane", 5, 0.6, 0.6], ["cmd"]], ["key", "escape"]],
    ),
    (
        "a marquee and fast Alt+arrows: the regions stay",
        "",
        [
            ["drag", ["lane", 2, 0.3, 0.3], ["lane", 5, 0.6, 0.6], ["cmd"]],
            ["keys", "alt+down", 4],
            ["keys", "alt+right", 4],
            ["keys", "alt+shift+up", 3],
            ["keys", "alt+left", "held"],
        ],
    ),
    (
        "split with the playhead beside the region",
        "",
        [
            ["key", "alt+cmd+a"],
            ["click", ["region", 0, 0.5, 0.5], []],
            ["click", ["ruler", 0.02, 48], []],
            ["key", "cmd+t"],
        ],
    ),
    (
        "stretch a region to the bar on which it ends already",
        "",
        [["key", "alt+cmd+a"], ["click", ["region", 0, 0.5, 0.5], []], ["key", "alt+cmd+b"]],
    ),
    (
        "delete the automation of a track that has none any more",
        "",
        [
            ["click", ["head", 4, "number"], []],
            ["key", "ctrl+shift+cmd+backspace"],
            ["key", "alt+cmd+a"],
            ["click", ["head", 4, "number"], []],
            ["key", "ctrl+shift+cmd+backspace"],
        ],
    ),
    (
        "cut a section and insert silence behind the end of the project",
        "",
        [
            ["key", "alt+cmd+a"],
            ["locators", 200, 210],
            ["click", ["head", 1, "number"], []],
            ["key", "ctrl+cmd+x"],
            ["click", ["head", 2, "number"], []],
            ["key", "ctrl+cmd+i"],
        ],
    ),
    (
        "a track gets the name of its region, a second time changes nothing",
        "",
        [
            ["key", "alt+cmd+a"],
            ["click", ["region", 0, 0.5, 0.5], []],
            ["key", "alt+shift+cmd+n"],
            ["click", ["head", 1, "number"], []],
            ["click", ["region", 0, 0.5, 0.5], []],
            ["key", "alt+shift+cmd+n"],
        ],
    ),
    (
        "a track gets the colour of its region, a second time changes nothing",
        "",
        [
            ["key", "alt+cmd+a"],
            ["click", ["region", 0, 0.5, 0.5], []],
            ["key", "alt+shift+cmd+c"],
            ["click", ["head", 1, "number"], []],
            ["click", ["region", 0, 0.5, 0.5], []],
            ["key", "alt+shift+cmd+c"],
        ],
    ),
    (
        "time stretch and crop without a region",
        "",
        [
            ["click", ["lane", 0, 0.9, 0.95], []],
            ["key", "shift+d"],
            ["key", "alt+cmd+l"],
            ["key", "cmd+backslash"],
        ],
    ),
]
# ---- written sessions ----
from test_library import presets, STATE


class Session(Walk):
    """a written session: named steps with an expected result, and after each one the rules of the random sessions"""

    def __init__(s, r, rep, name):
        super().__init__(r)
        s.rep = rep
        s.name = name
        s.file = f"{r.dir}/song/{name}.rpp"
        os.makedirs(r.dir + "/song", exist_ok=True)

    def begin(s, prepare="", scene=True):
        if scene:
            s.r.scene()
        s.k.numlock()
        s.lua(
            prepare
            + f' r.Main_SaveProjectEx(0,"{s.file}",0) r.Main_openProject("noprompt:{s.file}")'
        )
        s.k.main()
        time.sleep(0.8)
        s.now = s.settle()
        s.first = s.now["project"]
        return s

    def at(s, t, time_, fy=0.7):
        """the pixel of a time on a track"""
        g = {
            l.split(" ")[0]: [float(x) for x in l.split(" ")[1:]]
            for l in s.lua("return geo()").split("\n")
            if l.split(" ")[0] in ("arrange", "view") or l.startswith(f"track {t} ")
        }
        return round(g["arrange"][0] + (time_ - g["view"][0]) * g["view"][1]), round(
            g["arrange"][1] + g["track"][1] + g["track"][2] * fy
        )

    def ruler(s, time_, dy=48):
        x, _ = s.at(1, time_)
        return x, round(
            [
                float(v)
                for l in s.lua("return geo()").split("\n")
                if l.startswith("ruler")
                for v in l.split(" ")[1:]
            ][1]
            + dy
        )

    def head(s, t, part="number"):
        x, y = s.at(t, float(s.lua("return (r.GetSet_ArrangeView2(0,false,0,0,0,0))")), 0)
        return x - 416 + HEAD[part][0], y + HEAD[part][1]

    def step(s, what, act, expr=None, want=None, rules=True):
        """act: keys, or a function. expr is asked until it has the value; rules: False for several steps at once"""
        old = s.now
        t = time.time()
        keys = act if isinstance(act, str) else None
        if keys:
            for c in keys.split():
                s.k.press(c)
                time.sleep(0.12)
        else:
            act()
        if expr:

            def get():
                try:
                    return s.lua(f"local v={expr} return tostring(v)")
                # no region where one should be
                except RuntimeError as e:
                    return str(e).split("\n")[0]

            good = wait(lambda: get() == str(want), 5, 0.08)
            number = KNOWN_STEPS.get(f"{s.name}: {what}")
            if number and not good:
                print(f"  known {number}: {s.name}: {what}")
            else:
                s.rep.check(
                    f"{s.name}: {what}",
                    good and not number,
                    f"finding {number} no longer happens, take it out of KNOWN_STEPS"
                    if number
                    else f"{get()}, expected {want}",
                )
            if not good and os.environ.get("SHOTS"):
                s.r.shot(f"{os.environ['SHOTS']}/{s.name}_{re.sub('[^A-Za-z0-9]+', '_', what)}.png")
        st = ["key", keys] if keys and " " not in keys else ["mouse", [what]]
        if rules:
            bad, s.now = s.rules(st, old)
            for rule, text in bad:
                if not is_known(st, rule, text):
                    s.rep.check(f'{s.name}: {what}: rule "{rule}"', False, text)
        else:
            s.now = s.settle()
        if "-v" in sys.argv:
            print(f"  {time.time() - t:.1f} s  {what}", flush=True)

    # the usual hands, for step(): a click on a track at a time, a drag from there to another place,
    # a click in the ruler, on a track header
    def on(s, t, x, mods=(), fy=0.7):
        return lambda: s.k.click(*s.at(t, x, fy), mods)

    def pull(s, t, x, t2, x2, mods=(), fy=0.7, fy2=None):
        return lambda: s.k.drag(*s.at(t, x, fy), *s.at(t2, x2, fy if fy2 is None else fy2), mods)

    def time(s, x):
        return lambda: s.k.click(*s.ruler(x))

    def track(s, t, part="number", mods=()):
        return lambda: (
            s.k.click(*s.head(t, part), mods),
            wait(lambda: "REAPER v7" in s.k.focus(), 2),
        )

    def line(s, t, x, name="Volume"):
        """the pixel of the automation line of a track at a time, and the height of its lane"""
        y, h = [
            float(v)
            for v in s.lua(
                f'local e=env({t},"{name}") local h=r.GetEnvelopeInfo_Value(e,"I_TCPH") local m=r.GetEnvelopeScalingMode(e) local _,v=r.Envelope_Evaluate(e,{x},0,0) return tv({t},"I_TCPY")+r.GetEnvelopeInfo_Value(e,"I_TCPY").." "..h'
            ).split()
        ]
        return s.at(t, x)[0], s.at(1, x, 0)[1] - float(s.lua('return tv(1,"I_TCPY")')) + y, h

    def menu(s, x, y, *keys):
        """opens a menu by a click and chooses by keys"""
        k = s.k
        return lambda: (
            k.click(x, y),
            wait(lambda: "menu" in k.others(), 3),
            time.sleep(0.2),
            [(k.press(c), time.sleep(0.08)) for c in keys],
            time.sleep(0.3),
        )

    def field(s, x, y):
        """double click on a number of the inspector until it can be typed in: on a very busy machine the two clicks come too late for one double click"""
        return any(
            (
                s.k.drag(x, y, x, y, double="panel"),
                wait(
                    lambda: s.lua("return title(r.BR_Win32_GetFocus())") == "Inspector", 1.5, 0.05
                ),
            )[1]
            or time.sleep(0.5)
            for _ in range(4)
        )

    def finish(s):
        """Undo of everything, Redo of everything, save, quit, start, open: always the same project"""
        s.k.press("escape")
        s.tidy()
        end = s.now = s.settle()
        for rule, text in s.thorough(True):
            is_known(["end"], rule, text) or s.rep.check(f"{s.name}: {rule}", False, text)
        s.rep.check(f"{s.name}: there was something to undo", float(s.steps) > 5, s.steps)
        s.k.main()
        s.k.press("cmd+s")
        s.rep.check(
            f"{s.name}: Ctrl+S saves",
            wait(lambda: s.lua("return r.IsProjectDirty(0)") == "0", 5, 0.1),
        )
        a = s.settle()
        panels = s.lua(
            'return ts(ids"INSPECTOR").." "..math.max(0,ts(ids"LIBRARY")).." "..ts(40078)'
        )
        restart(s.r)
        s.k = Hands(s.r.d)
        s.lua(f'r.Main_openProject("noprompt:{s.file}")')
        time.sleep(1)
        b = s.settle()
        # REAPER keeps the id of the output in the project since 7.78
        d = [
            x
            for x in diff(a, b, most=6)
            if VERSION >= 7078 or not re.match(r"master: . TRACKID ", x)
        ]
        # windows of plug-ins open again with their project
        s.rep.check(f"{s.name}: saved, restarted, opened: the same project", not d, " / ".join(d))
        w = [x for x in s.k.others() if not x.startswith("VST")]
        s.rep.check(f"{s.name}: no window with an error after the restart", not w, w)
        p = s.lua('return ts(ids"INSPECTOR").." "..math.max(0,ts(ids"LIBRARY")).." "..ts(40078)')
        s.rep.check(f"{s.name}: the panels are as before", p == panels, f"{p}, before {panels}")


# "v": below -4.4 dB. The song is drawn a few pixels wider by an older REAPER (common.py): a click
# is up to 10 ms beside the place
POINTS = lambda t: (
    f'(function() local e,o=env({t},"Volume"),{{}} for i=0,r.CountEnvelopePoints(e)-1 do local _,x,v=r.GetEnvelopePoint(e,i) o[#o+1]=string.format("%.4g",{"math.floor(x*20+.5)/20" if VERSION < 7068 else "x"})..(r.ScaleFromEnvelopeMode(r.GetEnvelopeScalingMode(e),v)<.6 and "v" or "") end return table.concat(o," ") end)()'
)
POOLED = '(function() local a={} for i=1,2 do a[i]=select(2,r.GetItemStateChunk(I(9,i),"",false)):match("POOLEDEVTS (%S+)") end return tostring(a[1]==a[2]) end)()'


def regions(s):
    """editing regions with automation"""
    s.begin()
    k = s.k
    S = s.step
    S("X closes the mixer", "x", "ts(40078)", 0)
    S("click a region", s.on(3, 15), "seltxt()", "3:14.0")
    S("click in the ruler", s.time(16), "cur()", "16.0")
    S("Ctrl+T splits it", "cmd+t", "its(3)", "6+6 14+2 16+4 22+6")
    S("Ctrl+Z", "cmd+z", "its(3)", "6+6 14+6 22+6")
    S("Ctrl+Shift+Z", "shift+cmd+z", "its(3)", "6+6 14+2 16+4 22+6")
    S("click the right part", s.on(3, 18), "seltxt()", "3:16.0")
    S("nudge right", "alt+right", "its(3)", "6+6 14+2 16.5+4 22+6")
    S("nudge left", "alt+left", "its(3)", "6+6 14+2 16+4 22+6")
    S("drag it one bar to the right", s.pull(3, 17, 3, 19.05), "its(3)", "6+6 14+2 18+4 22+6")
    S("click another", s.on(9, 12), "seltxt()", "9:10.0")
    S("Delete", "delete", "its(9)", "2+6 18+6")
    S("Alt-drag copies", s.pull(9, 4, 9, 12.1, ["alt"]), "its(9)", "2+6 10+6 18+6")
    S("... with notes of its own", lambda: 0, POOLED, "false")
    S("... Undo takes the copy away", "cmd+z", "its(9)", "2+6 18+6")
    S(
        "Alt+Shift-drag makes an alias",
        s.pull(9, 4, 9, 12.1, ["alt", "shift"]),
        POOLED + '.." "..its(9)',
        "true 2+6 10+6 18+6",
    )
    S("drag the right edge", s.pull(9, 23.95, 9, 22.05), "its(9)", "2+6 10+6 18+4")
    S("click it", s.on(9, 20), "seltxt()", "9:18.0")
    S("playhead", s.time(21), "cur()", "21.0")
    S("Ctrl+]: its end goes there", "cmd+bracketright", "its(9)", "2+6 10+6 18+3")
    S("playhead", s.time(19), "cur()", "19.0")
    S("Ctrl+[: its start goes there", "cmd+bracketleft", "its(9)", "2+6 10+6 19+2")
    S("loop on", "ctrl+alt+l", "its(9)", "2+6 10+6 19+9")
    S("loop off", "ctrl+alt+l", "its(9)", "2+6 10+6 19+2")
    S("Ctrl+R repeats", "cmd+r", "its(9)", "2+6 10+6 19+2 21+2")
    S(
        "Super+M mutes the copy",
        lambda: (k.click(*s.at(9, 22)), k.press("ctrl+m")),
        'r.GetMediaItemInfo_Value(I(9,3),"B_MUTE").." "..r.GetMediaItemInfo_Value(I(9,4),"B_MUTE")',
        "0.0 1.0",
    )
    S(
        "fade-in by its handle",
        lambda: k.drag(*s.at(12, 2.6, 0.06), *s.at(12, 4, 0.06)),
        'string.format("%.1f",r.GetMediaItemInfo_Value(I(12,1),"D_FADEINLEN"))',
        "2.0",
    )
    S(
        "Ctrl-drag: a marquee over three tracks",
        s.pull(5, 11.05, 7, 13.05, ["cmd"]),
        "rs()",
        "5:11+13 6:11+13 7:11+13",
    )
    S(
        "Delete takes what is inside",
        "delete",
        'its(5).."/"..its(6).."/"..its(7)',
        "2+6 10+1 13+3 18+6/4+6 13+5 20+6/6+5 14+6 22+6",
    )
    S(
        "... Undo",
        "cmd+z",
        'its(5).."/"..its(6).."/"..its(7).."/"..rs()',
        "2+6 10+6 18+6/4+6 12+6 20+6/6+6 14+6 22+6/5:11+13 6:11+13 7:11+13",
    )
    S(
        "a click in the marquee splits at its borders",
        s.on(5, 12),
        'its(5).."/"..its(6)',
        "2+6 10+1 11+2 13+3 18+6/4+6 12+1 13+5 20+6",
    )
    S("Esc clears it", "escape", "rs()", "")
    S(
        "two parts selected",
        lambda: (k.click(*s.at(5, 10.5)), k.click(*s.at(5, 12), ["shift"])),
        "seltxt()",
        "5:10.0 5:11.0",
    )
    S("Ctrl+J joins them", "cmd+j", "its(5)", "2+6 10+3 13+3 18+6")
    S("click the header", s.track(5), "trk()", 5)
    S("A shows the volume line", "a", 'vis(env(5,"Volume"))', 1)

    # a double click on the line, or a drag of the point there
    def tap(x, to=None):
        X, y, h = s.line(5, x)
        k.drag(X, y + h * 0.4, X, y + h * (to or 0.4), double=not to)

    for i, x in enumerate((13, 18.5, 20)):
        S(
            f"double click on the line at {x}: a point",
            lambda: tap(x),
            POINTS(5),
            " ".join(["0", "13", "18.5", "20"][: i + 2]),
        )
    S("drag one down", lambda: tap(18.5, 0.8), POINTS(5), "0 13 18.5v 20")
    S(
        "move the region: its automation goes with it",
        s.pull(5, 22, 5, 23.1),
        'its(5).." "..' + POINTS(5) + ':match("19.5v 21$")',
        "2+6 10+3 13+3 19+6 19.5v 21",
    )
    S(
        "Undo of both at once",
        "cmd+z",
        'its(5).." "..' + POINTS(5),
        "2+6 10+3 13+3 18+6 0 13 18.5v 20",
    )
    S(
        "nudge does it too",
        lambda: (k.click(*s.at(5, 22)), k.press("alt+right")),
        'its(5).." "..' + POINTS(5) + ':match("19v 20.5$")',
        "2+6 10+3 13+3 18.5+6 19v 20.5",
    )
    S("Undo", "cmd+z", "its(5)", "2+6 10+3 13+3 18+6")
    S(
        "shuffle left",
        lambda: (k.click(*s.at(5, 22)), k.press("alt+bracketleft")),
        "its(5)",
        "2+6 10+3 13+3 16+6",
    )
    S("... takes the automation along", lambda: 0, POINTS(5) + ':match("16%.5v 18")', "16.5v 18")
    S("Undo", "cmd+z", 'its(5).." "..' + POINTS(5), "2+6 10+3 13+3 18+6 0 13 18.5v 20")
    S(
        "Ctrl+X, playhead, Ctrl+V",
        lambda: (
            k.click(*s.at(5, 22)),
            k.press("cmd+x"),
            time.sleep(0.4),
            k.click(*s.ruler(17)),
            k.press("cmd+v"),
        ),
        "its(5)",
        "2+6 10+3 13+3 17+6",
        rules=False,
    )
    S("A hides the line", "a", 'vis(env(5,"Volume"))', 0)
    S(
        "Q quantizes nothing that stands on the grid",
        lambda: (k.click(*s.at(3, 18.5)),),
        "seltxt()",
        "3:18.0",
    )
    S("Ctrl+Super+X cuts out the cycle", "ctrl+cmd+x", "its(1)", "2+6 10+6")
    s.finish()


NAMES = '(function() local o={} for i=1,r.CountTracks(0) do o[#o+1]=select(2,r.GetTrackName(T(i))) end return table.concat(o,"/").." "..trk() end)()'
# the first region: which take plays, of how many, its name
FIRST = '(function() local it=I(1,1) if not it then return "none" end local a=r.GetActiveTake(it) return string.format("%d of %d %s",r.GetMediaItemTakeInfo_Value(a,"IP_TAKENUMBER")+1,r.CountTakes(it),r.GetTakeName(a)) end)()'
# its lanes, * = plays
LANES = '(function() local o={} for i=1,r.CountTrackMediaItems(T(1)) do local it=I(1,i) if P(it)<.01 then o[#o+1]=string.format("%d%s",r.GetMediaItemInfo_Value(it,"I_FIXEDLANE"),r.GetMediaItemInfo_Value(it,"C_LANEPLAYS")>0 and "*" or "") end end table.sort(o) return table.concat(o," ") end)()'


def record(s, notes, stop="space"):
    """R, some notes from REAPER's virtual keyboard, Space"""
    s.k.press("r")
    wait(lambda: s.lua("return r.GetPlayState()") == "5", 5, 0.05)
    for n in notes:
        s.lua(f"r.StuffMIDIMessage(0,0x90,{n},100)")
        time.sleep(0.25)
        s.lua(f"r.StuffMIDIMessage(0,0x80,{n},0)")
    time.sleep(0.2)
    s.k.press(stop)
    wait(lambda: s.lua("return r.GetPlayState()") == "0", 5, 0.05)


def takes(s):
    """recording takes and choosing between them"""
    s.begin(scene=False)
    k = s.k
    S = s.step
    S("a new instrument track", "alt+cmd+s", NAMES, "Inst 1 1")
    S("B closes the library that came with it", "b", 'math.max(0,ts(ids"LIBRARY"))', 0)
    for i, n in enumerate(((60, 62), (64, 65, 67), (70,))):
        S(
            f"back to the start, record take {i + 1}",
            lambda: (k.press("enter"), time.sleep(0.2), record(s, n)),
            FIRST,
            f"{i + 1} of {i + 1} 01-Inst 1-MIDI",
        )
        S(
            f"... and Space plays it",
            lambda: (k.press("enter"), k.press("space")),
            "r.GetPlayState()",
            1,
        )
        S("... and stops", "space", "r.GetPlayState()", 0)
    S("Ctrl+Z takes the third one back", "cmd+z", FIRST, "2 of 2 01-Inst 1-MIDI")
    S("Ctrl+Shift+Z", "shift+cmd+z", FIRST, "3 of 3 01-Inst 1-MIDI")
    S(
        "a recording that is thrown away: Ctrl+.",
        lambda: (k.press("enter"), time.sleep(0.2), record(s, (50,), "cmd+period")),
        FIRST,
        "3 of 3 01-Inst 1-MIDI",
    )
    click = s.on(1, 0.3, fy=0.52)
    S(
        "click the second take: it plays",
        click,
        'seltxt().." "..' + FIRST,
        "1:0.0 2 of 3 01-Inst 1-MIDI",
    )
    S("the take before", "shift+cmd+up", FIRST, "1 of 3 01-Inst 1-MIDI")
    S("the next one", "shift+cmd+down", FIRST, "2 of 3 01-Inst 1-MIDI")
    S(
        "Shift+T gives it a name",
        lambda: (
            k.press("shift+t"),
            wait(lambda: k.others(), 3),
            time.sleep(0.2),
            k.say("solo"),
            k.press("enter"),
        ),
        FIRST,
        "2 of 3 solo",
    )
    S(
        "Alt+Shift+Backspace deletes it",
        "alt+shift+backspace",
        "(function() local n=0 for i=0,r.CountTakes(I(1,1))-1 do if r.GetTake(I(1,1),i) then n=n+1 end end return n end)()",
        2,
    )
    S("... Undo", "cmd+z", FIRST, "2 of 3 solo")
    S("Undo leaves the region selected", lambda: 0, "seltxt()", "1:0.0")
    S("click it again", click, "seltxt()", "1:0.0")
    S("Flatten and Merge", "alt+u", FIRST, "1 of 1 solo")
    S("... Undo", "cmd+z", FIRST, "2 of 3 solo")
    S("click", click, "seltxt()", "1:0.0")
    S("Flatten", "alt+shift+u", FIRST, "1 of 1 solo")
    S("... Undo", "cmd+z", FIRST, "2 of 3 solo")
    S("click", click, "seltxt()", "1:0.0")
    S("Unpack to new tracks", "ctrl+shift+cmd+u", "r.CountTracks(0)", 4)
    S("... Undo", "cmd+z", 'r.CountTracks(0).." "..' + FIRST, "1 2 of 3 solo")
    S("click", click, "seltxt()", "1:0.0")
    S(
        "two regions as takes: copy, Pack Take Folder",
        lambda: (
            k.press("cmd+r"),
            time.sleep(0.5),
            k.press("shift+left"),
            time.sleep(0.3),
            k.press("ctrl+shift+cmd+f"),
        ),
        "r.CountTakes(I(1,1))>3",
        "true",
        rules=False,
    )
    S("... Undo of the packing", "cmd+z", "r.CountTakes(I(1,1))", 3)
    S("... and of the copy", "cmd+z", FIRST, "2 of 3 solo")
    S("click", click, "seltxt()", "1:0.0")
    S(
        "Alt+Q: a lane for each take",
        "alt+q",
        LANES + ':gsub("%*","").." "..tv(1,"I_FREEMODE")',
        "0 1 2 2.0",
    )
    was = s.lua("return " + LANES)
    S("next lane", "shift+cmd+down", LANES + "~=" + json.dumps(was), "true")
    S("the lane before", "shift+cmd+up", LANES, was)
    h = s.lua('return tv(1,"I_TCPH")')
    S("Alt+F closes the lanes", "alt+f", 'tv(1,"I_TCPH")<' + h, "true")
    S("... and opens them", "alt+f", 'tv(1,"I_TCPH")', h)
    S("Ctrl+Alt+A: an audio track", "alt+cmd+a", NAMES, "Inst 1/Audio 1 2")
    # there is no microphone here
    s.lua(
        'r.SetMediaTrackInfo_Value(T(2),"I_RECMODE",1) r.TrackFX_AddByName(T(2),"tonegenerator",false,-1) r.Undo_OnStateChangeEx2(0,"records its output",-1,-1)'
    )
    s.now = s.settle()
    S(
        "an audio take",
        lambda: (k.press("enter"), k.press("r"), time.sleep(1), k.press("space")),
        'r.CountTrackMediaItems(T(2)).." "..tostring(r.TakeIsMIDI(r.GetActiveTake(I(2,1))))',
        "1 false",
    )
    S("... Undo", "cmd+z", "r.CountTrackMediaItems(T(2))", 0)
    S("... Redo", "shift+cmd+z", "r.CountTrackMediaItems(T(2))", 1)
    s.finish()


MARKS = '(function() local o={} local _,n,m=r.CountProjectMarkers(0) for i=0,n+m-1 do local _,g,a,b,name,num=r.EnumProjectMarkers(i) o[#o+1]=string.format("%s%d %s %g",g and "R" or "M",num,name,a)..(g and string.format("-%g",b) or "") end return table.concat(o,", ") end)()'
COLOUR = "r.GetTrackColor(T(1))"


def song(s):
    """a song from nothing"""
    s.begin(scene=False)
    k = s.k
    S = s.step
    menu = s.menu

    def typed(key, text):
        return lambda: (
            k.press(key),
            wait(lambda: k.others(), 3),
            time.sleep(0.2),
            k.say(text),
            k.press("enter"),
        )

    def named(text):
        return lambda: (k.press("shift+enter"), time.sleep(0.4), k.say(text), k.press("enter"))

    def display(x, y, text):
        return lambda: (
            k.click(x, y),
            time.sleep(0.4),
            k.press("cmd+a"),
            k.say(text),
            k.press("enter"),
        )

    S("Ctrl+Alt+S: an instrument track", "alt+cmd+s", NAMES, "Inst 1 1")
    S("... the library opens for its sound", lambda: 0, 'ts(ids"LIBRARY")', 1)
    S("... B closes it", "b", 'math.max(0,ts(ids"LIBRARY"))', 0)
    # the checks of the last step did Undo and Redo, REAPER then forgets the track touched last
    S("Shift+Enter names it", named("drums"), NAMES, "drums 1")
    S("Ctrl+Alt+A: an audio track", "alt+cmd+a", NAMES, "drums/Audio 1 2")
    S("... click it", s.track(2), "trk()", 2)
    S("Ctrl+Alt+X: a MIDI track", "alt+cmd+x", NAMES, "drums/Audio 1/Inst 1 3")
    S("... its name", named("bass"), NAMES, "drums/Audio 1/bass 3")
    S("M", "m", 'tv(3,"B_MUTE")', "1.0")
    S("... Undo", "cmd+z", 'tv(3,"B_MUTE")', "0.0")
    S("click the audio track", s.track(2), "trk()", 2)
    S(
        "Shift+Enter, Escape: Redo is still there",
        lambda: (k.press("shift+enter"), time.sleep(0.4), k.press("escape")),
        "tostring(r.Undo_CanRedo2(0)~=nil)",
        "true",
    )
    S("click the last track", s.track(3), "trk()", 3)
    S(
        "up arrow, name",
        lambda: (k.press("up"), time.sleep(0.2), named("voice")()),
        NAMES,
        "drums/voice/bass 2",
    )
    S("click the first track", s.track(1), "trk()", 1)
    old = s.lua("return " + COLOUR)
    S(
        "the track section of the inspector, a colour",
        lambda: (
            k.click(209, 209),
            time.sleep(0.6),
            k.click(183, 275),
            time.sleep(0.6),
            k.click(18, 305),
            time.sleep(0.3),
        ),
        COLOUR + '~="' + old + '"',
        "true",
    )
    S("... Undo", "cmd+z", COLOUR, old)
    S("... Redo", "shift+cmd+z", COLOUR + '~="' + old + '"', "true")
    S("click the track again", s.track(1), "trk()", 1)
    icon = 'select(2,r.GetSetMediaTrackInfo_String(T(1),"P_EXT:reapertino_icon","",false))'
    S(
        "no icon, by the menu of the inspector",
        menu(203, 308, "down", "down", "enter"),
        icon,
        "none",
    )
    S("... the icon follows the name again", menu(203, 308, "down", "enter"), icon, "")
    S("the tempo in the display", display(977, 33, "96"), "r.Master_GetTempo()", "96.0")
    S(
        "the time signature",
        display(1033, 33, "3/4"),
        'table.concat({r.TimeMap_GetTimeSigAtTime(0,0)}," ",1,2)',
        "3 4",
    )
    S(
        "... back to 4/4",
        display(1033, 33, "4/4"),
        'table.concat({r.TimeMap_GetTimeSigAtTime(0,0)}," ",1,2)',
        "4 4",
    )
    S("... and 120", display(977, 33, "120"), "r.Master_GetTempo()", "120.0")
    S(
        "the key: D major",
        menu(1033, 51, "down", "down", "down", "enter"),
        'select(2,r.GetProjExtState(0,"ReaPertino","key"))',
        2,
        rules=False,
    )
    S("K switches the click on", "k", "ts(40364)", 1)
    S("... and off", "k", "ts(40364)", 0)
    S(
        "record on the drums",
        lambda: record(s, (36, 38, 36)),
        '(function() local n=select(2,r.MIDI_CountEvts(r.GetActiveTake(I(1,1)))) return n.." "..r.CountTrackMediaItems(T(1)) end)()',
        "3 1",
    )
    S(
        "U: the cycle around the region, whole bars",
        "u",
        'table.concat({loc()}," ").." "..r.GetSetRepeat(-1)',
        "0.0 2.0 1",
    )
    S("Space plays in the cycle", "space", "r.GetPlayState()", 1)
    S(
        "... two rounds later it still does",
        lambda: time.sleep(2.3),
        "r.GetPlayState()==1 and r.GetPlayPosition()<2.1",
        "true",
    )
    S("Space stops", "space", "r.GetPlayState()", 0)
    S("C switches the cycle off", "c", "r.GetSetRepeat(-1)", 0)
    S("Ctrl+R repeats the region", "cmd+r", "r.CountTrackMediaItems(T(1))", 2)
    S("... and again", "cmd+r", "r.CountTrackMediaItems(T(1))", 3)
    S("the playhead to bar 3 by mouse", s.time(4), "cur()", "4.0")
    S("Alt+' makes a marker", "alt+quote", MARKS, "M1  4")
    S("Shift+' names it", typed("shift+quote", "verse"), MARKS, "M1 verse 4")
    S("two bars forward", "period period", "cur()", "8.0")
    S("a second marker", "alt+quote", MARKS, "M1 verse 4, M2  8")
    S("... its name", typed("shift+quote", "chorus"), MARKS, "M1 verse 4, M2 chorus 8")
    S("Alt+, goes to the marker before", "alt+comma", "cur()", "4.0")
    S("... with the locators around it", lambda: 0, 'table.concat({loc()}," ")', "4.0 8.0")
    S(
        "Super+Alt+C: the cycle by marker",
        "ctrl+alt+c",
        'table.concat({loc()}," ").." "..r.GetSetRepeat(-1)',
        "4.0 8.0 1",
    )
    S("keypad 2 goes to the second", "kp:2", "cur()", "8.0")
    S("Alt+Backspace deletes it", "alt+backspace", MARKS, "M1 verse 4")
    S("... Undo", "cmd+z", MARKS, "M1 verse 4, M2 chorus 8")
    S(
        "click the bass, record there too",
        lambda: (
            s.track(3)(),
            time.sleep(0.4),
            k.press("enter"),
            k.press("c"),
            time.sleep(0.3),
            record(s, (40, 43)),
        ),
        'r.CountTrackMediaItems(T(3)).." "..r.CountTrackMediaItems(T(1))',
        "1 3",
    )
    S(
        "Ctrl+Alt+Shift+D: the track with everything",
        "alt+shift+cmd+d",
        'r.CountTracks(0).." "..r.CountTrackMediaItems(T(4))',
        "4 1",
    )
    S("Ctrl+Backspace deletes it", "cmd+backspace", "r.CountTracks(0)", 3)
    S("Enter goes to the start", "enter", "cur()", "0.0")
    s.finish()


# notes of the region in the editor: how many there are, and the selected ones as pitch@start-end velocity, m = muted
NOTES = '(function() local ed=r.MIDIEditor_GetActive() local t=ed and r.MIDIEditor_GetTake(ed) or r.GetActiveTake(I(3,1)) local o={} local n=select(2,r.MIDI_CountEvts(t)) for i=0,n-1 do local _,sel,mu,a,b,_,p,v=r.MIDI_GetNote(t,i) if sel then o[#o+1]=string.format("%d@%.5g-%.5g v%d%s",p,r.MIDI_GetProjTimeFromPPQPos(t,a),r.MIDI_GetProjTimeFromPPQPos(t,b),v,mu and "m" or "") end end return n..": "..table.concat(o," ") end)()'
# the region in the editor: track, start
EDITOR = '(function() local e=r.MIDIEditor_GetActive() local t=e and r.MIDIEditor_GetTake(e) if not t then return "closed" end local it=r.GetMediaItemTake_Item(t) return math.floor(r.GetMediaTrackInfo_Value(r.GetMediaItemTrack(it),"IP_TRACKNUMBER")).." "..P(it) end)()'


def piano(s):
    """the piano roll of the region at 6 on track 3"""
    s.begin()
    k = s.k
    S = s.step
    # pixel of a time and a pitch, as the editor opens on this region
    at = lambda t, p: (round(443 + (t - 6) * 236.2), round(943 - (p - 51) * 7))
    hit = lambda t, p, mods=(): lambda: k.click(*at(t, p), mods)
    pull = lambda t, p, t2, p2, mods=(), **kw: lambda: k.drag(*at(t, p), *at(t2, p2), mods, **kw)
    S("click the region", s.on(3, 7), "seltxt()", "3:6.0")
    S("P opens it", "p", EDITOR, "3 6.0")
    S("click a note", hit(6.6, 56), NOTES, "12: 56@6.4688-6.7812 v56")
    S(
        "drag it: sideways on the grid, and two up",
        pull(6.6, 56, 7.13, 58),
        NOTES,
        "12: 58@7-7.3125 v56",
    )
    S("Undo", "cmd+z", NOTES + ":sub(1,3)", "12:")
    S("click it again", hit(6.6, 56), NOTES, "12: 56@6.4688-6.7812 v56")
    S("Alt-drag copies it", pull(6.6, 56, 7.13, 45, ("alt",)), NOTES, "13: 45@7-7.3125 v56")
    S("Backspace deletes the copy", "backspace", NOTES, "12: ")
    S(
        "Ctrl-click: a new note",
        hit(6.27, 44, ("cmd",)),
        NOTES + ':match("^13: 44@6.25")',
        "13: 44@6.25",
    )
    S(
        "double click: another one",
        pull(6.52, 47, 6.52, 47, double=True),
        NOTES + ':match("^14: 47@6.5")',
        "14: 47@6.5",
    )
    S("Undo", "cmd+z", NOTES + ":sub(1,3)", "13:")
    S(
        "Undo again, twice: to select notes is a step in the piano roll",
        "cmd+z cmd+z",
        NOTES + ":sub(1,3)",
        "12:",
        rules=False,
    )
    S(
        "a rubber band around three",
        pull(6.05, 45, 7.3, 63),
        NOTES,
        "12: 51@6-6.3125 v50 56@6.4688-6.7812 v56 61@6.9375-7.25 v62",
    )
    S(
        "Alt+Up: a semitone",
        "alt+up",
        NOTES,
        "12: 52@6-6.3125 v50 57@6.4688-6.7812 v56 62@6.9375-7.25 v62",
    )
    S(
        "Alt+Shift+Down: an octave",
        "alt+shift+down",
        NOTES,
        "12: 40@6-6.3125 v50 45@6.4688-6.7812 v56 50@6.9375-7.25 v62",
    )
    S(
        "= makes them louder",
        "equal shift+equal",
        NOTES,
        "12: 40@6-6.3125 v61 45@6.4688-6.7812 v67 50@6.9375-7.25 v73",
        rules=False,
    )
    S("Q: to the grid", "q", NOTES, "12: 40@6-6.3125 v61 45@6.5-6.8125 v67 50@7-7.3125 v73")
    S(
        "Ctrl+Alt+Q: as played",
        "alt+cmd+q",
        NOTES,
        "12: 40@6-6.3125 v61 45@6.4688-6.7812 v67 50@6.9375-7.25 v73",
    )
    S(
        "Alt+Right: one line of the grid",
        "alt+right",
        NOTES,
        "12: 40@6.125-6.4375 v61 45@6.5938-6.9062 v67 50@7.0625-7.375 v73",
    )
    S(
        "Alt+Shift+Right: longer",
        "alt+shift+right",
        NOTES,
        "12: 40@6.125-6.5625 v61 45@6.5938-7.0312 v67 50@7.0625-7.5 v73",
    )
    S(
        "Super+M mutes them",
        "ctrl+m",
        NOTES,
        "12: 40@6.125-6.5625 v61m 45@6.5938-7.0312 v67m 50@7.0625-7.5 v73m",
    )
    S(
        "... and not",
        "ctrl+m",
        NOTES,
        "12: 40@6.125-6.5625 v61 45@6.5938-7.0312 v67 50@7.0625-7.5 v73",
    )
    S(
        "copy, playhead to 9 in the ruler, paste",
        lambda: (
            k.press("cmd+c"),
            time.sleep(0.2),
            k.click(at(9, 0)[0], 775),
            time.sleep(0.3),
            k.press("cmd+v"),
        ),
        NOTES,
        "15: 40@9-9.4375 v61 45@9.4688-9.9062 v67 50@9.9375-10.375 v73",
    )
    S("Space plays from there", "space", "r.GetPlayState()", 1)
    S("... and stops", "space", "r.GetPlayState()", 0)
    S("Undo of the paste", "cmd+z", NOTES + ":sub(1,3)", "12:")
    S("Shift+Home: the first note", "shift+home", NOTES, "12: 40@6.125-6.5625 v61")
    S("Right: the next one", "right", NOTES, "12: 45@6.5938-7.0312 v67")
    S(
        "Shift+Right: and another",
        "shift+right",
        NOTES,
        "12: 45@6.5938-7.0312 v67 50@7.0625-7.5 v73",
    )
    S("Ctrl+R: once more behind them", "cmd+r", NOTES + ":sub(1,3)", "14:")
    S(
        "playhead into a note, Ctrl+T splits it",
        lambda: (
            k.press("cmd+a"),
            time.sleep(0.2),
            k.click(at(9.5, 0)[0], 775),
            time.sleep(0.3),
            k.press("cmd+t"),
        ),
        NOTES + ":sub(1,3)",
        "15:",
    )
    S(
        "Ctrl+A, Shift+\\: legato",
        lambda: (k.press("cmd+a"), time.sleep(0.2), k.press("shift+backslash")),
        NOTES + ':match("40@6.125%-6.5938")',
        "40@6.125-6.5938",
    )
    S(
        "Tab, then Down: another track",
        lambda: (k.press("tab"), time.sleep(0.3), k.press("down")),
        "trk()",
        4,
    )
    S(
        "... Backspace there leaves the notes alone",
        lambda: (k.press("shift+d"), time.sleep(0.2), k.press("backspace")),
        NOTES + ":sub(1,3)..r.CountMediaItems(0)",
        "15:" + s.lua("return r.CountMediaItems(0)"),
    )
    S(
        "Tab back, select a note, Backspace",
        lambda: (
            k.press("tab"),
            time.sleep(0.3),
            k.press("shift+home"),
            time.sleep(0.2),
            k.press("backspace"),
        ),
        NOTES,
        "14: ",
    )
    S("click a region on another track: the editor shows it", s.on(5, 11), EDITOR, "5 10.0")
    S("P closes the editor", "p", EDITOR, "closed")
    S(
        "double click on the first region opens it",
        lambda: k.drag(*s.at(3, 7), *s.at(3, 7), double=True),
        EDITOR + '.." "..' + NOTES + ":sub(1,3)",
        "3 6.0 14:",
    )
    S(
        "its edits are still there",
        lambda: k.press("shift+home"),
        NOTES + ':match(": 45@6.59")',
        ": 45@6.59",
    )
    S("E closes it", "e", EDITOR, "closed")
    s.finish()


# effects of a track in their order: name, off, open (its window)
def EFFECTS(t):
    return (
        '(function(t) local o={} for i=0,r.TrackFX_GetCount(t)-1 do local _,n=r.TrackFX_GetFXName(t,i) o[#o+1]=n:gsub("^.-: ",""):gsub(" %%(.*","")..(r.TrackFX_GetEnabled(t,i) and "" or " off")..(r.TrackFX_GetFloatingWindow(t,i) and " open" or "") end return table.concat(o,", ") end)(T(%d))'
        % t
    )


def mix(s):
    """effects, sends, stacks, mute and solo, faders, automation"""
    s.begin()
    k = s.k
    S = s.step
    menu = s.menu
    strip = lambda t, part: (279 + 77 * (t - 1), 687 + STRIP[part])
    dB = lambda t: f'string.format("%.1f",20*math.log(tv({t},"D_VOL"),10))'
    state = lambda t: (
        f'string.format("%d%d%d",tv({t},"B_MUTE"),tv({t},"I_SOLO")>0 and 1 or 0,tv({t},"I_RECARM"))'
    )
    S("click a track", s.track(3), "trk()", 3)
    S(
        "the region part of the inspector closes: the strips are free",
        lambda: k.click(208, 123),
        "1",
        1,
    )
    S(
        "click an effect in the mixer: its window opens",
        lambda: k.click(*strip(3, "slot1")),
        EFFECTS(3),
        "ReaEQ open, ReaDelay",
        rules=False,
    )
    S(
        "... the second one",
        lambda: k.click(*strip(3, "slot2")),
        EFFECTS(3),
        "ReaEQ open, ReaDelay open",
        rules=False,
    )
    S(
        "click the name in the mixer, V hides both",
        lambda: (k.click(*strip(3, "name")), time.sleep(0.3), k.press("v")),
        EFFECTS(3),
        "ReaEQ, ReaDelay",
    )
    S("... V shows them", "v", EFFECTS(3), "ReaEQ open, ReaDelay open", rules=False)
    S("... and hides them", "v", EFFECTS(3), "ReaEQ, ReaDelay")
    S(
        "Shift-click switches it off",
        lambda: k.click(*strip(3, "slot1"), ("shift",)),
        EFFECTS(3),
        "ReaEQ off, ReaDelay",
    )
    S("Alt-click removes it", lambda: k.click(*strip(3, "slot1"), ("alt",)), EFFECTS(3), "ReaDelay")
    S("... Undo", "cmd+z", EFFECTS(3), "ReaEQ off, ReaDelay")
    S("... Undo again", "cmd+z", EFFECTS(3), "ReaEQ, ReaDelay")
    S(
        "copy the channel strip, paste it on track 5",
        lambda: (
            s.track(3)(),
            time.sleep(0.3),
            k.press("alt+cmd+c"),
            time.sleep(0.3),
            s.track(5)(),
            time.sleep(0.3),
            k.press("alt+cmd+v"),
        ),
        EFFECTS(5),
        "ReaEQ, ReaDelay",
    )
    S(
        "the strip in the inspector: drag the first effect below the second",
        lambda: k.drag(57, 594, 57, 620),
        EFFECTS(5),
        "ReaDelay, ReaEQ",
    )
    S(
        "... Alt-drag copies one",
        lambda: k.drag(57, 594, 57, 630, ("alt",)),
        EFFECTS(5),
        "ReaDelay, ReaEQ, ReaDelay",
    )
    S("... Undo twice", "cmd+z cmd+z", EFFECTS(5), "ReaEQ, ReaDelay", rules=False)
    n = "r.GetTrackNumSends(T(6),0)"
    S(
        "track 6, a send to the choir from the menu",
        lambda: (s.track(6)(), time.sleep(0.5), menu(48, 660, "down", "enter")()),
        n,
        1,
    )
    S("... Undo", "cmd+z", n, 0)
    S("... Redo", "shift+cmd+z", n, 1)
    v = s.lua("return " + dB(6))
    S(
        "drag its fader in the inspector",
        lambda: k.drag(39, 901, 39, 880),
        f'tv(6,"D_VOL")>1.1',
        "true",
    )
    S("Alt-click: 0 dB", lambda: k.click(39, 880, ("alt",)), dB(6) + ':gsub("-0.0","0.0")', "0.0")
    S(
        "double click the number, type -6",
        lambda: (s.field(38, 818), k.say("-6"), k.press("enter")),
        dB(6),
        "-6.0",
    )
    S("... Undo: 0 dB", "cmd+z", dB(6) + ':gsub("-0.0","0.0")', "0.0")
    S("... Undo: as dragged", "cmd+z", 'tv(6,"D_VOL")>1.1', "true")
    S("... Undo: as before", "cmd+z", dB(6), v)
    S(
        "the fader in the mixer",
        lambda: k.drag(260 + 77 * 7, 687 + STRIP["fader"], 260 + 77 * 7, 687 + STRIP["fader"] + 40),
        dB(8) + '~="-1.9"',
        "true",
    )
    S("... Undo", "cmd+z", dB(8), "-1.9")
    S(
        "click track 7: M, S, Super+Alt+R",
        lambda: (
            s.track(7)(),
            time.sleep(0.3),
            k.press("m"),
            time.sleep(0.2),
            k.press("s"),
            time.sleep(0.2),
            k.press("ctrl+alt+r"),
        ),
        state(7),
        "111",
        rules=False,
    )
    S(
        "the same three by button",
        lambda: [(k.click(*s.head(7, b)), time.sleep(0.2)) for b in ("mute", "solo", "arm")],
        state(7),
        "000",
        rules=False,
    )
    S(
        "... and in the mixer",
        lambda: [
            (k.click(279 + 77 * 6 - 18 + 36 * i, 687 + STRIP["mute"]), time.sleep(0.2))
            for i in (0, 1)
        ],
        state(7),
        "110",
        rules=False,
    )
    S("Alt+S: solo off", "alt+s", state(7), "100")
    S("... and back", "alt+s", state(7), "110")
    S("off again, by key", "s m", state(7), "000", rules=False)
    S(
        "Ctrl+Shift+D: tracks 8 to 10 in a stack",
        lambda: (
            s.track(8)(),
            time.sleep(0.3),
            s.track(10, mods=("shift",))(),
            time.sleep(0.3),
            k.press("shift+cmd+d"),
        ),
        'r.CountTracks(0).." "..tv(8,"I_FOLDERDEPTH").." "..select(2,r.GetTrackName(T(8))).." "..trk()',
        "13 1.0 Stack 1 8",
    )
    S("... its mute silences them", lambda: k.press("m"), state(8), "100")
    S("Ctrl+Super+Left closes it", "ctrl+cmd+left", 'tv(8,"I_FOLDERCOMPACT")', "2.0")
    S("Ctrl+Super+Right opens it", "ctrl+cmd+right", 'tv(8,"I_FOLDERCOMPACT")', "0.0")
    S("Ctrl+Shift+U: no stack", "shift+cmd+u", "r.CountTracks(0)", 12)
    S("Undo gives the stack back", "cmd+z", "r.CountTracks(0)", 13)
    S("... all of it is undone", "cmd+z cmd+z", "r.CountTracks(0)", 12, rules=False)
    S(
        "track 3: latch by key",
        lambda: (s.track(3)(), time.sleep(0.3), k.press("ctrl+cmd+a")),
        'tv(3,"I_AUTOMODE")',
        "4.0",
    )
    S("... read", "ctrl+cmd+a", 'tv(3,"I_AUTOMODE")', "1.0")
    S(
        "... by the menu of the strip",
        menu(57, 745, "down", "enter"),
        'tv(3,"I_AUTOMODE")~=1',
        "true",
    )
    S("X hides the mixer", "x", "ts(40078)", 0)
    S("... and shows it", "x", "ts(40078)", 1)
    s.finish()


def library(s):
    """sounds from the library, the panels by key and by button, values in the inspector"""
    s.begin()
    k = s.k
    S = s.step
    sound = "(function() " + STATE.strip() + " end)()"
    is_open = lambda c: f'math.max(0,ts(ids"{c}"))'
    bar = lambda n: lambda: k.click(BAR[n], 42)
    row = lambda i: lambda: k.click(1750, 209 + 19 * i)
    # the frame of the search field is blue while it takes the letters. Before that they would be
    # keys of the list, T opens the tool menu
    typing = lambda: (
        ImageGrab.grab((1750, 140, 1751, 141), xdisplay=s.r.d).convert("RGB").getpixel((0, 0))[2]
        > 150
    )
    S("click a track", s.track(9), "trk()", 9)
    S("B opens the library", "b", is_open("LIBRARY"), 1)
    S(
        "Ctrl+F, type, Down: the first sound",
        lambda: (
            k.press("cmd+f"),
            wait(typing, 6, 0.05),
            k.say("test reasynth"),
            time.sleep(0.8),
            k.press("down"),
        ),
        sound,
        "ReaSynth,ReaEQ,ReaDelay|Test Bass",
    )
    S("Down: the next one, the effects stay", "down", sound, "ReaSynth,ReaEQ,ReaDelay|Test Lead")
    S("... and the next", "down", sound, "ReaSynth,ReaEQ,ReaDelay|Test Pad")
    S(
        "Enter leaves the search field, Space plays",
        "enter space",
        "r.GetPlayState()",
        1,
        rules=False,
    )
    S("Space stops", "space", "r.GetPlayState()", 0)
    S("Undo: the sound before", "cmd+z", sound, "ReaSynth,ReaEQ,ReaDelay|Test Lead")
    S("Undo", "cmd+z", sound, "ReaSynth,ReaEQ,ReaDelay|Test Bass")
    S("Undo: no instrument", "cmd+z", sound, "ReaEQ,ReaDelay|")
    S("Redo", "shift+cmd+z", sound, "ReaSynth,ReaEQ,ReaDelay|Test Bass")
    S("click the third line", row(2), sound, "ReaSynth,ReaEQ,ReaDelay|Test Pad")
    S("Up", "up", sound, "ReaSynth,ReaEQ,ReaDelay|Test Lead")
    S(
        "another track, click a sound",
        lambda: (s.track(10)(), time.sleep(0.5), row(0)()),
        sound,
        "ReaSynth,ReaEQ,ReaComp|Test Bass",
    )
    S("the first track keeps its own", s.track(9), sound, "ReaSynth,ReaEQ,ReaDelay|Test Lead")
    S("B closes the library", "b", is_open("LIBRARY"), 0)
    S("its button opens it", bar("browser"), is_open("LIBRARY"), 1)
    S("D: the list editors", "d", is_open("LISTS"), 1)
    S("D closes them", "d", is_open("LISTS"), 0)
    S("B from there", "b", is_open("LIBRARY") + "+ts(40326)*2", 0)
    S("I closes the inspector", "i", is_open("INSPECTOR"), 0)
    S("its button opens it", bar("inspector"), is_open("INSPECTOR"), 1)
    S("X closes the mixer", "x", "ts(40078)", 0)
    S("its button opens it", bar("mixer"), "ts(40078)", 1)
    S(
        "click a region, P: the piano roll in place of the mixer",
        lambda: (s.on(3, 7)(), time.sleep(0.3), k.press("p")),
        EDITOR + '.." "..tostring(seen(r.BR_Win32_GetMixerHwnd()))',
        "3 6.0 false",
    )
    S("X brings the mixer", "x", "tostring(seen(r.BR_Win32_GetMixerHwnd()))", "true")
    S(
        "... the button of the editor the piano roll",
        bar("editor"),
        "tostring(seen(r.MIDIEditor_GetActive()))",
        "true",
    )
    S("P closes it", "p", EDITOR, "closed")
    S("the button of the lists", bar("list"), is_open("LISTS"), 1)
    S("... again", bar("list"), is_open("LISTS"), 0)
    if s.lua("return ts(40078)") == "0":
        S("X: the mixer", "x", "ts(40078)", 1)
    S("click the region", s.on(3, 7), "seltxt()", "3:6.0")
    pitch = 'r.GetMediaItemTakeInfo_Value(r.GetActiveTake(I(3,1)),"D_PITCH")'
    typed = lambda x, y, t: lambda: (s.field(x, y), k.say(t), k.press("enter"))
    S("Transpose in the inspector: type 7", typed(165, 280, "7"), pitch, "7.0")
    S("... Undo", "cmd+z", pitch, "0.0")
    S("click it again", s.on(3, 7), "seltxt()", "3:6.0")
    S("... drag it up", lambda: k.drag(165, 280, 165, 250), pitch + ">0", "true")
    S("... Alt-click: 0", lambda: k.click(165, 280, ("alt",)), pitch, "0.0")
    S(
        "Escape while typing keeps the value",
        lambda: (s.field(165, 280), k.say("5"), k.press("escape")),
        pitch,
        "0.0",
    )
    S("... and the keys work again: M", "m", 'tv(3,"B_MUTE")', "1.0")
    S("... Undo", "cmd+z", 'tv(3,"B_MUTE")', "0.0")
    v = "(function() local _,_,_,_,_,_,_,x=r.MIDI_GetNote(r.GetActiveTake(I(3,1)),0) return x end)()"
    S("click the region again", s.on(3, 7), "seltxt()", "3:6.0")
    S("Velocity Offset: type 20", typed(180, 220, "20"), v, 70)
    S("... back to 0", typed(180, 220, "0"), v, 50)
    s.finish()


def newtracks(s):
    """the New Tracks window by keys, together with the other commands for tracks"""
    s.begin(scene=False)
    k = s.k
    S = s.step
    arms = '(function() local o={} for i=1,r.CountTracks(0) do o[i]=string.format("%d",tv(i,"I_RECARM")) end return table.concat(o) end)()'
    there = lambda: "New Tracks" in k.others()

    def window(*keys):
        return lambda: (
            k.press("alt+cmd+n"),
            wait(there, 5),
            time.sleep(0.3),
            [(k.press(c), time.sleep(0.1)) for c in keys],
            wait(lambda: not there(), 10),
            time.sleep(1.1),
        )

    def named(text):
        return lambda: (k.press("shift+enter"), time.sleep(0.4), k.say(text), k.press("enter"))

    S(
        "Ctrl+Alt+N, Escape: nothing",
        window("escape"),
        'r.CountTracks(0).." "..tostring(r.Undo_CanUndo2(0))',
        "0 nil",
    )
    S(
        "three audio tracks",
        window("right", "right", "3", "enter"),
        NAMES,
        "Audio 1/Audio 2/Audio 3 1",
    )
    S("Ctrl+Z takes all three", "cmd+z", "r.CountTracks(0)", 0)
    S("Ctrl+Shift+Z", "shift+cmd+z", "r.CountTracks(0)", 3)
    S("click the second", s.track(2), "trk()", 2)
    S("Shift+Enter names it", named("guitar"), NAMES, "Audio 1/guitar/Audio 3 2")
    S("Super+R arms it", "ctrl+r", arms, "010")
    S(
        "two instrument tracks below it",
        window("left", "left", "2", "enter"),
        NAMES,
        "Audio 1/guitar/Inst 1/Inst 2/Audio 3 3",
    )
    S("... the library for the sound", lambda: 0, 'ts(ids"LIBRARY")', 1)
    S("... B closes it", "b", 'math.max(0,ts(ids"LIBRARY"))', 0)
    S("... the first one is armed, the guitar still too", lambda: 0, arms, "01100")
    S("its name", named("bass"), NAMES, "Audio 1/guitar/bass/Inst 2/Audio 3 3")
    S(
        "the kind is remembered, the number is 1 again",
        window("enter"),
        NAMES,
        "Audio 1/guitar/bass/Inst 3/Inst 2/Audio 3 4",
    )
    S("B", "b", 'math.max(0,ts(ids"LIBRARY"))', 0)
    S(
        "Ctrl+Alt+A knows the names",
        lambda: (s.track(6)(), time.sleep(0.3), k.press("alt+cmd+a")),
        NAMES,
        "Audio 1/guitar/bass/Inst 3/Inst 2/Audio 3/Audio 4 7",
    )
    S("Ctrl+Z three times", "cmd+z cmd+z cmd+z", "r.CountTracks(0)", 5, rules=False)
    S(
        "Ctrl+Shift+Z three times",
        "shift+cmd+z shift+cmd+z shift+cmd+z",
        "r.CountTracks(0)",
        7,
        rules=False,
    )
    S("click the last", s.track(7), "trk()", 7)
    S(
        "two armed audio tracks: Tab to Record Enable",
        window("right", "right", *["tab"] * 9, "space", "2", "enter"),
        NAMES + '.." "..' + arms,
        "Audio 1/guitar/bass/Inst 3/Inst 2/Audio 3/Audio 4/Audio 5/Audio 6 8 010000011",
    )
    S("Super+R: the first one no longer", "ctrl+r", arms, "010000001")
    S("Ctrl+Backspace deletes it", "cmd+backspace", "r.CountTracks(0)", 8)
    S("... Undo", "cmd+z", "r.CountTracks(0)", 9)
    S("click it, M", lambda: (s.track(8)(), time.sleep(0.3), k.press("m")), 'tv(8,"B_MUTE")', "1.0")
    s.finish()


@contextlib.contextmanager
def lab(n, sounds=False):
    """REAPER with everything installed, on display n. On a very busy machine it may start too slowly, then once more"""
    path = os.environ["PATH"]
    # nothing in a session may start the user's web browser
    with tempfile.TemporaryDirectory(prefix="reaperlab-bin-", ignore_cleanup_errors=True) as stub:
        for f in ("xdg-open", "sensible-browser", "x-www-browser"):
            with open(f"{stub}/{f}", "w") as h:
                h.write("#!/bin/sh\nexit 0\n")
            os.chmod(f"{stub}/{f}", 0o755)
        os.environ["PATH"] = stub + ":" + path
        for again in (1, 1, 0):
            # sounds that need no foreign plug-in
            l = installed(
                n + int(os.environ.get("SESSION_OFFSET", "0")), variant=LOOK_TO_TEST, ini=INI
            )
            sounds and presets(l)
            try:
                r = l.__enter__()
                break
            except TimeoutError:
                if not again:
                    raise
                time.sleep(3)
        # an open menu is no reason to wait a minute, the steps ask again themselves
        r.patience = 0
        try:
            r.close_about()
            yield r
        finally:
            l.__exit__()
            os.environ["PATH"] = path


SESSIONS = {
    "library": library,
    "mix": mix,
    "piano": piano,
    "song": song,
    "takes": takes,
    "regions": regions,
    "newtracks": newtracks,
}


def written(rep, name):
    with lab(list(SESSIONS).index(name), name == "library") as r:
        SESSIONS[name](Session(r, rep, name))


def is_known(st, rule, text):
    q = told(st) if st != ["end"] else "end"
    for k, step, pat, n in KNOWN:
        if k == rule and re.search(step, q) and re.search(pat, text):
            SEEN.add(n)
            return n


SEEN = set()


def regressions(rep):
    """the short sessions of REGRESSION, and none of their findings may have gone without a word"""
    with lab(6) as r:
        w = Walk(r)
        w.begin()
        for name, number, l in REGRESSION:
            SEEN.clear()
            fault = w.run(
                l,
                1000,
                (
                    lambda i, st, now, bad: print(
                        f"  {i:3} {told(st)} | {now['undo']} | {bad}", flush=True
                    )
                )
                if "-v" in sys.argv
                else None,
                is_known,
            )
            rep.check(
                name, not fault, fault and f'step {fault[0] + 1}, rule "{fault[1]}": {fault[2]}'
            )
            rep.check(
                f"{name}: every step found its place",
                w.done == len(l) or fault,
                f"{w.done} of {len(l)}",
            )
            if number and not fault:
                rep.check(
                    f"{name}: finding {number} is still there",
                    number in SEEN,
                    "it no longer happens: take the number out of REGRESSION and the line out of KNOWN",
                )


def randoms(rep, seeds, steps, verbose=False, shrink=True, every=20, through=False):
    with lab(7) as r:
        w = Walk(r)
        w.begin()
        for seed in seeds:
            l = seed[1] if isinstance(seed, tuple) else draw(seed, steps)
            name = f"seed {seed[0] if isinstance(seed, tuple) else seed}, {len(l)} steps"
            t = time.time()
            say = (
                (
                    lambda i, st, now, bad: print(
                        f"  {time.time() - t:5.1f} {i:3} {told(st)} | {now['undo']} | {bad}",
                        flush=True,
                    )
                )
                if verbose
                else None
            )
            try:
                fault = w.run(
                    l,
                    every,
                    say,
                    (
                        lambda *a: (
                            is_known(*a)
                            or print(
                                "  >>", told(a[0]) if a[0] != ["end"] else "end", a[1:], flush=True
                            )
                            or 1
                        )
                    )
                    if through
                    else is_known,
                )
            except (RuntimeError, TimeoutError) as e:
                fault = (w.done, "answer", str(e)[:300])
            print(
                f"  {name}: {w.done} steps taken in {time.time() - t:.0f} s"
                + ("" if fault else f", {w.steps} undo steps back and forth"),
                flush=True,
            )
            if not rep.check(
                name, not fault, fault and f'step {fault[0] + 1}, rule "{fault[1]}": {fault[2]}'
            ):
                if shrink and fault[1] != "answer":
                    l, fault = shorten(w, l, fault, is_known)
                    print(f'  shortened to {len(l)} steps, rule "{fault[1]}": {fault[2]}')
                    [print("   ", i + 1, told(x)) for i, x in enumerate(l)]
                    print("  replay '" + json.dumps(l) + "'", flush=True)


def main():
    a = argparse.ArgumentParser(
        description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter
    )
    a.add_argument("part", nargs="?", default="all")
    a.add_argument("steps_", nargs="?")
    a.add_argument("--seed", type=int)
    a.add_argument("--steps", type=int, default=200)
    a.add_argument("--look", choices=("dark13", "classic"), default="dark13")
    a.add_argument("--count", type=int, default=1)
    a.add_argument("--every", type=int, default=20)
    a.add_argument("--whole", action="store_true", help="do not shorten")
    a.add_argument(
        "--all", action="store_true", help="go on after a mistake, to see all of a session"
    )
    a.add_argument("-v", action="store_true")
    a = a.parse_args()
    rep = Report("sessions " + a.part)
    seed = a.seed if a.seed is not None else int(time.time()) % 100000
    if a.part == "random":
        randoms(rep, range(seed, seed + a.count), a.steps, a.v, not a.whole, a.every, a.all)
    elif a.part == "regression":
        regressions(rep)
    elif a.part == "all":
        for n in SESSIONS:
            written(rep, n)
        regressions(rep)
    elif a.part in SESSIONS:
        written(rep, a.part)
    elif a.part == "replay":
        l = a.steps_
        l = json.loads(open(l).read() if os.path.exists(l) else l)
        randoms(rep, [("replay", l)], 0, True, False, a.every, a.all)
    return rep.end()


if __name__ == "__main__":
    sys.exit(main())
