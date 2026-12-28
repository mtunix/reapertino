#!/usr/bin/env python3
"""Runs the scripts of the key map on the demo project and compares the project before and after.

  test_scripts.py [arrange|tracks|regions|midi|marquee|edit|notes|review] [-v]      without a name: all, one after the other

Every case starts from the same saved project. The commands run through their key map ids, as after an installation.
Demo project: 120 bpm, so a bar lasts 2 s; track 3 is selected and holds regions at 6, 14 (selected) and 22 s, each 6 s long;
track 12 holds one audio region from 2 to 12 s; cycle 8-16 s on; marker at 8 s, region (section) 16-24 s; playhead at 4 s."""

import ast
from common import *

KIT = r"""
local r=reaper
function near(a,b,d) return math.abs(a-b)<(d or 1e-4) end
function run(n) local c=r.NamedCommandLookup("_RSREAPERTINO_"..n); if c==0 then error("no command "..n) end r.Main_OnCommand(c,0) end
function mrun(n) local c=r.NamedCommandLookup("_RSREAPERTINO_"..n.."_MIDI"); if c==0 then error("no command "..n) end r.MIDIEditor_OnCommand(r.MIDIEditor_GetActive(),c) end
function T(i) return r.GetTrack(0,i-1) end
function I(t,i) return r.GetTrackMediaItem(T(t),i-1) end
function P(it) return r.GetMediaItemInfo_Value(it,"D_POSITION") end
function L(it) return r.GetMediaItemInfo_Value(it,"D_LENGTH") end
function loc() return r.GetSet_LoopTimeRange(false,true,0,0,false) end
function setloc(a,b) r.GetSet_LoopTimeRange(true,true,a,b,false) end
function cur() return r.GetCursorPosition() end
function sel(...) r.SelectAllMediaItems(0,false) for _,x in ipairs{...} do r.SetMediaItemSelected(x,true) end end
function seltxt() local o={} for i=0,r.CountSelectedMediaItems(0)-1 do local x=r.GetSelectedMediaItem(0,i) o[#o+1]=math.floor(r.GetMediaTrackInfo_Value(r.GetMediaItem_Track(x),"IP_TRACKNUMBER"))..":"..P(x) end return table.concat(o," ") end
function tsel(...) r.Main_OnCommand(40297,0) for _,x in ipairs{...} do r.SetTrackSelected(T(x),true) end end
function solos() local o={} for i=1,r.CountTracks(0) do if r.GetMediaTrackInfo_Value(T(i),"I_SOLO")>0 then o[#o+1]=i end end return table.concat(o," ") end
function eq(a,b,w) if type(a)=="number" and type(b)=="number" then a=string.format("%.4f",a) b=string.format("%.4f",b) end if tostring(a)~=tostring(b) then error((w or "").." got "..tostring(a).." wanted "..tostring(b),2) end end
function tv(t,k) return r.GetMediaTrackInfo_Value(T(t),k) end
function undo() return tostring(r.Undo_CanUndo2(0)) end
function env(t,n) return r.GetTrackEnvelopeByName(T(t),n) end
function vis(e) local _,v=r.GetSetEnvelopeInfo_String(e,"VISIBLE","",false) return v end
function mt() return r.MIDIEditor_GetTake(r.MIDIEditor_GetActive()) end
function nsel() local tk=mt() local _,n=r.MIDI_CountEvts(tk) local o={} for i=0,n-1 do local _,s=r.MIDI_GetNote(tk,i) if s then o[#o+1]=i end end return table.concat(o," ") end
function msel(...) local tk=mt() local _,n=r.MIDI_CountEvts(tk) for i=0,n-1 do r.MIDI_SetNote(tk,i,false,nil,nil,nil,nil,nil,nil,true) end for _,i in ipairs{...} do r.MIDI_SetNote(tk,i,true,nil,nil,nil,nil,nil,nil,true) end end
"""
KIT += r"""function ts(i) return r.GetToggleCommandState(i) end function its(t) local o={} for i=1,r.CountTrackMediaItems(T(t)) do o[#o+1]=string.format("%.4g+%.4g",P(I(t,i)),L(I(t,i))) end return table.concat(o," ") end
function trk() local o={} for i=1,r.CountTracks(0) do if tv(i,"I_SELECTED")>0 then o[#o+1]=i end end return table.concat(o," ") end
function rz(...) for i=1,r.CountTracks(0) do r.GetSetMediaTrackInfo_String(T(i),"P_RAZOREDITS","",true) end for _,x in ipairs{...} do r.GetSetMediaTrackInfo_String(T(x[1]),"P_RAZOREDITS",x[2].." "..x[3]..' ""',true) end end
function rs() local o={} for i=1,r.CountTracks(0) do local _,s=r.GetSetMediaTrackInfo_String(T(i),"P_RAZOREDITS","",false) for a,b in s:gmatch("([%d%.]+) ([%d%.]+)") do o[#o+1]=string.format("%d:%.6g+%.6g",i,a,b) end end return table.concat(o," ") end
function clicks() local p=os.getenv("RP_OUT").."/clicks.wav" local f=io.open(p,"wb") local sr,n=8000,80000 f:write("RIFF",string.pack("<I4",36+n*2),"WAVEfmt ",string.pack("<I4I2I2I4I4I2I2",16,1,1,sr,sr*2,2,16),"data",string.pack("<I4",n*2))
  local b={} for i=0,n-1 do local k=i%sr b[#b+1]=string.pack("<i2",math.floor(28000*math.exp(-k/200)*math.sin(k*1.1))) end f:write(table.concat(b)) f:close()
  local it=I(12,1) r.SetMediaItemTake_Source(r.GetActiveTake(it),r.PCM_Source_CreateFromFile(p)) r.Main_OnCommand(40047,0) end
function ed() run"PIANO_ROLL_OPEN" end function nn(i) local _,s,m,a,b=r.MIDI_GetNote(mt(),i) return a.." "..b end
"""
UNDO = lambda n: f' eq(undo(),"ReaPertino: {n}","undo step") r.Undo_DoUndo2(0)'
CASES = {
    "arrange": [
        (
            "U takes the selected region",
            'run"CYCLE_SELECTION" local a,b=loc() eq(a,14) eq(b,20) eq(r.GetSetRepeat(-1),1)',
        ),
        (
            "U switches the cycle on",
            'r.GetSetRepeat(0) run"CYCLE_SELECTION" eq(r.GetSetRepeat(-1),1)',
        ),
        (
            "U without a selection changes nothing",
            'sel() setloc(8,16) run"CYCLE_SELECTION" local a,b=loc() eq(a,8) eq(b,16)',
        ),
        (
            "U prefers the marquee",
            'r.GetSetMediaTrackInfo_String(T(5),"P_RAZOREDITS",\'3.0 5.0 ""\',true) run"CYCLE_SELECTION" local a,b=loc() eq(a,3) eq(b,5)',
        ),
        (
            "Command-U rounds to bars",
            'r.SetMediaItemInfo_Value(I(3,2),"D_POSITION",14.5) r.SetMediaItemInfo_Value(I(3,2),"D_LENGTH",4.8) run"CYCLE_SELECTION_BARS" local a,b=loc() eq(a,14) eq(b,20)',
        ),
        (
            "double and halve the cycle",
            'run"CYCLE_DOUBLE" local a,b=loc() eq(a,8) eq(b,24) run"CYCLE_HALVE" run"CYCLE_HALVE" a,b=loc() eq(a,8) eq(b,12)',
        ),
        (
            "locator in/out",
            'r.SetEditCurPos(10.3,false,false) run"LOCATOR_IN" local a,b=loc() eq(a,10.3) eq(b,16) r.SetEditCurPos(12.9,false,false) run"LOCATOR_OUT_BAR" a,b=loc() eq(a,10.3) eq(b,12) r.SetEditCurPos(6.9,false,false) run"LOCATOR_IN_BAR" a,b=loc() eq(a,6) eq(b,12) r.SetEditCurPos(5,false,false) run"LOCATOR_OUT" a,b=loc() eq(b,5)',
        ),
        (
            "next marker",
            'run"MARKER_NEXT" eq(cur(),8) local a,b=loc() eq(a,8) eq(b,16) run"MARKER_NEXT" eq(cur(),16) a,b=loc() eq(a,16) eq(b,24) run"MARKER_PREV" eq(cur(),8)',
        ),
        (
            "cycle by marker",
            'r.SetEditCurPos(18,false,false) r.GetSetRepeat(0) run"CYCLE_MARKER" local a,b=loc() eq(a,16) eq(b,24) eq(r.GetSetRepeat(-1),1) eq(cur(),18) run"CYCLE_MARKER_PREV" a,b=loc() eq(a,16)',
        ),
        (
            "marker on the nearest bar",
            'r.SetEditCurPos(4.9,false,false) run"MARKER_ROUNDED" local _,_,p=r.EnumProjectMarkers3(0,0) eq(p,4) ',
        ),
        (
            "one bar forward and back",
            'r.SetEditCurPos(4.5,false,false) run"FORWARD" eq(cur(),6) run"REWIND" eq(cur(),4) r.SetEditCurPos(4.5,false,false) run"REWIND" eq(cur(),4) run"FAST_FORWARD" eq(cur(),20) run"FAST_REWIND" eq(cur(),4) run"FAST_REWIND" eq(cur(),0)',
        ),
        (
            "bars follow the time signature",
            'r.SetTempoTimeSigMarker(0,-1,4,-1,-1,120,3,4,false) r.SetEditCurPos(4,false,false) run"FORWARD" eq(cur(),5.5)',
        ),
        (
            "stop twice returns to the cycle",
            'run"STOP" eq(cur(),8) r.GetSetRepeat(0) run"STOP" eq(cur(),0)',
        ),
        (
            "go to the end of the last region",
            'r.AddProjectMarker2(0,false,40,0,"x",9,0) run"GOTO_LAST_END" eq(cur(),28)',
        ),
        (
            "go to selection",
            'run"GOTO_SELECTION_END" eq(cur(),20) run"GOTO_SELECTION_START" eq(cur(),14)',
        ),
        (
            "autopunch",
            'local v=function() return r.GetToggleCommandState(40076) end local a=v() run"AUTOPUNCH" eq(v(),1-a) run"AUTOPUNCH" eq(v(),a)',
        ),
        (
            "zoom to the selection and back",
            'r.GetSet_ArrangeView2(0,true,0,0,1,25) run"ZOOM_TOGGLE" local a,b=r.GetSet_ArrangeView2(0,false,0,0,0,0) if not(a>13 and a<14 and b>20 and b<21) then error(a.." "..b) end run"ZOOM_TOGGLE" a,b=r.GetSet_ArrangeView2(0,false,0,0,0,0) if not(near(a,1,.1) and near(b,25,.1)) then error(a.." "..b) end',
        ),
        (
            "zoom to everything without a selection",
            'sel() r.GetSet_ArrangeView2(0,true,0,0,10,12) run"ZOOM_TOGGLE" local a,b=r.GetSet_ArrangeView2(0,false,0,0,0,0) if a>.1 or b<27.9 then error(a.." "..b) end',
        ),
        (
            "zoom memories",
            'r.adjustZoom(40,1,true,-1) local h=T(1) and tv(1,"I_TCPH") run"ZOOM_SAVE_1" r.adjustZoom(90,1,true,-1) r.Main_OnCommand(40111,0) r.Main_OnCommand(40111,0) if tv(1,"I_TCPH")==h then error("no zoom") end run"ZOOM_SAVE_2" run"ZOOM_RECALL_1" eq(r.GetHZoomLevel(),40) eq(tv(1,"I_TCPH"),h) run"ZOOM_RECALL_2" eq(r.GetHZoomLevel(),90) run"ZOOM_RECALL_3" eq(r.GetHZoomLevel(),90)',
        ),
        (
            "nudge value",
            'run"NUDGE_BEAT" run"NUDGE_RIGHT" eq(P(I(3,2)),14.5) run"NUDGE_BAR" run"NUDGE_RIGHT" eq(P(I(3,2)),16.5) run"NUDGE_LEFT" eq(P(I(3,2)),14.5) run"NUDGE_10MS" run"NUDGE_LEFT" eq(P(I(3,2)),14.49) run"NUDGE_1MS" run"NUDGE_LEFT" eq(P(I(3,2)),14.489) run"NUDGE_TICK" run"NUDGE_RIGHT" run"NUDGE_SAMPLE" run"NUDGE_RIGHT" run"NUDGE_FRAME" run"NUDGE_RIGHT" if not near(P(I(3,2)),14.489+2/3840+1/44100+1/30,2e-3) then error(P(I(3,2))) end run"NUDGE_DIVISION"',
        ),
        (
            "nudge the length",
            'run"NUDGE_BEAT" run"NUDGE_LONGER" eq(L(I(3,2)),6.5) run"NUDGE_SHORTER" run"NUDGE_SHORTER" eq(L(I(3,2)),5.5) eq(P(I(3,2)),14)'
            + UNDO("Nudge length")
            + " eq(L(I(3,2)),6)",
        ),
    ],
    "tracks": [
        (
            "Option-S clears and recalls solo",
            'r.SetMediaTrackInfo_Value(T(2),"I_SOLO",2) r.SetMediaTrackInfo_Value(T(5),"I_SOLO",1) run"SOLO_RECALL" eq(solos(),"") run"SOLO_RECALL" eq(solos(),"2 5") eq(tv(2,"I_SOLO"),2)',
        ),
        (
            "Command-D copies settings, not regions",
            'local n=r.CountTracks(0) run"DUPLICATE_TRACK" eq(r.CountTracks(0),n+1) eq(r.CountTrackMediaItems(T(4)),0) eq(r.CountTrackMediaItems(T(3)),3) eq(r.TrackFX_GetCount(T(4)),2) eq(tv(4,"D_VOL"),tv(3,"D_VOL")) eq(tv(4,"I_CUSTOMCOLOR"),tv(3,"I_CUSTOMCOLOR"))'
            + UNDO("New track with duplicate settings")
            + " eq(r.CountTracks(0),n)",
        ),
        (
            "Command-D drops automation",
            'r.SetOnlyTrackSelected(T(3)) r.Main_OnCommand(40406,0) local e=env(3,"Volume") r.InsertEnvelopePoint(e,1,.2,0,0,false) r.InsertEnvelopePoint(e,2,.4,0,0,false) run"DUPLICATE_TRACK" e=env(4,"Volume") if e then eq(vis(e),"0") if r.CountEnvelopePoints(e)>1 then error("points "..r.CountEnvelopePoints(e)) end end if r.CountEnvelopePoints(env(3,"Volume"))<2 then error("source changed") end',
        ),
        (
            "Command-D on a stack keeps the folder structure",
            'tsel(4) run"DUPLICATE_TRACK" local o={} for i=0,r.CountTracks(0)-1 do o[#o+1]=r.GetTrackDepth(r.GetTrack(0,i)) end eq(table.concat(o," "),"0 0 0 0 1 1 1 0 1 1 1 0 0 0 0 0") for i=8,11 do eq(r.CountTrackMediaItems(T(i)),0,"regions on "..i) end',
        ),
        (
            "monitoring",
            'tsel(1,2) for i=1,2 do r.SetMediaTrackInfo_Value(T(i),"I_RECMON",0) end run"MONITOR" eq(tv(1,"I_RECMON"),1) eq(tv(2,"I_RECMON"),1) run"MONITOR" eq(tv(2,"I_RECMON"),0)',
        ),
        (
            "automation modes for all",
            'run"AUTOMATION_TOUCH_ALL" eq(r.GetTrackAutomationMode(T(1)),2) eq(r.GetTrackAutomationMode(T(12)),2) eq(r.GetGlobalAutomationOverride(),-1) run"AUTOMATION_OFF_ALL" eq(r.GetGlobalAutomationOverride(),6) run"AUTOMATION_READ_ALL" eq(r.GetGlobalAutomationOverride(),-1) eq(r.GetTrackAutomationMode(T(5)),1) run"AUTOMATION_LATCH_ALL" eq(r.GetTrackAutomationMode(T(5)),4)',
        ),
        (
            "automation toggles",
            'tsel(5) run"AUTOMATION_LATCH_READ" eq(r.GetTrackAutomationMode(T(5)),4) run"AUTOMATION_LATCH_READ" eq(r.GetTrackAutomationMode(T(5)),1) run"AUTOMATION_OFF_READ" eq(r.GetTrackAutomationMode(T(5)),0) run"AUTOMATION_OFF_READ" eq(r.GetTrackAutomationMode(T(5)),1)',
        ),
        (
            "A shows and hides automation",
            'tsel(5) run"AUTOMATION_VIEW" local e=env(5,"Volume") if not e then error("no envelope") end eq(vis(e),"1") run"AUTOMATION_VIEW" e=env(5,"Volume") if e then eq(vis(e),"0") end eq(r.CountSelectedTracks(0),1)',
        ),
        (
            "A brings used automation back",
            'tsel(5) r.Main_OnCommand(40406,0) r.InsertEnvelopePoint(env(5,"Volume"),3,.5,0,0,false) tsel(7) run"AUTOMATION_VIEW" eq(vis(env(5,"Volume")),"0") run"AUTOMATION_VIEW" eq(vis(env(5,"Volume")),"1") eq(vis(env(7,"Volume")),"1")',
        ),
        (
            "cycle through used automation",
            'tsel(5) r.Main_OnCommand(40406,0) r.Main_OnCommand(40407,0) for _,n in ipairs{"Volume","Pan"} do r.InsertEnvelopePoint(env(5,n),3,.5,0,0,false) end local function s() local o="" for _,n in ipairs{"Volume","Pan"} do o=o..vis(env(5,n)) end return o end run"AUTOMATION_CYCLE" local a=s() run"AUTOMATION_CYCLE" local b=s() run"AUTOMATION_CYCLE" if not (a=="10" and b=="01" or a=="01" and b=="10") then error(a.." "..b) end eq(s(),a)',
        ),
        (
            "delete automation",
            'tsel(5) r.Main_OnCommand(40406,0) local e=env(5,"Volume") for i=1,4 do r.InsertEnvelopePoint(e,i,.5,0,0,false) end run"AUTOMATION_DEL_VISIBLE" if r.CountEnvelopePoints(env(5,"Volume"))>1 then error(r.CountEnvelopePoints(env(5,"Volume"))) end',
        ),
        (
            "open and close a stack",
            'tsel(4) run"STACK_CLOSE" eq(tv(4,"I_FOLDERCOMPACT"),2) run"STACK_OPEN" eq(tv(4,"I_FOLDERCOMPACT"),0) tsel(2) run"STACK_CLOSE" eq(tv(2,"I_FOLDERCOMPACT"),0)',
        ),
        (
            "flatten a stack",
            'tsel(4) local n=r.CountTracks(0) run"FLATTEN_STACK" eq(r.CountTracks(0),n-1) for i=1,n-1 do eq(r.GetTrackDepth(T(i)),0,"depth "..i) end local _,s=r.GetTrackName(T(4)) eq(s,"Kick In")'
            + UNDO("Flatten stack")
            + " eq(r.CountTracks(0),n) eq(r.GetTrackDepth(T(5)),1)",
        ),
        (
            "stack keys inside a stack",
            'tsel(6) run"STACK_CLOSE" eq(tv(4,"I_FOLDERCOMPACT"),2) run"STACK_OPEN" local n=r.CountTracks(0) run"FLATTEN_STACK" eq(r.CountTracks(0),n-1) eq(r.GetTrackDepth(T(5)),0)',
        ),
        (
            "flatten the inner of two stacks",
            'r.InsertTrackAtIndex(3,false) r.SetMediaTrackInfo_Value(T(4),"I_FOLDERDEPTH",1) r.SetMediaTrackInfo_Value(T(8),"I_FOLDERDEPTH",-2) tsel(5) eq(r.GetTrackDepth(T(6)),2) run"FLATTEN_STACK" eq(r.GetTrackDepth(T(5)),1) eq(r.GetTrackDepth(T(7)),1) eq(r.GetTrackDepth(T(8)),0)',
        ),
        (
            "hide tracks",
            'tsel(2,3) run"HIDE_TRACKS" eq(tv(2,"B_SHOWINTCP"),0) eq(tv(3,"B_SHOWINMIXER"),0) run"HIDE_VIEW" eq(tv(2,"B_SHOWINTCP"),1) run"HIDE_VIEW" eq(tv(3,"B_SHOWINTCP"),0) run"UNHIDE_ALL" eq(tv(2,"B_SHOWINTCP"),1) run"HIDE_VIEW" eq(tv(2,"B_SHOWINTCP"),1)',
        ),
        (
            "track zoom",
            'tsel(3) local h=tv(3,"I_TCPH") run"TRACK_ZOOM_TOGGLE" if tv(3,"I_TCPH")<h*1.5 then error(h.." "..tv(3,"I_TCPH")) end run"TRACK_ZOOM_TOGGLE" eq(tv(3,"I_TCPH"),h) run"TRACK_ZOOM_TOGGLE" run"TRACK_ZOOM_RESET" eq(tv(3,"I_TCPH"),h) run"TRACK_ZOOM_TOGGLE" run"TRACK_ZOOM_RESET_ALL" eq(tv(3,"I_TCPH"),h)',
        ),
        (
            "zoom the focused track",
            'r.Main_OnCommand(40297,0) r.SetOnlyTrackSelected(T(5)) r.Main_OnCommand(40914,0) local h=tv(5,"I_TCPH") run"TRACK_ZOOM_FOCUS" if tv(5,"I_TCPH")<h*1.5 then error(h.." "..tv(5,"I_TCPH")) end r.SetOnlyTrackSelected(T(6)) r.Main_OnCommand(40914,0) run"TRACK_ZOOM_FOCUS" eq(tv(5,"I_TCPH"),h) if tv(6,"I_TCPH")<h*1.5 then error("6") end run"TRACK_ZOOM_FOCUS" eq(tv(6,"I_TCPH"),h)',
        ),
        (
            "color and name",
            'sel(I(3,2)) r.SetMediaItemInfo_Value(I(3,2),"I_CUSTOMCOLOR",r.ColorToNative(1,2,3)|0x1000000) run"COLOR_TRACKS" eq(r.GetTrackColor(T(3))&0xFFFFFF,r.ColorToNative(1,2,3)) r.GetSetMediaItemTakeInfo_String(r.GetActiveTake(I(3,2)),"P_NAME","abc",true) run"NAME_TRACKS" local _,s=r.GetTrackName(T(3)) eq(s,"abc") r.GetSetMediaTrackInfo_String(T(3),"P_NAME","xyz",true) run"NAME_REGIONS" eq(r.GetTakeName(r.GetActiveTake(I(3,2))),"xyz")',
        ),
        (
            "preset keys",
            'tsel(1) r.SetOnlyTrackSelected(T(1)) r.Main_OnCommand(40914,0) local _,a=r.TrackFX_GetPreset(T(1),0) run"PRESET_NEXT" local _,b=r.TrackFX_GetPreset(T(1),0) if a==b then error("preset stays "..tostring(a)) end',
        ),
        (
            "Delete keeps tracks that hold regions",
            'sel() tsel(3) local n=r.CountTracks(0) run"DELETE" eq(r.CountTracks(0),n) tsel(4) ',
        ),
        (
            "Delete removes an empty track",
            'sel() r.InsertTrackAtIndex(0,false) tsel(1) local n=r.CountTracks(0) r.SetCursorContext(1,nil) run"DELETE" eq(r.CountTracks(0),n,"after a click among the regions") r.SetCursorContext(0,nil) run"DELETE" eq(r.CountTracks(0),n-1)',
        ),
    ],
    "regions": [
        (
            "Delete regions",
            'run"DELETE" eq(r.CountTrackMediaItems(T(3)),2)'
            + UNDO("Delete regions")
            + " eq(r.CountTrackMediaItems(T(3)),3)",
        ),
        (
            "Delete the marquee only",
            'r.GetSetMediaTrackInfo_String(T(1),"P_RAZOREDITS",\'3.0 5.0 ""\',true) run"DELETE" eq(r.CountTrackMediaItems(T(3)),3) eq(r.CountTrackMediaItems(T(1)),4)',
        ),
        (
            "Delete automation points first",
            'tsel(5) r.Main_OnCommand(40406,0) local e=env(5,"Volume") r.InsertEnvelopePoint(e,3,.5,0,0,true) r.SetCursorContext(2,e) local n=r.CountEnvelopePoints(e) run"DELETE" eq(r.CountTrackMediaItems(T(3)),3) eq(r.CountEnvelopePoints(env(5,"Volume")),n-1)',
        ),
        (
            "arrow keys",
            'run"SELECT_NEXT" eq(seltxt(),"3:22.0") run"SELECT_NEXT" eq(seltxt(),"3:22.0") run"SELECT_PREV" run"SELECT_PREV" eq(seltxt(),"3:6.0") run"SELECT_NEXT_ADD" eq(seltxt(),"3:6.0 3:14.0") run"SELECT_NEXT_ADD" eq(seltxt(),"3:6.0 3:14.0 3:22.0") eq(cur(),4)',
        ),
        (
            "arrow keys start at the playhead",
            'sel() r.SetOnlyTrackSelected(T(3)) r.Main_OnCommand(40914,0) r.SetEditCurPos(13,false,false) run"SELECT_NEXT" eq(seltxt(),"3:14.0")',
        ),
        (
            "select following",
            'run"SELECT_FOLLOWING_TRACK" eq(seltxt(),"3:14.0 3:22.0") sel(I(3,2)) run"SELECT_FOLLOWING" if not seltxt():find("1:18") or seltxt():find("1:10") or not seltxt():find("3:22") then error(seltxt()) end',
        ),
        (
            "select overlapped",
            'r.SetMediaItemInfo_Value(I(5,2),"D_POSITION",4) run"SELECT_OVERLAPPED" eq(seltxt(),"5:2.0 5:4.0")',
        ),
        (
            "select muted, all, invert",
            'r.SetMediaItemInfo_Value(I(1,2),"B_MUTE",1) run"SELECT_MUTED" eq(seltxt(),"1:10.0") run"SELECT_INVERT" eq(r.CountSelectedMediaItems(0),30) run"SELECT_ALL" eq(r.CountSelectedMediaItems(0),31)',
        ),
        ("select same color", 'run"SELECT_COLOR" eq(seltxt(),"3:6.0 3:14.0 3:22.0")'),
        (
            "loop a MIDI region",
            'sel(I(3,1)) run"LOOP_REGION" eq(L(I(3,1)),8) eq(r.GetMediaItemInfo_Value(I(3,1),"B_LOOPSRC"),1) run"LOOP_REGION" eq(L(I(3,1)),6)',
        ),
        (
            "loop until the end",
            'sel(I(3,3)) run"LOOP_REGION" local e=P(I(3,3))+L(I(3,3)) if e<=28 then error(e) end NOTE=e'
            + UNDO("Loop regions on/off")
            + " eq(L(I(3,3)),6)",
        ),
        (
            "loop a trimmed audio region",
            'local it=I(12,1) r.SetMediaItemInfo_Value(it,"D_LENGTH",4) sel(it) run"LOOP_REGION" if L(it)<=8 then error(L(it)) end local tk=r.GetActiveTake(it) local s=r.GetMediaItemTake_Source(tk) eq(r.GetMediaSourceType(s,""),"SECTION") eq(r.GetMediaSourceLength(s),4) run"LOOP_REGION" eq(L(it),4) eq(r.GetMediaSourceType(r.GetMediaItemTake_Source(r.GetActiveTake(it)),""),"WAVE")',
        ),
        (
            "slip",
            'sel(I(12,1)) r.SetMediaItemInfo_Value(I(12,1),"D_LENGTH",4) run"NUDGE_BEAT" local tk=r.GetActiveTake(I(12,1)) run"SLIP_LEFT" eq(r.GetMediaItemTakeInfo_Value(tk,"D_STARTOFFS"),.5) eq(P(I(12,1)),2) run"SLIP_RIGHT" eq(r.GetMediaItemTakeInfo_Value(tk,"D_STARTOFFS"),0)',
        ),
        ("shuffle", 'run"SHUFFLE_LEFT" eq(P(I(3,2)),12) run"SHUFFLE_RIGHT" eq(P(I(3,2)),16)'),
        (
            "quantize regions",
            'r.GetSetProjectGrid(0,true,1/16,0,0) r.SetMediaItemInfo_Value(I(3,2),"D_POSITION",14.07) r.SetMediaItemInfo_Value(I(12,1),"D_POSITION",2.05) sel(I(3,2),I(12,1)) run"QUANTIZE" eq(P(I(12,1)),2) eq(P(I(3,2)),14.07) local tk=r.GetActiveTake(I(3,2)) for i=0,11 do local _,_,_,a,b=r.MIDI_GetNote(tk,i) local q=r.MIDI_GetProjTimeFromPPQPos(tk,a)/.125 if i>0 and math.abs(q-math.floor(q+.5))>.01 then error("note "..i.." at "..q) end eq(b-a,600) end'
            + UNDO("Quantize regions"),
        ),
        (
            "first and last region",
            'run"SELECT_FIRST" eq(seltxt(),"3:6.0") run"SELECT_LAST" eq(seltxt(),"3:22.0")',
        ),
        (
            "lock",
            'run"LOCK" eq(r.GetMediaItemInfo_Value(I(3,2),"C_LOCK"),1) run"UNLOCK" eq(r.GetMediaItemInfo_Value(I(3,2),"C_LOCK"),0)',
        ),
        (
            "replace mode",
            'local a=r.GetToggleCommandState(41186) run"REPLACE" eq(r.GetToggleCommandState(41186),1-a) run"REPLACE" eq(r.GetToggleCommandState(41186),a)',
        ),
        (
            "repeat the section between the locators",
            'setloc(14,20) run"REPEAT_SECTION" eq(P(I(3,3)),20) eq(P(I(3,4)),28) local a,b=loc() eq(a,14) eq(b,20) eq(cur(),4)',
        ),
        (
            "to playhead, next",
            'sel(I(3,1)) r.SetEditCurPos(1,false,false) run"TO_PLAYHEAD_NEXT" eq(P(I(3,1)),1) eq(seltxt(),"3:14.0")',
        ),
        ("trim to the next region", 'sel(I(3,1)) run"TRIM_TO_NEXT" eq(L(I(3,1)),8)'),
        (
            "stretch to a bar",
            'r.SetMediaItemInfo_Value(I(12,1),"D_LENGTH",9.5) sel(I(12,1)) run"STRETCH_TO_BAR" eq(L(I(12,1)),10) eq(r.GetMediaItemTakeInfo_Value(r.GetActiveTake(I(12,1)),"D_PLAYRATE"),.95)',
        ),
        (
            "takes",
            'local it=I(12,1) sel(it) r.Main_OnCommand(40639,0) local n=r.GetMediaItemTakeInfo_Value(r.GetActiveTake(it),"IP_TAKENUMBER") run"TAKE_NEXT" local m=r.GetMediaItemTakeInfo_Value(r.GetActiveTake(it),"IP_TAKENUMBER") if m==n then error("same take") end run"TAKE_PREV" eq(r.GetMediaItemTakeInfo_Value(r.GetActiveTake(it),"IP_TAKENUMBER"),n)',
        ),
        (
            "flatten takes",
            'local it=I(12,1) sel(it) r.Main_OnCommand(40639,0) eq(r.CountTakes(it),2) run"FLATTEN_MERGE" eq(r.CountTrackMediaItems(T(12)),1) eq(r.CountTakes(I(12,1)),1)',
        ),
        (
            "take folder",
            'r.SetMediaTrackInfo_Value(T(12),"I_FREEMODE",2) sel(I(12,1)) local v=tv(12,"C_LANESCOLLAPSED") run"TAKE_FOLDER" if v==tv(12,"C_LANESCOLLAPSED") then error("same") end run"TAKE_FOLDER" eq(tv(12,"C_LANESCOLLAPSED")>0,v>0)',
        ),
    ],
    "midi": [
        (
            "piano roll opens and closes",
            'run"PIANO_ROLL" local e=r.MIDIEditor_GetActive() if not e then error("closed") end eq(r.MIDIEditor_GetMode(e),0) run"PIANO_ROLL" if r.MIDIEditor_GetActive() then error("still open") end',
        ),
        (
            "score opens and closes",
            'run"SCORE" local e=r.MIDIEditor_GetActive() eq(r.GetToggleCommandStateEx(32060,40954),1) run"SCORE" if r.MIDIEditor_GetActive() then error("still open") end',
        ),
        (
            "from the piano roll to the score",
            'run"PIANO_ROLL_OPEN" run"SCORE" eq(r.GetToggleCommandStateEx(32060,40954),1) run"PIANO_ROLL" eq(r.GetToggleCommandStateEx(32060,40042),1) r.MIDIEditor_OnCommand(r.MIDIEditor_GetActive(),2)',
        ),
        (
            "event list",
            'run"EVENT_LIST_OPEN" eq(r.MIDIEditor_GetMode(r.MIDIEditor_GetActive()),1) r.MIDIEditor_OnCommand(r.MIDIEditor_GetActive(),2)',
        ),
        (
            "no editor for audio",
            'sel(I(12,1)) run"PIANO_ROLL" if r.MIDIEditor_GetActive() then error("open") end',
        ),
        (
            "cycle from selected notes",
            'run"PIANO_ROLL_OPEN" msel(1,2) mrun"CYCLE_SELECTION" local a,b=loc() eq(a,14+900/960*.5) eq(b,14+2400/960*.5) eq(r.GetSetRepeat(-1),1)',
        ),
        (
            "highest and lowest notes",
            'run"PIANO_ROLL_OPEN" local tk=mt() local _,s,m,a,b,c,p=r.MIDI_GetNote(tk,0) r.MIDI_InsertNote(tk,true,false,a,b,0,p+12,90,false) msel(0,1) mrun"MIDI_HIGHEST" local o={} for i=0,1 do local _,z,_,_,_,_,q=r.MIDI_GetNote(tk,i) if z then o[#o+1]=q end end eq(table.concat(o," "),p+12) msel(0,1) mrun"MIDI_LOWEST" o={} for i=0,1 do local _,z,_,_,_,_,q=r.MIDI_GetNote(tk,i) if z then o[#o+1]=q end end eq(table.concat(o," "),p)',
        ),
        (
            "following notes",
            'run"PIANO_ROLL_OPEN" msel(9) mrun"MIDI_FOLLOWING" eq(nsel(),"9 10 11")',
        ),
        (
            "half way to the grid",
            'run"PIANO_ROLL_OPEN" local tk,e=mt(),r.MIDIEditor_GetActive() local g0,s0=r.MIDI_GetGrid(tk) r.MIDIEditor_OnCommand(e,41003) r.MIDIEditor_OnCommand(e,41011) local function at(i) local _,_,_,a,b=r.MIDI_GetNote(tk,i) return a,b-a end local a0,l0=at(1) local x0=at(2) local base=math.floor(a0/240+.5)*240 r.MIDI_SetNote(tk,1,true,nil,base+40,base+40+l0,nil,nil,nil,false) msel(1) mrun"MIDI_QUANTIZE_HALF" local a,l=at(1) eq(a,base+20) eq(l,l0) eq(at(2),x0) eq(undo(),"ReaPertino: Quantize notes half way") for i=1,6 do mrun"MIDI_QUANTIZE_HALF" end eq(at(1),base) r.Undo_BeginBlock2(0) r.SetEditCurPos(5,false,false) r.SetMediaItemInfo_Value(I(1,1),"B_MUTE",1) r.Undo_EndBlock2(0,"mark",-1) mrun"MIDI_QUANTIZE_HALF" eq(undo(),"mark")',
        ),
        (
            "MIDI Draw",
            'run"PIANO_ROLL_OPEN" local it=r.GetMediaItemTake_Item(mt()) local function h() local _,c=r.GetItemStateChunk(it,"",false) return tonumber(c:match("\\nVELLANE %S+ (%d+)")) end if h()<=20 then mrun"MIDI_DRAW" end r.Undo_BeginBlock2(0) r.SetMediaItemInfo_Value(it,"B_MUTE",1) r.Undo_EndBlock2(0,"mark",-1) local a=h() mrun"MIDI_DRAW" eq(h(),0) mrun"MIDI_DRAW" eq(h(),a) eq(undo(),"mark") eq(r.GetMediaItemTake_Item(mt())==it,true) r.MIDIEditor_OnCommand(r.MIDIEditor_GetActive(),2)',
        ),
        (
            "zoom in the piano roll",
            'run"PIANO_ROLL_OPEN" msel(1,2) mrun"ZOOM_TOGGLE" mrun"ZOOM_TOGGLE" r.MIDIEditor_OnCommand(r.MIDIEditor_GetActive(),2)',
        ),
    ],
    "marquee": [
        (
            "the arrows move the end, with Shift the start",
            'rz{3,8,16.2} run"SELECT_PREV" eq(rs(),"3:8+15.875") run"SELECT_PREV" eq(rs(),"3:8+15.4062") rz{3,8,13} run"SELECT_NEXT" eq(rs(),"3:8+14") run"SELECT_PREV" eq(rs(),"3:8+12") run"SELECT_PREV_ADD" eq(rs(),"3:7.875+12") run"SELECT_NEXT_ADD" eq(rs(),"3:8.34375+12") eq(seltxt(),"3:14.0") eq(cur(),4)',
        ),
        (
            "the end stops before the start",
            'rz{3,12.5,13} run"SELECT_PREV" eq(rs(),"3:12.5+13") run"SELECT_NEXT_ADD" eq(rs(),"3:12.5+13")',
        ),
        (
            "regions of all its tracks count",
            'rz({3,8,9},{5,8,9}) run"SELECT_NEXT_ADD" run"SELECT_NEXT_ADD" local a=rs() if not a:find("^3:8%.%d+%+9 5:8%.%d+%+9$") then error(a) end rz({2,13,15},{5,13,15}) run"SELECT_NEXT" eq(rs(),"2:13+15.1562 5:13+15.1562")',
        ),
        (
            "Shift-Home and End move it by its length",
            'rz({3,8,10},{5,8,10}) run"SELECT_LAST" eq(rs(),"3:10+12 5:10+12") run"SELECT_FIRST" run"SELECT_FIRST" eq(rs(),"3:6+8 5:6+8") rz{3,1,4} run"SELECT_FIRST" eq(rs(),"3:1+4")',
        ),
        (
            "nudge its place and its length",
            'run"NUDGE_BEAT" rz{3,8,10} run"NUDGE_RIGHT" eq(rs(),"3:8.5+10.5") run"NUDGE_LONGER" eq(rs(),"3:8.5+11") run"NUDGE_BAR" run"NUDGE_LEFT" eq(rs(),"3:6.5+9") run"NUDGE_SHORTER" eq(rs(),"3:6.5+7") run"NUDGE_SHORTER" eq(rs(),"3:6.5+7") eq(P(I(3,2)),14) eq(L(I(3,2)),6)',
        ),
        (
            "slip still means the regions",
            'run"NUDGE_BEAT" sel(I(12,1)) rz{3,8,10} run"SLIP_LEFT" eq(rs(),"3:8+10") eq(r.GetMediaItemTakeInfo_Value(r.GetActiveTake(I(12,1)),"D_STARTOFFS"),.5)',
        ),
        (
            "moving it is no undo step",
            'local a=undo() rz{3,8,10} run"NUDGE_RIGHT" run"SELECT_NEXT" run"SELECT_LAST" eq(undo(),a)',
        ),
        (
            "from a menu the commands mean the regions",
            'rz{3,8,10} run"TRANSPOSE_UP" eq(rs(),"3:8+10") eq(r.GetMediaItemTakeInfo_Value(r.GetActiveTake(I(3,2)),"D_PITCH"),1) r.SetEditCurPos(15,false,false) run"START_TO_PLAYHEAD" eq(P(I(3,2)),15) eq(L(I(3,2)),5) eq(rs(),"3:8+10")',
        ),
        (
            "a held arrow works through a long region",
            'rz{3,8,10} for _=1,40 do run"SELECT_NEXT" end local b=tonumber(rs():match("%+(.*)")) if b<27 then error(rs()) end',
        ),
        (
            "Z with a region in a closed stack: the stack counts, and all goes back",
            'r.SetMediaTrackInfo_Value(T(4),"I_FOLDERCOMPACT",2) r.TrackList_AdjustWindows(false) sel(I(3,1),I(6,2)) local h=tv(3,"I_TCPH") run"ZOOM_TOGGLE" if r.BR_Win32_FindWindowEx and not(tv(3,"I_TCPH")>h*3 and tv(3,"I_TCPH")==tv(4,"I_TCPH") and tv(3,"I_TCPY")<8 and tv(8,"I_TCPH")==h) then error(tv(3,"I_TCPH").." "..tv(4,"I_TCPH").." "..tv(3,"I_TCPY")) end run"ZOOM_TOGGLE" eq(tv(3,"I_TCPH"),h) eq(tv(4,"I_TCPH"),h)',
        ),
        (
            "Z shows the marquee",
            'r.GetSet_ArrangeView2(0,true,0,0,1,25) local h=tv(5,"I_TCPH") rz({5,8,10}) run"ZOOM_TOGGLE" local a,b=r.GetSet_ArrangeView2(0,false,0,0,0,0) if a<7.8 or a>8 or b<10 or b>10.2 then error(a.." "..b) end eq(seltxt(),"3:14.0") eq(rs(),"5:8+10") if tv(5,"I_TCPH")<h*2 then error("height "..tv(5,"I_TCPH")) end run"ZOOM_TOGGLE" eq(tv(5,"I_TCPH"),h)',
        ),
        (
            "transients of an audio region",
            'sel() clicks() rz{12,2.2,8} run"SELECT_PREV" local a=rs() if not (tonumber(a:match("%+(.*)"))<7.1 and tonumber(a:match("%+(.*)"))>6.9) then error(a) end eq(seltxt(),"") eq(cur(),4)',
        ),
    ],
    "edit": [
        (
            "U takes the nearest bars",
            'r.SetMediaItemInfo_Value(I(3,2),"D_POSITION",14.3) r.SetMediaItemInfo_Value(I(3,2),"D_LENGTH",4.2) run"CYCLE_SELECTION_BARS" local a,b=loc() eq(a,14) eq(b,18) r.SetMediaItemInfo_Value(I(3,2),"D_POSITION",15.2) r.SetMediaItemInfo_Value(I(3,2),"D_LENGTH",.3) run"CYCLE_SELECTION_BARS" a,b=loc() eq(a,14) eq(b,16)',
        ),
        (
            "one marker per bar",
            'r.SetEditCurPos(8.1,false,false) run"MARKER_ROUNDED" eq(select(2,r.CountProjectMarkers(0)),1) r.SetEditCurPos(10.1,false,false) run"MARKER_ROUNDED" eq(select(2,r.CountProjectMarkers(0)),2) run"MARKER_ROUNDED" eq(select(2,r.CountProjectMarkers(0)),2)',
        ),
        (
            "markers for the selected regions",
            'sel(I(3,1),I(3,2)) r.GetSetMediaItemTakeInfo_String(r.GetActiveTake(I(3,2)),"P_NAME","Bridge",true) run"MARKER_SELECTION" local _,m,n=r.CountProjectMarkers(0) eq(m,1) eq(n,3) local o={} for i=0,3 do local _,g,a,b,s=r.EnumProjectMarkers3(0,i) if g then o[#o+1]=a.."-"..b.." "..s end end eq(table.concat(o,"|"),"6.0-12.0 Chill Vocal Sequences|14.0-20.0 Bridge|16.0-24.0 Chorus") run"MARKER_SELECTION" eq(select(3,r.CountProjectMarkers(0)),3)'
            + UNDO("Create marker for selection")
            + " eq(select(3,r.CountProjectMarkers(0)),1)",
        ),
        (
            "one marker for the marquee",
            'rz({3,8,10},{5,9,12}) run"MARKER_SELECTION" local f for i=0,2 do local _,g,a,b=r.EnumProjectMarkers3(0,i) if g and a==8 and b==12 then f=true end end eq(f,true) sel() rz() run"MARKER_SELECTION" eq(select(3,r.CountProjectMarkers(0)),2)',
        ),
        (
            "remove overlaps: the earlier region gets shorter",
            'r.SetMediaItemInfo_Value(I(3,2),"D_POSITION",9) sel(I(3,1),I(3,2)) run"REMOVE_OVERLAPS" eq(its(3),"6+3 9+6 22+6")'
            + UNDO("Remove overlaps")
            + ' eq(its(3),"6+6 9+6 22+6")',
        ),
        (
            "remove overlaps: only the later one selected",
            'r.SetMediaItemInfo_Value(I(3,2),"D_POSITION",9) sel(I(3,2)) run"REMOVE_OVERLAPS" eq(its(3),"6+3 9+6 22+6")',
        ),
        (
            "remove overlaps: only the earlier one selected",
            'r.SetMediaItemInfo_Value(I(3,2),"D_POSITION",9) sel(I(3,1)) run"REMOVE_OVERLAPS" eq(its(3),"6+6 12+3 22+6") eq(r.GetMediaItemTakeInfo_Value(r.GetActiveTake(I(3,2)),"D_STARTOFFS"),3)',
        ),
        (
            "remove overlaps: a region inside another, equal starts, locked",
            'r.SetMediaItemInfo_Value(I(3,2),"D_POSITION",7) r.SetMediaItemInfo_Value(I(3,2),"D_LENGTH",2) sel(I(3,1)) run"REMOVE_OVERLAPS" eq(its(3),"6+1 7+2 22+6") r.SetMediaItemInfo_Value(I(3,2),"D_POSITION",22) sel(I(3,2),I(3,3)) run"REMOVE_OVERLAPS" eq(its(3),"6+1 22+2 24+4") r.SetMediaItemInfo_Value(I(3,1),"D_LENGTH",17) r.SetMediaItemInfo_Value(I(3,1),"C_LOCK",1) sel(I(3,1),I(3,2)) r.SetMediaItemInfo_Value(I(3,2),"C_LOCK",1) r.Undo_OnStateChange("mark") local n=undo() run"REMOVE_OVERLAPS" eq(its(3),"6+17 22+2 24+4") eq(undo(),n)',
        ),
        (
            "no overlaps, nothing to undo",
            'local n=undo() run"REMOVE_OVERLAPS" run"FILL_LOCATORS" run"LOOPS_TO_REGIONS" run"TO_FOCUSED_TRACK" eq(undo(),n)',
        ),
        (
            "fill within the locators",
            'setloc(4,21) sel(I(3,1),I(3,2),I(3,3)) run"FILL_LOCATORS" eq(its(3),"6+8 14+6 22+6")',
        ),
        (
            "optimal length",
            'r.SetMediaItemInfo_Value(I(3,2),"D_LENGTH",9) run"OPTIMAL_LENGTH" eq(its(3),"6+6 14+6 22+6") r.SetMediaItemInfo_Value(I(12,1),"D_LENGTH",3.3) sel(I(12,1)) run"OPTIMAL_LENGTH" eq(its(12),"2+4") r.SetMediaItemTakeInfo_Value(r.GetActiveTake(I(12,1)),"D_STARTOFFS",6.5) r.SetMediaItemInfo_Value(I(12,1),"D_LENGTH",3.3) run"OPTIMAL_LENGTH" eq(its(12),"2+3.5")',
        ),
        (
            "a loop whose end was dragged is still a loop",
            'sel(I(3,2)) run"LOOP_REGION" eq(L(I(3,2)),8) r.SetMediaItemInfo_Value(I(3,2),"D_LENGTH",7.5) run"LOOP_REGION" eq(L(I(3,2)),6) run"LOOP_REGION" eq(L(I(3,2)),8)',
        ),
        (
            "loops to regions",
            'sel(I(3,3)) run"LOOP_REGION" r.SetMediaItemInfo_Value(I(3,3),"D_LENGTH",15) r.Undo_OnStateChange("mark") run"LOOPS_TO_REGIONS" eq(its(3),"6+6 14+6 22+6 28+6 34+3") eq(seltxt(),"3:22.0 3:28.0 3:34.0") local function n(i) local tk=r.GetActiveTake(I(3,i)) local _,_,_,a,_,_,p=r.MIDI_GetNote(tk,0) return P(I(3,i))-r.GetMediaItemTakeInfo_Value(tk,"D_STARTOFFS").." "..p.." "..r.MIDI_GetProjTimeFromPPQPos(tk,a)-P(I(3,i)) end eq(n(4),"28.0 "..n(3):match("%S+ (.*)")) eq(r.GetMediaItemInfo_Value(I(3,4),"B_LOOPSRC"),r.GetMediaItemInfo_Value(I(3,1),"B_LOOPSRC"))'
            + UNDO("Convert loops to regions")
            + ' eq(its(3),"6+6 14+6 22+15")',
        ),
        (
            "to the focused track",
            'sel(I(3,2),I(5,1)) tsel(8) r.Main_OnCommand(40914,0) run"TO_FOCUSED_TRACK" eq(its(8),"0+6 2+6 8+6 14+6 16+6") eq(its(3),"6+6 22+6")'
            + UNDO("Move regions to focused track")
            + ' eq(its(3),"6+6 14+6 22+6")',
        ),
        (
            "paste replace",
            'sel(I(3,2)) run"COPY" tsel(5) r.Main_OnCommand(40914,0) r.SetEditCurPos(5,false,false) run"PASTE_REPLACE" eq(its(5),"2+3 5+6 11+5 18+6") eq(seltxt(),"5:5.0") eq(cur(),5)'
            + UNDO("Paste replace")
            + ' eq(its(5),"2+6 10+6 18+6")',
        ),
        (
            "paste replace leaves locked regions",
            'sel(I(3,2)) run"COPY" tsel(5) r.Main_OnCommand(40914,0) r.SetMediaItemInfo_Value(I(5,1),"C_LOCK",1) r.SetEditCurPos(5,false,false) run"PASTE_REPLACE" eq(its(5),"2+6 5+6 11+5 18+6")',
        ),
        (
            "trim to transients",
            'clicks() local it=I(12,1) sel(it) r.SetMediaItemInfo_Value(it,"D_LENGTH",4.4) run"TRIM_END_PREV" if not near(L(it),4,.05) then error(its(12)) end run"TRIM_END_NEXT" if not near(L(it),5,.05) then error(its(12)) end run"TRIM_START_NEXT" if not near(P(it),3,.05) then error(its(12)) end run"TRIM_START_NEXT" run"TRIM_START_PREV" if not near(P(it),3,.05) or not near(r.GetMediaItemTakeInfo_Value(r.GetActiveTake(it),"D_STARTOFFS"),1,.05) then error(its(12)) end eq(cur(),4) sel(I(3,2)) run"TRIM_END_PREV" eq(its(3),"6+6 14+6 22+6")',
        ),
        (
            "equal, similar, same place in the bar",
            'sel(I(3,2)) r.MIDI_SetNote(r.GetActiveTake(I(3,2)),0,nil,nil,nil,nil,nil,33) r.SetMediaItemInfo_Value(I(3,2),"D_POSITION",14.5) r.Main_OnCommand(41295,0) local n=r.CountTrackMediaItems(T(3)) eq(n,4) run"SELECT_EQUAL" local a=seltxt() if a~="3:14.5 3:20.5" then error(a) end r.SetMediaItemInfo_Value(I(3,3),"D_LENGTH",3) sel(I(3,2)) run"SELECT_EQUAL" eq(seltxt(),"3:14.5") run"SELECT_SIMILAR" eq(seltxt(),"3:14.5 3:20.5") sel(I(3,2)) run"SELECT_SUBPOSITION" eq(seltxt(),"3:14.5 3:20.5")',
        ),
        (
            "nothing selected: nothing happens",
            'sel() local n=undo() for _,c in ipairs{"SELECT_EQUAL","SELECT_SIMILAR","SELECT_SUBPOSITION","START_TO_PLAYHEAD","END_TO_PLAYHEAD","TO_PLAYHEAD","TRANSPOSE_UP","RENAME_REGIONS","OPTIMAL_LENGTH","REMOVE_OVERLAPS","TRIM_END_NEXT","TO_FOCUSED_TRACK","BORDER_POINT_1"} do run(c) end eq(undo(),n) eq(r.CountMediaItems(0),31) eq(seltxt(),"")',
        ),
        (
            "points at the region borders",
            'tsel(3) r.Main_OnCommand(40406,0) run"BORDER_POINT_1" local e=env(3,"Volume") local n=r.CountEnvelopePoints(e) run"BORDER_POINT_1" eq(r.CountEnvelopePoints(env(3,"Volume")),n) local o={} for i=0,n-1 do local _,t=r.GetEnvelopePoint(e,i) o[#o+1]=string.format("%.4g",t) end eq(table.concat(o," "),"0 14 20")'
            + UNDO("Automation points at region borders")
            + ' run"BORDER_POINT_2_EVERY" eq(r.CountEnvelopePoints(env(3,"Volume")),13)',
        ),
        (
            "solo the tracks of the regions",
            'sel(I(3,2),I(5,1)) r.SetMediaTrackInfo_Value(T(8),"I_SOLO",2) run"SOLO_SELECTED" eq(solos(),"3 5") run"SOLO_SELECTED" eq(solos(),"") run"SOLO_SELECTED" sel(I(1,1)) run"SOLO_SELECTED" eq(solos(),"1") sel() run"SOLO_SELECTED" eq(solos(),"")',
        ),
        (
            "Z shows the regions with their tracks, and goes back",
            'r.GetSet_ArrangeView2(0,true,0,0,1,25) local h=tv(3,"I_TCPH") r.SetMediaTrackInfo_Value(T(5),"I_HEIGHTOVERRIDE",60) r.TrackList_AdjustWindows(false) run"ZOOM_TOGGLE" if tv(3,"I_TCPH")<h*2 then error(tv(3,"I_TCPH")) end sel(I(5,1)) run"ZOOM_TOGGLE" eq(tv(3,"I_TCPH"),h) eq(tv(5,"I_HEIGHTOVERRIDE"),60) run"ZOOM_TOGGLE" eq(tv(3,"I_TCPH"),h) if tv(5,"I_TCPH")<h*2 then error("5") end run"ZOOM_TOGGLE" eq(tv(5,"I_HEIGHTOVERRIDE"),60) eq(tv(3,"I_HEIGHTOVERRIDE"),0)',
        ),
        (
            "pages",
            'r.GetSet_ArrangeView2(0,true,0,0,4,10) local function v() local a,b=r.GetSet_ArrangeView2(0,false,0,0,0,0) return string.format("%.1f %.1f",a,b) end run"PAGE_RIGHT" eq(v(),"10.0 16.0") run"PAGE_LEFT" run"PAGE_LEFT" eq(v(),"0.0 6.0") for _=1,8 do r.Main_OnCommand(40111,0) end local y=tv(1,"I_TCPY") run"PAGE_DOWN" local d=y-tv(1,"I_TCPY") if d<150 then error(d) end run"PAGE_UP" eq(tv(1,"I_TCPY"),y)',
        ),
        (
            "scroll to the selection",
            'r.GetSet_ArrangeView2(0,true,0,0,0,5) run"SCROLL_TO_SELECTION" local a,b=r.GetSet_ArrangeView2(0,false,0,0,0,0) if a<13 or a>14 or not near(b-a,5,.1) then error(a.." "..b) end eq(trk(),"3")',
        ),
        (
            "external MIDI track",
            'local n=r.CountTracks(0) run"NEW_MIDI" eq(r.CountTracks(0),n+1) local t=r.GetSelectedTrack(0,0) eq(r.GetMediaTrackInfo_Value(t,"I_RECINPUT"),4096|63<<5) eq(r.GetMediaTrackInfo_Value(t,"I_RECMON"),1) eq(undo(),"ReaPertino: New external MIDI track")',
        ),
        (
            "tools",
            'run"TOOL_NEXT" eq(ts(42616),1) run"TOOL_NEXT" eq(ts(42618),1) eq(ts(42616),0) run"TOOL_NEXT" eq(ts(42618),0) run"TOOL_PREV" eq(ts(42618),1) run"TOOL_POINTER" eq(ts(42618),0)',
        ),
    ],
    "notes": [
        (
            "nudge by the nudge value",
            'ed() msel(1,2) local a={r.MIDI_GetNote(mt(),1)} run"NUDGE_BEAT" mrun"MIDI_NUDGE_RIGHT" eq(nn(1),(a[4]+960).." "..(a[5]+960)) eq(undo(),"ReaPertino: Nudge notes")',
        ),
        (
            "nudge the length",
            'ed() msel(1) local a={r.MIDI_GetNote(mt(),1)} run"NUDGE_TICK" mrun"MIDI_NUDGE_LONGER" eq(nn(1),a[4].." "..a[5]+1) run"NUDGE_BEAT" mrun"MIDI_NUDGE_SHORTER" eq(nn(1),a[4].." "..a[5]+1)',
        ),
        (
            "not in front of the region",
            'ed() msel(0,1) run"NUDGE_BAR" mrun"MIDI_NUDGE_LEFT" eq(nn(0),"0.0 600.0") msel() r.Undo_OnStateChange("mark") local u=undo() mrun"MIDI_NUDGE_LEFT" eq(undo(),u)',
        ),
        (
            "following of the same pitch",
            'ed() msel(1) local tk=mt() local p=select(7,r.MIDI_GetNote(tk,1)) mrun"MIDI_FOLLOWING_PITCH" for i=0,11 do local _,s,_,_,_,_,q=r.MIDI_GetNote(tk,i) eq(s,q==p and i>=1,"note "..i) end',
        ),
        (
            "same channel, same place, similar",
            'ed() local tk=mt() r.MIDI_SetNote(tk,2,nil,nil,nil,nil,3) r.MIDI_SetNote(tk,5,nil,nil,nil,nil,3) msel(2) mrun"MIDI_CHANNEL" eq(nsel(),"2 5") msel(0) r.MIDI_InsertNote(tk,false,false,3840,3900,0,60,90) mrun"MIDI_SUBPOSITION" local a=nsel() if not a:find("^0 ") then error(a) end r.MIDI_InsertNote(tk,false,false,10,20,9,60,90) r.MIDI_InsertNote(tk,false,false,30,40,9,72,90) msel(1) mrun"MIDI_SIMILAR" for i=0,14 do local _,s,_,_,_,_,q=r.MIDI_GetNote(tk,i) eq(s,q%12==0,"note "..i) end',
        ),
        (
            "overlapped notes",
            'ed() local tk=mt() local _,_,_,a,b,c,p=r.MIDI_GetNote(tk,4) r.MIDI_InsertNote(tk,false,false,a+10,b+10,c,p,90) mrun"MIDI_OVERLAPPED" eq(nsel(),"4 5")',
        ),
        (
            "first and last note",
            'ed() msel(4,5) mrun"MIDI_LAST" eq(nsel(),"11") mrun"MIDI_FIRST" eq(nsel(),"0")',
        ),
        (
            "split at the locators",
            'ed() msel(1) setloc(14.5,14.6) mrun"MIDI_SPLIT_LOCATORS" eq(nn(1),"900.0 960.0") eq(nn(2),"960.0 1152.0") eq(nn(3),"1152.0 1500.0") eq(undo(),"ReaPertino: Split notes at locators")',
        ),
        (
            "to the playhead, then the next note",
            'ed() msel(1) r.SetEditCurPos(14.6,false,false) mrun"MIDI_TO_PLAYHEAD_NEXT" eq(nn(1),"1152.0 1752.0") eq(nsel(),"2")'
            + UNDO("Move notes to playhead, select next")
            + ' eq(nn(1),"900.0 1500.0")',
        ),
        (
            "nothing selected: nothing happens",
            'ed() msel() r.Undo_OnStateChange("mark") local u=undo() for _,c in ipairs{"MIDI_FOLLOWING_PITCH","MIDI_CHANNEL","MIDI_SIMILAR","MIDI_SUBPOSITION","MIDI_NUDGE_LONGER","MIDI_SPLIT_LOCATORS","MIDI_TO_PLAYHEAD_NEXT"} do mrun(c) end eq(undo(),u) eq(nsel(),"")',
        ),
    ],
    "review": [
        (
            "trim to a transient moves all takes, their automation and the snap point",
            'clicks() local it=I(12,1) sel(it) r.AddTakeToMediaItem(it) local a,b=r.GetTake(it,0),r.GetTake(it,1) r.SetMediaItemTake_Source(b,r.PCM_Source_CreateFromFile(os.getenv("RP_OUT").."/clicks.wav")) r.SetActiveTake(a) r.Main_OnCommand(40693,0) local e=r.GetTakeEnvelopeByName(a,"Volume") r.InsertEnvelopePoint(e,5,.5,0,0,false) r.SetMediaItemInfo_Value(it,"D_SNAPOFFSET",4) local was=P(it) run"TRIM_START_NEXT" local d=P(it)-was if d<.5 then error("not trimmed "..d) end for _,x in ipairs{a,b} do eq(r.GetMediaItemTakeInfo_Value(x,"D_STARTOFFS"),d) end local n=r.CountEnvelopePoints(e) local ok,t=r.GetEnvelopePoint(e,n-1) eq(t,5-d) eq(r.GetMediaItemInfo_Value(it,"D_SNAPOFFSET"),4-d) eq(cur(),4)',
        ),
        (
            "remove overlaps: take automation stays with the sound",
            'r.SetMediaItemInfo_Value(I(3,2),"D_POSITION",9) sel(I(3,2)) r.Main_OnCommand(40693,0) local e=r.GetTakeEnvelopeByName(r.GetActiveTake(I(3,2)),"Volume") r.InsertEnvelopePoint(e,5,.5,0,0,false) sel(I(3,1)) run"REMOVE_OVERLAPS" eq(its(3),"6+6 12+3 22+6") local ok,t=r.GetEnvelopePoint(e,r.CountEnvelopePoints(e)-1) eq(t,2) eq(seltxt(),"3:6.0")',
        ),
        (
            "remove overlaps: ripple editing and groups do not spread",
            'r.SetMediaItemInfo_Value(I(3,2),"D_POSITION",9) for _,x in ipairs{I(3,2),I(5,1)} do r.SetMediaItemInfo_Value(x,"I_GROUPID",7) end local w=its(5) r.Main_OnCommand(40311,0) sel(I(3,1)) run"REMOVE_OVERLAPS" local on=ts(40311) r.Main_OnCommand(40309,0) eq(its(3),"6+6 12+3 22+6") eq(its(5),w) eq(on,1) eq(r.GetMediaItemInfo_Value(I(3,2),"I_GROUPID"),7)',
        ),
        (
            "remove overlaps: three regions, the middle one not selected",
            'local a,b,c=I(3,1),I(3,2),I(3,3) r.SetMediaItemInfo_Value(a,"D_POSITION",4) r.SetMediaItemInfo_Value(b,"D_POSITION",7) r.SetMediaItemInfo_Value(c,"D_POSITION",8) r.UpdateArrange() sel(a,c) run"REMOVE_OVERLAPS" local o={} for i=1,r.CountTrackMediaItems(T(3)) do o[i]={P(I(3,i)),L(I(3,i))} end table.sort(o,function(x,y) return x[1]<y[1] end) for i=2,#o do local gap=o[i][1]-o[i-1][1]-o[i-1][2] if math.abs(gap)>1e-4 then error("gap or overlap "..gap.." "..its(3)) end end eq(seltxt():match("7"),nil)',
        ),
        (
            "selections leave hidden tracks alone",
            'r.SetMediaTrackInfo_Value(T(12),"B_SHOWINTCP",0) for _,t in ipairs{3,12} do r.SetMediaItemInfo_Value(I(t,1),"B_MUTE",1) end local function none(c) sel(I(3,1)) r.SetMediaItemInfo_Value(I(12,1),"D_POSITION",8.1) run(c) if r.IsMediaItemSelected(I(12,1)) then error(c) end end none"SELECT_FOLLOWING" none"SELECT_MUTED" none"SELECT_SUBPOSITION" none"SELECT_COLOR" r.SetMediaTrackInfo_Value(T(12),"B_SHOWINTCP",1) sel(I(3,1)) run"SELECT_FOLLOWING" eq(r.IsMediaItemSelected(I(12,1)),true)',
        ),
        (
            "flatten and merge: each region by itself, not the locked one",
            'for i=1,3 do r.AddTakeToMediaItem(I(3,i)) end r.SetMediaItemInfo_Value(I(3,3),"C_LOCK",1) sel(I(3,1),I(3,2),I(3,3)) run"FLATTEN_MERGE" eq(its(3),"6+6 14+6 22+6") eq(r.CountTakes(I(3,1)),1) eq(r.CountTakes(I(3,2)),1) eq(r.CountTakes(I(3,3)),2) eq(r.GetMediaItemInfo_Value(I(3,3),"C_LOCK"),1) eq(r.CountSelectedMediaItems(0),3)',
        ),
        (
            "a track gets no black colour from a region without one",
            'r.SetMediaTrackInfo_Value(T(3),"I_CUSTOMCOLOR",0) sel(I(3,1)) r.SetMediaItemInfo_Value(I(3,1),"I_CUSTOMCOLOR",0) run"COLOR_TRACKS" eq(tv(3,"I_CUSTOMCOLOR"),0) eq(undo()=="ReaPertino: Color tracks by region color",false)',
        ),
        (
            "delete automation takes automation items along, others stay",
            'tsel(3) r.Main_OnCommand(40406,0) local e=env(3,"Volume") r.InsertAutomationItem(e,-1,4,4) tsel(5) r.Main_OnCommand(40406,0) local f=env(5,"Volume") local k=r.InsertAutomationItem(f,-1,4,4) r.GetSetAutomationItemInfo(f,0,"D_UISEL",1,true) tsel(3) run"AUTOMATION_DEL_ALL" eq(r.CountAutomationItems(e),0) eq(r.CountAutomationItems(f),1) eq(r.GetSetAutomationItemInfo(f,0,"D_UISEL",0,false),1)',
        ),
        (
            "Z goes back after scrolling",
            'r.SetMediaTrackInfo_Value(T(3),"I_HEIGHTOVERRIDE",94) r.TrackList_AdjustWindows(false) r.GetSet_ArrangeView2(0,true,0,0,1,25) sel(I(3,2)) run"ZOOM_TOGGLE" if tv(3,"I_HEIGHTOVERRIDE")==94 then error("no zoom") end local a,b=r.GetSet_ArrangeView2(0,false,0,0,0,0) r.GetSet_ArrangeView2(0,true,0,0,a+1,b+1) run"ZOOM_TOGGLE" eq(tv(3,"I_HEIGHTOVERRIDE"),94) a,b=r.GetSet_ArrangeView2(0,false,0,0,0,0) if not near(a,1,.1) then error(a) end',
        ),
        (
            "Z after another zoom keeps the first heights",
            'r.SetMediaTrackInfo_Value(T(3),"I_HEIGHTOVERRIDE",94) r.TrackList_AdjustWindows(false) sel(I(3,2)) run"ZOOM_TOGGLE" r.GetSet_ArrangeView2(0,true,0,0,2,40) run"ZOOM_TOGGLE" run"ZOOM_TOGGLE" eq(tv(3,"I_HEIGHTOVERRIDE"),94)',
        ),
        (
            "paste replace with ripple editing on",
            'sel(I(12,1)) r.SetMediaItemInfo_Value(I(12,1),"D_LENGTH",6) r.SetCursorContext(1,nil) r.SetEditCurPos2(0,2,false,false) r.Main_OnCommand(40698,0) r.SetOnlyTrackSelected(T(3)) r.SetMediaItemInfo_Value(I(12,1),"D_POSITION",40) r.SetEditCurPos2(0,8,false,false) r.Main_OnCommand(40310,0) run"PASTE_REPLACE" local on=ts(40310) r.Main_OnCommand(40309,0) eq(on,1) eq(its(3),"6+2 8+6 14+6 22+6")',
        ),
        (
            "repeat section leaves a time selection of its own",
            'if ts(40621)==1 then r.Main_OnCommand(40621,0) end r.GetSet_LoopTimeRange2(0,true,false,1,3,false) setloc(8,16) run"REPEAT_SECTION" local a,b=r.GetSet_LoopTimeRange2(0,false,false,0,0,false) local x,y=loc() r.Main_OnCommand(40621,0) eq(a,1) eq(b,3) eq(x,8) eq(y,16)',
        ),
        (
            "loop repeats only the notes that are seen, and gives the others back",
            'local it=I(3,1) local tk=r.GetActiveTake(it) local _,w=r.MIDI_GetAllEvts(tk) r.SetMediaItemInfo_Value(it,"D_LENGTH",2) sel(it) local seen=0 for _,q in ipairs{0} do local _,n=r.MIDI_CountEvts(tk) for i=0,n-1 do local _,_,_,a=r.MIDI_GetNote(tk,i) if r.MIDI_GetProjTimeFromPPQPos(tk,a)<8-1e-6 then seen=seen+1 end end if seen==n or seen==0 then error("test needs hidden notes "..seen.."/"..n) end end run"LOOP_REGION" eq(P(it)+L(it),14) tk=r.GetActiveTake(it) local _,n=r.MIDI_CountEvts(tk) eq(n,seen) eq(r.TimeMap2_QNToTime(0,(r.GetMediaSourceLength(r.GetMediaItemTake_Source(tk)))),2) run"LOOP_REGION" eq(L(it),2) tk=r.GetActiveTake(it) local _,v=r.MIDI_GetAllEvts(tk) eq(#v,#w) eq(v==w,true)',
        ),
        (
            "... also with a moved left edge and a note added while it was looped",
            'local it=I(3,1) local tk=r.GetActiveTake(it) local _,n0=r.MIDI_CountEvts(tk) sel(it) r.SetEditCurPos2(0,8,false,false) r.Main_OnCommand(41305,0) r.SetMediaItemInfo_Value(it,"D_LENGTH",2) local off=r.GetMediaItemTakeInfo_Value(tk,"D_STARTOFFS") local function first() local t=r.GetActiveTake(I(3,1)) local o={} local _,n=r.MIDI_CountEvts(t) for i=0,n-1 do local _,_,_,a,b,_,p=r.MIDI_GetNote(t,i) o[#o+1]=string.format("%.3f:%d",r.MIDI_GetProjTimeFromPPQPos(t,a),p) end return table.concat(o," ") end local w=first() run"LOOP_REGION" tk=r.GetActiveTake(it) eq(r.GetMediaItemTakeInfo_Value(tk,"D_STARTOFFS"),0) r.MIDI_InsertNote(tk,false,false,10,100,0,99,90) run"LOOP_REGION" eq(L(it),2) tk=r.GetActiveTake(it) eq(r.GetMediaItemTakeInfo_Value(tk,"D_STARTOFFS"),off) local _,n=r.MIDI_CountEvts(tk) eq(n,n0+1) local g=first() local rest=g:gsub(" ?%S+:99","") eq(rest,w)',
        ),
        (
            "... the hidden notes survive saving, and a pooled copy keeps its notes",
            'local it=I(3,1) local tk=r.GetActiveTake(it) local _,w0=r.MIDI_GetAllEvts(tk) local q={} for i=1,30000 do q[i]=string.pack("<i4Bs4",0,0,string.char(0xB0,1,i%128)) end r.MIDI_SetAllEvts(tk,table.concat(q)..w0) r.MIDI_Sort(tk) local _,w=r.MIDI_GetAllEvts(tk) r.SetMediaItemInfo_Value(it,"D_LENGTH",2) sel(it) r.SetEditCurPos2(0,40,false,false) r.SetCursorContext(1,nil) r.Main_OnCommand(40698,0) r.SetOnlyTrackSelected(T(3)) local n=r.CountMediaItems(0) r.Main_OnCommand(41072,0) eq(r.CountMediaItems(0),n+1) local cp=r.GetSelectedMediaItem(0,0) sel(it) run"LOOP_REGION" eq(#select(2,r.MIDI_GetAllEvts(r.GetActiveTake(cp))),#w) if #select(2,r.MIDI_GetAllEvts(r.GetActiveTake(it)))==#w then error("not cut") end local p=os.getenv("RP_OUT").."/hid.rpp" r.Main_SaveProjectEx(0,p,0) r.Main_openProject("noprompt:"..p) it=I(3,1) sel(it) run"LOOP_REGION" eq(L(it),2) local _,v=r.MIDI_GetAllEvts(r.GetActiveTake(it)) eq(#v,#w) eq(v==w,true)',
        ),
    ],
}


