#!/usr/bin/env python3
"""The exact result of the commands for cycle, markers, tracks, automation, views, piano roll and settings, also in awkward projects.

  test_results_tracks.py [cut|move|auto|lines|tracks|cycle|playhead|notes|pick|views|dialogs|undo|screensets|export|bare] [-v] [words of a name]      without a part: all, one after the other

Each case starts from a saved state of tests/project.py: (what, state, preparation, command, checks, name of the undo step or '', what may change).
  preparation  Lua. Behind " @ " stands what an Undo would take away again (marquee, playhead). " @@": REAPER gets time to see the changes up to there
  command      our command, with * in front the one of the piano roll; several with spaces between them (then only the last step is undone)
  may change   the numbers of the tracks before the command, + for new tracks, marker, tempo, cycle, master; "place" for the playhead. Everything else has to be equal, compared as text
With a name of a step (= in front: a name of REAPER's own): exactly that step, Undo gives back everything, Redo the result. Without: no step, and the Redo that waited is still there.
The demo project (120 bpm, a bar lasts 2 s): track 3 has regions at 6, 14 and 22 s, track 5 at 2, 10 and 18 s, each 6 s long; track 12 audio from 2 to 12 s; tracks 5 to 7 are the stack 4;
twelve notes per region, each 900 ticks behind the last one and 600 long; cycle 8 to 16 s, marker at 8 s, arrangement marker 16 to 24 s."""

from project import *
import re

HELP = r"""
function snap2() local o={} for x in (snap().."\1"):gmatch("(.-)\1") do o[#o+1]=x end return table.unpack(o) end
local function g(x) return (string.format("%.6g",math.abs(x)<1e-7 and 0 or x)) end
local function tk(t,i) return r.GetActiveTake(I(t,i)) end
local function TV(t,i,k,v) r.SetMediaItemTakeInfo_Value(tk(t,i),k,v) end
local function IV(t,i,k,v) r.SetMediaItemInfo_Value(I(t,i),k,v) end
-- regions of a track as "place+length", audio with @start in the file, *rate where they are not 0 and 1
local function pitch(t,i) return r.GetMediaItemTakeInfo_Value(tk(t,i),"D_PITCH") end
local function R(t) local o={} for i=1,r.CountTrackMediaItems(T(t)) do local k=tk(t,i) local s,q=k and not r.TakeIsMIDI(k) and r.GetMediaItemTakeInfo_Value(k,"D_STARTOFFS") or 0,k and r.GetMediaItemTakeInfo_Value(k,"D_PLAYRATE") or 1
  o[i]=g(P(I(t,i))).."+"..g(L(I(t,i)))..(math.abs(s)>1e-6 and "@"..g(s) or "")..(math.abs(q-1)>1e-9 and "*"..g(q) or "") end return table.concat(o," ") end
-- which notes sound on a track, looked at 32 times per second from a to b; by: the time that they were moved. A note that was cut in two sounds the same
local function heard(t,a,b,by) local list={} by=by or 0 for i=1,r.CountTrackMediaItems(T(t)) do local it=I(t,i) local k=r.GetActiveTake(it) local p,e=P(it),P(it)+L(it)
  local _,n=r.MIDI_CountEvts(k) local one=r.GetMediaItemInfo_Value(it,"B_LOOPSRC")>0 and r.MIDI_GetProjTimeFromPPQPos(k,r.MIDI_GetPPQPosFromProjQN(k,r.MIDI_GetProjQNFromPPQPos(k,0)+r.GetMediaSourceLength(r.GetMediaItemTake_Source(k))/r.GetMediaItemTakeInfo_Value(k,"D_PLAYRATE")))-r.MIDI_GetProjTimeFromPPQPos(k,0) or 0
  for q=0,n-1 do local _,_,m,x,y,_,h=r.MIDI_GetNote(k,q) x,y=r.MIDI_GetProjTimeFromPPQPos(k,x),r.MIDI_GetProjTimeFromPPQPos(k,y) if not m then for z=0,one>0 and 20 or 0 do local u,v=math.max(p,x+z*one),math.min(e,y+z*one) if v>u then list[#list+1]={u,v,math.floor(h)} end end end end end
  local o={} for i=0,math.floor((b-a)*32) do local c,w=a+by+(i+.5)/32,{} if c-by<b then for _,x in ipairs(list) do if x[1]<=c and c<x[2] then w[#w+1]=x[3] end end table.sort(w) if #w>0 then o[#o+1]=string.format("%.2f:",c-by)..table.concat(w,"+") end end end return table.concat(o," ") end
-- what an automation line does at the times from a to b, by: moved
local function curve(e,a,b,by) if type(e)=="number" then e=env(e,"Volume") end local o={} for i=0,40 do local _,v=r.Envelope_Evaluate(e,a+(b-a)*i/40+(by or 0),0,0) o[i+1]=string.format("%.4f",v) end return table.concat(o," ") end
local function pts(e,box) if type(e)=="number" then e=env(e,"Volume") end local o={} for i=0,r.CountEnvelopePointsEx(e,box or -1)-1 do local _,t=r.GetEnvelopePointEx(e,box or -1,i) o[#o+1]=g(t) end return table.concat(o," ") end
local function vol(e,t,v,shape) if type(e)=="number" then e=env(e,"Volume") end r.InsertEnvelopePoint(e,t,r.ScaleToEnvelopeMode(r.GetEnvelopeScalingMode(e),v),shape or 0,0,false,true) r.Envelope_SortPoints(e) end
local function marks() local o={} for i=0,r.CountProjectMarkers(0)-1 do local _,z,a,b,n=r.EnumProjectMarkers3(0,i) o[#o+1]=n.."@"..g(a)..(z and "-"..g(b) or "") end return table.concat(o," ") end
local function names() local o={} for i=1,r.CountTracks(0) do o[i]=select(2,r.GetTrackName(T(i))) end return table.concat(o,",") end
local function depths() local o={} for i=1,r.CountTracks(0) do o[i]=math.floor(r.GetTrackDepth(T(i))) end return table.concat(o) end
local function hid() local o={} for i=1,r.CountTracks(0) do if tv(i,"B_SHOWINTCP")==0 or tv(i,"B_SHOWINMIXER")==0 then o[#o+1]=i..(tv(i,"B_SHOWINTCP")==tv(i,"B_SHOWINMIXER") and "" or "half") end end return table.concat(o," ") end
-- everything a track has besides its regions and automation, without its ids
local function bare(t) local _,c=r.GetTrackStateChunk(T(t),"",false) local o,skip,d={},0,0 for l in c:gmatch("[^\n]+") do l=l:match("^%s*(.*)$") if skip==0 and (l:match("^<ITEM") or l:match("^<%u*ENV")) then skip=1
  elseif skip>0 then if l:match("^<") then skip=skip+1 elseif l==">" then skip=skip-1 end elseif not l:match("^SEL ") and not l:match("^TRACKID") and not l:match("^FXID") and not l:match("^LANEREC") and not l:match("^AUXRECV") then o[#o+1]=l end end return table.concat(o,"\n"):gsub("{[%x%-]+}","{}") end
local function level(t) for l in select(6,snap2()):gmatch("[^\n]+") do local q,x=l:match("^(%S+) (.*)$") if q==r.GetTrackGUID(T(t)) then return x end end end
local function touch(...) tsel(...) r.Main_OnCommand(40914,0) end
local function lo() local a,b=loc() return g(a).." "..g(b)..(r.GetSetRepeat(-1)==1 and " on" or " off") end
local function vw() local a,b=r.GetSet_ArrangeView2(0,false,0,0,0,0) return a,b end
local function V(a,b) r.GetSet_ArrangeView2(0,true,0,0,a,b) end
local function seen(a,b) local x,y=vw() if math.abs(x-a)>.06 or math.abs(y-b)>.06 then error("shows "..g(x).." to "..g(y)..", wanted "..a.." to "..b,0) end end
local function H() local ok,_,t,_,e=r.BR_Win32_GetWindowRect(r.BR_Win32_FindWindowEx(r.BR_Win32_HwndToString(r.GetMainHwnd()),"0","REAPERTrackListWindow","",true,false)) return math.abs(e-t) end          -- height of the window with the regions
local function tall(h) for i=1,r.CountTracks(0) do r.SetMediaTrackInfo_Value(T(i),"I_HEIGHTOVERRIDE",h) end r.TrackList_AdjustWindows(false) end
local function open(c) return r.MIDIEditor_GetActive() and r.GetToggleCommandStateEx(32060,c) or -1 end
local function P1(t) return (select(2,r.TrackFX_GetPreset(T(t),0,""))) end
local function me(...) for _,c in ipairs{...} do r.MIDIEditor_OnCommand(r.MIDIEditor_GetActive(),c) end end
-- the notes of the open region: * selected, m muted, start-end, c channel
local function N(k) k=k or mt() local o={} local _,n=r.MIDI_CountEvts(k) for i=0,n-1 do local _,s,m,a,b,c=r.MIDI_GetNote(k,i) o[i+1]=(s and "*" or "")..(m and "m" or "")..g(a).."-"..g(b)..(c>0 and "c"..math.floor(c) or "") end return table.concat(o," ") end
-- fills the open region with notes {start, end, pitch, selected, muted, channel}
local function put(...) local k=mt() local _,n=r.MIDI_CountEvts(k) for i=n-1,0,-1 do r.MIDI_DeleteNote(k,i) end for _,x in ipairs{...} do r.MIDI_InsertNote(k,x[4] or false,x[5] or false,x[1],x[2],x[6] or 0,x[3] or 60,90,true) end r.MIDI_Sort(k) end
local function edit(...) run"PIANO_ROLL_OPEN" me(40042,41003,41011) if ... then put(...) end end          -- piano roll with a straight grid of 1/16
local function bpm(t,v,a,b) r.SetTempoTimeSigMarker(0,-1,t,-1,-1,v,a or 0,b or 0,false) r.UpdateTimeline() end
-- an awkward project: bar -3 is the first one, from 8 s on 3/4 and 100 bpm: bars at 0 2 4 6 8 9.8 11.6 13.4 15.2 17 18.8 20.6 22.4
local function odd() bpm(0,120,4,4) bpm(8,100,3,4) r.SNM_SetIntConfigVar("projmeasoffs",-3) r.UpdateTimeline() setloc(8,15.2) end
local function cur_to(t) r.SetEditCurPos2(0,t,false,false) end
-- the mouse was at this time on this track when the right-click menu opened
local function screen_y(i) local y=tv(i,"I_TCPSCREENY") if y>0 then return y end local _,_,top=r.BR_Win32_GetWindowRect(r.BR_Win32_FindWindowEx(r.BR_Win32_HwndToString(r.GetMainHwnd()),"0","REAPERTrackListWindow","",true,false)) return top+tv(i,"I_TCPY") end          -- unknown before 7.54
local function at_mouse(t,tr) local x=0 while x<1919 and r.GetSet_ArrangeView2(0,false,x,x+1,0,0)<t do x=x+1 end r.SetExtState("ReaPertinoLive","Mouse",x.." "..(tr and math.floor(screen_y(tr)+20) or 160),false) end
"""
# group 1: tracks 3 and 5. Group 2: 2 leads the volume, 3 follows its mute, 11 shares the pan
GROUPED = (
    'local function join(t,what,n) r.GetSetTrackGroupMembership(T(t),what,1<<(n-1),1<<(n-1)) end join(3,"VOLUME_LEAD",1) join(5,"VOLUME_FOLLOW",1)'
    ' join(2,"VOLUME_LEAD",2) join(3,"MUTE_FOLLOW",2) join(11,"PAN_LEAD",2) '
)
# has(t): the file of the setting on a track and how many audio effects it has
NO_SETTINGS = """local at=r.GetResourcePath().."/FXChains" for _,n in ipairs{"/A","/C","/Deep/B"} do os.remove(at..n..".RfxChain") end
  has=function(t) return select(2,r.GetSetMediaTrackInfo_String(T(t),"P_EXT:reapertino_setting_file","",false))..":"..r.TrackFX_GetCount(T(t)) end """
