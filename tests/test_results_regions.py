#!/usr/bin/env python3
"""The exact result of every command in scripts/reapertino_core_region_*.lua.

  test_results_regions.py [part ...] [-v] [-k text]      parts: see PARTS at the end; without a name all, one after the other. -k: only cases with this text in the name

A small song is built for it, see SONG. Its state is written as one line per track, and a case says only what has to be different after the command:
everything it does not name has to be as before, down to REAPER's own text of each other track. Every case also checks the undo step: its name, that it
is only one, that Undo gives back everything and Redo the result. A case without a step (undo=None) checks that Undo AND Redo are left alone.

  2+4 | *8+4 off1 rate1.25    regions of a track: place+length in seconds, * = selected, then only what is not normal: off = start in the file, rate, fi fo = fades (the 10 ms that REAPER gives to every audio region are normal),
                              ai ao = automatic fades, loop, lock, mute, grpA grpB = groups, snap, vol, pitch, "name" (when it is not the track's name), 2/3(..;..) = second of three takes
  n[2-2.5:60 ...]             the notes that sound in the region, loops included: start-end:pitch in seconds of the project
Heard: the clicks of the audio track as REAPER plays them, "time:number of the click in the file"."""

from project import *
import argparse, ast, re
from test_scripts import KIT

SONG = (
    f"OLD={str(VERSION < 7070).lower()}"
    + r"""
function wipe() for i=r.CountTracks(0)-1,0,-1 do r.DeleteTrack(r.GetTrack(0,i)) end for i=r.CountProjectMarkers(0)-1,0,-1 do r.DeleteProjectMarkerByIndex(0,i) end for i=r.CountTempoTimeSigMarkers(0)-1,0,-1 do r.DeleteTempoTimeSigMarker(0,i) end r.GetSet_LoopTimeRange2(0,true,true,0,0,false) r.GetSet_LoopTimeRange2(0,true,false,0,0,false) end
function track(n,depth) r.InsertTrackAtIndex(r.CountTracks(0),false) local t=T(r.CountTracks(0)) r.GetSetMediaTrackInfo_String(t,"P_NAME",n,true) r.SetMediaTrackInfo_Value(t,"I_FOLDERDEPTH",depth or 0) return t end
-- a MIDI region with a note of half a second at every full second, 60 62 64 65 67 69 71 72 ...
SCALE={60,62,64,65,67,69,71,72,74,76,77,79}
function midi(t,p,l,list) if type(t)=="number" then t=T(t) end local it=r.CreateNewMIDIItemInProj(t,p,p+l,false) r.SetMediaItemInfo_Value(it,"B_LOOPSRC",0) local tk=r.GetActiveTake(it) r.GetSetMediaItemTakeInfo_String(tk,"P_NAME",select(2,r.GetTrackName(t)),true)
  if not list then list={} for i=0,math.ceil(l)-1 do list[#list+1]={i,i+.5,SCALE[i%12+1]} end end
  for _,n in ipairs(list) do r.MIDI_InsertNote(tk,false,false,math.floor(r.MIDI_GetPPQPosFromProjTime(tk,p+n[1])+.5),math.floor(r.MIDI_GetPPQPosFromProjTime(tk,p+n[2])+.5),0,n[3],n[4] or 90,true) end r.MIDI_Sort(tk) return it end
-- an audio region of a file of ten seconds with a click (50 ms of 100 Hz) at every full second; each click has its own loudness
function clickfile() local p=os.getenv("RP_OUT").."/clicks.wav" local f=io.open(p,"rb") if f then f:close() return p end f=io.open(p,"wb") local sr,n=8000,80000 f:write("RIFF",string.pack("<I4",36+n*2),"WAVEfmt ",string.pack("<I4I2I2I4I4I2I2",16,1,1,sr,sr*2,2,16),"data",string.pack("<I4",n*2))
  local b={} for i=0,n-1 do local k=i%sr local a=(i//sr+1)*.08 b[#b+1]=string.pack("<i2",k<400 and math.floor(32000*a*math.sin(k*math.pi/40)) or 0) end f:write(table.concat(b)) f:close() return p end
function audio(t,p,l,off,rate) if type(t)=="number" then t=T(t) end local it=r.AddMediaItemToTrack(t) local tk=r.AddTakeToMediaItem(it) r.SetMediaItemTake_Source(tk,r.PCM_Source_CreateFromFile(clickfile())) r.SetMediaItemInfo_Value(it,"D_POSITION",p) r.SetMediaItemInfo_Value(it,"D_LENGTH",l) r.SetMediaItemInfo_Value(it,"B_LOOPSRC",0)
  r.SetMediaItemTakeInfo_Value(tk,"D_STARTOFFS",off or 0) r.SetMediaItemTakeInfo_Value(tk,"D_PLAYRATE",rate or 1) r.SetMediaItemTakeInfo_Value(tk,"B_PPITCH",0) r.GetSetMediaItemTakeInfo_String(tk,"P_NAME",select(2,r.GetTrackName(t)),true) return it end
function addtake(it,off,name) local a=r.GetActiveTake(it) local tk=r.AddTakeToMediaItem(it) r.SetMediaItemTake_Source(tk,r.PCM_Source_CreateFromFile(clickfile())) r.SetMediaItemTakeInfo_Value(tk,"D_STARTOFFS",off) r.GetSetMediaItemTakeInfo_String(tk,"P_NAME",name,true) r.SetActiveTake(a) return tk end
function takeenv(it,...) local s={} sel(it) r.Main_OnCommand(40693,0) local e=r.GetTakeEnvelopeByName(r.GetActiveTake(it),"Volume") r.DeleteEnvelopePointRange(e,-1,1e9) for _,q in ipairs{...} do r.InsertEnvelopePoint(e,q[1],r.ScaleToEnvelopeMode(r.GetEnvelopeScalingMode(e),q[2]),0,0,false,true) end r.Envelope_SortPoints(e) return e end
function trackenv(t,...) tsel(t) if not env(t,"Volume") then r.Main_OnCommand(40406,0) end local e=env(t,"Volume") local m=r.GetEnvelopeScalingMode(e) r.DeleteEnvelopePointRange(e,-1,1e9) for _,q in ipairs{...} do r.InsertEnvelopePoint(e,q[1],r.ScaleToEnvelopeMode(m,q[2]),0,0,false,true) end r.Envelope_SortPoints(e) tsel() r.SetCursorContext(1,nil) return e end
function S(it,k,v) r.SetMediaItemInfo_Value(it,k,v) end function K(it,k,v) r.SetMediaItemTakeInfo_Value(r.GetActiveTake(it),k,v) end
function cursor(t) r.SetEditCurPos2(0,t,false,false) end
function qn(t) return r.TimeMap2_timeToQN(0,t) end
function num(x) local s=string.format("%.6f",x):gsub("0+$",""):gsub("%.$","") return s=="-0" and "0" or s end
-- before 7.70 REAPER leaves the group's number to the last region of a group. A group of one does nothing: not compared there
function lonely(g) local n=0 for i=0,r.CountMediaItems(0)-1 do if r.GetMediaItemInfo_Value(r.GetMediaItem(0,i),"I_GROUPID")==g then n=n+1 end end return n<2 end
function region(it,tname)
  local g=function(k) return r.GetMediaItemInfo_Value(it,k) end local p,l=P(it),L(it) local o={(r.IsMediaItemSelected(it) and "*" or "")..num(p).."+"..num(l)} local function add(s) o[#o+1]=s end
  local n=r.CountTakes(it) local a=r.GetActiveTake(it) local MID=a and r.TakeIsMIDI(a)
  local function one(tk) local q=function(k) return r.GetMediaItemTakeInfo_Value(tk,k) end local w={} if not MID and math.abs(q"D_STARTOFFS")>1e-7 then w[#w+1]="off"..num(q"D_STARTOFFS") end if q"D_PLAYRATE"~=1 then w[#w+1]="rate"..num(q"D_PLAYRATE") end if q"D_PITCH"~=0 then w[#w+1]="pitch"..num(q"D_PITCH") end if q"I_CUSTOMCOLOR"~=0 then w[#w+1]="takecolor" end
    local nm=r.GetTakeName(tk) if nm~=tname then w[#w+1]='"'..nm..'"' end
    for e=0,r.CountTakeEnvelopes(tk)-1 do local v=r.GetTakeEnvelope(tk,e) local z={} for i=0,r.CountEnvelopePoints(v)-1 do local _,t,x=r.GetEnvelopePoint(v,i) z[#z+1]=num(t)..":"..num(r.ScaleFromEnvelopeMode(r.GetEnvelopeScalingMode(v),x)) end w[#w+1]="env("..table.concat(z," ")..")" end return table.concat(w," ") end
  if a then if n==1 then local s=one(a) if s~="" then add(s) end else local z={} local at=0 for i=0,n-1 do local tk=r.GetTake(it,i) if tk==a then at=i+1 end z[#z+1]=tk and one(tk) or "" end add(at.."/"..n.."("..table.concat(z,"; ")..")") end end
  for _,k in ipairs{{"D_FADEINLEN","fi"},{"D_FADEOUTLEN","fo"},{"D_SNAPOFFSET","snap"}} do if g(k[1])>1e-7 and not (not MID and k[1]:find"FADE" and math.abs(g(k[1])-.01)<1e-7) then add(k[2]..num(g(k[1]))) end end
  for _,k in ipairs{{"D_FADEINLEN_AUTO","ai"},{"D_FADEOUTLEN_AUTO","ao"}} do if g(k[1])>1e-7 then add(k[2]..num(g(k[1]))) end end
  if g"I_GROUPID">0 and not (OLD and lonely(g"I_GROUPID")) then local G=math.floor(g"I_GROUPID") if not GROUPS[G] then GROUPS.n=GROUPS.n+1 GROUPS[G]=string.char(64+GROUPS.n) end add("grp"..GROUPS[G]) end
  if g"D_VOL"~=1 then add("vol"..num(g"D_VOL")) end if g"C_LOCK">0 then add"lock" end if g"B_MUTE">0 then add"mute" end if g"I_CUSTOMCOLOR"~=0 then local R,G,B=r.ColorFromNative(math.floor(g"I_CUSTOMCOLOR")&0xFFFFFF) add("color"..R.."."..G.."."..B) end
  if g"B_LOOPSRC"~=0 then add"loop" end local _,lp=r.GetSetMediaItemInfo_String(it,"P_EXT:reapertino_loop","",false) if lp~="" then add"looped" end
  if a and r.TakeIsMIDI(a) then local z={} local n0=select(2,r.MIDI_CountEvts(a)) local round=g"B_LOOPSRC">0 and (r.GetMediaSourceLength(r.GetMediaItemTake_Source(a))) or 1e9          -- in quarter notes: a loop repeats by them, also over a change of tempo
    for pass=0,round<1e9 and math.ceil(qn(p+l)/round)+1 or 0 do if n0>300 then break end for i=0,n0-1 do local _,s,mu,x,y,c,q=r.MIDI_GetNote(a,i) x,y=r.TimeMap2_QNToTime(0,r.MIDI_GetProjQNFromPPQPos(a,x)+pass*round),r.TimeMap2_QNToTime(0,r.MIDI_GetProjQNFromPPQPos(a,y)+pass*round) if y>p+1e-4 and x<p+l-1e-4 then z[#z+1]={math.max(x,p),math.min(y,p+l),q} end end end
    table.sort(z,function(x,y) if x[1]~=y[1] then return x[1]<y[1] end return x[3]<y[3] end) for i,x in ipairs(z) do z[i]=num(x[1]).."-"..num(x[2])..":"..x[3] end add("n["..table.concat(z," ").."]") end
  return table.concat(o," ")
end
function state() GROUPS={n=0}
  local o={} local names={} local function put(k,v) o[#o+1]=k.."\t"..v end
  for i=1,r.CountTracks(0) do local t=T(i) local _,n=r.GetTrackName(t) names[#names+1]=n..(tv(i,"I_SELECTED")>0 and "*" or "")..(r.GetTrackDepth(t)>0 and ":"..r.GetTrackDepth(t) or "") local z={} for k=1,r.CountTrackMediaItems(t) do z[#z+1]=region(I(i,k),n) end put(n,table.concat(z," | "))
    local c=r.GetTrackColor(t) if c~=0 then local R,G,B=r.ColorFromNative(c&0xFFFFFF) put("color "..n,R.."."..G.."."..B) end
    for e=0,r.CountTrackEnvelopes(t)-1 do local v=r.GetTrackEnvelope(t,e) local _,en=r.GetEnvelopeName(v) local z={} for k=0,r.CountEnvelopePoints(v)-1 do local _,x,y=r.GetEnvelopePoint(v,k) z[#z+1]=num(x)..":"..num(r.ScaleFromEnvelopeMode(r.GetEnvelopeScalingMode(v),y)) end for k=0,r.CountAutomationItems(v)-1 do z[#z+1]="item "..num(r.GetSetAutomationItemInfo(v,k,"D_POSITION",0,false)).."+"..num(r.GetSetAutomationItemInfo(v,k,"D_LENGTH",0,false)) end put(en.." "..n,table.concat(z," ")) end end
  local sw={} for _,k in ipairs{40310,40311,1157,1156,40041,40070,40621} do sw[#sw+1]=k.."="..r.GetToggleCommandState(k) end put("switches",table.concat(sw," "))          -- ripple per track and for all, snap, groups, automatic crossfades, automation moves with regions, link of time selection and locators: no command may leave them changed
  put("tracks",table.concat(names," ")) put("sel",(seltxt():gsub("%.0+%f[^%d]",""))) put("cur",num(cur())) local a,b=loc() put("locators",num(a).." "..num(b)) a,b=r.GetSet_LoopTimeRange2(0,false,false,0,0,false) put("range",num(a).." "..num(b))
  a,b=r.GetSet_ArrangeView2(0,false,0,0,0,0) put("view",num(a).." "..num(b)) put("marquee",rs())
  local z={} for i=0,r.CountProjectMarkers(0)-1 do local _,g,p,e,n=r.EnumProjectMarkers3(0,i) z[#z+1]=n.."@"..num(p)..(g and "-"..num(e) or "") end put("markers",table.concat(z," "))
  z={} for i=0,r.CountTempoTimeSigMarkers(0)-1 do local _,t,_,_,bpm,a,b=r.GetTempoTimeSigMarker(0,i) z[#z+1]=num(t)..":"..num(bpm)..(a>0 and " "..a.."/"..b or "") end put("tempo",table.concat(z," "))
  return table.concat(o,"\n")
end
-- the clicks that a track plays, as "time:which click of the file"
function heard(i) local a=r.CreateTrackAudioAccessor(T(i)) local sr,B=44100,147 local o,quiet={},1e9 local e=0 for k=1,r.CountTrackMediaItems(T(i)) do e=math.max(e,P(I(i,k))+L(I(i,k))) end local buf=r.new_array(B) local peak,at,rest,loud=0,nil,0,0
  for q=0,math.ceil(math.min(e,60)*sr/B) do local t0=q*B/sr buf.clear() local s=r.GetAudioAccessorSamples(a,sr,1,t0,B,buf)>0 and buf.table() or nil          -- small blocks: where a region ends inside one, REAPER leaves old samples in the rest of it
    for k=1,B do local x=s and math.abs(s[k]) or 0 if x~=x or x>2 then x=0 end if at then peak=math.max(peak,x) loud=loud+(x>.02 and 1 or 0) rest=rest-1 if rest==0 then if loud>400 then o[#o+1]=string.format("%.3f:%d",at,math.floor(peak/.08+.5)-1) end at=nil quiet=0 end elseif x>.02 and quiet>3000 then at=t0+(k-1)/sr peak=x loud=0 rest=2000 elseif x>.02 then quiet=0 else quiet=quiet+1 end end end
  r.DestroyAudioAccessor(a) return table.concat(o," ") end
"""
)
TRACKS = r"""local a=track"Keys" midi(a,2,4) midi(a,8,4) midi(a,14,4) a=track"Pad" midi(a,2,4) midi(a,8,4) a=track"Vox" audio(a,2,4) audio(a,8,4,2) audio(a,14,4,4)
 track("Drums",1) a=track"Kick" midi(a,2,4) midi(a,8,4) a=track("Snare",-1) midi(a,8,4) track"Empty" a=track"Gtr" audio(a,4,4,1,1.25)
 sel() tsel() cursor(0) r.GetSetRepeat(0) r.GetSet_ArrangeView2(0,true,0,0,0,30) r.SetCursorContext(1,nil)"""
# 120 bpm, 4/4: a bar is 2 s
WORLDS = {
    "song": "",
    # slower from 10 s on, in the middle of the second regions; bars at 8, 10, 12.667, 15.333
    "tempo": "r.SetTempoTimeSigMarker(0,-1,10,-1,-1,90,4,4,false) r.UpdateTimeline() ",
    # 3/4: a bar is 1.5 s
    "waltz": "r.SetTempoTimeSigMarker(0,-1,0,-1,-1,120,3,4,false) r.UpdateTimeline() ",
}
NUM = re.compile(r"-?(?:\d+(?:\.\d+)?|\.\d+)")


def same(a, b, tol):
    """texts are equal, their numbers up to tol. A number of the expected text may stand in any notation"""
    return NUM.sub("#", a) == NUM.sub("#", b) and all(
        abs(float(x) - float(y)) <= tol for x, y in zip(NUM.findall(a), NUM.findall(b))
    )


SCALE = [60, 62, 64, 65, 67, 69, 71, 72]


def n(at, a=None, b=None):
    """the notes of a normal region whose first note is at "at", as far as they sound from a to b"""
    a = at if a is None else a
    b = at + 4 if b is None else b
    return (
        "n["
        + " ".join(
            f"{max(at + i, a):.10g}-{min(at + i + 0.5, b):.10g}:{SCALE[i]}"
            for i in range(4)
            if at + i + 0.5 > a + 1e-4 and at + i < b - 1e-4
        )
        + "]"
    )


def m(p, l=4, at=None, more=""):
    """a normal MIDI region at p, whose notes begin at "at"; more: its other properties"""
    at = p if at is None else at
    s = "*" if str(p)[:1] == "*" else ""
    q = float(str(p).lstrip("*"))
    at = q if at is p else at
    return f"{s}{q:.10g}+{l:.10g}" + (" " + more if more else "") + " " + n(at, q, q + l)


def J(*a):
    return " | ".join(a)


# so that no part takes long: part, beginnings of names, new part
PIECES = [
    ("delete", ("Cut", "Copy", "Split", "Marquee stays: Split"), "cut"),
    (
        "overwrite",
        (
            "Flatten",
            "Delete Take",
            "Convert",
            "Marquee stays: Fl",
            "Marquee stays: Del",
            "Marquee stays: Conv",
        ),
        "flatten",
    ),
    ("move", ("Nudge", "Slip"), "nudge"),
]
# ANY: it changes, and check= says what is right
CASES = {}
ANY = ...


def case(
    part,
    name,
    command,
    prep="",
    want=None,
    undo=None,
    world="song",
    tol=2e-5,
    hear=None,
    also="",
    check=None,
):
    """command: one or several with spaces between, only the last one is judged. want: what is different afterwards. also: Lua right before the command, not part of the project (focus, playing).
    hear: {track number: clicks}, "=" for the same as before. check: Lua that returns "" when it is content"""
    part = next((new for old, start, new in PIECES if old == part and name.startswith(start)), part)
    CASES.setdefault(part, []).append(
        dict(
            name=name,
            command=command,
            prep=prep,
            want=want or {},
            undo=undo,
            world=world,
            tol=tol,
            hear=hear or {},
            also=also,
            check=check,
        )
    )


def lines(t):
    return dict(l.split("\t", 1) for l in t.split("\n"))


def tracks_of(project):
    """REAPER's own text of each track, by its name"""
    o = {}
    # these have lines of their own in the state
    project = re.sub(r"(?m)^(?:marker|tempo|cycle) .*\n?", "", project)
    for part in ("\n" + project).split("\n== ")[1:]:
        q = re.search(r"^\s*NAME (.*)$", part, re.M)
        o[q.group(1).strip('"') if q else part.split("\n", 1)[0]] = (
            part.split("\n", 1)[1] if "\n" in part else ""
        )
    return o


def parts(t):
    # -1 and 0 both mean no automatic fade; an empty list of effects, which REAPER adds to a track
    # when it brings it back
    d = dict(zip(PARTS, t.split("\1")))
    d["project"] = d["project"].replace("<FXCHAIN\n>\n", "").replace("\n<FXCHAIN\n>", "")
    d["project"] = re.sub(r"(?m)^\s*LANEREC -1 -1 -1 0\n", "", d["project"])
    d["project"] = re.sub(r"(?m)^(\s*FADE(?:IN|OUT) \S+ \S+) -1 ", r"\1 0 ", d["project"])
    d["project"] = re.sub(r"\S+e-1\d\b", "0", d["project"])
    # the colour of aliases: older versions choose a new one after Undo
    d["project"] = re.sub(r"(?m)^\s*POOLCOLOR .*\n", "", d["project"])
    return d


# a number is a command of REAPER, midi: means the piano roll
go = lambda x: (
    f"r.Main_OnCommand({x},0)"
    if x.isdigit()
    else f"r.MIDIEditor_OnCommand(r.MIDIEditor_GetActive(),{x[5:]})"
    if x[:5] == "midi:" and x[5:].isdigit()
    else f'mrun"{x[5:].upper()}"'
    if x[:5] == "midi:"
    else f'run"{x.upper()}"'
)


