"""Shared base of the sweep, the result tests and the sessions: projects in difficult states, a fast reset, and an exact comparison.

  from project import *
  with project_lab() as p:                     # a hidden REAPER with our scripts and keys (Dark 13), the states are built and saved
      p.load('locked')                         # back to a saved state in about a tenth of a second; Undo is empty after it
      a=p.snap(); p.run('SPLIT'); b=p.snap()   # everything about the project as text
      print(diff(a,b,'project'))               # [] = nothing changed. Parts: project, view, select, place, undo
      p.undo(); assert not diff(a,p.snap(),'project')

snap() is a dict of texts:
  project  tracks, regions, notes, automation, plug-ins, markers, tempo, cycle: what an Undo has to bring back
  view     heights, visible lanes, zoom, scroll position       select  selected tracks, regions, envelope, marquee
  (marquee and selected notes too; whether an automation point is selected still stands in project, in its line PT)
  place    playhead, playing or not                            undo    "name of the next undo|name of the next redo"
  level    volume, pan and mute of each track as heard at the playhead (its automation counts)"""

from common import *
from test_scripts import KIT

STATES = {
    # name: (what is special, Lua that makes it from the demo project)
    "nothing": (
        "nothing is selected",
        "r.SelectAllMediaItems(0,false) r.Main_OnCommand(40297,0) r.SetCursorContext(1,nil)",
    ),
    "one": (
        "one region is selected, the playhead is inside it",
        "sel(I(3,2)) tsel(3) r.SetEditCurPos2(0,16,false,false)",
    ),
    "several": (
        "regions of two tracks and an audio region are selected",
        "sel(I(3,1),I(3,2),I(5,1),I(12,1)) tsel(3,5,12) r.SetEditCurPos2(0,8,false,false)",
    ),
    "locked": (
        "the selected regions are locked, one between them is not",
        'r.SetMediaItemInfo_Value(I(3,1),"C_LOCK",1) r.SetMediaItemInfo_Value(I(12,1),"C_LOCK",1) sel(I(3,1),I(3,2),I(12,1)) tsel(3,12) r.SetEditCurPos2(0,8,false,false)',
    ),
    "takes": (
        "an audio region with three takes, fades and take automation",
        'local it=I(12,1) sel(it) tsel(12) local a=r.GetActiveTake(it) for i=1,2 do local t=r.AddTakeToMediaItem(it) r.SetMediaItemTake_Source(t,r.GetMediaItemTake_Source(a)) r.GetSetMediaItemTakeInfo_String(t,"P_NAME","Take "..(i+1),true) r.SetMediaItemTakeInfo_Value(t,"D_STARTOFFS",i*.25) end '
        'r.SetMediaItemInfo_Value(it,"D_FADEINLEN",.5) r.SetMediaItemInfo_Value(it,"D_FADEOUTLEN",.75) r.SetActiveTake(a) r.Main_OnCommand(40693,0) local e=r.GetTakeEnvelopeByName(a,"Volume") if e then r.InsertEnvelopePoint(e,1,.5,0,0,false,true) r.InsertEnvelopePoint(e,4,.8,0,0,false,true) r.Envelope_SortPoints(e) end r.SetEditCurPos2(0,5,false,false)',
    ),
    "hidden": (
        "track 4 is a closed stack, track 9 is hidden; both hold selected regions beside a visible one",
        'r.SetMediaTrackInfo_Value(T(4),"I_FOLDERCOMPACT",2) r.SetMediaTrackInfo_Value(T(9),"B_SHOWINTCP",0) r.SetMediaTrackInfo_Value(T(9),"B_SHOWINMIXER",0) r.TrackList_AdjustWindows(false) sel(I(5,1),I(9,1),I(3,1)) tsel(3) r.SetEditCurPos2(0,8,false,false)',
    ),
    "automation": (
        "volume curve on track 3 and an automation item on track 5, both visible; the fader of track 1 is not at 0 dB",
        'r.SetMediaTrackInfo_Value(T(1),"D_VOL",.45) for _,n in ipairs{3,5} do r.SetOnlyTrackSelected(T(n)) if not env(n,"Volume") then r.Main_OnCommand(40406,0) end end local e=env(3,"Volume") local m=r.GetEnvelopeScalingMode(e) for i,v in ipairs{.5,.9,.3,.7} do r.InsertEnvelopePoint(e,i*4,r.ScaleToEnvelopeMode(m,v),0,0,false,true) end r.Envelope_SortPoints(e) r.InsertAutomationItem(env(5,"Volume"),-1,8,6) '
        "r.SetCursorContext(1,nil) tsel(3,5) sel(I(3,2),I(5,1)) r.SetEditCurPos2(0,14,false,false)",
    ),
    "looped": (
        "a looped region, a MIDI region that is shorter than its notes, two regions that overlap",
        'r.SetMediaItemInfo_Value(I(3,1),"D_LENGTH",2) r.SetMediaItemInfo_Value(I(3,2),"B_LOOPSRC",1) r.SetMediaItemInfo_Value(I(3,2),"D_LENGTH",9) r.SetMediaItemInfo_Value(I(5,2),"D_POSITION",P(I(5,1))+L(I(5,1))-1) sel(I(3,1),I(3,2),I(5,1),I(5,2)) tsel(3,5) r.SetEditCurPos2(0,7,false,false)',
    ),
    "marquee": (
        "a marquee over three tracks; regions elsewhere are selected too",
        "rz({3,7,10},{4,7,10},{5,7,10}) sel(I(9,1)) tsel(3) r.SetEditCurPos2(0,8.5,false,false)",
    ),
    "grouped": (
        "two regions of different tracks are grouped, one of them is selected",
        "sel(I(3,1),I(5,1)) r.Main_OnCommand(40032,0) sel(I(3,1)) tsel(3) r.SetEditCurPos2(0,8,false,false)",
    ),
}
PLAYING = "playing"  # state "one" while it plays: load(PLAYING)
SNAP = r"""
local VIEW={SEL=1,TRACKHEIGHT=1,LANEHEIGHT=1,SHOWINMIX=1,VIS=1,LASTSEL=1,DEFSHAPE=0,FLOATPOS=1,FLOAT=1,WNDRECT=1,SHOW=1,DOCKED=1,CFGEDITVIEW=1,CFGEDIT=1,BUSCOMP=1,EVTFILTER=1,VELLANE=1,TREE=1}
function snap()
  local pr,vw,se={},{},{}
  local function chunk(name,t)
    local _,c=r.GetTrackStateChunk(t,"",false); local n,skip=0,false; local q,v=pr,vw; q[#q+1]="== "..name; v[#v+1]="== "..name
    for l in c:gmatch("[^\n]+") do local k=l:match("^%s*<?(%u[%u%d_]*)")
      local s=l:match("^%s*(.*)$")
      local ev=s:match("^e m?%d+ ") or s:match("^em %d+ "); if ev then se[#se+1]=name.." note "..s; s="E"..s:sub(2) end          -- a selected note is written as "e", the others as "E"
      if k=="SEL" or k=="AREASEL" then se[#se+1]=name.." "..s elseif VIEW[k]==1 then v[#v+1]=s else q[#q+1]=s end end
  end
  for i=0,r.CountTracks(0)-1 do local t=r.GetTrack(0,i); chunk("track "..(i+1),t)
    if r.IsTrackSelected(t) then se[#se+1]="track "..(i+1).." is selected" end          -- the text of a track has only the selection of its regions
    local _,z=r.GetSetMediaTrackInfo_String(t,"P_RAZOREDITS","",false); if z~="" then se[#se+1]="marquee "..(i+1).." "..z end end
  chunk("master",r.GetMasterTrack(0))
  local m=r.GetMasterTrack(0) pr[#pr+1]=string.format("output mute %d volume %.8g pan %.8g",r.GetMediaTrackInfo_Value(m,"B_MUTE"),r.GetMediaTrackInfo_Value(m,"D_VOL"),r.GetMediaTrackInfo_Value(m,"D_PAN"))          -- not in its text
  for i=-1,r.CountTracks(0)-1 do local t=i<0 and m or r.GetTrack(0,i)          -- the points of automation items belong to the project, not to the track
    for k=0,r.CountTrackEnvelopes(t)-1 do local e=r.GetTrackEnvelope(t,k) for a=0,r.CountAutomationItems(e)-1 do
      local o={} for n=0,r.CountEnvelopePointsEx(e,a|0x10000000)-1 do local _,at,v,shape=r.GetEnvelopePointEx(e,a|0x10000000,n) o[#o+1]=string.format("%.6f=%.6g/%d",at,v,shape) end
      pr[#pr+1]=string.format("automation item %d of line %d on track %d: ",a+1,k+1,i+1)..table.concat(o," ") end end end
  for i=0,r.CountProjectMarkers(0)-1 do local _,g,p,e,n,id,col=r.EnumProjectMarkers3(0,i); pr[#pr+1]=string.format("marker %s %.9f %.9f %s %d %d",tostring(g),p,e,n,id,col) end
  pr[#pr+1]="tempo "..string.format("%.9f %d/%d",r.CountTempoTimeSigMarkers(0)>0 and 0 or r.Master_GetTempo(),r.TimeMap_GetTimeSigAtTime(0,0))          -- without a tempo marker it is a setting of the project
  for i=0,r.CountTempoTimeSigMarkers(0)-1 do local _,at,bar,beat=r.GetTempoTimeSigMarker(0,i) pr[#pr+1]=string.format("tempo %.9f %d %.9f",at,bar,beat) end
  local a,b=r.GetSet_LoopTimeRange2(0,false,true,0,0,false); pr[#pr+1]=string.format("cycle %.9f %.9f %d",a,b,r.GetSetRepeatEx(0,-1))
  a,b=r.GetSet_LoopTimeRange2(0,false,false,0,0,false); se[#se+1]=string.format("range %.9f %.9f",a,b)
  se[#se+1]="envelope "..tostring(r.GetSelectedEnvelope(0)~=nil)
  a,b=r.GetSet_ArrangeView2(0,false,0,0,0,0); vw[#vw+1]=string.format("view %.4f %.4f",a,b)
  local lv={}; local c=r.GetCursorPosition()
  for i=0,r.CountTracks(0)-1 do local t=r.GetTrack(0,i); local o={}
    for _,k in ipairs{{"Volume","D_VOL"},{"Pan","D_PAN"},{"Mute","B_MUTE"}} do local e=r.GetTrackEnvelopeByName(t,k[1]); local x=r.GetMediaTrackInfo_Value(t,k[2])
      if e and select(2,r.GetSetEnvelopeInfo_String(e,"ACTIVE","",false))=="1" and r.GetGlobalAutomationOverride()~=6 then local v=r.ScaleFromEnvelopeMode(r.GetEnvelopeScalingMode(e),(select(2,r.Envelope_Evaluate(e,c,0,0)))); local trim=r.GetTrackAutomationMode(t)==0
        if k[2]=="D_VOL" then x=trim and x*v or v elseif k[2]=="D_PAN" then x=trim and math.max(-1,math.min(1,x-v)) or -v else x=(v<.5 or trim and x>0) and 1 or 0 end end          -- a pan line is positive to the left, a mute line is 1 when the track is heard; trim/read adds the line to the fader
      o[#o+1]=string.format("%.5f",x) end
    lv[#lv+1]=r.GetTrackGUID(t).." "..table.concat(o," ") end
  local S="\1"
  return table.concat({table.concat(pr,"\n"),table.concat(vw,"\n"),table.concat(se,"\n"),string.format("%.9f %d",c,r.GetPlayState()),tostring(r.Undo_CanUndo2(0)).."|"..tostring(r.Undo_CanRedo2(0)),table.concat(lv,"\n")},S)
end
"""
PARTS = ("project", "view", "select", "place", "undo", "level")