def group(rep, name, verbose):
    with lab(files=files("classic"), sws=True, ini={"undomaxmem": 256}) as r:
        r.scene(mixer=False)
        r.lua('reaper.Main_SaveProjectEx(0,os.getenv("RP_OUT").."/demo.rpp",0)')
        for n, code in CASES[name]:
            t = r.lua(
                KIT
                + f"""
              if r.MIDIEditor_GetActive() then r.MIDIEditor_OnCommand(r.MIDIEditor_GetActive(),2) end
              r.Main_openProject("noprompt:"..os.getenv("RP_OUT").."/demo.rpp") r.SetExtState("ReaPertino","zoom","",false) r.SetExtState("ReaPertino","zoomed","",false) r.SetExtState("ReaPertino","nudge","",false) r.Undo_OnStateChange("base")
              NOTE="" local ok,e=xpcall(function() {code} end,function(e) return tostring(e) end) return (ok and "ok " or "bad ")..tostring(ok and NOTE or e)""",
                timeout=60,
            )
            rep.check(n, t.startswith("ok"), t[4:])
            if verbose and len(t) > 3 and t.startswith("ok"):
                print("  note", n, t[3:])
        # [ and ] with the window of a region's plug-in in front: the window needs a moment
        if name == "review":
            L = lambda c: r.lua(KIT + c)
            L(
                'local it=I(12,1) sel(it) local tk=r.GetActiveTake(it) FXN=r.TakeFX_AddByName(tk,"ReaComp",1) r.SetOnlyTrackSelected(T(3)) r.TakeFX_Show(tk,FXN,3)'
            )
            time.sleep(1.2)
            names = 'local tk=r.GetActiveTake(I(12,1)) local o={} for i=0,r.TrackFX_GetCount(T(3))-1 do local _,p=r.TrackFX_GetPreset(T(3),i,"") o[#o+1]=p end return table.concat(o,"|").."#"..select(2,r.TakeFX_GetPreset(tk,0,"")).."#"..r.GetFocusedFX2()'
            a = L(names).split("#")
            L('run"PRESET_NEXT"')
            b = L(names).split("#")
            L("r.TakeFX_Show(r.GetActiveTake(I(12,1)),0,2)")
            rep.check(
                "[ and ] change the plug-in of a region when its window is in front",
                a[2] == "2" and a[0] == b[0] and a[1] != b[1],
                (a, b),
            )
        extra = lambda: [
            x
            for x in ast.literal_eval(r.windows())
            if x[1] not in ("", "reaper") and "REAPER v" not in x[1] and "MIDI take" not in x[1]
        ]
        wait(lambda: not extra(), 5)
        w = extra()
        rep.check("no window is left open", not w, str(w))


if __name__ == "__main__":
    a = [x for x in sys.argv[1:] if x != "-v"]
    rep = Report("scripts " + (a[0] if a else "all"))
    for g in a or CASES:
        group(rep, g, "-v" in sys.argv)
    sys.exit(rep.end())