def rounded_offsets(text):
    return re.sub(
        r"(?<=SOFFS )[\d. ]+", lambda m: str([round(float(x), 9) for x in m[0].split()]), text
    )


def run(rep, p, c, verbose):
    # a command that changes nothing must leave Undo and Redo alone also when something changed
    # right before that is no step yet, as a click on a region: REAPER would take it into a step of
    # the command. The pan of the master stands for it
    *first, last = c["command"].split()
    who = c["name"]
    t = time.time()
    S = "\2"
    a = p.lua(f'''r.OnStopButton() if r.MIDIEditor_GetActive() then r.MIDIEditor_OnCommand(r.MIDIEditor_GetActive(),2) end for _,k in ipairs{{"zoom","zoomed","nudge","solo"}} do r.SetExtState("ReaPertino",k,"",false) end r.SetExtState("ReaPertinoLive","DeleteTracks","",false)
      r.Main_openProject("noprompt:"..os.getenv("RP_OUT").."/r_{c["world"]}.rpp") r.SetCursorContext(1,nil)
      r.Undo_BeginBlock2(0) {c["prep"]} r.UpdateArrange() r.Undo_EndBlock2(0,"prep",-1) r.Undo_BeginBlock2(0) r.SetMediaTrackInfo_Value(r.GetMasterTrack(0),"D_PAN",.25) r.Undo_EndBlock2(0,"more",-1) r.Undo_DoUndo2(0)
      {" ".join(go(x) for x in first)} r.GetSet_ArrangeView2(0,true,0,0,0,30) {c["also"]} {'r.SetMediaTrackInfo_Value(r.GetMasterTrack(0),"D_PAN",.1)' if c["undo"] is None else ""}
      BEFORE,SNAP0=state(),snap() local h={{}} {" ".join(f"h[#h+1]=heard({i})" for i in c["hear"])} {go(last)} return BEFORE.."{S}"..SNAP0.."{S}"..table.concat(h,"\3")''').split(
        S
    )
    b = p.lua(
        f'''local s,x=state(),snap() local h={{}} {" ".join(f"h[#h+1]=heard({i})" for i in c["hear"])} local q=(function() {c["check"] or 'return ""'} end)() return s.."{S}"..x.."{S}"..table.concat(h,"\\3").."{S}"..tostring(q)'''
    ).split(S)
    before, after = lines(a[0]), lines(b[0])
    s0, s1 = [parts(x) for x in (a[1], b[1])]
    bad = []
    exp = dict(before)
    exp.update({k: v for k, v in c["want"].items()})
    named = "sel" in c["want"]
    for k in dict.fromkeys([*exp, *after]):
        e, g = exp.get(k), after.get(k)
        if e is ANY:
            continue
        # the stars of the regions say it
        if k == "sel" and not named:
            continue
        if named and e and g:
            e, g = e.replace("*", ""), g.replace("*", "")
        if (
            e is None
            and g is not None
            or g is None
            and e is not None
            or e is not None
            and not same(e, g, c["tol"])
        ):
            bad.append(f"{k}\n      is     {g}\n      wanted {e}")
    # nothing may change on a track that the case does not name
    ta, tb = tracks_of(s0["project"]), tracks_of(s1["project"])
    if "tracks" not in c["want"]:
        for k in ta:
            if not any(k == w or w.endswith(" " + k) for w in c["want"]) and ta[k] != tb.get(k):
                bad.append(
                    f"track {k} was touched: {diff(dict(project=ta[k]), dict(project=tb.get(k, '')))[:6]}"
                )
    for (i, w), g, o in zip(c["hear"].items(), b[2].split("\3"), a[2].split("\3")):
        if w == "=":
            w = o
        if not same(w, g, 0.004):
            bad.append(f"heard on {i}\n      is     {g}\n      wanted {w}")
    if b[3] != "":
        bad.append("check: " + b[3])
    rep.check(f"{who}: result", not bad, "\n    " + "\n    ".join(bad) if bad else "")
    if c["undo"] is None:
        # before 7.50 an undo block that changed nothing leaves an empty step when something else
        # was selected before it. Commands that only select go without a block
        empty = (
            VERSION < 7050 and "select_" not in str(last) and s1["undo"] == "(Unknown action)|nil"
        )
        rep.check(
            f"{who}: nothing changed, Undo and Redo as before",
            (s1["undo"] == s0["undo"] or empty) and not diff(s0, s1),
            (s1["undo"], diff(s0, s1)),
        )
    else:
        u = f"ReaPertino: {c['undo']}" if c["undo"][0] != "=" else c["undo"][1:]
        rep.check(f"{who}: undo step", s1["undo"].split("|")[0] == u, s1["undo"])
        p.undo()
        x = parts(p.lua("return snap()"))
        rep.check(
            f"{who}: one Undo gives back everything",
            not diff(s0, x) and x["undo"].split("|")[0] == s0["undo"].split("|")[0],
            (x["undo"], diff(s0, x)),
        )
        p.redo()
        y = parts(p.lua("return snap()"))
        # REAPER writes the last digits of a start offset in another way after it has read them
        d = diff(*({k: rounded_offsets(v) for k, v in x.items()} for x in (s1, y)))
        # settings of the piano roll that nobody changed
        if VERSION < 7050:
            d = [x for x in d if not re.search(": - (KEYSNAP|TRACKSEL) 0$", x)]
        rep.check(f"{who}: Redo", not d, d)
    if verbose:
        print(f"  {time.time() - t:.2f} s  {who}", flush=True)


# an audio region
V = lambda p, l=4, off=0, more="", rate=1: (
    f"{p}+{l:.10g}"
    + (f" off{off:.10g}" if off else "")
    + (f" rate{rate:.10g}" if rate != 1 else "")
    + (" " + more if more else "")
)
STAR = lambda *a: J(*a)
D = "delete"
case(D, "Delete: one region", "delete", "sel(I(1,2))", {"Keys": J(m(2), m(14))}, "Delete regions")
case(
    D,
    "Delete: a locked region beside it stays",
    "delete",
    'S(I(1,1),"C_LOCK",1) sel(I(1,1),I(1,2),I(3,1))',
    {"Keys": J(m("*2", more="lock"), m(14)), "Vox": J(V(8, off=2), V(14, off=4))},
    "Delete regions",
)
case(D, "Delete: only locked ones", "delete", 'S(I(1,1),"C_LOCK",1) sel(I(1,1))')
case(
    D,
    "Delete: a locked one of a group is selected, its free partner stays too",
    "delete",
    'S(I(1,1),"I_GROUPID",7) S(I(2,1),"I_GROUPID",7) S(I(1,1),"C_LOCK",1) sel(I(1,1))',
)
case(
    D,
    "Delete: its group goes too, but not the locked one of it",
    "delete",
    'for _,x in ipairs{I(1,2),I(2,2),I(3,2)} do S(x,"I_GROUPID",7) end S(I(3,2),"C_LOCK",1) sel(I(1,2))',
    {"Keys": J(m(2), m(14)), "Pad": m(2), "Vox": J(V(2), V(8, 4, 2, "lock"), V(14, off=4))},
    "Delete regions",
)
case(
    D,
    "Delete: a region with takes goes whole",
    "delete",
    'addtake(I(3,2),1,"b") sel(I(3,2))',
    {"Vox": J(V(2), V(14, off=4))},
    "Delete regions",
)
case(
    D,
    "Delete: one of three regions of 5 ms",
    "delete",
    "for i=0,2 do midi(7,20+i*.005,.005,{{0,.005,60+i}}) end sel(I(7,2))",
    {
        "Empty": '20+.005 "Empty" n[20-20.005:60] | 20.01+.005 "Empty" n[20.01-20.015:62]'.replace(
            ' "Empty"', ""
        )
    },
    "Delete regions",
    tol=6e-4,
)
case(
    D,
    "Delete: the marquee, not the selected region; what is beside it keeps its sound",
    "delete",
    "sel(I(1,3)) rz({1,9.75,10.75},{3,9.5,11.5})",
    {
        "Keys": J(m(2), m(8, 1.75), m(10.75, 1.25, 8), m(14)),
        "Vox": J(V(2), V(8, 1.5, 2), V(11.5, 0.5, 5.5), V(14, off=4)),
        "marquee": "",
    },
    "Delete marquee",
    hear={3: "2:0 3:1 4:2 5:3 8:2 9:3 14:4 15:5 16:6 17:7"},
)
case(
    D,
    "Delete: a locked region under the marquee",
    "delete",
    'S(I(1,2),"C_LOCK",1) sel() rz({1,9.75,10.75},{2,9.75,10.75})',
    {"Pad": J(m(2), m(8, 1.75), m(10.75, 1.25, 8)), "marquee": ""},
    "Delete marquee",
)
case(
    D,
    "Delete: the marquee over a region with fades, takes and a play rate",
    "delete",
    'S(I(8,1),"D_FADEINLEN",.5) S(I(8,1),"D_FADEOUTLEN",.5) sel() rz({8,5,6})',
    {"Gtr": J(V(4, 1, 1, "fi.5", 1.25), V(6, 2, 3.5, "fo.5", 1.25)), "marquee": ""},
    "Delete marquee",
)
case(
    D,
    "Delete: the selected points of the volume line, not the region",
    "delete",
    'trackenv(1,{2,1},{4,.5},{8,.7}) r.SetEnvelopePoint(env(1,"Volume"),2,nil,nil,nil,nil,true) sel(I(1,2))',
    {"Volume Keys": "0:1 2:1 8:.7"},
    "=Delete envelope points: Track 1 Keys: Volume",
    also='r.SetCursorContext(2,env(1,"Volume"))',
)
case(
    D,
    "Delete: the line has the focus but no point is selected: the region goes",
    "delete",
    "trackenv(1,{2,1},{4,.5},{8,.7}) sel(I(1,2))",
    {"Keys": J(m(2), m(14))},
    "Delete regions",
    also='r.SetCursorContext(2,env(1,"Volume"))',
)
case(D, "Delete: nothing selected", "delete")
case(
    D,
    "Delete: an empty track, after a click on its header",
    "delete",
    "tsel(7)",
    {"tracks": "Keys Pad Vox Drums Kick:1 Snare:1 Gtr*", "Empty": None},
    "Delete tracks",
    also="r.SetCursorContext(0,nil)",
)
case(D, "Delete: not a track with regions", "delete", "tsel(5)", also="r.SetCursorContext(0,nil)")
case(
    D,
    "Delete: not a stack whose tracks hold regions",
    "delete",
    "tsel(4)",
    also="r.SetCursorContext(0,nil)",
)
case(
    D,
    "Delete Track: with its regions, the next one is selected",
    "delete_tracks",
    "tsel(1)",
    {"tracks": "Pad* Vox Drums Kick:1 Snare:1 Empty Gtr", "Keys": None},
    "Delete tracks",
)
case(
    D,
    "Delete Track: the last one, the one above is selected",
    "delete_tracks",
    "tsel(8)",
    {"tracks": "Keys Pad Vox Drums Kick:1 Snare:1 Empty*", "Gtr": None},
    "Delete tracks",
)
case(
    D,
    "Delete Track: a stack goes with its tracks",
    "delete_tracks",
    "tsel(4)",
    {"tracks": "Keys Pad Vox Empty* Gtr", "Drums": None, "Kick": None, "Snare": None},
    "Delete tracks",
)
case(
    D,
    "Delete Track: the last track of a stack, the stack stays closed behind it",
    "delete_tracks",
    "tsel(6)",
    {"tracks": "Keys Pad Vox Drums Kick:1 Empty* Gtr", "Snare": None},
    "Delete tracks",
)
case(
    D,
    "Delete Track: several",
    "delete_tracks",
    "tsel(1,3,7)",
    {"tracks": "Pad* Drums Kick:1 Snare:1 Gtr", "Keys": None, "Vox": None, "Empty": None},
    "Delete tracks",
)
case(D, "Delete Track: none selected", "delete_tracks")
case(D, "Cut: the region", "cut", "sel(I(1,2))", {"Keys": J(m(2), m(14))}, "=Cut items")
case(
    D,
    "Cut: a locked region stays",
    "cut",
    'S(I(1,1),"C_LOCK",1) sel(I(1,1),I(1,2))',
    {"Keys": J(m("*2", more="lock"), m(14))},
    "=Cut items",
)
case(D, "Cut: only a locked one", "cut", 'S(I(1,1),"C_LOCK",1) sel(I(1,1))')
case(
    D,
    "Delete: the marquee around one region of a group, one Undo brings both back",
    "delete",
    'for _,x in ipairs{I(1,2),I(2,2)} do S(x,"I_GROUPID",7) end sel() rz({1,7.5,12.5})',
    {"Keys": J(m(2), m(14)), "Pad": J(m(2), m(8)), "marquee": ""},
    "Delete marquee",
)
case(
    D,
    "Cut: the marquee around one region of a group, one Undo brings both back",
    "cut",
    'for _,x in ipairs{I(1,2),I(2,2)} do S(x,"I_GROUPID",7) end sel() rz({1,7.5,12.5})',
    {"Keys": J(m(2), m(14)), "Pad": J(m(2), m(8)), "marquee": ""},
    "Cut marquee",
)
case(
    D,
    "Cut: its group goes too",
    "cut",
    'for _,x in ipairs{I(1,2),I(2,2)} do S(x,"I_GROUPID",7) end sel(I(1,2))',
    {"Keys": J(m(2), m(14)), "Pad": m(2)},
    "=Cut items",
)
case(
    D,
    "Cut and Paste of a group: all of it comes back",
    "cut 42398",
    'for _,x in ipairs{I(1,2),I(2,2)} do S(x,"I_GROUPID",7) end sel(I(1,2)) tsel(1) cursor(20)',
    {"Keys": J(m(2), m(14), m("*20", more="grpA")), "Pad": J(m(2), m("*20", more="grpA"))},
    "=Paste items",
)
case(
    D,
    "Cut and Paste give the same region at the playhead, with all its properties",
    "cut 42398",
    'S(I(8,1),"D_FADEINLEN",.5) S(I(8,1),"D_FADEOUTLEN",.7) K(I(8,1),"D_PITCH",2) sel(I(8,1)) tsel(8) cursor(20.5)',
    {"Gtr": V("*20.5", 4, 1, "pitch2 fi.5 fo.7", 1.25)},
    "=Paste items",
)
case(
    D,
    "Cut: the marquee",
    "cut",
    "sel(I(1,3)) rz({1,9.75,10.75})",
    {"Keys": J(m(2), m(8, 1.75), m(10.75, 1.25, 8), m(14)), "marquee": ""},
    "Cut marquee",
)
case(
    D,
    "Cut: nothing selected, a track with regions",
    "cut",
    "tsel(1)",
    also="r.SetCursorContext(0,nil)",
)
case(D, "Copy changes nothing", "copy", "sel(I(1,2),I(3,1))")
case(
    D,
    "Copy and Paste: two tracks keep their distance",
    "copy 42398",
    "sel(I(1,1),I(2,2)) tsel(1) cursor(20)",
    {"Keys": J(m(2), m(8), m(14), m("*20")), "Pad": J(m(2), m(8), m("*26"))},
    "=Paste items",
)
case(
    D,
    "Copy and Paste of a marquee: only what lies under it",
    "copy 42398",
    "rz({1,9.75,11.25}) tsel(7) cursor(20)",
    {"Empty": '*20+1.5 "Keys" n[20.25-20.75:64 21.25-21.5:65]', "marquee": "7:20+21.5"},
    "=Paste razor edit area",
)
case(
    D,
    "Split: a MIDI region between two notes",
    "split",
    "sel(I(1,2)) cursor(9.75)",
    {"Keys": J(m(2), m(8, 1.75), m("*9.75", 2.25, 8), m(14))},
    "Split regions",
)
case(
    D,
    "Split: through a note, it sounds as before",
    "split",
    "sel(I(1,2)) cursor(9.25)",
    {"Keys": J(m(2), m(8, 1.25), m("*9.25", 2.75, 8), m(14))},
    "Split regions",
)
case(
    D,
    "Split: a fast audio region with fades",
    "split",
    'S(I(8,1),"D_FADEINLEN",.3) S(I(8,1),"D_FADEOUTLEN",.5) sel(I(8,1)) cursor(6)',
    {"Gtr": J(V(4, 2, 1, "fi.3", 1.25), V("*6", 2, 3.5, "fo.5", 1.25))},
    "Split regions",
    hear={8: "="},
)
case(D, "Split: the playhead at the start of the region", "split", "sel(I(1,2)) cursor(8)")
case(D, "Split: the playhead at its end", "split", "sel(I(1,2)) cursor(12)")
case(D, "Split: the playhead outside", "split", "sel(I(1,2)) cursor(13)")
case(
    D,
    "Split: only the selected one of two regions under the playhead",
    "split",
    "sel(I(2,2)) cursor(9.75)",
    {"Pad": J(m(2), m(8, 1.75), m("*9.75", 2.25, 8))},
    "Split regions",
)
# REAPER selects the new parts only
case(
    D,
    "Split: a locked region stays whole",
    "split",
    'S(I(1,2),"C_LOCK",1) sel(I(1,2),I(2,2)) cursor(9.75)',
    {"Keys": J(m(2), m(8, more="lock"), m(14)), "Pad": J(m(2), m(8, 1.75), m("*9.75", 2.25, 8))},
    "Split regions",
)
# REAPER takes no notice of a selected region on a hidden track, and without a selection it would work on
# the regions of all tracks
HIDE = 'r.SetMediaTrackInfo_Value(T(%d),"B_SHOWINTCP",0) r.TrackList_AdjustWindows(false) '
case(
    D,
    "Split: only a region on a hidden track is selected",
    "split",
    HIDE % 2 + "sel(I(2,2)) cursor(9.75)",
)
for name, command in (("Crop", "crop"), ("Split at Locators", "split_locators")):
    case(
        D,
        f"{name}: only a region on a hidden track is selected",
        command,
        HIDE % 2 + "sel(I(2,2)) r.GetSet_LoopTimeRange2(0,true,true,9,11,false)",
    )
