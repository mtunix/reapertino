#!/usr/bin/env python3
"""The sweep: every command of keymap/scripts.tsv in every state of project.py, with rules that must always hold.

  test_sweep.py [part ...] [n/m] [-c command,...] [-s state,...] [-v] [--log file]
  parts: transport tracks regions views settings notes (without a part: all of them, one after the other); 1/3: the first third of the commands

After each command these rules must hold (the names stand in the messages and in the lists below):
  error      no error, no window that does not belong to the command, it ends
  step       at most one undo step, and its name starts with "ReaPertino: "
  undo       one Undo gives back the project and the level of every track, Redo gives the changed project again
  redo       a command that changed nothing in the project leaves Undo and Redo alone
  rest       it leaves no change behind that the next command would take into its own step
  locked     locked regions are as before
  hidden     hidden tracks, tracks in a closed stack and their regions are as before
  others     regions and tracks that the command does not work on are as before
  level      every track is as loud as before at the playhead
  playhead playing regions tracks marquee range cycle notes      the place, the selections and the locators are as before
  options    REAPER's options, render settings and grid are as before
  keys       the keyboard is where it was
  time       it takes at most SLOWER times as long as one look at the whole project

Every rule holds for every command in every state. RIGHT lists the exceptions, each with its reason. KNOWN lists mistakes in the product that
are not fixed yet, with their number in the list of findings: they do not fail the test, but an entry that is not needed any more does.
Commands with a window run too: Escape closes it (ANSWER: they run once more with an answer). Commands that need something first, like a
paste, are prepared (PREP). What a command creates is not judged here: test_results_*.py do that."""

import argparse, collections, json, re, tempfile
from project import *
from project import KIT, SNAP

# which test part looks after the functions of each file scripts/reapertino_core_<name>.lua
PART_OF_FILE = {
    "transport": "transport",
    "skip": "transport",
    "markers": "transport",
    "tracks": "tracks",
    "automation": "tracks",
    "freeze": "tracks",
    "mixer": "tracks",
    "alternatives": "tracks",
    "marquee": "regions",
    "region_select": "regions",
    "region_edit": "regions",
    "region_loop": "regions",
    "region_place": "regions",
    "region_rotate": "regions",
    "section": "regions",
    "views": "views",
    "windows": "views",
    "notes": "notes",
    "setup": "settings",
}


def commands():
    """[(name, call, title, part)]: the part follows from the file that holds the function"""
    where = {}
    for file, part in PART_OF_FILE.items():
        text = open(f"{ROOT}/scripts/reapertino_core_{file}.lua").read()
        for function in re.findall(r"^function L\.(\w+)", text, re.M):
            where[function] = part
    o = []
    for l in open(ROOT + "/keymap/scripts.tsv"):
        if l.startswith("#") or l.startswith("name\t") or not l.strip():
            continue
        n, c, t = l.rstrip("\n").split("\t")[:3]
        o.append((n, c, t, where[re.match(r"\w+", c)[0]]))
    return o


COMMANDS = commands()
IN_EDITOR = [
    n.lower()
    for n in re.findall(r"^SCR 4 32060 RSREAPERTINO_(\S+)_MIDI ", B.keymap_text("dark13"), re.M)
]
# states with the piano roll open: base state of project.py, and the Lua that goes on from there
NOTES = {
    "notes-none": ("one", "ed() msel()"),
    "notes-some": ("one", "ed() msel(2,3,5)"),
    "notes-all": ("one", "ed() msel(0,1,2,3,4,5,6,7,8,9,10,11)"),
    "notes-cut": (
        "one",
        "r.SetEditCurPos2(0,15.2,false,false) r.Main_OnCommand(41305,0) r.SetEditCurPos2(0,16,false,false) ed() msel(3,4,6)",
    ),
    "notes-looped": ("looped", "sel(I(3,2)) r.SetEditCurPos2(0,21,false,false) ed() msel(1,2,4)"),
    "notes-playing": ("one", "ed() msel(2,3,5) r.OnPlayButton()"),
}
LIB = r"""
local r=reaper
local function seen(t) if not r.IsTrackVisible(t,false) then return 0 end local p=r.GetParentTrack(t) while p do if r.GetMediaTrackInfo_Value(p,"I_FOLDERCOMPACT")==2 then return 0 end p=r.GetParentTrack(p) end return 1 end
IDS={} do local i=0 while true do local id=r.kbd_enumerateActions(0,i) if id==0 then break end i=i+1 if r.GetToggleCommandStateEx(0,id)>=0 then IDS[#IDS+1]=id end end end
function names() local o={} for i,id in ipairs(IDS) do o[i]=id.." "..(r.kbd_getTextFromCmd(id,0) or "") end return table.concat(o,"\n") end
local function iguid(x) return select(2,r.GetSetMediaItemInfo_String(x,"GUID","",false)) end
function more()
  local o={}
  for i=0,r.CountTracks(0)-1 do local t=r.GetTrack(0,i); o[#o+1]=string.format("T %s %d %d %s",r.GetTrackGUID(t),r.IsTrackSelected(t) and 1 or 0,seen(t),select(2,r.GetSetMediaTrackInfo_String(t,"P_RAZOREDITS","",false))) end
  for i=0,r.CountMediaItems(0)-1 do local x=r.GetMediaItem(0,i); local t=r.GetMediaItem_Track(x)
    o[#o+1]=string.format("I %s %s %d %d %d %.9f %.9f %d",iguid(x),r.GetTrackGUID(t),r.IsMediaItemSelected(x) and 1 or 0,r.GetMediaItemInfo_Value(x,"C_LOCK"),seen(t),P(x),L(x),r.GetMediaItemInfo_Value(x,"I_GROUPID")) end
  return table.concat(o,"\n")
end
function togs() local o={} for i,id in ipairs(IDS) do o[i]=r.GetToggleCommandStateEx(0,id) end return table.concat(o," ") end
function exts() local o,i={},0 while true do local ok,k,v=r.EnumProjExtState(0,"ReaPertino",i) if not ok then break end o[#o+1]=k.."="..v i=i+1 end
  o[#o+1]="render "..r.GetSetProjectInfo(0,"RENDER_SETTINGS",0,false).." "..select(2,r.GetSetProjectInfo_String(0,"RENDER_PATTERN","",false)) o[#o+1]="grid "..table.concat({r.GetSetProjectGrid(0,false)}," ") return table.concat(o,"\n") end
function keys_at() local h=r.BR_Win32_GetFocus() local w=h while w do if w==r.GetMainHwnd() then return "main window"..(r.GetCursorContext2(true)==2 and ", automation line" or "") end h=w w=r.BR_Win32_GetParent(w) end return h and 'window "'..select(2,r.BR_Win32_GetWindowText(h))..'"' or "nowhere" end
function now() local t=r.time_precise() local ed=r.MIDIEditor_GetActive() local o=table.concat({snap(),more(),togs(),exts(),ed and "open" or "closed",keys_at()},"\1") local p=r.GetPlayPosition() local e=r.time_precise() return o.."\1"..p.." "..e.." "..(e-t)*1000 end
-- puts back what Undo does not bring back: selection, marquee, time selection, playhead, view
function keep() KEEP={l={r.GetSet_LoopTimeRange2(0,false,true,0,0,false)},r=r.GetSetRepeatEx(0,-1),t={},i={},z={},c=r.GetCursorPosition(),h=r.GetHZoomLevel()} for i=0,r.CountTracks(0)-1 do local t=r.GetTrack(0,i) local g=r.GetTrackGUID(t) KEEP.t[g]=r.IsTrackSelected(t) KEEP.z[g]=select(2,r.GetSetMediaTrackInfo_String(t,"P_RAZOREDITS_EXT","",false)) end
  for i=0,r.CountMediaItems(0)-1 do local x=r.GetMediaItem(0,i) KEEP.i[iguid(x)]=r.IsMediaItemSelected(x) end KEEP.a,KEEP.b=r.GetSet_LoopTimeRange2(0,false,false,0,0,false) KEEP.v,KEEP.w=r.GetSet_ArrangeView2(0,false,0,0,0,0) end
function back() clean() if r.GetPlayState()>0 then r.OnStopButton() end
  for i=0,r.CountTracks(0)-1 do local t=r.GetTrack(0,i) r.GetSetMediaTrackInfo_String(t,"P_RAZOREDITS_EXT","",true) end
  for i=0,r.CountMediaItems(0)-1 do local x=r.GetMediaItem(0,i) local s=KEEP.i[iguid(x)] or false if r.IsMediaItemSelected(x)~=s then r.SetMediaItemSelected(x,s) end end
  for i=0,r.CountTracks(0)-1 do local t=r.GetTrack(0,i) local g=r.GetTrackGUID(t) if r.IsTrackSelected(t)~=(KEEP.t[g] or false) then r.SetTrackSelected(t,KEEP.t[g] or false) end if (KEEP.z[g] or "")~="" then r.GetSetMediaTrackInfo_String(t,"P_RAZOREDITS_EXT",KEEP.z[g],true) end end
  r.GetSet_LoopTimeRange2(0,true,true,KEEP.l[1],KEEP.l[2],false) r.GetSetRepeatEx(0,KEEP.r) r.SetProjExtState(0,"ReaPertino","skip_cycle","") r.GetSet_LoopTimeRange2(0,true,false,KEEP.a,KEEP.b,false) r.SetEditCurPos2(0,KEEP.c,false,false) r.GetSet_ArrangeView2(0,true,0,0,KEEP.v,KEEP.w) r.SetCursorContext(1,nil) r.UpdateArrange() probe() end
-- a change that no step holds: the next command would take it into its own step. Then an empty step is not empty
function rest() local a=r.Undo_CanUndo2(0) r.Undo_BeginBlock2(0) r.Undo_EndBlock2(0,"rest",-1) return r.Undo_CanUndo2(0)=="rest" and a~="rest" end
function clean() for _,k in ipairs{"zoom","zoomed","nudge","solo","midizoom","midi_draw","waveform_zoom","lcd_divisions"} do r.DeleteExtState("ReaPertino",k,true) end for _,k in ipairs{"DeleteTracks","Armed","Mouse","LibrarySearch","LibrarySounds"} do r.DeleteExtState("ReaPertinoLive",k,false) end end
-- a step that was undone: a command that must not touch the steps has to leave this Redo. "before" first takes in what the preparation changed without a step (a marquee set by a script)
function probe() r.Undo_OnStateChangeEx("before",-1,-1) r.Undo_BeginBlock2(0) r.AddProjectMarker2(0,false,99,0,"probe",77,0) r.Undo_EndBlock2(0,"probe",8) r.Undo_DoUndo2(0) end
"""
KEYS_OF = PARTS + ("more", "toggles", "ext", "editor", "focus", "at")
# the play position goes on by itself
SAME = [q for q in KEYS_OF if q not in ("at", "focus")] + ["cycle"]
# windows that belong to a command. Escape closes them, so the command is cancelled
MENU = ("icons_choose", "lcd_key", "tool_menu", "alternatives_menu", "alternatives_click")
WINDOWS = {
    "color": "olor",
    "marker_goto": "Go to marker",
    "rename_regions": "Rename",
    "marker_rename": "Edit Marker",
    "marker_rename_here": "Edit Marker",
    "alternative_rename": "Rename track alternative",
    "marker_list": "Region/Marker Manager",
    "project_bay": "Project Bay",
    "tuner": "Tuner",
    # one window with several titles while it works, the last three with REAPER 7.42 and older
    "freeze_on": "Rendering to file|Building Peaks|Rendering region|Rendering group|Finished in",
    "freeze_off": "Building Peaks",
    "new_tracks": "New Tracks",
    "bounce_regions": "Bounce Regions in Place|Rendering to file|Building Peaks",
    "transform": "MIDI Transform",
    "sampler_track": "Convert to New Sampler Track",
    "drum_replace": "Replace or Double Drum Track",
    "midi_transform": "MIDI Transform",
    "join": "Consolidating",
    "flatten_merge": "Consolidating",
    "export_tracks": "Render to File",
    "export_all_tracks": "Render to File",
    "piano_roll": "MIDI take|Edit MIDI",
    "piano_roll_open": "MIDI take|Edit MIDI",
    "score": "MIDI take|Edit MIDI",
    "score_open": "MIDI take|Edit MIDI",
    "event_list_open": "MIDI take|Edit MIDI",
    **{f"screenset_{i}": "Save Windows Screenset" for i in range(1, 10)},
}