SETTINGS = (
    NO_SETTINGS
    + """r.RecursiveCreateDirectory(at.."/Deep",0) local P=dofile(r.GetResourcePath().."/Scripts/ReaPertino/reapertino_plugins.lua") local x=T(11)
  for i=r.TrackFX_GetCount(x)-1,0,-1 do r.TrackFX_Delete(x,i) end
  for _,n in ipairs{"A","Deep/B","C"} do r.TrackFX_AddByName(x,"JS: utility/volume",false,-1) assert(P.save(x,n:match("%w$"))) if #n>1 then os.rename(at.."/B.RfxChain",at.."/Deep/B.RfxChain") end end
  for i=r.TrackFX_GetCount(T(3))-1,0,-1 do r.TrackFX_Delete(T(3),i) end """
)
# track 3 with ReaSynth, a volume plug-in and ReaEQ. line(): automation of a parameter, lines(): how many
# parameters of plug-ins have some. The automation is bypassed (6): REAPER would move the knobs a moment
# later, in the middle of a test at times, and has no undo step for that
AUTOMATED = (
    SETTINGS
    + """touch(3) r.SetGlobalAutomationOverride(6) for _,n in ipairs{"ReaSynth","JS: utility/volume","ReaEQ"} do r.TrackFX_AddByName(T(3),n,false,-1) end
  line=function(fx,p) local e=r.GetFXEnvelope(T(3),fx,p,true) for i=1,3 do r.InsertEnvelopePoint(e,i*2,i*.1,0,0,false,true) end r.Envelope_SortPoints(e) return e end
  lines=function() local n=0 for i=0,r.CountTrackEnvelopes(T(3))-1 do if select(2,r.Envelope_GetParentTrack(r.GetTrackEnvelope(T(3),i)))>=0 then n=n+1 end end return n end """
)
CASES = {}
CASES["cut"] = [
    (
        "Crop: selected regions end at the locators, the notes stay where they were, a region outside goes",
        "several",
        "local a,b=heard(3,8,16),heard(3,20,30)",
        "CROP",
        'eq(R(3),"8+4 14+2 22+6") eq(R(5),"10+6 18+6") eq(R(12),"8+4@6") eq(heard(3,0,20),a) eq(heard(3,20,30),b)',
        "Crop regions",
        "3 5 12",
    ),
    (
        "Crop with a marquee: only what lies under it, the selected region elsewhere stays",
        "marquee",
        "local a,b=heard(5,7,8),heard(5,10,30) @ rz({3,7,10},{5,7,10})",
        "CROP",
        'eq(R(3),"7+3 14+6 22+6") eq(R(5),"7+1 10+6 18+6") eq(heard(5,0,10),a) eq(heard(5,10,30),b) eq(R(9),"2+6 10+6 18+6")',
        "Crop regions",
        "3 5",
    ),
    ("Crop with nothing selected", "nothing", "", "CROP", "", "", ""),
    (
        "Crop leaves locked regions",
        "locked",
        "",
        "CROP",
        'eq(R(3),"6+6 14+2 22+6") eq(R(12),"2+10")',
        "Crop regions",
        "3",
    ),
    (
        "Crop: the regions lie between the locators already",
        "one",
        "setloc(14,20)",
        "CROP",
        "",
        "",
        "",
    ),
    ("Crop with a marquee over an empty place", "one", "@ rz({3,12.5,13.5})", "CROP", "", "", ""),
    (
        "Crop: only locked regions",
        "locked",
        "sel(I(3,1),I(12,1))",
        "CROP SPLIT_LOCATORS",
        "",
        "",
        "",
    ),
    (
        "Crop: all takes of a region, the volume line of a take stays with the sound",
        "takes",
        'local e=r.GetTakeEnvelopeByName(tk(12,1),"Volume") r.DeleteEnvelopePointRange(e,-1,99) vol(e,0,1) vol(e,4,.5) vol(e,9,.8) local a=curve(e,6,9.9)',
        "CROP",
        'eq(R(12),"8+4@6") local o={} for i=0,2 do o[#o+1]=g(r.GetMediaItemTakeInfo_Value(r.GetTake(I(12,1),i),"D_STARTOFFS")) end eq(table.concat(o," "),"6 6.25 6.5") local e=r.GetTakeEnvelopeByName(tk(12,1),"Volume") eq(curve(e,0,3.9),a)',
        "Crop regions",
        "12",
    ),
    (
        "Crop: a slower region keeps its sound in place",
        "one",
        'TV(12,1,"D_PLAYRATE",.5) IV(12,1,"D_LENGTH",20) sel(I(12,1))',
        "CROP",
        'eq(R(12),"8+8@3*0.5")',
        "Crop regions",
        "12",
    ),
    (
        "Crop: a looped region goes on where it was",
        "looped",
        'sel(I(3,2)) setloc(16,22) local a=heard(3,16,22) if a=="" then error("test") end',
        "CROP",
        "eq(P(I(3,2)),16) eq(L(I(3,2)),6) sel(I(3,2)) eq(heard(3,16,22),a)",
        "Crop regions",
        "3",
    ),
    (
        "Split at locators: four places, notes and sound stay",
        "several",
        "local a=heard(3,0,30)",
        "SPLIT_LOCATORS",
        'eq(R(3),"6+2 8+4 14+2 16+4 22+6") eq(R(5),"2+6 10+6 18+6") eq(R(12),"2+6 8+4@6") eq(heard(3,0,30),a)',
        "Split at locators",
        "3 12",
    ),
    (
        "Split at locators with a marquee: its tracks, not the selected region",
        "marquee",
        "local a=heard(3,0,30) @ rz({3,7,10},{5,7,10})",
        "SPLIT_LOCATORS",
        'eq(R(3),"6+1 7+3 10+2 14+6 22+6") eq(R(5),"2+5 7+1 10+6 18+6") eq(heard(3,0,30),a)',
        "Split at locators",
        "3 5",
    ),
    ("Split at locators with nothing selected", "nothing", "", "SPLIT_LOCATORS", "", "", ""),
    (
        "Split at locators leaves locked regions",
        "locked",
        "",
        "SPLIT_LOCATORS",
        'eq(R(3),"6+6 14+2 16+4 22+6") eq(R(12),"2+10")',
        "Split at locators",
        "3",
    ),
    (
        "Split at locators that cross no selected region",
        "one",
        "setloc(20.5,21.5)",
        "SPLIT_LOCATORS",
        "",
        "",
        "",
    ),
    (
        "Split at locators with a marquee over an empty place",
        "one",
        "@ rz({3,12.5,13.5})",
        "SPLIT_LOCATORS",
        "",
        "",
        "",
    ),
    (
        "Split at locators with a marquee from edge to edge of a region",
        "one",
        "@ rz({3,14,20})",
        "SPLIT_LOCATORS",
        "",
        "",
        "",
    ),
    (
        "Cut section: what lies between goes, the rest moves up, on all tracks, with markers and tempo",
        "nothing",
        'bpm(20,100) local a,b=heard(3,0,8),heard(3,8,24,8) r.AddProjectMarker2(0,false,18,0,"B",-1,0) @ r.SetEditCurPos(20,false,false)',
        "CUT_SECTION",
        'eq(R(3),"6+2 8+4 14.4+7.2") eq(heard(3,0,99),a.." "..b) eq(R(12),"2+6") eq(R(8),"0+6 8+6.4") eq(marks(),"Chorus@8-16.8 B@10") local _,t,_,_,v=r.GetTempoTimeSigMarker(0,r.CountTempoTimeSigMarkers(0)-1) eq(t,12) eq(v,100) eq(lo(),"8 16 on")',
        "Cut section between locators",
        "1 2 3 5 6 7 8 9 10 11 12 marker tempo",
    ),
    (
        "Cut section takes the automation along",
        "automation",
        'r.GetSet_LoopTimeRange2(0,true,true,5,7,false) local a,b=curve(3,0,4.9),curve(3,7.1,20) local n=r.CountAutomationItems(env(5,"Volume"))',
        "CUT_SECTION",
        'eq(curve(3,0,4.9),a) eq(curve(3,7.1,20,-2),b) eq(r.GetSetAutomationItemInfo(env(5,"Volume"),0,"D_POSITION",0,false),6) eq(r.GetSetAutomationItemInfo(env(5,"Volume"),0,"D_LENGTH",0,false),6)',
        "Cut section between locators",
        "1 2 3 5 6 7 8 9 10 11 12 marker",
    ),
    (
        "Cut section without a range between the locators",
        "one",
        "r.GetSet_LoopTimeRange2(0,true,true,0,0,false)",
        "CUT_SECTION INSERT_SILENCE CROP SPLIT_LOCATORS STRETCH_TO_LOCATORS",
        "",
        "",
        "",
    ),
    (
        "Cut section and insert silence behind the end of the project",
        "one",
        "r.GetSet_LoopTimeRange2(0,true,true,200,210,false)",
        "CUT_SECTION INSERT_SILENCE",
        "",
        "",
        "",
    ),
    (
        "Cut section where only a marker comes after it",
        "one",
        'r.GetSet_LoopTimeRange2(0,true,true,200,210,false) r.AddProjectMarker(0,false,215,0,"End",9)',
        "CUT_SECTION",
        'eq(marks():match("End@%d+"),"End@205")',
        "Cut section between locators",
        "marker",
    ),
    (
        "Insert silence where only automation comes after it",
        "automation",
        "vol(3,215,.5) r.GetSet_LoopTimeRange2(0,true,true,200,210,false)",
        "INSERT_SILENCE",
        'eq(pts(3):match("%S+$"),"225")',
        "Insert silence between locators",
        "3 5",
    ),
    (
        "Insert silence: all from the left locator on moves by the length, regions there are split",
        "nothing",
        "local a,b=heard(3,0,8),heard(3,8,30) @ r.SetEditCurPos(20,false,false)",
        "INSERT_SILENCE",
        'eq(R(3),"6+2 16+4 22+6 30+6") eq(heard(3,0,8),a) eq(heard(3,8,16),"") eq(heard(3,8,30,8),b) eq(R(12),"2+6 16+4@6") eq(marks(),"Verse@16 Chorus@24-32") eq(lo(),"8 16 on")',
        "Insert silence between locators",
        "1 2 3 5 6 7 8 9 10 11 12 marker",
    ),
    (
        "Insert silence takes the automation along",
        "automation",
        "r.GetSet_LoopTimeRange2(0,true,true,5,7,false) local a,b=curve(3,0,4.9),curve(3,5.1,20)",
        "INSERT_SILENCE",
        'eq(curve(3,0,4.9),a) eq(curve(3,5.1,20,2),b) eq(r.GetSetAutomationItemInfo(env(5,"Volume"),0,"D_POSITION",0,false),10)',
        "Insert silence between locators",
        "1 2 3 5 6 7 8 9 10 11 12 marker",
    ),
    (
        "Stretch to locators: one region gets place and length, the sound its rate",
        "one",
        "sel(I(12,1)) setloc(8,13)",
        "STRETCH_TO_LOCATORS",
        'eq(R(12),"8+5*2")',
        "Time stretch regions to locators",
        "12",
    ),
    (
        "Stretch to locators: the notes of a MIDI region too",
        "one",
        "setloc(12,24)",
        "STRETCH_TO_LOCATORS",
        'eq(R(3),"6+6 12+12*0.5 22+6") local k=tk(3,2) local x,y=r.MIDI_GetProjTimeFromPPQPos(k,0),r.MIDI_GetProjTimeFromPPQPos(k,900) eq(x,12) eq(y,12.9375)',
        "Time stretch regions to locators",
        "3",
    ),
    (
        "Stretch to locators leaves locked regions",
        "locked",
        "",
        "STRETCH_TO_LOCATORS",
        'eq(R(3),"6+6 8+8*0.75 22+6") eq(R(12),"2+10")',
        "Time stretch regions to locators",
        "3",
    ),
    (
        "Flatten a closed stack: only the stack track goes, its tracks keep everything",
        "hidden",
        "touch(4)",
        "FLATTEN_STACK",
        'eq(names(),"Doing Science,Massive 808 Bass,Chill Vocal Sequences,Kick In,Snare Top,Overheads,Plucked Nylon Guitar,Square Blip Lead,Strings Legato,Choir,Lead Vocal") eq(depths(),"00000000000") for i=4,6 do if tv(i,"I_TCPH")<20 then error("track "..i.." stays small") end end',
        "Flatten stack",
        "4 7",
    ),
    (
        "Flatten a stack that holds a region of its own: the track stays, the region too",
        "one",
        'r.SetMediaItemInfo_Value(r.AddMediaItemToTrack(T(4)),"D_LENGTH",3) touch(4)',
        "FLATTEN_STACK",
        'eq(depths(),"000000000000") eq(R(4),"0+3")',
        "Flatten stack",
        "4 7",
    ),
    (
        "Flatten the outer of two stacks: the inner one stays a stack",
        "one",
        'r.InsertTrackAtIndex(3,false) r.SetMediaTrackInfo_Value(T(4),"I_FOLDERDEPTH",1) r.SetMediaTrackInfo_Value(T(8),"I_FOLDERDEPTH",-2) touch(4)',
        "FLATTEN_STACK",
        'eq(depths(),"000011100000") eq(select(2,r.GetTrackName(T(4))),"Drum Stack")',
        "Flatten stack",
        "4 8",
    ),
    (
        "Flatten two stacks at once",
        "one",
        'r.InsertTrackAtIndex(3,false) r.SetMediaTrackInfo_Value(T(4),"I_FOLDERDEPTH",1) r.SetMediaTrackInfo_Value(T(8),"I_FOLDERDEPTH",-2) touch(4,5)',
        "FLATTEN_STACK",
        'eq(depths(),"00000000000")',
        "Flatten stack",
        "4 5 8",
    ),
    ("Flatten: a track without a stack around it", "one", "", "FLATTEN_STACK", "", "", ""),
    (
        "Delete Marker at the click: the last one before it, not the one behind, not the arrangement marker",
        "one",
        'r.AddProjectMarker2(0,false,12,0,"B",-1,0) r.AddProjectMarker2(0,false,20,0,"C",-1,0) at_mouse(18)',
        "MARKER_DELETE_HERE",
        'eq(marks(),"Verse@8 Chorus@16-24 C@20")',
        "Delete marker",
        "marker",
    ),
    (
        "Delete Marker in front of the first one",
        "one",
        "at_mouse(7)",
        "MARKER_DELETE_HERE",
        "",
        "",
        "",
    ),
]
CASES["move"] = [
    (
        "Transpose up: all selected regions, one semitone",
        "several",
        "",
        "TRANSPOSE_UP",
        "for _,x in ipairs{{3,1},{3,2},{5,1},{12,1}} do eq(pitch(x[1],x[2]),1) end eq(pitch(3,3),0)",
        "Transpose regions",
        "3 5 12",
    ),
    (
        "Transpose down, on top of what is there",
        "one",
        'TV(3,2,"D_PITCH",2.5)',
        "TRANSPOSE_DOWN",
        "eq(pitch(3,2),1.5)",
        "Transpose regions",
        "3",
    ),
    (
        "Transpose an octave up",
        "one",
        "",
        "TRANSPOSE_OCTAVE_UP",
        "eq(pitch(3,2),12)",
        "Transpose regions",
        "3",
    ),
    (
        "Transpose an octave down",
        "one",
        "",
        "TRANSPOSE_OCTAVE_DOWN",
        "eq(pitch(3,2),-12)",
        "Transpose regions",
        "3",
    ),
    (
        "Reverse: the sound backwards",
        "several",
        "",
        "REVERSE",
        'eq(tostring(select(4,r.PCM_Source_GetSectionInfo(r.GetMediaItemTake_Source(r.GetActiveTake(I(12,1)))))),"true")',
        "Reverse regions",
        "12",
    ),
    ("Reverse leaves locked regions", "locked", "", "REVERSE", "", "", ""),
    (
        "Transpose leaves locked regions",
        "locked",
        "",
        "TRANSPOSE_UP",
        'eq(pitch(3,1).." "..pitch(3,2).." "..pitch(12,1),"0.0 1.0 0.0")',
        "Transpose regions",
        "3",
    ),
    ("Transpose: only locked regions", "locked", "sel(I(3,1),I(12,1))", "TRANSPOSE_UP", "", "", ""),
    (
        "Transpose: only the take that is heard",
        "takes",
        'r.SetActiveTake(r.GetTake(I(12,1),1)) r.MarkTrackItemsDirty(T(12),I(12,1)) r.Undo_OnStateChange("take")',
        "TRANSPOSE_UP",
        'for i=0,2 do eq(r.GetMediaItemTakeInfo_Value(r.GetTake(I(12,1),i),"D_PITCH"),i==1 and 1 or 0) end',
        "Transpose regions",
        "12",
    ),
    (
        "Transpose: a grouped region goes along",
        "grouped",
        "",
        "TRANSPOSE_UP",
        'eq(pitch(3,1).." "..pitch(5,1),"1.0 1.0")',
        "Transpose regions",
        "3 5",
    ),
    (
        "Transpose with a marquee, not by key: the selected region, the marquee stays",
        "marquee",
        "@ rz({3,7,10})",
        "TRANSPOSE_UP",
        'eq(pitch(9,1),1) eq(rs(),"3:7+10")',
        "Transpose regions",
        "9",
    ),
    ("Transpose with nothing selected", "nothing", "", "TRANSPOSE_UP", "", "", ""),
    (
        "Region start to the playhead: what is heard behind it stays in place",
        "several",
        "sel(I(3,1),I(12,1)) local a=heard(3,9,30) @ r.SetEditCurPos(9,false,false)",
        "START_TO_PLAYHEAD",
        'eq(R(3),"9+3 14+6 22+6") eq(R(12),"9+3@7") eq(heard(3,0,30),a)',
        "Region start to playhead",
        "3 12",
    ),
    (
        "Region start to a playhead in front of it: the region grows, the notes stay",
        "one",
        'sel(I(3,2)) local a=heard(3,0,30) IV(3,2,"B_LOOPSRC",0) @ r.SetEditCurPos(13,false,false)',
        "START_TO_PLAYHEAD",
        'eq(R(3),"6+6 13+7 22+6") eq(heard(3,0,30),a)',
        "Region start to playhead",
        "3",
    ),
    (
        "Region start: a region that ends before the playhead does not hold up the others",
        "several",
        "sel(I(3,1),I(5,1),I(12,1)) @ r.SetEditCurPos(9,false,false)",
        "START_TO_PLAYHEAD",
        'eq(R(3),"9+3 14+6 22+6") eq(R(5),"2+6 10+6 18+6") eq(R(12),"9+3@7") eq(r.CountSelectedMediaItems(0),3)',
        "Region start to playhead",
        "3 12",
    ),
    (
        "Region end: a region that begins behind the playhead does not hold up the others",
        "several",
        "sel(I(3,1),I(3,2),I(5,1),I(12,1)) @ r.SetEditCurPos(9,false,false)",
        "END_TO_PLAYHEAD",
        'eq(R(3),"6+3 14+6 22+6") eq(R(5),"2+7 10+6 18+6") eq(R(12),"2+7") eq(r.CountSelectedMediaItems(0),4)',
        "Region end to playhead",
        "3 5 12",
    ),
    (
        "Region end: locked ones stay, the others do it",
        "locked",
        "@ r.SetEditCurPos(9,false,false) sel(I(3,1),I(5,1),I(12,1))",
        "END_TO_PLAYHEAD",
        'eq(R(3),"6+6 14+6 22+6") eq(R(5),"2+7 10+6 18+6") eq(R(12),"2+10")',
        "Region end to playhead",
        "5",
    ),
    (
        "Region end: a grouped region that cannot does not hold up the selected one",
        "grouped",
        'IV(5,1,"D_POSITION",1) IV(5,1,"D_LENGTH",4) @ r.SetEditCurPos(7,false,false)',
        "START_TO_PLAYHEAD",
        'eq(R(3),"7+5 14+6 22+6") eq(R(5),"1+4 10+6 18+6") eq(ts(1156),1)',
        "Region start to playhead",
        "3",
    ),
    (
        "Region end to playhead: grouped regions together",
        "grouped",
        "@ r.SetEditCurPos(7,false,false)",
        "END_TO_PLAYHEAD",
        'eq(R(3),"6+1 14+6 22+6") eq(R(5),"2+5 10+6 18+6")',
        "Region end to playhead",
        "3 5",
    ),
    (
        "Region start: takes and their volume line stay with the sound",
        "takes",
        'local e=r.GetTakeEnvelopeByName(tk(12,1),"Volume") r.DeleteEnvelopePointRange(e,-1,99) vol(e,0,1) vol(e,4,.5) vol(e,9,.8) local a=curve(e,3,9.9)',
        "START_TO_PLAYHEAD",
        'local o={} for i=0,2 do o[#o+1]=g(r.GetMediaItemTakeInfo_Value(r.GetTake(I(12,1),i),"D_STARTOFFS")) end eq(table.concat(o," "),"3 3.25 3.5") eq(R(12),"5+7@3") eq(curve(r.GetTakeEnvelopeByName(tk(12,1),"Volume"),0,6.9),a)',
        "Region start to playhead",
        "12",
    ),
    (
        "Region start of a region with rate 0.5",
        "one",
        'TV(12,1,"D_PLAYRATE",.5) IV(12,1,"D_LENGTH",20) sel(I(12,1)) @ r.SetEditCurPos(8,false,false)',
        "START_TO_PLAYHEAD",
        'eq(R(12),"8+14@3*0.5")',
        "Region start to playhead",
        "12",
    ),
    (
        "Region start and end, not by key, while there is a marquee: the marquee stays",
        "marquee",
        'sel(I(9,1),I(3,1),I(3,3)) IV(3,3,"C_LOCK",1) @ rz({3,7,10}) r.SetEditCurPos(7,false,false)',
        "START_TO_PLAYHEAD",
        'eq(rs(),"3:7+10") eq(R(3),"7+5 14+6 22+6") eq(R(9),"7+1 10+6 18+6")',
        "Region start to playhead",
        "3 9",
    ),
    (
        "Region start and end with the playhead exactly there",
        "one",
        "@ r.SetEditCurPos(14,false,false)",
        "START_TO_PLAYHEAD",
        "",
        "",
        "",
    ),
    (
        "Region end to playhead with the playhead exactly there",
        "one",
        "@ r.SetEditCurPos(20,false,false)",
        "END_TO_PLAYHEAD",
        "",
        "",
        "",
    ),
    (
        "Region start and end with nothing selected",
        "nothing",
        "",
        "START_TO_PLAYHEAD END_TO_PLAYHEAD TO_PLAYHEAD",
        "",
        "",
        "",
    ),
    (
        "Move to the playhead: the first region goes there, the others keep their distance",
        "several",
        "@ r.SetEditCurPos(5,false,false)",
        "TO_PLAYHEAD",
        'eq(R(3),"9+6 17+6 22+6") eq(R(5),"5+6 10+6 18+6") eq(R(12),"5+10")',
        "Move region to playhead",
        "3 5 12",
    ),
    (
        "Move to the playhead at the start of the project",
        "one",
        "@ r.SetEditCurPos(0,false,false)",
        "TO_PLAYHEAD",
        'eq(R(3),"0+6 6+6 22+6")',
        "Move region to playhead",
        "3",
    ),
    (
        "Move to the playhead: locked regions stay, the free one goes",
        "locked",
        "@ r.SetEditCurPos(40,false,false)",
        "TO_PLAYHEAD",
        'eq(R(3),"6+6 22+6 40+6") eq(R(12),"2+10") eq(r.CountSelectedMediaItems(0),3)',
        "Move region to playhead",
        "3",
    ),
]
ALLT = "1 2 3 4 5 6 7 8 9 10 11 12 master"
AUTO_PAN = (
    'tsel(3) r.Main_OnCommand(40407,0) vol(env(3,"Pan"),0,-.6) vol(env(3,"Pan"),20,.2) tsel(3,5)'
)
CASES["auto"] = [
    *(
        (
            f"{n} for all tracks, also hidden ones and the output",
            "hidden",
            "r.SetTrackAutomationMode(T(9),3)",
            f"AUTOMATION_{n.upper()}_ALL",
            f'for i=1,12 do eq(r.GetTrackAutomationMode(T(i)),{m},"track "..i) end eq(r.GetTrackAutomationMode(r.GetMasterTrack(0)),{m}) eq(r.GetGlobalAutomationOverride(),-1)',
            f"Set all tracks to automation {n.lower()}",
            ALLT if m != 1 else ALLT.replace(" 3", ""),
        )
        for n, m in (("Read", 1), ("Touch", 2), ("Latch", 4))
    ),
    (
        "Off for all tracks: the curves are bypassed, every track stays as loud and where it is, the modes stay",
        "automation",
        AUTO_PAN + " W=level(3)..level(5)..level(1)",
        "AUTOMATION_OFF_ALL",
        'eq(r.GetGlobalAutomationOverride(),6) eq(level(3)..level(5)..level(1),W) eq(tv(1,"D_VOL"),.45) if tv(3,"D_VOL")>.9 then error("test") end',
        "Set all tracks to automation off",
        "3 5 master",
    ),
    (
        "... in trim/read too, where the curve comes on top of the fader",
        "automation",
        'for _,i in ipairs{3,5} do r.SetTrackAutomationMode(T(i),0) r.SetMediaTrackInfo_Value(T(i),"D_VOL",.5) end W=level(3)..level(5)',
        "AUTOMATION_OFF_ALL",
        "eq(level(3)..level(5),W)",
        "Set all tracks to automation off",
        "3 5 master",
    ),
    (
        "... and Read ends that: the curves count, the faders are where they were",
        "automation",
        AUTO_PAN
        + ' for i=1,12 do r.SetTrackAutomationMode(T(i),1) end r.SetTrackAutomationMode(r.GetMasterTrack(0),1) W=level(3)..level(5)..level(1) Q=tv(3,"D_VOL").." "..tv(3,"D_PAN").." "..tv(5,"D_VOL") run"AUTOMATION_OFF_ALL" r.SetEditCurPos(3,false,false) r.SetEditCurPos(14,false,false)',
        "AUTOMATION_READ_ALL",
        'eq(r.GetGlobalAutomationOverride(),-1) eq(level(3)..level(5)..level(1),W) eq(tv(3,"D_VOL").." "..tv(3,"D_PAN").." "..tv(5,"D_VOL"),Q)',
        "Set all tracks to automation read",
        "3 5 master",
    ),
    (
        "... Off twice: nothing new, and Read still finds the faders",
        "automation",
        'Q=tv(3,"D_VOL") run"AUTOMATION_OFF_ALL"',
        "AUTOMATION_OFF_ALL",
        'run"AUTOMATION_READ_ALL" eq(tv(3,"D_VOL"),Q)',
        "",
        "",
    ),
    (
        "... Off again after the bypass was ended in another way: Read still finds the first faders",
        "automation",
        'r.SetMediaTrackInfo_Value(T(3),"D_VOL",.8) Q=tv(3,"D_VOL") run"AUTOMATION_OFF_ALL" r.SetGlobalAutomationOverride(-1) run"AUTOMATION_OFF_ALL"',
        "AUTOMATION_READ_ALL",
        'eq(tv(3,"D_VOL"),Q) eq(r.GetGlobalAutomationOverride(),-1)',
        "Set all tracks to automation read",
        "?",
    ),
    (
        "A track duplicated while all automation is off keeps its level when Read comes back",
        "automation",
        'touch(3) W=level(3) run"AUTOMATION_OFF_ALL" run"DUPLICATE_TRACK"',
        "AUTOMATION_READ_ALL",
        "eq(level(4),W)",
        "Set all tracks to automation read",
        "?",
    ),
    (
        "Off/Read of the selected tracks: the first one decides for all",
        "one",
        "r.SetTrackAutomationMode(T(3),1) r.SetTrackAutomationMode(T(8),4) tsel(3,8)",
        "AUTOMATION_OFF_READ",
        "eq(r.GetTrackAutomationMode(T(3)),0) eq(r.GetTrackAutomationMode(T(8)),0)",
        "Toggle automation off/read",
        "3 8",
    ),
    (
        "... and back to Read",
        "one",
        "r.SetTrackAutomationMode(T(3),0) r.SetTrackAutomationMode(T(8),4) tsel(3,8)",
        "AUTOMATION_OFF_READ",
        "eq(r.GetTrackAutomationMode(T(3)),1) eq(r.GetTrackAutomationMode(T(8)),1)",
        "Toggle automation off/read",
        "3 8",
    ),
    (
        "Latch/Read",
        "one",
        "r.SetTrackAutomationMode(T(3),2)",
        "AUTOMATION_LATCH_READ",
        "eq(r.GetTrackAutomationMode(T(3)),4)",
        "Toggle automation latch/read",
        "3",
    ),
    (
        "Latch/Read back",
        "one",
        "r.SetTrackAutomationMode(T(3),4)",
        "AUTOMATION_LATCH_READ",
        "eq(r.GetTrackAutomationMode(T(3)),1)",
        "Toggle automation latch/read",
        "3",
    ),
    (
        "Off/Read and Latch/Read without a track",
        "one",
        "tsel()",
        "AUTOMATION_OFF_READ AUTOMATION_LATCH_READ",
        "",
        "",
        "",
    ),
]
CASES["lines"] = [
    (
        "A hides all lanes, the curves stay",
        "automation",
        "local a=curve(3,0,20)",
        "AUTOMATION_VIEW",
        'for _,i in ipairs{3,5} do eq(vis(env(i,"Volume")),"0") end eq(curve(3,0,20),a)',
        "Show/hide automation",
        "",
    ),
    (
        "A hides a line with a single point: its level is on the fader",
        "one",
        'tsel(3) r.Main_OnCommand(40406,0) vol(env(3,"Volume"),0,.25)',
        "AUTOMATION_VIEW",
        'eq(vis(env(3,"Volume")),"0") near(tv(3,"D_VOL"),.25,1e-4)',
        "Show/hide automation",
        "3",
    ),
    (
        "A shows the used lanes of all tracks, and the volume of a selected track without any",
        "automation",
        "r.Main_OnCommand(41150,0) tsel(8)",
        "AUTOMATION_VIEW",
        'eq(vis(env(3,"Volume"))..vis(env(5,"Volume"))..vis(env(8,"Volume")),"111") eq(trk(),"8") local e=env(8,"Volume") eq(r.ScaleFromEnvelopeMode(r.GetEnvelopeScalingMode(e),select(2,r.Envelope_Evaluate(e,5,0,0)))*tv(8,"D_VOL")/(r.GetTrackAutomationMode(T(8))>0 and tv(8,"D_VOL") or 1),.8) eq(env(1,"Volume")==nil,true)',
        "Show/hide automation",
        "8",
    ),
    (
        "A for two selected tracks: both stay selected",
        "one",
        "tsel(3,8)",
        "AUTOMATION_VIEW",
        'eq(vis(env(3,"Volume"))..vis(env(8,"Volume")),"11") eq(trk(),"3 8")',
        "Show/hide automation",
        "3 8",
    ),
    (
        "A shows the automation also while the tempo track is open, and leaves that alone",
        "one",
        'bpm(0,120) bpm(24,120) r.Main_OnCommand(41046,0) if ts(41046)~=1 then error("test") end',
        "AUTOMATION_VIEW",
        'eq(env(3,"Volume") and vis(env(3,"Volume")),"1") eq(ts(41046),1)',
        "Show/hide automation",
        "3",
    ),
    (
        "... and hides it again",
        "automation",
        "bpm(0,120) bpm(24,120) r.Main_OnCommand(41046,0)",
        "AUTOMATION_VIEW",
        'eq(vis(env(3,"Volume"))..vis(env(5,"Volume")),"00") eq(ts(41046),1)',
        "Show/hide automation",
        "?",
    ),
    (
        "A and cycle without anything to show: no step",
        "nothing",
        "tsel()",
        "AUTOMATION_VIEW AUTOMATION_CYCLE",
        "",
        "",
        "",
    ),
    (
        "... a single line that is shown already",
        "automation",
        "tsel(3)",
        "AUTOMATION_CYCLE",
        'eq(vis(env(3,"Volume")),"1")',
        "",
        "",
    ),
    (
        "A shows lines again that are there",
        "automation",
        "r.Main_OnCommand(41150,0)",
        "AUTOMATION_VIEW",
        'eq(vis(env(3,"Volume"))..vis(env(5,"Volume")),"11")',
        "Show/hide automation",
        "",
    ),
    (
        "Cycle through the used lines: one lane per track, round and round",
        "automation",
        'r.SetOnlyTrackSelected(T(3)) r.Main_OnCommand(40407,0) vol(env(3,"Pan"),4,1) r.Main_OnCommand(40867,0) function V() local o="" for i=0,r.CountTrackEnvelopes(T(3))-1 do o=o..vis(r.GetTrackEnvelope(T(3),i)) end return o end for i=0,2 do r.GetSetEnvelopeInfo_String(r.GetTrackEnvelope(T(3),i),"VISIBLE",i==0 and "1" or "0",true) end eq(V(),"100","test") tsel(3)',
        "AUTOMATION_CYCLE AUTOMATION_CYCLE AUTOMATION_CYCLE AUTOMATION_CYCLE",
        'eq(V(),"010") eq(vis(env(5,"Volume")),"1")',
        "Cycle through used automation",
        "",
    ),
    ("Cycle: a track without automation", "one", "", "AUTOMATION_CYCLE", "", "", ""),
    (
        'Cycle: a line that is switched off is not used, as after "duplicate settings"',
        "automation",
        'tsel(3) r.Main_OnCommand(40407,0) vol(env(3,"Pan"),4,1) r.GetSetEnvelopeInfo_String(env(3,"Pan"),"ACTIVE","0",true) r.GetSetEnvelopeInfo_String(env(3,"Pan"),"VISIBLE","0",true)',
        "AUTOMATION_CYCLE",
        'eq(vis(env(3,"Volume"))..vis(env(3,"Pan")),"10")',
        "",
        "",
    ),
    (
        "Delete all automation: also hidden lines and automation items, only of the selected tracks, the level stays",
        "automation",
        'r.GetSetEnvelopeInfo_String(env(3,"Volume"),"VISIBLE","0",true) tsel(3) r.InsertAutomationItem(env(3,"Volume"),-1,9,3) local a=curve(3,14,14)',
        "AUTOMATION_DEL_ALL",
        'eq(pts(3),"0") eq(r.CountAutomationItems(env(3,"Volume")),0) eq(curve(3,14,14),a) eq(curve(3,0,30),a) eq(r.CountAutomationItems(env(5,"Volume")),1) eq(r.GetSelectedEnvelope(0)==nil,true)',
        "Delete automation on selected tracks",
        "3",
    ),
    (
        "Delete visible automation: a hidden line stays",
        "automation",
        'tsel(3) r.Main_OnCommand(40407,0) vol(env(3,"Pan"),4,1) r.GetSetEnvelopeInfo_String(env(3,"Volume"),"VISIBLE","0",true) W=curve(3,0,20)',
        "AUTOMATION_DEL_VISIBLE",
        'eq(curve(3,0,20),W) eq(pts(3),"0 4 8 12 16") eq(r.CountEnvelopePoints(env(3,"Pan")),1)',
        "Delete automation on selected tracks",
        "3",
    ),
    (
        "Delete automation: the keys stay with the regions, or with the line that was selected",
        "automation",
        'r.GetSetEnvelopeInfo_String(env(5,"Volume"),"VISIBLE","1",true) tsel(5) r.SetCursorContext(1,nil)',
        "AUTOMATION_DEL_ALL",
        "eq(r.GetCursorContext2(true),1) eq(r.GetSelectedEnvelope(0)==nil,true)",
        "Delete automation on selected tracks",
        "5",
    ),
    (
        "... with a line selected before",
        "automation",
        'tsel(5) r.SetCursorContext(2,env(3,"Volume"))',
        "AUTOMATION_DEL_ALL",
        'eq(r.GetCursorContext2(true),2) eq(r.GetSelectedEnvelope(0)==env(3,"Volume"),true)',
        "Delete automation on selected tracks",
        "5",
    ),
    (
        "Duplicate settings: the keys stay with the regions",
        "automation",
        "touch(5) r.SetCursorContext(1,nil)",
        "DUPLICATE_TRACK",
        "eq(r.GetCursorContext2(true),1) eq(r.GetSelectedEnvelope(0)==nil,true)",
        "New track with duplicate settings",
        "+ 11",
    ),
    (
        "Delete automation again, only the first point of REAPER is left: nothing happens",
        "automation",
        'tsel(3) run"AUTOMATION_DEL_ALL" @ tsel(1,3)',
        "AUTOMATION_DEL_ALL AUTOMATION_DEL_VISIBLE",
        'eq(pts(3),"0")',
        "",
        "",
    ),
    (
        "Delete automation without any",
        "one",
        "",
        "AUTOMATION_DEL_ALL AUTOMATION_DEL_VISIBLE",
        "",
        "",
        "",
    ),
    (
        "One point at region borders: on the line as it was, only at the selected regions, only on visible lines",
        "automation",
        'tsel(3) r.Main_OnCommand(40407,0) vol(env(3,"Pan"),4,1) r.GetSetEnvelopeInfo_String(env(3,"Pan"),"VISIBLE","0",true) W=curve(3,0,30)',
        "BORDER_POINT_1",
        'eq(pts(3),"0 4 8 12 14 16 20") eq(pts(env(3,"Pan")),"0 4") eq(curve(3,0,30),W) eq(pts(5),"0 2") eq(pts(5,0),"8 14")',
        "Automation points at region borders",
        "3 5",
    ),
    (
        "Two points at region borders: 5 ms apart, outside the region",
        "automation",
        "W=curve(3,0,30)",
        "BORDER_POINT_2",
        'eq(pts(3),"0 4 8 12 13.995 14 16 20 20.005") eq(curve(3,0,30),W) eq(pts(5),"0 1.995 2") eq(pts(5,0),"8 8.005 14")',
        "Automation points at region borders",
        "3 5",
    ),
    (
        "One point at every region border: all regions of the selected tracks, not the selected region elsewhere",
        "automation",
        "tsel(3) sel(I(5,1)) W=curve(3,0,30)",
        "BORDER_POINT_1_EVERY",
        'eq(pts(3),"0 4 6 8 12 14 16 20 22 28") eq(curve(3,0,30),W) eq(pts(5),"0")',
        "Automation points at region borders",
        "3",
    ),
    (
        "Two points at every region border, a region at the start of the project",
        "automation",
        'tsel(3) IV(3,1,"D_POSITION",0)',
        "BORDER_POINT_2_EVERY",
        'eq(pts(3),"0 4 6 6.005 8 12 13.995 14 16 20 20.005 21.995 22 28 28.005")',
        "Automation points at region borders",
        "3",
    ),
    (
        "Points that are there already: nothing new",
        "automation",
        'sel(I(3,2)) for _,t in ipairs{14,20} do r.InsertEnvelopePoint(env(3,"Volume"),t,.4,0,0,false,true) end r.Envelope_SortPoints(env(3,"Volume"))',
        "BORDER_POINT_1",
        "",
        "",
        "",
    ),
    (
        "Points at borders of a line that holds its values: it still does",
        "automation",
        'local e=env(3,"Volume") r.DeleteEnvelopePointRange(e,-1,99) for i,v in ipairs{.5,.9,.3,.7} do vol(e,i*4-4,v,1) end W=curve(3,0,30) sel(I(3,1),I(3,2))',
        "BORDER_POINT_1",
        'eq(curve(3,0,30),W) eq(pts(3),"0 4 6 8 12 14 20")',
        "Automation points at region borders",
        "3",
    ),
    (
        "Points at borders inside an automation item: the line sounds as before",
        "automation",
        'local e=env(5,"Volume") r.DeleteEnvelopePointRange(e,-1,99) vol(e,0,.9) vol(e,20,.2) for _,t in ipairs{8,9.5,13} do r.InsertEnvelopePointEx(e,0,t,r.ScaleToEnvelopeMode(r.GetEnvelopeScalingMode(e),t/20),0,0,false,true) end r.Envelope_SortPointsEx(e,0) W=curve(5,0,30) sel(I(5,2))',
        "BORDER_POINT_1",
        'eq(curve(5,0,30),W) eq(pts(5),"0 16 20") eq(pts(5,0),"8 8 9.5 10 13 14")',
        "Automation points at region borders",
        "5",
    ),
    (
        "Points at borders: no line is visible",
        "one",
        "",
        "BORDER_POINT_1 BORDER_POINT_2_EVERY",
        "",
        "",
        "",
    ),
    *(
        (
            f"Points at borders, {n}: a hint tells why nothing happens",
            state,
            f'{prep}r.SetExtState("ReaPertinoLive","Tip","",false)',
            "BORDER_POINT_1",
            'if r.GetExtState("ReaPertinoLive","Tip")=="" then error("no hint",0) end',
            "",
            "",
        )
        for n, state, prep in (
            ("no region is selected", "automation", "sel() "),
            ("no line is visible", "one", ""),
        )
    ),
]
KEYS_IN = 'eq(tv({0},"I_RECINPUT"),4096|63<<5) eq(tv({0},"I_RECMON"),1) eq(tv({0},"I_RECMODE"),0) eq(tv({0},"I_RECARM"),1) eq(tv({0},"B_AUTO_RECARM"),1) eq(r.GetTrackColor(T({0}))&0xFFFFFF,r.ColorToNative(58,166,85))'
CASES["tracks"] = [
    (
        "New audio track: below the selected one, with the next free number, blue, not armed, alone selected",
        "one",
        'r.GetSetMediaTrackInfo_String(T(8),"P_NAME","Audio 7",true) r.GetSetMediaTrackInfo_String(T(9),"P_NAME","Audio 12b",true) touch(2)',
        "NEW_AUDIO",
        'eq(names():match("^[^,]+,[^,]+,([^,]+),Chill"),"Audio 8") eq(trk(),"3") eq(r.GetTrackColor(T(3))&0xFFFFFF,r.ColorToNative(52,120,212)) eq(tv(3,"I_RECARM")..tv(3,"I_RECMON")..tv(3,"D_VOL"),"0.00.01.0") eq(r.CountTrackMediaItems(T(3)),0) eq(r.TrackFX_GetCount(T(3)),0) eq(seltxt(),"4:14.0")',
        "New audio track",
        "+",
    ),
    (
        "New audio track inside a stack: the stack keeps its other tracks",
        "one",
        "touch(5)",
        "NEW_AUDIO",
        'eq(depths(),"0000111100000") eq(select(2,r.GetTrackName(T(6))),"Audio 1")',
        "New audio track",
        "+",
    ),
    (
        "New audio track: below the selected track, also when another one was touched last",
        "one",
        "@ touch(8) tsel(2)",
        "NEW_AUDIO",
        'eq(select(2,r.GetTrackName(T(3))),"Audio 1") eq(trk(),"3")',
        "New audio track",
        "+",
    ),
    (
        "New audio track in an empty project",
        "one",
        "while T(1) do r.DeleteTrack(T(1)) end for i=1,11 do r.InsertTrackAtIndex(0,false) end while T(12) do r.DeleteTrack(T(12)) end tsel()",
        "NEW_AUDIO",
        "eq(r.CountTracks(0),12)",
        "New audio track",
        "+",
    ),
    (
        "New software instrument track: ready to play, the Library opens",
        "one",
        "touch(3)",
        "NEW_INST",
        'eq(names():match("Sequences,([^,]+),Drum"),"Inst 1") eq(trk(),"4") ' + KEYS_IN.format(4),
        "New software instrument track",
        "+",
    ),
    (
        "New external MIDI track",
        "one",
        "touch(12)",
        "NEW_MIDI",
        'eq(names():match("Vocal,([^,]+)$"),"Inst 1") eq(trk(),"13") ' + KEYS_IN.format(13),
        "New external MIDI track",
        "+",
    ),
    (
        "Duplicate settings: plug-ins, sends, colour, volume and all switches, no regions; only the new track is selected",
        "one",
        'r.SetMediaTrackInfo_Value(T(3),"B_PHASE",1) r.SetMediaTrackInfo_Value(T(3),"I_RECMON",1) B=bare(3) touch(3)',
        "DUPLICATE_TRACK",
        'eq(bare(4),B) eq(r.GetTrackNumSends(T(4),0),r.GetTrackNumSends(T(3),0)) eq(r.GetTrackSendInfo_Value(T(4),0,0,"P_DESTTRACK"),T(12)) eq(r.CountTrackMediaItems(T(4)),0) eq(trk(),"4")',
        "New track with duplicate settings",
        "+ 11",
    ),
    (
        "Duplicate settings: the level at the playhead of an automated track, without the automation",
        "automation",
        'r.GetSetMediaTrackInfo_String(T(3),"P_NAME","x",true) touch(3) r.Main_OnCommand(40407,0) local e=env(3,"Pan") vol(e,0,-.5) vol(e,20,.5) W=level(3)',
        "DUPLICATE_TRACK",
        'eq(level(4),W) for i=0,r.CountTrackEnvelopes(T(4))-1 do local e=r.GetTrackEnvelope(T(4),i) eq(vis(e)..select(2,r.GetSetEnvelopeInfo_String(e,"ACTIVE","",false))..r.CountAutomationItems(e),"000") if r.CountEnvelopePoints(e)>1 then error("points") end end',
        "New track with duplicate settings",
        "+ 11",
    ),
    (
        "... of one with an automation item, trim/read: the item of the first track stays",
        "automation",
        'touch(5) local e=env(5,"Volume") for i,t in ipairs{8,9.5,13} do r.InsertEnvelopePointEx(e,0,t,r.ScaleToEnvelopeMode(r.GetEnvelopeScalingMode(e),i*.2),0,0,false,true) end r.Envelope_SortPointsEx(e,0) r.SetEditCurPos(13,false,false) W=curve(5,0,30) V=r.ScaleFromEnvelopeMode(r.GetEnvelopeScalingMode(e),(select(2,r.Envelope_Evaluate(e,13,0,0))))*tv(5,"D_VOL")',
        "DUPLICATE_TRACK",
        'eq(curve(5,0,30),W) eq(r.CountAutomationItems(env(5,"Volume")),1) eq(tv(6,"D_VOL"),V) eq(r.CountTrackMediaItems(T(5)),3)',
        "New track with duplicate settings",
        "+ 11",
    ),
    ("Duplicate settings without a selected track", "one", "tsel()", "DUPLICATE_TRACK", "", "", ""),
    (
        "Input monitoring: the first selected track decides",
        "one",
        'r.SetMediaTrackInfo_Value(T(3),"I_RECMON",2) r.SetMediaTrackInfo_Value(T(5),"I_RECMON",0) r.SetMediaTrackInfo_Value(T(8),"I_RECMON",1) tsel(3,5,8)',
        "MONITOR",
        'eq(tv(3,"I_RECMON")..tv(5,"I_RECMON")..tv(8,"I_RECMON"),"0.00.00.0")',
        "Toggle input monitoring",
        "3 8",
    ),
    (
        "Input monitoring on",
        "one",
        'r.SetMediaTrackInfo_Value(T(3),"I_RECMON",0) r.SetMediaTrackInfo_Value(T(5),"I_RECMON",0) tsel(3,5)',
        "MONITOR",
        'eq(tv(3,"I_RECMON")..tv(5,"I_RECMON"),"1.01.0")',
        "Toggle input monitoring",
        "3 5",
    ),
    ("Input monitoring without a track", "one", "tsel()", "MONITOR", "", "", ""),
    (
        "Clear solo: also on hidden tracks, mute stays",
        "hidden",
        'r.SetMediaTrackInfo_Value(T(2),"I_SOLO",2) r.SetMediaTrackInfo_Value(T(9),"I_SOLO",1)',
        "SOLO_RECALL",
        'eq(solos(),"") eq(tv(2,"B_MUTE"),1)',
        "Clear/recall solo",
        "2 9",
    ),
    (
        "Recall solo: the same tracks, each with its kind of solo, after others were added",
        "one",
        'r.SetMediaTrackInfo_Value(T(2),"I_SOLO",2) r.SetMediaTrackInfo_Value(T(5),"I_SOLO",1) run"SOLO_RECALL" r.InsertTrackAtIndex(0,false)',
        "SOLO_RECALL",
        'eq(solos(),"3 6") eq(tv(3,"I_SOLO"),2) eq(tv(6,"I_SOLO"),1)',
        "Clear/recall solo",
        "3 6",
    ),
    ("Recall solo without one before", "one", "", "SOLO_RECALL", "", "", ""),
    (
        "Solo the tracks of the selected regions, no other",
        "several",
        'r.SetMediaTrackInfo_Value(T(8),"I_SOLO",1) r.SetMediaTrackInfo_Value(T(5),"I_SOLO",1)',
        "SOLO_SELECTED",
        'eq(solos(),"3 5 12") for _,i in ipairs{3,12} do eq(tv(i,"I_SOLO"),2) end',
        "Solo tracks of selected regions",
        "3 8 12",
    ),
    (
        "... again: solo off",
        "several",
        'for _,i in ipairs{3,5,12} do r.SetMediaTrackInfo_Value(T(i),"I_SOLO",2) end',
        "SOLO_SELECTED",
        'eq(solos(),"")',
        "Solo tracks of selected regions",
        "3 5 12",
    ),
    (
        "Solo of selected regions, none selected and no solo",
        "nothing",
        "",
        "SOLO_SELECTED",
        "",
        "",
        "",
    ),
    (
        "Close and open a stack: from one of its tracks, the others too, no step",
        "one",
        "tsel(6)",
        "STACK_CLOSE",
        'eq(tv(4,"I_FOLDERCOMPACT"),2)',
        "",
        "",
    ),
    ("Open a stack", "hidden", "tsel(4)", "STACK_OPEN", 'eq(tv(4,"I_FOLDERCOMPACT"),0)', "", ""),
    ("Close a stack: a track without one", "one", "tsel(3)", "STACK_CLOSE", "", "", ""),
    (
        "Hide tracks: list and mixer, the next visible one gets selected",
        "one",
        "touch(2,3)",
        "HIDE_TRACKS",
        'eq(hid(),"2 3") eq(trk(),"4")',
        "Hide tracks",
        "",
    ),
    (
        "Hide the track of a closed stack: the selection does not go to a track inside it",
        "hidden",
        "touch(4)",
        "HIDE_TRACKS",
        'eq(trk(),"8")',
        "Hide tracks",
        "",
    ),
    (
        "Hide the last tracks: the one above",
        "one",
        "touch(11,12)",
        "HIDE_TRACKS",
        'eq(hid(),"11 12") eq(trk(),"10")',
        "Hide tracks",
        "",
    ),
    (
        "Hide tracks: the regions on them are not selected any more",
        "several",
        "touch(5)",
        "HIDE_TRACKS",
        'eq(hid(),"5") eq(seltxt(),"3:6.0 3:14.0 12:2.0")',
        "Hide tracks",
        "",
    ),
    ("Hide without a selected track", "one", "tsel()", "HIDE_TRACKS", 'eq(hid(),"")', "", ""),
    (
        "H shows what was hidden with the key, not what is hidden otherwise",
        "hidden",
        'touch(2,3) run"HIDE_TRACKS"',
        "HIDE_VIEW",
        'eq(hid(),"9")',
        "Hide tracks",
        "",
    ),
    (
        "H once more hides them",
        "one",
        'touch(2,3) run"HIDE_TRACKS" run"HIDE_VIEW"',
        "HIDE_VIEW",
        'eq(hid(),"2 3")',
        "Hide tracks",
        "",
    ),
    ("H without hidden tracks", "one", "", "HIDE_VIEW", "", "", ""),
    (
        "Unhide all: also those hidden otherwise, and H has nothing left to hide",
        "hidden",
        'touch(2) run"HIDE_TRACKS" r.SetMediaTrackInfo_Value(T(6),"B_SHOWINMIXER",0)',
        "UNHIDE_ALL HIDE_VIEW",
        'eq(hid(),"")',
        "Hide tracks",
        "",
    ),
    ("Unhide all with nothing hidden", "one", "", "UNHIDE_ALL", "", "", ""),
    (
        "Hide group 2: its leaders and followers, whatever they share, the others stay",
        "one",
        GROUPED + "touch(2)",
        "HIDE_GROUP_2",
        'eq(hid(),"2 3 11") eq(trk(),"4")',
        "Hide tracks",
        "",
    ),
    (
        "... once more shows them",
        "one",
        GROUPED + 'run"HIDE_GROUP_2"',
        "HIDE_GROUP_2",
        'eq(hid(),"")',
        "Hide tracks",
        "",
    ),
    (
        "... a part of the group is hidden already: first all of them go",
        "one",
        GROUPED + 'touch(3) run"HIDE_TRACKS"',
        "HIDE_GROUP_2",
        'eq(hid(),"2 3 11")',
        "Hide tracks",
        "",
    ),
    (
        "Two hidden groups: showing one leaves the other hidden, a track of both appears",
        "one",
        GROUPED + 'run"HIDE_GROUP_2" run"HIDE_GROUP_1"',
        "HIDE_GROUP_1",
        'eq(hid(),"2 11")',
        "Hide tracks",
        "",
    ),
    (
        "H shows a hidden group",
        "one",
        GROUPED + 'run"HIDE_GROUP_2"',
        "HIDE_VIEW",
        'eq(hid(),"")',
        "Hide tracks",
        "",
    ),
    (
        "... after H has shown the group: the key hides it again",
        "one",
        GROUPED + 'run"HIDE_GROUP_2" run"HIDE_VIEW"',
        "HIDE_GROUP_2",
        'eq(hid(),"2 3 11")',
        "Hide tracks",
        "",
    ),
    (
        "... a group that REAPER's track manager has hidden: the key shows it",
        "one",
        GROUPED
        + 'for _,i in ipairs{2,3,11} do r.SetMediaTrackInfo_Value(T(i),"B_SHOWINTCP",0) end',
        "HIDE_GROUP_2",
        'eq(hid(),"")',
        "Hide tracks",
        "",
    ),
    ("Hide a group without tracks", "one", GROUPED, "HIDE_GROUP_9", 'eq(hid(),"")', "", ""),
    # three settings: Deep/B, A, C. Menus have folders first
    (
        "Next channel strip setting: without one the first of the menu",
        "one",
        SETTINGS + "touch(3)",
        "SETTING_NEXT",
        'eq(has(3),"Deep/B.RfxChain:2")',
        "Channel strip setting B",
        "3",
    ),
    (
        "... the next one",
        "one",
        SETTINGS + 'touch(3) run"SETTING_NEXT"',
        "SETTING_NEXT",
        'eq(has(3),"A.RfxChain:1")',
        "Channel strip setting A",
        "3",
    ),
    (
        "... behind the last one comes the first",
        "one",
        SETTINGS + 'touch(3) run"SETTING_PREV"',
        "SETTING_NEXT",
        'eq(has(3),"Deep/B.RfxChain:2")',
        "Channel strip setting B",
        "3",
    ),
    (
        "Previous channel strip setting: without one the last",
        "one",
        SETTINGS + "touch(3)",
        "SETTING_PREV",
        'eq(has(3),"C.RfxChain:3")',
        "Channel strip setting C",
        "3",
    ),
    (
        "Previous channel strip setting: volume and sends stay, the instrument too",
        "one",
        SETTINGS
        + 'touch(3) r.TrackFX_AddByName(T(3),"ReaSynth",false,-1) r.SetMediaTrackInfo_Value(T(3),"D_VOL",.5)',
        "SETTING_PREV",
        'eq(tv(3,"D_VOL"),.5) eq(r.TrackFX_GetInstrument(T(3)),0) eq(r.TrackFX_GetCount(T(3)),4)',
        "Channel strip setting C",
        "3",
    ),
    *(
        (
            f"Next channel strip setting, {what}: {'a hint' if hint == 'true' else 'no hint'}",
            "one",
            AUTOMATED + prep + ' r.SetExtState("ReaPertinoLive","Tip","",false)',
            command,
            f'eq(r.GetExtState("ReaPertinoLive","Tip")~="",{hint}) {check}',
            f"Channel strip setting {name}",
            "3",
        )
        for what, prep, command, hint, check, name in (
            # the first step replaces REAPER's volume plug-in and ReaEQ, the next one only ours
            (
                "automation of an effect",
                "line(2,0) line(2,1)",
                "SETTING_NEXT",
                "true",
                "eq(lines(),0)",
                "B",
            ),
            (
                "the automation is gone already",
                'line(2,0) run"SETTING_NEXT"',
                "SETTING_NEXT",
                "false",
                "eq(lines(),0)",
                "A",
            ),
            (
                "an automation item without other points",
                "local e=line(1,0) r.DeleteEnvelopePointRange(e,-1,99) r.InsertAutomationItem(e,-1,8,6)",
                "SETTING_NEXT",
                "true",
                "eq(lines(),0)",
                "B",
            ),
            (
                "an effect inside of a container",
                'local c=r.TrackFX_AddByName(T(3),"Container",false,-1) local n=r.TrackFX_GetCount(T(3)) r.TrackFX_CopyToTrack(T(3),2,T(3),0x2000000+c+1+n+1,true) line(0x2000000+c+n,0)',
                "SETTING_NEXT",
                "true",
                "eq(lines(),0)",
                "B",
            ),
            (
                "automation of the volume",
                "r.Main_OnCommand(40406,0) vol(3,2,.4) vol(3,5,.8) W=curve(3,0,9)",
                "SETTING_NEXT",
                "false",
                "eq(curve(3,0,9),W)",
                "B",
            ),
            ("no automation", "", "SETTING_NEXT", "false", "", "B"),
        )
    ),
    (
        "Next channel strip setting: a frozen track stays",
        "one",
        SETTINGS + "touch(12) r.Main_OnCommand(41223,0)",
        "SETTING_NEXT",
        "",
        "",
        "",
    ),
    (
        "Next channel strip setting: no track",
        "one",
        SETTINGS + "tsel()",
        "SETTING_NEXT",
        "",
        "",
        "",
    ),
    (
        "Next channel strip setting: there are none",
        "one",
        NO_SETTINGS + "touch(3)",
        "SETTING_NEXT",
        "",
        "",
        "",
    ),
    (
        "Track zoom: only the selected tracks, twice as high",
        "one",
        'tsel(3,8) Q=tv(1,"I_TCPH")',
        "TRACK_ZOOM_TOGGLE",
        'local h=math.max(150,2*Q) for i=1,12 do eq(tv(i,"I_TCPH"),(i==3 or i==8) and h or Q,"track "..i) end',
        "",
        "",
    ),
    (
        "... and back",
        "one",
        'Q=tv(3,"I_TCPH") tsel(3) run"TRACK_ZOOM_TOGGLE"',
        "TRACK_ZOOM_TOGGLE",
        'eq(tv(3,"I_TCPH"),Q)',
        "",
        "",
    ),
    (
        "Reset the zoom of the selected track, others keep theirs",
        "one",
        'Q=tv(3,"I_TCPH") tsel(3,8) run"TRACK_ZOOM_TOGGLE" tsel(3)',
        "TRACK_ZOOM_RESET",
        'eq(tv(3,"I_TCPH"),Q) eq(tv(8,"I_TCPH")>=150,true)',
        "",
        "",
    ),
    (
        "Reset the zoom of all tracks",
        "one",
        'Q=tv(3,"I_TCPH") tsel(3,8) run"TRACK_ZOOM_TOGGLE" tsel()',
        "TRACK_ZOOM_RESET_ALL",
        'for i=1,12 do eq(tv(i,"I_TCPH"),Q) end',
        "",
        "",
    ),
    (
        "Zoom of the focused track: the one before gets its own height back",
        "one",
        'r.SetMediaTrackInfo_Value(T(3),"I_HEIGHTOVERRIDE",70) r.TrackList_AdjustWindows(false) touch(3) run"TRACK_ZOOM_FOCUS" touch(8)',
        "TRACK_ZOOM_FOCUS",
        'eq(tv(3,"I_HEIGHTOVERRIDE"),70) eq(tv(8,"I_TCPH")>=150,true) eq(trk(),"8")',
        "",
        "",
    ),
]
CASES["cycle"] = [
    (
        "U: locators around the selected regions, cycle on",
        "several",
        "r.GetSetRepeat(0)",
        "CYCLE_SELECTION",
        'eq(lo(),"2 20 on")',
        "",
        "cycle",
    ),
    (
        "U with a marquee: around it, not around the selected region",
        "marquee",
        "",
        "CYCLE_SELECTION",
        'eq(lo(),"7 10 on")',
        "",
        "cycle",
    ),
    (
        "U with nothing selected",
        "nothing",
        "r.GetSetRepeat(0)",
        "CYCLE_SELECTION CYCLE_SELECTION_BARS",
        "",
        "",
        "",
    ),
    (
        "U in the piano roll: around the selected notes",
        "one",
        "setloc(2,4) edit({900,1500,60,true},{2700,3300,60,true},{4500,4800,60})",
        "*CYCLE_SELECTION",
        'eq(lo(),"14.4688 15.7188 on")',
        "",
        "cycle",
    ),
    (
        "Rounded locators: the nearest bars",
        "one",
        'IV(3,2,"D_POSITION",12.9) IV(3,2,"D_LENGTH",2.3)',
        "CYCLE_SELECTION_BARS",
        'eq(lo(),"12 16 on")',
        "",
        "cycle",
    ),
    (
        "Rounded locators of a short region: the bar that holds its start",
        "one",
        'IV(3,2,"D_POSITION",14.2) IV(3,2,"D_LENGTH",.5)',
        "CYCLE_SELECTION_BARS",
        'eq(lo(),"14 16 on")',
        "",
        "cycle",
    ),
    (
        "Rounded locators in 3/4 behind a tempo change",
        "one",
        'odd() IV(3,2,"D_POSITION",12) IV(3,2,"D_LENGTH",4.4)',
        "CYCLE_SELECTION_BARS",
        'eq(lo(),"11.6 17 on")',
        "",
        "cycle",
    ),
    ("Locators one cycle forward", "one", "", "CYCLE_RIGHT", 'eq(lo(),"16 24 on")', "", "cycle"),
    (
        "Locators forward: as many bars, also behind a tempo change",
        "one",
        "odd() setloc(4,8)",
        "CYCLE_RIGHT",
        'eq(lo(),"8 12.8 on")',
        "",
        "cycle",
    ),
    (
        "Locators one cycle back",
        "one",
        "setloc(8,16)",
        "CYCLE_LEFT",
        'eq(lo(),"0 8 on")',
        "",
        "cycle",
    ),
    (
        "Locators back at the start of the project: they stay",
        "one",
        "setloc(4,10)",
        "CYCLE_LEFT",
        'eq(lo(),"4 10 on")',
        "",
        "",
    ),
    (
        "Cycle twice as long, over a tempo change",
        "one",
        "odd() setloc(6,8)",
        "CYCLE_DOUBLE",
        'eq(lo(),"6 10.4 on")',
        "",
        "cycle",
    ),
    ("Cycle half as long", "one", "", "CYCLE_HALVE", 'eq(lo(),"8 12 on")', "", "cycle"),
    (
        "Cycle commands without a range",
        "one",
        "r.GetSet_LoopTimeRange2(0,true,true,0,0,false)",
        "CYCLE_HALVE CYCLE_DOUBLE CYCLE_LEFT CYCLE_RIGHT",
        'eq(lo():match("^0 0")~=nil,true)',
        "",
        "",
    ),
    (
        "Left locator to the playhead, the right one stays",
        "one",
        "cur_to(10.3)",
        "LOCATOR_IN",
        'eq(lo(),"10.3 16 on")',
        "",
        "cycle",
    ),
    (
        "Left locator to a playhead behind the right one: the length stays",
        "one",
        "cur_to(20.5)",
        "LOCATOR_IN",
        'eq(lo(),"20.5 28.5 on")',
        "",
        "cycle",
    ),
    (
        "Left locator to the nearest bar, in 3/4",
        "one",
        "odd() cur_to(10.5)",
        "LOCATOR_IN_BAR",
        'eq(lo(),"9.8 15.2 on")',
        "",
        "cycle",
    ),
    (
        "Right locator to the playhead",
        "one",
        "cur_to(20.3)",
        "LOCATOR_OUT",
        'eq(lo(),"8 20.3 on")',
        "",
        "cycle",
    ),
    (
        "Right locator to a playhead before the left one: the length stays, not before the start",
        "one",
        "cur_to(5)",
        "LOCATOR_OUT",
        'eq(lo(),"0 5 on")',
        "",
        "cycle",
    ),
    (
        "Right locator to the start of the project: nothing",
        "one",
        "cur_to(0)",
        "LOCATOR_OUT",
        'eq(lo(),"8 16 on")',
        "",
        "",
    ),
    (
        "Right locator to the nearest bar, in 3/4",
        "one",
        "odd() cur_to(16.5)",
        "LOCATOR_OUT_BAR",
        'eq(lo(),"8 17 on")',
        "",
        "cycle",
    ),
    (
        "A locator without a range: up to the next bar line",
        "one",
        "r.GetSet_LoopTimeRange2(0,true,true,0,0,false) cur_to(5)",
        "LOCATOR_IN",
        'eq(lo():sub(1,3),"5 6")',
        "",
        "cycle",
    ),
    *(
        (
            f"{c}: no step, also after a key moved the marquee, which REAPER notes with the next step",
            "marquee",
            '@ cur_to(12) run"NUDGE_RIGHT"',
            c,
            "",
            "",
            "cycle" + " place" * (c == "MARKER_NEXT"),
        )
        for c in (
            "CYCLE_SELECTION",
            "CYCLE_SELECTION_BARS",
            "CYCLE_RIGHT",
            "CYCLE_DOUBLE",
            "CYCLE_HALVE",
            "LOCATOR_IN",
            "LOCATOR_IN_BAR",
            "LOCATOR_OUT",
            "CYCLE_MARKER_NEXT",
            "MARKER_NEXT",
        )
    ),
    (
        "Autopunch: on, for the range between the locators",
        "one",
        "",
        "AUTOPUNCH",
        'eq(ts(40076),1) local a,b=r.GetSet_LoopTimeRange2(0,false,false,0,0,false) eq(a..b,"8.016.0") run"AUTOPUNCH" eq(ts(40252),1)',
        "",
        "",
    ),
    (
        "Replace: on and off",
        "one",
        "",
        "REPLACE",
        'eq(ts(41186),1) run"REPLACE" eq(ts(41186),0)',
        "",
        "",
    ),
]
CASES["playhead"] = [
    (
        "Marker on the nearest bar, in 3/4 behind a tempo change",
        "one",
        "odd() cur_to(12.2)",
        "MARKER_ROUNDED",
        'eq(marks(),"Verse@8 @11.6 Chorus@17.6-27.2")',
        "Create marker",
        "marker",
    ),
    ("Marker where there is one already", "one", "cur_to(8.7)", "MARKER_ROUNDED", "", "", ""),
    (
        "Marker where an arrangement marker begins: allowed",
        "one",
        "cur_to(16.4)",
        "MARKER_ROUNDED",
        'eq(marks(),"Verse@8 Chorus@16-24 @16")',
        "Create marker",
        "marker",
    ),
    (
        "Marker behind the end of the project",
        "one",
        "cur_to(60.3)",
        "MARKER_ROUNDED",
        'eq(marks(),"Verse@8 Chorus@16-24 @60")',
        "Create marker",
        "marker",
    ),
    (
        "A new marker has no colour of its own",
        "one",
        "cur_to(5)",
        "MARKER_ROUNDED",
        'for i=0,r.CountProjectMarkers(0)-1 do local _,_,a,_,_,_,c=r.EnumProjectMarkers3(0,i) if a==4 or a==6 then eq(c,0) return end end error("no marker",0)',
        "Create marker",
        "marker",
    ),
    (
        "Next marker: playhead and locators, the cycle stays off",
        "one",
        "r.GetSetRepeat(0) setloc(2,4) cur_to(3)",
        "MARKER_NEXT",
        'eq(lo(),"8 16 off") eq(cur(),8)',
        "",
        "cycle place",
    ),
    ("Next marker without one", "one", "cur_to(17)", "MARKER_NEXT", "", "", ""),
    (
        "Previous marker: the playhead goes to the last one before it",
        "one",
        "cur_to(12)",
        "MARKER_PREV",
        'eq(lo(),"8 16 on") eq(cur(),8)',
        "",
        "place",
    ),
    (
        "Previous marker from its start: the one before that",
        "one",
        "setloc(2,4) cur_to(16)",
        "MARKER_PREV",
        'eq(lo(),"8 16 on") eq(cur(),8)',
        "",
        "cycle place",
    ),
    ("Previous marker without one", "one", "cur_to(8)", "MARKER_PREV", "", "", ""),
    (
        "Locators to the marker at the playhead, cycle on, the playhead stays",
        "one",
        "r.GetSetRepeat(0) setloc(2,4) cur_to(17)",
        "CYCLE_MARKER",
        'eq(lo(),"16 24 on")',
        "",
        "cycle",
    ),
    (
        "Locators to the marker: before the first one",
        "one",
        "r.GetSetRepeat(0) cur_to(3)",
        "CYCLE_MARKER",
        "",
        "",
        "",
    ),
    (
        "Locators to the next marker, cycle on, the playhead stays",
        "one",
        "r.GetSetRepeat(0) setloc(2,4) cur_to(9)",
        "CYCLE_MARKER_NEXT",
        'eq(lo(),"16 24 on")',
        "",
        "cycle",
    ),
    (
        "Locators to the next marker without one",
        "one",
        "r.GetSetRepeat(0) cur_to(30)",
        "CYCLE_MARKER_NEXT",
        "",
        "",
        "",
    ),
    (
        "Locators to the previous marker",
        "one",
        "r.GetSetRepeat(0) setloc(2,4) cur_to(16)",
        "CYCLE_MARKER_PREV",
        'eq(lo(),"8 16 on")',
        "",
        "cycle",
    ),
    (
        "A last marker reaches to the end of the project",
        "one",
        'r.AddProjectMarker2(0,false,25,0,"End",-1,0) cur_to(24.5)',
        "CYCLE_MARKER_NEXT",
        'eq(lo(),"25 "..g(r.GetProjectLength(0)).." on")',
        "",
        "cycle",
    ),
    (
        "Markers for the selected regions: one arrangement marker each, with name and length",
        "several",
        'IV(5,1,"I_CUSTOMCOLOR",r.ColorToNative(200,10,20)|0x1000000)',
        "MARKER_SELECTION",
        'local n={} for x in marks():gmatch("@(%S+)") do n[#n+1]=x end table.sort(n) eq(table.concat(n," "),"14-20 16-24 2-12 2-8 6-12 8") local k=0 for i=0,r.CountProjectMarkers(0)-1 do local _,z,a,b,nm,_,col=r.EnumProjectMarkers3(0,i) if z and a==2 and b==8 then k=k+1 eq(col&0xFFFFFF,r.ColorToNative(200,10,20)) eq(nm,r.GetTakeName(tk(5,1))) end end eq(k,1)',
        "Create marker for selection",
        "marker",
    ),
    (
        "Marker for a marquee: one, without a name, not for the selected region",
        "marquee",
        "",
        "MARKER_SELECTION",
        'eq(marks(),"@7-10 Verse@8 Chorus@16-24")',
        "Create marker for selection",
        "marker",
    ),
    (
        "Markers for the selection, the same again: nothing new",
        "one",
        'IV(3,2,"D_POSITION",16) IV(3,2,"D_LENGTH",8)',
        "MARKER_SELECTION",
        "",
        "",
        "",
    ),
    ("Markers with nothing selected", "nothing", "", "MARKER_SELECTION", "", "", ""),
    (
        "Marker at the click: on the nearest bar, not at the playhead",
        "one",
        "cur_to(3) at_mouse(12.7)",
        "MARKER_HERE",
        'eq(marks(),"Verse@8 @12 Chorus@16-24")',
        "Create marker",
        "marker",
    ),
    (
        "Region at the click on a region: nothing",
        "one",
        "at_mouse(15.3,1)",
        "REGION_HERE",
        'eq(R(1),"2+6 10+6 18+6")',
        "",
        "",
    ),
    (
        "Region at the click: only the free part of the bar",
        "one",
        'IV(1,2,"D_LENGTH",7) at_mouse(17.6,1)',
        "REGION_HERE",
        'eq(R(1),"2+6 10+7 17+1 18+6") eq(seltxt(),"1:17.0") eq(trk(),"1")',
        "Create empty MIDI region",
        "1",
    ),
    (
        "Region at the click behind everything, in 3/4",
        "one",
        "odd() r.GetSet_ArrangeView2(0,true,0,0,0,50) at_mouse(35.5,1)",
        "REGION_HERE",
        'eq(R(1):match("%S+$"),"35+1.8") eq(r.TakeIsMIDI(tk(1,4)),true)',
        "Create empty MIDI region",
        "1",
    ),
    (
        "To the end of the last region: also of a hidden track, not of a marker behind it",
        "hidden",
        'IV(9,3,"D_LENGTH",20) r.AddProjectMarker2(0,false,90,0,"far",-1,0)',
        "GOTO_LAST_END",
        "eq(cur(),38)",
        "",
        "place",
    ),
    (
        "To the end of the last region without regions",
        "one",
        "r.SelectAllMediaItems(0,true) while r.CountMediaItems(0)>0 do local it=r.GetMediaItem(0,0) r.DeleteTrackMediaItem(r.GetMediaItemTrack(it),it) end",
        "GOTO_LAST_END",
        "eq(cur(),0)",
        "",
        "place",
    ),
    (
        "To the start of the selected regions",
        "several",
        "",
        "GOTO_SELECTION_START",
        "eq(cur(),2)",
        "",
        "place",
    ),
    (
        "To the end of the selected regions",
        "several",
        "",
        "GOTO_SELECTION_END",
        "eq(cur(),20)",
        "",
        "place",
    ),
    ("To the end of the marquee", "marquee", "", "GOTO_SELECTION_END", "eq(cur(),10)", "", "place"),
    (
        "To the selection without one",
        "nothing",
        "",
        "GOTO_SELECTION_START GOTO_SELECTION_END",
        "",
        "",
        "",
    ),
    (
        "One bar back from inside a bar: its start",
        "one",
        "odd() cur_to(10.4)",
        "REWIND",
        "eq(cur(),9.8)",
        "",
        "place",
    ),
    (
        "One bar back over the change of tempo",
        "one",
        "odd() cur_to(8)",
        "REWIND",
        "eq(cur(),6)",
        "",
        "place",
    ),
    (
        "One bar forward from inside a bar: the next bar line",
        "one",
        "odd() cur_to(10.4)",
        "FORWARD",
        "eq(cur(),11.6)",
        "",
        "place",
    ),
    ("Back at the start", "one", "cur_to(0)", "REWIND FAST_REWIND", "", "", ""),
    (
        "Eight bars forward over the change of tempo",
        "one",
        "odd() cur_to(4)",
        "FAST_FORWARD",
        "eq(cur(),18.8)",
        "",
        "place",
    ),
    (
        "Eight bars back, not before the start",
        "one",
        "odd() cur_to(9.8)",
        "FAST_REWIND",
        "eq(cur(),0)",
        "",
        "place",
    ),
    (
        "Play with the cycle on: from the left locator",
        "one",
        "cur_to(20)",
        "PLAY",
        "eq(r.GetPlayState(),1) eq(r.GetCursorPosition(),8)  r.OnStopButton()",
        "",
        "place",
    ),
    (
        "Play without the cycle: from the playhead",
        "one",
        "r.GetSetRepeat(0) cur_to(20)",
        "PLAY_ONLY",
        "eq(r.GetPlayState(),1) eq(r.GetCursorPosition(),20)  r.OnStopButton()",
        "",
        "place",
    ),
    (
        "Play with a marquee: from its start",
        "marquee",
        "",
        "PLAY",
        "eq(r.GetPlayState(),1) eq(r.GetCursorPosition(),7)  r.OnStopButton()",
        "",
        "place",
    ),
    (
        "Play from the selection: from the first selected region",
        "several",
        "",
        "PLAY_FROM_SELECTION",
        "eq(r.GetPlayState(),1) eq(r.GetCursorPosition(),2)  r.OnStopButton()",
        "",
        "place",
    ),
    (
        "Play from the left edge of the window",
        "one",
        "r.GetSetRepeat(0) r.GetSet_ArrangeView2(0,true,0,0,5,20)",
        "PLAY_FROM_LEFT_EDGE",
        "eq(r.GetPlayState(),1) eq(r.GetCursorPosition(),5)  r.OnStopButton()",
        "",
        "place",
    ),
    (
        "Play from the left edge while it plays: jumps there",
        "one",
        "r.GetSetRepeat(0) r.GetSet_ArrangeView2(0,true,0,0,5,20) @ r.OnPlayButton()",
        "PLAY_FROM_LEFT_EDGE",
        "eq(r.GetPlayState(),1) eq(r.GetCursorPosition(),5)  r.OnStopButton()",
        "",
        "place",
    ),
    (
        "Stop while it stands still: to the left locator",
        "one",
        "cur_to(20)",
        "STOP",
        "eq(cur(),8)",
        "",
        "place",
    ),
    (
        "Stop while it stands still, cycle off: to the start",
        "one",
        "r.GetSetRepeat(0) cur_to(20)",
        "STOP",
        "eq(cur(),0)",
        "",
        "place",
    ),
]
CASES["notes"] = [
    (
        "Paste notes: at the playhead, which stays; channels and mute too, only the new ones are selected",
        "one",
        "edit({900,1500,60,true},{1800,2400,64,false,false,3},{2700,3300,67,true,true}) me(40010) cur_to(16.25) @@",
        "*MIDI_PASTE",
        'eq(N(),"900-1500 1800-2400c3 m2700-3300 *4320-4920 *m6120-6720")',
        "Paste notes",
        "3",
    ),
    (
        "Paste notes into a region that starts behind a tempo change",
        "one",
        "odd() edit({900,1500,60,true},{1800,2400,64,false,false,3},{2700,3300,67,true,true}) me(40010) cur_to(17) @@",
        "*MIDI_PASTE",
        'eq(N(),"900-1500 1800-2400c3 m2700-3300 *2880-3480 *m4680-5280")',
        "Paste notes",
        "3",
    ),
    (
        "Paste notes in front of the region and behind it",
        "one",
        "edit({900,1500,60,true},{1800,2400,64,false,false,3},{2700,3300,67,true,true}) me(40010) cur_to(13.9) @@",
        "*MIDI_PASTE",
        'eq(N(),"*900-1500 1800-2400c3 *m2700-3300") cur_to(20) mrun"MIDI_PASTE" eq(N(),"*900-1500 1800-2400c3 *m2700-3300")',
        "",
        "",
    ),
    (
        "Split notes at the locators: only selected ones that cross them, channel and mute stay",
        "one",
        "setloc(14.5,15.5) edit({900,1500,60,true},{900,3000,64,true,true,2},{900,3000,67},{960,1200,70,true})",
        "*MIDI_SPLIT_LOCATORS",
        'eq(N(),"*900-960 *m900-960c2 900-3000 *960-1200 *960-1500 *m960-2880c2 *m2880-3000c2")',
        "Split notes at locators",
        "3",
    ),
    (
        "Split notes: five over the same locator, three of them start together, each half keeps its pitch and velocity",
        "one",
        "setloc(14.5,15.5) edit() for i,p in ipairs{72,60,67,64,55} do r.MIDI_InsertNote(mt(),true,false,i<4 and 900 or 900-i*30,1500+i*10,0,p,50+i,true) end r.MIDI_Sort(mt())",
        "*MIDI_SPLIT_LOCATORS",
        'local k,o=mt(),{} for i=0,select(2,r.MIDI_CountEvts(k))-1 do local _,_,_,a,b,_,p,v=r.MIDI_GetNote(k,i) if v>50 and v<56 then o[#o+1]=("%d v%d %d-%d"):format(p,v,a,b) end end table.sort(o) eq(table.concat(o,", "),"55 v55 750-960, 55 v55 960-1550, 60 v52 900-960, 60 v52 960-1520, 64 v54 780-960, 64 v54 960-1540, 67 v53 900-960, 67 v53 960-1530, 72 v51 900-960, 72 v51 960-1510")',
        "Split notes at locators",
        "3",
    ),
    (
        "Split notes at the locators in a region at rate 2 whose start was cut",
        "one",
        'TV(3,2,"D_PLAYRATE",2) sel(I(3,2)) cur_to(15) run"START_TO_PLAYHEAD" setloc(15.25,15.5) edit({3900,5900,60,true})',
        "*MIDI_SPLIT_LOCATORS",
        'local k,o=mt(),{} for i=0,2 do local _,_,_,a,b=r.MIDI_GetNote(k,i) o[#o+1]=g(r.MIDI_GetProjTimeFromPPQPos(k,a)).."-"..g(r.MIDI_GetProjTimeFromPPQPos(k,b)) end eq(o[2],"15.25-15.5") eq(select(2,r.MIDI_CountEvts(k)),3)',
        "Split notes at locators",
        "3",
    ),
    (
        "Split notes: no selected note crosses a locator, or there is no range",
        "one",
        "setloc(14.5,15.5) edit({960,2880,60,true},{900,3000,67})",
        "*MIDI_SPLIT_LOCATORS",
        'eq(N(),"900-3000 *960-2880")',
        "",
        "",
    ),
    (
        "Split notes without locators: also a note that sounds over the start of the project stays whole",
        "one",
        'sel(I(3,1)) cur_to(8) run"START_TO_PLAYHEAD" IV(3,1,"D_POSITION",0) setloc(0,0) edit() X=math.floor(r.MIDI_GetPPQPosFromProjTime(mt(),0)+.5) put({X-300,X+300,60,true})',
        "*MIDI_SPLIT_LOCATORS",
        'eq(N(),"*"..g(X-300).."-"..g(X+300))',
        "",
        "",
    ),
    (
        "Move notes to the playhead: the first one goes there, the distances stay",
        "one",
        "edit({900,1500,60,true},{1800,2400,64,false,false,3},{2700,3300,67,true,true}) @ cur_to(16.25)",
        "*MIDI_TO_PLAYHEAD",
        'eq(N(),"1800-2400c3 *4320-4920 *m6120-6720")',
        "Move notes to playhead",
        "3",
    ),
    (
        "Move notes to the playhead in a region whose start was cut",
        "one",
        'cur_to(15) run"START_TO_PLAYHEAD" edit({2000,2500,60,true}) W=r.MIDI_GetPPQPosFromProjTime(mt(),16) @ cur_to(16)',
        "*MIDI_TO_PLAYHEAD",
        'eq(N(),"*"..g(W).."-"..g(W+500))',
        "Move notes to playhead",
        "3",
    ),
    (
        "Move notes to a playhead in front of the region",
        "one",
        "edit({900,1500,60,true},{1800,2400,64,false,false,3},{2700,3300,67,true,true}) @ cur_to(13)",
        "*MIDI_TO_PLAYHEAD",
        'eq(N(),"*900-1500 1800-2400c3 *m2700-3300")',
        "",
        "",
    ),
    (
        "... and select the next: nothing either, the same notes stay selected",
        "one",
        "edit({900,1500,60,true},{1800,2400,64}) @ cur_to(13)",
        "*MIDI_TO_PLAYHEAD_NEXT",
        'eq(N(),"*900-1500 1800-2400")',
        "",
        "",
    ),
    (
        "Move a note to the playhead, the next one is selected",
        "one",
        "edit({900,1500,60,true},{1800,2400,64},{2700,3300,67}) @ cur_to(16.25)",
        "*MIDI_TO_PLAYHEAD_NEXT",
        'eq(N(),"*1800-2400 2700-3300 4320-4920")',
        "Move notes to playhead, select next",
        "3",
    ),
    (
        "Move the last note to the playhead: it stays selected",
        "one",
        "edit({900,1500,60},{1800,2400,64,true}) @ cur_to(14)",
        "*MIDI_TO_PLAYHEAD_NEXT",
        'eq(N(),"*0-600 900-1500")',
        "Move notes to playhead, select next",
        "3",
    ),
    (
        "Nudge notes by a grid step: all the same way",
        "one",
        "edit({900,1500,60,true},{1800,2400,64,false,false,3},{2700,3300,67,true,true})",
        "*MIDI_NUDGE_RIGHT",
        'eq(N(),"*1140-1740 1800-2400c3 *m2940-3540")',
        "Nudge notes",
        "3",
    ),
    (
        "Nudge notes left",
        "one",
        "edit({900,1500,60,true},{1800,2400,64,false,false,3},{2700,3300,67,true,true})",
        "*MIDI_NUDGE_LEFT",
        'eq(N(),"*660-1260 1800-2400c3 *m2460-3060")',
        "Nudge notes",
        "3",
    ),
    (
        "Nudge notes left at the start of the region: they stay",
        "one",
        "edit({100,700,60,true},{1800,2400,64,true})",
        "*MIDI_NUDGE_LEFT",
        'eq(N(),"*100-700 *1800-2400")',
        "",
        "",
    ),
    (
        "Nudge notes left at a start that was cut: nothing goes in front of it",
        "one",
        'cur_to(15) run"START_TO_PLAYHEAD" edit({2000,2500,60,true})',
        "*MIDI_NUDGE_LEFT",
        'eq(N(),"*2000-2500")',
        "",
        "",
    ),
    (
        "Nudge notes by a bar of 3/4",
        "one",
        'odd() r.SetExtState("ReaPertino","nudge","bar",false) edit({900,1500,60,true},{1800,2400,64,false,false,3},{2700,3300,67,true,true})',
        "*MIDI_NUDGE_RIGHT",
        'eq(N(),"1800-2400c3 *3780-4380 *m5580-6180")',
        "Nudge notes",
        "3",
    ),
    (
        "Nudge notes by a tick",
        "one",
        'r.SetExtState("ReaPertino","nudge","tick",false) edit({900,1500,60,true},{1800,2400,64,false,false,3},{2700,3300,67,true,true})',
        "*MIDI_NUDGE_RIGHT",
        'eq(N(),"*901-1501 1800-2400c3 *m2701-3301")',
        "Nudge notes",
        "3",
    ),
    (
        "Nudge notes by a beat",
        "one",
        'r.SetExtState("ReaPertino","nudge","beat",false) edit({900,1500,60},{1800,2400,64,true})',
        "*MIDI_NUDGE_RIGHT",
        'eq(N(),"900-1500 *2760-3360")',
        "Nudge notes",
        "3",
    ),
    (
        "Notes longer",
        "one",
        "edit({900,1500,60,true},{1800,2400,64,false,false,3},{2700,3300,67,true,true})",
        "*MIDI_NUDGE_LONGER",
        'eq(N(),"*900-1740 1800-2400c3 *m2700-3540")',
        "Nudge length",
        "3",
    ),
    (
        "Notes shorter: one that has no length to give stays",
        "one",
        "edit({900,1500,60,true},{1800,2000,64,true})",
        "*MIDI_NUDGE_SHORTER",
        'eq(N(),"*900-1260 *1800-2000")',
        "Nudge length",
        "3",
    ),
    (
        "Nudge without selected notes",
        "one",
        "edit({900,1500,60})",
        "*MIDI_NUDGE_RIGHT *MIDI_NUDGE_LEFT *MIDI_NUDGE_LONGER *MIDI_NUDGE_SHORTER *MIDI_REPEAT *MIDI_QUANTIZE_HALF *MIDI_TO_PLAYHEAD *MIDI_TO_PLAYHEAD_NEXT *MIDI_SPLIT_LOCATORS",
        'eq(N(),"900-1500")',
        "",
        "",
    ),
    (
        "Quantize half way to the grid, the length stays",
        "one",
        "edit({900,1500,60,true},{1800,2400,64,true},{2700,3300,67,true},{2760,3300,68},{3600,4200,69,true,true,5})",
        "*MIDI_QUANTIZE_HALF",
        'eq(N(),"*930-1530 *1860-2460 *2670-3270 2760-3300 *m3600-4200c5")',
        "Quantize notes half way",
        "3",
    ),
    (
        "Quantize half way: a second press halves what is left",
        "one",
        "edit({900,1500,60,true})",
        "*MIDI_QUANTIZE_HALF *MIDI_QUANTIZE_HALF",
        'eq(N(),"*945-1545")',
        "Quantize notes half way",
        "3",
    ),
    (
        "Quantize half way: one tick in front of the grid goes onto it",
        "one",
        "edit({959,1500,60,true})",
        "*MIDI_QUANTIZE_HALF",
        'eq(N(),"*960-1501")',
        "Quantize notes half way",
        "3",
    ),
    (
        "Quantize half way counts from the bar, also in 3/4",
        "one",
        'odd() IV(3,2,"D_POSITION",15.32) edit({900,1500,60,true})',
        "*MIDI_QUANTIZE_HALF",
        "local k=mt() local _,_,_,a=r.MIDI_GetNote(k,0) eq(r.MIDI_GetProjTimeFromPPQPos(k,a),(15.32+.5625+15.95)/2)",
        "Quantize notes half way",
        "3",
    ),
    (
        "Quantize half way on the grid already",
        "one",
        "edit({960,1500,60,true})",
        "*MIDI_QUANTIZE_HALF",
        'eq(N(),"*960-1500")',
        "",
        "",
    ),
    (
        "Repeat notes: behind themselves in whole beats, the copies are selected",
        "one",
        "edit({900,1500,60,true},{1800,2400,64,false,false,3},{2700,3300,67,true,true})",
        "*MIDI_REPEAT",
        'eq(N(),"900-1500 1800-2400c3 m2700-3300 *3780-4380 *m5580-6180")',
        "Repeat notes",
        "3",
    ),
    (
        "Repeat a short note: in steps of the grid, on its channel",
        "one",
        "edit({960,1190,60,true,false,4})",
        "*MIDI_REPEAT",
        'eq(N(),"960-1190c4 *1200-1430c4")',
        "Repeat notes",
        "3",
    ),
    (
        "Repeat notes twice: goes on behind the copies",
        "one",
        "edit({960,1920,60,true})",
        "*MIDI_REPEAT *MIDI_REPEAT",
        'eq(N(),"960-1920 1920-2880 *2880-3840")',
        "Repeat notes",
        "3",
    ),
]
CASES["pick"] = [
    (
        "Highest note of each chord",
        "one",
        "edit({0,900,60},{0,900,64},{0,900,67},{960,1500,60},{960,1500,72,false,true},{1920,2400,48,false,false,2})",
        "*MIDI_HIGHEST",
        'eq(N(),"0-900 0-900 *0-900 960-1500 *m960-1500 *1920-2400c2")',
        "Select notes",
        "",
    ),
    (
        "Highest notes of the selected ones only",
        "one",
        "edit({0,900,60,true},{0,900,64,true},{0,900,67},{960,1500,60})",
        "*MIDI_HIGHEST",
        'eq(N(),"0-900 *0-900 0-900 960-1500")',
        "Select notes",
        "",
    ),
    (
        "Lowest note of each chord",
        "one",
        "edit({0,900,60},{0,900,64},{0,900,67},{960,1500,60},{960,1500,72,false,true},{1920,2400,48,false,false,2})",
        "*MIDI_LOWEST",
        'eq(N(),"*0-900 0-900 0-900 *960-1500 m960-1500 *1920-2400c2")',
        "Select notes",
        "",
    ),
    (
        "All following notes: from the first selected one on",
        "one",
        "edit({0,900,60},{960,1500,60,true},{960,1500,72},{1920,2400,48,true},{2880,3000,50,false,true,3})",
        "*MIDI_FOLLOWING",
        'eq(N(),"0-900 *960-1500 *960-1500 *1920-2400 *m2880-3000c3")',
        "Select notes",
        "",
    ),
    (
        "Following notes of the same pitch",
        "one",
        "edit({0,900,60},{960,1500,60,true},{960,1500,72},{1920,2400,48},{2880,3000,60},{3840,4000,72})",
        "*MIDI_FOLLOWING_PITCH",
        'eq(N(),"0-900 *960-1500 960-1500 1920-2400 *2880-3000 3840-4000")',
        "Select notes",
        "",
    ),
    (
        "Same place in the bar, any pitch",
        "one",
        "edit({0,900,60},{960,1500,60,true},{4800,5000,72},{4801,5000,74},{8640,9000,48})",
        "*MIDI_SUBPOSITION",
        'eq(N(),"0-900 *960-1500 *4800-5000 4801-5000 *8640-9000")',
        "Select notes",
        "",
    ),
    (
        "Same place in the bar behind a tempo change, in 3/4, on the bar line",
        "one",
        "odd() edit({0,900,60,true},{2880,3200,60},{3840,4000,72},{5760,5800,74},{8640,9000,48})",
        "*MIDI_SUBPOSITION",
        'eq(N(),"*0-900 *2880-3200 3840-4000 *5760-5800 *8640-9000")',
        "Select notes",
        "",
    ),
    (
        "Same place in the bar at rate 1.5 with a start that was cut",
        "one",
        'TV(3,2,"D_PLAYRATE",1.5) cur_to(15) run"START_TO_PLAYHEAD" edit() local k=mt() local function at(q) return math.floor(r.MIDI_GetPPQPosFromProjQN(k,q)+.5) end put({at(32),at(33),60,true},{at(34),at(35),60},{at(36),at(37),62})',
        "*MIDI_SUBPOSITION",
        'eq(N():gsub("[%d%-]",""),"*  *")',
        "Select notes",
        "",
    ),
    (
        "Notes of the same channel",
        "one",
        "edit({0,900,60,true,false,2},{960,1500,60},{1920,2400,48,false,true,2})",
        "*MIDI_CHANNEL",
        'eq(N(),"*0-900c2 960-1500 *m1920-2400c2")',
        "Select notes",
        "",
    ),
    (
        "Similar notes: the same name in every octave",
        "one",
        "edit({0,900,60,true},{960,1500,61},{1920,2400,48},{2880,3000,84})",
        "*MIDI_SIMILAR",
        'eq(N(),"*0-900 960-1500 *1920-2400 *2880-3000")',
        "Select notes",
        "",
    ),
    (
        "Overlapped notes: of one pitch and channel, touching is no overlap (REAPER itself shortens overlapped notes)",
        "one",
        "edit({0,1000,60},{960,1500,60},{1500,1700,60},{0,950,70},{100,930,70,false,false,1})",
        "*MIDI_OVERLAPPED",
        'eq(N(),"*0-1000 0-950 100-930c1 *960-1000 1500-1700")',
        "Select notes",
        "?",
    ),
    (
        "First note",
        "one",
        "edit({0,900,60},{0,900,64},{0,900,67},{960,1500,60},{960,1500,72,false,true},{1920,2400,48,false,false,2})",
        "*MIDI_FIRST",
        'eq(N(),"*0-900 0-900 0-900 960-1500 m960-1500 1920-2400c2")',
        "Select notes",
        "",
    ),
    (
        "Last note",
        "one",
        "edit({0,900,60},{0,900,64},{0,900,67},{960,1500,60},{960,1500,72,false,true},{1920,2400,48,false,false,2})",
        "*MIDI_LAST",
        'eq(N(),"0-900 0-900 0-900 960-1500 m960-1500 *1920-2400c2")',
        "Select notes",
        "",
    ),
    (
        "Selections without a selected note stay empty",
        "one",
        "edit({0,900,60},{0,900,64},{0,900,67},{960,1500,60},{960,1500,72,false,true},{1920,2400,48,false,false,2})",
        "*MIDI_FOLLOWING *MIDI_FOLLOWING_PITCH *MIDI_SUBPOSITION *MIDI_CHANNEL *MIDI_SIMILAR",
        'eq(N():find("*",1,true)==nil,true)',
        "",
        "",
    ),
    (
        "First, last, highest in a region without notes",
        "one",
        "edit() local k=mt() for i=select(2,r.MIDI_CountEvts(k))-1,0,-1 do r.MIDI_DeleteNote(k,i) end",
        "*MIDI_FIRST *MIDI_LAST *MIDI_HIGHEST *MIDI_LOWEST *MIDI_OVERLAPPED *MIDI_NEXT *MIDI_PREV",
        'eq(N(),"")',
        "",
        "",
    ),
    (
        "Next note: the playhead stays",
        "one",
        "edit({900,1500,60,true},{1800,2400,64},{2700,3300,67})",
        "*MIDI_NEXT",
        'eq(N(),"900-1500 *1800-2400 2700-3300")',
        "=MIDI editor: Navigate MIDI notes",
        "",
    ),
    (
        "Previous note: the playhead stays",
        "one",
        "edit({900,1500,60},{1800,2400,64},{2700,3300,67,true})",
        "*MIDI_PREV",
        'eq(N(),"900-1500 *1800-2400 2700-3300")',
        "=MIDI editor: Navigate MIDI notes",
        "",
    ),
    (
        "Previous note at the first one",
        "one",
        "edit({900,1500,60,true},{1800,2400,64})",
        "*MIDI_PREV",
        'eq(N(),"*900-1500 1800-2400")',
        "",
        "",
    ),
    (
        "Next note while it plays: the sound goes on, the playhead does not jump",
        "one",
        "edit({900,1500,60},{1800,2400,64,true},{2700,3300,67}) r.GetSetRepeat(0) @ r.OnPlayButton()",
        "*MIDI_NEXT",
        'eq(N(),"900-1500 1800-2400 *2700-3300") eq(r.GetPlayState(),1) if r.GetPlayPosition()>17.4 then error("jumped") end r.OnStopButton()',
        "Select notes",
        "",
    ),
    (
        "Previous note while it plays",
        "one",
        "edit({900,1500,60},{1800,2400,64,true},{2700,3300,67}) r.GetSetRepeat(0) @ r.OnPlayButton()",
        "*MIDI_PREV",
        'eq(N(),"*900-1500 1800-2400 2700-3300") r.OnStopButton()',
        "Select notes",
        "",
    ),
    (
        "Collapse mode: only the used keys, and back; no change",
        "one",
        "edit()",
        "*MIDI_COLLAPSE",
        'eq(r.GetToggleCommandStateEx(32060,40454),1) mrun"MIDI_COLLAPSE" eq(r.GetToggleCommandStateEx(32060,40452),1)',
        "",
        "",
    ),
    (
        "Velocity and controller lanes: closed, and open again as high as before; the notes stay",
        "one",
        'edit() function V() local _,x=r.GetItemStateChunk(I(3,2),"",false) local o={} for a,b in x:gmatch("VELLANE (%S+) (%d+)") do if a~="-2" then o[#o+1]=b end end return table.concat(o," ") end W=V()',
        "*MIDI_DRAW",
        'eq(V():gsub("[ 0]",""),"") if W:gsub("[ 0]","")=="" then error("test") end mrun"MIDI_DRAW" eq(V(),W) mrun"MIDI_DRAW"',
        "",
        "",
    ),
]
CASES["views"] = [
    ("A key that does nothing in the arrange window", "several", "", "NOTHING", "", "", ""),
    (
        "Z: the selected regions, their tracks fill the window",
        "several",
        "V(1,30)",
        "ZOOM_TOGGLE",
        'seen(1.46,20.54) if tv(5,"I_TCPH")<H()/12*1.05 then error("height "..tv(5,"I_TCPH")) end',
        "",
        "",
    ),
    (
        "Z again: place, zoom and heights as before",
        "several",
        'V(1,30) tall(70) function HT() local o={} for i=1,12 do o[i]=tv(i,"I_TCPH").."@"..tv(i,"I_TCPY") end return table.concat(o," ") end W=HT()',
        "ZOOM_TOGGLE ZOOM_TOGGLE",
        "seen(1,30) eq(HT(),W)",
        "",
        "",
    ),
    (
        "Z without a selection: everything",
        "nothing",
        "V(10,12)",
        "ZOOM_TOGGLE",
        'local a,b=vw() if a>.05 or b<28 or b>r.GetProjectLength(0)*1.1 then error(a.." "..b) end',
        "",
        "",
    ),
    (
        "Z without any region: nothing breaks",
        "one",
        "while r.CountMediaItems(0)>0 do local it=r.GetMediaItem(0,0) r.DeleteTrackMediaItem(r.GetMediaItemTrack(it),it) end",
        "ZOOM_TOGGLE ZOOM_TOGGLE",
        "",
        "",
        "",
    ),
    (
        "Zoom to the locators",
        "one",
        "V(0,40)",
        "ZOOM_LOCATORS",
        'local a,b=vw() if a>8 or a<7 or b<16 or b>17 then error(a.." "..b) end',
        "",
        "",
    ),
    (
        "One page right: goes on where the last one ended",
        "one",
        "V(5,20)",
        "PAGE_RIGHT",
        "seen(20,35)",
        "",
        "",
    ),
    ("One page left, not before the start", "one", "V(5,20)", "PAGE_LEFT", "seen(0,15)", "", ""),
    ("One page left", "one", "V(25,40)", "PAGE_LEFT", "seen(10,25)", "", ""),
    (
        "One page down: no track is skipped, the times stay",
        "one",
        "V(5,20) tall(200)",
        "PAGE_DOWN",
        'local d=-tv(1,"I_TCPY") if d>H() or d<H()*.75 then error("moved "..d.." of "..H()) end seen(5,20)',
        "",
        "",
    ),
    (
        "One page up: back",
        "one",
        'V(5,20) tall(200) run"PAGE_DOWN"',
        "PAGE_UP",
        'eq(tv(1,"I_TCPY"),0) seen(5,20)',
        "",
        "",
    ),
    (
        "Scroll to the selection: in the middle, the zoom stays, the track is on the screen",
        "one",
        "sel(I(11,3)) tsel(3) V(0,10) tall(200)",
        "SCROLL_TO_SELECTION",
        'seen(20,30) local y=tv(11,"I_TCPY") if y<0 or y+200>H() then error("track at "..y) end eq(trk(),"3")',
        "",
        "",
    ),
    (
        "Scroll to a long selection: its start",
        "one",
        "sel(I(12,1)) V(20,25)",
        "SCROLL_TO_SELECTION",
        "seen(1.75,6.75)",
        "",
        "",
    ),
    (
        "Scroll to a selection that is on the screen: the view stays",
        "one",
        "V(13,22)",
        "SCROLL_TO_SELECTION",
        "seen(13,22)",
        "",
        "",
    ),
    (
        "Scroll to the marquee, not to the selected region",
        "marquee",
        "V(20,30)",
        "SCROLL_TO_SELECTION",
        'seen(3.5,13.5) eq(rs(),"3:7+10 4:7+10 5:7+10")',
        "",
        "",
    ),
    (
        "Scroll to the selected track without a region",
        "nothing",
        "tsel(12) V(2,9) tall(200)",
        "SCROLL_TO_SELECTION",
        'seen(2,9) local y=tv(12,"I_TCPY") if y<0 or y+200>H() then error("track at "..y) end',
        "",
        "",
    ),
    (
        "Zoom memory 3: time zoom and track height, and nothing else",
        "one",
        'r.adjustZoom(40,1,true,-1) r.Main_OnCommand(40111,0) X,Y=r.GetHZoomLevel(),tv(1,"I_TCPH") run"ZOOM_SAVE_3" r.adjustZoom(90,1,true,-1) r.Main_OnCommand(40112,0) r.Main_OnCommand(40112,0) if tv(1,"I_TCPH")==Y or r.GetHZoomLevel()==X then error("test") end',
        "ZOOM_RECALL_3",
        'eq(r.GetHZoomLevel(),X) eq(tv(1,"I_TCPH"),Y)',
        "",
        "",
    ),
    (
        "Zoom memories are three, and a new save replaces the old one",
        "one",
        'r.adjustZoom(40,1,true,-1) run"ZOOM_SAVE_1" run"ZOOM_SAVE_2" run"ZOOM_SAVE_3" r.adjustZoom(90,1,true,-1) run"ZOOM_SAVE_2" run"ZOOM_RECALL_1"',
        "ZOOM_RECALL_2",
        'eq(r.GetHZoomLevel(),90) run"ZOOM_RECALL_3" eq(r.GetHZoomLevel(),40) run"ZOOM_RECALL_1" eq(r.GetHZoomLevel(),40)',
        "",
        "",
    ),
    (
        "A zoom memory that was never saved",
        "one",
        "r.adjustZoom(90,1,true,-1)",
        "ZOOM_RECALL_1 ZOOM_RECALL_2 ZOOM_RECALL_3",
        "eq(r.GetHZoomLevel(),90)",
        "",
        "",
    ),
    (
        "Tools: pointer, marquee, razor, and round",
        "one",
        "",
        "TOOL_NEXT",
        'eq(ts(42616)..ts(42618),"10") run"TOOL_NEXT" eq(ts(42616)..ts(42618),"01") run"TOOL_NEXT" eq(ts(42616)..ts(42618),"00") run"TOOL_PREV" eq(ts(42616)..ts(42618),"01") run"TOOL_PREV" run"TOOL_PREV" eq(ts(42616)..ts(42618),"00")',
        "",
        "",
    ),
    (
        "Piano roll: opens with the selected region",
        "one",
        "",
        "PIANO_ROLL",
        'eq(open(40042),1) eq(mt()==tk(3,2),true) run"PIANO_ROLL" eq(open(40042),-1)',
        "",
        "",
    ),
    (
        "Open the piano roll: stays open the second time",
        "one",
        "",
        "PIANO_ROLL_OPEN",
        'run"PIANO_ROLL_OPEN" eq(open(40042),1) eq(mt()==tk(3,2),true)',
        "",
        "",
    ),
    (
        "Open the score: stays open the second time, and shows the score instead of the piano roll",
        "one",
        'run"PIANO_ROLL_OPEN"',
        "SCORE_OPEN",
        'eq(open(40954),1) run"SCORE_OPEN" eq(open(40954),1) eq(mt()==tk(3,2),true)',
        "",
        "",
    ),
    (
        "Score: opens and closes",
        "one",
        "",
        "SCORE",
        'eq(open(40954),1) run"SCORE" eq(open(40954),-1)',
        "",
        "",
    ),
    (
        "Event list",
        "one",
        "",
        "EVENT_LIST_OPEN",
        "eq(r.MIDIEditor_GetMode(r.MIDIEditor_GetActive()),1) eq(mt()==tk(3,2),true)",
        "",
        "",
    ),
    (
        "Editors: a MIDI region between audio regions is found",
        "several",
        "sel(I(12,1),I(5,1))",
        "PIANO_ROLL_OPEN",
        "eq(mt()==tk(5,1),true)",
        "",
        "",
    ),
    (
        "Editors without a MIDI region: none opens",
        "one",
        "sel(I(12,1))",
        "PIANO_ROLL SCORE SCORE_OPEN EVENT_LIST_OPEN PIANO_ROLL_OPEN",
        "eq(r.MIDIEditor_GetActive()==nil,true)",
        "",
        "",
    ),
    (
        "Key focus: to the piano roll and back",
        "one",
        'edit() run"FOCUS_MAIN" if r.BR_Win32_GetFocus()==r.MIDIEditor_GetActive() then error("test") end',
        "FOCUS_NEXT",
        'eq(r.BR_Win32_GetFocus()==r.MIDIEditor_GetActive(),true) mrun"FOCUS_NEXT" eq(r.BR_Win32_GetFocus()==r.MIDIEditor_GetActive(),false) run"FOCUS_NEXT" mrun"FOCUS_MAIN" eq(r.BR_Win32_GetFocus()==r.MIDIEditor_GetActive(),false) eq(r.GetCursorContext(),1)',
        "",
        "",
    ),
    (
        "Key focus without a piano roll: the regions get the keys",
        "automation",
        'r.SetCursorContext(2,env(3,"Volume"))',
        "FOCUS_NEXT",
        "eq(r.GetCursorContext(),1)",
        "",
        "",
    ),
    (
        "Next plug-in setting of the instrument",
        "one",
        "touch(1) W=P1(1)",
        "PRESET_NEXT",
        'if P1(1)==W then error("same") end',
        "Plug-in preset",
        "1",
    ),
    (
        "Previous plug-in setting: the one before",
        "one",
        'touch(1) run"PRESET_NEXT" run"PRESET_NEXT" W=P1(1) run"PRESET_NEXT" if P1(1)==W then error("test") end',
        "PRESET_PREV",
        "eq(P1(1),W)",
        "Plug-in preset",
        "1",
    ),
    (
        "Plug-in setting of a track without plug-ins",
        "one",
        "touch(3) for i=r.TrackFX_GetCount(T(3))-1,0,-1 do r.TrackFX_Delete(T(3),i) end",
        "PRESET_PREV PRESET_NEXT",
        "",
        "",
        "",
    ),
    (
        "Plug-in setting without a selected track",
        "nothing",
        "touch(1) tsel()",
        "PRESET_NEXT PRESET_PREV",
        "",
        "",
        "",
    ),
    (
        "Plug-in setting: of the selected track, also when another one was touched last",
        "one",
        "touch(1) tsel(2) W=P1(1)",
        "PRESET_NEXT",
        "eq(P1(1),W)",
        "Plug-in preset",
        "2",
    ),
    # twice, so that the text after Undo is not compared: an open window of ReaEQ writes its picture
    # into it; its values and the setting do come back (looked at)
    *(
        (
            f"Next plug-in setting: the window of {n} has the focus, another track is selected",
            "one",
            f'local M=r.GetMasterTrack(0) r.TrackFX_AddByName(M,"ReaComp",false,-1) MP=function() return (select(2,r.TrackFX_GetPreset(M,0,""))) end W={{P1(1),P1(2),MP()}} touch(3) r.TrackFX_Show({t},0,3) @@ ',
            "PRESET_NEXT PRESET_NEXT",
            f'local now,o={{P1(1),P1(2),MP()}},{{}} for i=1,3 do if now[i]~=W[i] then o[#o+1]=i end end eq(table.concat(o," "),"{i}")',
            "Plug-in preset",
            may,
        )
        for n, t, i, may in (
            ("track 1", "T(1)", 1, "1"),
            ("track 2", "T(2)", 2, "2"),
            ("the master", "M", 3, "master"),
        )
    ),
    (
        "Display with and without divisions",
        "one",
        'r.SetExtState("ReaPertino","lcd_divisions","0",false)',
        "LCD_DIVISIONS",
        'eq(r.GetExtState("ReaPertino","lcd_divisions"),"1") run"LCD_DIVISIONS" eq(r.GetExtState("ReaPertino","lcd_divisions"),"0")',
        "",
        "",
    ),
    (
        "Z in the piano roll: the selected notes, then all",
        "one",
        'edit({2000,2500,60,true},{3000,4000,61,true},{10000,10100,62}) function Q() local _,c=r.GetItemStateChunk(I(3,2),"",false) local a,z=c:match("CFGEDITVIEW (%S+) (%S+)") return tonumber(a),tonumber(z) end',
        "*ZOOM_TOGGLE",
        'local a,z=Q() mrun"ZOOM_TOGGLE" local b,y=Q() if a<1800 or a>2000 or b>0 or y>z/4 then error(a.." "..z.." | "..b.." "..y) end mrun"ZOOM_TOGGLE" eq((Q()),a)',
        "",
        "",
    ),
]