case(D, "Split: only a locked one", "split", 'S(I(1,2),"C_LOCK",1) sel(I(1,2)) cursor(9.75)')
case(
    D,
    "Split: both regions of a group",
    "split",
    'for _,x in ipairs{I(1,2),I(2,2)} do S(x,"I_GROUPID",7) end sel(I(1,2),I(2,2)) cursor(9.75)',
    {
        "Keys": J(m(2), m(8, 1.75, more="grpA"), m("*9.75", 2.25, 8, "grpB"), m(14)),
        "Pad": J(m(2), m(8, 1.75, more="grpA"), m("*9.75", 2.25, 8, "grpB")),
    },
    "Split regions",
)
case(
    D,
    "Split: behind a change of tempo",
    "split",
    "sel(I(1,2),I(3,2)) cursor(10.8)",
    {
        "Keys": J(m(2), m(8, 2.8), m("*10.8", 1.2, 8), m(14)),
        "Vox": J(V(2), V(8, 2.8, 2), V("*10.8", 1.2, 4.8), V(14, off=4)),
    },
    "Split regions",
    world="tempo",
    hear={3: "2:0 3:1 4:2 5:3 8:2 9:3 10:4 11:5 14:4 15:5 16:6 17:7"},
)
case(
    D,
    "Split: takes and their volume line",
    "split",
    'addtake(I(3,2),1,"b") takeenv(I(3,2),{0,1},{4,.2}) sel(I(3,2)) cursor(10)',
    {
        "Vox": J(
            V(2),
            '8+2 1/2(off2 env(0:1 2:.474965); off1 "b")',
            '*10+2 1/2(off4 env(0:.474965 2:.2); off3 "b")',
            V(14, off=4),
        )
    },
    "Split regions",
)
case(
    D,
    "Split: the playhead while Snap is off, between two samples of the grid",
    "split",
    "r.Main_OnCommand(40754,0) sel(I(3,1)) cursor(3.123456)",
    {"Vox": J(V(2, 1.123456), V("*3.123456", 2.876544, 1.123456), V(8, off=2), V(14, off=4))},
    "Split regions",
)
O = "overwrite"
PR = "tsel(1) cursor(9)"
# has to be the first: the clipboard of a new REAPER is empty
case(O, "Paste Replace: nothing was copied", "paste_replace", "sel() tsel(1) cursor(9)")
case(
    O,
    "Paste Replace: two tracks, and nothing beside the pasted regions",
    "copy paste_replace",
    "sel(I(1,1),I(2,1)) " + PR,
    {"Keys": J(m(2), m(8, 1), m("*9"), m(14)), "Pad": J(m(2), m(8, 1), m("*9"))},
    "Paste replace",
)
case(
    O,
    "Paste Replace: into the middle of audio, the rest behind it keeps its sound",
    "copy paste_replace",
    'S(I(3,1),"D_LENGTH",1.5) sel(I(3,1)) tsel(3) cursor(9.25)',
    {"Vox": J(V(2, 1.5), V(8, 1.25, 2), V("*9.25", 1.5), V(10.75, 1.25, 4.75), V(14, off=4))},
    "Paste replace",
    hear={3: "2:0 3:1 8:2 9:3 9.25:0 10.25:1 11:5 14:4 15:5 16:6 17:7"},
)
case(
    O,
    "Paste Replace: into a fast region with fades and takes",
    "copy paste_replace",
    'local b=addtake(I(8,1),3,"b") r.SetMediaItemTakeInfo_Value(b,"D_PLAYRATE",1.25) S(I(8,1),"D_FADEINLEN",.5) S(I(8,1),"D_FADEOUTLEN",.5) S(I(3,1),"D_LENGTH",1) sel(I(3,1)) tsel(8) cursor(5)',
    {
        "Gtr": J(
            '4+1 1/2(off1 rate1.25; off3 rate1.25 "b") fi.5',
            '*5+1 "Vox"',
            '6+2 1/2(off3.5 rate1.25; off5.5 rate1.25 "b") fo.5',
        ),
        "Vox": J(V(2, 1), V(8, off=2), V(14, off=4)),
    },
    "Paste replace",
)
case(
    O,
    "Paste Replace: a region that lies wholly under it goes, a locked one stays",
    "copy paste_replace",
    'S(I(1,2),"D_LENGTH",1) S(I(2,2),"D_LENGTH",1) S(I(2,2),"C_LOCK",1) sel(I(1,1),I(2,1)) tsel(1) cursor(7)',
    {"Keys": J(m(2), m("*7"), m(14)), "Pad": J(m(2), m("*7"), m(8, 1, more="lock"))},
    "Paste replace",
)
case(
    O,
    "Paste Replace: borders that touch are left alone",
    "copy paste_replace",
    "sel(I(1,1)) tsel(1) cursor(12)",
    {"Keys": J(m(2), m(8), m("*12"), m(16, 2, 14))},
    "Paste replace",
)
case(
    O,
    "Paste Replace: into a looped region, its repeats stay in time",
    "copy paste_replace",
    'S(I(1,2),"B_LOOPSRC",1) S(I(1,3),"D_POSITION",40) S(I(1,2),"D_LENGTH",12) S(I(1,1),"D_LENGTH",1) sel(I(1,1)) tsel(1) cursor(9)',
    {
        "Keys": J(
            m(2, 1),
            m(8, 1, more="loop"),
            m("*9", 1),
            "10+10 loop n[10-10.5:64 11-11.5:65 "
            + " ".join(f"{12 + i}-{12.5 + i}:{SCALE[i % 4]}" for i in range(8))
            + "]",
            m(40),
        )
    },
    "Paste replace",
)
case(
    O,
    "Paste Replace in the piano roll: the notes under the pasted ones go, the playhead stays",
    "piano_roll_open midi:40010 midi:paste_replace",
    "sel(I(1,2)) for i=0,3 do r.MIDI_SetNote(r.GetActiveTake(I(1,2)),i,i<2) end cursor(10)",
    {"Keys": J(m(2), "*8+4 n[8-8.5:60 9-9.5:62 10-10.5:60 11-11.5:62]", m(14))},
    "Paste replace",
)
case(
    O,
    "Paste Replace in the piano roll: the playhead is outside of the region",
    "piano_roll_open midi:40010 midi:paste_replace",
    "sel(I(1,2)) r.MIDI_SetNote(r.GetActiveTake(I(1,2)),0,true) cursor(13)",
)
# the second region begins later now, two notes are hidden in front of it
LEFT = 'S(I(1,2),"D_LENGTH",4) sel(I(1,2)) cursor(9.75) r.Main_OnCommand(41305,0) '
case(
    D,
    "Split: a MIDI region shortened from the left",
    "split",
    LEFT + "cursor(10.75)",
    {"Keys": J(m(2), m(9.75, 1, 8), m("*10.75", 1.25, 8), m(14))},
    "Split regions",
)
case(
    D,
    "Delete and nothing else: a region shortened from the left and its fast neighbour",
    "delete",
    LEFT + "sel(I(8,1))",
    {"Gtr": ""},
    "Delete regions",
)
OV = 'S(I(1,2),"D_POSITION",5) '
case(
    O,
    "Remove Overlaps: the earlier one ends where the later begins",
    "remove_overlaps",
    OV + "sel(I(1,1),I(1,2))",
    {"Keys": J(m("*2", 3), m("*5"), m(14))},
    "Remove overlaps",
)
case(
    O,
    "Remove Overlaps: only the earlier selected, fast audio: the later starts later and keeps its sound",
    "remove_overlaps",
    'local it=audio(8,7,4,2,1.25) S(it,"D_FADEOUTLEN",.5) sel(I(8,1))',
    {"Gtr": J(V("*4", 4, 1, rate=1.25), V(8, 3, 3.25, "fo.5", 1.25))},
    "Remove overlaps",
)
case(
    O,
    "Remove Overlaps: three in a row, all selected",
    "remove_overlaps",
    'S(I(1,1),"D_LENGTH",8) S(I(1,2),"D_POSITION",4) S(I(1,3),"D_POSITION",7) S(I(1,1),"B_LOOPSRC",0) sel(I(1,1),I(1,2),I(1,3))',
    {"Keys": J(m("*2", 2), m("*4", 3), m("*7"))},
    "Remove overlaps",
)
case(
    O,
    "Remove Overlaps: only on tracks with a selected region, an overlap of others stays",
    "remove_overlaps",
    OV + 'S(I(2,2),"D_POSITION",5) S(I(3,2),"D_POSITION",5) sel(I(1,1),I(1,2))',
    {"Keys": J(m("*2", 3), m("*5"), m(14))},
    "Remove overlaps",
)
case(
    O,
    "Remove Overlaps: an automatic crossfade goes with it",
    "remove_overlaps",
    'S(I(3,2),"D_POSITION",5) S(I(3,1),"D_FADEOUTLEN_AUTO",1) S(I(3,2),"D_FADEINLEN_AUTO",1) sel(I(3,1),I(3,2))',
    {"Vox": J(V("*2", 3), V("*5", off=2), V(14, off=4))},
    "Remove overlaps",
)
case(
    O,
    "Remove Overlaps: regions that only touch",
    "remove_overlaps",
    'S(I(1,2),"D_POSITION",6) sel(I(1,1),I(1,2))',
)
case(
    O,
    "Remove Overlaps: with a locked later one the earlier gets shorter",
    "remove_overlaps",
    OV + 'S(I(1,2),"C_LOCK",1) sel(I(1,1))',
    {"Keys": J(m("*2", 3), m(5, more="lock"), m(14))},
    "Remove overlaps",
)
case(
    O,
    "Remove Overlaps: both end together, only the earlier selected: nothing would be left of the later, so the earlier gets shorter",
    "remove_overlaps",
    'S(I(1,1),"D_LENGTH",8) S(I(1,2),"D_LENGTH",2) sel(I(1,1))',
    {"Keys": J(m("*2", 6), m(8, 2), m(14))},
    "Remove overlaps",
)
case(
    O,
    "Remove Overlaps: over a change of tempo",
    "remove_overlaps",
    'S(I(3,2),"D_LENGTH",7) sel(I(3,2))',
    {"Vox": J(V(2), V("*8", 7, 2), V(15, 3, 5))},
    "Remove overlaps",
    world="tempo",
)
case(
    O,
    "Remove Overlaps: 300 regions, each one second over the next",
    "remove_overlaps",
    "for i=0,299 do midi(7,20+i,2,{{0,.5,60}}) end r.SelectAllMediaItems(0,false) for i=1,300 do r.SetMediaItemSelected(I(7,i),true) end",
    {
        "Empty": J(
            *[f"*{20 + i}+{1 if i < 299 else 2} n[{20 + i}-{20.5 + i}:60]" for i in range(300)]
        )
    },
    "Remove overlaps",
)
TK = 'addtake(I(3,2),1,"b") addtake(I(3,2),5,"c") r.SetActiveTake(r.GetTake(I(3,2),1)) '
case(
    O,
    "Flatten and Merge: what is heard is the active take, its name stays, nothing beside it changes",
    "flatten_merge",
    TK + "sel(I(3,2))",
    {"Vox": J(V(2), '*8+4 "b"', V(14, off=4))},
    "Flatten and merge takes",
    hear={3: "2:0 3:1 4:2 5:3 8:1 9:2 10:3 11:4 14:4 15:5 16:6 17:7"},
)
case(
    O,
    "Flatten and Merge: a fast take",
    "flatten_merge",
    'addtake(I(8,1),5,"b") sel(I(8,1))',
    {"Gtr": "*4+4"},
    "Flatten and merge takes",
    hear={8: "4:1 4.8:2 5.6:3 6.4:4 7.2:5"},
)
case(
    O,
    "Flatten and Merge: fades are still heard as fades",
    "flatten_merge",
    TK + 'S(I(3,2),"D_FADEINLEN",2) S(I(3,2),"D_FADEOUTLEN",1.5) sel(I(3,2))',
    {"Vox": J(V(2), '*8+4 "b" fi2 fo1.5', V(14, off=4))},
    "Flatten and merge takes",
    hear={3: "="},
)
case(
    O,
    "Flatten and Merge: a locked one stays as it is",
    "flatten_merge",
    TK + 'S(I(3,2),"C_LOCK",1) sel(I(3,2))',
)
case(O, "Flatten and Merge: nothing selected", "flatten_merge")
HIDE = 'r.SetMediaTrackInfo_Value(T(%d),"B_SHOWINTCP",0) r.TrackList_AdjustWindows(false) '
case(
    O,
    "Flatten and Merge: a region with one take on a hidden track, which REAPER leaves alone",
    "flatten_merge",
    HIDE % 3 + "sel(I(3,2))",
)
case(
    O,
    "Flatten and Merge: takes on a hidden track",
    "flatten_merge",
    HIDE % 3 + TK + "sel(I(3,2))",
)
case(
    O,
    "Flatten and Merge: a region with one take on a hidden track, which REAPER leaves alone",
    "flatten_merge",
    HIDE % 3 + "sel(I(3,2))",
)
case(
    O,
    "Flatten and Merge: takes on a hidden track",
    "flatten_merge",
    HIDE % 3 + TK + "sel(I(3,2))",
)
case(
    O,
    "Delete Take: the active one goes, the others keep name and place",
    "take_delete",
    TK + "sel(I(3,2))",
    {"Vox": J(V(2), '*8+4 1/2(off2; off5 "c")', V(14, off=4))},
    "Delete take",
)
case(
    O,
    "Delete Take: the last but one, one is left",
    "take_delete",
    'addtake(I(3,2),1,"b") sel(I(3,2))',
    {"Vox": J(V(2), '*8+4 off1 "b"', V(14, off=4))},
    "Delete take",
)
case(
    O,
    "Delete Take: a region with one take stays, also beside one with two; the selection stays",
    "take_delete",
    'addtake(I(3,2),1,"b") sel(I(1,2),I(3,1),I(3,2))',
    {"Vox": J(V("*2"), '*8+4 off1 "b"', V(14, off=4))},
    "Delete take",
)
case(
    O,
    "Delete Take: only regions with one take, or locked ones",
    "take_delete",
    'addtake(I(3,2),1,"b") S(I(3,2),"C_LOCK",1) sel(I(1,2),I(3,1),I(3,2))',
)
case(
    O,
    "Convert Loops: audio, with the rest of the last pass",
    "loop_region loops_to_regions",
    'S(I(3,2),"D_POSITION",12) S(I(3,2),"D_LENGTH",2) sel(I(3,1))',
    {"Vox": J(V("*2"), V("*6"), V("*10", 2), V(12, 2, 2), V(14, off=4))},
    "Convert loops to regions",
    hear={3: "2:0 3:1 4:2 5:3 6:0 7:1 8:2 9:3 10:0 11:1 12:2 13:3 14:4 15:5 16:6 17:7"},
)
case(
    O,
    "Convert Loops: fast audio with an offset",
    "loop_region loops_to_regions",
    'S(I(8,1),"D_LENGTH",2) sel(I(8,1))',
    {"Gtr": J(*[V(f"*{4 + 2 * i}", 2, 1, rate=1.25) for i in range(7)])},
    "Convert loops to regions",
    hear={8: " ".join(f"{4 + 2 * i:g}:1 {4.8 + 2 * i:g}:2 {5.6 + 2 * i:g}:3" for i in range(7))},
)
case(
    O,
    "Convert Loops: MIDI that shows only a part of its notes",
    "loop_region loops_to_regions",
    'S(I(1,1),"D_LENGTH",2) sel(I(1,1))',
    {"Keys": J(m("*2", 2), m("*4", 2), m("*6", 2), m(8), m(14))},
    "Convert loops to regions",
)
case(
    O,
    "Convert Loops: over a change of tempo the passes stay where they are heard",
    "loop_region loops_to_regions",
    'S(I(1,2),"D_LENGTH",2) sel(I(1,2))',
    {
        "Keys": J(
            m(2),
            m("*8", 2),
            "*10+2.666667 n[10-10.666667:60 11.333333-12:62]",
            "*12.666667+1.333333 n[12.666667-13.333333:60]",
            m(14),
        )
    },
    "Convert loops to regions",
    world="tempo",
    tol=6e-4,
)
case(O, "Convert Loops: a region that is not looped", "loops_to_regions", "sel(I(1,2))")
T_ = "trim"
case(
    T_,
    "Fill within Locators: each region reaches to the next one, the last keeps its end",
    "fill_locators",
    "setloc(2,20) sel(I(1,1),I(1,2),I(1,3),I(3,1),I(3,2))",
    {
        "Keys": J(m("*2", 6), m("*8", 6), m("*14")),
        "Vox": J(V("*2", 6), V("*8", 6, 2), V(14, off=4)),
    },
    "Fill within locators",
)
case(
    T_,
    "Fill within Locators: a region before them and one that ends at them stay",
    "fill_locators",
    "setloc(8,14) sel(I(1,1),I(1,2),I(1,3))",
)
case(
    T_,
    "Fill within Locators: a locked region stays, but the one before it reaches up to it",
    "fill_locators",
    'setloc(2,20) S(I(1,2),"C_LOCK",1) sel(I(1,1),I(1,2))',
    {"Keys": J(m("*2", 6), m("*8", more="lock"), m(14))},
    "Fill within locators",
)
case(
    T_,
    "Fill within Locators: fast audio with a fade at its end, over a change of tempo",
    "fill_locators",
    'audio(8,12,2,3) S(I(8,1),"D_FADEOUTLEN",.5) setloc(4,16) sel(I(8,1))',
    {"Gtr": J(V("*4", 8, 1, "fo.5", 1.25), V(12, 2, 3))},
    "Fill within locators",
    world="tempo",
)
case(T_, "Fill within Locators: no locators", "fill_locators", "sel(I(1,1))")
case(
    T_,
    "Fill within Locators: regions of 5 ms",
    "fill_locators",
    "midi(7,20,.005,{{0,.005,60}}) midi(7,20.02,.005,{{0,.005,60}}) setloc(20,21) sel(I(7,1),I(7,2))",
    {"Empty": J("*20+.02 n[20-20.005:60]", "*20.02+.005 n[20.02-20.025:60]")},
    "Fill within locators",
    tol=6e-4,
)
case(
    T_,
    "Trim to Next: longer",
    "trim_to_next",
    "sel(I(1,1),I(3,2))",
    {"Keys": J(m("*2", 6), m(8), m(14)), "Vox": J(V(2), V("*8", 6, 2), V(14, off=4))},
    "Trim region end to next region",
)
case(
    T_,
    "Trim to Next: shorter where they overlap, notes behind it are only hidden",
    "trim_to_next",
    'S(I(1,2),"D_POSITION",4.75) sel(I(1,1))',
    {"Keys": J(m("*2", 2.75), m(4.75), m(14))},
    "Trim region end to next region",
)
case(T_, "Trim to Next: the last region of the track", "trim_to_next", "sel(I(1,3))")
case(
    T_,
    "Trim to Next: a region that touches the next one already",
    "trim_to_next",
    'S(I(1,2),"D_POSITION",6) sel(I(1,1))',
)
case(
    T_,
    "Trim to Next: the next one is locked, that does not matter",
    "trim_to_next",
    'S(I(1,2),"C_LOCK",1) sel(I(1,1))',
    {"Keys": J(m("*2", 6), m(8, more="lock"), m(14))},
    "Trim region end to next region",
)
case(
    T_,
    "Optimal Length: the bar line behind the last note, also shorter",
    "optimal_length",
    'S(I(1,1),"D_LENGTH",9) S(I(1,1),"D_POSITION",2) S(I(1,2),"D_POSITION",12) S(I(1,3),"D_POSITION",20.5) S(I(1,3),"D_LENGTH",1) sel(I(1,1),I(1,3))',
    {"Keys": J(m("*2"), m(12), m("*20.5", 3.5))},
    "Optimal region length by bar",
)
case(
    T_,
    "Optimal Length: bars of 3/4",
    "optimal_length",
    'S(I(1,1),"D_LENGTH",3.2) S(I(1,2),"D_LENGTH",9) S(I(3,1),"D_LENGTH",3) sel(I(1,1),I(3,1))',
    {"Keys": J(m("*2"), m(8, 9), m(14)), "Vox": J(V("*2", 4), V(8, off=2), V(14, off=4))},
    "Optimal region length by bar",
    world="waltz",
)
case(
    T_,
    "Optimal Length: bars behind a change of tempo",
    "optimal_length",
    "sel(I(1,2),I(3,2))",
    {"Keys": J(m(2), m("*8", 4.666667), m(14)), "Vox": J(V(2), V("*8", 4.666667, 2), V(14, off=4))},
    "Optimal region length by bar",
    world="tempo",
)
case(
    T_,
    "Optimal Length: fast audio up to the end of its file",
    "optimal_length",
    'S(I(8,1),"D_LENGTH",6.5) sel(I(8,1))',
    {"Gtr": V("*4", 7.2, 1, rate=1.25)},
    "Optimal region length by bar",
)
case(
    T_,
    "Region Start to Playhead: it stands exactly at the end of the region",
    "start_to_playhead",
    "sel(I(1,1)) cursor(6)",
)
case(
    T_,
    "Region End to Playhead: it stands exactly at the start of the region",
    "end_to_playhead",
    "sel(I(1,2)) cursor(8)",
)
case(
    T_,
    "Optimal Length: it fits already",
    "optimal_length",
    'S(I(1,1),"D_LENGTH",4) sel(I(1,1),I(3,1))',
)
case(
    T_,
    "Optimal Length: a looped and a locked region stay",
    "loop_region optimal_length",
    'S(I(3,2),"C_LOCK",1) S(I(3,2),"D_LENGTH",3.3) sel(I(3,1),I(3,2))',
)
case(
    T_,
    "Optimal Length: a MIDI region without notes ends at its bar",
    "optimal_length",
    "midi(7,20,3.1,{}) sel(I(7,1))",
    {"Empty": "*20+4 n[]"},
    "Optimal region length by bar",
)
case(
    T_,
    "Optimal Length: a region shortened from the left",
    "cursor(9.75) start_to_playhead optimal_length" if 0 else "start_to_playhead optimal_length",
    'sel(I(1,2)) S(I(1,2),"D_LENGTH",2.1) cursor(9.75)',
    {"Keys": J(m(2), m("*9.75", 2.25, 8), m(14))},
    "Optimal region length by bar",
)
case(
    T_,
    "Optimal Length: all notes lie in front of a start that was cut: one bar is left",
    "start_to_playhead optimal_length",
    "sel(midi(7,20,5.5,{{0,.5,60}})) cursor(22)",
    {"Empty": "*22+2 n[]"},
    "Optimal region length by bar",
)
TR = "Trim region {} to transient"
X = dict(tol=0.004)
case(
    T_,
    "Trim End to Next Transient",
    "trim_end_next",
    'S(I(3,1),"D_LENGTH",3.5) sel(I(3,1))',
    {"Vox": J(V("*2", 4), V(8, off=2), V(14, off=4))},
    TR.format("end"),
    **X,
)
case(
    T_,
    "Trim End to Previous Transient",
    "trim_end_prev",
    'S(I(3,1),"D_LENGTH",3.5) S(I(3,1),"D_FADEOUTLEN",.4) sel(I(3,1))',
    {"Vox": J(V("*2", 3, more="fo.4"), V(8, off=2), V(14, off=4))},
    TR.format("end"),
    **X,
)
case(
    T_,
    "Trim End to Next Transient: fast audio grows",
    "trim_end_next",
    'S(I(8,1),"D_LENGTH",3) sel(I(8,1))',
    {"Gtr": V("*4", 3.2, 1, rate=1.25)},
    TR.format("end"),
    **X,
)
case(
    T_,
    "Trim End to Next Transient: over 4 seconds without one",
    "trim_end_next",
    'S(I(3,3),"D_STARTOFFS",0) K(I(3,3),"D_STARTOFFS",6) S(I(3,3),"D_LENGTH",3.5) sel(I(3,3))',
)
case(
    T_,
    "Trim Start to Next Transient: the sound stays in its place",
    "trim_start_next",
    'S(I(3,2),"D_FADEINLEN",.3) S(I(3,2),"D_SNAPOFFSET",2) sel(I(3,2))',
    {"Vox": J(V(2), V("*9", 3, 3, "fi.3 snap1"), V(14, off=4))},
    TR.format("start"),
    **X,
)
case(
    T_,
    "Trim Start to Previous Transient: grows to the left",
    "trim_start_prev",
    'S(I(3,2),"D_POSITION",8.5) K(I(3,2),"D_STARTOFFS",2.5) S(I(3,2),"D_LENGTH",3) sel(I(3,2))',
    {"Vox": J(V(2), V("*8", 3.5, 2), V(14, off=4))},
    TR.format("start"),
    **X,
)
case(
    T_,
    "Trim Start to Previous Transient: in the first second of the project",
    "trim_start_prev",
    "sel(audio(7,.7,3,1.5))",
    {"Empty": V("*.2", 3.5, 1)},
    TR.format("start"),
    **X,
)
case(
    T_,
    "Trim Start to Next Transient: fast audio",
    "trim_start_next",
    "sel(I(8,1))",
    {"Gtr": V("*4.8", 3.2, 2, rate=1.25)},
    TR.format("start"),
    **X,
)
case(
    T_,
    "Trim Start to Previous Transient: fast audio grows, its sound stays",
    "trim_start_prev",
    'S(I(8,1),"D_POSITION",4.4) S(I(8,1),"D_LENGTH",3) K(I(8,1),"D_STARTOFFS",1.5) sel(I(8,1))',
    {"Gtr": V("*4", 3.4, 1, rate=1.25)},
    TR.format("start"),
    **X,
)
case(
    T_, "Trim Start to Previous Transient: the file begins there", "trim_start_prev", "sel(I(3,1))"
)
case(
    T_,
    "Trim to Transient: MIDI, locked and looped regions stay",
    "loop_region trim_end_prev",
    'S(I(3,2),"C_LOCK",1) sel(I(3,1),I(3,2),I(1,1))',
)
case(
    T_,
    "Trim to Transient: several regions, each by itself",
    "trim_end_prev",
    'S(I(3,1),"D_LENGTH",3.5) S(I(3,2),"D_LENGTH",2.5) sel(I(3,1),I(3,2))',
    {"Vox": J(V("*2", 3), V("*8", 2, 2), V(14, off=4))},
    TR.format("end"),
    **X,
)
case(
    T_,
    "Trim to Transient: Snap on does not pull the border to the grid",
    "trim_end_next",
    'r.Main_OnCommand(40754,0) if r.GetToggleCommandState(1157)==0 then r.Main_OnCommand(1157,0) end S(I(8,1),"D_LENGTH",.5) sel(I(8,1))',
    {"Gtr": V("*4", 0.8, 1, rate=1.25)},
    TR.format("end"),
    **X,
)
M = "move"
# a dip under the second region: it has to go with it
AUTO = "trackenv(1,{0,1},{9,.5},{10,.5},{30,1}) "
DIP = lambda *at, tr=1: (
    f'local e=env({tr},"Volume") local m=r.GetEnvelopeScalingMode(e) local function v(t) return r.ScaleFromEnvelopeMode(m,(select(2,r.Envelope_Evaluate(e,t,0,0)))) end for _,a in ipairs{{{",".join(map(str, at))}}} do if math.abs(v(a+1.02)-.5)+math.abs(v(a+1.98)-.5)>.004 or v(a+.1)<.52 or v(a+3)<.51 then return "the dip is not at "..(a+1)..": "..v(a+.1).." "..v(a+1.02).." "..v(a+1.98).." "..v(a+3) end end return ""'
)
ND = lambda v: f'r.SetExtState("ReaPertino","nudge","{v}",false) '
case(
    M,
    "Nudge by a beat: several regions of two tracks, what is beside them stays",
    "nudge_beat nudge_right",
    "sel(I(1,2),I(3,1))",
    {"Keys": J(m(2), m("*8.5"), m(14)), "Vox": J(V("*2.5"), V(8, off=2), V(14, off=4))},
    "Nudge",
)
for v, d in (("bar", 2), ("tick", 2 / 3840), ("frame", 1 / 30), ("1ms", 0.001), ("10ms", 0.01)):
    case(
        M,
        f"Nudge Right: {v}",
        f"nudge_{v} nudge_right",
        "sel(I(3,2))",
        {"Vox": J(V(2), V(f"*{8 + d:.9f}", off=2), V(14, off=4))},
        "Nudge",
    )