def window_ok(c, t):
    return (
        t == "menu"
        and ("_menu_" in "_" + c or c in MENU)
        or c in WINDOWS
        and re.search(WINDOWS[c], t)
    )


# after a command: options and windows go back to what they were, so that the next one starts from the same state
# panels, they need a moment
LATE = (
    "inspector",
    "library",
    "library_search",
    "loops",
    "new_inst",
    "new_tracks",
    "bounce_regions",
    "transform",
    "midi_transform",
    "sampler_track",
    "drum_replace",
    "lists",
    "lists_tempo",
    "lists_marker",
    "steps",
    "flex",
    "flex_power",
    "live_loops",
)
# three times the limit: a panel reads its files first, REAPER writes an audio file
LONG = LATE + ("freeze_on", "freeze_off")
# four times: REAPER's own "Glue items" takes 146 to 158 ms of their 155, measured inside Join
GLUES = ("join", "flatten_merge")
CLEAN = {
    "autopunch": "r.Main_OnCommand(40252,0)",
    "replace": "r.Main_OnCommand(40252,0) if ts(41186)==1 then r.Main_OnCommand(41330,0) end",
    "marker_list": "if ts(40326)==1 then r.Main_OnCommand(40326,0) end",
    "project_bay": "if ts(41157)==1 then r.Main_OnCommand(41157,0) end",
    "inspector": 'run"INSPECTOR"',
    "library": 'run"LIBRARY"',
    "library_search": 'run"LIBRARY"',
    "loops": 'run"LIBRARY"',
    **dict.fromkeys(
        ("new_inst", "new_tracks"),
        'if r.GetToggleCommandState(r.NamedCommandLookup("_RSREAPERTINO_LIBRARY"))==1 then run"LIBRARY" end',
    ),
    "tool_next": 'run"TOOL_POINTER"',
    "tool_prev": 'run"TOOL_POINTER"',
    "setup_undo": 'run"SETUP"',
    "mouse_undo": 'run"MOUSE"',
    "waveform_zoom": 'r.SNM_SetDoubleConfigVar("projpeaksgain",1)',
    "timebase_beats": 'r.SNM_SetIntConfigVar("itemtimelock",ITL)',
    "timebase_time": 'r.SNM_SetIntConfigVar("itemtimelock",ITL)',
}
# a window of its own, which the commands of the piano roll open as well
FLOATING = ("transform", "midi_transform")
CLEAN.update(
    dict.fromkeys(
        FLOATING,
        'if r.GetToggleCommandState(r.NamedCommandLookup("_RSREAPERTINO_TRANSFORM"))==1 then run"TRANSFORM" end',
    )
)
CLEAN["live_loops"] = 'run"LIVE_LOOPS"'
CLEAN["smart"] = 'run"SMART"'
CLEAN.update(dict.fromkeys(("steps",), 'run"STEPS"'))
CLEAN.update(dict.fromkeys(("lists", "lists_tempo", "lists_marker"), 'run"LISTS"'))
CLEAN.update(
    dict.fromkeys(
        ("flex", "flex_power"),
        'if r.GetToggleCommandState(r.NamedCommandLookup("_RSREAPERTINO_FLEX"))==1 then run"FLEX" end',
    )
)
# commands that do nothing without a preparation: they run twice, as they are and after this Lua
PREP = {
    "paste_replace": "local o={} for i=0,r.CountSelectedMediaItems(0)-1 do o[#o+1]=r.GetSelectedMediaItem(0,i) end sel(I(3,1)) r.SetCursorContext(1,nil) r.Main_OnCommand(40057,0) sel(table.unpack(o))",
    "solo_recall": 'r.SetMediaTrackInfo_Value(T(2),"I_SOLO",2) r.SetMediaTrackInfo_Value(T(5),"I_SOLO",1)',
    "loops_to_regions": 'run"LOOP_REGION"',
    "loop_region": 'run"LOOP_REGION"',
    "select_muted": 'r.SetMediaItemInfo_Value(I(5,2),"B_MUTE",1) r.SetMediaItemInfo_Value(I(9,2),"B_MUTE",1)',
    "hide_view": 'local a=trk() tsel(8) run"HIDE_TRACKS"',
    "unhide_all": 'tsel(8) run"HIDE_TRACKS"',
    **{
        f"hide_group_{n}": f'r.GetSetTrackGroupMembership(T(8),"VOLUME_LEAD",{1 << n - 1},{1 << n - 1})'
        for n in range(1, 10)
    },
    "insert_section": 'run"COPY_SECTION"',
    **{f"zoom_recall_{i}": f'run"ZOOM_SAVE_{i}" r.adjustZoom(90,1,true,-1)' for i in (1, 2, 3)},
    **{
        n: "tsel(4)"
        for n in (
            "flatten_stack",
            "stack_open",
            "stack_close",
            "duplicate_track",
            "delete_tracks",
            "create_stack",
            "track_zoom_toggle",
        )
    },
    "track_zoom_reset": 'run"TRACK_ZOOM_TOGGLE"',
    "track_zoom_reset_all": 'run"TRACK_ZOOM_TOGGLE"',
    "delete": "sel() tsel(4)",
    "cut": "sel() tsel(4)",
    "tuner": "tsel(12)",
    "unlock": 'run"LOCK"',
    "freeze_off": 'run"FREEZE_ON"',
    **{
        "alternative_" + n: 'run"ALTERNATIVE_DUPLICATE"'
        for n in ("rename_by_region", "next", "prev", "show", "delete", "delete_inactive")
    },
    "alternative_rename": 'run"ALTERNATIVE_NEW"',
    "lock": 'run"UNLOCK"',
}
# these run once more, with this text typed into their window and Return instead of Escape
ANSWER = {
    "marker_goto": "1",
    "rename_regions": "a7",
    "marker_rename": "b",
    "marker_rename_here": "b",
    "new_tracks": "3",
    "bounce_regions": "b",
}
MPREP = {
    "midi_paste": "r.MIDIEditor_OnCommand(r.MIDIEditor_GetActive(),40010)",
    "paste_replace": "r.MIDIEditor_OnCommand(r.MIDIEditor_GetActive(),40010)",
}


