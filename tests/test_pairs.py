#!/usr/bin/env python3
"""The features of 1.1 against each other: each one after each other one, on the same region and track, with the helper running.
  python3 tests/test_pairs.py audio [words]      Flex, Flex Pitch, Bounce, Live Loops, alternatives, sampler, drums ... on an audio track
  python3 tests/test_pairs.py notes [words]      MIDI Transform, alternatives, patterns, bounce ... on a MIDI track
  python3 tests/test_pairs.py audio all          every feature with every one: an hour. Without it only those in OFTEN, first and second

After each pair: Undo gives back the project after the first one, a second Undo the project before it, Redo twice the present one, and saved and opened again
it is the same. words: only pairs with one of them in the name, 1/2: the first half of the pairs. A feature may refuse ("This track is frozen"), then it changes nothing and makes no step."""

import re

from project import *
from test_pitch_region import voice
from test_sessions import Walk, parts
from test_sessions import lab as session_lab

LUA = (
    r"""
local function track() for i=0,r.CountTracks(0)-1 do local t=r.GetTrack(0,i) if select(2,r.GetSetMediaTrackInfo_String(t,"P_EXT:test","",false))~="" then return t end end end
-- the region of this track that is heard at 2.5 s, else its first one that is heard
local function region() local t,first=track() for i=0,r.CountTrackMediaItems(t)-1 do local it=r.GetTrackMediaItem(t,i)
  if r.GetMediaItemInfo_Value(it,"C_LANEPLAYS")>0 or r.GetMediaTrackInfo_Value(t,"I_FREEMODE")~=2 then first=first or it if P(it)<=2.5 and P(it)+L(it)>2.5 then return it end end end return first end
local function pick() r.SelectAllMediaItems(0,false) r.SetOnlyTrackSelected(track()) local it=region() if it then r.SetMediaItemSelected(it,true) end r.SetCursorContext(1,nil) r.SetEditCurPos2(0,2.5,false,false) r.UpdateArrange() return it end
local function step(name,fn) r.Undo_BeginBlock2(0) local a,b=fn() r.Undo_EndBlock2(0,a and "ReaPertino: "..name or "",a and -1 or 0) return a,b end
local S=r.GetResourcePath().."/%s/" local function load(n) MOD=MOD or {} MOD[n]=MOD[n] or dofile(S.."reapertino_"..n..".lua") return MOD[n] end
local function command(n) r.Main_OnCommand(r.NamedCommandLookup("_RSREAPERTINO_"..n),0) end
"""
    % SCR_DIR
)
TWO_REGIONS = r"""
for _,p in ipairs{1,7} do local it=r.AddMediaItemToTrack(t) local k=r.AddTakeToMediaItem(it) r.SetMediaItemTake_Source(k,r.PCM_Source_CreateFromFile(os.getenv("RP_OUT").."/voice.wav")) r.GetSetMediaItemTakeInfo_String(k,"P_NAME","Voice",true)
  r.SetMediaItemInfo_Value(it,"D_POSITION",p) r.SetMediaItemInfo_Value(it,"D_LENGTH",4.2) r.SetMediaItemInfo_Value(it,"B_LOOPSRC",0) end r.TrackFX_AddByName(t,"ReaEQ",false,-1) """
TWO_MIDI_REGIONS = r"""
for _,p in ipairs{1,7} do local it=r.CreateNewMIDIItemInProj(t,p,p+4,false) local k=r.GetActiveTake(it) for i=0,7 do local x=p+i*.5+.02*(i%3) r.MIDI_InsertNote(k,false,false,r.MIDI_GetPPQPosFromProjTime(k,x),r.MIDI_GetPPQPosFromProjTime(k,x+.4),0,48+i*3,60+i*6,true) end r.MIDI_Sort(k) end
r.TrackFX_AddByName(t,"ReaSynth",false,-1) """
SONG = r"""while r.CountTracks(0)>0 do r.DeleteTrack(r.GetTrack(0,0)) end for i=0,3 do r.InsertTrackAtIndex(i,false) end r.SetMediaTrackInfo_Value(r.GetTrack(0,0),"I_FOLDERDEPTH",1) r.SetMediaTrackInfo_Value(r.GetTrack(0,2),"I_FOLDERDEPTH",-1)
local t=r.GetTrack(0,1) r.GetSetMediaTrackInfo_String(t,"P_EXT:test","1",true) r.GetSetMediaTrackInfo_String(t,"P_NAME","Tested",true) for i,n in ipairs{"Stack","","Other","Last"} do if n~="" then r.GetSetMediaTrackInfo_String(r.GetTrack(0,i-1),"P_NAME",n,true) end end
%s r.SetOnlyTrackSelected(t) r.Main_OnCommand(40406,0) local e=r.GetTrackEnvelopeByName(t,"Volume") r.InsertEnvelopePoint(e,3,r.ScaleToEnvelopeMode(r.GetEnvelopeScalingMode(e),.6),0,0,false,false)
r.SetCurrentBPM(0,120,false) r.GetSet_LoopTimeRange2(0,true,true,2,4,false) r.GetSetRepeatEx(0,0) r.TrackList_AdjustWindows(false) r.UpdateArrange() r.Main_SaveProjectEx(0,os.getenv("RP_OUT").."/pairs.rpp",0)"""