def diff(a, b, part="project", most=12):
    """what differs between two snapshots, as short lines: - before, + after"""
    import difflib

    if a[part] == b[part]:
        return []
    o = []
    head = ""
    for l in difflib.ndiff(a[part].split("\n"), b[part].split("\n")):
        if l[2:4] == "==":
            head = l[5:]
        if l[0] in "+-":
            o.append(f"{head}: {l[0]} {l[2:][:150]}")
    return o[:most] + ([f"... {len(o) - most} more"] if len(o) > most else [])


class Project:
    def __init__(s, r):
        s.r = r

    def lua(s, c, timeout=20):
        return s.r.lua(KIT + SNAP + c, timeout)

    def build(s, only=None):
        s.r.scene(mixer=False)
        s.lua('r.Main_SaveProjectEx(0,os.getenv("RP_OUT").."/demo.rpp",0)')
        for n, (_, c) in STATES.items():
            if only and n not in only:
                continue
            s._open("demo")
            s.lua(c + " r.UpdateArrange()")
            s.lua(f'r.Main_SaveProjectEx(0,os.getenv("RP_OUT").."/{n}.rpp",0)')

    def _open(s, n):
        s.lua(f"""r.OnStopButton() if r.MIDIEditor_GetActive() then r.MIDIEditor_OnCommand(r.MIDIEditor_GetActive(),2) end
          for _,k in ipairs{{"zoom","zoomed","nudge","solo"}} do r.SetExtState("ReaPertino",k,"",false) end r.Main_openProject("noprompt:"..os.getenv("RP_OUT").."/{n}.rpp") r.SetCursorContext(1,nil)""")

    def load(s, n):
        """a saved state. The razor areas and the selection come from the file, Undo and Redo are empty"""
        s._open("one" if n == PLAYING else n)
        if n == PLAYING:
            s.lua("r.OnPlayButton()")
        elif n == "marquee":
            s.lua("rz({3,7,10},{4,7,10},{5,7,10})")
        elif n == "automation":
            s.lua("r.TrackList_AdjustWindows(false)")

    def snap(s):
        return dict(zip(PARTS, s.lua("return snap()").split("\1")))

    def run(s, name):
        """one of our commands by its name, as its key does. Returns its time in ms"""
        return float(
            s.lua(f'local t=r.time_precise() run"{name.upper()}" return (r.time_precise()-t)*1000')
        )

    def undo(s):
        s.lua("r.Undo_DoUndo2(0)")

    def redo(s):
        s.lua("r.Undo_DoRedo2(0)")