class Windows(Keys):
    def __init__(s, display):
        # a window may be gone while we ask for its name
        super().__init__(display)
        X = s.X
        s.h = C.CFUNCTYPE(C.c_int, C.c_void_p, C.c_void_p)(lambda a, b: 0)
        X.XSetErrorHandler(s.h)
        X.XDefaultRootWindow.argtypes = [C.c_void_p]
        X.XDefaultRootWindow.restype = C.c_ulong
        X.XFree.argtypes = [C.c_void_p]
        X.XQueryTree.argtypes = [
            C.c_void_p,
            C.c_ulong,
            C.POINTER(C.c_ulong),
            C.POINTER(C.c_ulong),
            C.POINTER(C.POINTER(C.c_ulong)),
            C.POINTER(C.c_uint),
        ]
        X.XFetchName.argtypes = [C.c_void_p, C.c_ulong, C.POINTER(C.c_char_p)]
        X.XRaiseWindow.argtypes = [C.c_void_p, C.c_ulong]
        X.XSetInputFocus.argtypes = [C.c_void_p, C.c_ulong, C.c_int, C.c_ulong]
        X.XGetInputFocus.argtypes = [C.c_void_p, C.POINTER(C.c_ulong), C.POINTER(C.c_int)]

    def list(s):
        """{id: title} of the windows on the screen, without the main window"""
        a, b, ch, n = C.c_ulong(), C.c_ulong(), C.POINTER(C.c_ulong)(), C.c_uint()
        s.X.XQueryTree(s.d, s.X.XDefaultRootWindow(s.d), a, b, ch, n)
        o = {}
        for i in range(n.value):
            t = C.c_char_p()
            s.X.XFetchName(s.d, ch[i], t)
            t = (t.value or b"").decode(errors="replace")
            if " - REAPER v" in t and not t.startswith("About"):
                s.main = ch[i]
            elif t and t != "reaper":
                o[ch[i]] = t
        s.X.XFree(ch)
        return o

    def send(s, w, *keys):
        s.X.XRaiseWindow(s.d, w)
        s.X.XSetInputFocus(s.d, w, 2, 0)
        s.X.XSync(s.d, 0)
        time.sleep(0.08)
        at = C.c_ulong()
        s.X.XGetInputFocus(s.d, at, C.byref(C.c_int()))
        # the window has gone in between: the main window must not get its Escape
        if w != s.main and at.value == s.main:
            return
        for k in keys or ("Escape",):
            s.raw(k, 1)
            s.raw(k, 0)


class Broken(Exception):
    """this REAPER is of no use any more: an error window (the bridge does not answer after it), no answer, a crash. The sweep goes on in a new one"""