# Each returns nothing. pick() has selected the region and its track
BOTH = {
    "new alternative": 'command"ALTERNATIVE_NEW"',
    "duplicate alternative": 'command"ALTERNATIVE_DUPLICATE"',
    "next alternative": 'command"ALTERNATIVE_NEXT"',
    "delete inactive": 'command"ALTERNATIVE_DELETE_INACTIVE"',
    "rotate": 'command"ROTATE_RIGHT"',
    "split": 'command"SPLIT"',
    "join": 'for i=0,r.CountTrackMediaItems(track())-1 do r.SetMediaItemSelected(r.GetTrackMediaItem(track(),i),true) end command"JOIN"',
    "cut section": 'command"CUT_SECTION"',
    "copy and insert section": 'command"COPY_SECTION" command"INSERT_SECTION"',
    "freeze": 'command"FREEZE_ON"',
    "unfreeze": 'command"FREEZE_OFF"',
    "duplicate track": 'command"DUPLICATE_TRACK"',
    "skip cycle": 'command"SKIP_CYCLE"',
    "sort plug-ins": 'command"PLUGINS_SORT"',
    "transpose": 'command"TRANSPOSE_UP"',
    "bounce": 'local B=load"bounce" local e=B.normal() e.normalize="off" e.dest="sel" local ok,why=B.go(e,"") if not ok then REFUSED=tostring(why) end',
    "bounce to a new track": 'local B=load"bounce" local e=B.normal() e.normalize="off" local ok,why=B.go(e,"") if not ok then REFUSED=tostring(why) end',
    "close the stack": 'command"STACK_CLOSE"',
}
AUDIO = {
    "Flex": """step("Flex",function() local F=load"flex_engine" local doc,why=F.read{it} if not doc then REFUSED=why return false end doc.set.quantize=true doc.set.leave=0
        local hits={} for i,s in ipairs{.3,.83,1.36,2.06,2.6,3.4} do hits[i]={s=s,v=.5} end local plan=F.plan(doc,F.hits(doc,doc.members[1],hits)) return F.write(doc,plan) end)""",
    "Flex Pitch": """step("Flex Pitch",function() local F,E,ear=load"flex_engine",load"pitch_engine",load"pitch_ear" PITCH=PITCH or dofile(S.."reapertino_pitch_region.lua")(E,F) local R=PITCH local d,why=R.read(it) if not d then REFUSED=why return false end
        local j=ear.job(d.src) while not j.done and not j.fault do j:step(1) end local l={} for k,n in ipairs(j.notes) do l[k]={a=n.s0,b=n.s1,p=n.p+d.tune} end d.track=R.track(d,j.track) d.notes=d.notes and E.merge(d.notes,l) or l
        if d.notes[2] then d.notes[2].to=62 end return R.write(d,E.curve(d.track,d.notes,d.set),d.track) end)""",
    "cell of Live Loops": """step("Live Loops",function() local G=load"live_engine" local cell,why=G.grid.from_region(it) if not cell then REFUSED=why return false end if G.grid.why_not(track()) then REFUSED=G.grid.why_not(track()) return false end G.put(track(),2,cell) return true end)""",
    "Analyzer": """step("Analyzer",function() local A=load"analyzer" for i=0,r.TrackFX_GetCount(track())-1 do local _,n=r.TrackFX_GetFXName(track(),i) if n:find"ReaEQ" and not A.of(track(),i) then return A.switch_on(track(),i) end end return false end)""",
    "sampler": 'local SA=load"sampler" local s=SA.look() if s then local o=SA.normal() SA.go(s,SA.zones(s,o),o,"Kit") end',
    "drums": """local D=load"drums" local s=D.look() if s then local H=load"region_hits" local l=H.listen(s.items) while not l:step(.05) do end D.go(s,l.hits,D.normal()) end""",
    "reverse": 'command"REVERSE"',
}
NOTES = {
    "Transform": """step("MIDI Transform",function() local E=load"transform_engine" return (E.apply("regions",E.Sets.new("reverse_pitch"),nil,3)) end)""",
    "quantize": 'command"QUANTIZE"',
    "convert the pattern": 'command"CONVERT_PATTERN"',
    "MIDI effect": """step("MIDI effect",function() return r.TrackFX_AddByName(track(),"JS:ReaPertino/reapertino_arpeggiator.jsfx",false,-1000)>=0 end)""",
    "piano roll with other regions": "r.Main_OnCommand(40153,0)",
}