case(
    M,
    "Nudge Right: one sample",
    "nudge_sample nudge_right",
    "sel(I(3,2))",
    {"Vox": J(V(2), V(f"*{8 + 1 / 44100:.9f}", off=2), V(14, off=4))},
    "Nudge",
)
case(
    M,
    "Nudge Left: a division, the grid is a triplet of eighths",
    "nudge_division nudge_left",
    "r.GetSetProjectGrid(0,true,1/12,0,0) sel(I(1,2))",
    {"Keys": J(m(2), m("*7.833333333"), m(14))},
    "Nudge",
    tol=3e-4,
)
case(
    M,
    "Nudge Left: a division, also with Snap off and beside the grid",
    "nudge_division nudge_left",
    'r.Main_OnCommand(40754,0) r.GetSetProjectGrid(0,true,1/16,0,0) S(I(3,2),"D_POSITION",8.05) sel(I(3,2))',
    {"Vox": J(V(2), V("*7.925", off=2), V(14, off=4))},
    "Nudge",
)
case(
    M,
    "Nudge by a bar of 3/4",
    "nudge_bar nudge_right",
    "sel(I(1,2))",
    {"Keys": J(m(2), m("*9.5"), m(14))},
    "Nudge",
    world="waltz",
)
case(
    M,
    "Nudge over a change of tempo: MIDI keeps its beats, no note is lost",
    "nudge_bar nudge_right nudge_right nudge_right",
    "r.DeleteTrackMediaItem(T(1),I(1,2)) sel(I(1,1))",
    {"Keys": J("*8+4.666667 n[8-8.5:60 9-9.5:62 10-10.666667:64 11.333333-12:65]", m(14))},
    "Nudge",
    world="tempo",
    tol=6e-4,
)
case(
    M,
    "Nudge over a change of tempo: audio follows the beats too, as the word BEATS in the control bar says",
    "nudge_bar nudge_right",
    'r.DeleteTrackMediaItem(T(3),I(3,3)) S(I(3,2),"D_POSITION",9) sel(I(3,2))',
    {"Vox": J(V(2), V("*11.333333", 4 + 1 / 3, 2, rate=4 / (4 + 1 / 3)))},
    "Nudge",
    world="tempo",
)
case(
    M,
    "Nudge Left at the start of the song",
    "nudge_beat nudge_left",
    'S(I(1,1),"D_POSITION",.3) sel(I(1,1))',
)
case(
    M,
    "Nudge Left at the start of the song: not one of several regions moves, their distance stays",
    "nudge_bar nudge_left",
    'S(I(1,1),"D_POSITION",1) sel(I(1,1),I(1,2))',
)
case(
    M,
    "Nudge: a locked region stays, the free one beside it moves",
    "nudge_beat nudge_right",
    'S(I(1,1),"C_LOCK",1) sel(I(1,1),I(1,2))',
    {"Keys": J(m("*2", more="lock"), m("*8.5"), m(14))},
    "Nudge",
)
case(M, "Nudge: only a locked one", "nudge_beat nudge_right", 'S(I(1,1),"C_LOCK",1) sel(I(1,1))')
case(
    M,
    "Nudge: its group moves too",
    "nudge_beat nudge_right",
    'for _,x in ipairs{I(1,2),I(2,2)} do S(x,"I_GROUPID",7) end sel(I(1,2))',
    {"Keys": J(m(2), m("*8.5", more="grpA"), m(14)), "Pad": J(m(2), m(8.5, more="grpA"))},
    "Nudge",
)
case(M, "Nudge: nothing selected", "nudge_right")
case(
    M,
    "Nudge: the volume line goes with the region",
    "nudge_beat nudge_right",
    AUTO + "sel(I(1,2))",
    {"Keys": J(m(2), m("*8.5"), m(14)), "Volume Keys": ANY},
    "Nudge",
    check=DIP(8.5),
)
case(
    M,
    "Nudge Longer: two regions, their neighbours stay",
    "nudge_beat nudge_longer",
    "sel(I(1,2),I(8,1))",
    {"Keys": J(m(2), m("*8", 4.5), m(14)), "Gtr": V("*4", 4.5, 1, rate=1.25)},
    "Nudge length",
)
case(
    M,
    "Nudge Shorter: the fade at the end stays as long as it is",
    "nudge_bar nudge_shorter",
    'S(I(3,2),"D_FADEOUTLEN",.5) sel(I(3,2))',
    {"Vox": J(V(2), V("*8", 2, 2, "fo.5"), V(14, off=4))},
    "Nudge length",
)
case(
    M,
    "Nudge Shorter: a region shorter than the nudge value does not vanish",
    "nudge_beat nudge_shorter",
    'S(I(1,2),"D_LENGTH",.3) sel(I(1,2))',
)
case(
    M,
    "Nudge Shorter: a locked region stays",
    "nudge_beat nudge_shorter",
    'S(I(1,2),"C_LOCK",1) sel(I(1,2))',
)
case(
    M,
    "Slip Left: the sound of fast audio goes earlier by the nudge value, the region stays",
    "nudge_beat slip_left",
    "sel(I(8,1))",
    {"Gtr": V("*4", 4, 1.625, rate=1.25)},
    "Slip",
    hear={8: "4.3:2 5.1:3 5.9:4 6.7:5 7.5:6"},
)
case(
    M,
    "Slip Right: the notes of a MIDI region",
    "nudge_beat slip_right",
    "sel(I(1,2))",
    {"Keys": J(m(2), m("*8", 4, 8.5), m(14))},
    "Slip",
)
case(
    M,
    "Slip Left: the notes of a MIDI region",
    "nudge_beat slip_left",
    "sel(I(1,2))",
    {"Keys": J(m(2), m("*8", 4, 7.5), m(14))},
    "Slip",
)
case(
    M,
    "Slip: the active take only",
    "nudge_beat slip_left",
    'addtake(I(3,2),1,"b") sel(I(3,2))',
    {"Vox": J(V(2), '*8+4 1/2(off2.5; off1 "b")', V(14, off=4))},
    "Slip",
)
case(M, "Slip: a locked region stays", "nudge_beat slip_left", 'S(I(8,1),"C_LOCK",1) sel(I(8,1))')
case(
    M,
    "Shuffle Left: two regions, one after the other",
    "shuffle_left",
    "sel(I(1,2),I(1,3))",
    {"Keys": J(m(2), m("*6"), m("*10"))},
    "Shuffle left",
)
case(
    M,
    "Shuffle Right: two regions, one after the other",
    "shuffle_right",
    "sel(I(1,1),I(1,2))",
    {"Keys": J(m("*6"), m("*10"), m(14))},
    "Shuffle right",
)
case(M, "Shuffle Left: the first region of the track", "shuffle_left", "sel(I(1,1))")
case(M, "Shuffle Right: the last region of the track", "shuffle_right", "sel(I(1,3))")
case(
    M,
    "Shuffle Left: each track by itself, a locked neighbour counts as neighbour",
    "shuffle_left",
    'S(I(1,1),"C_LOCK",1) sel(I(1,2),I(3,3))',
    {"Keys": J(m(2, more="lock"), m("*6"), m(14)), "Vox": J(V(2), V(8, off=2), V("*12", off=4))},
    "Shuffle left",
)
case(
    M,
    "Shuffle Left: it stands there already",
    "shuffle_left",
    'S(I(1,2),"D_POSITION",6) sel(I(1,2))',
)
case(
    M,
    "Shuffle Left: the group goes along",
    "shuffle_left",
    'for _,x in ipairs{I(1,2),I(2,2),I(3,2)} do S(x,"I_GROUPID",7) end S(I(3,2),"C_LOCK",1) sel(I(1,2))',
    {"Keys": J(m(2), m("*6", more="grpA"), m(14)), "Pad": J(m(2), m(6, more="grpA"))},
    "Shuffle left",
)
case(
    M,
    "Shuffle Left: MIDI keeps its beats over a change of tempo",
    "shuffle_left",
    "r.DeleteTrackMediaItem(T(1),I(1,2)) sel(I(1,2))",
    {"Keys": J(m(2), "*6+3 n[6-6.375:60 6.75-7.125:62 7.5-7.875:64 8.25-8.625:65]")},
    "Shuffle left",
    world="tempo",
    tol=6e-4,
)
case(
    M,
    "Shuffle Right: MIDI keeps its beats over a change of tempo, no note is lost",
    "shuffle_right",
    "r.DeleteTrackMediaItem(T(1),I(1,2)) sel(I(1,1))",
    {"Keys": J("*9+5 n[9-9.5:60 10-10.666667:62 11.333333-12:64 12.666667-13.333333:65]", m(14))},
    "Shuffle right",
    world="tempo",
    tol=6e-4,
)
case(
    M,
    "Shuffle Left: the volume line goes with the region",
    "shuffle_left",
    AUTO + "sel(I(1,2))",
    {"Keys": J(m(2), m("*6"), m(14)), "Volume Keys": ANY},
    "Shuffle left",
    check=DIP(6),
)
case(
    M,
    "Shuffle Left: the snap point of a region does not count",
    "shuffle_left",
    'S(I(1,2),"D_SNAPOFFSET",1) sel(I(1,2))',
    {"Keys": J(m(2), m("*6", more="snap1"), m(14))},
    "Shuffle left",
)
case(
    M,
    "Shuffle: ripple editing does not move the others",
    "shuffle_left",
    "r.Main_OnCommand(40310,0) sel(I(1,2))",
    {"Keys": J(m(2), m("*6"), m(14))},
    "Shuffle left",
    check='local on=ts(40310) r.Main_OnCommand(40309,0) return on==1 and "" or "ripple editing is off"',
)
case(
    M,
    "Shuffle Right: audio over a change of tempo, the word BEATS",
    "shuffle_right",
    "r.DeleteTrackMediaItem(T(3),I(3,2)) sel(I(3,1))",
    {"Vox": J(V("*9", 5, rate=0.8), V(14, off=4))},
    "Shuffle right",
    world="tempo",
)
case(
    M,
    "Shuffle Right: audio over a change of tempo, the word TIME",
    "shuffle_right",
    'r.SNM_SetIntConfigVar("itemtimelock",0) r.DeleteTrackMediaItem(T(3),I(3,2)) sel(I(3,1))',
    {"Vox": J(V("*10"), V(14, off=4))},
    "Shuffle right",
    world="tempo",
)
case(
    M,
    "To Playhead, next: MIDI over a change of tempo",
    "to_playhead_next",
    "sel(I(1,1)) cursor(18)",
    {
        "Keys": J(
            m("*8"),
            m(14),
            "18+5.333333 n[18-18.666667:60 19.333333-20:62 20.666667-21.333333:64 22-22.666667:65]",
        )
    },
    "Move region to playhead, select next",
    world="tempo",
    tol=6e-4,
)
case(
    M,
    "To Playhead, next: where regions overlap REAPER makes its crossfade",
    "to_playhead_next",
    "sel(I(3,1)) cursor(5.25)",
    {"Vox": J(V(5.25, more="ao1.25"), V("*8", 4, 2, "ai1.25"), V(14, off=4))},
    "Move region to playhead, select next",
)
case(
    M,
    "To Playhead, next: the last region stays selected",
    "to_playhead_next",
    "sel(I(1,3)) cursor(20)",
    {"Keys": J(m(2), m(8), m("*20"))},
    "Move region to playhead, select next",
)
case(
    M,
    "To Playhead, next: a locked region stays, the next is selected",
    "to_playhead_next",
    'S(I(1,1),"C_LOCK",1) sel(I(1,1)) cursor(5)',
    {"sel": "1:8"},
)
case(
    M,
    "To Focused Track: regions of several tracks, at their place in time and with all they have",
    "to_focused_track",
    'S(I(3,2),"D_FADEINLEN",.5) sel(I(1,1),I(3,2),I(8,1)) tsel(7)',
    {
        "Empty": J(m("*2", more='"Keys"'), '*4+4 off1 rate1.25 "Gtr"', '*8+4 off2 "Vox" fi.5'),
        "Keys": J(m(8), m(14)),
        "Vox": J(V(2), V(14, off=4)),
        "Gtr": "",
    },
    "Move regions to focused track",
)
case(
    M,
    "To Focused Track: a locked region stays, one of the track itself too",
    "to_focused_track",
    'S(I(1,1),"C_LOCK",1) sel(I(1,1),I(2,1)) tsel(2)',
)
case(M, "To Focused Track: no track selected", "to_focused_track", "sel(I(1,1)) tsel()")
case(
    M,
    "Stretch to Bar: fast audio, all takes",
    "stretch_to_bar",
    'addtake(I(8,1),2,"b") S(I(8,1),"D_LENGTH",3.2) sel(I(8,1))',
    {"Gtr": '*4+4 1/2(off1; off2 rate.8 "b")'},
    "Time stretch region length to nearest bar",
)
case(
    M,
    "Stretch to Bar: MIDI, the notes stretch with it",
    "stretch_to_bar",
    'S(I(1,1),"D_LENGTH",3.2) sel(I(1,1))',
    {"Keys": J("*2+4 rate.8 n[2-2.625:60 3.25-3.875:62 4.5-5.125:64 5.75-6:65]", m(8), m(14))},
    "Time stretch region length to nearest bar",
)
case(
    M,
    "Stretch to Bar: a short region becomes one bar, not nothing",
    "stretch_to_bar",
    'S(I(3,1),"D_LENGTH",.5) sel(I(3,1))',
    {"Vox": J(V("*2", 2, rate=0.25), V(8, off=2), V(14, off=4))},
    "Time stretch region length to nearest bar",
)
case(
    M,
    "Stretch to Bar: bars of 3/4",
    "stretch_to_bar",
    'S(I(3,1),"D_POSITION",3) S(I(3,1),"D_LENGTH",4) sel(I(3,1))',
    {"Vox": J(V("*3", 4.5, rate=4 / 4.5), V(8, off=2), V(14, off=4))},
    "Time stretch region length to nearest bar",
    world="waltz",
)
case(
    M,
    "Stretch to Bar: behind a change of tempo",
    "stretch_to_bar",
    "sel(I(3,2))",
    {"Vox": J(V(2), V("*8", 4 + 2 / 3, 2, rate=4 / (4 + 2 / 3)), V(14, off=4))},
    "Time stretch region length to nearest bar",
    world="tempo",
)
case(M, "Stretch to Bar: it ends at a bar already", "stretch_to_bar", "sel(I(1,1))")
case(
    M,
    "Shuffle Left: 300 audio regions close up behind the first",
    "shuffle_left",
    "r.PreventUIRefresh(1) for i=0,299 do audio(7,20+i*2,1) end r.SelectAllMediaItems(0,false) for i=2,300 do r.SetMediaItemSelected(I(7,i),true) end r.PreventUIRefresh(-1)",
    {
        "Empty": J('20+1 "Vox"', *[f'*{20 + i}+1 "Vox"' for i in range(1, 300)]).replace(
            ' "Vox"', ""
        )
    },
    "Shuffle left",
)
R_ = "repeat"
case(
    R_,
    "Repeat: one copy right behind, playhead and view stay",
    "repeat_region",
    'S(I(1,3),"D_POSITION",40) sel(I(1,2)) cursor(3)',
    {"Keys": J(m(2), m(8), m("*12"), m(40))},
    "Repeat regions",
)
case(
    R_,
    "Repeat: regions of two tracks keep their distance, the copy begins where the last one ends",
    "repeat_region",
    'r.DeleteTrackMediaItem(T(1),I(1,3)) r.DeleteTrackMediaItem(T(3),I(3,3)) S(I(3,2),"D_POSITION",9) sel(I(1,2),I(3,2))',
    {"Keys": J(m(2), m(8), m("*13")), "Vox": J(V(2), V(9, off=2), V("*14", off=2))},
    "Repeat regions",
)
case(
    R_,
    "Repeat: fast audio with fades, takes and a volume line",
    "repeat_region",
    'addtake(I(8,1),2,"b") takeenv(I(8,1),{0,1},{2,.3}) S(I(8,1),"D_FADEINLEN",.5) S(I(8,1),"D_FADEOUTLEN",.7) sel(I(8,1))',
    {
        "Gtr": J(
            '4+4 1/2(off1 rate1.25 env(0:1 2:0.3); off2 "b") fi0.5 fo0.7',
            '*8+4 1/2(off1 rate1.25 env(0:1 2:0.3); off2 "b") fi0.5 fo0.7',
        )
    },
    "Repeat regions",
)
case(
    R_,
    "Repeat: a group gives a new group",
    "repeat_region",
    'for _,x in ipairs{I(1,3),I(3,3)} do S(x,"I_GROUPID",7) end sel(I(1,3),I(3,3))',
    {
        "Keys": J(m(2), m(8), m(14, more="grpA"), m("*18", more="grpB")),
        "Vox": J(V(2), V(8, off=2), V(14, 4, 4, "grpA"), V("*18", 4, 4, "grpB")),
    },
    "Repeat regions",
)
case(
    R_,
    "Repeat: MIDI over a change of tempo",
    "repeat_region",
    "r.DeleteTrackMediaItem(T(1),I(1,3)) sel(I(1,2))",
    {
        "Keys": J(
            m(2),
            m(8),
            "*12+4.666667 n[12-12.666667:60 13.333333-14:62 14.666667-15.166667:64 15.666667-16.166667:65]",
        )
    },
    "Repeat regions",
    world="tempo",
    tol=6e-4,
)
case(
    R_,
    "Repeat: the automation goes along",
    "repeat_region",
    "r.DeleteTrackMediaItem(T(1),I(1,3)) " + AUTO + "sel(I(1,2))",
    {"Keys": J(m(2), m(8), m("*12")), "Volume Keys": ANY},
    "Repeat regions",
    check=DIP(8, 12),
)
case(R_, "Repeat: nothing selected", "repeat_region")
case(
    R_,
    "Repeat Section: all tracks, regions over its borders, markers and automation",
    "repeat_section",
    'setloc(6,12) S(I(1,3),"D_POSITION",11) r.AddProjectMarker2(0,false,7,0,"in",-1,0) r.AddProjectMarker2(0,false,13,0,"behind",-1,0) trackenv(5,{0,1},{13,.5},{14,1}) sel() cursor(3)',
    {
        "Keys": J(m(2), m(8), m(11, 1), m(14), m(17, 1), m(18, 3, 17)),
        "Pad": J(m(2), m(8), m(14)),
        "Vox": J(V(2), V(8, off=2), V(14, off=2), V(20, off=4)),
        "Kick": J(m(2), m(8), m(14)),
        "Snare": J(m(8), m(14)),
        "Gtr": J(V(4, 4, 1, rate=1.25), V(12, 2, 3.5, rate=1.25)),
        "Volume Kick": ANY,
        "markers": "in@7 in@13 behind@19",
    },
    "Repeat section between locators",
    check='local e=env(5,"Volume") local m=r.GetEnvelopeScalingMode(e) local function v(t) return r.ScaleFromEnvelopeMode(m,(select(2,r.Envelope_Evaluate(e,t,0,0)))) end for t=6.1,11.9,.2 do if math.abs(v(t)-v(t+6))>.002 then return "volume "..t.." "..v(t).." "..v(t+6) end end return math.abs(v(19)-.5)<.001 and "" or "what follows did not move"',
)
case(
    R_,
    "Repeat Section: over a change of tempo",
    "repeat_section",
    "setloc(8,12+2/3)",
    {
        "Keys": J(m(2), m(8), m(12.6666666667), m(18.6666666667)),
        "Pad": J(m(2), m(8), m(12.6666666667)),
        "Vox": J(V(2), V(8, off=2), V(12.6666666667, off=2), V(18.6666666667, off=4)),
        "Kick": J(m(2), m(8), m(12.6666666667)),
        "Snare": J(m(8), m(12.6666666667)),
        "tempo": "0:120 4/4 10:90 4/4 12.666667:120 14.666667:90 4/4",
    },
    "Repeat section between locators",
    world="tempo",
    tol=6e-4,
)
case(
    R_,
    "Repeat Section: while it plays elsewhere than the edit cursor stands, playing goes on",
    "repeat_section",
    "setloc(6,12) sel()",
    {"Keys": ANY, "Pad": ANY, "Vox": ANY, "Kick": ANY, "Snare": ANY, "Gtr": ANY, "Empty": ANY},
    "Repeat section between locators",
    also="cursor(3) r.OnPlayButton() cursor(26)",
    check='local t=r.time_precise() while r.time_precise()-t<.3 do end local x=r.GetPlayPosition() return r.GetPlayState()&1==1 and x<15 and "" or "state "..r.GetPlayState()..", plays at "..x',
)
for q, w in ((1, "linked to"), (0, "apart from")):
    case(
        R_,
        f"Repeat Section: the locators {w} the time selection stay where they are",
        "repeat_section",
        "sel()",
        {"Keys": ANY, "Pad": ANY, "Vox": ANY, "Kick": ANY, "Snare": ANY, "Gtr": ANY},
        "Repeat section between locators",
        also=f"if ts(40621)~={q} then r.Main_OnCommand(40621,0) end setloc(6,12)",
        check='local a,b=loc() local s="Snare "..P(I(6,1))..", "..a.." "..b if ts(40621)==1 then r.Main_OnCommand(40621,0) end return near(a,6) and near(b,12) and "" or s',
    )