class Sweep:
    def __init__(s, p, rep, o):
        s.p, s.r, s.rep, s.o = p, p.r, rep, o
        s.k = Windows(p.r.d)
        s.r.lua = s.lua
        s.A = None
        s.key = None
        s.windows = s.k.list()
        s.logged = s.open = None
        s.loads = s.cases = 0
        # the preferences and the mouse as after an installation
        s.lua(
            KIT + SNAP + LIB + ' ITL=r.SNM_GetIntConfigVar("itemtimelock",0) run"SETUP" run"MOUSE"'
        )
        s.names = s.L("return names()").split("\n")
        s.log = open(o.log, "a") if o.log else None

    # the bridge of the lab, with short waits: a sweep asks many thousand times
    def send(s, code):
        f = s.r.dir + "/res.txt"
        if os.path.exists(f):
            os.remove(f)
        open(s.r.dir + "/cmd.tmp", "w").write(code)
        os.rename(s.r.dir + "/cmd.tmp", s.r.dir + "/cmd.lua")

    def answer(s, timeout):
        f = s.r.dir + "/res.txt"
        end = time.time() + timeout
        while True:
            if os.path.exists(f):
                a, b = open(f, errors="replace").read().split("\n", 1)
                if a != "OK":
                    raise RuntimeError(b)
                return b
            if time.time() > end:
                return None
            if s.r.p.poll() is not None:
                raise Broken("REAPER ended")
            time.sleep(0.003)

    def lua(s, code, timeout=20):
        s.send(code)
        end = time.time() + timeout
        while True:
            a = s.answer(0.3 if s.open else timeout)
            if a is not None or time.time() > end:
                break
            # a window that comes late, an error for example, holds REAPER up
            if s.open:
                s.open[0].extend(s.shut(*s.open[1:]))
        if a is None:
            raise Broken("no answer from REAPER, windows: " + str(s.k.list()))
        return a

    def L(s, c, timeout=20):
        return s.lua("local r=reaper " + c, timeout)

    @staticmethod
    def same_text(l):
        """leaves out what REAPER writes in two ways although nothing is different: an empty plug-in chain, empty recording lanes, the view settings of the piano roll, the last digits of a time"""
        o = []
        for x in l:
            if x == ">" and o and o[-1] == "<FXCHAIN":
                o.pop()
            elif x != "LANEREC -1 -1 -1 0" and not x.startswith(("KEYSNAP ", "TRACKSEL ")):
                o.append(re.sub(r"\d+\.\d{10,}", lambda m: f"{float(m[0]):.10f}", x))
        return o

    def parts(s, t):
        """a snapshot. The cycle is a part of its own: like a selection it is no undo step (undomask 0, see SETTINGS in reapertino_core_setup.lua)"""
        o = dict(zip(KEYS_OF, t.split("\1")))
        l = o["project"].split("\n")
        o["cycle"] = l.pop()
        o["project"] = "\n".join(s.same_text(l))
        return o

    def ready(s, state, prep):
        """the project in this state; opens it only when the last command left something behind"""
        plays = state in (PLAYING, "notes-playing")
        if not (s.A and s.key == (state, prep)):
            st, more = NOTES.get(state, (state, ""))
            s.p.load(st)
            s.loads += 1
            s.L("clean() " + more)
            if prep:
                s.L(
                    prep
                    + ' r.Undo_BeginBlock2(0) r.SetProjectMarker(1,false,8,0,"Verse 1") r.Undo_EndBlock2(0,"prepared",8)'
                )
            s.L("probe() if r.GetPlayState()>0 then r.OnStopButton() end")
        elif not plays:
            return s.A
        if plays:
            s.L("r.SetEditCurPos2(0,16,false,false) r.OnPlayButton()")
            wait(lambda: float(s.L("return r.GetPlayPosition()")) > 16.02, 5, 0.01)
        s.key = (state, prep)
        s.A = s.parts(s.L("keep() return now()"))
        return s.A

    def shut(s, seen, c, state):
        """closes the windows that are new; returns the titles of those that do not belong to the command. "Consolidating...", "Rendering to file..." and those like them only show the progress: Escape would stop the command half way"""
        bad = []
        for w, t in s.k.list().items():
            if w in s.windows:
                continue
            if t not in seen:
                seen.append(t)
                if not window_ok(c, t) and not (state in NOTES and t.startswith("MIDI take")):
                    pic = f"{s.o.pics}/{c}-{state}.png"
                    s.r.shot(pic)
                    if t == "ReaScript Error":
                        raise Broken(f"an error in the script, see {pic}")
                    bad.append(f'window "{t}", see {pic}')
            if not t.startswith(
                (
                    "MIDI take",
                    "Edit MIDI",
                    "Consolidating",
                    "Rendering to file",
                    "Rendering region",
                    "Rendering group",
                    "Finished in",
                    "Building Peaks",
                )
            ):
                s.k.send(
                    s.k.main if t == "menu" else w,
                    *(*ANSWER[c], "Return") if s.typing and window_ok(c, t) else ("Escape",),
                )
        return bad

    def run(s, c, state, prep):
        """one command in one state. Returns what the rules need"""
        s.typing = prep == "answer"
        A = s.ready(state, "" if s.typing else prep)
        s.cases += 1
        ed = state in NOTES
        seen, bad = [], []
        s.open = (bad, seen, c, state)
        s.send(
            f'local r=reaper local t=r.time_precise() {"m" if ed else ""}run"{c.upper()}" return (r.time_precise()-t)*1000'
        )
        end = time.time() + 15
        x = dict(state=state, A=A)
        while True:
            try:
                ms = s.answer(0.2)
            except RuntimeError as e:
                bad.append(str(e))
                ms = "0"
            if ms is not None or time.time() > end:
                break
            bad += s.shut(seen, c, state)
        if ms is None:
            bad.append("does not end")
            ms = "99999"
        x["ms"] = float(ms)
        x["asked"] = bool(seen)
        if c in LATE and (not ed or c in FLOATING):
            wait(
                lambda: (
                    s.L(
                        f'return r.GetToggleCommandState(r.NamedCommandLookup("_RSREAPERTINO_{"INSPECTOR" if c == "inspector" else "LISTS" if c[:5] == "lists" else "STEPS" if c == "steps" else "LIVE_LOOPS" if c == "live_loops" else "NEW_TRACKS" if c == "new_tracks" else "BOUNCE_REGIONS" if c == "bounce_regions" else "TRANSFORM" if c.endswith("transform") else "LIBRARY"}"))'
                    )
                    == "1"
                ),
                4,
            )
        x["B"] = B_ = s.parts(s.L("return now()"))
        bad += s.shut(seen, c, state)
        # a new window takes the keyboard for a moment
        if B_["focus"] != A["focus"]:
            wait(lambda: s.L("return keys_at()") == A["focus"], 0.6)
            B_["focus"] = s.L("return keys_at()")
        # what counts is the state after the window was closed
        if c.startswith("export_") and not ed:
            wait(lambda: all(w in s.windows for w in s.k.list()), 3, 0.02)
            wait(lambda: s.parts(s.L("return now()"))["ext"] == A["ext"], 1.5)
            x["B"] = B_ = s.parts(s.L("return now()"))
        step = B_["undo"].split("|")[0] != A["undo"].split("|")[0]
        if step or seen or c in CLEAN or any(B_[q] != A[q] for q in SAME):
            late = c in LATE and (not ed or c in FLOATING)
            # REAPER makes a step when we close the window of a plug-in
            if step and c == "tuner":
                wait(lambda: "Tuner" not in str(s.k.list()), 2, 0.02)
                wait(lambda: s.L('return r.Undo_CanUndo2(0) or ""').startswith("Close FX"), 1, 0.02)
            z = s.L(
                (
                    'while (r.Undo_CanUndo2(0) or ""):find("^Close FX config") do r.Undo_DoUndo2(0) end r.Undo_DoUndo2(0) local u=now() r.Undo_DoRedo2(0) local v=now() r.Undo_DoUndo2(0) '
                    if step
                    else 'local u,v=rest() and "rest" or "","" '
                )
                + (CLEAN.get(c, "") if not ed or c in FLOATING else "")
                + ' back() return u.."\2"..v.."\2"..now()'
            ).split("\2")
            if step:
                x["U"], x["R"] = s.parts(z[0]), s.parts(z[1])
            x["rest"] = z[0] == "rest"
            if c == "rename_track":
                s.k.send(s.k.main)
            left = lambda: [
                w
                for w, t in s.k.list().items()
                if w not in s.windows and not (ed and t.startswith(("MIDI take", "Edit MIDI")))
            ]
            bad += s.shut(seen, c, state)
            for w in left():
                s.k.send(w)
            if left():
                wait(lambda: not left(), 2, 0.01)
            # without a window manager nobody gives the keyboard back
            if seen and not ed:
                s.k.X.XSetInputFocus(s.k.d, s.k.main, 2, 0)
                s.k.X.XSync(s.k.d, 0)
                wait(lambda: s.L("return keys_at()") == A["focus"], 0.5)
            V = x["V"] = s.parts(s.L("return now()") if seen or late else z[2])
            s.A = (
                V
                if all(
                    V[q] == A[q]
                    for q in SAME
                    if not (q == "place" and state in (PLAYING, "notes-playing"))
                )
                else None
            )
        x["bad"] = bad
        s.open = None
        return x


RULES = "error step rest undo redo locked hidden level playhead playing regions tracks marquee range notes options cycle keys time others".split()
# a command may take this many times as long as one look at the whole project (now(), about 9 ms),
# measured in the same run
SLOWER = float(os.environ.get("REAPERTINO_SLOWER") or 20)