def load(rep, part, words, verbose):
    with project_lab(only={c[1] for c in CASES[part]}) as p:
        for c in CASES[part]:
            # REAPER's own there: it does not know which setting of ReaEQ is on, the next one is
            # always the second
            if VERSION < 7021 and c[0].startswith("Previous plug-in setting"):
                continue
            if all(w in c[0] for w in words):
                case(rep, p, c, verbose)
        w = [
            x
            for x in p.r.windows().split("), (")
            if "MIDI take" in x or "rror" in x or "control" in x
        ]
        p.lua(
            "if r.MIDIEditor_GetActive() then r.MIDIEditor_OnCommand(r.MIDIEditor_GetActive(),2) end"
        )
        rep.check("no error window", not [x for x in w if "MIDI take" not in x], w)


def parts_of(s):
    """{track number, marker, tempo, cycle, master: text}. Tracks are found again by their id, so that a new track does not change the others. A send names its track by number: by id here"""
    o, ids, k = {}, {}, None
    no = [l for l in s["project"].split("\n") if l.startswith("TRACKID")]
    for l in s["project"].split("\n"):
        if l.startswith("AUXRECV"):
            q = l.split(" ")
            l = " ".join([q[0], no[int(q[1])], *q[2:]])
        w = l.split(" ")[0]
        if w == "==":
            k = l[3:].replace("track ", "")
        elif w in ("marker", "tempo", "cycle"):
            k = w
        o.setdefault(k, []).append("" if w == "==" else l)
        if w == "TRACKID":
            ids[l] = k
    return o, ids