case(
    R_,
    "Repeat Section: regions of a group with a locked one are divided too, the new ones are a group of their own",
    "repeat_section",
    'for _,x in ipairs{I(1,3),I(2,2),I(5,2)} do S(x,"I_GROUPID",7) end S(I(1,3),"C_LOCK",1) setloc(10,12) sel()',
    {
        "Keys": J(m(2), m(8), m(12, 2, 10), m(16, more="grpA lock")),
        "Pad": J(m(2), m(8, more="grpA"), m(12, 2, 10, more="grpB")),
        "Vox": J(V(2), V(8, off=2), V(12, 2, 4), V(16, off=4)),
        "Kick": J(m(2), m(8, more="grpA"), m(12, 2, 10, more="grpB")),
        "Snare": J(m(8), m(12, 2, 10)),
    },
    "Repeat section between locators",
)
case(R_, "Repeat Section: no locators", "repeat_section")
case(
    R_,
    "Join: two MIDI regions and the gap between them",
    "join",
    'r.GetSetMediaItemTakeInfo_String(r.GetActiveTake(I(1,1)),"P_NAME","First",true) sel(I(1,1),I(1,2))',
    {
        "Keys": J(
            '*2+10 "First" n[2-2.5:60 3-3.5:62 4-4.5:64 5-5.5:65 8-8.5:60 9-9.5:62 10-10.5:64 11-11.5:65]',
            m(14),
        )
    },
    "Join regions",
)
case(
    R_,
    "Join: audio with a gap, fades and a play rate, it sounds as before",
    "join",
    'S(I(8,1),"D_FADEINLEN",.5) local b=audio(8,10,2,3) S(b,"D_FADEOUTLEN",.5) r.GetSetMediaItemTakeInfo_String(r.GetActiveTake(b),"P_NAME","Second",true) sel(b,I(8,1))',
    {"Gtr": "*4+8 fi.5 fo.5"},
    "Join regions",
    hear={8: "="},
)
case(
    R_,
    "Join: each track by itself, the region between two selected ones stays",
    "join",
    "sel(I(1,1),I(1,3),I(2,1),I(2,2))",
    {
        "Keys": J("*2+16 " + n(2)[:-1] + " " + n(14)[2:], m(8)),
        "Pad": "*2+10 n[2-2.5:60 3-3.5:62 4-4.5:64 5-5.5:65 8-8.5:60 9-9.5:62 10-10.5:64 11-11.5:65]",
    },
    "Join regions",
)
case(
    R_,
    "Join: MIDI over a change of tempo",
    "join",
    "sel(I(1,1),I(1,2),I(1,3))",
    {"Keys": "*2+16 " + n(2)[:-1] + " " + n(8)[2:-1] + " " + n(14)[2:]},
    "Join regions",
    world="tempo",
    tol=6e-4,
)
case(
    R_,
    "Join: regions on a hidden track, which REAPER leaves alone",
    "join",
    HIDE % 1 + "sel(I(1,1),I(1,2))",
)
case(
    R_,
    "Join: a locked region stays as it is, the others are joined",
    "join",
    'S(I(1,2),"C_LOCK",1) sel(I(1,1),I(1,2),I(1,3),I(2,1),I(2,2))',
    {
        "Keys": J("*2+16 " + n(2)[:-1] + " " + n(14)[2:], m("*8", more="lock")),
        "Pad": "*2+10 n[2-2.5:60 3-3.5:62 4-4.5:64 5-5.5:65 8-8.5:60 9-9.5:62 10-10.5:64 11-11.5:65]",
    },
    "Join regions",
)
case(
    R_,
    "Join: only locked regions",
    "join",
    'S(I(1,1),"C_LOCK",1) S(I(1,2),"C_LOCK",1) sel(I(1,1),I(1,2))',
)
case(
    R_,
    "Join: a looped region",
    "loop_region join",
    'S(I(3,3),"D_LENGTH",4) sel(I(3,1))',
    {"Vox": J(V("*2", 6), V(8, off=2), V(14, off=4))},
    "Join regions",
    hear={3: "="},
)
case(R_, "Join: nothing selected", "join")
LO = "Loop regions on/off"
case(
    R_,
    "Loop: MIDI up to the next region, all passes sound",
    "loop_region",
    'S(I(1,1),"D_LENGTH",2) sel(I(1,1))',
    {
        "Keys": J(
            "*2+6 loop looped n["
            + " ".join(
                f"{2 + 2 * i + k}-{2.5 + 2 * i + k}:{SCALE[k]}" for i in range(3) for k in range(2)
            )
            + "]",
            m(8),
            m(14),
        )
    },
    LO,
)
case(
    R_,
    "Loop: fast audio up to the end of the project",
    "loop_region",
    'S(I(8,1),"D_LENGTH",2) sel(I(8,1))',
    {"Gtr": V("*4", 14, 0, "loop looped", 1.25)},
    LO,
    hear={8: " ".join(f"{4 + 2 * i:g}:1 {4.8 + 2 * i:g}:2 {5.6 + 2 * i:g}:3" for i in range(7))},
)
case(
    R_,
    "Loop and again: everything as before",
    "loop_region loop_region",
    'S(I(8,1),"D_LENGTH",2) S(I(8,1),"D_FADEOUTLEN",.4) sel(I(8,1),I(1,1))',
    {"Gtr": V("*4", 2, 1, "fo.4", 1.25), "Keys": J(m("*2"), m(8), m(14))},
    LO,
    hear={8: "4:1 4.8:2 5.6:3"},
)
# longer than its file: only then the start stays inside the file, a shorter one is cut to a section
case(
    R_,
    "Loop, a longer right edge, and again: also a region that starts inside its file gets its length back",
    "loop_region",
    'local it=audio(7,20,12,1.5) sel(it) run"LOOP_REGION" S(it,"D_LENGTH",30)',
    {"Empty": V("*20", 12, 1.5)},
    LO,
)
case(
    R_,
    "Loop: one is looped, one not: the first one decides",
    "loop_region",
    'sel(I(1,1)) run"LOOP_REGION" sel(I(1,1),I(3,1))',
    {"Keys": J(m("*2"), m(8), m(14))},
    LO,
)
case(
    R_,
    "Loop: a locked region stays, its neighbour is looped up to it",
    "loop_region",
    'S(I(1,2),"C_LOCK",1) sel(I(1,1),I(1,2))',
    {
        "Keys": J(
            "*2+6 loop looped " + n(2)[:-1] + " 6-6.5:60 7-7.5:62]", m("*8", more="lock"), m(14)
        )
    },
    LO,
)
case(
    R_,
    "Loop: MIDI over a change of tempo repeats by beats",
    "loop_region",
    'S(I(1,2),"D_LENGTH",2) sel(I(1,2))',
    {
        "Keys": J(
            m(2),
            "*8+6 loop looped n[8-8.5:60 9-9.5:62 10-10.666667:60 11.333333-12:62 12.666667-13.333333:60]",
            m(14),
        )
    },
    LO,
    world="tempo",
    tol=6e-4,
)
case(
    R_,
    "Loop: takes and their volume line",
    "loop_region",
    'addtake(I(3,1),2,"b") takeenv(I(3,1),{0,1},{2,.3}) sel(I(3,1))',
    {"Vox": J('*2+6 1/2(env(0:1 2:0.3); off2 "b") loop looped', V(8, off=2), V(14, off=4))},
    LO,
)
case(
    R_,
    "Loop and again: takes and their volume line are as before",
    "loop_region loop_region",
    'addtake(I(3,1),2,"b") takeenv(I(3,1),{0,1},{2,.3}) sel(I(3,1))',
    {"Vox": J('*2+4 1/2(env(0:1 2:0.3); off2 "b")', V(8, off=2), V(14, off=4))},
    LO,
)
case(R_, "Loop: nothing selected", "loop_region")
QZ = "Quantize regions"
G = lambda d, sw=0: f"r.GetSetProjectGrid(0,true,{d},{1 if sw else 0},{sw}) "
W = [[0.05, 0.5, 60], [0.9, 1.3, 62], [2.13, 2.4, 64], [3.2, 3.9, 65]]
LST = "{" + ",".join("{" + ",".join(map(str, x)) + "}" for x in W) + "}"
case(
    R_,
    "Quantize: each note to the nearest sixteenth, its length stays",
    "quantize",
    G("1/16") + f"midi(7,2,4,{LST}) sel(I(7,1))",
    {"Empty": "*2+4 n[2-2.45:60 2.875-3.275:62 4.125-4.395:64 5.25-5.95:65]"},
    QZ,
    tol=6e-4,
)
case(
    R_,
    "Quantize: triplets of eighths",
    "quantize",
    G("1/12") + f"midi(7,2,4,{LST}) sel(I(7,1))",
    {"Empty": "*2+4 n[2-2.45:60 2.833333-3.233333:62 4.166667-4.436667:64 5.166667-5.866667:65]"},
    QZ,
    tol=6e-4,
)
case(
    R_,
    "Quantize: audio goes to the grid as a whole, the locked one stays",
    "quantize",
    G("1/16")
    + 'S(I(3,1),"D_POSITION",2.05) S(I(3,2),"D_POSITION",8.05) S(I(3,2),"C_LOCK",1) S(I(8,1),"D_POSITION",4.1) sel(I(3,1),I(3,2),I(8,1))',
    {
        "Vox": J(V("*2"), V("*8.05", 4, 2, "lock"), V(14, off=4)),
        "Gtr": V("*4.125", 4, 1, rate=1.25),
    },
    QZ,
)
case(
    R_,
    "Quantize: behind a change of tempo the grid counts from the bar",
    "quantize",
    G("1/8")
    + 'S(I(3,2),"D_POSITION",11.4) r.DeleteTrackMediaItem(T(3),I(3,3)) midi(7,12,4,{{.1,.4,60},{1.1,1.4,62}}) sel(I(3,2),I(7,1))',
    {"Vox": J(V(2), V("*11.333333", off=2)), "Empty": "*12+4 n[12-12.3:60 13-13.3:62]"},
    QZ,
    world="tempo",
    tol=6e-4,
)
case(
    R_,
    "Quantize: bars of 3/4, half notes count from each bar, and the next bar line counts too",
    "quantize",
    G("1/2")
    + 'S(I(3,1),"D_POSITION",3.9) midi(7,1.5,4,{{.1,.4,60},{.9,1.2,62},{1.45,1.75,64},{2.05,2.3,65}}) sel(I(3,1),I(7,1))',
    {
        "Vox": J(V("*4"), V(8, off=2), V(14, off=4)),
        "Empty": "*1.5+4 n[1.5-1.8:60 2.5-2.8:62 3-3.3:64 4-4.25:65]",
    },
    QZ,
    world="waltz",
    tol=6e-4,
)
case(
    R_,
    "Quantize: the automation goes with an audio region",
    "quantize",
    G("1/4") + 'trackenv(3,{0,1},{9.2,.5},{10.2,.5},{30,1}) S(I(3,2),"D_POSITION",8.2) sel(I(3,2))',
    {"Vox": J(V(2), V("*8", off=2), V(14, off=4)), "Volume Vox": ANY},
    QZ,
    check=DIP(8, tr=3),
)
case(R_, "Quantize: notes that are on the grid", "quantize", G("1/16") + "sel(I(1,1))")
case(
    R_,
    "Quantize: the grid Bar, in 3/4",
    "quantize",
    "r.Main_OnCommand(40725,0) midi(7,1.5,4,{{.1,.4,60},{.9,1.2,62},{1.6,1.9,64}}) sel(I(7,1))",
    {"Empty": "*1.5+4 n[1.5-1.8:60 3-3.3:62 3-3.3:64]"},
    QZ,
    world="waltz",
    tol=6e-4,
)
case(
    R_,
    "Quantize: notes of one pitch that come closer: none is lost, the first ends where the second begins",
    "quantize",
    G("1/8") + "midi(7,2,4,{{.2,.6,60},{.62,.9,60},{1.2,1.3,60},{1.3,1.7,60}}) sel(I(7,1))",
    {"Empty": "*2+4 n[2.25-2.5:60 2.5-2.78:60 3.25-3.35:60 3.25-3.35:60]"},
    QZ,
    tol=6e-4,
)
case(
    R_,
    "Quantize: the grid has swing",
    "quantize",
    G("1/16", 0.5) + f"midi(7,2,4,{LST}) sel(I(7,1))",
    {"Empty": "*2+4 n[2-2.45:60 2.90625-3.30625:62 4.15625-4.42625:64 5.15625-5.85625:65]"},
    QZ,
    tol=6e-4,
)
case(
    R_,
    "Quantize: a MIDI region shortened from the left, hidden notes stay hidden",
    "quantize",
    G("1/4")
    + LEFT
    + "local tk=r.GetActiveTake(I(1,2)) r.MIDI_SetNote(tk,2,nil,nil,select(4,r.MIDI_GetNote(tk,2))+96) sel(I(1,2))",
    {"Keys": J(m(2), "*9.75+2.25 n[10-10.45:64 11-11.5:65]", m(14))},
    QZ,
    tol=6e-4,
)
case(
    R_,
    "Join: a region shortened from the left",
    "join",
    LEFT + "sel(I(1,2),I(1,3))",
    {"Keys": J(m(2), "*9.75+8.25 " + n(8, 9.75, 12)[:-1] + " " + n(14)[2:])},
    "Join regions",
)
case(
    R_,
    "Loop: a region shortened from the left repeats what it shows",
    "loop_region",
    'r.DeleteTrackMediaItem(T(1),I(1,3)) S(I(1,1),"D_POSITION",40) midi(1,2,4) '
    + LEFT.replace("9.75", "10")
    + "sel(I(1,2))",
    {
        "Keys": J(
            m(2),
            "*10+30 loop looped n["
            + " ".join(
                f"{10 + 2 * i + k}-{10.5 + 2 * i + k}:{SCALE[2 + k]}"
                for i in range(15)
                for k in range(2)
            )
            + "]",
            m(40),
        )
    },
    LO,
)
Z = "select"
# the track that was touched last
FT = lambda i: f"r.SetOnlyTrackSelected(T({i})) r.Main_OnCommand(40914,0) "
ALL = "1:2 1:8 1:14 2:2 2:8 3:2 3:8 3:14 5:2 5:8 6:8 8:4"


def pick(name, command, prep, sel, **k):
    case(Z, name, command, prep, {"sel": sel, **k.pop("more", {})}, **k)