class Seen:
    """a snapshot taken apart: regions and tracks by their GUID, so that a new or deleted neighbour does not disturb a comparison"""

    def __init__(s, x):
        s.x = x
        s.items, s.tracks, s.names = {}, {}, {}
        s.isel, s.tsel, s.ilock, s.razor = set(), set(), set(), {}
        s.ishown, s.tshown = {}, {}
        s.at = {}
        s.group = {}
        for l in x["more"].split("\n"):
            w = l.split(" ")
            if w[0] == "T":
                s.tshown[w[1]] = w[3] == "1"
                s.names[w[1]] = f"track {len(s.names) + 1}"
                if w[2] == "1":
                    s.tsel.add(w[1])
                z = [
                    float(v) for v in re.findall(r"[\d.]+", re.sub(r'"[^"]*"', "", " ".join(w[4:])))
                ]
                s.razor[w[1]] = list(zip(z[::2], z[1::2]))
            elif w[0] == "I":
                s.at[w[1]] = (w[2], float(w[6]), float(w[6]) + float(w[7]))
                s.ishown[w[1]] = w[5] == "1"
                if w[3] == "1":
                    s.isel.add(w[1])
                if int(w[4]) & 1:
                    s.ilock.add(w[1])
                if w[8] != "0":
                    s.group[w[1]] = w[8]
        order = iter(s.names)
        own, item, deep = [], None, 0
        g = None
        for l in x["project"].split("\n"):
            if l.startswith("== track"):
                g = next(order)
                own = s.tracks[g] = []
                deep = 0
                item = None
                continue
            if l.startswith("== "):
                g = None
                own = s.tracks["master"] = []
                continue
            if item is None and l.startswith("<ITEM"):
                item = []
                deep = 1
                continue
            if item is not None:
                deep += (l[:1] == "<") - (l == ">")
                if deep:
                    item.append(l)
                else:
                    k = next(q[6:] for q in item if q.startswith("IGUID "))
                    s.items[k] = [f"on {g}"] + item
                    item = None
                continue
            if g is None and l.startswith(("marker", "tempo")):
                s.tracks.setdefault("markers", []).append(l)
            else:
                own.append(l)
        # a send names its source by the number of the track: by its GUID it stays the same when a
        # track is added
        l = list(s.names)
        for k in s.tracks.values():
            k[:] = [
                f"AUXRECV {l[int(q.split()[1])]} " + q.split(" ", 2)[2]
                if q.startswith("AUXRECV ")
                else q
                for q in k
            ]
        s.level = dict(l.split(" ", 1) for l in x["level"].split("\n"))
        s.names.update(master="master", markers="markers")

    def name(s, g):
        if g in s.names:
            return s.names[g]
        if g not in s.at:
            return "a region that waits in a frozen track"
        t, a, b = s.at[g]
        return f"region {s.names[t]} {a:g}-{b:g}"

    def groups(s, l):
        k = {s.group[g] for g in l if g in s.group}
        return l | {g for g, v in s.group.items() if v in k}

    # regions the marquee touches
    def under(s):
        return {
            g
            for g, (t, a, b) in s.at.items()
            if any(x < b - 1e-9 and y > a + 1e-9 for x, y in s.razor[t])
        }


def changes(a, b, most=2):
    import difflib

    d = [l for l in difflib.ndiff(a, b) if l[0] in "+-"]
    return " ".join(f"[{l[:110]}]" for l in d[: most * 2]) + (
        f" and {len(d) - most * 2} more" if len(d) > most * 2 else ""
    )


# lamps that only tell something about the selection
NO_OPTION = re.compile(
    r"selected|offscreen|in touch/latch|\d Track: |for track \d|arm toggle|Toggle show all"
)


def judge(c, x, names={}):
    """[(rule, what is wrong)]"""
    A, B_, U, R = x["A"], x["B"], x.get("U"), x.get("R")
    o = [("error", b) for b in x["bad"]]
    a, b = A["undo"].split("|"), B_["undo"].split("|")
    changed = B_["project"] != A["project"]
    if U:
        if changed:
            if not b[0].startswith("ReaPertino: "):
                o.append(("step", f'the step is called "{b[0]}"'))
            if U["undo"].split("|")[0] != a[0]:
                o.append(("step", f'more than one step: "{b[0]}" and "{U["undo"].split("|")[0]}"'))
            for q in ("project", "level"):
                d = diff(A, U, q, 4)
                if d:
                    o.append(("undo", f"Undo does not give back {q}: {d}"))
            d = diff(B_, R, "project", 4)
            if d:
                o.append(("undo", f"Redo does not give the change again: {d}"))
        else:
            o.append(
                (
                    "redo",
                    f'changes nothing in the project, but makes a step "{b[0]}"; view: {diff(A, B_, "view", 3)}, selection: {diff(A, B_, "select", 3)}',
                )
            )
    elif changed:
        o.append(("step", f"changes the project without a step: {diff(A, B_, 'project', 4)}"))
    elif a != b:
        o.append(("redo", f"changes nothing, but Undo|Redo were {'|'.join(a)}, now {'|'.join(b)}"))
    if x.get("rest"):
        o.append(
            (
                "rest",
                f"leaves a change that no step holds, the next command takes it into its own; view: {diff(A, B_, 'view', 3)}, selection: {diff(A, B_, 'select', 3)}",
            )
        )
    p, q = Seen(A), Seen(B_)
    note = x["state"] in NOTES
    if changed:
        on = work_on(c, p, note)
        for g, t in p.items.items():
            n = q.items.get(g)
            if n == t:
                continue
            what = "gone" if n is None else changes(t, n)
            if g in p.ilock:
                o.append(("locked", f"{p.name(g)}: {what}"))
            elif not p.ishown[g]:
                o.append(("hidden", f"{'selected ' if g in p.isel else ''}{p.name(g)}: {what}"))
            if on is not None and g not in on:
                o.append(("others", f"{p.name(g)}: {what}"))
        for g, t in p.tracks.items():
            n = q.tracks.get(g)
            # sends of new and deleted tracks
            if n is not None:
                t, n = (
                    [
                        l
                        for l in k
                        if not l.startswith("AUXRECV ")
                        or l.split()[1] in p.tracks
                        and l.split()[1] in q.tracks
                    ]
                    for k in (t, n)
                )
            if n == t:
                continue
            what = "gone" if n is None else changes(t, n)
            if not p.tshown.get(g, True):
                o.append(("hidden", f"{p.name(g)}: {what}"))
            if on is not None and g not in on:
                o.append(("others", f"{p.name(g)}: {what}"))
    ca, cb = A["place"].split(" "), B_["place"].split(" ")
    if ca[0] == cb[0]:
        for g, l in p.level.items():
            if q.level.get(g, l) != l:
                o.append(("level", f"{p.name(g)}: volume, pan, mute were {l}, now {q.level[g]}"))
    else:
        o.append(("playhead", f"from {ca[0]} to {cb[0]}"))
    if ca[1] == cb[1] == "1" and ca[0] == cb[0]:
        (p0, t0, _), (p1, t1, _) = (map(float, k["at"].split()) for k in (A, B_))
        if t1 and abs(p1 - p0 - t1 + t0) > 0.4:
            o.append(("playhead", f"the sound jumps by {p1 - p0 - t1 + t0:.2f} s"))
    if A["focus"] != B_["focus"] and not x["asked"]:
        o.append(("keys", f"the keyboard was at {A['focus']}, now at {B_['focus']}"))
    if ca[1] != cb[1]:
        o.append(("playing", f"play state from {ca[1]} to {cb[1]}"))
    for k, s1, s2, have in (
        ("regions", p.isel, q.isel, q.items),
        ("tracks", p.tsel, q.tsel, q.tracks),
    ):
        off = [p.name(g) for g in s1 if g not in s2 and g in have]
        new = [
            p.name(g) for g in s2 if g not in s1 and g in (p.items if k == "regions" else p.tracks)
        ]
        if off or new:
            o.append((k, f"no longer selected: {off[:4]}, newly selected: {new[:4]}"))
    sel = lambda S, k: [l for l in S["select"].split("\n") if re.search(k, l)]
    if sel(A, "^range ") != sel(B_, "^range "):
        o.append(("range", f"{sel(A, '^range ')} now {sel(B_, '^range ')}"))
    # by track, a new track in front of it does not matter
    m = [{g: k.razor[g] for g in p.razor if k.razor.get(g) and g in q.razor} for k in (p, q)]
    if m[0] != m[1]:
        o.append(
            (
                "marquee",
                f"marquee {[(p.name(g), z) for g, z in m[0].items()]} now {[(p.name(g), z) for g, z in m[1].items()]}",
            )
        )
    if sel(A, "^envelope ") != sel(B_, "^envelope "):
        o.append(
            (
                "marquee",
                f"the selected automation line: {sel(A, '^envelope ')} now {sel(B_, '^envelope ')}",
            )
        )
    if (
        len(sel(A, " note ")) != len(sel(B_, " note "))
        or not changed
        and sel(A, " note ") != sel(B_, " note ")
    ):
        o.append(("notes", f"{len(sel(A, ' note '))} selected lines, now {len(sel(B_, ' note '))}"))
    if A["ext"].split("render ")[-1] != B_["ext"].split("render ")[-1]:
        o.append(
            ("options", f"render settings, grid: {A['ext'][-120:]!r}, now {B_['ext'][-120:]!r}")
        )
    if A["cycle"] != B_["cycle"]:
        o.append(("cycle", f"{A['cycle']}, now {B_['cycle']}"))
    for i, (v, w) in enumerate(zip(A["toggles"].split(), B_["toggles"].split())):
        n = names[i] if names else str(i)
        if v != w and not NO_OPTION.search(n):
            o.append(("options", f"{n}: {v}, now {w}"))
    return o


