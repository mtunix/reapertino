#!/usr/bin/env python3
"""Follow Track Stacks: stacks open and close together in the track list and the mixer.

test_track_stacks.py [clicks] [undo] [projects] [harmless] [switch] [load] [behind] [bare]      without a name: all"""

from common import *

# The project of most tests: the stack A holds the stack B, C stands alone
TREE = [
    ("A", 1),
    ("a1", 0),
    ("B", 1),
    ("b1", 0),
    ("b2", -1),
    ("a2", -1),
    ("C", 1),
    ("c1", 0),
    ("c2", -1),
    ("solo", 0),
]
STACKS = "ABC"
LUA = r"""
r=reaper
function T(i) return r.GetTrack(0,i-1) end
function track(name) for i=1,r.CountTracks(0) do if select(2,r.GetTrackName(T(i)))==name then return T(i) end end end
function build(tree)
  for i=r.CountTracks(0),1,-1 do r.DeleteTrack(T(i)) end
  for i,x in ipairs(tree) do r.InsertTrackAtIndex(i-1,false) r.GetSetMediaTrackInfo_String(T(i),"P_NAME",x[1],true) r.SetMediaTrackInfo_Value(T(i),"I_FOLDERDEPTH",x[2]) end
  r.TrackList_AdjustWindows(false)
end
function list(name,v) r.SetMediaTrackInfo_Value(track(name),"I_FOLDERCOMPACT",v) r.TrackList_AdjustWindows(false) end
read_text = r.GetTrackStateChunk          -- the test may wrap the function to count the calls of the helper
function in_mixer(t) local _,c=read_text(t,"",true) return c:match("\nBUSCOMP %-?%d+ (%-?%d+)") end
function set_mixer(name,v) local _,c=read_text(track(name),"",true) r.SetTrackStateChunk(track(name),(c:gsub("(\nBUSCOMP %-?%d+ )%-?%d+","%1"..v,1)),true) end
-- "A21 B00": the state in the track list, then the one in the mixer
function sides(names) local o={} for n in names:gmatch("%S+") do local t=track(n) o[#o+1]=n..math.floor(r.GetMediaTrackInfo_Value(t,"I_FOLDERCOMPACT"))..in_mixer(t) end return table.concat(o," ") end
function step(name,f) r.Undo_BeginBlock2(0) f() r.Undo_EndBlock2(0,name,-1) end
function selected() local o={} for i=1,r.CountTracks(0) do if r.IsTrackSelected(T(i)) then o[#o+1]=select(2,r.GetTrackName(T(i))) end end return table.concat(o," ") end
function select_only(...) r.Main_OnCommand(40297,0) for _,n in ipairs{...} do r.SetTrackSelected(track(n),true) end end
function run(name) r.Main_OnCommand(r.NamedCommandLookup("_RSREAPERTINO_"..name),0) end
function history() return r.IsProjectDirty(0).."|"..tostring(r.Undo_CanUndo2(0)).."|"..tostring(r.Undo_CanRedo2(0)) end
function file(name) return os.getenv("RP_OUT").."/"..name..".rpp" end
function open(name) r.Main_openProject("noprompt:"..file(name)) end
function save(name) r.Main_SaveProjectEx(0,file(name),0) end
"""
MIXER_ACTION = "r.Main_OnCommand(41665,0)"  # opens and closes the selected stacks in the mixer
PAN = 'step("pan",function() r.SetMediaTrackInfo_Value(track("solo"),"D_PAN",r.GetMediaTrackInfo_Value(track("solo"),"D_PAN")+.1) end)'
OPEN_ALL = "A00 B00 C00"
# counts how often the helper reads and writes the text of a track
COUNT_READS = "Reads,Writes=0,0 local read,write=r.GetTrackStateChunk,r.SetTrackStateChunk r.GetTrackStateChunk=function(...) Reads=Reads+1 return read(...) end r.SetTrackStateChunk=function(...) Writes=Writes+1 return write(...) end"
TICK = 'return r.GetToggleCommandState(r.NamedCommandLookup("_RSREAPERTINO_FOLLOW_STACKS"))'