pick("Next", "select_next", "sel(I(1,1))", "1:8")
pick("Previous", "select_prev", "sel(I(1,3))", "1:8")
pick("Next: at the last region it stays", "select_next", "sel(I(1,3))", "1:14")
pick("Previous: at the first region it stays", "select_prev", "sel(I(1,1))", "1:2")
pick("Next: several selected, from the last one on", "select_next", "sel(I(1,1),I(3,2))", "3:14")
pick(
    "Previous: several selected, from the first one on", "select_prev", "sel(I(1,2),I(3,3))", "1:2"
)
pick("Next, added", "select_next_add", "sel(I(1,1),I(1,2))", "1:2 1:8 1:14")
pick("Previous, added", "select_prev_add", "sel(I(1,2),I(3,3))", "1:2 1:8 3:14")
pick(
    "Next: nothing selected, the region under the playhead",
    "select_next",
    FT(1) + "sel() cursor(9)",
    "1:8",
)
pick(
    "Next: nothing selected, the playhead between two regions",
    "select_next",
    FT(1) + "sel() cursor(13)",
    "1:14",
)
pick(
    "Next: nothing selected, the playhead at the end of a region",
    "select_next",
    FT(1) + "sel() cursor(12)",
    "1:14",
)
pick(
    "Previous: nothing selected, the playhead between two regions",
    "select_prev",
    FT(1) + "sel() cursor(13)",
    "1:8",
)
pick(
    "Previous: nothing selected, the playhead at the start of a region",
    "select_prev",
    FT(1) + "sel() cursor(8)",
    "1:2",
)
pick("Next: an empty track", "select_next", FT(7) + "sel()", "")
pick(
    "Next: regions that begin together",
    "select_next",
    'S(I(1,2),"D_POSITION",2) S(I(1,2),"D_LENGTH",1) r.UpdateArrange() sel(I(1,1))',
    "1:2",
)
pick(
    "Next: a region outside of the view comes into it",
    "select_next",
    'r.DeleteTrackMediaItem(T(1),I(1,3)) S(I(1,2),"D_POSITION",60) sel(I(1,1))',
    "1:60",
    more={"view": "57 87"},
    tol=0.01,
)
pick("First", "select_first", "sel(I(1,2),I(3,3))", "1:2")
pick("Last", "select_last", "sel(I(1,2),I(3,1))", "1:14")
pick(
    "First: nothing selected, the track that was touched last",
    "select_first",
    FT(3) + "sel()",
    "3:2",
)
pick("Last: an empty track", "select_last", FT(7) + "sel()", "")
pick("All", "select_all", "sel(I(1,1))", ALL)
pick("Inverted", "select_invert", "sel(I(1,1),I(3,2))", "1:8 1:14 2:2 2:8 3:2 3:14 5:2 5:8 6:8 8:4")
pick(
    "Invert: not what is on a hidden track",
    "select_invert",
    HIDE % 5 + "sel(I(1,1))",
    "1:8 1:14 2:2 2:8 3:2 3:8 3:14 6:8 8:4",
)
pick("Muted", "select_muted", 'S(I(1,2),"B_MUTE",1) S(I(5,1),"B_MUTE",1) sel(I(1,1))', "1:8 5:2")
pick("Muted: none", "select_muted", "sel(I(1,1))", "")
pick(
    "Following: on all tracks, the ones that begin with it or later",
    "select_following",
    "sel(I(1,2))",
    "1:8 1:14 2:8 3:8 3:14 5:8 6:8",
)
pick(
    "Following: from the first of several on",
    "select_following",
    "sel(I(8,1),I(1,3))",
    "1:8 1:14 2:8 3:8 3:14 5:8 6:8 8:4",
)
pick(
    "Following on the same track: each track from its own first one",
    "select_following_track",
    "sel(I(1,2),I(3,3))",
    "1:8 1:14 3:14",
)
pick("Following: nothing selected", "select_following", "sel()", "")
pick(
    "Inside the locators",
    "select_inside",
    "setloc(8,12) sel(I(1,1))",
    "1:8 2:8 3:8 5:8 6:8",
    more={"range": "8 12"},
)
pick(
    "Inside the locators: a region that is only partly there",
    "select_inside",
    "setloc(7,9)",
    "1:8 2:8 3:8 5:8 6:8 8:4",
    more={"range": "7 9"},
)
pick(
    "Inside the locators: a region was changed without a step",
    "select_inside",
    "setloc(8,12) sel(I(1,1))",
    "1:8 2:8 3:8 5:8 6:8",
    more={"range": "8 12"},
    also='S(I(8,1),"D_VOL",.5)',
)
pick(
    "Overlapped: touching is no overlap, the middle one of three counts once",
    "select_overlapped",
    'S(I(1,2),"D_POSITION",6) S(I(3,1),"D_POSITION",6) S(I(3,1),"D_LENGTH",9) sel(I(8,1))',
    "3:6 3:8 3:14",
)
pick(
    "Overlapped: a region inside another one",
    "select_overlapped",
    'S(I(1,1),"D_LENGTH",20) S(I(1,1),"D_POSITION",7) sel()',
    "1:7 1:8 1:14",
)
RED = "r.ColorToNative(200,0,0)|0x1000000"
pick(
    "Same colour: colours of regions, not only of tracks",
    "select_color",
    f'S(I(1,2),"I_CUSTOMCOLOR",{RED}) S(I(3,1),"I_CUSTOMCOLOR",{RED}) sel(I(1,2))',
    "1:8 3:2",
)
pick(
    "Same colour: a region with the colour of its track",
    "select_color",
    f'r.SetTrackColor(T(1),{RED}) S(I(1,2),"I_CUSTOMCOLOR",r.ColorToNative(0,200,0)|0x1000000) S(I(3,1),"I_CUSTOMCOLOR",{RED}) sel(I(1,1))',
    "1:2 1:14 3:2",
)
MID = "1:2 1:8 1:14 2:2 2:8 5:2 5:8 6:8"
VEL = "r.MIDI_SetNote(r.GetActiveTake(I(1,2)),1,nil,nil,nil,nil,nil,nil,33) "
pick(
    "Equal: the same notes on other tracks, not one with another velocity",
    "select_equal",
    VEL + "sel(I(1,1))",
    MID.replace("1:8 ", "", 1),
)
pick("Similar: also with another velocity", "select_similar", VEL + "sel(I(1,1))", MID)
pick(
    "Equal: the same notes, but shorter",
    "select_equal",
    'S(I(1,2),"D_LENGTH",3.8) sel(I(1,1))',
    MID.replace("1:8 ", "", 1),
)
pick("Similar: ... that one too", "select_similar", 'S(I(1,2),"D_LENGTH",3.8) sel(I(1,1))', MID)
pick(
    "Equal: audio, the same part of the file",
    "select_equal",
    "audio(7,20,4,2) audio(7,30,4,2,1.25) sel(I(3,2))",
    "3:8 7:20",
)
pick("Similar: audio, any part of the file", "select_similar", "sel(I(3,2))", "3:2 3:8 3:14 8:4")
pick(
    "Same place in the bar",
    "select_subposition",
    'S(I(1,2),"D_POSITION",8.5) S(I(3,3),"D_POSITION",14.5) S(I(8,1),"D_POSITION",4.25) sel(I(1,2))',
    "1:8.5 3:14.5",
)
pick(
    "Same place in the bar: 3/4",
    "select_subposition",
    'S(I(3,2),"D_POSITION",3.5) S(I(8,1),"D_POSITION",5) sel(I(1,1))',
    "1:2 1:8 1:14 2:2 2:8 3:2 3:3.5 3:14 5:2 5:8 6:8 8:5",
    world="waltz",
)
A_ = "rest"
case(
    A_,
    "Lock: several regions",
    "lock",
    "sel(I(1,2),I(3,1))",
    {
        "Keys": J(m(2), m("*8", more="lock"), m(14)),
        "Vox": J(V("*2", more="lock"), V(8, off=2), V(14, off=4)),
    },
    "Lock regions",
)
case(
    A_,
    "Unlock: only the selected ones",
    "unlock",
    'for _,x in ipairs{I(1,2),I(1,3)} do S(x,"C_LOCK",1) end sel(I(1,2))',
    {"Keys": J(m(2), m("*8"), m(14, more="lock"))},
    "Unlock regions",
)
case(A_, "Lock: nothing selected", "lock")
case(
    A_,
    "Name Regions by Track Name: several tracks, the active take",
    "name_regions",
    'addtake(I(3,1),1,"b") r.SetActiveTake(r.GetTake(I(3,1),1)) for _,x in ipairs{I(1,1),I(1,2),I(1,3)} do r.GetSetMediaItemTakeInfo_String(r.GetActiveTake(x),"P_NAME","old",true) end sel(I(1,1),I(1,3),I(3,1))',
    {
        "Keys": J(m("*2"), m(8, more='"old"'), m("*14")),
        "Vox": J("*2+4 2/2(; off1)", V(8, off=2), V(14, off=4)),
    },
    "Name regions by track name",
)
case(
    A_,
    "Name Tracks by Region Name: the first selected region of each track",
    "name_tracks",
    'r.GetSetMediaItemTakeInfo_String(r.GetActiveTake(I(1,2)),"P_NAME","Verse",true) r.GetSetMediaItemTakeInfo_String(r.GetActiveTake(I(1,3)),"P_NAME","Chorus",true) sel(I(1,2),I(1,3))',
    {
        "tracks": "Verse Pad Vox Drums Kick:1 Snare:1 Empty Gtr",
        "Keys": None,
        "Verse": J(m(2, more='"Keys"'), m("*8"), m("*14", more='"Chorus"')),
    },
    "Name tracks by region name",
)
case(
    A_,
    "Color Tracks by Region Color",
    "color_tracks",
    f'S(I(1,2),"I_CUSTOMCOLOR",{RED}) S(I(3,1),"I_CUSTOMCOLOR",r.ColorToNative(0,9,200)|0x1000000) sel(I(1,2),I(3,1))',
    {"color Keys": "200.0.0", "color Vox": "0.9.200", "Keys": ANY, "Vox": ANY},
    "Color tracks by region color",
)
case(
    A_,
    "Track Stack: two tracks, name and colour",
    "create_stack",
    f"r.SetTrackColor(T(2),{RED}) tsel(2,3)",
    {
        "tracks": "Keys Stack 1* Pad:1 Vox:1 Drums Kick:1 Snare:1 Empty Gtr",
        "Stack 1": "",
        "color Stack 1": "200.0.0",
    },
    "Create track stack",
    also="r.SetCursorContext(0,nil)",
    check='return r.GetLastTouchedTrack()==T(2) and "" or "REAPER goes on from another track"',
)
case(
    A_,
    "Track Stack: the next free number",
    "create_stack",
    'r.GetSetMediaTrackInfo_String(T(7),"P_NAME","Stack 3",true) tsel(8)',
    {"tracks": "Keys Pad Vox Drums Kick:1 Snare:1 Stack 3 Stack 4* Gtr:1", "Stack 4": ""},
    "Create track stack",
)
case(
    A_,
    "Track Stack: tracks that are not side by side",
    "create_stack",
    "tsel(1,3)",
    {"tracks": "Stack 1* Keys:1 Vox:1 Pad Drums Kick:1 Snare:1 Empty Gtr", "Stack 1": ""},
    "Create track stack",
)
case(
    A_,
    "Track Stack: a track inside a stack",
    "create_stack",
    "tsel(6)",
    {"tracks": "Keys Pad Vox Drums Kick:1 Stack 1*:1 Snare:2 Empty Gtr", "Stack 1": ""},
    "Create track stack",
)
case(
    A_,
    "Track Stack: around a stack",
    "create_stack",
    "tsel(4)",
    {"tracks": "Keys Pad Vox Stack 1* Drums:1 Kick:2 Snare:2 Empty Gtr", "Stack 1": ""},
    "Create track stack",
)
case(A_, "Track Stack: no track selected", "create_stack")
T3 = 'addtake(I(3,2),1,"b") addtake(I(3,2),5,"c") sel(I(3,2)) '
TT = lambda a: J(V(2), f'*8+4 {a}/3(off2; off1 "b"; off5 "c")', V(14, off=4))
case(
    A_,
    "Next Take",
    "take_next",
    T3,
    {"Vox": TT(2)},
    "=Next take",
    hear={3: "2:0 3:1 4:2 5:3 8:1 9:2 10:3 11:4 14:4 15:5 16:6 17:7"},
)
case(
    A_,
    "Next Take: behind the last comes the first",
    "take_next",
    T3 + "r.SetActiveTake(r.GetTake(I(3,2),2))",
    {"Vox": TT(1)},
    "=Next take",
)
case(
    A_,
    "Previous Take",
    "take_prev",
    T3 + "r.SetActiveTake(r.GetTake(I(3,2),2))",
    {"Vox": TT(2)},
    "=Previous take",
)
case(
    A_,
    "Previous Take: before the first comes the last",
    "take_prev",
    T3,
    {"Vox": TT(3)},
    "=Previous take",
)
case(A_, "Next Take: a region with one take", "take_next", "sel(I(3,2))")
case(A_, "Next Take: nothing selected", "take_next")
LN = 'S3=T(3) r.SetMediaTrackInfo_Value(T(3),"I_FREEMODE",2) S(I(3,2),"I_FIXEDLANE",1) S(I(3,2),"D_POSITION",2) S(I(3,2),"D_LENGTH",4) r.UpdateTimeline() '
case(
    A_,
    "Next Take on a track with lanes: the other lane plays, the selected tracks stay",
    "take_next",
    LN
    + 'r.SetMediaTrackInfo_Value(T(3),"C_ALLLANESPLAY",0) r.SetMediaTrackInfo_Value(T(3),"C_LANEPLAYS:0",1) tsel(1,2) sel(I(3,1))',
    {"Vox": ANY},
    "=Change lane play state",
    check='local a,b=tv(3,"C_LANEPLAYS:0"),tv(3,"C_LANEPLAYS:1") return a==0 and b>0 and trk()=="1 2" and "" or a.." "..b.." "..trk()',
)
case(
    A_,
    "Take Folder: a track with lanes, open and closed",
    "take_folder",
    LN + "sel(I(3,1))",
    {"Vox": ANY},
    "Un/disclose take folder",
    check='return tv(3,"C_LANESCOLLAPSED")>0 and "" or "open"',
)
case(
    A_,
    "Take Folder: takes, for the whole project",
    "take_folder",
    T3 + "if ts(40435)==1 then r.Main_OnCommand(40435,0) end",
    {},
    None,
    check='local a=ts(40435) if a==1 then r.Main_OnCommand(40435,0) end return a==1 and "" or "the takes are not shown"',
)
# the time base is a setting of the project like those in REAPER's own window: REAPER keeps none of
# them in its undo list
case(
    A_,
    "Time base TIME: a change of tempo does not move regions",
    "timebase_time",
    "",
    check='local v=r.SNM_GetIntConfigVar("itemtimelock",-9) r.SetTempoTimeSigMarker(0,-1,5,-1,-1,60,0,0,false) v=v+P(I(3,2)) return v==8 and "" or "itemtimelock "..v',
)
case(
    A_,
    "Time base BEATS: they move with it",
    "timebase_beats",
    'r.SNM_SetIntConfigVar("itemtimelock",0)',
    check='local v=r.SNM_GetIntConfigVar("itemtimelock",-9) r.SetTempoTimeSigMarker(0,-1,5,-1,-1,60,0,0,false) v=v+P(I(3,2)) return near(v,12) and "" or "itemtimelock "..v',
)
case(
    A_,
    "Pointer: both tools are off",
    "tool_pointer",
    "",
    also="if ts(42618)==0 then r.Main_OnCommand(42618,0) end",
    check='return ts(42616)==0 and ts(42618)==0 and "" or "still on"',
)
case(
    A_,
    "Display: divisions on",
    "lcd_divisions",
    'r.SetExtState("ReaPertino","lcd_divisions","0",false)',
    check='return r.GetExtState("ReaPertino","lcd_divisions")=="1" and "" or "off"',
)
case(
    A_,
    "Display: divisions off",
    "lcd_divisions",
    'r.SetExtState("ReaPertino","lcd_divisions","1",false)',
    check='return r.GetExtState("ReaPertino","lcd_divisions")=="0" and "" or "on"',
)
PG = 'local g=tonumber((select(2,r.get_config_var_string("projpeaksgain")))) '
case(
    A_,
    "Waveform Zoom: on",
    "waveform_zoom",
    'r.SNM_SetDoubleConfigVar("projpeaksgain",1) r.SetExtState("ReaPertino","waveform_zoom","",false)',
    check=PG + 'return near(g,3) and "" or "gain "..g',
)
case(
    A_,
    "Waveform Zoom: off",
    "waveform_zoom",
    'r.SNM_SetDoubleConfigVar("projpeaksgain",5)',
    check=PG + 'return near(g,1) and "" or "gain "..g',
)
case(
    A_,
    "Waveform Zoom: on again, as high as before",
    "waveform_zoom waveform_zoom",
    'r.SNM_SetDoubleConfigVar("projpeaksgain",5)',
    check=PG + 'r.SNM_SetDoubleConfigVar("projpeaksgain",1) return near(g,5) and "" or "gain "..g',
)
NAMES = """local o,n={},0 for i=1,r.CountTrackMediaItems(T(3)) do local tk=r.GetActiveTake(I(3,i)) local q=r.GetTakeName(tk) if r.TakeIsMIDI(tk) then n=n+select(2,r.MIDI_CountEvts(tk)) end
  if q~=(r.TakeIsMIDI(tk) and "M1" or "A1") then o[#o+1]=i..": "..q..(r.TakeIsMIDI(tk) and " (MIDI)" or " (audio)") end end if n~=8 then o[#o+1]=n.." notes" end return table.concat(o,", ")"""
# a marquee elsewhere stays, and the commands work on the selected regions, not on what lies under it
MQ = " rz({5,9,10},{6,9,10})"
case(
    R_,
    "Marquee stays: Repeat takes the selected region, not what lies under the marquee",
    "repeat_region",
    "sel(I(8,1))" + MQ,
    {"Gtr": J(V(4, 4, 1, rate=1.25), V("*8", 4, 1, rate=1.25))},
    "Repeat regions",
)
case(
    R_,
    "Marquee stays: Loop",
    "loop_region",
    "sel(I(3,1))" + MQ,
    {"Vox": J(V("*2", 6, more="loop looped"), V(8, off=2), V(14, off=4))},
    LO,
)
case(
    R_,
    "Marquee stays: Loop and again",
    "loop_region loop_region",
    "sel(I(3,1))" + MQ,
    {"Vox": J(V("*2"), V(8, off=2), V(14, off=4))},
    LO,
)
case(
    R_,
    "Marquee stays: Quantize",
    "quantize",
    G("1/4") + 'S(I(3,2),"D_POSITION",8.2) sel(I(3,2))' + MQ,
    {"Vox": J(V(2), V("*8", off=2), V(14, off=4))},
    QZ,
)
case(
    O,
    "Marquee stays: Convert Loops",
    "loop_region loops_to_regions",
    "sel(I(3,1))" + MQ,
    {"Vox": J(V("*2"), V("*6", 2), V(8, off=2), V(14, off=4))},
    "Convert loops to regions",
)
case(O, "Marquee stays: Convert Loops, nothing to do", "loops_to_regions", "sel(I(3,1))" + MQ)
case(
    O,
    "Marquee stays: Flatten and Merge",
    "flatten_merge",
    TK + "sel(I(3,2))" + MQ,
    {"Vox": J(V(2), '*8+4 "b"', V(14, off=4))},
    "Flatten and merge takes",
)
case(
    O,
    "Marquee stays: Delete Take",
    "take_delete",
    'addtake(I(3,2),1,"b") sel(I(3,2))' + MQ,
    {"Vox": J(V(2), '*8+4 off1 "b"', V(14, off=4))},
    "Delete take",
)
case(
    O,
    "Marquee stays: Remove Overlaps",
    "remove_overlaps",
    OV + "sel(I(1,1),I(1,2))" + MQ,
    {"Keys": J(m("*2", 3), m("*5"), m(14))},
    "Remove overlaps",
)
case(
    T_,
    "Marquee stays: Trim End to Next Transient",
    "trim_end_next",
    'S(I(3,1),"D_LENGTH",3.5) sel(I(3,1))' + MQ,
    {"Vox": J(V("*2", 4), V(8, off=2), V(14, off=4))},
    TR.format("end"),
    **X,
)
case(
    T_,
    "Marquee stays: Trim End to Next Transient, over 4 seconds without one",
    "trim_end_next",
    'S(I(3,3),"D_STARTOFFS",0) K(I(3,3),"D_STARTOFFS",6) S(I(3,3),"D_LENGTH",3.5) sel(I(3,3))' + MQ,
)
case(
    M,
    "Marquee stays: Shuffle Left",
    "shuffle_left",
    "sel(I(1,2),I(1,3))" + MQ,
    {"Keys": J(m(2), m("*6"), m("*10"))},
    "Shuffle left",
)
case(
    M,
    "Marquee stays: To Playhead, next",
    "to_playhead_next",
    "sel(I(1,1)) cursor(20)" + MQ,
    {"Keys": J(m("*8"), m(14), m(20))},
    "Move region to playhead, select next",
)
case(
    R_,
    "Marquee stays: Join",
    "join",
    "sel(I(1,1),I(1,2))" + MQ,
    {"Keys": J("*2+10 " + n(2)[:-1] + " " + n(8)[2:], m(14))},
    "Join regions",
)
case(
    D,
    "Marquee stays: Split at the playhead cuts the selected region",
    "split",
    "sel(I(1,2)) cursor(9.75)" + MQ,
    {"Keys": J(m(2), m(8, 1.75), m("*9.75", 2.25, 8), m(14))},
    "Split regions",
)
case(
    T_,
    "Marquee stays: Trim End to Next Region",
    "trim_to_next",
    "sel(I(1,1))" + MQ,
    {"Keys": J(m("*2", 6), m(8), m(14))},
    "Trim region end to next region",
)
case(
    M,
    "Marquee stays: To Focused Track",
    "to_focused_track",
    "sel(I(8,1)) tsel(7)" + MQ,
    {"Empty": '*4+4 off1 rate1.25 "Gtr"', "Gtr": ""},
    "Move regions to focused track",
)
case(M, "To Playhead, next: nothing selected", "to_playhead_next", "cursor(5)")
# clicked just now: REAPER would put that into a step of the command
case(A_, "Lock: a locked region again", "lock", 'S(I(1,1),"C_LOCK",1)', also="sel(I(1,1))")
case(
    A_,
    "Lock: one of two is locked already",
    "lock",
    'S(I(1,1),"C_LOCK",1) sel(I(1,1),I(1,2))',
    {"Keys": J(m("*2", more="lock"), m("*8", more="lock"), m(14))},
    "Lock regions",
)
case(A_, "Unlock: a region that is not locked", "unlock", "", also="sel(I(1,1))")
NM = 'for i=1,3 do r.GetSetMediaItemTakeInfo_String(r.GetActiveTake(I(1,i)),"P_NAME","old",true) end '
case(
    A_,
    "Name Regions by Track Name: a locked one keeps its name",
    "name_regions",
    NM + 'S(I(1,2),"C_LOCK",1) sel(I(1,1),I(1,2))',
    {"Keys": J(m("*2"), m("*8", more='"old" lock'), m(14, more='"old"'))},
    "Name regions by track name",
)
case(
    A_,
    "Name Regions by Track Name: only a locked one",
    "name_regions",
    NM + 'S(I(1,2),"C_LOCK",1)',
    also="sel(I(1,2))",
)
case(
    A_,
    "Name Regions by Track Name: they have that name already",
    "name_regions",
    "",
    also="sel(I(1,1))",
)
case(A_, "Name Regions by Track Name: nothing selected", "name_regions")
case(A_, "Name Tracks by Region Name: nothing selected", "name_tracks")
case(
    D,
    "Delete: the line has the focus, only a locked region is selected",
    "delete",
    'trackenv(1,{2,1},{4,.5},{8,.7}) S(I(1,2),"C_LOCK",1) sel(I(1,2))',
    also='r.SetCursorContext(2,env(1,"Volume"))',
)
case(
    D,
    "Delete: the line has the focus, nothing is selected: neither line nor track goes",
    "delete",
    "trackenv(7,{2,1},{4,.5}) tsel(7)",
    also='r.SetCursorContext(2,env(7,"Volume"))',
)
case(
    M,
    "To Focused Track: no track at all has the focus or is selected",
    "to_focused_track",
    "sel(I(1,1)) tsel()",
)
case(
    R_,
    "Join: audio and MIDI on one track: each kind keeps the name of its first region",
    "join",
    'r.DeleteTrackMediaItem(T(3),I(3,3)) midi(3,14,4) midi(3,20,4) for i,n in ipairs{"A1","A2","M1","M2"} do r.GetSetMediaItemTakeInfo_String(r.GetActiveTake(I(3,i)),"P_NAME",n,true) end sel(I(3,1),I(3,2),I(3,3),I(3,4))',
    {"Vox": ANY},
    "Join regions",
    hear={3: "="},
    check=NAMES,
)
case(
    R_,
    "Join: MIDI first, then audio on one track",
    "join",
    'for i=1,3 do r.DeleteTrackMediaItem(T(3),I(3,1)) end midi(3,2,4) midi(3,8,4) audio(3,14,4) for i,n in ipairs{"M1","M2","A1"} do r.GetSetMediaItemTakeInfo_String(r.GetActiveTake(I(3,i)),"P_NAME",n,true) end sel(I(3,1),I(3,2),I(3,3))',
    {"Vox": ANY},
    "Join regions",
    hear={3: "="},
    check=NAMES,
)