def stack_of(p, t):
    """the tracks inside a stack track"""
    l = [g for g in p.tracks if g not in ("master", "markers")]
    i = l.index(t)
    o = set()
    deep = 0
    for g in l[i:]:
        a, b = map(int, next(x for x in p.tracks[g] if x.startswith("ISBUS")).split()[1:])
        o.add(g)
        deep += b if a != 1 else 1
        if deep <= 0:
            break
    return o


# with a marquee they work on it and leave the selected regions alone
MARQUEE_FIRST = "delete cut copy split_locators crop".split()
# the whole project is what they are for
EVERYWHERE = "automation_off_all automation_read_all automation_touch_all automation_latch_all automation_view solo_recall solo_selected".split()
# everything from the left locator on
FROM_CYCLE = "cut_section insert_silence repeat_section".split()
# everything from the playhead on
FROM_PLAYHEAD = ["insert_section"]
HIDE_GROUPS = " ".join(f"hide_group_{n}" for n in range(1, 10))
STACKS = "delete_tracks create_stack flatten_stack duplicate_track".split()


def work_on(c, p, note):
    """the regions and tracks that a command may change; None: all of them. What a command creates is not looked at here"""
    if c in EVERYWHERE:
        return None
    if c in FROM_CYCLE:
        a = float(p.x["cycle"].split()[1])
        return {g for g, (t, x, y) in p.at.items() if y > a + 1e-9} | set(p.tracks)
    if c in FROM_PLAYHEAD or c.startswith("hide_group"):
        return None
    marquee = c in MARQUEE_FIRST and any(p.razor.values()) and not note
    r = p.under() if marquee else p.groups(p.isel)
    t = {p.at[g][0] for g in r} | (set() if marquee else p.tsel)
    if c.startswith(("marker_", "region_here")):
        t |= {"markers"}
    if c == "remove_overlaps":
        r = r | {
            g
            for g, (k, a, b) in p.at.items()
            for h in r
            if p.at[h][0] == k and a < p.at[h][2] - 1e-9 and b > p.at[h][1] + 1e-9
        }
    if c == "paste_replace" and not note:
        r = r | {g for g in p.at if p.at[g][0] in t}
    if c in STACKS or c == "delete" and not r or c == "cut" and not r:
        for g in list(t):
            up = [
                k
                for k in p.tracks
                if k not in ("master", "markers") and k != g and g in stack_of(p, k)
            ]
            t |= stack_of(p, g)
            if c in ("flatten_stack", "create_stack"):
                for k in up:
                    t |= stack_of(p, k)
        r = r | {g for g in p.at if p.at[g][0] in t}
    return r | t