# what changes the regions of a track in its own way, and is used together the most
OFTEN = (
    "Flex",
    "Flex Pitch",
    "Transform",
    "cell of Live Loops",
    "duplicate alternative",
    "next alternative",
    "bounce",
    "rotate",
    "copy and insert section",
    "freeze",
    "quantize",
)


class Pairs:
    def __init__(s, r, report, song, features):
        s.r, s.report, s.features = r, report, features
        s.lua(SONG % song, 60)
        s.lua('r.SetExtState("ReaPertino","other_regions","512 0",false)')

    def lua(s, code, timeout=60):
        return s.r.lua(KIT + SNAP + LUA + code, timeout)

    def look(s):
        """the project as text, and the names of Undo and Redo. Without the text of what the test itself needs"""
        s.r.rounds(12)  # the helper has done its part
        text = s.lua("return snap()").split("\1")
        # the Analyzer and the player of Live Loops count something in their first parameter
        text[0] = re.sub(r"(?m)^\d+( -)+$", "(counts)", text[0])
        extra = [""] * 9
        return parts(text + extra)

    def open(s, name):
        s.lua(
            f'if r.MIDIEditor_GetActive() then r.MIDIEditor_OnCommand(r.MIDIEditor_GetActive(),2) end r.Main_openProject("noprompt:"..os.getenv("RP_OUT").."/{name}.rpp")'
        )

    def do(s, name):
        """why it refused, or nothing"""
        return s.lua(f'REFUSED="" local it=pick() if it then {s.features[name]} end return REFUSED')

    def pair(s, first, second):
        check = lambda what, a, b: s.report.check(
            f"{first}, then {second}: {what}", not diff(a, b), " / ".join(diff(a, b, most=6))
        )
        s.open("pairs")
        states = [s.look()]
        try:
            for name in (first, second):
                s.do(name)
                states.append(s.look())
        except (RuntimeError, TimeoutError) as fault:
            s.report.check(f"{first}, then {second}: no error", False, str(fault)[:400])
            return
        undone = 0
        for i in (1, 0):
            for _ in range(3):
                now = s.look()
                if not diff(states[i], now) or now["undo"].startswith("nil|"):
                    break
                s.lua("r.Undo_DoUndo2(0)")
                undone += 1
            check(f"Undo back to {'the first one' if i else 'the beginning'}", states[i], s.look())
        for _ in range(undone):
            s.lua("r.Undo_DoRedo2(0)")
        check("Redo", states[2], s.look())
        s.lua('r.Main_SaveProjectEx(0,os.getenv("RP_OUT").."/saved.rpp",0)')
        s.open("saved")
        check("saved and opened", states[2], s.look())


def copy_section(report):
    """Copy Section cuts copies of the regions that lie across a locator. A command that changes nothing must not get a step for that"""
    with session_lab(7) as r:
        song = Walk(r)
        song.begin()
        song.reset()
        song.lua(
            """r.SetMediaTrackInfo_Value(T(2),"D_VOL",.6) r.CreateNewMIDIItemInProj(T(12),3,8,false) r.GetSet_LoopTimeRange2(0,true,true,4,5,false)
            r.Undo_OnStateChangeEx2(0,"a region",-1,-1)"""
        )
        for name in ("COPY_SECTION", "HIDE_GROUP_8"):
            song.command(name)
            r.rounds(12)
        now = song.lua("return tostring(r.Undo_CanUndo2(0))")
    report.check(
        "Copy Section with parts of MIDI regions, then a command that changes nothing: no undo step",
        now == "a region",
        now,
    )


def chosen(features, words):
    """the pairs to try, see above"""
    share = next((w for w in words if re.fullmatch(r"\d+/\d+", w)), "1/1")
    words = [w for w in words if w != share]
    every = [(a, b) for a in features for b in features]
    if not words:
        every = [(a, b) for a, b in every if a in OFTEN and b in OFTEN]
    elif words != ["all"]:
        every = [(a, b) for a, b in every if any(w in f"{a}, then {b}" for w in words)]
    part, parts = map(int, share.split("/"))
    return every[part - 1 :: parts]


def main():
    part = (sys.argv + ["audio"])[1]
    words = sys.argv[2:]
    report = Report("pairs " + part)
    features = {**BOTH, **(AUDIO if part == "audio" else NOTES)}
    song = TWO_REGIONS if part == "audio" else TWO_MIDI_REGIONS
    if part == "notes" and (not words or words[0].startswith("1/")):
        copy_section(report)
    with installed() as r:
        r.close_about()
        voice(r.dir + "/voice.wav")
        pairs = Pairs(r, report, song, features)
        for first, second in chosen(features, words):
            pairs.pair(first, second)
    return report.end()


if __name__ == "__main__":
    sys.exit(main())