def changed(a, b):
    (x, i), (y, j) = parts_of(a), parts_of(b)
    o = set()
    for t, k in i.items():
        if t not in j or x[k] != y[j[t]]:
            o.add(k)
    if set(j) - set(i):
        o.add("+")
    return o | {k for k in ("master", "marker", "tempo", "cycle") if x.get(k) != y.get(k)}


def plain(x):
    """without what REAPER writes differently at times, for example after an Undo or Redo: an empty list of plug-ins, a line for recording into lanes, two for a region that was open in the piano roll, the selection of an automation item (sixth number)"""
    return re.sub(
        r"(POOLEDENVINST(?: \S+){5}) [01]",
        r"\1 -",
        x.replace("<FXCHAIN\n>\n", "")
        .replace("LANEREC -1 -1 -1 0\n", "")
        .replace("KEYSNAP 0\nTRACKSEL 0\n", ""),
    )


def unselected(x):
    """without the selected tracks and regions: selecting is no undo step in this installation, so REAPER's Undo leaves both as they are"""
    return {
        **x,
        "select": "\n".join(
            l for l in x["select"].split("\n") if " SEL " not in l and " is selected" not in l
        ),
    }


def case(rep, p, c, verbose):
    what, state, prep, cmd, post, step, may = c
    t = time.time()
    p.load(state)
    prep, _, late = (" " + prep).partition(" @ ")
    # a window that was opened gets the focus a moment later
    if " @@" in prep:
        first, _, prep = prep.partition(" @@")
        p.lua(HELP + first)
        p.r.rounds(3)
    # a command that changes nothing must leave Undo and Redo alone also when something changed
    # right before that is no step yet, as a click on a region: REAPER would take it into a step of
    # the command. The pan of the master stands for it
    if not step:
        late += ' r.SetMediaTrackInfo_Value(r.GetMasterTrack(0),"D_PAN",.1)'
    go = " ".join(f'mrun"{x[1:]}"' if x[0] == "*" else f'run"{x}"' for x in cmd.split())
    res = p.lua(
        HELP
        + f"""local out={{}} local ok,e=xpcall(function() {prep}
      r.Undo_BeginBlock() r.SetMediaTrackInfo_Value(T(11),"I_NCHAN",4) r.Undo_EndBlock("base",-1) r.Undo_BeginBlock() r.SetMediaTrackInfo_Value(T(11),"I_NCHAN",6) r.Undo_EndBlock("later",-1) r.Undo_DoUndo2(0) {late} r.UpdateArrange()
      out[1]=snap() {go} out[2]=snap() local ok,e=xpcall(function() {post} end,function(e) return tostring(e) end)
      if {"true" if step else "false"} then r.Undo_DoUndo2(0) out[3]=snap() r.Undo_DoRedo2(0) out[4]=snap() end if not ok then error(e,0) end end,function(e) return tostring(e) end)
      return (ok and "" or tostring(e)).."\\2"..table.concat(out,"\\2")""",
        40,
    ).split("\2")
    err, *s = res
    s = [dict(zip(PARTS, plain(x).split("\1"))) for x in s]
    T = lambda x, good, info="": rep.check(f"{what}{x}", good, info)
    T("", not err, err[:400])
    if len(s) < 2:
        return
    a, b = s[:2]
    if may != "?":
        may = set(may.split())
        got = changed(a, b) | ({"place"} if a["place"] != b["place"] else set())
        T(
            ": nothing else changes, and what should does",
            got == may,
            f"changed {sorted(got)}, expected {sorted(may)}; {diff(a, b)[:6]}",
        )
    if step:
        T(
            ": one named step",
            b["undo"] == (step[1:] if step[0] == "=" else "ReaPertino: " + step) + "|nil",
            b["undo"],
        )
        # REAPER arms a track with automatic arming when it gets selected, not when Redo brings it
        # back
        if len(s) == 4 and len(cmd.split()) == 1:
            T(": Undo gives back everything", not diff(a, s[2]), diff(a, s[2]))
            arm = [
                {"project": re.sub("\\nREC [01] ", "\\nREC - ", x["project"])} for x in (b, s[3])
            ]
            T(": Redo gives the result", not diff(*arm), diff(*arm))
        if may == set() and len(s) == 4:
            T(
                ": Undo gives back the marquee and the selected notes",
                not diff(unselected(a), unselected(s[2]), "select"),
                diff(a, s[2], "select"),
            )
            T(": Redo selects again", not diff(b, s[3], "select"), diff(b, s[3], "select"))
        if len(s) == 4 and len(cmd.split()) == 1:
            T(": one Undo is enough", s[2]["undo"].startswith("base|"), s[2]["undo"])
    else:
        T(": no step, Redo stays", b["undo"] == "base|later", b["undo"])
    if verbose:
        print(f"  {time.time() - t:.2f} s {what}")