# ---------------- Rotate ----------------
RO = "rotate"
BEAT = 'r.SetExtState("ReaPertino","nudge","beat",false) '
case(
    RO,
    "Rotate Right: the notes move by a beat inside the region, the others stay",
    "rotate_right",
    BEAT + "sel(I(1,2))",
    {"Keys": J(m(2), "*8+4 n[8.5-9:60 9.5-10:62 10.5-11:64 11.5-12:65]", m(14))},
    "Rotate",
)
case(
    RO,
    "Rotate Left: what leaves the region at its start comes back at its end",
    "rotate_left",
    BEAT + "sel(I(1,2))",
    {"Keys": J(m(2), "*8+4 n[8.5-9:62 9.5-10:64 10.5-11:65 11.5-12:60]", m(14))},
    "Rotate",
)
case(
    RO,
    "Rotate Right by a bar, twice in a region of two bars: the last step gives the notes back",
    "rotate_right rotate_right",
    'r.SetExtState("ReaPertino","nudge","bar",false) sel(I(1,2)) S(I(1,2),"D_LENGTH",4)',
    {"Keys": J(m(2), m("*8"), m(14))},
    "Rotate",
)
case(
    RO,
    "Rotate Right: a note over the end keeps its length, back again nothing is lost",
    "rotate_right rotate_left",
    BEAT + "sel(midi(7,20,2,{{0,.5,60},{1,1.9,62}}))",
    {"Empty": "*20+2 n[20-20.5:60 21-21.9:62]"},
    "Rotate",
)
case(
    RO,
    "Rotate Right: notes that the region hides stay hidden and where they are",
    "rotate_right",
    BEAT + 'S(I(1,2),"D_LENGTH",2) sel(I(1,2))',
    {"Keys": J(m(2), "*8+2 n[8.5-9:60 9.5-10:62]", m(14))},
    "Rotate",
    check='S(I(1,2),"D_LENGTH",4) local s=region(I(1,2),"Keys") S(I(1,2),"D_LENGTH",2) return s=="*8+4 n[8.5-9:60 9.5-10:62 10-10.5:64 11-11.5:65]" and "" or s',
)
case(
    RO,
    "Rotate Right: also in a region that would repeat, but is shorter than its notes",
    "rotate_right",
    BEAT + 'S(I(1,2),"B_LOOPSRC",1) S(I(1,2),"D_LENGTH",2) sel(I(1,2))',
    {"Keys": J(m(2), "*8+2 loop n[8.5-9:60 9.5-10:62]", m(14))},
    "Rotate",
    check='S(I(1,2),"D_LENGTH",4) local s=region(I(1,2),"Keys") S(I(1,2),"D_LENGTH",2) return s=="*8+4 loop n[8.5-9:60 9.5-10:62 10-10.5:64 11-11.5:65]" and "" or s',
)
case(
    RO,
    "Rotate Right: a looped region rotates what it repeats",
    "loop_region rotate_right",
    BEAT + "r.DeleteTrackMediaItem(T(1),I(1,3)) sel(I(1,2))",
    {"Keys": ANY},
    "Rotate",
    check='local s=region(I(1,2),"Keys") return s:find("n[8.5-9:60 9.5-10:62 10.5-11:64 11.5-12:65 12.5-13:60",1,true) and "" or s',
)
case(
    RO,
    "Rotate Right: the clicks of an audio region, none is lost, the region stays one",
    "rotate_right",
    BEAT + "sel(I(3,2))",
    {"Vox": J(V(2), "*8+4 off3.5 loop", V(14, off=4))},
    "Rotate",
    hear={3: "2:0 3:1 4:2 5:3 8.5:2 9.5:3 10.5:4 11.5:5 14:4 15:5 16:6 17:7"},
)
case(
    RO,
    "Rotate Left: the first click of an audio region comes last",
    "rotate_left",
    BEAT + "sel(I(3,2))",
    {"Vox": J(V(2), "*8+4 off.5 loop", V(14, off=4))},
    "Rotate",
    hear={3: "2:0 3:1 4:2 5:3 8.5:3 9.5:4 10.5:5 11.5:2 14:4 15:5 16:6 17:7"},
)
case(
    RO,
    "Rotate Right eight times by a beat of a region of eight beats: it sounds as before",
    " ".join(["rotate_right"] * 8),
    BEAT + "sel(I(3,2))",
    {"Vox": J(V(2), "*8+4 loop", V(14, off=4))},
    "Rotate",
    hear={3: "2:0 3:1 4:2 5:3 8:2 9:3 10:4 11:5 14:4 15:5 16:6 17:7"},
)
case(
    RO,
    "Rotate Right: a play rate, the content moves by a beat of the project",
    "rotate_right",
    BEAT + "sel(I(8,1))",
    {"Gtr": "*4+4 off4.375 rate1.25 loop"},
    "Rotate",
)
case(
    RO,
    "Rotate Right: a region with automation of its own stays, a hint says why",
    "rotate_right",
    BEAT + "takeenv(I(3,2),{0,1},{2,.5}) sel(I(3,2))",
)
case(
    RO,
    "Rotate Right: a reversed region stays, a hint says why",
    "rotate_right",
    BEAT + "sel(I(3,2)) r.Main_OnCommand(41051,0)",
    also='r.SetExtState("ReaPertinoLive","Tip","",false)',
    check='return r.GetExtState("ReaPertinoLive","Tip")~="" and "" or "no hint"',
)
case(RO, "Rotate Right: a locked region stays", "rotate_right", 'S(I(1,2),"C_LOCK",1) sel(I(1,2))')
case(RO, "Rotate Right: nothing selected", "rotate_right")
case(
    RO,
    "Rotate Right by a whole length of the region: no step",
    "rotate_right",
    'r.SetExtState("ReaPertino","nudge","bar",false) sel(midi(7,20,2,{{0,.5,60}}))',
)

# ---------------- Sections ----------------
SE = "section"
LEFT_OVER = "sel() setloc(6,12) "
case(
    SE,
    "Copy Section changes nothing",
    "copy_section",
    LEFT_OVER,
)
case(SE, "Copy Section: no locators", "copy_section", "sel() setloc(0,0)")
case(
    SE,
    "Insert Section: nothing was cut or copied",
    "insert_section",
    also='r.DeleteExtState("ReaPertinoLive","Section",false)',
)
# the own regions of a frozen track would come back at their old places
COPY = 'r.Main_OnCommand(r.NamedCommandLookup("_RSREAPERTINO_COPY_SECTION"),0) '
for name, command, before in (
    ("Cut Section", "cut_section", ""),
    ("Copy Section", "copy_section", ""),
    ("Insert Section", "insert_section", COPY),
    ("Repeat Section", "repeat_section", ""),
    ("Insert Silence", "insert_silence", ""),
):
    case(
        SE,
        f"{name}: a frozen track, nothing changes and a hint names it",
        command,
        LEFT_OVER
        + "cursor(3) "
        + before
        + """r.SetOnlyTrackSelected(T(3)) r.Main_OnCommand(41223,0)
          if r.GetMediaTrackInfo_Value(T(3),"I_FREEZECOUNT")~=1 then error("not frozen",0) end
          r.SetExtState("ReaPertinoLive","Tip","",false) """,
        check='return r.GetExtState("ReaPertinoLive","Tip")=="" and "no hint" or ""',
    )
case(
    SE,
    "Insert Section: a copied section on all tracks, regions at the playhead are divided, what follows moves on",
    "copy_section insert_section",
    LEFT_OVER
    + 'cursor(3) r.AddProjectMarker2(0,false,7,0,"in",-1,0) r.AddProjectMarker2(0,true,8,10,"Verse",-1,0)',
    {
        "Keys": J(m(2, 1), m("*5"), m(9, 3, 8), m(14), m(20)),
        "Pad": J(m(2, 1), m("*5"), m(9, 3, 8), m(14)),
        "Vox": J(V(2, 1), V("*5", off=2), V(9, 3, 1), V(14, off=2), V(20, off=4)),
        "Kick": J(m(2, 1), m("*5"), m(9, 3, 8), m(14)),
        "Snare": J(m("*5"), m(14)),
        "Gtr": J(V("*3", 2, 3.5, rate=1.25), V(10, 4, 1, rate=1.25)),
        "markers": "in@4 Verse@5-7 in@13 Verse@14-16",
    },
    "Insert section at playhead",
)
case(
    SE,
    "Cut and Insert Section at the same place: the song is as before, its regions divided at the borders",
    "cut_section insert_section",
    LEFT_OVER + "cursor(6)",
    {
        "Keys": J(m(2), m("*8"), m(14)),
        "Pad": J(m(2), m("*8")),
        "Vox": J(V(2), V("*8", off=2), V(14, off=4)),
        "Kick": J(m(2), m("*8")),
        "Snare": m("*8"),
        "Gtr": J(V(4, 2, 1, rate=1.25), V("*6", 2, 3.5, rate=1.25)),
    },
    "Insert section at playhead",
    hear={3: "2:0 3:1 4:2 5:3 8:2 9:3 10:4 11:5 14:4 15:5 16:6 17:7"},
    also="",
)
case(
    SE,
    "Insert Section: the automation of a track in a closed stack comes along, around it the curve stays",
    "copy_section insert_section",
    'trackenv(5,{0,1},{7,.5},{9,.3},{14,1}) r.SetMediaTrackInfo_Value(T(4),"I_FOLDERCOMPACT",2) OLD_CURVE={} for i=0,140 do OLD_CURVE[i]=(select(2,r.Envelope_Evaluate(env(5,"Volume"),i/10,0,0))) end '
    + LEFT_OVER
    + "cursor(3)",
    {k: ANY for k in ("Keys", "Pad", "Vox", "Kick", "Snare", "Gtr", "Volume Kick")},
    "Insert section at playhead",
    check="""local e=env(5,"Volume") local function v(t) return (select(2,r.Envelope_Evaluate(e,t,0,0))) end
      for i=1,59 do local a,b=v(3+i/10),OLD_CURVE[60+i] if math.abs(a-b)>.003*math.abs(b) then return "inside "..i.." "..a.." "..b end end
      for i=1,29 do local a,b=v(i/10),OLD_CURVE[i] if math.abs(a-b)>.003*math.abs(b) then return "before "..i.." "..a.." "..b end end
      for i=31,140 do local a,b=v(6+i/10),OLD_CURVE[i] if math.abs(a-b)>.003*math.abs(b) then return "behind "..i.." "..a.." "..b end end return "" """,
)
case(
    SE,
    "Insert Section: automation items, also when no other one of their pool is left",
    "cut_section insert_section",
    "local e=trackenv(1,{0,1}) r.InsertAutomationItem(e,-1,7,3) r.InsertEnvelopePointEx(e,0,8,r.ScaleToEnvelopeMode(r.GetEnvelopeScalingMode(e),.25),0,0,false) "
    + LEFT_OVER
    + "cursor(2)",
    {k: ANY for k in ("Keys", "Pad", "Vox", "Kick", "Snare", "Gtr", "Volume Keys")},
    "Insert section at playhead",
    check="""local e=env(1,"Volume") if r.CountAutomationItems(e)~=1 then return "items "..r.CountAutomationItems(e) end local g=function(k) return r.GetSetAutomationItemInfo(e,0,k,0,false) end
      if not (near(g"D_POSITION",3) and near(g"D_LENGTH",3)) then return g"D_POSITION".." "..g"D_LENGTH" end local x=r.ScaleFromEnvelopeMode(r.GetEnvelopeScalingMode(e),(select(2,r.Envelope_Evaluate(e,4,0,0)))) return near(x,.25,.002) and "" or "value "..x""",
)
case(
    SE,
    "Insert Section: automation items that share a pool, with an offset and a rate, one is cut by a locator",
    "cut_section insert_section",
    """local e=trackenv(1,{0,1}) local function set(i,...) for k,v in pairs(...) do r.GetSetAutomationItemInfo(e,i,k,v,true) end end local i=r.InsertAutomationItem(e,-1,6.5,2) local pool=r.GetSetAutomationItemInfo(e,i,"D_POOL_ID",0,false)
      for k,v in pairs{[7]=.25,[7.5]=.6,[8]=.4} do r.InsertEnvelopePointEx(e,i|0x10000000,k,r.ScaleToEnvelopeMode(r.GetEnvelopeScalingMode(e),v),0,0,false) end
      i=r.InsertAutomationItem(e,pool,9,3) set(i,{D_PLAYRATE=2,D_STARTOFFS=.5,D_LOOPSRC=1}) OLD_CURVE={} for i=0,60 do OLD_CURVE[i]=(select(2,r.Envelope_Evaluate(e,5.95+i/10,0,0))) end """
    + "sel() setloc(6,11) cursor(2)",
    {k: ANY for k in ("Keys", "Pad", "Vox", "Kick", "Snare", "Gtr", "Volume Keys")},
    "Insert section at playhead",
    check="""local e=env(1,"Volume") local pool=function(i) return r.GetSetAutomationItemInfo(e,i,"D_POOL_ID",0,false) end if pool(0)~=pool(1) then return "pools "..pool(0).." "..pool(1) end
      for i=1,50 do local a,b=select(2,r.Envelope_Evaluate(e,1.95+i/10,0,0)),OLD_CURVE[i] if math.abs(a-b)>.003*math.abs(b) then return i.." "..a.." "..b end end return "" """,
)
case(
    SE,
    "Insert Section into a part with another tempo: it brings its own, what follows keeps its own",
    "copy_section insert_section",
    "sel() setloc(2,6) cursor(12+2/3)",
    {
        "Keys": ANY,
        "Pad": ANY,
        "Vox": ANY,
        "Kick": ANY,
        "Snare": ANY,
        "Gtr": ANY,
        "tempo": "0:120 4/4 10:90 4/4 12.666667:120 16.666667:90",
    },
    "Insert section at playhead",
    world="tempo",
    tol=6e-4,
    check="""local s=region(I(1,3),"Keys") return near(P(I(1,4)),18,1e-3) and near(P(I(3,4)),18,1e-3) and s:find("^%*12.66666%d%+4 n%[12.66666%d%-13.1666%d+:60 13.666") and "" or its(1).." | "..its(3).." | "..s""",
)
case(
    SE,
    "Insert Section with a change of tempo inside",
    "copy_section insert_section",
    "sel() setloc(8,12+2/3) cursor(2)",
    {k: ANY for k in ("Keys", "Pad", "Vox", "Kick", "Snare", "Gtr", "tempo")},
    "Insert section at playhead",
    world="tempo",
    tol=6e-4,
    check="""local o={} for i=0,r.CountTempoTimeSigMarkers(0)-1 do local _,t,_,_,b=r.GetTempoTimeSigMarker(0,i) o[#o+1]=num(t)..":"..num(b) end o=table.concat(o," ") local function T2(x) return (select(3,r.TimeMap_GetTimeSigAtTime(0,x))) end
      if not (near(T2(1),120) and near(T2(3),120) and near(T2(5),90) and near(T2(7),120) and near(T2(16),90)) then return o end
      return near(P(I(1,1)),2,1e-3) and near(P(I(1,2)),6.666667,1e-3) and near(P(I(1,3)),12.666667,1e-3) and near(P(I(3,1)),2,1e-3) and "" or its(1).." | "..its(3).." | "..o""",
)
case(
    SE,
    "Insert Section: regions that were grouped are a group of their own, aliases aliases of each other",
    "copy_section insert_section",
    'for _,x in ipairs{I(1,2),I(2,2)} do S(x,"I_GROUPID",7) end ' + LEFT_OVER + "cursor(20)",
    {k: ANY for k in ("Keys", "Pad", "Vox", "Kick", "Snare", "Gtr")},
    "Insert section at playhead",
    check='local g=function(x) return r.GetMediaItemInfo_Value(x,"I_GROUPID") end local a,b=I(1,4),I(2,3) return g(a)==g(b) and g(a)~=g(I(1,2)) and g(I(1,2))==g(I(2,2)) and g(a)>0 and "" or g(a).." "..g(b)',
)
case(
    SE,
    "Insert Section: a track that is gone meanwhile is left out",
    "copy_section delete_tracks insert_section",
    LEFT_OVER + "tsel(2) cursor(20)",
    {k: ANY for k in ("Keys", "Vox", "Kick", "Snare", "Gtr")},
    "Insert section at playhead",
)
case(
    SE,
    "Cut and Insert Section: a locked region is divided at the locators too, all parts stay locked",
    "cut_section insert_section",
    'S(I(1,2),"C_LOCK",1) sel() setloc(9,11) cursor(9)',
    {
        "Keys": J(
            m(2), m(8, 1, more="lock"), m("*9", 2, 8, more="lock"), m(11, 1, 8, more="lock"), m(14)
        ),
        "Pad": J(m(2), m(8, 1), m("*9", 2, 8), m(11, 1, 8)),
        "Vox": J(V(2), V(8, 1, 2), V("*9", 2, 3), V(11, 1, 5), V(14, off=4)),
        "Kick": J(m(2), m(8, 1), m("*9", 2, 8), m(11, 1, 8)),
        "Snare": J(m(8, 1), m("*9", 2, 8), m(11, 1, 8)),
    },
    "Insert section at playhead",
)
case(
    SE,
    "Insert Section: a line with steps keeps them, a bent one its shape, where a locator cuts it",
    "copy_section insert_section",
    """local SQUARE,SLOW=1,2 for _,x in ipairs{{1,SQUARE},{2,SLOW}} do local e=trackenv(x[1],{0,1},{4,.3},{9,.8},{16,.2}) for i=0,r.CountEnvelopePoints(e)-1 do r.SetEnvelopePoint(e,i,nil,nil,x[2],nil,nil,true) end r.Envelope_SortPoints(e) end
      OLD_CURVE={} for t=1,2 do OLD_CURVE[t]={} for i=1,59 do OLD_CURVE[t][i]=(select(2,r.Envelope_Evaluate(env(t,"Volume"),6+i/10,0,0))) end end """
    + LEFT_OVER
    + "cursor(20)",
    {k: ANY for k in ("Keys", "Pad", "Vox", "Kick", "Snare", "Gtr", "Volume Keys", "Volume Pad")},
    "Insert section at playhead",
    check="""for t=1,2 do for i=1,59 do local a,b=(select(2,r.Envelope_Evaluate(env(t,"Volume"),20+i/10,0,0))),OLD_CURVE[t][i] if math.abs(a-b)>.01*math.abs(b) then return "track "..t.." at "..i.." "..a.." "..b end end end return "" """,
)
# the tempo and the bar lines of a stretch of the song, and where the notes of the first track are
TEMPO_READER = """
      function tempo_of(from,to) local o={} for i=0,100 do local a,b,q=r.TimeMap_GetTimeSigAtTime(0,from+(to-from)*(i+.5)/101) o[#o+1]={a,b,q} end return o end
      function same_tempo(a,b) for i=1,#a do if a[i][1]~=b[i][1] or a[i][2]~=b[i][2] or not near(a[i][3],b[i][3],.02) then return i..": "..table.concat(a[i]," ").." - "..table.concat(b[i]," ") end end end
      function notes_of(track,from,to) local o={} for i=1,r.CountTrackMediaItems(T(track)) do local tk=r.GetActiveTake(I(track,i)) local p,e=P(I(track,i)),P(I(track,i))+L(I(track,i)) for k=0,(select(2,r.MIDI_CountEvts(tk)))-1 do local _,_,_,x,y,_,q=r.MIDI_GetNote(tk,k) x,y=r.MIDI_GetProjTimeFromPPQPos(tk,x),r.MIDI_GetProjTimeFromPPQPos(tk,y) if math.min(y,e,to)-math.max(x,p,from)>.002 then o[#o+1]={math.max(x,p,from)-from,q} end end end table.sort(o,function(x,y) return x[1]<y[1] end) return o end
      function same_notes(a,b) if #a~=#b then return #a.." notes, now "..#b end for i=1,#a do if a[i][2]~=b[i][2] or not near(a[i][1],b[i][1],.003) then return "note "..i..": "..a[i][1].." "..a[i][2].." - "..b[i][1].." "..b[i][2] end end end """