import contextlib


@contextlib.contextmanager
def project_lab(offset=0, variant="dark13", only=None, **k):
    with lab(
        offset,
        files=files(variant),
        sws=True,
        ini={"undomaxmem": 256, "undomask": 0, **k.pop("ini", {})},
        **k,
    ) as r:
        r.close_about()
        p = Project(r)
        p.build(only)
        yield p


# the base tests itself: every state opens the same way twice, and Undo of a change gives it back
if __name__ == "__main__":
    rep = Report("project states")
    with project_lab() as p:
        for n in [*STATES, PLAYING]:
            t = time.time()
            p.load(n)
            t = time.time() - t
            a = p.snap()
            p.load(n)
            b = p.snap()
            for q in PARTS:
                if n == PLAYING and q in ("place", "view", "level"):
                    continue
                rep.check(f"{n}: opens the same way twice, {q}", a[q] == b[q], diff(a, b, q))
            p.lua(
                'r.Undo_BeginBlock() r.SetMediaTrackInfo_Value(T(1),"D_VOL",.2) r.SetMediaItemInfo_Value(I(3,1),"D_POSITION",40) r.Undo_EndBlock("test",-1)'
            )
            c = p.snap()
            rep.check(
                f"{n}: a change is seen", bool(diff(a, c)) and c["undo"] == "test|nil", c["undo"]
            )
            p.undo()
            d = p.snap()
            rep.check(f"{n}: Undo gives back everything", not diff(a, d), diff(a, d))
            rep.check(f"{n}: level back", not diff(a, d, "level"), diff(a, d, "level"))
            if "-v" in sys.argv:
                print(
                    f"  {n}: open {t:.2f} s, {len(a['project']) // 1024} kB, {a['select'].count(chr(10)) + 1} selection lines"
                )
    sys.exit(rep.end())