def main():
    v = "-v" in sys.argv
    a = [x for x in sys.argv[1:] if x != "-v"]
    part = a[:1] if a and a[0] in ALL else list(ALL)
    rep = Report("results tracks " + (" ".join(part) if len(part) == 1 else "all"))
    for n in part:
        ALL[n](rep, n, a[1:], v)
    return rep.end()


def windows(rep, part, words, verbose):
    """commands with a dialog, a menu or a layout, with real keys and the real mouse: the names of markers and the menus of the piano roll | the nine screensets | export of all tracks"""
    import wave
    from test_context_menus import Mouse

    BASE = 'r.Undo_BeginBlock() r.SetMediaTrackInfo_Value(T(11),"I_NCHAN",4) r.Undo_EndBlock("base",-1) r.Undo_BeginBlock() r.SetMediaTrackInfo_Value(T(11),"I_NCHAN",6) r.Undo_EndBlock("later",-1) r.Undo_DoUndo2(0) '
    with project_lab(only={"one", "hidden", "automation"}, ini={"screenset_autosave": 1}) as p:
        r = p.r
        m = Mouse(r)
        k = m.k
        k.numlock()
        T = rep.check
        shown = lambda n: n in r.windows()
        L = lambda c: p.lua(HELP + c)

        def new(state, prep=""):
            p.load(state)
            wait(lambda: state + " - REAPER" in r.windows(), 10, 0.1)
            r.xkey("focus:REAPER v7")
            k.move(900, 700)
            L(prep)

        def key(ch, window):
            k.press(ch)
            ok = wait(lambda: shown(window), 12, 0.1)
            time.sleep(0.4)
            # the next keys would go to the regions
            if not ok:
                raise RuntimeError(f'{ch}: no window "{window}"')
            return ok

        def word(s):
            k.press("cmd+a")
            [k.press(x) for x in s]
            k.press("enter")
            wait(lambda: not shown("Edit Marker"), 8, 0.1)
            time.sleep(0.2)

        def same(what, a, may=set()):
            b = p.snap()
            got = changed(a, b) | ({"place"} if a["place"] != b["place"] else set())
            T(what, got == may, f"{sorted(got)} {diff(a, b)[:6]}")
            return b

        if part == "dialogs":
            at = 'return marks().." "..g(cur())'
            new("one", 'r.AddProjectMarker2(0,false,30,0,"far",-1,0) ' + BASE + "cur_to(12)")
            a = p.snap()
            T(
                "Shift+' asks for the name of the marker",
                key("shift+apostrophe", "Edit Marker"),
                r.windows(),
            )
            word("neu")
            T(
                "... of the last one before the playhead, which stays",
                L(at) == "neu@8 Chorus@16-24 far@30 12",
                L(at),
            )
            b = same("... nothing else changes", a, {"marker"})
            p.undo()
            T("... one step", not diff(a, p.snap()), diff(a, p.snap()))
            p.redo()
            T("... Redo gives the result", not diff(b, p.snap()), diff(b, p.snap()))
            new("one", BASE + "cur_to(5)")
            k.press("shift+apostrophe")
            time.sleep(1.5)
            T(
                "Shift+' in front of the first marker: no window, no step",
                not shown("Edit Marker") and p.snap()["undo"] == "base|later",
                p.snap()["undo"],
            )
            new("one", BASE + "cur_to(12)")
            a = p.snap()
            key("shift+apostrophe", "Edit Marker")
            k.press("escape")
            time.sleep(0.3)
            b = same("Shift+' and Esc: nothing changes", a)
            T("... no step, Redo stays", b["undo"] == "base|later", b["undo"])
            new("one", 'r.AddProjectMarker2(0,false,30,0,"far",-1,0) cur_to(12) at_mouse(26)')
            L('V(0,40) at_mouse(33) r.defer(function() run"MARKER_RENAME_HERE" end)')
            wait(lambda: shown("Edit Marker"), 12, 0.1)
            time.sleep(0.4)
            word("klick")
            T(
                "Rename Marker of the menu: the one at the click, not at the playhead",
                L(at) == "Verse@8 Chorus@16-24 klick@30 12",
                L(at),
            )
            new("one", BASE + "tsel(5) r.Main_OnCommand(40914,0) tsel(3)")
            a = p.snap()
            k.press("shift+enter")
            time.sleep(0.6)
            k.press("escape")
            time.sleep(0.4)
            b = same("Rename Track and Esc: nothing changes", a)
            T("... no step, Redo stays", b["undo"] == "base|later", b["undo"])
            k.press("shift+enter")
            time.sleep(0.6)
            k.press("cmd+a")
            [k.press(x) for x in "neu"]
            k.press("enter")
            time.sleep(0.4)
            T(
                "Rename Track: the selected one, not the one touched last",
                L("return names()").split(",")[2:5:2] == ["neu", "Kick In"],
                L("return names()"),
            )
            p.undo()
            T("... one step", not diff(a, p.snap()), diff(a, p.snap()))
            new(
                "one",
                "if ts(40621)==1 then r.Main_OnCommand(40621,0) end r.Main_OnCommand(40076,0) r.GetSet_LoopTimeRange2(0,true,false,1,2,false) cur_to(3) tsel(3)",
            )
            k.press("r")
            T(
                "Record with autopunch: for the range between the locators",
                wait(
                    lambda: (
                        p.lua(
                            'local a,b=r.GetSet_LoopTimeRange2(0,false,false,0,0,false) return a.." "..b'
                        )
                        == "8.0 16.0"
                    ),
                    5,
                    0.1,
                ),
                p.lua(
                    'local a,b=r.GetSet_LoopTimeRange2(0,false,false,0,0,false) return a.." "..b'
                ),
            )
            T(
                "... recording starts at the playhead, not at the cycle",
                wait(lambda: p.lua("return r.GetPlayState()&4") == "4", 5, 0.1)
                and float(p.lua("return r.GetPlayPosition()")) < 8,
                p.lua("return r.GetPlayPosition()"),
            )
            k.press("space")
            wait(lambda: p.lua("return r.GetPlayState()") == "0", 5, 0.1)
            p.lua("r.Main_OnCommand(40252,0)")
        # with the helper that runs in the background of the installation: REAPER's Undo does not
        # know that all automation is bypassed
        if part == "undo":
            import shutil

            shutil.copy(ROOT + "/menus/reapertino_control_bar_state.lua", f"{r.dir}/{SCR_DIR}/")
            new("one")
            p.lua(f'dofile(r.GetResourcePath().."/{SCR_DIR}/reapertino_control_bar_state.lua")')
            p.load("automation")
            L('W=level(3)..level(5) Q=tv(3,"D_VOL")..tv(5,"D_VOL")')
            ov = lambda n: wait(
                lambda: p.lua("return r.GetGlobalAutomationOverride()") == str(n), 5, 0.1
            )
            loud = lambda: L('return level(3)..level(5)==W and "same" or level(3)..level(5)')
            p.run("automation_off_all")
            T("All automation off: as loud as before", ov(6) and loud() == "same", loud())
            time.sleep(0.5)
            T("... it stays off", ov(6), "")
            p.undo()
            T(
                "... Undo: the automation counts again, as loud as before",
                ov(-1) and loud() == "same",
                loud(),
            )
            p.redo()
            T("... Redo: off again, as loud as before", ov(6) and loud() == "same", loud())
            p.run("automation_read_all")
            T(
                "... Read: the faders are back",
                ov(-1)
                and L('return Q==tv(3,"D_VOL")..tv(5,"D_VOL") and "same" or "no"') == "same"
                and loud() == "same",
                loud(),
            )
            p.undo()
            T("... Undo of Read: off, as loud as before", ov(6) and loud() == "same", loud())
            p.load("one")
            time.sleep(0.5)
            p.lua("r.SetGlobalAutomationOverride(6)")
            p.lua('r.SetMediaTrackInfo_Value(T(1),"D_PAN",.4) r.Undo_OnStateChange("x")')
            time.sleep(0.6)
            T("A bypass that you switched on yourself stays", ov(6), "")
            p.lua("r.SetGlobalAutomationOverride(-1)")
        if part == "screensets":
            look = lambda: p.lua("return ts(40078)..ts(40259)")
            new("one")

            def layout(a, b):
                p.lua(
                    f"for c,w in pairs{{[40078]={a},[40259]={b}}} do if ts(c)~=w then r.Main_OnCommand(c,0) end end"
                )
                time.sleep(0.2)

            plan = [(n % 2, int(n % 3 != 0)) for n in range(1, 10)]
            for n, x in enumerate(plan, 1):
                layout(*x)
                T(
                    f"Screenset {n}, the first time: asks for a name",
                    key(str(n), f"Save Windows Screenset #{n}"),
                    r.windows(),
                )
                k.press("enter")
                wait(lambda: not shown("Save Windows"), 8, 0.1)
                time.sleep(0.2)
            t = open(r.dir + "/reaper-screensets.ini").read()
            full = [
                int(a)
                for a, b in re.findall(
                    r"\[sset(\d+)\][^\[]*?\nmask=(-?\d+)", t.replace("layouts=[", "")
                )
                if b != "0"
            ]
            T("... nine of them are stored", full == list(range(9)), full)
            for n in (1, 2, 3, 4, 5, 6, 7, 8, 9, 3, 8):
                k.press(str(n))
                x = "".join(map(str, plan[n - 1]))
                T(
                    f"Screenset {n}: mixer and transport as they were",
                    wait(lambda: look() == x, 8, 0.1) and "Save Windows" not in r.windows(),
                    (look(), x),
                )
            k.press("1")
            time.sleep(0.4)
            layout(0, 0)
            k.press("2")
            time.sleep(0.4)
            k.press("1")
            T("The layout that you leave is kept", wait(lambda: look() == "00", 3, 0.1), look())
        if part == "export":
            new(
                "hidden",
                f'r.GetSetProjectInfo(0,"RENDER_SETTINGS",32,true) r.GetSetProjectInfo_String(0,"RENDER_PATTERN","mix",true) r.GetSetProjectInfo_String(0,"RENDER_FILE","{r.dir}/wav",true) r.GetSet_LoopTimeRange2(0,true,false,1,2,false)',
            )
            src = 'return math.floor(r.GetSetProjectInfo(0,"RENDER_SETTINGS",0,false))..(select(2,r.GetSetProjectInfo_String(0,"RENDER_PATTERN","",false)))'
            a = p.snap()
            names = set(L("return names()").split(","))
            T(
                "Ctrl+Shift+E opens the render window",
                key("shift+cmd+e", "Render to File"),
                r.windows(),
            )
            k.press("enter")
            wait(
                lambda: (
                    os.path.isdir(r.dir + "/wav")
                    and len(os.listdir(r.dir + "/wav")) == 12
                    and not shown("Rendering to")
                ),
                30,
                0.2,
            )
            time.sleep(0.5)
            f = sorted(os.listdir(r.dir + "/wav")) if os.path.isdir(r.dir + "/wav") else []
            T(
                "... one file per track with its name, also of the closed stack and the hidden track",
                {x[:-4] for x in f} == names and len(f) == 12,
                f,
            )
            d = (
                [
                    wave.open(f"{r.dir}/wav/{x}").getnframes()
                    / wave.open(f"{r.dir}/wav/{x}").getframerate()
                    for x in f
                ]
                if f
                else [0]
            )
            e = float(p.lua("return r.GetProjectLength(0)"))
            T(
                "... each as long as the project",
                min(d) >= e - 0.01 and max(d) - min(d) < 0.01,
                (d, e),
            )
            for _ in range(3):
                k.press("escape")
                time.sleep(0.3)
            T(
                "... afterwards the source is your own again",
                wait(lambda: p.lua(src) == "32mix", 5, 0.1),
                p.lua(src),
            )
            same("... the project is as before", a)
            T(
                "... the same tracks are selected as before",
                wait(lambda: L("return trk()") == "3", 5, 0.1),
                L("return trk()"),
            )
        if part == "dialogs":
            tree = lambda n: [
                (x, None) if x != "-" else None
                for x in p.lua(
                    f'local o={{}} for _,e in ipairs(dofile(r.GetResourcePath().."/{SCR_DIR}/reapertino_menus.lua").{n}) do o[#o+1]=e and e[2] or "-" end return table.concat(o,"\\n")'
                ).split("\n")
            ]

            def choose(n, entry):
                t = tree(n)
                p.lua(f'r.defer(function() mrun"{n.upper()}" end)')
                ok = wait(m.menus, 4, 0.1) and m.choose(t, entry)
                time.sleep(0.4)
                return ok

            A = "edit({900,1500,60,true},{1800,2400,64}) "
            for n, entry, test, good in (
                ("midi_menu_edit", "Select All", "return N()", "*900-1500 *1800-2400"),
                ("midi_menu_edit", "Select Highest Notes", "return N()", "*900-1500 1800-2400"),
                (
                    "midi_menu_functions",
                    "Transpose +12",
                    'return select(7,r.MIDI_GetNote(mt(),0)).." "..select(7,r.MIDI_GetNote(mt(),1))',
                    "72 64",
                ),
                (
                    "midi_menu_view",
                    "Collapse Mode",
                    "return r.GetToggleCommandStateEx(32060,40454)",
                    "1",
                ),
                ("midi_menu_quantize", "1/8 Note", "return N()", "*960-1560 1800-2400"),
                ("midi_menu_quantize", "Half Way to Grid", "return N()", "*930-1530 1800-2400"),
                ("midi_menu_snap", "1/8", "return g((r.MIDI_GetGrid(mt())))", "0.5"),
                ("midi_menu_snap", "Triplet", "return g((r.MIDI_GetGrid(mt())))", "0.166667"),
            ):
                new("one", A)
                k.move(700, 500)
                ok = choose(n, entry)
                x = L(test)
                T(f"{n}, {entry}", bool(ok) and x == good, (ok, x, good))
            new("one", A + BASE)
            k.move(700, 500)
            a = p.snap()
            for n in ("edit", "functions", "view", "quantize", "snap"):
                p.lua(f'r.defer(function() mrun"MIDI_MENU_{n.upper()}" end)')
                T(f"midi_menu_{n} and Esc", bool(wait(m.menus, 4, 0.1)))
                k.press("escape")
                wait(lambda: not m.menus(), 3)
            b = same("... change nothing", a)
            T("... no step, Redo stays", b["undo"] == "base|later", b["undo"])


