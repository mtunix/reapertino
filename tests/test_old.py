#!/usr/bin/env python3
"""What scripts/reapertino_compat.lua promises: an older REAPER answers our scripts like the present one. Runs on every version from 7.18; the present one has to pass as it is.
REAPER_DIR=/path/to/an/old/REAPER python3 tests/test_old.py"""

from common import *

KIT = """r=reaper function T(i) return r.GetTrack(0,i-1) end function STEP(f) r.Undo_BeginBlock2(0) f() r.Undo_EndBlock2(0,"step",-1) end function UNDO() local n=r.Undo_CanUndo2(0) r.Undo_DoUndo2(0) return n or "-" end
function TAKES() local o={} for i=0,r.CountMediaItems(0)-1 do local k=r.GetActiveTake(r.GetMediaItem(0,i)) o[#o+1]=select(2,r.MIDI_GetAllEvts(k,"")) end return o end
function SONG() while r.CountTracks(0)>0 do r.DeleteTrack(T(1)) end for i=0,1 do r.InsertTrackAtIndex(i,false) end IT=r.CreateNewMIDIItemInProj(T(1),0,2) TK=r.GetActiveTake(IT) r.MIDI_InsertNote(TK,false,false,0,480,0,60,90) r.MIDI_InsertCC(TK,false,false,0,176,0,1,64) r.MIDI_InsertTextSysexEvt(TK,false,false,0,1,"a") r.MIDI_Sort(TK) end
local gid="%s" """
# every function that changes notes: one step, Undo and Redo exact, nothing before it is touched
NOTES = (
    ("a note", "MIDI_SetNote(TK,0,nil,nil,240,720,nil,64,nil)"),
    ("a new note", "MIDI_InsertNote(TK,false,false,960,1200,0,67,90)"),
    ("a note goes", "MIDI_DeleteNote(TK,0)"),
    ("all events", 'MIDI_SetAllEvts(TK,("i4Bs4"):pack(960,0,"\\xb0\\x7b\\0"))'),
    ("a controller", "MIDI_SetCC(TK,0,nil,nil,nil,nil,nil,nil,99)"),
    ("a new controller", "MIDI_InsertCC(TK,false,false,480,176,0,1,5)"),
    ("a curve", "MIDI_SetCCShape(TK,0,1,0)"),
    ("a controller goes", "MIDI_DeleteCC(TK,0)"),
    ("the selection", "MIDI_SelectAll(TK,true) or true"),
    ("a text", 'MIDI_SetTextSysexEvt(TK,0,nil,nil,nil,1,"b")'),
    ("a new text", 'MIDI_InsertTextSysexEvt(TK,false,false,480,1,"c")'),
    ("a text goes", "MIDI_DeleteTextSysexEvt(TK,0)"),
)