SELECT = " ".join(n for n, *_ in COMMANDS if n.startswith("select_"))
NOTE_SELECT = "select_inside midi_highest midi_lowest midi_next midi_prev midi_first midi_last midi_following midi_channel midi_overlapped"
STEP_BY_REAPER = "cut take_next take_prev marker_rename marker_rename_here"
# (commands, rule, states ('' = all), what the message contains ('' = anything), why it is right)
RIGHT = [
    (
        "play play_only record",
        "playhead",
        "",
        "",
        "starts at the left locator while the cycle is on, or at the marquee",
    ),
    ("marker_goto", "playhead", "", "", "the answer was the number of a marker"),
    ("stop", "playhead", "", "", "the second press goes back to the cycle"),
    (
        "play_from_left_edge play_from_selection rewind forward fast_rewind fast_forward goto_selection_start goto_selection_end marker_prev marker_next goto_last_end marker_click ruler_click",
        "playhead",
        "",
        "",
        "moving the playhead is what it is for",
    ),
    (
        "play play_only record stop play_from_left_edge play_from_selection",
        "playing",
        "",
        "",
        "starts or stops",
    ),
    (
        "play play_only record stop play_from_left_edge play_from_selection",
        "options",
        "",
        " Transport: ",
        "lamps of Play and Record",
    ),
    (
        "cycle_selection cycle_selection_bars cycle_right cycle_left cycle_double cycle_halve cycle_marker cycle_marker_prev cycle_marker_next locator_in locator_in_bar locator_out locator_out_bar marker_prev marker_next",
        "cycle",
        "",
        "",
        "sets the locators",
    ),
    (
        "cycle_selection cycle_selection_bars cycle_right cycle_left cycle_double cycle_halve cycle_marker cycle_marker_prev cycle_marker_next locator_in locator_in_bar locator_out locator_out_bar marker_prev marker_next",
        "range",
        "",
        "",
        "the time selection is linked to the locators",
    ),
    (
        STEP_BY_REAPER,
        "step",
        "",
        "the step is called",
        "a command of REAPER with its own name for the step, nothing else happens",
    ),
    (SELECT + " to_playhead_next", "regions", "", "", "selecting regions is what it is for"),
    (
        "repeat_region paste_replace",
        "regions",
        "",
        "newly selected: \\[\\]",
        "the new region is selected, so that the next key works on it",
    ),
    ("insert_section", "regions", "", "", "the regions of the section are selected, as with Paste"),
    (
        "new_audio new_inst new_midi duplicate_track create_stack",
        "tracks",
        "",
        "newly selected: \\[\\]",
        "the new track is selected",
    ),
    (
        "delete_tracks hide_tracks",
        "tracks",
        "",
        "",
        "a neighbour is selected when no selected track is left (comment in the code)",
    ),
    (
        "hide_tracks hide_view " + HIDE_GROUPS,
        "regions",
        "",
        "newly selected: \\[\\]",
        "a region that nobody can see must not stay selected, the next command would change it",
    ),
    (
        "automation_off_all",
        "undo",
        "automation",
        "^Undo does not give back level",
        "the helper in the background switches the bypass back after an Undo; it does not run here, test_results_tracks.py undo checks it",
    ),
    ("unlock", "locked", "", "LOCK", "this is what it is for"),
    (
        " ".join(c for c in FROM_CYCLE + FROM_PLAYHEAD if c != "repeat_section"),
        "locked",
        "",
        "",
        "decided: a section of the song has all its regions, without the locked ones it would be torn apart",
    ),
    (
        "alternative_new alternative_duplicate alternative_next alternative_prev alternative_delete alternative_delete_inactive",
        "others",
        "",
        "YPOS",
        "all regions of the track go into another lane, nothing else in them changes",
    ),
    (
        "alternative_new alternative_duplicate alternative_next alternative_prev",
        "locked",
        "",
        "YPOS",
        "a locked region belongs to its alternative and goes into the other lane with it",
    ),
    (
        "alternative_delete alternative_delete_inactive",
        "others",
        "",
        "gone",
        "this is what it is for",
    ),
    (
        "alternative_new alternative_duplicate alternative_next alternative_prev",
        "regions",
        "",
        "newly selected: \\[\\]",
        "a region that is hidden now must not stay selected, the next command would change it",
    ),
    (
        "freeze_on",
        "regions",
        "",
        "no longer selected",
        "the regions go into the frozen track, an audio file stands in their place",
    ),
    ("freeze_on", "playing", "playing", "", "REAPER stops while it writes the file"),
    ("freeze_on", "options", "playing", "Transport: Play", "the lamp of Play, see above"),
    (
        "freeze_off",
        "locked",
        "",
        "gone",
        "the audio file, REAPER locks it, makes way for the regions",
    ),
    ("freeze_off", "others", "", "gone", "the audio file, see above"),
    *(
        [
            (
                "freeze_off",
                "regions",
                "",
                "newly selected: .*waits in a frozen track",
                "in 7.42 and older the regions come back selected, as they were before freezing",
            )
        ]
        if VERSION < 7050
        else []
    ),
    (
        "hide_tracks hide_view unhide_all " + HIDE_GROUPS,
        "redo",
        "",
        'makes a step "ReaPertino: Hide tracks"',
        "decided: Undo shows a track again that was hidden by mistake. H too: REAPER notes its change in any case, and would give it to the next command",
    ),
    (
        "automation_view",
        "redo",
        "",
        'makes a step "ReaPertino: Show/hide automation"',
        'decided: REAPER notes that a line was switched in any case, without a step of ours the next command gets "(Unknown action)"',
    ),
    ("delete_tracks", "locked", "", "gone", "the track goes with everything on it"),
    (
        " ".join(FROM_CYCLE + FROM_PLAYHEAD),
        "hidden",
        "",
        "",
        "a section of the song has all its tracks",
    ),
    (
        "automation_read_all automation_touch_all automation_latch_all",
        "hidden",
        "",
        "AUTOMODE",
        "all tracks",
    ),
    ("solo_recall", "hidden", "", "MUTESOLO", "all solos"),
    ("delete_tracks", "hidden", "", "", "a closed stack goes with its tracks"),
    ("create_stack flatten_stack", "hidden", "", "ISBUS", "the track is in another stack now"),
    ("automation_off_all", "options", "", "automation|Automation", "this is what it is for"),
    (
        "cut_section insert_silence",
        "level",
        "automation",
        "",
        "the curves move along with their section",
    ),
    (
        "cut_section insert_silence insert_section",
        "marquee",
        "marquee",
        "",
        "the marquee stays on its content",
    ),
    (
        "copy cut delete crop split_locators",
        "regions",
        "marquee",
        "",
        "with a marquee this is the selection",
    ),
    (
        "track_zoom_focus track_zoom_toggle track_zoom_reset track_zoom_reset_all stack_open stack_close zoom_toggle",
        "rest",
        "",
        "TRACKHEIGHT|BUSCOMP",
        "heights belong to the track in REAPER: the same happens after dragging one with the mouse, and Undo does not bring them back",
    ),
    (
        NOTE_SELECT,
        "redo",
        "notes-.*",
        'makes a step "(ReaPertino: Select notes|MIDI editor: )',
        "MANUAL: in the piano roll REAPER still counts selections",
    ),
    (NOTE_SELECT, "notes", "notes-.*", "", "selecting notes is what it is for"),
    (
        "midi_paste paste_replace midi_split_locators midi_to_playhead_next",
        "notes",
        "notes-.*",
        "",
        "the new notes, both parts or the next note are selected",
    ),
    (
        "nudge_left nudge_right shuffle_left shuffle_right to_playhead to_playhead_next paste_replace",
        "level",
        "automation",
        "",
        "automation moves and is copied with its region, REAPER's option",
    ),
    ("setup_undo", "options", "", "", "puts back REAPER's preferences"),
    ("timebase_time", "options", "", "timebase|time base", "this is what it is for"),
    ("tool_next tool_prev", "options", "", "Mouse modifiers", "this is what it is for"),
    ("take_folder", "options", "", "Show all takes", "KEYS.md: for the whole project"),
    ("solo_recall solo_selected", "options", "", "solo toggle", "a lamp for solo"),
    (
        "new_inst new_midi",
        "undo",
        "",
        "^Redo .*REC 1 5088 .*REC 0 5088",
        "the track is record enabled while it is selected, and Redo selects nothing",
    ),
    ("tuner", "undo", "", "^Redo ", "REAPER writes the state of ReaTune anew"),
    (
        " ".join(
            n
            for n in SELECT.split()
            if not re.search("following|color|equal|similar|subposition", n)
        )
        + " nudge_left nudge_right nudge_longer nudge_shorter",
        "marquee",
        "marquee",
        "",
        "the arrow keys and the commands for the selection move the marquee, or a new selection replaces it (KEYS.md)",
    ),
    ("delete cut split_locators", "marquee", "marquee", "", "the marquee is used up"),
    (
        "paste_replace",
        "others",
        "nothing",
        "",
        "without a selected track the paste goes to the track touched last",
    ),
    *(
        [
            (
                "hide_tracks",
                "marquee",
                "marquee",
                "",
                "before 7.73 REAPER takes the marquee off a track that is hidden",
            )
        ]
        if VERSION < 7073
        else []
    ),
    (
        "trim_end_prev",
        "undo",
        "",
        "^Redo .*FADEIN",
        "a region shorter than its fades: REAPER shortens them when it reads the region again, it sounds the same",
    ),
    (
        "remove_overlaps",
        "undo",
        "looped",
        "^Redo .*FADEOUT 1 0 -1",
        '"no automatic fade" (-1) comes back as one of length 0, it sounds the same',
    ),
    ("autopunch replace", "options", "", "Record: |New recording", "this is what it is for"),
    (
        "inspector library library_search loops new_inst",
        "options",
        "",
        "docker",
        "the panel opens in a docker",
    ),
    ("smart", "options", "", "docker", "Smart Controls open in a docker"),
    ("steps", "options", "", "docker", "the panel opens in a docker"),
    ("live_loops", "options", "", "docker", "the panel opens in a docker"),
    (
        "flex flex_power",
        "options",
        "",
        "docker",
        "the panel opens in a docker, the power button opens it when it is closed",
    ),
    ("lists lists_tempo lists_marker", "options", "", "docker", "the panel opens in a docker"),
    ("marker_list project_bay", "options", "", "manager|project bay", "this is what it is for"),
    (
        "piano_roll piano_roll_open score score_open",
        "options",
        "",
        "MIDI",
        "the piano roll is open",
    ),
    ("clear_marquee", "marquee", "marquee", "", "this is what it is for"),
    (
        "clear_marquee",
        "rest",
        "marquee",
        "AREASEL",
        "no undo step on purpose: Escape would throw away what can be redone",
    ),
    (
        "transform midi_transform",
        "rest",
        "marquee",
        "",
        "the test closes windows with Escape. This one stays and hands the key on, which clears the marquee",
    ),
]
# mistakes in the product: (number in FINDINGS.md, commands, rule, states, what the message
# contains). For the user to decide: R1 and T1 for the closed stack, R4
UNSEEN = "loop_region loops_to_regions quantize shuffle_right lock trim_to_next delete to_focused_track nudge_left nudge_right nudge_longer nudge_shorter slip_left slip_right rotate_left rotate_right to_playhead_next"
KNOWN = [
    ("R1", UNSEEN + " join flatten_merge rename_regions", "hidden", "hidden", "^selected region"),
    (
        "T1",
        "crop cut stretch_to_locators to_playhead transpose_up transpose_down transpose_octave_up transpose_octave_down",
        "hidden",
        "hidden",
        "^selected region",
    ),
    ("T1", "solo_selected", "hidden", "hidden", "MUTESOLO"),
    ("R4", "split split_locators", "regions", "(?!nothing|marquee).*", "newly selected: \\[\\]"),
    (
        "T10",
        "nudge_left nudge_right nudge_longer nudge_shorter select_all select_first select_last select_inside select_invert select_muted select_overlapped select_next select_next_add select_prev select_prev_add",
        "rest",
        "marquee",
        "",
    ),
]