TEMPO_CHANGES = {
    "with other time signatures inside": "r.SetTempoTimeSigMarker(0,-1,0,-1,-1,120,4,4,false) r.SetTempoTimeSigMarker(0,-1,8,-1,-1,90,3,4,false) r.SetTempoTimeSigMarker(0,-1,12,-1,-1,150,5,8,false) ",
    "with a gradual change inside": "r.SetTempoTimeSigMarker(0,-1,0,-1,-1,120,4,4,false) r.SetTempoTimeSigMarker(0,-1,6,-1,-1,96,0,0,true) r.SetTempoTimeSigMarker(0,-1,13,-1,-1,160,0,0,false) ",
}
for kind, tempo in TEMPO_CHANGES.items():
    for first in ("copy", "cut"):
        # a cut section comes back where it was, a copied one into the middle of another tempo
        place = "9" if first == "cut" else "3"
        case(
            SE,
            f"Insert Section, {first}, {kind}: tempo, bars and notes as they were, in the section and around it",
            f"{first}_section insert_section",
            tempo
            + "r.UpdateTimeline() "
            + TEMPO_READER
            + f"""AT={place} IN_TEMPO,IN_NOTES=tempo_of(9,12.5),notes_of(1,9,12.5) OLD_TEMPO,OLD_NOTES=tempo_of(12.5,20),notes_of(1,12.5,20)
              if AT==3 then OLD_TEMPO,OLD_NOTES=tempo_of(3,20),notes_of(1,3,20) end sel() setloc(9,12.5) cursor(AT)""",
            {k: ANY for k in ("Keys", "Pad", "Vox", "Kick", "Snare", "Gtr", "tempo")},
            "Insert section at playhead",
            check="""local stop=AT+3.5 local far=stop+(AT==3 and 17 or 7.5) local a=same_tempo(IN_TEMPO,tempo_of(AT,stop)) or same_notes(IN_NOTES,notes_of(1,AT,stop)) if a then return "inside "..a end
              a=same_tempo(OLD_TEMPO,tempo_of(stop,far)) or same_notes(OLD_NOTES,notes_of(1,stop,far)) return a and "behind "..a or "" """,
        )
case(
    SE,
    "Repeat Section: a looped region over a change of tempo plays the same notes, in the section and behind it",
    "repeat_section",
    TEMPO_READER
    + """r.SetTempoTimeSigMarker(0,-1,10,-1,-1,75,3,4,false) r.UpdateTimeline() r.DeleteTrackMediaItem(T(1),I(1,3)) S(I(1,2),"C_BEATATTACHMODE",0) S(I(1,2),"B_LOOPSRC",1) S(I(1,2),"D_LENGTH",14)
      sel() setloc(10.5,12) SECTION,BEHIND=notes_of(1,10.5,12),notes_of(1,12,13)""",
    {k: ANY for k in ("Keys", "Pad", "Vox", "Kick", "Snare", "Gtr", "tempo")},
    "Repeat section between locators",
    check="""return #SECTION+#BEHIND<2 and "no notes" or same_notes(SECTION,notes_of(1,12,13.5)) or same_notes(BEHIND,notes_of(1,13.5,14.5)) or "" """,
)
# What follows keeps its tempo, its bars and its notes. start: the first time of the old song that is
# looked at, now: where it is afterwards
STAYS_BEHIND = (
    "sel() setloc({left},{right}) OLD_TEMPO,OLD_NOTES=tempo_of({start},20),notes_of(1,{start},20) ",
    """local from,to={now},{now}+20-{start} local bad=same_tempo(OLD_TEMPO,tempo_of(from,to)) or same_notes(OLD_NOTES,notes_of(1,from,to)) return bad and "behind "..bad or "" """,
)
for kind, tempo in TEMPO_CHANGES.items():
    for where, left, right in (
        ("from the start of the project", 0, 9.3),
        ("inside of a MIDI region", 8.5, 9.7),
        ("over several changes", 5.5, 12.5),
    ):
        for command, name in (("cut_section", "Cut Section"), ("insert_silence", "Insert Silence")):
            is_cut = command == "cut_section"
            place = dict(left=left, right=right)
            place.update(start=right if is_cut else left, now=left if is_cut else right)
            case(
                SE,
                f"{name} {where}, a song {kind}: what follows keeps tempo, bars and notes",
                command,
                tempo + "r.UpdateTimeline() " + TEMPO_READER + STAYS_BEHIND[0].format(**place),
                {k: ANY for k in ("Keys", "Pad", "Vox", "Kick", "Snare", "Gtr", "tempo")},
                "Cut section between locators" if is_cut else "Insert silence between locators",
                check=STAYS_BEHIND[1].format(**place),
            )
# REAPER counts the start of the content in seconds. Here it reaches back over the change of tempo
for command, name, undo, place, now in (
    ("cut_section", "Cut Section", "Cut section between locators", 9.2, 8.15),
    ("insert_silence", "Insert Silence", "Insert silence between locators", 7.95, 9),
):
    case(
        SE,
        f"{name} right behind the last change of tempo: a looped region that begins later in its content plays the same notes",
        command,
        TEMPO_READER
        + f"""r.SetTempoTimeSigMarker(0,-1,7.9,-1,-1,75,0,0,false) r.UpdateTimeline() local it=I(1,2) S(it,"C_BEATATTACHMODE",0) S(it,"B_LOOPSRC",1) S(it,"D_POSITION",{place}) K(it,"D_STARTOFFS",1.2) S(it,"D_LENGTH",4)
          sel() setloc(7.95,9) OLD_NOTES=notes_of(1,{place},{place}+4)""",
        {k: ANY for k in ("Keys", "Pad", "Vox", "Kick", "Snare", "Gtr")},
        undo,
        check=f"""return #OLD_NOTES<2 and "no notes" or same_notes(OLD_NOTES,notes_of(1,{now},{now}+4)) or "" """,
    )
# the second region of the first track once more on the track "Empty", with the same notes
ALIAS = """local _,text=r.GetItemStateChunk(I(1,2),"",false) local alias=r.AddMediaItemToTrack(T(7)) r.SetItemStateChunk(alias,(text:gsub("(\\n%s*I?GUID )%b{}",function(word) return word..r.genGuid("") end)),false) """
case(
    SE,
    "Insert Section: an alias in the section keeps its notes when a locator cuts another one",
    "copy_section insert_section",
    ALIAS + 'S(alias,"D_POSITION",11) sel() setloc(7,13) cursor(20)',
    {
        **{k: ANY for k in ("Pad", "Vox", "Kick", "Snare", "Gtr")},
        "Keys": J(m(2), m(8), m(14), m("*21")),
        "Empty": J(m(11, more='"Keys"'), m("*24", 2, more='"Keys"')),
    },
    "Insert section at playhead",
)
case(
    SE,
    "Cut and Insert Section at the start of the project: the first moment has the value of the section, not of what follows",
    "cut_section insert_section",
    "trackenv(1,{0,1},{3,.3},{9,.8}) sel() setloc(0,2) cursor(0) ",
    {k: ANY for k in ("Keys", "Pad", "Vox", "Kick", "Snare", "Gtr", "Volume Keys")},
    "Insert section at playhead",
    check="""local e=env(1,"Volume") local value=r.ScaleFromEnvelopeMode(r.GetEnvelopeScalingMode(e),(select(2,r.Envelope_Evaluate(e,0,0,0)))) return near(value,1,.001) and "" or value""",
)
case(
    SE,
    "Insert Section: markers and the locators stay at their place when the tempo changes",
    "copy_section insert_section",
    'sel() setloc(2,6) r.AddProjectMarker2(0,false,13,0,"in",-1,0) r.AddProjectMarker2(0,true,14,18,"Verse",-1,0) cursor(12+2/3)',
    {
        **{k: ANY for k in ("Keys", "Pad", "Vox", "Kick", "Snare", "Gtr", "tempo")},
        "markers": "in@17 Verse@18-22",
    },
    "Insert section at playhead",
    world="tempo",
    tol=6e-4,
)
case(
    SE,
    "Insert Section: a file in a folder whose name looks like an id of REAPER is found",
    "copy_section insert_section",
    """local d=os.getenv("RP_OUT").."/x{3EF337B7-BAE4-3544-BDB8-C99A4045B178}" r.RecursiveCreateDirectory(d,0) local f=io.open(clickfile(),"rb") local all=f:read("a") f:close() f=io.open(d.."/clicks.wav","wb") f:write(all) f:close()
      local it=audio(7,8,2) r.SetMediaItemTake_Source(r.GetActiveTake(it),r.PCM_Source_CreateFromFile(d.."/clicks.wav")) """
    + LEFT_OVER
    + "cursor(20)",
    {k: ANY for k in ("Keys", "Pad", "Vox", "Kick", "Snare", "Empty", "Gtr")},
    "Insert section at playhead",
    check="""local n=r.GetMediaSourceFileName(r.GetMediaItemTake_Source(r.GetActiveTake(I(7,2))),"") return r.CountTrackMediaItems(T(7))==2 and r.file_exists(n) and n:find("3EF337B7") and "" or n""",
)
PATTERN = """local E=dofile(r.GetResourcePath().."/Scripts/ReaPertino/reapertino_pattern.lua") local q=E.new_pattern(16) E.add_row(q,"note",60).steps={[1]={on=true},[5]={on=true}} sel(E.create_region(T(7),20,q,"Beat")) """
case(
    RO,
    "Convert to MIDI Region: a pattern region keeps its notes and forgets its pattern",
    "convert_pattern",
    PATTERN,
    {"Empty": ANY},
    "Convert to MIDI region",
    also='WAS=region(I(7,1),"Empty")',
    check="""local E=dofile(r.GetResourcePath().."/Scripts/ReaPertino/reapertino_pattern.lua") return E.text(r.GetActiveTake(I(7,1)))=="" and region(I(7,1),"Empty")==WAS and "" or WAS""",
)
case(
    RO,
    "Convert to MIDI Region: a plain region, a hint and no step",
    "convert_pattern",
    "sel(I(1,2))",
)


def menus(rep, p):
    """the menus of the piano roll open, Escape changes nothing, and an entry works. The entries themselves: tests/check_menus.py"""
    k = Keys(p.r.d)
    k.move(900, 300)
    shown = lambda: "'menu'" in p.r.windows()
    p.lua(
        'r.Main_openProject("noprompt:"..os.getenv("RP_OUT").."/r_song.rpp") sel(I(1,2)) run"PIANO_ROLL_OPEN"'
    )
    wait(lambda: "MIDI take" in p.r.windows())
    p.lua('r.Undo_BeginBlock2(0) msel(1) r.Undo_EndBlock2(0,"prep",-1)')

    def choose(n, *press):
        p.lua(f'r.defer(function() mrun"{n.upper()}" end)')
        ok = wait(shown, 6)
        time.sleep(0.3)
        [k.press(x) for x in press]
        gone = wait(lambda: not shown(), 4)
        time.sleep(0.2)
        return ok and gone

    a = p.snap()
    for n in (
        "midi_menu_edit",
        "midi_menu_functions",
        "midi_menu_view",
        "midi_menu_quantize",
        "midi_menu_snap",
    ):
        ok = choose(n, "escape")
        b = p.snap()
        rep.check(
            f"{n}: opens, Escape closes it and changes nothing",
            ok and not diff(a, b) and a["undo"] == b["undo"],
            (ok, diff(a, b), b["undo"]),
        )
    pitch = 'local _,n=r.MIDI_CountEvts(mt()) local o={} for i=0,n-1 do o[#o+1]=select(7,r.MIDI_GetNote(mt(),i)) end return table.concat(o," ")'
    # from the last row: MIDI Transform, Transpose..., -12, +12, -1, +1
    ok = choose("midi_menu_functions", *["up"] * 6, "enter")
    rep.check(
        "midi_menu_functions: Transpose +1 takes the selected note",
        ok and wait(lambda: p.lua(pitch) == "60 63 64 65", 3),
        p.lua(pitch),
    )
    p.lua("r.Undo_DoUndo2(0)")
    rep.check("... one Undo brings it back", p.lua(pitch) == "60 62 64 65", p.lua(pitch))


def rename(rep, p):
    """the window for the name, with a locked region in the selection"""
    k = Keys(p.r.d)
    shown = lambda: "Rename" in p.r.windows()
    names = 'local o={} for i=1,3 do o[i]=r.GetTakeName(r.GetActiveTake(I(1,i))) end return table.concat(o,"|").."|"..(r.Undo_CanUndo2(0) or "nil")'
    p.lua(
        'r.Main_openProject("noprompt:"..os.getenv("RP_OUT").."/r_song.rpp") r.Undo_BeginBlock2(0) S(I(1,2),"C_LOCK",1) sel(I(1,1),I(1,2),I(1,3)) r.Undo_EndBlock2(0,"prep",-1) r.defer(function() run"RENAME_REGIONS" end)'
    )
    ok = wait(shown, 6)
    w = p.r.windows()
    time.sleep(0.3)
    [k.press(x) for x in ("cmd+a", "v", "1", "enter")]
    wait(lambda: not shown(), 4)
    rep.check(
        "Rename Regions: a locked one keeps its name and is not counted",
        ok
        and "Rename 2 regions" in w
        and wait(lambda: p.lua(names) == "v1|Keys|v2|ReaPertino: Rename regions", 3),
        p.lua(names) + w,
    )
    p.lua('r.Undo_DoUndo2(0) sel(I(1,2)) r.defer(function() run"RENAME_REGIONS" end)')
    time.sleep(1)
    w = p.r.windows()
    no = "Rename" not in w
    if not no:
        k.press("escape")
    rep.check(
        "Rename Regions: only a locked one: it does not ask",
        no and p.lua(names) == "Keys|Keys|Keys|prep",
        (w, p.lua(names)),
    )


def held(rep, p):
    """a held key does its work once, also on a slow machine; two presses are two. Real keys"""
    k = Keys(p.r.d)
    k.numlock()
    pid = p.r.pid
    n = lambda: int(float(p.lua("return r.CountTracks(0)")))

    def new(c=""):
        p.lua(
            'r.Main_openProject("noprompt:"..os.getenv("RP_OUT").."/r_song.rpp") r.Undo_BeginBlock2(0) for i=9,16 do r.InsertTrackAtIndex(i-1,false) end r.Undo_EndBlock2(0,"prep",-1) r.SetOnlyTrackSelected(T(1)) r.SetCursorContext(0,nil) '
            + c
        )
        time.sleep(2.1)
        p.r.xkey("focus:REAPER v7")
        time.sleep(0.2)

    # the program gets no time for `stop` seconds, again and again: so a busy machine looks to it
    def hold(ch, t, stop, go):
        k.down(ch)
        end = time.time() + t
        try:
            while time.time() < end:
                time.sleep(go)
                os.kill(pid, signal.SIGSTOP) if stop else None
                time.sleep(stop)
                os.kill(pid, signal.SIGCONT)
        finally:
            os.kill(pid, signal.SIGCONT)
            k.up()
        time.sleep(1)

    for what, t, stop, go in (
        ("", 1.5, 0, 0.05),
        (", the program stops for 0.2 s again and again", 2.5, 0.2, 0.06),
        (", ... for 0.35 s", 2.5, 0.35, 0.05),
        (", ... for 0.9 s", 3, 0.9, 0.08),
    ):
        new()
        hold("cmd+backspace", t, stop, go)
        c = n()
        rep.check(f"Delete Track, key held{what}: one track", c == 15, f"{16 - c} tracks went")
        p.lua("r.Undo_DoUndo2(0)")
        rep.check("... one Undo brings it back", n() == 16, n())

    # a press that arrives half a second after the last one counts as the first repeat of a held
    # key, and a busy machine can make that of 0.25 s: up to three tries. Too many tracks are a
    # mistake at once
    def presses(gaps, want):
        for _ in range(3):
            new()
            k.press("cmd+backspace", 0.03)
            for g in gaps:
                time.sleep(g - 0.06)
                k.press("cmd+backspace", 0.03)
            wait(lambda: n() <= want, 2, 0.2)
            time.sleep(0.4)
            c = n()
            if c <= want:
                break
        return c

    for gaps, t in (
        ((0.2,), "twice within 0.2 s"),
        ((0.3,), "twice within 0.3 s"),
        ((0.9,), "twice within 0.9 s"),
        ((0.25, 0.25), "three times"),
    ):
        want = 15 - len(gaps)
        c = presses(gaps, want)
        rep.check(f"Delete Track, pressed {t}: as many tracks", c == want, (c, want))
    pts = 'return r.CountEnvelopePoints(env(1,"Volume")).." "..r.CountTrackMediaItems(T(1))'
    line = 'trackenv(1,{2,1},{4,.5},{8,.7}) sel(I(1,2)) r.SetEnvelopePoint(env(1,"Volume"),2,nil,nil,nil,nil,true) r.SetCursorContext(2,env(1,"Volume"))'
    new(line)
    a = p.lua(pts)
    hold("delete", 1.5, 0.2, 0.06)
    b = p.lua(pts)
    rep.check(
        "Delete held on a selected point of a line: the point goes, the selected region stays",
        a == "4 3" and b == "3 3",
        (a, b),
    )
    new(line)
    k.press("delete", 0.03)
    time.sleep(0.9)
    k.press("delete", 0.03)
    rep.check(
        "... pressed once more: the region goes",
        wait(lambda: p.lua(pts) == "3 2", 3, 0.2),
        p.lua(pts),
    )


def points(rep, p):
    """Delete on a line, point after point: every press deletes the point that is selected now, however quickly"""
    k = Keys(p.r.d)
    k.numlock()
    p.lua(
        'r.Main_openProject("noprompt:"..os.getenv("RP_OUT").."/r_song.rpp") trackenv(1,{2,1},{4,.5},{6,.6},{8,.7},{10,.8}) sel(I(1,2)) r.SetCursorContext(2,env(1,"Volume"))'
    )
    time.sleep(2.1)
    p.r.xkey("focus:REAPER v7")
    time.sleep(0.2)
    end = 0
    for _ in range(4):
        p.lua(
            'local e=env(1,"Volume") r.SetEnvelopePoint(e,r.CountEnvelopePoints(e)-1,nil,nil,nil,nil,true) r.SetCursorContext(2,e)'
        )
        time.sleep(max(0, end - time.time()))
        k.press("delete", 0.03)
        end = time.time() + 0.52
    # REAPER has put a point of its own at the start
    time.sleep(0.8)
    v = p.lua('return r.CountEnvelopePoints(env(1,"Volume")).." "..r.CountTrackMediaItems(T(1))')
    rep.check(
        "Delete four points one after the other, half a second between: all four go, the selected region stays",
        v == "2 3",
        v,
    )


def copy_while_playing(rep, p):
    """Copy Section while it plays, again and again: REAPER 7.42 crashed now and then when it began to play the copies of the regions"""
    TIMES = 25
    try:
        for _ in range(TIMES):
            p.lua(
                'r.OnStopButton() r.Main_openProject("noprompt:"..os.getenv("RP_OUT").."/r_song.rpp") setloc(6,12) cursor(3) r.OnPlayButton() state() snap() '
                + go("copy_section")
            )
        alive = p.lua("return r.GetPlayState()") == "1"
    except RuntimeError as e:
        alive = str(e)
    rep.check("Copy Section while it plays, again and again", alive is True, alive)
    p.lua("r.OnStopButton()")


EXTRA = {"rest": [menus, rename], "held": [held, points], "section": [copy_while_playing]}
CASES["held"] = []


def main():
    a = argparse.ArgumentParser(
        description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter
    )
    a.add_argument("parts", nargs="*")
    a.add_argument("-v", action="store_true")
    a.add_argument("-k", default="")
    a = a.parse_args()
    rep = Report("results of regions " + (" ".join(a.parts) or "all"))
    with project_lab(only=["-"], ini={"loopnewitems": 32, "itemclickmovecurs": 8}) as p:
        p.lua('r.Main_openProject("noprompt:"..os.getenv("RP_OUT").."/demo.rpp")')
        lua = p.lua
        p.lua = lambda c, timeout=30: lua(SONG + c, timeout)
        for w, c in WORLDS.items():
            p.lua(f'wipe() {c}{TRACKS} r.Main_SaveProjectEx(0,os.getenv("RP_OUT").."/r_{w}.rpp",0)')
        for part in a.parts or CASES:
            for c in CASES[part]:
                if a.k in c["name"]:
                    try:
                        run(rep, p, c, a.v)
                    except RuntimeError as e:
                        rep.check(c["name"], False, e)
            for x in EXTRA.get(part, []):
                if a.k in x.__doc__:
                    x(rep, p)
        p.lua(
            "if r.MIDIEditor_GetActive() then r.MIDIEditor_OnCommand(r.MIDIEditor_GetActive(),2) end"
        )
        w = [
            x
            for x in ast.literal_eval(p.r.windows())
            if x[1] not in ("", "reaper") and "REAPER v" not in x[1]
        ]
        rep.check("no window is left open", not w, w)
    return rep.end()


if __name__ == "__main__":
    sys.exit(main())