def main():
    T = Report("old")
    ck = T.check
    with lab(sws=True, ini={"undomaxmem": 100, "undomask": 0}) as r:
        r.close_about()
        r.lua(KIT)
        r.lua(f'dofile("{ROOT}/scripts/reapertino_compat.lua")')
        L = lambda c, **k: r.lua(c, **k)
        eq = lambda what, got, want: ck(what, got == want, f"{got!r}, not {want!r}")
        v = L("return r.GetAppVersion()")
        print("  REAPER", v)
        ck("the version", int(L("return reapertino_compat.version")) == VERSION, v)
        # notes
        for n, code in NOTES:
            eq(
                f"{n}: one step, Undo and Redo",
                L(f"""SONG() r.SetMediaTrackInfo_Value(T(2),"D_VOL",.5) r.Undo_OnStateChangeEx2(0,"before",-1,-1) local a=TAKES()[1] local ok STEP(function() ok=r.{code} end) local b=TAKES()[1] local n=UNDO() local c=TAKES()[1] r.Undo_DoRedo2(0)
              return table.concat({{tostring(ok),tostring(a~=b),n,tostring(c==a),tostring(TAKES()[1]==b),r.GetMediaTrackInfo_Value(T(2),"D_VOL")}}," ")"""),
                "true true step true true 0.5",
            )
        eq(
            "linked copies on another track change and come back together",
            L("""SONG() r.SelectAllMediaItems(0,false) r.SetMediaItemSelected(IT,true) local _,c=r.GetItemStateChunk(IT,"",false) local n=r.AddMediaItemToTrack(T(2)) r.SetItemStateChunk(n,c:gsub("\\nI?GUID {[^}]*}",""),false) r.SetMediaItemInfo_Value(n,"D_POSITION",4) r.Undo_OnStateChangeEx2(0,"before",-1,-1)
          local a=TAKES() STEP(function() r.MIDI_SetNote(TK,0,nil,nil,nil,nil,nil,72) end) local b=TAKES() local n=UNDO() local c=TAKES() r.Undo_DoRedo2(0) local d=TAKES() return #a.." "..tostring(b[1]==b[2] and b[1]~=a[1]).." "..n.." "..tostring(c[1]==a[1] and c[2]==a[1]).." "..tostring(d[1]==b[1] and d[2]==b[1])"""),
            "2 true step true true",
        )
        # settings of REAPER: in memory only, and into its file too
        in_file = lambda: [
            line.strip() for line in open(r.dir + "/reaper.ini") if line.startswith("midivu=")
        ]
        before = in_file()
        eq(
            "a setting, in memory only",
            L(
                'local ok=r.set_config_var_string("midivu","33554435",0) return ok.." "..select(2,r.get_config_var_string("midivu"))'
            ),
            "1 33554435",
        )
        eq("... the file stays", in_file(), before)
        L('r.set_config_var_string("midivu","7",1)')
        eq("... and into the file", in_file(), ["midivu=7"])
        # locked regions
        eq(
            "split at the playhead or the locators, crop, split by a script: a locked region stays whole",
            L("""local o={} for _,x in ipairs{40012,40061,40508,0} do SONG() r.SetMediaItemInfo_Value(IT,"D_LENGTH",6) r.CreateNewMIDIItemInProj(T(2),0,6) r.SelectAllMediaItems(0,true) r.SetEditCurPos(3,false,false) r.GetSet_LoopTimeRange(true,false,2,4,false)
            local a=r.GetTrackMediaItem(T(1),0) r.SetMediaItemInfo_Value(a,"C_LOCK",1) if x>0 then r.Main_OnCommand(x,0) else r.SplitMediaItem(a,3) end r.GetSet_LoopTimeRange(true,false,0,0,false)
            local s={} for i=0,r.CountMediaItems(0)-1 do local it=r.GetMediaItem(0,i) s[#s+1]=("%d:%g+%g%s"):format(r.GetMediaTrackInfo_Value(r.GetMediaItem_Track(it),"IP_TRACKNUMBER"),r.GetMediaItemInfo_Value(it,"D_POSITION"),r.GetMediaItemInfo_Value(it,"D_LENGTH"),r.IsMediaItemSelected(it) and "*" or "") end o[#o+1]=table.concat(s," ") end return table.concat(o,", ")"""),
            "1:0+6 2:0+3 2:3+3*, 1:0+6* 2:0+2 2:2+2* 2:4+2, 1:0+6* 2:2+2*, 1:0+6* 2:0+6*",
        )
        # plug-ins
        eq(
            "ReaEQ says what its control stands for",
            L(
                """SONG() local t=T(1) local f=r.TrackFX_AddByName(t,"ReaEQ",false,-1) local o={} for _,x in ipairs{.1,.25,.5,.75,1} do r.TrackFX_SetParamNormalized(t,f,1,x) local _,a=r.TrackFX_GetFormattedParamValue(t,f,1) local _,b=r.TrackFX_FormatParamValueNormalized(t,f,1,x,"") a,b=a:match("^%-?[%d.]+"),b:match("^%-?[%d.]+") o[#o+1]=a==b and "same" or a.."/"..b end return table.concat(o," ")"""
            ),
            "same same same same same",
        )
        eq(
            "... and as the plug-in of a region",
            L(
                """local f=r.TakeFX_AddByName(TK,"ReaEQ",-1) local _,s=r.TakeFX_FormatParamValueNormalized(TK,f,1,.5,"") return s:match("^%-?[%d.]+") or s"""
            ),
            L(
                'local _,s=r.TrackFX_FormatParamValueNormalized(T(1),0,1,.5,"") return s:match("^%-?[%d.]+") or s'
            ),
        )
        eq(
            "the output is muted",
            L(
                'local m=r.GetMasterTrack(0) local g=function() return ("%.0f"):format(r.GetMediaTrackInfo_Value(m,"B_MUTE")) end local a=g() r.SetMediaTrackInfo_Value(m,"B_MUTE",1) local b=g() r.SetMediaTrackInfo_Value(m,"B_MUTE",0) return a..b..g()'
            ),
            "010",
        )
        # freeze, twice, with something else on the track in between, and Undo
        eq(
            "how often a track is frozen",
            L(
                """SONG() local t=T(1) r.TrackFX_AddByName(t,"ReaSynth",false,-1) r.SetOnlyTrackSelected(t) local o={} local function N() o[#o+1]=("%.0f"):format(r.GetMediaTrackInfo_Value(t,"I_FREEZECOUNT")) end N() r.Main_OnCommand(41223,0) N() r.TrackFX_AddByName(t,"ReaDelay",false,-1) N() r.Main_OnCommand(41223,0) N() r.Undo_DoUndo2(0) t=T(1) N() r.Main_OnCommand(41644,0) N()
          o[#o+1]=("%.0f"):format(r.GetMediaTrackInfo_Value(T(2),"I_FREEZECOUNT")) return table.concat(o)""",
                timeout=60,
            ),
            "0112100",
        )
        # a track that was asked while it was new, and has nothing on it when it is frozen: a region
        # without notes leaves no sound
        eq(
            "a track that is empty when it is frozen",
            L(
                """SONG() r.InsertTrackAtIndex(0,false) local t=r.GetTrack(0,0) local o={} local function N() o[#o+1]=("%.0f"):format(r.GetMediaTrackInfo_Value(t,"I_FREEZECOUNT")) end N() r.SetOnlyTrackSelected(t) r.TrackFX_AddByName(t,"ReaSynth",false,-1) r.CreateNewMIDIItemInProj(t,0,1) r.Main_OnCommand(41223,0) N() r.Main_OnCommand(41644,0) N() return table.concat(o)""",
                timeout=60,
            ),
            "010",
        )
        # lines
        eq(
            "a line: visible, active, armed",
            L(
                """SONG() r.SetOnlyTrackSelected(T(1)) r.Main_OnCommand(40406,0) local e=r.GetTrackEnvelopeByName(T(1),"Volume") local o={} for _,k in ipairs{"VISIBLE","ACTIVE","ARM"} do for _,v in ipairs{"0","1","0"} do r.GetSetEnvelopeInfo_String(e,k,v,true) o[#o+1]=select(2,r.GetSetEnvelopeInfo_String(e,k,"",false)) end r.GetSetEnvelopeInfo_String(e,k,"1",true) end return table.concat(o).." "..r.CountEnvelopePoints(e)"""
            ),
            "010010010 1",
        )
        eq(
            "... one step, and Undo",
            L(
                """local g=function(k) return select(2,r.GetSetEnvelopeInfo_String(r.GetTrackEnvelopeByName(T(1),"Volume"),k,"",false)) end local o={} for _,k in ipairs{"VISIBLE","ACTIVE","ARM"} do r.Undo_OnStateChangeEx2(0,"before",-1,-1) STEP(function() r.GetSetEnvelopeInfo_String(r.GetTrackEnvelopeByName(T(1),"Volume"),k,"0",true) end) o[#o+1]=g(k)..UNDO()..g(k) end return table.concat(o," ")"""
            ),
            "0step1 0step1 0step1",
        )
        eq(
            "points of an automation item: those that are seen",
            L("""local e=r.GetTrackEnvelopeByName(T(1),"Volume") local a=r.InsertAutomationItem(e,-1,0,2) for i=0,3 do r.InsertEnvelopePointEx(e,a|0x10000000,.25+i*.5,.5,0,0,false,true) end r.Envelope_SortPointsEx(e,a) r.GetSetAutomationItemInfo(e,a,"D_LOOPSRC",1,true) r.GetSetAutomationItemInfo(e,a,"D_STARTOFFS",.6,true) r.GetSetAutomationItemInfo(e,a,"D_LENGTH",5,true)
          local bad=0 for x=.5,4.5,.25 do local ok,t=r.GetEnvelopePointEx(e,a,r.GetEnvelopePointByTimeEx(e,a,x)) local best for i=0,r.CountEnvelopePointsEx(e,a)-1 do local _,p=r.GetEnvelopePointEx(e,a,i) if p<=x+1e-9 then best=p end end if not ok or math.abs(t-best)>1e-6 then bad=bad+1 end end return bad.." "..tostring((r.GetEnvelopePointEx(e,a,r.GetEnvelopePointByTimeEx(e,a,0)))).." "..r.GetEnvelopePointByTimeEx(e,-1,-1)"""),
            "0 false -1",
        )
        # markers
        eq(
            "markers: made, read, found again",
            L("""r.AddProjectMarker2(0,false,4,0,"A",1,0) r.AddProjectMarker2(0,true,8,12,"B",2,0x1000000|255) r.AddProjectMarker2(0,false,16,0,"",3,0)
          function M(i) return r.GetRegionOrMarker(0,i,"") end function G(m,k) return r.GetRegionOrMarkerInfo_Value(0,m,k) end function S(m,k,v) return r.SetRegionOrMarkerInfo_Value(0,m,k,v) end function N(m,v) return select(2,r.GetSetRegionOrMarkerInfo_String(0,m,"P_NAME",v or "",v~=nil)) end function ID(m) return select(2,r.GetSetRegionOrMarkerInfo_String(0,m,"GUID","",false)) end
          function ALL() local o={} for i=0,r.GetNumRegionsOrMarkers(0)-1 do local m=M(i) o[#o+1]=("%s %g-%g %d %d %x"):format(N(m),G(m,"D_STARTPOS"),G(m,"D_ENDPOS"),G(m,"B_ISREGION"),G(m,"I_NUMBER"),G(m,"I_CUSTOMCOLOR")//1|0) end return table.concat(o,"|") end
          local m=M(1) A,B=ID(M(0)),ID(m) return ALL().." "..tostring(ID(r.GetRegionOrMarker(0,-1,B))==B)..tostring(r.GetRegionOrMarker(0,-1,"{00000000-0000-0000-0000-000000000000}"))..tostring(M(3))"""),
            "A 4-4 0 1 0|B 8-12 1 2 10000ff| 16-16 0 3 0 truenilnil",
        )
        eq(
            "... moved past another, by its id",
            L(
                'local m=r.GetRegionOrMarker(0,-1,A) S(m,"D_STARTPOS",20) S(m,"I_CUSTOMCOLOR",0x1000000) N(m,"New") return ALL().." "..("%d"):format(G(m,"I_INDEX"))..tostring(ID(m)==A)'
            ),
            "B 8-12 1 2 10000ff| 16-16 0 3 0|New 20-20 0 1 1000000 2true",
        )
        eq(
            "... length, no name, no colour, the same id",
            L(
                'local m=r.GetRegionOrMarker(0,-1,B) S(m,"D_ENDPOS",14) N(m,"") S(m,"I_CUSTOMCOLOR",0) local a=ALL():match("[^|]*") S(m,"D_STARTPOS",9) N(m,"C") return a.." "..ALL():match("[^|]*").." "..tostring(ID(m)==B and G(m,"I_DISPLAYEDCOLOR")~=0)'
            ),
            " 8-14 1 2 0 C 9-14 1 2 0 true",
        )
        eq(
            "... and gone",
            L(
                'local m=r.GetRegionOrMarker(0,-1,B) r.DeleteProjectMarkerByIndex(0,G(m,"I_INDEX")//1|0) return ALL().." "..tostring(r.GetRegionOrMarker(0,-1,B))'
            ),
            " 16-16 0 3 0|New 20-20 0 1 1000000 nil",
        )
        # tempo: beats as the time base
        eq(
            "flags of tempo changes",
            L("""r.SNM_SetIntConfigVar("itemtimelock",1) r.SNM_SetIntConfigVar("tempoenvtimelock",1) P=function(i,m,b,t,n,d,l) return r.SetTempoTimeSigMarker(0,i,-1,m,b,t,n,d,l or false) end F=function(i,v) return ("%.0f"):format(r.GetSetTempoTimeSigMarkerFlag(0,i,v or 0,v~=nil)) end
          P(-1,0,0,120,4,4) P(-1,4,0,140,0,0) P(-1,6,0,100,3,4) P(-1,8,0,90,0,0) local a=F(0)..F(1)..F(2)..F(3)..F(4) F(2,3) return a.." "..F(0)..F(1)..F(2)..F(3).." "..r.CountTempoTimeSigMarkers(0)"""),
            "10100 1030 4",
        )
        eq(
            "a tempo and a signature on their way to another bar",
            L(
                """local o={} local function W(i) local _,t,m,b,v,n=r.GetTempoTimeSigMarker(0,i) o[#o+1]=("%.4f %d.%.3f %g %d"):format(t,m,b+1e-9,v,n) end P(1,5,2,140,0,0) W(1) P(2,7,0,100,3,4) W(2) return table.concat(o,"|")"""
            ),
            "11.0000 5.2.000 140 -1|13.5714 7.0.000 100 3",
        )
        eq(
            "three signatures past each other: none is lost, no tempo moves",
            L(f"""P(0,0,0,108,4,4) for i=r.CountTempoTimeSigMarkers(0)-1,1,-1 do r.DeleteTempoTimeSigMarker(0,i) end P(-1,3,0,108,6,4) P(-1,5,0,145,6,8) P(-1,6,0,72,3,8) P(-1,10,1.5,79,0,0)
          local E=dofile("{ROOT}/scripts/reapertino_list_data.lua") local o={{}} for _,x in ipairs(E.signatures()) do if x.m>0 then o[#o+1]=x end end local a=tostring(E.move_signatures(o,3))
          for _,x in ipairs(E.signatures()) do a=a.." "..("%d:%d/%d"):format(x.m,x.n,x.d) end for _,x in ipairs(E.tempos()) do a=a.." "..("%.0f"):format(x.bpm) end return a"""),
            "true 0:4/4 6:6/4 8:6/8 9:3/8 108 108 145 72 79",
        )
        # a command that only selects
        L(
            f'SONG() r.CreateNewMIDIItemInProj(T(1),4,6) r.SelectAllMediaItems(0,false) r.SetMediaItemSelected(IT,true) r.Undo_OnStateChangeEx2(0,"before",-1,-1) r.SetMediaTrackInfo_Value(T(2),"D_VOL",.5) r.Undo_OnStateChangeEx2(0,"later",-1,-1) UNDO() r.SetMediaItemSelected(r.GetTrackMediaItem(T(1),0),true) r.Main_OnCommand(r.AddRemoveReaScript(true,0,"{ROOT}/scripts/reapertino_select_next.lua",true),0)'
        )
        time.sleep(0.3)
        eq(
            "selecting the next region is no undo step, Redo stays",
            L(
                'return tostring(r.IsMediaItemSelected(r.GetTrackMediaItem(T(1),1))).." "..tostring(r.Undo_CanUndo2(0)).." "..tostring(r.Undo_CanRedo2(0))'
            ),
            "true before later",
        )
        # tracks
        eq(
            "a new track below the last one of a stack belongs to it",
            L(
                """SONG() r.InsertTrackAtIndex(2,false) r.SetMediaTrackInfo_Value(T(1),"I_FOLDERDEPTH",1) r.SetMediaTrackInfo_Value(T(2),"I_FOLDERDEPTH",-1) r.SetOnlyTrackSelected(T(2)) r.Main_OnCommand(40914,0) r.Main_OnCommand(40001,0) local o={} for i=1,r.CountTracks(0) do o[i]=("%.0f"):format(r.GetMediaTrackInfo_Value(T(i),"I_FOLDERDEPTH")) end return table.concat(o," ")..tostring(r.IsTrackSelected(T(3)))"""
            ),
            "1 0 -1 0true",
        )
        eq(
            "... below a closed stack it stays outside",
            L(
                """SONG() r.InsertTrackAtIndex(2,false) r.SetMediaTrackInfo_Value(T(1),"I_FOLDERDEPTH",1) r.SetMediaTrackInfo_Value(T(2),"I_FOLDERDEPTH",-1) r.SetMediaTrackInfo_Value(T(1),"I_FOLDERCOMPACT",2) r.SetOnlyTrackSelected(T(1)) r.Main_OnCommand(40914,0) r.Main_OnCommand(40001,0) local o={} for i=1,r.CountTracks(0) do o[i]=("%.0f"):format(r.GetMediaTrackInfo_Value(T(i),"I_FOLDERDEPTH")) end return table.concat(o," ")"""
            ),
            "1 -1 0 0",
        )
        eq(
            "a setting of the project",
            L(
                'r.SNM_SetIntConfigVar("projmeasoffs",-3) local a,b=r.get_config_var_string("projmeasoffs") return tostring(a)..b..tostring((r.get_config_var_string("no such thing")))'
            ),
            "true-3false",
        )
    return T.end()


if __name__ == "__main__":
    sys.exit(main())