class Stage:
    """a lab with the project, and what the tests ask it all the time"""

    def __init__(self, rep, r):
        self.rep, self.r, self.L = rep, r, r.lua
        r.close_about()
        r.lua(LUA)
        self.k = Keys(r.d)
        # the helper has begun
        wait(lambda: r.lua(TICK) == "1", 3)

    def tree(self, tree=TREE):
        tracks = ",".join(f'{{"{name}",{depth}}}' for name, depth in tree)
        # an undo step of its own, as when a user makes tracks
        self.L(f'step("tracks",function() build{{{tracks}}} end)')
        self.calm()

    def calm(self):
        """as long as the helper needs for a few looks"""
        time.sleep(0.5)

    def sides(self, names=STACKS):
        return self.L(f'return sides("{" ".join(names)}")')

    def shows(self, what, want, names=None):
        names = names or [x[:-2] for x in want.split()]
        # within half a second, and a moment for a busy machine
        self.rep.until(what, lambda: self.sides(names) == want, lambda: self.sides(names), 2)

    def stays(self, what, want, names=None):
        self.calm()
        got = self.sides(names or [x[:-2] for x in want.split()])
        self.rep.check(what, got == want, got)

    def arrow(self, part, name):
        """clicks the arrow of a stack: part "tcp" or "mcp" """
        width, height = self.r.size
        place = self.L(
            f'local t=track("{name}") for y={"0" if part == "tcp" else height // 2},{height - 1},3 do for x=0,{width - 1},3 do local at,what=r.GetThingFromPoint(x,y) if at==t and what:find("^{part}.folder") then return x+3 ..","..y+3 end end end return ""'
        )
        assert place, f"no arrow {part} {name}"
        x, y = (int(v) for v in place.split(","))
        self.k.click(x, y)
        self.k.move(width // 2, height // 2 - 40)


def lab_with_stacks(offset, **k):
    return installed(offset, ini={"dockheight": 398, "undomaxmem": 256, **k.pop("ini", {})}, **k)


def clicks(rep):
    """real clicks on the arrows, several stacks, stacks in stacks, the commands"""
    with lab_with_stacks(0) as r:
        s = Stage(rep, r)
        s.tree()
        s.shows("at first all are open", OPEN_ALL)
        s.arrow("mcp", "C")
        s.shows("a click in the mixer closes the stack in the track list", "A00 B00 C21")
        rep.check("... only one undo step, REAPER's own", s.L("return history()").count("|") == 2)
        s.arrow("mcp", "C")
        s.shows("... another one opens it", OPEN_ALL)
        s.arrow("tcp", "C")
        first = s.sides("C")
        rep.check("a click in the track list", first in ("C10", "C20", "C21"), first)
        if first == "C10":
            s.stays("... small subtracks count as open", "A00 B00 C10")
            s.arrow("tcp", "C")
        s.shows("... closes it in the mixer", "A00 B00 C21")
        s.arrow("tcp", "C")
        s.shows("... and opens it again", OPEN_ALL)
        s.arrow("mcp", "B")
        s.shows("a stack inside a stack, from the mixer", "A00 B21 C00")
        s.arrow("mcp", "A")
        s.shows("... then the one around it", "A21 B21 C00")
        s.arrow("mcp", "A")
        s.shows("... which opens: the inner one stays closed", "A00 B21 C00")
        s.L('list("A",2)')
        s.shows("... closed in the track list", "A21 B21 C00")
        s.L('list("B",0)')
        s.shows("... the inner one opened while nobody sees it", "A21 B00 C00")
        s.L('list("A",0)')
        s.shows("... the outer one again", OPEN_ALL)
        s.calm()
        s.L('select_only("A","B","C") ' + MIXER_ACTION)
        s.shows("three selected ones closed in the mixer, one inside another", "A21 B21 C21")
        s.L(MIXER_ACTION)
        s.shows("... opened", OPEN_ALL)
        s.L('select_only("A","C") run("STACK_CLOSE")')
        s.shows("our command closes several", "A21 B00 C21")
        s.L('run("STACK_OPEN")')
        s.shows("our command opens several", OPEN_ALL)
        s.L('list("C",1)')
        s.stays("REAPER's middle state is open", "A00 B00 C10")
        s.L('select_only("C") ' + MIXER_ACTION)
        s.shows("... closed in the mixer", "A00 B00 C21")
        s.L(MIXER_ACTION)
        s.shows("... and opened", OPEN_ALL)
        # a new stack around two tracks, and one that is copied while it is closed
        s.L('select_only("solo") run("CREATE_STACK")')
        s.calm()
        s.L('select_only("C") run("STACK_CLOSE")')
        s.shows("(closed)", "C21")
        s.L('select_only("C") r.Main_OnCommand(40062,0)')
        s.calm()
        got = s.L(
            'local o={} for i=1,r.CountTracks(0) do if r.GetMediaTrackInfo_Value(T(i),"I_FOLDERDEPTH")==1 and T(i)~=track("C") then local v=math.floor(r.GetMediaTrackInfo_Value(T(i),"I_FOLDERCOMPACT"))..in_mixer(T(i)) if v~="00" then o[#o+1]=v end end end return table.concat(o," ")'
        )
        rep.check("the copy of a closed stack has equal sides", got in ("", "21"), got)
        # hidden mixer: nothing can be seen there, but what the list does arrives
        s.tree()
        s.L("r.Main_OnCommand(40078,0)")
        s.calm()
        s.L('list("A",2)')
        s.shows("the mixer is hidden: the track list closes", "A21 B00 C00")
        s.L('list("A",0)')
        s.shows("... and opens", OPEN_ALL)
        s.L("r.Main_OnCommand(40078,0)")
        s.stays("... the mixer comes back, nothing changes", OPEN_ALL)
        # an option of the mixer that hides the subtracks looks like a closed stack
        s.L(
            'r.SetMediaTrackInfo_Value(track("c1"),"B_SHOWINMIXER",0) r.TrackList_AdjustWindows(false)'
        )
        s.stays("a subtrack that is hidden in the mixer closes nothing", OPEN_ALL)
        s.L(
            'r.SetMediaTrackInfo_Value(track("c2"),"B_SHOWINMIXER",0) r.TrackList_AdjustWindows(false)'
        )
        s.stays("... nor when all of them are", OPEN_ALL)


def undo(rep):
    with lab_with_stacks(1) as r:
        s = Stage(rep, r)
        s.tree()
        s.L('open_all=function() for n in ("A B C"):gmatch("%S") do list(n,0) end end')
        back = lambda: s.L("r.Undo_DoUndo2(0)")
        again = lambda: s.L("r.Undo_DoRedo2(0)")
        # what the user does, how it is taken back: for both sides
        for side, act in (
            ("mixer", f'select_only("C") {MIXER_ACTION}'),
            ("track list", 'select_only("C") r.Main_OnCommand(1042,0) r.Main_OnCommand(1042,0)'),
        ):
            s.tree()
            s.L(PAN)
            s.L(act)
            s.shows(f"closed in the {side}", "A00 B00 C21")
            steps = s.L("return history()")
            s.calm()
            rep.check("... following makes no undo step", s.L("return history()") == steps, steps)
            s.L(PAN)
            s.calm()
            back()
            s.stays("... undo of the step after it: still closed", "A00 B00 C21")
            for _ in range(1 if side == "mixer" else 2):
                back()
            s.stays("... undo of the click: both open", OPEN_ALL)
            again()
            if side == "track list":
                s.stays("... redo, small subtracks", "A00 B00 C10")
                again()
            s.stays("... redo: both closed", "A00 B00 C21")
            again()
            s.stays("... redo of the step after it: still closed", "A00 B00 C21")
            s.L("r.Undo_DoUndo2(0)")
            s.calm()
            s.L('select_only("C") run("STACK_OPEN")')
            s.stays("... our command in the middle of the undo history", OPEN_ALL)
        # one click after the other, both sides mixed
        s.tree()
        s.L(PAN)
        s.arrow("mcp", "C")
        s.shows("(C closed)", "C21")
        s.arrow("mcp", "B")
        s.shows("(B closed)", "B21")
        s.arrow("mcp", "C")
        s.shows("(C open)", "C00")
        back()
        s.stays("three clicks, undo", "A00 B21 C21")
        back()
        s.stays("... undo", "A00 B00 C21")
        back()
        s.stays("... undo", OPEN_ALL)
        for want in ("A00 B00 C21", "A00 B21 C21", "A00 B21 C00"):
            again()
            s.stays("... redo", want)
        # the click after an undo
        back()
        s.stays("undo, then a click in the mixer", "A00 B21 C21")
        s.arrow("mcp", "B")
        s.shows("... counts", "A00 B00 C21")


def projects(rep):
    """opened files, project tabs"""
    with lab_with_stacks(2) as r:
        s = Stage(rep, r)
        s.tree()
        s.L('save("same")')
        text = open(r.dir + "/same.rpp").read()
        parts = re.split(r"(?=\n  <TRACK )", text)
        assert len(parts) == len(TREE) + 1

        def write(name, states):
            """a file in which the stacks have these states: {track: "list mixer"}"""
            out = parts[:]
            for i, (track, _) in enumerate(TREE):
                if track in states:
                    out[i + 1] = re.sub(
                        r"\n    BUSCOMP \d+ \d+",
                        f"\n    BUSCOMP {states[track]}",
                        out[i + 1],
                        count=1,
                    )
            open(f"{r.dir}/{name}.rpp", "w").write("".join(out))

        write("list", {"A": "2 0", "C": "0 1"})
        write("deep", {"A": "2 1", "B": "2 0"})
        s.L('open("list")')
        s.shows("an opened project: the track list counts", "A21 B00 C00")
        s.calm()
        v = s.L("return history()")
        rep.check("... it is not changed, no undo step", v == "0|nil|nil", v)
        s.L('open("list")')
        s.shows("... the same file once more", "A21 B00 C00")
        s.L("open('same')")
        s.stays("a project with two equal sides", OPEN_ALL)
        s.L(f'select_only("C") {MIXER_ACTION}')
        s.shows("... a click in it", "A00 B00 C21")
        s.L('open("list")')
        s.shows("... the first file again", "A21 B00 C00")
        v = s.L("return history()")
        rep.check("... not changed", v == "0|nil|nil", v)
        s.L('open("deep")')
        s.calm()
        s.L('list("A",0)')
        s.shows("a stack in a closed one: the track list counts too", "A00 B21 C00")
        # with a hidden mixer
        s.L('open("same") r.Main_OnCommand(40078,0)')
        s.calm()
        s.L('open("list")')
        s.calm()
        s.L("r.Main_OnCommand(40078,0)")
        s.shows("opened with a hidden mixer, which then comes", "A21 B00 C00")
        # tabs: only the one in front
        s.L('open("same") P1=r.EnumProjects(-1) r.Main_OnCommand(40859,0) P2=r.EnumProjects(-1)')
        s.tree()
        both = 'local function f(p) local o={} for i=0,r.CountTracks(p)-1 do local t=r.GetTrack(p,i) if r.GetMediaTrackInfo_Value(t,"I_FOLDERDEPTH")==1 then o[#o+1]=math.floor(r.GetMediaTrackInfo_Value(t,"I_FOLDERCOMPACT"))..in_mixer(t) end end return table.concat(o," ") end return f(P1).." | "..f(P2)'
        s.L('r.SetMediaTrackInfo_Value(r.GetTrack(P1,6),"I_FOLDERCOMPACT",2) list("A",2)')
        rep.until(
            "two tabs: only the one in front follows",
            lambda: s.L(both) == "00 00 20 | 21 00 00",
            lambda: s.L(both),
        )
        s.calm()
        v = s.L(both + '.." "..r.IsProjectDirty(P1)')
        rep.check("... the other one stays as it is", v == "00 00 20 | 21 00 00 0", v)
        s.L("r.SelectProjectInstance(P1)")
        rep.until(
            "... until it comes to the front",
            lambda: s.L(both) == "00 00 21 | 21 00 00",
            lambda: s.L(both),
        )
        s.L("r.SelectProjectInstance(P2) list('A',0)")
        s.shows("... and back", OPEN_ALL)


COUNTER = b"""desc:counter
options:gmem=reapertino_test
@init
gmem[0]+=1;
@sample
gmem[1]+=1;
"""


def harmless(rep):
    """what the user has set up stays: selection, places, undo, plug-ins, a recording"""
    with lab_with_stacks(3, files={"Effects/counter.jsfx": COUNTER}) as r:
        s = Stage(rep, r)
        s.tree()
        s.L('select_only("a1","solo") save("clean")')
        s.L('open("clean")')
        s.calm()
        s.L(PAN + PAN + "r.Undo_DoUndo2(0)")
        s.calm()
        before = s.L("return selected()..history()")
        rep.check("undo and redo are there", before == "a1 solo1|pan|pan", before)
        s.L('list("A",2)')
        s.shows("a stack closes while there is something to redo", "A21")
        after = s.L("return selected()..history()")
        rep.check("... selection, undo and redo stay", after == before, after)
        s.L('open("clean")')
        s.calm()
        s.L('list("A",2)')
        s.shows("closed by a script in a project without changes", "A21")
        v = s.L("return selected()..history()")
        rep.check("... the project counts as not changed", v == "a1 solo0|nil|nil", v)
        # REAPER notices that the text of a stack with a plug-in was written, and would make a step of
        # it with the next undo block, also with an empty one
        s.L(
            'step("plug-in",function() r.TrackFX_AddByName(track("C"),"ReaComp",false,-1) end)'
            + PAN
            + 'r.Undo_DoUndo2(0) select_only("C")'
        )
        s.calm()
        before = s.L("return history()")
        for name, want in (("STACK_CLOSE", "C21"), ("STACK_OPEN", "C00"), ("STACK_CLOSE", "C21")):
            s.L(f'run("{name}")')
            s.shows("a stack with a plug-in, our command", want)
            s.calm()
            rep.check(
                "... no undo step", s.L("return history()") == before, s.L("return history()")
            )
        s.L('run("STACK_OPEN") r.TrackFX_Delete(track("C"),0)')
        s.shows("(open)", "C00")
        # the text of a stack with everything in it
        s.L("""local t=track("C") r.TrackFX_AddByName(t,"JS:counter.jsfx",false,-1) r.TrackFX_AddByName(t,"ReaComp",false,-1) r.TrackFX_AddByName(t,"ReaEQ",false,-1)
          r.TrackFX_SetParam(t,1,0,.3) r.CreateTrackSend(track("A"),t) r.CreateTrackSend(t,track("solo"))
          for i=1,2 do local item=r.CreateNewMIDIItemInProj(t,i*4,i*4+4) r.MIDI_InsertNote(r.GetActiveTake(item),true,false,0,960,0,60,100) end
          select_only("C") r.Main_OnCommand(40406,0) r.GetSetMediaTrackInfo_String(t,"P_RAZOREDITS",'1 3 ""',true) r.GetSetMediaTrackInfo_String(t,"P_EXT:big",("x"):rep(2000000),true)
          r.TrackFX_Show(t,1,3) r.gmem_attach("reapertino_test")
          function text() local _,c=read_text(track("C"),"",false) return (c:gsub("(\\nBUSCOMP) %d+ %d+","%1")) end
          function things() local item=r.GetTrackMediaItem(track("C"),1) return table.concat({tostring(item),tostring(r.GetActiveTake(item)),tostring(r.GetTrackEnvelope(track("C"),0)),r.TrackFX_GetFXGUID(track("C"),2),tostring(r.TrackFX_GetFloatingWindow(track("C"),1)),select(2,r.GetSetMediaTrackInfo_String(track("C"),"P_RAZOREDITS","",false)),selected()}," ") end""")
        s.calm()
        # the first time a text is written back, also by Undo, REAPER adds a line with a default
        s.L('set_mixer("C",0)')
        s.L("r.OnPlayButton()")
        time.sleep(1)
        s.L("Text,Things,Inits,Samples=text(),things(),r.gmem_read(0),r.gmem_read(1)")
        s.L('list("C",2)')
        s.shows("a stack full of things closes while it plays", "C21")
        v = s.L(
            'return tostring(text()==Text).." "..tostring(things()==Things).." "..r.gmem_read(0)-Inits.." "..tostring(r.gmem_read(1)>Samples).." "..r.GetPlayState()'
        )
        rep.check(
            "... its text is the same, so are its regions, automation and windows, the plug-ins run on",
            v == "true true 0.0 true 1",
            v,
        )
        s.L('list("C",0)')
        s.shows("(open)", "C00")
        # automation that is being written, a recording
        s.L('r.SetTrackAutomationMode(track("C"),2) list("C",2)')
        s.stays("while automation may be written into the stack, the mixer waits", "C20")
        s.L("r.OnStopButton()")
        s.shows("... until it stops", "C21")
        s.L('r.SetTrackAutomationMode(track("C"),0) list("C",0)')
        s.shows("(open)", "C00")
        s.L(
            'local t=track("C") r.SetMediaTrackInfo_Value(t,"I_RECARM",1) r.SetMediaTrackInfo_Value(t,"I_RECMODE",1) r.SetEditCurPos(20,false,false) Items=r.CountTrackMediaItems(t) r.Main_OnCommand(1013,0)'
        )
        time.sleep(0.5)
        s.L('list("A",2) list("C",2)')
        s.stays("a recording: other stacks follow, the one that records waits", "A21 C20")
        rep.check(
            "... it goes on", s.L("return r.GetPlayState()") == "5", s.L("return r.GetPlayState()")
        )
        time.sleep(1)
        s.L("r.Main_OnCommand(40667,0)")
        s.shows("... the recording is over: this one too", "A21 C21")
        v = s.L(
            'local t=track("C") local n=r.CountTrackMediaItems(t)-Items local long=0 for i=0,r.CountTrackMediaItems(t)-1 do local item=r.GetTrackMediaItem(t,i) if r.GetMediaItemInfo_Value(item,"D_POSITION")>=20 then long=r.GetMediaItemInfo_Value(item,"D_LENGTH") end end return n.." "..tostring(long>1.4)'
        )
        rep.check("... with one long region", v == "1 true", v)
        s.L('r.SetMediaTrackInfo_Value(track("C"),"I_RECARM",0) list("A",0) list("C",0)')
        s.shows("(open)", OPEN_ALL)
        # the places
        s.L(
            'for i=1,40 do r.InsertTrackAtIndex(r.CountTracks(0),false) r.GetSetMediaTrackInfo_String(T(r.CountTracks(0)),"P_NAME","t"..i,true) end r.TrackList_AdjustWindows(false)'
        )
        s.calm()
        s.L('r.SetMixerScroll(track("t5"))')
        s.calm()
        left = "return (select(2,r.GetTrackName(r.GetMixerScroll())))"
        rep.check("the mixer starts with t5", s.L(left) == "t5", s.L(left))
        for v in (2, 0):
            s.L(f'list("A",{v})')
            s.shows("a stack at the left of the view changes", f"A{v}{v // 2}")
            s.calm()
            rep.check("... the mixer still starts with t5", s.L(left) == "t5", s.L(left))
        s.L('r.SetMixerScroll(track("c1"))')
        s.calm()
        s.L('list("C",2)')
        s.shows("the stack closes that the first strip is in", "C21")
        s.calm()
        rep.check("... the mixer starts with the stack", s.L(left) == "C", s.L(left))
        s.L('list("C",0) r.CSurf_OnScroll(0,-10000)')
        s.shows("(open)", "C00")
        s.L('r.CSurf_OnScroll(0,math.floor(r.GetMediaTrackInfo_Value(track("solo"),"I_TCPY")/8))')
        s.calm()
        y = lambda name: float(s.L(f'return r.GetMediaTrackInfo_Value(track("{name}"),"I_TCPY")'))
        was = y("solo")
        for _ in range(2):
            s.L(f'select_only("A") {MIXER_ACTION}')
            s.calm()
            rep.check(
                "the mixer changes a stack above the visible tracks: they stay in their place",
                abs(y("solo") - was) <= 8,
                (was, y("solo")),
            )
        s.shows("(open)", "A00")


def switch(rep):
    with lab_with_stacks(4) as r:
        s = Stage(rep, r)
        s.tree()
        rep.until("the entry in the menu has a tick", lambda: s.L(TICK) == "1", lambda: s.L(TICK))
        s.L(PAN)
        before = s.L("return history()")
        s.L('run("FOLLOW_STACKS")')
        s.calm()
        rep.check("switched off: no tick", s.L(TICK) == "0", s.L(TICK))
        rep.check("... no undo step", s.L("return history()") == before, s.L("return history()"))
        independent(s, "switched off")
        s.L('save("off")')
        restart(r)
        s = Stage(rep, r)
        s.L('open("off")')
        rep.until("after a restart: no tick", lambda: s.L(TICK) == "0", lambda: s.L(TICK))
        s.stays("... the sides stay different", "A20 C01")
        s.L('run("FOLLOW_STACKS")')
        s.shows("switched on again: the track list counts", "A21 C00")
        rep.check("... a tick", s.L(TICK) == "1", s.L(TICK))
        s.L(f'select_only("C") {MIXER_ACTION}')
        s.shows("... and the mixer is followed", "A21 C21")


def independent(s, what):
    s.tree()
    s.L(f'list("A",2) select_only("C") {MIXER_ACTION}')
    s.stays(f"{what}: both sides are on their own", "A20 C01")


def load(rep):
    """500 tracks: what the helper costs"""
    with lab_with_stacks(5) as r:
        s = Stage(rep, r)
        s.tree([(f"t{i}", 1 if i % 5 == 0 else -1 if i % 5 == 4 else 0) for i in range(500)])
        time.sleep(3)
        s.L(COUNT_READS)
        counts = lambda: s.L('local v=Reads.." "..Writes Reads,Writes=0,0 return v')
        time.sleep(3)
        v = counts()
        rep.check("nothing happens: no text of a track is read", v == "0 0", v)
        s.L(
            "for i=1,20 do r.SetOnlyTrackSelected(T(i*7)) end "
            + 'step("x",function() r.SetMediaTrackInfo_Value(T(9),"D_PAN",.3) end)'
        )
        s.calm()
        v = counts()
        rep.check("... nor after other changes", v == "0 0", v)
        s.L('list("t10",2)')
        s.shows("one of 100 stacks closes", "t1021")
        v = counts()
        rep.check("... one text is read and written", v == "1 1", v)
        v = s.L("""local M=dofile(r.GetResourcePath().."/Scripts/ReaPertino/reapertino_track_stacks.lua") M.look() local best=99
          for _=1,50 do local a=r.time_precise() M.look() best=math.min(best,r.time_precise()-a) end return best*1000""")
        print(f"  one look at 500 tracks in 100 stacks: {float(v):.3f} ms")
        rep.check("one look takes less than 0.5 ms", float(v) < 0.5, v)


def behind(rep):
    """the mixer lies behind the piano roll in the docker: the strips keep the width they had"""
    with lab_with_stacks(7) as r:
        s = Stage(rep, r)
        s.tree()
        s.L(
            'select_only("c1") local item=r.CreateNewMIDIItemInProj(track("c1"),0,4) r.SelectAllMediaItems(0,false) r.SetMediaItemSelected(item,true) r.Main_OnCommand(40153,0)'
        )
        time.sleep(1)
        s.L(
            'local h=r.MIDIEditor_GetActive() r.DockWindowAddEx(h,"midiedit","midiedit",true) r.DockWindowActivate(h)'
        )
        s.calm()
        hidden = s.L("return r.GetToggleCommandState(40078)")
        rep.check("the piano roll lies in front of the mixer", hidden == "0", hidden)
        s.L(COUNT_READS)
        for v in (2, 0, 2):
            s.L(f'list("A",{v})')
            s.shows("... the track list is followed", f"A{v}{v // 2}")
            time.sleep(1)
            v = int(s.L("local v=Reads Reads,Writes=0,0 return v"))
            rep.check("... without reading again and again", v <= 4, v)
        s.L("r.MIDIEditor_OnCommand(r.MIDIEditor_GetActive(),2)")
        s.L("if r.GetToggleCommandState(40078)==0 then r.Main_OnCommand(40078,0) end")
        s.stays("... the mixer comes to the front", "A21 B00 C00")


def bare(rep):
    """without the part that starts with REAPER nothing follows"""
    with lab_with_stacks(6, more=("--no-startup",)) as r:
        s = Stage(rep, r)
        independent(s, "without the start scripts")
        s.L('select_only("C") run("STACK_CLOSE")')
        s.stays("... also with our command", "A20 C21")
        s.L('select_only("C") run("STACK_OPEN")')
        s.stays("... which only changes the track list", "A20 C01")


ALL = {f.__name__: f for f in (clicks, undo, projects, harmless, switch, load, behind, bare)}

if __name__ == "__main__":
    names = sys.argv[1:] or list(ALL)
    rep = Report("track stacks " + " ".join(names))
    for name in names:
        ALL[name](rep)
    sys.exit(rep.end())