# what an older REAPER does differently with Undo, in the words of MANUAL.md: (rule, what the message
# contains, limit)
OLDER = []
if VERSION < 7050:
    OLDER += [
        (
            "rest",
            r"view: \[\], selection: \[.+\]",
            "Undo also brings back which regions were selected before",
        ),
        (
            "redo",
            r'makes a step "\(Unknown action\)"; view: \[\]',
            "A command that finds nothing to change can leave an empty step in the undo history",
        ),
    ]
if VERSION < 7042:
    OLDER.append(
        (
            "rest",
            r"view: \['track \d+: - VELLANE .*selection: \[\]",
            "the height of the velocity lane",
        )
    )


class Lists:
    """RIGHT and KNOWN, and which of their entries were needed"""

    def __init__(s):
        s.used = set()
        s.all = [
            ("right", k, c, r, re.compile(f"^({st or '.*'})$"), re.compile(i))
            for k, (cs, r, st, i, _) in enumerate(RIGHT)
            for c in cs.split()
        ] + [
            (n, k, c, r, re.compile(f"^({st or '.*'})$"), re.compile(i))
            for k, (n, cs, r, st, i) in enumerate(KNOWN)
            for c in cs.split()
        ]

    def find(s, c, state, rule, info):
        for e in s.all:
            if e[2] == c and e[3] == rule and e[4].match(state) and e[5].search(info):
                s.used.add(e[:3])
                return e[0]

    def older(s, rule, info):
        """the limit of this REAPER that explains it"""
        return next((limit for r, i, limit in OLDER if r == rule and re.search(i, info)), None)

    def unused(s, jobs, parts):
        """the piano roll runs commands of all parts: there only the entries for its own states count"""
        home = {n: p for n, _, _, p in COMMANDS}
        seen = {(n, st) for st, n, _ in jobs}
        return [
            e
            for e in s.all
            if e[:3] not in s.used
            and ("notes-" in e[4].pattern or not parts or home[e[2]] in parts)
            and any(n == e[2] and e[4].match(st) for n, st in seen)
        ]


def main():
    q = argparse.ArgumentParser(
        description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter
    )
    q.add_argument("parts", nargs="*")
    q.add_argument("-c", default="")
    q.add_argument("-s", default="")
    q.add_argument("-v", action="store_true")
    q.add_argument("--log")
    o = q.parse_args()
    o.pics = os.path.join(tempfile.gettempdir(), "sweep")
    os.makedirs(o.pics, exist_ok=True)
    rep = Report("sweep " + (" ".join(o.parts) or "all"))
    piece = [x for x in o.parts if "/" in x]
    o.parts = [x for x in o.parts if "/" not in x]
    cs = o.c.split(",") if o.c else []
    ss = o.s.split(",") if o.s else []
    jobs = []
    for st in [*STATES, PLAYING]:
        for n, call, title, part in COMMANDS:
            if (not o.parts or part in o.parts) and (not cs or n in cs) and (not ss or st in ss):
                jobs.append((st, n, ""))
                # without a preparation it would paste what an earlier command has copied
                if n == "paste_replace":
                    jobs.pop()
                if n in ANSWER:
                    jobs.append((st, n, "answer"))
                if n in PREP:
                    jobs.append((st, n, PREP[n]))
    if not o.parts or "notes" in o.parts:
        for st in NOTES:
            for n in IN_EDITOR:
                if (not cs or n in cs) and (not ss or st in ss):
                    jobs.append((st, n, MPREP.get(n, "")))
    # by command and not by state: each command is seen in all states, so a list entry can be called
    # unused
    if piece:
        n, m = map(int, piece[0].split("/"))
        own = {c for i, c in enumerate(sorted({c for _, c, _ in jobs})) if i % m == n - 1}
        jobs = [x for x in jobs if x[1] in own]
    t0 = time.time()
    l = Lists()
    known = {}
    older = {}
    looks = []

    def one(s, st, n, prep):
        """a case with its judgement: [(rule, message, None or 'right' or the number of a known mistake)]"""
        x = s.run(n, st, prep)
        looks.append(float(x["B"]["at"].split()[2]))
        limit = SLOWER * sorted(looks[-50:])[len(looks[-50:]) // 2]
        limit *= 4 if n in GLUES else 3 if n in LONG else 1
        for _ in range(2):  # the best of three, the machine may have been busy
            if x["ms"] > limit and not x["asked"] and not x["bad"]:
                x["ms"] = min(x["ms"], s.run(n, st, prep)["ms"])
        j = judge(n, x, s.names) + (
            [("time", f"{x['ms']:.0f} ms, the limit is {limit:.0f}")]
            if x["ms"] > limit and not x["asked"]
            else []
        )
        if s.log:
            s.log.write(
                json.dumps(
                    dict(
                        c=n,
                        s=st,
                        p=bool(prep),
                        asked=x["asked"],
                        rest=x.get("rest", False),
                        j=j,
                        ms=x["ms"],
                        A=x["A"] if x["A"] is not s.logged else None,
                        **{
                            k: {q: t for q, t in x[k].items() if t != x["A"][q]}
                            for k in "BURV"
                            if x.get(k)
                        },
                    )
                )
                + "\n"
            )
            s.logged = x["A"]
        return x, [(i, t, l.find(n, st, i, t) or l.older(i, t)) for i, t in j]

    def case(s, st, n, prep):
        t = time.time()
        w = f"{n}, {st}" + (", answered" if prep == "answer" else ", prepared" if prep else "")
        again = f"   | again: python3 -B tests/test_sweep.py -v -c {n} -s {st}"
        try:
            x, j = one(s, st, n, prep)
            # once more in a fresh project: the commands before it or a busy machine may be the
            # reason
            if any(not y for *_, y in j):
                s.A = None
                first = j
                x, j = one(s, st, n, prep)
                gone = {i for i, _, y in first if not y} - {i for i, *_ in j}
                if gone:
                    print(
                        f"  note: {w}: {', '.join(gone)} not again in a fresh project: {[b[:200] for a, b, _ in first if a in gone]}"
                    )
        except Broken as e:
            rep.check(f"{w}: error", False, f"{e}{again}")
            return True
        for i, text, why in j:
            if not why:
                rep.check(f"{w}: {i}", False, text + again)
            elif why in (limit for *_, limit in OLDER):
                older[why] = older.get(why, 0) + 1
            elif why != "right":
                known[why] = known.get(why, 0) + 1
        rep.ok += len(RULES) - len({i for i, _, why in j if why != "right"})
        if o.v:
            print(
                f"  {w}: {x['ms']:.0f} ms, one look at the project {looks[-1]:.0f} ms, {time.time() - t:.2f} s"
                + (", kept" if s.A else ""),
                flush=True,
            )

    todo = jobs[:]
    broken = cases = loads = 0
    while todo and broken < 6:  # one REAPER for all, but a new one after an error
        with project_lab() as p:
            s = Sweep(p, rep, o)
            looks.clear()
            while todo:
                if case(s, *todo.pop(0)):
                    broken += 1
                    break
            cases += s.cases
            loads += s.loads
    if todo:
        rep.check(f"{len(todo)} cases were left out after {broken} errors", False)
    print(f"  {cases} cases, project opened {loads} times, {time.time() - t0:.0f} s")
    if known:
        print(
            "  known mistakes seen again: "
            + ", ".join(f"finding {k} ({v})" for k, v in sorted(known.items(), key=str))
        )
    for limit, count in older.items():
        rep.skip(f"{count} times the rules for Undo", limit)
    if not cs and not ss:  # a list that nobody needs any more hides the next mistake
        for n, _, c, r, *x in l.unused(jobs, o.parts):
            rep.check(
                f"{'RIGHT' if n == 'right' else 'KNOWN ' + str(n)}: {c}, {r}: the entry is not needed any more, take it out",
                False,
            )
    return rep.end()


if __name__ == "__main__":
    sys.exit(main())