def bare(rep, part, words, verbose):
    """a REAPER without the SWS extension: commands that need it do nothing, without an error and without a step"""
    with lab(files=files("dark13"), sws=False, ini={"undomaxmem": 256, "undomask": 0}) as r:
        r.close_about()
        p = Project(r)
        p.build(["one"])
        T = rep.check
        T(
            "SWS is not there",
            p.lua('return tostring(r.APIExists("SNM_SetIntConfigVar"))') == "false",
        )
        r.rounds(1)  # its counter must run before a window of an error stands in the way
        for c, n in (
            ("POINT_HERE", "A double click on an automation line"),
            ("TIMEBASE_BEATS", "Time base BEATS"),
            ("TIMEBASE_TIME", "Time base TIME"),
        ):
            p.load("one")
            a = p.lua(
                'r.Undo_BeginBlock() r.SetMediaTrackInfo_Value(T(11),"I_NCHAN",4) r.Undo_EndBlock("base",-1) r.Undo_BeginBlock() r.SetMediaTrackInfo_Value(T(11),"I_NCHAN",6) r.Undo_EndBlock("later",-1) r.Undo_DoUndo2(0) r.SetMediaTrackInfo_Value(r.GetMasterTrack(0),"D_PAN",.1) return undo().."|"..tostring(r.Undo_CanRedo2(0))'
            )
            # deferred: an error of the command must not end the bridge
            p.lua(f'r.defer(function() run"{c}" end)')
            r.rounds(3)
            w = [x for x in r.windows().split("'") if "rror" in x]
            T(n + " without SWS: no error window", not w, w)
            for _ in w:
                r.xkey("focus:" + w[0], "Escape", "sleep:0.3")
            b = p.lua('return undo().."|"..tostring(r.Undo_CanRedo2(0))')
            T(n + " without SWS: no step, Redo stays", a == b == "base|later", (a, b))


ALL = {
    **{n: load for n in CASES},
    "bare": bare,
    **{n: windows for n in ("dialogs", "undo", "screensets", "export")},
}
if __name__ == "__main__":
    sys.exit(main())
