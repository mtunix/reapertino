#!/usr/bin/env python3
"""Bounce Regions in Place (scripts/reapertino_bounce.lua makes the sound, scripts/reapertino_panel_bounce.lua is the window).
  test_bounce.py heard|options|marquee|places|files|safe|odd|window 1|window 2|window 3|modal|look [classic]|wm|bare
heard: the whole song sounds the same after a bounce as before, sample for sample, and one Undo takes it back; options: tail, effects, automation, level, further outputs, destination;
marquee: a part of a region, seams, take folders; places: where the new track goes, its output and sends; files: names, format, nothing is overwritten; safe: Cancel, silence, errors: the
project is as before; window: every field with mouse and keys; modal: the keyboard comes and goes back, what is remembered; look: places at 100, 150 and 200%, both looks; wm: with i3, in
a hidden display and with its own configuration (skipped without i3); bare: without SWS"""

from project import *
from array import array
from PIL import Image
import json, math, re, shutil, struct, subprocess, threading, wave

MOD = ROOT + "/scripts/reapertino_bounce.lua"
SR = 48000
# copies the first two channels to 3 and 4, and to 5 and 6 softer: an instrument with further outputs
OUTS = "desc:More outputs\nin_pin:a\nin_pin:b\nout_pin:1\nout_pin:2\nout_pin:3\nout_pin:4\n@sample\nspl2=spl0*0.5; spl3=spl1*0.25;\n"
SHAPE = "desc:Shape\n@sample\nspl0=spl0/(1+abs(spl0)); spl1=spl1/(1+abs(spl1));\n"
ECHO = "desc:Echo\nslider1:0.3<0,2,0.01>Seconds\nslider2:0.5<0,1,0.01>Feedback\n@init\nn=0;\n@block\nl=floor(slider1*srate);\n@sample\na=0[n*2]; b=0[n*2+1]; 0[n*2]=spl0+a*slider2; 0[n*2+1]=spl1+b*slider2; spl0+=a*.6; spl1+=b*.6; n+=1; n>=l?n=0;\n"
DUCK = "desc:Duck\n@init\ne=0;\n@sample\ne=max(abs(spl2),e*.9995); g=1/(1+4*e); spl0*=g; spl1*=g;\n"


def tone(path, freq, seconds, amp=0.3, ch=2):
    a = array("h")
    w = 2 * math.pi / SR
    for i in range(int(seconds * SR)):
        v = amp * math.sin(w * freq * i * (1 + 0.1 * i / SR))
        a.append(int(32767 * v))
        if ch == 2:
            a.append(int(32767 * amp * math.sin(w * freq * 1.5 * i)))
    with wave.open(path, "wb") as f:
        f.setparams((ch, 2, SR, 0, "NONE", ""))
        f.writeframes(a.tobytes())


def sound(path):
    """(left, right) as floats, length in seconds, bits"""
    with wave.open(path) as f:
        n, c, b, sr = f.getnframes(), f.getnchannels(), f.getsampwidth(), f.getframerate()
        d = f.readframes(n)
    assert b == 3 and c == 2, (b, c)
    q = bytearray(n * 8)
    [q.__setitem__(slice(k + 1, None, 4), d[k::3]) for k in range(3)]
    a = array("i")
    a.frombytes(bytes(q))
    return a[0::2], a[1::2], n / sr, b * 8, sr


FULL = 2**31


def differ(x, y, start=0, end=99):
    """the largest difference of two files between two times, and where it is"""
    best, at = 0, 0
    for p, q in zip(x[:2], y[:2]):
        for i in range(int(start * SR), min(int(end * SR), max(len(p), len(q))), SR // 10):
            a, b = p[i : i + SR // 10], q[i : i + SR // 10]
            if a == b:
                continue
            m = max((abs(u - v) for u, v in zip(a, b)), default=0) if len(a) == len(b) else FULL
            if m > best:
                best, at = m, i / SR
    return best / FULL, at


def loud(x, a=0, b=None):
    i, j = int(a * x[4]), int((b if b is not None else x[2]) * x[4])
    return max((max(map(abs, c[i:j]), default=0) for c in x[:2]), default=0) / FULL


KITB = r"""
local function add(name,depth,fx) local n=r.CountTracks(0) r.InsertTrackAtIndex(n,false) local t=r.GetTrack(0,n) r.GetSetMediaTrackInfo_String(t,"P_NAME",name,true) r.SetMediaTrackInfo_Value(t,"I_FOLDERDEPTH",depth or 0) for _,f in ipairs(fx or {}) do assert(r.TrackFX_AddByName(t,f,false,-1)>=0,f) end return t end
local function wav(t,file,a,b,off,name) local it=r.AddMediaItemToTrack(t) local k=r.AddTakeToMediaItem(it) r.SetMediaItemTake_Source(k,r.PCM_Source_CreateFromFile(os.getenv("RP_OUT").."/"..file)) r.SetMediaItemTakeInfo_Value(k,"D_STARTOFFS",off or 0) r.GetSetMediaItemTakeInfo_String(k,"P_NAME",name or file,true)
  for q,v in pairs{D_POSITION=a,D_LENGTH=b-a,D_FADEINLEN=.01,D_FADEOUTLEN=.02,B_LOOPSRC=0} do r.SetMediaItemInfo_Value(it,q,v) end return it end
local function midi(t,a,b,name) local it=r.CreateNewMIDIItemInProj(t,a,b,false) local k=r.GetActiveTake(it) for i=0,3 do local x=a+i*(b-a)/4 r.MIDI_InsertNote(k,false,false,r.MIDI_GetPPQPosFromProjTime(k,x),r.MIDI_GetPPQPosFromProjTime(k,x+(b-a)/5),0,48+i*5,90,true) end r.MIDI_Sort(k) r.GetSetMediaItemTakeInfo_String(k,"P_NAME",name,true) return it end
local function tr(n) for i=0,r.CountTracks(0)-1 do local t=r.GetTrack(0,i) if select(2,r.GetTrackName(t))==n then return t end end end
local function it(n,i) return r.GetTrackMediaItem(tr(n),i-1) end
local function pick(...) r.SelectAllMediaItems(0,false) r.Main_OnCommand(40297,0) for _,x in ipairs{...} do local i=it(x[1],x[2]) r.SetMediaItemSelected(i,true) r.SetTrackSelected(r.GetMediaItem_Track(i),true) end end
local function mix(name) local old={} for k,v in pairs{RENDER_SRATE=48000,RENDER_CHANNELS=2,RENDER_ADDTOPROJ=0,RENDER_BOUNDSFLAG=0,RENDER_STARTPOS=0,RENDER_ENDPOS=12,RENDER_TAILFLAG=0,RENDER_TAILMS=0,RENDER_NORMALIZE=0,RENDER_SETTINGS=0,RENDER_DITHER=0} do old[k]=r.GetSetProjectInfo(0,k,0,false) r.GetSetProjectInfo(0,k,v,true) end
  local s={} for k,v in pairs{RENDER_FILE=os.getenv("RP_OUT").."/mix",RENDER_PATTERN=name,RENDER_FORMAT="ZXZhdxgAAQ=="} do s[k]=select(2,r.GetSetProjectInfo_String(0,k,"",false)) r.GetSetProjectInfo_String(0,k,v,true) end r.Main_OnCommand(42230,0) for k,v in pairs(old) do r.GetSetProjectInfo(0,k,v,true) end for k,v in pairs(s) do r.GetSetProjectInfo_String(0,k,v,true) end end
local function go(o,name) local e=BN.normal() e.tail_region=true e.normalize="off" for k,v in pairs(o) do e[k]=v end BN.raw=nil local ok,why=BN.go(e,name or "") return tostring(ok).."|"..tostring(why)..(BN.raw and " "..tostring(BN.raw) or "") end
local function list() local o={} for i=0,r.CountTracks(0)-1 do local t=r.GetTrack(0,i) local q={} for k=0,r.CountTrackMediaItems(t)-1 do local x=r.GetTrackMediaItem(t,k) q[#q+1]=("%s%s%.3f-%.3f"):format(r.GetMediaItemInfo_Value(x,"B_MUTE")>0 and "(m)" or "",r.IsMediaItemSelected(x) and "*" or "",r.GetMediaItemInfo_Value(x,"D_POSITION"),r.GetMediaItemInfo_Value(x,"D_POSITION")+r.GetMediaItemInfo_Value(x,"D_LENGTH")) end
  o[#o+1]=(r.IsTrackSelected(t) and "*" or "")..select(2,r.GetTrackName(t)).."/"..math.floor(r.GetMediaTrackInfo_Value(t,"I_FOLDERDEPTH")).."["..table.concat(q," ").."]" end return table.concat(o,"\n") end
"""
SONG = r"""for i=r.CountTracks(0),1,-1 do r.DeleteTrack(T(i)) end for i=r.CountProjectMarkers(0),1,-1 do r.DeleteProjectMarkerByIndex(0,i-1) end r.SetCurrentBPM(0,120,false) r.GetSet_LoopTimeRange2(0,true,true,0,0,false) r.GetSetRepeatEx(0,0) r.SetEditCurPos2(0,0,true,false)
local m=r.GetMasterTrack(0) for i=r.TrackFX_GetCount(m),1,-1 do r.TrackFX_Delete(m,i-1) end r.TrackFX_AddByName(m,"JS:test/shape",false,-1) r.SetMediaTrackInfo_Value(m,"D_VOL",.6)
local stack=add("Stack",1,{"JS:test/shape"}) r.SetMediaTrackInfo_Value(stack,"D_VOL",1.4)
local g=add("Guitar",0,{"JS:test/echo"}) wav(g,"a.wav",1,3,.1,"Riff.wav") wav(g,"b.wav",3,5,0,"Lick") wav(g,"a.wav",6,8,1,"Solo") r.SetMediaTrackInfo_Value(g,"D_VOL",.5) r.SetMediaTrackInfo_Value(g,"D_PAN",-.3)
local v=add("Voice",-1,{"JS:test/duck"}) wav(v,"c.wav",2,4.5,0,"Verse") r.SetMediaTrackInfo_Value(v,"D_VOL",.8) r.SetMediaTrackInfo_Value(v,"D_PAN",.4)
local s=add("Synth",0,{"ReaSynth","JS:test/outs","JS:test/echo"}) midi(s,1,3,"Chords") midi(s,4,6,"Chords 2") r.SetMediaTrackInfo_Value(s,"D_VOL",.4) r.SetMediaTrackInfo_Value(s,"I_NCHAN",4)
local b=add("Out 3-4",0,{"JS:test/echo"}) r.SetMediaTrackInfo_Value(b,"D_PAN",.6) wav(b,"b.wav",2,3,.5,"Other")
local d=add("Room",0,{"JS:test/echo"}) add("Last",0) wav(tr"Last","c.wav",5,7,0,"End")
local x=r.CreateTrackSend(g,d) r.SetTrackSendInfo_Value(g,0,x,"D_VOL",.4) r.SetTrackSendInfo_Value(g,0,x,"I_SENDMODE",0)
r.SetMediaTrackInfo_Value(v,"I_NCHAN",4) x=r.CreateTrackSend(tr"Last",v) x=r.CreateTrackSend(g,v) r.SetTrackSendInfo_Value(g,0,x,"I_DSTCHAN",2) r.SetTrackSendInfo_Value(g,0,x,"I_SENDMODE",0) r.SetTrackSendInfo_Value(tr"Last",0,0,"I_DSTCHAN",2) r.SetTrackSendInfo_Value(tr"Last",0,0,"I_SENDMODE",0)
x=r.CreateTrackSend(s,b) r.SetTrackSendInfo_Value(s,0,x,"I_SRCCHAN",2) r.SetTrackSendInfo_Value(s,0,x,"I_SENDMODE",0)
for i=0,r.CountTracks(0)-1 do local t=r.GetTrack(0,i) for k=0,r.GetTrackNumSends(t,0)-1 do r.SetTrackSendInfo_Value(t,0,k,"D_PAN",0) r.SetTrackSendInfo_Value(t,0,k,"I_AUTOMODE",-1) if select(2,r.GetTrackName(t))~="Guitar" or r.GetTrackSendInfo_Value(t,0,k,"P_DESTTRACK")~=tr"Room" then r.SetTrackSendInfo_Value(t,0,k,"D_VOL",1) end end end
r.SetOnlyTrackSelected(g) r.Main_OnCommand(40406,0) r.Main_OnCommand(40407,0) for _,q in ipairs{{"Volume",{.9,.3,1.1,.5}},{"Pan",{.5,-.5,.1,0}}} do local e=r.GetTrackEnvelopeByName(g,q[1]) r.DeleteEnvelopePointRange(e,-1,99) for i,z in ipairs(q[2]) do r.InsertEnvelopePoint(e,i*2-1.5,q[1]=="Volume" and r.ScaleToEnvelopeMode(r.GetEnvelopeScalingMode(e),z) or z,0,0,false,true) end r.Envelope_SortPoints(e) end
r.GetSetProjectInfo(0,"PROJECT_SRATE",48000,true) r.GetSetProjectInfo(0,"PROJECT_SRATE_USE",1,true) r.GetSetProjectInfo(0,"RENDER_SRATE",44100,true) r.GetSetProjectInfo(0,"RENDER_BOUNDSFLAG",2,true) r.GetSetProjectInfo(0,"RENDER_NORMALIZE",2|1,true) r.GetSetProjectInfo_String(0,"RENDER_PATTERN","my $track",true) r.GetSetProjectInfo_String(0,"RENDER_FILE",os.getenv("RP_OUT").."/mine",true)
r.GetSetProjectInfo_String(0,"RECORD_PATH","Audio",true) r.SelectAllMediaItems(0,false) r.Main_OnCommand(40297,0) r.TrackList_AdjustWindows(false) r.Main_SaveProjectEx(0,os.getenv("RP_OUT").."/song.rpp",0)"""


@contextlib.contextmanager
def song_lab(offset=0, **k):
    f = {
        f"Effects/test/{n}": t.encode()
        for n, t in (("outs", OUTS), ("shape", SHAPE), ("echo", ECHO), ("duck", DUCK))
    }
    with lab(
        offset,
        files={**files("dark13"), **f},
        sws=True,
        ini={"undomaxmem": 256, "undomask": 0},
        **k,
    ) as r:
        r.close_about()
        p = Song(r)
        for n, q, s in (("a", 220, 4), ("b", 330, 4), ("c", 523, 4)):
            tone(f"{r.dir}/{n}.wav", q, s)
        os.makedirs(r.dir + "/mix", exist_ok=True)
        p.n = 0
        p.lua(f'BN=dofile("{MOD}")')
        p.lua(SONG, 60)
        p.load("song")
        yield p


class Song(Project):
    def lua(s, c, timeout=40):
        return super().lua(KITB + c, timeout)

    def mix(s):
        s.n += 1
        s.lua(f'mix("m{s.n}")', 60)
        return sound(f"{s.r.dir}/mix/m{s.n}.wav")

    def files(s):
        d = s.r.dir + "/Audio"
        return sorted(
            x
            for x in (os.listdir(d) if os.path.isdir(d) else ())
            if x != "peaks" and not x.endswith(".reapeaks")
        )

    def fresh(s, extra=""):
        s.load("song")
        shutil.rmtree(s.r.dir + "/Audio", ignore_errors=True)
        if extra:
            s.lua(extra)
            s.lua('r.Undo_OnStateChangeEx2(0,"extra",-1,-1)')

    def settings(s):
        """what the user has set for his own renders"""
        return s.lua(
            'local o={} for _,k in ipairs{"SETTINGS","BOUNDSFLAG","CHANNELS","SRATE","STARTPOS","ENDPOS","TAILFLAG","TAILMS","ADDTOPROJ","DITHER","NORMALIZE","NORMALIZE_TARGET"} do o[#o+1]=r.GetSetProjectInfo(0,"RENDER_"..k,0,false) end for _,k in ipairs{"FILE","PATTERN","FORMAT","FORMAT2"} do o[#o+1]=select(2,r.GetSetProjectInfo_String(0,"RENDER_"..k,"",false)) end for _,l in ipairs{false,true} do local a,b=r.GetSet_LoopTimeRange2(0,false,l,0,0,false) o[#o+1]=a.."-"..b end return table.concat(o,"|").." "..r.Master_GetPlayRate(0)'
        )


TAIL = 4e-5  # where the last region is over: a tail ends at -90 dB
SAME, LINE = (
    2e-6,
    3e-4,
)  # of full scale: 24 bits are rounded a few times on the way. A line of automation is followed in blocks, and those begin where REAPER begins to render: -70 dB
FLAT = 'for _,n in ipairs{"Volume","Pan"} do r.GetSetEnvelopeInfo_String(r.GetTrackEnvelopeByName(tr"Guitar",n),"ACTIVE","0",true) end '
DRY = 'r.TrackFX_SetEnabled(tr"Guitar",0,false) '


def same(
    p, T, what, select, o="{}", extra="", near=SAME, start=0, late=6
):  # late: from there on only tails are heard
    """bounces, and the song has to sound as before; then Undo and Redo. Returns the list of the tracks"""
    p.fresh(extra)
    p.lua(select)
    x = p.mix()
    p.lua(select)
    a = p.snap()
    q = p.settings()
    h = p.lua("return tostring(r.Undo_CanUndo2(0))")
    f = p.lua(f"return go({o})", 90)
    T.check(f"{what}: done", f == "true|nil", f)
    l = p.lua("return list()")
    b = p.snap()
    y = p.mix()
    d, t = differ(x, y, start, late), differ(x, y, late)
    T.check(
        f"{what}: the song sounds the same",
        d[0] <= near and t[0] <= max(near, TAIL) and loud(x) > 0.1,
        f"{d[0]:.2e} at {d[1]:.1f} s, later {t[0]:.2e} at {t[1]:.1f} s",
    )
    T.check(f"{what}: your render settings are back", p.settings() == q, (q, p.settings()))
    T.check(
        f"{what}: one step", b["undo"].startswith("ReaPertino: Bounce regions in place|"), b["undo"]
    )
    p.undo()
    u = p.lua("return tostring(r.Undo_CanUndo2(0))")
    T.check(f"{what}: nothing else in the history", u == h, (h, u))
    c = p.snap()
    e = [z for z in diff(a, c, most=99) if "LANEREC -1 -1 -1 0" not in z]
    T.check(f"{what}: one Undo takes back all", not e, e[:12])
    p.redo()
    e = [
        z
        for z in diff(b, p.snap(), most=99)
        if not re.search("LANEREC -1 -1 -1 [01]|<FXCHAIN$|\\+ >$", z)
    ]
    T.check(f"{what}: Redo", not e, e[:12])
    return l  # an empty chain of plug-ins is written after Redo


def heard(part="1/1"):
    T = Report("bounce heard " + part)
    CASES = [
        ("one region", 'pick({"Guitar",1})', "{}", FLAT),
        ("with its automation", 'pick({"Guitar",1})', "{}", "", LINE),
        ("two regions with a gap", 'pick({"Guitar",1},{"Guitar",3})', "{}", FLAT),
        (
            "two regions that touch, a file for each",
            'pick({"Guitar",1},{"Guitar",2})',
            '{files="region"}',
            FLAT,
        ),
        ("an instrument with further outputs", 'pick({"Synth",1})'),
        ("both of its regions, deleted", 'pick({"Synth",1},{"Synth",2})', '{source="delete"}'),
        (
            "ducked by another track",
            'pick({"Voice",1})',
            "{}",
            FLAT + DRY,
            SAME,
            2.1,
        ),  # a compressor begins anew where the file begins, and so does what drives it
        (
            "a file for each track",
            'pick({"Guitar",2},{"Voice",1},{"Synth",1})',
            '{files="track"}',
            FLAT,
        ),
        (
            "a file for each region of three tracks",
            'pick({"Guitar",1},{"Guitar",3},{"Synth",2},{"Last",1})',
            '{files="region"}',
            FLAT,
        ),
        (
            "without the automation",
            'pick({"Guitar",1},{"Guitar",2},{"Guitar",3})',
            "{automation=false}",
        ),
        (
            "without the automation, an instrument, its other outputs stay",
            'pick({"Synth",1})',
            "{automation=false,outs=false}",
            'r.SetTrackSendInfo_Value(tr"Synth",0,0,"B_MUTE",1)',
        ),
        (
            "... with them the fader has to be in the file",
            'pick({"Synth",1})',
            "{automation=false}",
        ),
        (
            "three tracks in one file",
            'pick({"Synth",1},{"Out 3-4",1},{"Last",1})',
            "{outs=false}",
            'r.SetTrackSendInfo_Value(tr"Last",0,0,"B_MUTE",1) r.SetTrackSendInfo_Value(tr"Synth",0,0,"B_MUTE",1)',
        ),
        (
            "two tracks of a stack in one file",
            'pick({"Guitar",1},{"Voice",1})',
            "{}",
            FLAT + 'for i=0,1 do r.SetTrackSendInfo_Value(tr"Guitar",0,i,"B_MUTE",1) end',
        ),
        (
            "a stack with a region of its own",
            'pick({"Stack",1})',
            "{}",
            'wav(tr"Stack","b.wav",2,6,0,"On the stack") r.TrackFX_SetEnabled(tr"Stack",0,false)',
        ),
        (
            "... and one in it, a file for each track",
            'pick({"Stack",1},{"Guitar",1})',
            '{files="track"}',
            FLAT
            + 'wav(tr"Stack","b.wav",2,6,0,"On the stack") r.TrackFX_SetEnabled(tr"Stack",0,false)',
        ),
        (
            "the phase turned, a hidden track, a closed stack",
            'pick({"Voice",1})',
            "{}",
            FLAT
            + DRY
            + 'r.SetMediaTrackInfo_Value(tr"Voice","B_PHASE",1) r.SetMediaTrackInfo_Value(tr"Stack","I_FOLDERCOMPACT",2) r.SetMediaTrackInfo_Value(tr"Last","B_SHOWINTCP",0)',
            SAME,
            2.1,
        ),
        (
            "back on its own track, without effects and fader in the file",
            'pick({"Guitar",1},{"Guitar",2})',
            '{dest="sel",bypass=true,automation=false}',
        ),
        (
            "no way to the output but a send",
            'pick({"Guitar",1})',
            "{}",
            FLAT + 'r.SetMediaTrackInfo_Value(tr"Guitar","B_MAINSEND",0)',
        ),
        (
            "a send before the fader",
            'pick({"Synth",1})',
            "{}",
            'r.SetTrackSendInfo_Value(tr"Synth",0,0,"B_MUTE",1) local x=r.CreateTrackSend(tr"Synth",tr"Room") for k,v in pairs{I_SENDMODE=3,D_VOL=.5,D_PAN=0,I_AUTOMODE=-1} do r.SetTrackSendInfo_Value(tr"Synth",0,x,k,v) end',
        ),
    ]
    i, n = map(int, part.split("/"))
    with song_lab() as p:
        for c in CASES[i - 1 :: n]:
            same(p, T, *c)
    return T.end()


FACTS = r"""local function fact(n) local t=tr(n) local o={} for _,k in ipairs{"D_VOL","D_PAN","B_MAINSEND","B_MUTE","I_SOLO"} do o[#o+1]=("%.3g"):format(r.GetMediaTrackInfo_Value(t,k)) end for i=0,r.GetTrackNumSends(t,0)-1 do o[#o+1]=select(2,r.GetTrackName(r.GetTrackSendInfo_Value(t,0,i,"P_DESTTRACK")))..("%.3g>%d/%d"):format(r.GetTrackSendInfo_Value(t,0,i,"D_VOL"),r.GetTrackSendInfo_Value(t,0,i,"I_SENDMODE"),r.GetTrackSendInfo_Value(t,0,i,"I_DSTCHAN")) end
  for i=0,r.CountTrackEnvelopes(t)-1 do local e=r.GetTrackEnvelope(t,i) o[#o+1]=select(2,r.GetEnvelopeName(e))..r.CountEnvelopePoints(e) end return table.concat(o," ") end """


def clean(p, T, what, a, q, f, why):
    """nothing has happened: the project, the selection, Undo and Redo, the files"""
    b = p.snap()
    T.check(f"{what}: says so", f.startswith(f"false|{why}"), f)
    d = {k: diff(a, b, k) for k in ("project", "view", "select", "undo", "level")}
    T.check(f"{what}: all as before", not any(d.values()), {k: v for k, v in d.items() if v})
    T.check(f"{what}: your render settings are back", p.settings() == q, (q, p.settings()))
    T.check(f"{what}: no file is left", p.files() == [], p.files())


def odd(part="1/1"):
    """projects of other kinds: each of these was wrong once"""
    T = Report("bounce odd " + part)
    G = 'pick({"Guitar",1})'
    LAW = 'r.GetSetProjectInfo(0,"PROJECT_PANLAW",%s,true) if math.abs(r.GetSetProjectInfo(0,"PROJECT_PANLAW",0,false)-%s)>1e-3 then r.SNM_SetDoubleConfigVar("panlaw",%s) end '
    ENV = 'local function curve(t,i,k,l) local e=r.GetTrackSendInfo_Value(t,0,i,"P_ENV:<"..k) r.DeleteEnvelopePointRange(e,-1,99) for n,v in ipairs(l) do r.InsertEnvelopePoint(e,n-1,k=="VOLENV" and r.ScaleToEnvelopeMode(r.GetEnvelopeScalingMode(e),v) or v,1,0,false,true) end r.Envelope_SortPoints(e) r.GetSetEnvelopeInfo_String(e,"ACTIVE","1",true) end '
    DRYV = 'r.TrackFX_SetEnabled(tr"Voice",0,false) '
    CASES = [
        (f"pan law {n}{w}", f'pick({{"{t}",1}})', o, FLAT + DRY + DRYV + LAW % ((v,) * 3))
        for n, v in (("-3 dB", 0.70794578), ("-6 dB", 0.5))
        for w, o, t in (
            (", in the file", "{}", "Voice"),
            (", on the new track", "{automation=false}", "Voice"),
            (", with further outputs", "{}", "Synth"),
        )
    ]
    CASES += [
        (
            f"pan mode {m}{w}",
            G,
            o,
            FLAT
            + f'r.SetMediaTrackInfo_Value(tr"Guitar","I_PANMODE",{m}) r.SetMediaTrackInfo_Value(tr"Guitar","D_VOL",.4) r.SetMediaTrackInfo_Value(tr"Guitar","D_WIDTH",.4) r.SetMediaTrackInfo_Value(tr"Guitar","D_DUALPANL",-.2) r.SetMediaTrackInfo_Value(tr"Guitar","D_DUALPANR",.7) '
            + LAW % ((0.70794578,) * 3),
        )
        for m in (5, 6)
        for w, o in (("", "{}"), (", on the new track", "{automation=false}"))
    ]
    CASES += [
        (
            "volume and pan of a send are automated",
            G,
            "{}",
            FLAT
            + ENV
            + 'curve(tr"Guitar",1,"VOLENV",{.2,1,.3,.9,.4,.8,.1}) curve(tr"Guitar",1,"PANENV",{-1,1,-.5,.5,0,.4,1})',
        ),
        (
            "mute of a send is automated",
            G,
            "{}",
            FLAT + ENV + 'curve(tr"Guitar",1,"MUTEENV",{1,0,1,0,1,0,1})',
        ),
        (
            "the first two channels have a track of their own too",
            'pick({"Synth",1},{"Synth",2})',
            "{}",
            'local t=add("Out 1-2",0,{"JS:test/shape"}) r.SetMediaTrackInfo_Value(t,"D_PAN",-.5) r.SetMediaTrackInfo_Value(tr"Synth","B_MAINSEND",0) local x=r.CreateTrackSend(tr"Synth",t) for k,v in pairs{D_VOL=1,D_PAN=0,I_SENDMODE=0,I_AUTOMODE=-1,I_SRCCHAN=0} do r.SetTrackSendInfo_Value(tr"Synth",0,x,k,v) end r.SetMediaItemInfo_Value(it("Out 3-4",1),"B_MUTE",1) r.TrackFX_SetEnabled(tr"Out 3-4",0,false) ',
        ),
        (
            "mute automation, on the new track",
            G,
            "{automation=false}",
            FLAT
            + 'r.SetOnlyTrackSelected(tr"Guitar") r.Main_OnCommand(40867,0) local e=r.GetTrackEnvelopeByName(tr"Guitar","Mute") r.DeleteEnvelopePointRange(e,-1,99) for i,v in ipairs{1,0,1,1} do r.InsertEnvelopePoint(e,i*.6,v,1,0,false,true) end r.Envelope_SortPoints(e) r.GetSetEnvelopeInfo_String(e,"ACTIVE","1",true) r.Main_OnCommand(40297,0) ',
        ),
        *(
            (
                f"a track delay of {ms} ms{w}",
                G,
                o,
                FLAT
                + f'r.SetMediaTrackInfo_Value(tr"Guitar","I_PLAY_OFFSET_FLAG",0) r.SetMediaTrackInfo_Value(tr"Guitar","D_PLAY_OFFSET",{ms / 1000})',
            )
            for ms in (-50, 50)
            for w, o in (
                ("", "{}"),
                (", on its own track", '{dest="sel",bypass=true,automation=false}'),
            )
        ),
        (
            "regions between the milliseconds, 1.0234567",
            'pick({"Guitar",1},{"Guitar",2},{"Guitar",3})',
            "{}",
            FLAT
            + 'for i=1,3 do local x=it("Guitar",i) r.SetMediaItemInfo_Value(x,"D_POSITION",r.GetMediaItemInfo_Value(x,"D_POSITION")*%s) r.SetMediaItemInfo_Value(x,"D_LENGTH",r.GetMediaItemInfo_Value(x,"D_LENGTH")*%s) end r.GetSet_LoopTimeRange2(0,true,true,.25,9,false) r.GetSet_LoopTimeRange2(0,true,false,.5,8.123456,false) '
            % ("1.0234567", "1.0234567"),
        ),
        (
            "regions between the milliseconds, 1.0234567, a file for each",
            'pick({"Guitar",1},{"Guitar",2},{"Guitar",3})',
            '{files="region"}',
            FLAT
            + 'for i=1,3 do local x=it("Guitar",i) r.SetMediaItemInfo_Value(x,"D_POSITION",r.GetMediaItemInfo_Value(x,"D_POSITION")*%s) r.SetMediaItemInfo_Value(x,"D_LENGTH",r.GetMediaItemInfo_Value(x,"D_LENGTH")*%s) end r.GetSet_LoopTimeRange2(0,true,true,.25,9,false) r.GetSet_LoopTimeRange2(0,true,false,.5,8.123456,false) '
            % ("1.0234567", "1.0234567"),
        ),
        (
            "regions between the milliseconds, 1.0234567, without a tail",
            'pick({"Guitar",1},{"Guitar",2},{"Guitar",3})',
            '{tail=false,tail_region=false,bypass=true,dest="sel",automation=false}',
            FLAT
            + 'for i=1,3 do local x=it("Guitar",i) r.SetMediaItemInfo_Value(x,"D_POSITION",r.GetMediaItemInfo_Value(x,"D_POSITION")*%s) r.SetMediaItemInfo_Value(x,"D_LENGTH",r.GetMediaItemInfo_Value(x,"D_LENGTH")*%s) end r.GetSet_LoopTimeRange2(0,true,true,.25,9,false) r.GetSet_LoopTimeRange2(0,true,false,.5,8.123456,false) '
            % ("1.0234567", "1.0234567"),
        ),
        (
            "regions between the milliseconds, 1.1111111111",
            'pick({"Guitar",1},{"Guitar",2},{"Guitar",3})',
            "{}",
            FLAT
            + 'for i=1,3 do local x=it("Guitar",i) r.SetMediaItemInfo_Value(x,"D_POSITION",r.GetMediaItemInfo_Value(x,"D_POSITION")*%s) r.SetMediaItemInfo_Value(x,"D_LENGTH",r.GetMediaItemInfo_Value(x,"D_LENGTH")*%s) end r.GetSet_LoopTimeRange2(0,true,true,.25,9,false) r.GetSet_LoopTimeRange2(0,true,false,.5,8.123456,false) '
            % ("1.1111111111", "1.1111111111"),
        ),
        (
            "regions between the milliseconds, 1.1111111111, a file for each",
            'pick({"Guitar",1},{"Guitar",2},{"Guitar",3})',
            '{files="region"}',
            FLAT
            + 'for i=1,3 do local x=it("Guitar",i) r.SetMediaItemInfo_Value(x,"D_POSITION",r.GetMediaItemInfo_Value(x,"D_POSITION")*%s) r.SetMediaItemInfo_Value(x,"D_LENGTH",r.GetMediaItemInfo_Value(x,"D_LENGTH")*%s) end r.GetSet_LoopTimeRange2(0,true,true,.25,9,false) r.GetSet_LoopTimeRange2(0,true,false,.5,8.123456,false) '
            % ("1.1111111111", "1.1111111111"),
        ),
        (
            "regions between the milliseconds, 1.1111111111, without a tail",
            'pick({"Guitar",1},{"Guitar",2},{"Guitar",3})',
            '{tail=false,tail_region=false,bypass=true,dest="sel",automation=false}',
            FLAT
            + 'for i=1,3 do local x=it("Guitar",i) r.SetMediaItemInfo_Value(x,"D_POSITION",r.GetMediaItemInfo_Value(x,"D_POSITION")*%s) r.SetMediaItemInfo_Value(x,"D_LENGTH",r.GetMediaItemInfo_Value(x,"D_LENGTH")*%s) end r.GetSet_LoopTimeRange2(0,true,true,.25,9,false) r.GetSet_LoopTimeRange2(0,true,false,.5,8.123456,false) '
            % ("1.1111111111", "1.1111111111"),
        ),
        (
            "a marquee between the milliseconds",
            'r.SelectAllMediaItems(0,false) r.GetSetMediaTrackInfo_String(tr"Guitar","P_RAZOREDITS",\'1.33351234 3.66654321 ""\',true)',
            "{}",
            FLAT,
        ),
        (
            "... on its own track, without effects",
            'r.SetOnlyTrackSelected(tr"Guitar") r.SelectAllMediaItems(0,false) r.GetSetMediaTrackInfo_String(tr"Guitar","P_RAZOREDITS",\'1.33351234 3.66654321 ""\',true)',
            '{dest="sel",bypass=true,automation=false}',
            FLAT,
        ),
        (
            "a VCA fader leads the track",
            G,
            "{automation=false}",
            FLAT
            + 'r.SetMediaTrackInfo_Value(tr"Room","D_VOL",.25) for _,f in ipairs{r.GetSetTrackGroupMembership,r.GetSetTrackGroupMembershipHigh} do f(tr"Room","VOLUME_VCA_LEAD",4,4) f(tr"Guitar","VOLUME_VCA_FOLLOW",4,4) end ',
        ),
        (
            "a track delay, on a track with another one",
            'pick({"Last",1}) r.SetOnlyTrackSelected(tr"Extra")',
            '{dest="sel"}',
            'local t=add("Extra",0,{}) r.SetTrackSendInfo_Value(tr"Last",0,0,"B_MUTE",1) for n,v in pairs{Last=-0.05,Extra=0.03} do r.SetMediaTrackInfo_Value(tr(n),"I_PLAY_OFFSET_FLAG",0) r.SetMediaTrackInfo_Value(tr(n),"D_PLAY_OFFSET",v) end ',
        ),
        (
            "... in samples",
            'pick({"Last",1}) r.SetOnlyTrackSelected(tr"Extra")',
            '{dest="sel"}',
            'local t=add("Extra",0,{}) r.SetTrackSendInfo_Value(tr"Last",0,0,"B_MUTE",1) for n,v in pairs{Last=2400,Extra=-1200} do r.SetMediaTrackInfo_Value(tr(n),"I_PLAY_OFFSET_FLAG",2) r.SetMediaTrackInfo_Value(tr(n),"D_PLAY_OFFSET",v) end ',
        ),
        (
            "... at the start of the project",
            'pick({"Last",1}) r.SetOnlyTrackSelected(tr"Extra")',
            '{dest="sel"}',
            'local t=add("Extra",0,{}) r.SetTrackSendInfo_Value(tr"Last",0,0,"B_MUTE",1) for n,v in pairs{Last=-0.05,Extra=0} do r.SetMediaTrackInfo_Value(tr(n),"I_PLAY_OFFSET_FLAG",0) r.SetMediaTrackInfo_Value(tr(n),"D_PLAY_OFFSET",v) end r.SetMediaItemInfo_Value(it("Last",1),"D_POSITION",0) ',
        ),
        (
            "two tracks with different delays",
            'pick({"Out 3-4",1},{"Last",1})',
            "{}",
            'r.SetTrackSendInfo_Value(tr"Last",0,0,"B_MUTE",1) r.SetTrackSendInfo_Value(tr"Synth",0,0,"B_MUTE",1) for n,v in pairs{["Out 3-4"]=-.05,Last=.07} do r.SetMediaTrackInfo_Value(tr(n),"I_PLAY_OFFSET_FLAG",0) r.SetMediaTrackInfo_Value(tr(n),"D_PLAY_OFFSET",v) end',
        ),
        (
            "effects of two tracks, one of them muted",
            'pick({"Out 3-4",1},{"Last",1})',
            "{bypass=true,automation=true}",
            FLAT
            + 'r.SetTrackSendInfo_Value(tr"Last",0,0,"B_MUTE",1) r.SetTrackSendInfo_Value(tr"Synth",0,0,"B_MUTE",1) for _,n in ipairs{"Out 3-4","Last"} do r.TrackFX_AddByName(tr(n),"JS:test/shape",false,-1) for i=0,1 do r.TrackFX_SetEnabled(tr(n),i,false) end end ',
        ),
        ("the track is solo", G, "{}", FLAT + 'r.SetMediaTrackInfo_Value(tr"Guitar","I_SOLO",2)'),
        (
            "one of two tracks is solo",
            'pick({"Synth",1},{"Last",1})',
            '{outs=false,source="delete",files="track"}',
            'r.SetMediaTrackInfo_Value(tr"Last","I_SOLO",2)',
        ),
        (
            "regions overlap when they are cut",
            'r.GetSetMediaTrackInfo_String(tr"Guitar","P_RAZOREDITS",\'1.5 2.5 ""\',true)',
            "{}",
            FLAT
            + 'r.SNM_SetIntConfigVar("splitautoxfade",r.SNM_GetIntConfigVar("splitautoxfade",0)|1) r.SNM_SetDoubleConfigVar("defsplitxfadelen",.01) ',
        ),
        (
            "the last stack is never closed",
            'pick({"Last",1})',
            "{}",
            'r.SetMediaTrackInfo_Value(tr"Last","I_FOLDERDEPTH",1)',
        ),
        (
            "a take folder, on its own track",
            'pick({"Guitar",3},{"Guitar",4})',
            '{dest="sel",bypass=true,automation=false}',
            FLAT
            + 'local t=tr"Guitar" r.SetMediaTrackInfo_Value(t,"I_FREEMODE",2) local b=wav(t,"c.wav",6,8,0,"Take 2") r.SetMediaItemInfo_Value(b,"I_FIXEDLANE",1) r.UpdateTimeline() r.SetMediaTrackInfo_Value(t,"C_LANEPLAYS:1",1) r.UpdateTimeline() ',
        ),
    ]
    LOST = [
        (
            "a send of a further output",
            'pick({"Synth",1})',
            "{}",
            'r.CreateTrackSend(tr"Out 3-4",tr"Room")',
            "Room",
        ),
        ("further outputs that are left out", 'pick({"Synth",1})', "{outs=false}", "", "Out 3-4"),
        (
            "sends of only one of two tracks",
            'pick({"Guitar",1},{"Synth",1})',
            "{}",
            "",
            "Voice,Room",
        ),
        ("... a file for each", 'pick({"Guitar",1},{"Synth",1})', '{files="track"}', "", ""),
        (
            "... that is muted",
            'pick({"Synth",1})',
            "{}",
            'local x=r.CreateTrackSend(tr"Out 3-4",tr"Room") r.SetTrackSendInfo_Value(tr"Out 3-4",0,x,"B_MUTE",1)',
            "",
        ),
        ("one track with sends", G, "{}", "", ""),
    ]
    i, n = map(int, part.split("/"))
    with song_lab() as p:
        for c in CASES[i - 1 :: n]:
            p.lua('r.SNM_SetIntConfigVar("splitautoxfade",0) r.SNM_SetDoubleConfigVar("panlaw",1)')
            near = LINE if "automated" in c[0] or "automation" in c[0] else SAME
            l = same(p, T, *c, near)
            if "take folder" in c[0]:
                q = p.lua(
                    'local o={} for k=1,r.CountTrackMediaItems(tr"Guitar") do local x=it("Guitar",k) if r.GetMediaItemInfo_Value(x,"D_POSITION")>5.9 then o[#o+1]=("%d%d"):format(r.GetMediaItemInfo_Value(x,"I_FIXEDLANE"),r.GetMediaItemInfo_Value(x,"C_LANEPLAYS")) end end table.sort(o) return table.concat(o," ")'
                )
                T.check(
                    "... in the lane that plays, the other one stays silent", q == "00 11", (q, l)
                )
        for w, q, o, x, z in LOST[i - 1 :: n]:
            p.fresh(x)
            p.lua(q)
            f = p.lua(f'local a=go({o}) return a.." "..table.concat(BN.lost,",")', 60)
            T.check(f"{w}: it says what is missing", f == "true|nil " + z, f)
        if i == n:
            for what, x in (
                ("a track that plays another one", ""),
                (
                    "... in a stack with the instrument",
                    'r.SetTrackSendInfo_Value(tr"Notes",0,0,"B_MUTE",1) r.SetMediaTrackInfo_Value(tr"Synth","I_FOLDERDEPTH",1) r.SetMediaTrackInfo_Value(tr"Notes","I_FOLDERDEPTH",-1)',
                ),
            ):
                p.fresh(
                    'r.InsertTrackAtIndex(5,false) local t=r.GetTrack(0,5) r.GetSetMediaTrackInfo_String(t,"P_NAME","Notes",true) midi(t,1,3,"Notes") r.CreateTrackSend(t,tr"Synth") '
                    + x
                )
                p.lua('pick({"Notes",1},{"Guitar",1})')
                a, q = p.snap(), p.settings()
                clean(
                    p,
                    T,
                    what,
                    a,
                    q,
                    p.lua('return go{source="delete",files="track"}', 60),
                    "The notes of “Notes” play an instrument",
                )
    return T.end()


def options():
    T = Report("bounce options")
    ck = T.check
    with song_lab() as p:
        L = lambda c: p.lua(FACTS + c)
        d = p.r.dir

        def make(sel_, o="{}", extra="", name=""):
            p.fresh(extra)
            p.lua(sel_)
            f = p.lua(f"return go({o},[[{name}]])", 90)
            ck(f"{sel_} {o}: done", f == "true|nil", f)
            return p.lua("return list()").split("\n"), p.files()

        G = 'pick({"Guitar",1})'
        l, f = make(G)
        ck(
            "muted, a new track below in the stack, selected with its region",
            l[1:4]
            == [
                "Guitar/0[(m)1.000-3.000 3.000-5.000 6.000-8.000]",
                f"*Riff_bip/0[*{l[2].split('*')[-1]}",
                "Voice/-1[2.000-4.500]",
            ],
            l,
        )
        x = sound(f"{d}/Audio/{f[0]}")
        ck(
            "a tail is in the region, until it is silent",
            3 < float(l[2][:-1].split("-")[-1]) - 1 < 12
            and abs(x[2] - (float(l[2][:-1].split("-")[-1]) - 1)) < 0.002
            and loud(x, x[2] - 0.04) < 1e-4,
            (l[2], x[2]),
        )
        ck(
            "one file, its name, 24 bits, the rate of the project",
            f == ["Riff_bip.wav"] and x[3:] == (24, 48000),
            (f, x[2:]),
        )
        ck(
            "the new track: fader at 0, the sends, no plug-ins",
            L('return fact("Riff_bip").." "..r.TrackFX_GetCount(tr"Riff_bip")')
            == "1 0 1 0 0 Voice1>0/2 Room0.4>0/0 0",
            L('return fact("Riff_bip")'),
        )
        l, f = make(G, "{tail_region=false}")
        x = sound(f"{d}/Audio/{f[0]}")
        ck(
            "a tail in the file only: the region is as long as before",
            l[2] == "*Riff_bip/0[*1.000-3.000]" and x[2] > 3,
            (l[2], x[2]),
        )
        ck(
            "... and it does not click at its end",
            L(
                'return ("%.3f %.3f"):format(r.GetMediaItemInfo_Value(it("Riff_bip",1),"D_FADEINLEN"),r.GetMediaItemInfo_Value(it("Riff_bip",1),"D_FADEOUTLEN"))'
            )
            == "0.000 0.010",
        )
        l, f = make(G, "{tail=false}")
        x = sound(f"{d}/Audio/{f[0]}")
        ck("no tail", l[2] == "*Riff_bip/0[*1.000-3.000]" and abs(x[2] - 2) < 1e-3, (l[2], x[2]))
        l, f = make(G, '{source="leave",tail=false}')
        ck("left alone", l[1].startswith("Guitar/0[1.000-3.000 "), l[1])
        l, f = make(G, '{source="delete",tail=false}')
        ck("deleted", l[1] == "Guitar/0[3.000-5.000 6.000-8.000]", l[1])
        wet = x
        l, f = make(G, "{bypass=true,tail=false}", FLAT)
        dry = sound(f"{d}/Audio/{f[0]}")
        ck(
            "without effects: only the fader is in it",
            abs(loud(dry, 0.5, 1.5) - 0.3) < 0.01,
            loud(dry, 0.5, 1.5),
        )
        ck(
            "... and they are on again",
            L('return tostring(r.TrackFX_GetEnabled(tr"Guitar",0))') == "true",
        )
        l, f = make('pick({"Synth",1})', "{bypass=true,tail=false,outs=false}")
        ck("an instrument plays without its effects", loud(sound(f"{d}/Audio/{f[0]}")) > 0.01)
        l, f = make(
            'pick({"Synth",1})',
            "{bypass=true,tail=false,outs=false}",
            'r.TrackFX_AddByName(tr"Synth","JS:test/echo",false,-1000)',
        )
        ck(
            "... what stands before the instrument stays on, automation of the switch does not count",
            loud(sound(f"{d}/Audio/{f[0]}")) > 0.01,
        )
        l, f = make(
            G,
            "{bypass=true,tail=false}",
            FLAT
            + 'local t=tr"Guitar" local e=r.GetFXEnvelope(t,0,r.TrackFX_GetParamFromIdent(t,0,":bypass"),true) r.InsertEnvelopePoint(e,0,0,1,0,false,true) r.GetSetEnvelopeInfo_String(e,"ACTIVE","1",true) ',
        )
        ck(
            "automation does not switch an effect on again",
            differ(sound(f"{d}/Audio/{f[0]}"), dry)[0] < SAME,
            differ(sound(f"{d}/Audio/{f[0]}"), dry),
        )
        # the bounce switches this automation off while it renders
        x = L(
            'local t=tr"Guitar" local e=r.GetFXEnvelope(t,0,r.TrackFX_GetParamFromIdent(t,0,":bypass"),false) return select(2,r.GetSetEnvelopeInfo_String(e,"ACTIVE","",false)).." "..r.CountEnvelopePoints(e)'
        )
        ck("... the automation of the switch works again afterwards", x.startswith("1 "), x)
        # A region with a solo of its own (-1) silences all others (1). The bounce mutes those that it
        # does not need for a moment, which takes both away
        MUTES = 'local o={} for _,n in ipairs{"Guitar","Voice"} do for i=1,r.CountTrackMediaItems(tr(n)) do local x=it(n,i) o[#o+1]=("%d/%d"):format(r.GetMediaItemInfo_Value(x,"C_MUTE_SOLO"),r.GetMediaItemInfo_Value(x,"B_MUTE_ACTUAL")) end end return table.concat(o," ")'
        SOLO = "r.Main_OnCommand(41559,0) "  # Item properties: Solo
        for what, soloed, w in (
            ("one region", '{"Guitar",2}', "1/0 -1/0 1/0 1/0"),
            ("two regions, one is bounced", '{"Guitar",2},{"Guitar",3}', "1/0 -1/0 -1/0 1/0"),
        ):
            p.fresh(f"pick({soloed}) " + SOLO)
            L('pick({"Guitar",2})')
            a = L(MUTES)
            f = p.lua('return go({source="leave",tail=false})', 60)
            b = L(MUTES)
            ck(
                f"solo of {what}: as before",
                f == "true|nil" and (a, b) == (w, w),
                (f, a, b),
            )
        l, f = make(G, "{automation=false}")
        ck(
            "fader and automation go to the new track instead",
            L('return fact("Riff_bip")') == L('return fact("Guitar")'),
            (L('return fact("Riff_bip")'), L('return fact("Guitar")')),
        )
        LOUD = 'r.SetMediaTrackInfo_Value(tr"Guitar","D_VOL",8) ' + FLAT
        for o, w, x_ in (
            ("over", (0.999, 1), LOUD),
            ("on", (0.999, 1), LOUD),
            ("off", (0.999, 1.001), LOUD),
            ("over", (0.1, 0.9), FLAT),
            ("on", (0.999, 1), FLAT),
            ("off", (0.1, 0.9), FLAT),
        ):
            l, f = make(G, f'{{normalize="{o}",tail=false}}', x_)
            x = sound(f"{d}/Audio/{f[0]}")
            n = sum(1 for v in x[0] if abs(v) >= FULL - 600)
            ck(
                f"level {o}, {'too loud' if x_ == LOUD else 'soft'}: {w}",
                w[0] <= loud(x) <= w[1] and (n > 1000) == (o == "off" and x_ == LOUD),
                (loud(x), n),
            )
        _, f = make('pick({"Synth",1})', "{outs=true,tail=false}")
        A = sound(f"{d}/Audio/{f[0]}")
        _, f = make('pick({"Synth",1})', "{outs=false,tail=false}")
        B_ = sound(f"{d}/Audio/{f[0]}")
        ck("further outputs: with or without", differ(A, B_)[0] > 0.01, differ(A, B_))
        # files
        l, f = make('pick({"Guitar",1},{"Guitar",3},{"Synth",2})', '{files="one",tail=false}')
        ck(
            "one file for all: below the last track, as long as all together",
            [x for x in l if "_bip" in x] == ["*Riff_bip/0[*1.000-8.000]"]
            and l[4].startswith("*Riff_bip")
            and f == ["Riff_bip.wav"],
            (l, f),
        )
        l, f = make('pick({"Guitar",1},{"Guitar",3},{"Synth",2})', '{files="track",tail=false}')
        ck(
            "a file for each track, all as long as all together",
            [x for x in l if "_bip" in x]
            == ["*Riff_bip_Guitar/0[*1.000-8.000]", "*Riff_bip_Synth/0[*1.000-8.000]"]
            and f == ["Riff_bip_Guitar.wav", "Riff_bip_Synth.wav"],
            (l, f),
        )
        l, f = make('pick({"Guitar",1},{"Guitar",3},{"Synth",2})', '{files="region",tail=false}')
        ck(
            "a file for each region, on one track for each track",
            [x for x in l if "_bip" in x]
            == ["*Riff_bip_Guitar/0[*1.000-3.000 *6.000-8.000]", "*Riff_bip_Synth/0[*4.000-6.000]"]
            and f == ["Riff_bip_Guitar_1.wav", "Riff_bip_Guitar_2.wav", "Riff_bip_Synth.wav"],
            (l, f),
        )
        # the selected track
        l, f = make(G, '{dest="sel",tail=false,source="leave"}')
        ck(
            "on its own track it takes the place of the region",
            l[1] == "*Guitar/0[*1.000-3.000 3.000-5.000 6.000-8.000]" and len(l) == 7,
            l,
        )
        l, f = make(G + ' r.SetOnlyTrackSelected(tr"Last")', '{dest="sel",tail=false}')
        ck(
            "on another track",
            l[1].startswith("Guitar/0[(m)1.000")
            and l[6] == "*Last/0[*1.000-3.000 5.000-7.000]"
            and len(l) == 7,
            l,
        )
        l, f = make(
            'pick({"Guitar",1},{"Guitar",2},{"Voice",1})', '{dest="sel",files="track",tail=false}'
        )
        ck(
            "each on its own track",
            l[1] == "*Guitar/0[*1.000-5.000 6.000-8.000]" and l[2] == "*Voice/-1[*1.000-5.000]",
            l,
        )
        l, f = make('pick({"Synth",1})', '{dest="sel",tail=false}')
        ck(
            "never on a track with an instrument: a new one",
            l[4] == "*Chords_bip/0[*1.000-3.000]",
            l,
        )
        rd = lambda s: p.lua(
            f'r.SetExtState("ReaPertino","bounce_regions",[[{s}]],false) local o=BN.read() local q={{}} for k,v in pairs(o) do if v~=BN.normal()[k] then q[#q+1]=k.."="..tostring(v) end end table.sort(q) BN.write(o) return table.concat(q," ").."|"..r.GetExtState("ReaPertino","bounce_regions")'
        )
        for s, w in (
            ("", "|"),
            (
                "dest=sel;tail=0;normalize=on",
                "dest=sel normalize=on tail=false|dest=sel;normalize=on;tail=0",
            ),
            ("dest=moon;files=7;nonsense=1;source=;normalize=loud", "|"),
        ):
            ck(f"remembered: {s}", rd(s) == w, rd(s))
    return T.end()


def marquee():
    T = Report("bounce marquee")
    RZ = 'for _,x in ipairs{%s} do r.GetSetMediaTrackInfo_String(tr(x[1]),"P_RAZOREDITS",x[2].." "..x[3]..\' ""\',true) end '
    with song_lab() as p:
        ck = T.check
        two = "r.SelectAllMediaItems(0,false) " + RZ % '{"Guitar",2,4},{"Voice",2,4}'
        l = same(
            p,
            T,
            "the middle of regions",
            RZ % '{"Guitar",2.013,3.7},{"Synth",1.95,3.7}',
            '{files="track"}',
            FLAT,
        )
        t = l.split("\n")
        ck(
            "cut at the marquee, only inside it is muted",
            t[1] == "Guitar/0[1.000-2.013 (m)2.013-3.000 (m)3.000-3.700 3.700-5.000 6.000-8.000]",
            t[1],
        )
        ck(
            "... and the marquee is gone",
            p.lua(
                'for i=1,r.CountTracks(0) do if select(2,r.GetSetMediaTrackInfo_String(T(i),"P_RAZOREDITS","",false))~="" then return "there" end end return ""'
            )
            == "",
        )
        same(
            p,
            T,
            "two parts of one region, deleted",
            'r.GetSetMediaTrackInfo_String(tr"Guitar","P_RAZOREDITS",\'1.2 1.5 "",2.2 2.6 ""\',true)',
            '{files="region",source="delete"}',
            FLAT,
            SAME,
            0,
            5,
        )
        for o, w in (
            ('{source="leave"}', "Guitar/0[1.000-3.000 3.000-5.000 6.000-8.000]"),
            ('{source="leave",files="region"}', "Guitar/0[1.000-3.000 3.000-5.000 6.000-8.000]"),
        ):
            p.fresh()
            p.lua(two)
            a = p.snap()
            f = p.lua(f"return go({o})", 90)
            l = p.lua("return list()").split("\n")
            b = p.snap()
            q = [x for x in diff(a, b, most=99) if x.startswith("track 2:")]
            ck(
                f"left alone {o}: the regions are not cut",
                f == "true|nil" and l[1] == w and not q,
                (f, l[1], q),
            )
        # a shifted sound begins anew behind a cut, and the two waves do not fit
        only = 'for i=0,r.CountTracks(0)-1 do if r.GetTrack(0,i)~=tr"Guitar" then r.SetMediaTrackInfo_Value(r.GetTrack(0,i),"B_MUTE",1) end end r.SetMediaTrackInfo_Value(tr"Stack","B_MUTE",0) '
        riff = 'local x=r.GetTrackMediaItem(tr"Guitar",0) local k=r.GetActiveTake(x) '
        transposed = riff + 'r.SetMediaItemTakeInfo_Value(k,"D_PITCH",3) '
        envelope = (
            riff
            + 'r.SelectAllMediaItems(0,false) r.SetMediaItemSelected(x,true) r.Main_OnCommand(41612,0) local e=r.GetTakeEnvelopeByName(k,"Pitch") for i=0,2,2 do r.InsertEnvelopePoint(e,i,3,0,0,false,true) end r.Envelope_SortPoints(e) '
        )

        def roughness(x, at):
            """the sharpest bend of the wave around this second"""
            i = int(at * 48000)
            v = x[0][i - 500 : i + 500]
            return max(abs(a - 2 * b + c) for a, b, c in zip(v, v[1:], v[2:]))

        for what, shifted in (("transposed", transposed), ("transposed by an envelope", envelope)):
            p.fresh(FLAT + DRY + only + shifted)
            x = p.mix()
            p.lua("r.SelectAllMediaItems(0,false) " + RZ % '{"Guitar",1.6031,2.4}')
            f = p.lua("return go({})", 60)
            y = p.mix()
            v = [(roughness(x, t), roughness(y, t)) for t in (1.6031, 2.4)]
            ck(
                f"cut within a region that is {what}: no click",
                f == "true|nil" and all(b < 10 * a for a, b in v),
                (f, v),
            )
        p.fresh()
        p.lua('pick({"Last",1}) ' + RZ % '{"Guitar",0,2}')
        p.lua("return go{tail=false}", 60)
        l = p.lua("return list()").split("\n")
        ck(
            "a marquee counts before selected regions, all of it",
            l[2] == "*Riff_bip/0[*0.000-2.000]" and "(m)" not in l[-1],
            l,
        )
        p.fresh()
        p.lua('pick({"Last",1})')
        e = p.lua(
            'local e=r.GetTrackEnvelopeByName(tr"Guitar","Volume") local _,g=r.GetSetEnvelopeInfo_String(e,"GUID","",false) r.GetSetMediaTrackInfo_String(tr"Guitar","P_RAZOREDITS",("1 2 %q"):format(g),true) local s=BN.look() return BN.name(s)'
        )
        ck("a marquee on automation only is none", e == "End_bip", e)
        p.fresh()
        ck(
            "an empty marquee says so",
            p.lua(RZ % '{"Guitar",10,11}' + "return tostring(select(2,BN.look()))")
            == "There is no region in the marquee",
        )
        # take folder: only the lane that plays
        p.fresh(
            'local t=tr"Last" r.SetMediaTrackInfo_Value(t,"I_FREEMODE",2) local a=it("Last",1) local b=wav(t,"a.wav",5,7,0,"Take 2") r.SetMediaItemInfo_Value(b,"I_FIXEDLANE",1) r.UpdateTimeline() r.SetMediaTrackInfo_Value(t,"C_LANEPLAYS:0",1) r.UpdateTimeline()'
        )
        n = p.lua(
            'r.SelectAllMediaItems(0,false) for i=1,2 do r.SetMediaItemSelected(it("Last",i),true) end local s,why=BN.look() return s and s.n.." "..BN.name(s) or why'
        )
        ck("a take folder: the lane that plays", n == "1 End_bip", n)
    return T.end()


def places():
    T = Report("bounce places")
    ck = T.check
    with song_lab() as p:

        def make(names, extra="", o="{}"):
            p.fresh(
                'for _,n in ipairs{"Stack","Out 3-4","Room"} do wav(tr(n),"b.wav",1,2,0,n) end '
                + extra
            )
            p.lua(
                "r.SelectAllMediaItems(0,false) r.Main_OnCommand(40297,0) for _,n in ipairs{%s} do r.SetMediaItemSelected(it(n,1),true) end"
                % ",".join(json.dumps(n) for n in names)
            )
            f = p.lua('return go(%s,"New")' % o.replace("{", "{tail=false,", 1), 90)
            return (
                f,
                [x.split("[")[0].strip("*") for x in p.lua("return list()").split("\n")],
                p.lua(
                    'local t=r.GetParentTrack(tr"New") return t and select(2,r.GetTrackName(t)) or ""'
                ),
            )

        NEST = 'r.SetMediaTrackInfo_Value(tr"Synth","I_FOLDERDEPTH",1) r.SetMediaTrackInfo_Value(tr"Out 3-4","I_FOLDERDEPTH",1) r.SetMediaTrackInfo_Value(tr"Room","I_FOLDERDEPTH",-2) r.SetTrackSendInfo_Value(tr"Synth",0,0,"B_MUTE",1)'
        for what, n, x, w, par in (
            (
                "in a stack",
                ["Guitar"],
                "",
                [
                    "Stack/1",
                    "Guitar/0",
                    "New/0",
                    "Voice/-1",
                    "Synth/0",
                    "Out 3-4/0",
                    "Room/0",
                    "Last/0",
                ],
                "Stack",
            ),
            (
                "the last one of a stack",
                ["Voice"],
                "",
                [
                    "Stack/1",
                    "Guitar/0",
                    "Voice/0",
                    "New/-1",
                    "Synth/0",
                    "Out 3-4/0",
                    "Room/0",
                    "Last/0",
                ],
                "Stack",
            ),
            (
                "a stack itself: below all of it",
                ["Stack"],
                "",
                [
                    "Stack/1",
                    "Guitar/0",
                    "Voice/-1",
                    "New/0",
                    "Synth/0",
                    "Out 3-4/0",
                    "Room/0",
                    "Last/0",
                ],
                "",
            ),
            (
                "the last track",
                ["Last"],
                "",
                [
                    "Stack/1",
                    "Guitar/0",
                    "Voice/-1",
                    "Synth/0",
                    "Out 3-4/0",
                    "Room/0",
                    "Last/0",
                    "New/0",
                ],
                "",
            ),
            (
                "two of one stack",
                ["Guitar", "Voice"],
                "",
                [
                    "Stack/1",
                    "Guitar/0",
                    "Voice/0",
                    "New/-1",
                    "Synth/0",
                    "Out 3-4/0",
                    "Room/0",
                    "Last/0",
                ],
                "Stack",
            ),
            (
                "one inside, one outside",
                ["Guitar", "Synth"],
                "",
                [
                    "Stack/1",
                    "Guitar/0",
                    "Voice/-1",
                    "Synth/0",
                    "New/0",
                    "Out 3-4/0",
                    "Room/0",
                    "Last/0",
                ],
                "",
            ),
            (
                "outside first, then a stack",
                ["Stack", "Guitar"],
                "",
                [
                    "Stack/1",
                    "Guitar/0",
                    "Voice/-1",
                    "New/0",
                    "Synth/0",
                    "Out 3-4/0",
                    "Room/0",
                    "Last/0",
                ],
                "",
            ),
            (
                "a stack in a stack that ends with it",
                ["Out 3-4"],
                NEST,
                [
                    "Stack/1",
                    "Guitar/0",
                    "Voice/-1",
                    "Synth/1",
                    "Out 3-4/1",
                    "Room/-1",
                    "New/-1",
                    "Last/0",
                ],
                "Synth",
            ),
            (
                "the last one of two stacks",
                ["Room"],
                NEST,
                [
                    "Stack/1",
                    "Guitar/0",
                    "Voice/-1",
                    "Synth/1",
                    "Out 3-4/1",
                    "Room/0",
                    "New/-2",
                    "Last/0",
                ],
                "Out 3-4",
            ),
            (
                "the outer one",
                ["Synth"],
                NEST,
                [
                    "Stack/1",
                    "Guitar/0",
                    "Voice/-1",
                    "Synth/1",
                    "Out 3-4/1",
                    "Room/-2",
                    "New/0",
                    "Last/0",
                ],
                "",
            ),
            (
                "a closed stack",
                ["Stack"],
                'r.SetMediaTrackInfo_Value(tr"Stack","I_FOLDERCOMPACT",2)',
                [
                    "Stack/1",
                    "Guitar/0",
                    "Voice/-1",
                    "New/0",
                    "Synth/0",
                    "Out 3-4/0",
                    "Room/0",
                    "Last/0",
                ],
                "",
            ),
        ):
            f, l, g = make(n, x)
            ck(f"{what}", f == "true|nil" and l == w and g == par, (f, l, g))
            p.undo()
        q = lambda: p.lua(FACTS + 'return fact("New")')
        make(["Guitar", "Voice"])
        ck("sends that only one of them has are not taken over", q() == "1 0 1 0 0", q())
        make(
            ["Guitar", "Voice"],
            'for _,n in ipairs{"Guitar","Voice"} do r.SetMediaTrackInfo_Value(tr(n),"B_MAINSEND",0) local x=r.CreateTrackSend(tr(n),tr"Last") for k,v in pairs{D_VOL=.7,D_PAN=0,I_SENDMODE=0,I_AUTOMODE=-1} do r.SetTrackSendInfo_Value(tr(n),0,x,k,v) end end',
        )
        ck("those that both have are: a bus", q() == "1 0 0 0 0 Last0.7>0/0", q())
        f, l, g = make(
            ["Guitar"],
            'r.SetMediaTrackInfo_Value(tr"Guitar","B_MUTE",1) r.SetMediaTrackInfo_Value(tr"Stack","B_MUTE",1) r.SetMediaTrackInfo_Value(tr"Last","I_SOLO",2)',
        )
        ck(
            "a muted track in a muted stack, another one solo: it is heard",
            f == "true|nil" and loud(sound(f"{p.r.dir}/Audio/New.wav")) > 0.05,
            f,
        )
        ck(
            "... and all of that is as before",
            p.lua(
                FACTS
                + 'return fact("Guitar"):sub(-60).."|"..tostring(r.GetMediaTrackInfo_Value(tr"Guitar","B_MUTE")+r.GetMediaTrackInfo_Value(tr"Stack","B_MUTE")).."|"..r.GetMediaTrackInfo_Value(tr"Last","I_SOLO")'
            ).endswith("|2.0|2.0"),
        )
    return T.end()


def files_():
    T = Report("bounce files")
    ck = T.check
    with song_lab() as p:
        d = p.r.dir + "/Audio"
        p.fresh()
        p.lua('pick({"Guitar",1})')
        for i in range(3):
            f = p.lua(
                'pick({"Guitar",1}) r.SetMediaItemInfo_Value(it("Guitar",1),"B_MUTE",0) return go({tail=false},"Take")',
                60,
            )
            ck(f"the same name, time {i + 1}", f == "true|nil", f)
        ck(
            "each has a file of its own",
            p.files() == ["Take.wav", "Take_2.wav", "Take_3.wav"],
            p.files(),
        )
        os.makedirs(d, exist_ok=True)
        for n, w in (
            ('My Vox: "loud" / 50% $track', "My Vox_ _loud_ _ 50% _track.wav"),
            ("Ünï cödé 日本", "Ünï cödé 日本.wav"),
            ("v1.2", "v1.2.wav"),
            ("...", "Bounce.wav"),
            ("CON", "Bounce CON.wav"),
            ("  ", "Riff_bip.wav"),
            ("ä" * 200, "ä" * 60 + ".wav"),
            ("x.wav", "x.wav"),
        ):
            shutil.rmtree(d, ignore_errors=True)
            f = p.lua(
                f'r.SetMediaItemInfo_Value(it("Guitar",1),"B_MUTE",0) pick({{"Guitar",1}}) return go({{}},{json.dumps(n, ensure_ascii=False)})',
                60,
            )
            ck(f"named {n[:30]}", f == "true|nil" and p.files() == [w], (f, p.files()))
        t = p.lua(
            'return select(2,r.GetSetMediaItemTakeInfo_String(r.GetActiveTake(r.GetSelectedMediaItem(0,0)),"P_NAME","",false)).."|"..select(2,r.GetTrackName(r.GetSelectedTrack(0,0)))'
        )
        ck("region and track have the name as it was typed", t == "x.wav|x.wav", t)
        # REAPER writes "Vocal.wav" for the name "Vocal.wav" and would ask whether to replace the old one
        MINE = b"somebody else's"
        LINK = "/nonexistent/on another drive.wav"
        for o in ("{tail=false}", "{}"):
            for n in ("Vocal.wav", "Vocal.WAV"):
                p.fresh()
                os.makedirs(d, exist_ok=True)
                with open(d + "/Vocal.wav", "wb") as f_:
                    f_.write(MINE)
                f = p.lua(f'pick({{"Guitar",1}}) return go({o},"{n}")', 60)
                ck(
                    f"typed with its ending, {n} {o}: the old file stays",
                    f == "true|nil"
                    and p.files() == ["Vocal.wav", "Vocal_2.wav"]
                    and open(d + "/Vocal.wav", "rb").read() == MINE,
                    (f, p.files()),
                )
            p.fresh()
            os.makedirs(d, exist_ok=True)
            os.symlink(LINK, d + "/Take.wav")
            f = p.lua(f'pick({{"Guitar",1}}) return go({o},"Take")', 60)
            ck(
                f"a link to a drive that is away, {o}: it stays",
                f == "true|nil"
                and os.path.islink(d + "/Take.wav")
                and os.path.exists(d + "/Take_2.wav"),
                (f, p.files()),
            )
        p.fresh(DRY)  # with the echo it would render twice and look for a name again
        f = p.lua(
            f"""local RUN=r.Main_OnCommand r.Main_OnCommand=function(i,f) RUN(i,f) if i==42230 then local h=io.open("{d}/Late.wav","wb") h:write("{MINE.decode()}") h:close() end end
            pick({{"Guitar",1}}) local a=go({{}},"Late") r.Main_OnCommand=RUN return a""",
            60,
        )
        ck(
            "another program writes a file of this name while REAPER renders: it stays",
            f == "true|nil" and open(d + "/Late.wav", "rb").read() == MINE,
            (f, p.files()),
        )
        p.fresh('r.GetSetProjectInfo(0,"PROJECT_SRATE_USE",0,true)')
        f = p.lua(
            'local _,rate=r.GetAudioDeviceInfo("SRATE","") pick({"Guitar",1},{"Guitar",2},{"Guitar",3}) return go({files="region"},"Rate").." "..rate',
            60,
        )
        rates = [sound(d + "/" + x)[4] for x in p.files()]
        ck(
            "a project without a sample rate: all files have that of the device",
            f == "true|nil 48000" and rates == [48000] * 3,
            (f, rates),
        )
        for n, w in (
            ("Riff.wav", "Riff_bip"),
            ("Take 3.5", "Take 3.5_bip"),
            ("song.MP3", "song_bip"),
            ("", "Guitar_bip"),
        ):
            q = p.lua(
                f'pick({{"Guitar",1}}) r.SetMediaItemInfo_Value(it("Guitar",1),"B_MUTE",0) r.GetSetMediaItemTakeInfo_String(r.GetActiveTake(it("Guitar",1)),"P_NAME","{n}",true) return BN.name((BN.look()))'
            )
            ck(f"the name of {n or 'a region without one'}", q == w, q)
        for what, path in (
            ("a folder with an odd name", p.r.dir + "/Größe & [b] 100% #1"),
            ("a folder of its own for the recordings", "Audio/deeper/x"),
        ):
            p.fresh()
            p.lua(
                f'r.GetSetProjectInfo_String(0,"RECORD_PATH",[=[{path}]=],true) pick({{"Guitar",1}})'
            )
            f = p.lua(
                'return go({tail=false},"In there").." "..r.GetMediaSourceFileName(r.GetMediaItemTake_Source(r.GetActiveTake(r.GetSelectedMediaItem(0,0))),"")',
                60,
            )
            w = os.path.join(p.r.dir, path) + "/In there.wav"
            ck(what, f == "true|nil " + w and os.path.exists(w), (f, w))
        p.lua("r.Main_OnCommand(41929,0) r.Main_OnCommand(40859,0)")
        q = p.lua(
            'local t=add("Guitar",0,{}) wav(t,"a.wav",1,3,0,"New") pick({"Guitar",1}) return r.GetProjectPathEx(0,"").."|"..go({tail=false},"Unsaved").." "..r.GetMediaSourceFileName(r.GetMediaItemTake_Source(r.GetActiveTake(r.GetSelectedMediaItem(0,0))),"")',
            60,
        )
        d_, f = q.split("|", 1)
        ck(
            "a project that was never saved",
            f == f"true|nil {d_}/Unsaved.wav" and d_.startswith(p.r.dir),
            q,
        )
        p.load("song")
        p.fresh()
        p.lua('pick({"Guitar",1}) CN=r.CalculateNormalization')
        p.lua('return go({},"Long")', 60)
        x = open(d + "/Long.wav", "rb").read()
        ck(
            "a file that was shortened is a proper one",
            x[:4] == b"RIFF"
            and struct.unpack("<I", x[4:8])[0] == len(x) - 8
            and wave.open(d + "/Long.wav").getnframes() * 6 == len(x[x.index(b"data") + 8 :]),
            len(x),
        )
    return T.end()


def safe():
    T = Report("bounce safe")
    ck = T.check
    with song_lab() as p:
        L = p.lua
        SEL = 'r.Undo_OnStateChangeEx2(0,"sel",-1,-1) '
        REDO = 'r.Undo_BeginBlock2(0) r.AddProjectMarker2(0,false,99,0,"redo",77,0) r.Undo_EndBlock2(0,"redo",8) r.Undo_DoUndo2(0) '

        def refuse(what, sel_, why, o="{}", extra="", mark=True):
            p.fresh(extra)
            L(sel_ + " " + (SEL + REDO if mark else ""))
            a, q = p.snap(), p.settings()
            f = L(f"return go({o})", 90)
            clean(p, T, what, a, q, f, why)

        G = 'pick({"Guitar",1})'
        refuse("nothing is selected", "r.SelectAllMediaItems(0,false)", "Select a region first.")
        refuse(
            "a locked region",
            G,
            "The region is locked.",
            extra='r.SetMediaItemInfo_Value(it("Guitar",1),"C_LOCK",1)',
        )
        refuse(
            "a muted region",
            G,
            "The region is muted.",
            extra='r.SetMediaItemInfo_Value(it("Guitar",1),"B_MUTE",1)',
        )
        refuse(
            "silence",
            G,
            "The bounce would be silent. Nothing was changed.",
            extra='r.SetMediaTrackInfo_Value(tr"Guitar","D_VOL",0)',
        )
        L("RM=r.Main_OnCommand")
        fail = lambda what, code, why, o="{}", s=G, mark=True: (
            L(code),
            refuse(what, s, why, o, mark=mark),
            L("r.Main_OnCommand=RM"),
        )
        fail(
            "REAPER writes no file",
            "r.Main_OnCommand=function(i,f) if i~=42230 then return RM(i,f) end end",
            "The bounce was stopped. Nothing was changed.",
        )
        SHORT = "N=0 r.Main_OnCommand=function(i,f) if i~=42230 then return RM(i,f) end N=N+1 if N==%d then local a,b=r.GetSet_LoopTimeRange2(0,false,false,0,0,false) r.GetSet_LoopTimeRange2(0,true,false,a,b-.5,false) RM(i,f) r.GetSet_LoopTimeRange2(0,true,false,a,b,false) else return RM(i,f) end end"
        fail("a file that is too short", SHORT % 1, "The bounce was stopped. Nothing was changed.")
        fail(
            "... the third one of four: the others go as well",
            SHORT % 3,
            "The bounce was stopped. Nothing was changed.",
            '{files="region"}',
            'pick({"Guitar",1},{"Guitar",2},{"Guitar",3},{"Voice",1})',
        )
        fail(
            "... of parts of regions",
            SHORT % 2,
            "The bounce was stopped. Nothing was changed.",
            '{files="region"}',
            'r.SelectAllMediaItems(0,false) r.GetSetMediaTrackInfo_String(tr"Guitar","P_RAZOREDITS",\'1.2 1.5 "",2.2 3.6 ""\',true)',
        )
        fail(
            "... the marquee is not in the history",
            SHORT % 2,
            "The bounce was stopped. Nothing was changed.",
            '{files="region"}',
            'r.SelectAllMediaItems(0,false) r.Undo_OnStateChangeEx2(0,"before",-1,-1) r.GetSetMediaTrackInfo_String(tr"Guitar","P_RAZOREDITS",\'1.2 1.5 "",2.2 3.6 ""\',true)',
            mark=False,
        )
        BY = '{files="region",bypass=true}'
        RZ = 'r.SelectAllMediaItems(0,false) r.GetSetMediaTrackInfo_String(tr"Guitar","P_RAZOREDITS",\'1.2 1.5 "",2.2 3.6 ""\',true)'
        fail(
            "... with the effects switched off",
            SHORT % 2,
            "The bounce was stopped. Nothing was changed.",
            BY,
            RZ,
        )
        refuse(
            "silence, with the effects switched off",
            G,
            "The bounce would be silent. Nothing was changed.",
            "{bypass=true}",
            'r.SetMediaTrackInfo_Value(tr"Guitar","D_VOL",0)',
        )
        old = L(
            'local a=r.SNM_GetIntConfigVar("autosaveonrender2",-1) r.SNM_SetIntConfigVar("autosaveonrender2",1) return a'
        )
        refuse(
            "silence, REAPER saves a project beside each file",
            G,
            "The bounce would be silent. Nothing was changed.",
            extra='r.SetMediaTrackInfo_Value(tr"Guitar","D_VOL",0)',
        )
        p.fresh()
        L(G)
        f = L("return go({})", 60)
        ck(
            "... only the file is left",
            f == "true|nil" and p.files() == ["Riff_bip.wav"],
            (f, p.files()),
        )
        L(f'r.SNM_SetIntConfigVar("autosaveonrender2",{old})')
        fail(
            "an error while it renders",
            'r.Main_OnCommand=function(i,f) if i==42230 then error("bang") end return RM(i,f) end',
            "The regions could not be bounced. Nothing was changed.",
        )
        L("AT=r.AddTakeToMediaItem")
        L('r.AddTakeToMediaItem=function() error("bang") end')
        p.fresh()
        L(G)
        a, q = p.snap(), p.settings()
        f = L("return go({})", 90)
        L("r.AddTakeToMediaItem=AT")
        b = p.snap()
        ck(
            "an error at the very end: taken back",
            f.startswith("false|The regions could not be bounced. Nothing was changed.")
            and not diff(a, b)
            and p.settings() == q
            and p.files() == [],
            (f, diff(a, b), p.files()),
        )
        L("AM=r.AddMediaItemToTrack")
        L('r.AddMediaItemToTrack=function() error("bang") end')
        p.fresh()
        L(
            G
            + ' r.Undo_BeginBlock2(0) r.AddProjectMarker2(0,false,99,0,"mine",77,0) r.Undo_EndBlock2(0,"mine",8)'
        )
        a = p.snap()
        f = L('return go{dest="sel"}', 90)
        L("r.AddMediaItemToTrack=AM")
        b = p.snap()
        ck(
            "an error before anything was changed: what the user did before is not undone",
            f.startswith("false|") and not diff(a, b) and not diff(a, b, "undo"),
            (f, diff(a, b), b["undo"]),
        )
        closed = p.r.dir + "/closed"
        os.makedirs(closed, exist_ok=True)
        os.chmod(closed, 0o555)
        for what, path in (("not writable", closed), ("cannot be made", closed + "/deeper")):
            refuse(
                f"the folder for the file is {what}",
                G,
                "No file can be written into the recording folder of the project. Nothing was changed.",
                extra=f'r.GetSetProjectInfo_String(0,"RECORD_PATH","{path}",true)',
            )
        # while it plays, another speed
        p.fresh()
        L(G)
        f = L("return go({tail=false})", 60)
        silent = sound(p.r.dir + "/Audio/Riff_bip.wav")
        ck("while nothing plays", f == "true|nil", f)
        p.fresh()
        # REAPER stops by itself when it renders. We have to do it before we change anything
        L(
            "STATE=nil r.Main_OnCommand=function(i,f) if i==42230 then STATE=r.GetPlayState() end return RM(i,f) end"
        )
        L(G + " r.SetEditCurPos2(0,2,false,false) r.OnPlayButton()")
        time.sleep(0.5)
        playing = L("return r.GetPlayState()")
        f = L('return go({tail=false}).." "..STATE.." "..r.GetPlayState()', 60)
        L("r.Main_OnCommand=RM")
        ck("while it plays: it stops first", (playing, f) == ("1", "true|nil 0 0"), (playing, f))
        x = sound(p.r.dir + "/Audio/Riff_bip.wav")
        ck("... the sound is the same", differ(x, silent)[0] < SAME, differ(x, silent))
        x = []
        for v in (1, 1.5):
            p.fresh()
            L(f"{G} r.CSurf_OnPlayRateChange({v})")
            f = L('return go({tail=false}).." "..r.Master_GetPlayRate(0)', 60)
            x.append(sound(p.r.dir + "/Audio/Riff_bip.wav"))
            ck(f"with the song at speed {v}", f == f"true|nil {float(v)}", f)
        ck(
            "... the sound is the same",
            x[0][2] == x[1][2] and differ(*x)[0] < SAME,
            (x[0][2], x[1][2], differ(*x)),
        )
        L("r.CSurf_OnPlayRateChange(1)")
        time.sleep(2)  # REAPER writes its step for that a moment later
        # the real Cancel button of REAPER, with its question whether to keep the file
        for keep in ("Yes", "No"):
            p.fresh(
                'for i=1,14 do r.TrackFX_AddByName(tr"Guitar","ReaXcomp",false,-1) end r.SetMediaItemInfo_Value(it("Guitar",3),"D_LENGTH",2500) r.SetMediaItemInfo_Value(it("Guitar",3),"B_LOOPSRC",1)'
            )
            L('pick({"Guitar",3}) ' + SEL + REDO)
            a, q = p.snap(), p.settings()
            res = []
            th = threading.Thread(target=lambda: res.append(L("return go({})", 60)))
            th.start()
            ok = wait(lambda: "Rendering to file" in p.r.windows(), 15)
            time.sleep(1)
            p.r.xkey("focus:Rendering to file", "Escape")
            if wait(lambda: "Render Incomplete" in p.r.windows() or res, 8) and not res:
                p.r.xkey(
                    "focus:REAPER Render Incomplete",
                    *(["Return"] if keep == "Yes" else ["Tab", "Return"]),
                )
            th.join(20)
            clean(
                p,
                T,
                f"Cancel while it renders, keep the file: {keep}",
                a,
                q,
                res[0] if res else "no answer",
                "The bounce was stopped. Nothing was changed.",
            )
    return T.end()


TITLE = "Bounce Regions in Place"
FINDB = 'local function find(t) local n,o=0,nil local function look(h) while h and not o and n<9999 do n=n+1 if select(2,r.BR_Win32_GetWindowText(h))==t then o=h return end local c=r.BR_Win32_GetWindow(h,5) if c then look(c) end h=r.BR_Win32_GetWindow(h,2) end end look(r.BR_Win32_GetWindow(r.GetMainHwnd(),0)) return o end local ids=function(n) return r.NamedCommandLookup("_RSREAPERTINO_"..n) end '


class Dialog:
    """the window in a real installation, with the song. Places in points from its upper left corner"""

    AT = dict(
        name=(250, 56),
        new=(150, 88),
        sel=(270, 88),
        files=(250, 116),
        leave=(150, 146),
        mute=(216, 146),
        delete=(284, 146),
        outs=(200, 174),
        bypass=(200, 194),
        tail=(200, 214),
        region=(200, 234),
        automation=(200, 254),
        normalize=(250, 284),
        restore=(78, 334),
        cancel=(262, 334),
        ok=(346, 334),
    )
    BOX = dict(outs=174, bypass=194, tail=214, region=234, automation=254)

    def __init__(s, r, T, scale=1, song=True):
        s.r, s.T, s.k = r, T, scale
        r.close_about()
        for n, q, z in (("a", 220, 4), ("b", 330, 4), ("c", 523, 4)):
            tone(f"{r.dir}/{n}.wav", q, z)
        s.p = Song(r)
        s.p.n = 0
        s.K = Keys(r.d, r)
        s.K.numlock()
        if VERSION >= 7030:
            s.L('if ts(ids"INSPECTOR")==1 then run"INSPECTOR" end ')
            time.sleep(1)  # before, REAPER asks what to do with a script that runs
        if song:
            s.L(f'BN=dofile("{MOD}") ' + SONG, timeout=60)
            s.p.load("song")
        s.main()

    def L(s, c, **k):
        return s.p.lua(FINDB + c, **k)

    def main(s):
        s.L("r.BR_Win32_SetFocus(r.GetMainHwnd()) r.SetCursorContext(1,nil)")

    def rect(s):
        v = s.L(
            f'local h=find("{TITLE}") if not h then return "" end local _,a,b,c,d=r.BR_Win32_GetWindowRect(h) return string.format("%d %d %d %d",a,b,c,d)'
        )
        return tuple(map(int, v.split())) if v else None

    def open(s, how="key"):
        if how == "key":
            s.K.press("ctrl+b", seen=False)
        else:
            s.L('run"BOUNCE_REGIONS"')
        ok = wait(s.rect, 5)
        time.sleep(0.35)
        return bool(ok)

    def gone(s, t=5):
        ok = wait(lambda: not s.rect(), t)
        time.sleep(0.15)
        return ok

    def at(s, n):
        x, y, *_ = s.rect()
        a, b = n if isinstance(n, tuple) else s.AT[n]
        return x + a * s.k, y + b * s.k

    def click(s, n):
        s.K.click(*s.at(n))
        time.sleep(0.15)

    def press(s, *keys):
        for k in keys:
            s.click(k[1:]) if k[0] == "@" else (s.K.press(k, seen=False), time.sleep(0.07))

    def picture(s):
        time.sleep(0.2)
        f = s.r.dir + "/w.png"
        s.r.shot(f)
        return Image.open(f).convert("RGB").crop(s.rect())

    def fresh(s, pick_='pick({"Guitar",1})', o=""):
        s.p.fresh()
        s.L(f'r.SetExtState("ReaPertino","bounce_regions","{o}",false) ' + pick_)
        s.main()
        time.sleep(1.1)

    def list(s):
        return s.L("return list()").split("\n")

    def saved(s):
        return s.L('return r.GetExtState("ReaPertino","bounce_regions")')

    def finish(s, what, name, state, *keys, track=None):
        """keys in the open window, then Return: a track with this name, these choices are remembered"""
        s.press(*keys)
        s.press("enter")
        ok = wait(lambda: s.L("return undo()") == "ReaPertino: Bounce regions in place", 25)
        l = s.list()
        s.T.check(
            f"{what}: bounced",
            ok and not s.rect() and any(x.lstrip("*").startswith(name + "/") for x in l),
            (ok, s.rect(), l),
        )
        s.T.check(f"{what}: remembered", s.saved() == state, (s.saved(), state))


def installed_(**k):
    from common import installed

    f = {
        f"Effects/test/{n}": t.encode()
        for n, t in (("outs", OUTS), ("shape", SHAPE), ("echo", ECHO), ("duck", DUCK))
    }
    return installed(0, files=f, ini={"dockheight": 398, "undomaxmem": 256, "undomask": 0}, **k)


def window(part="1", var="dark13"):
    T = Report(f"bounce window {part} {var}")
    ck = T.check
    with installed_(variant=var) as r:
        w = Dialog(r, T)
        L = w.L
        if part == "1":
            w.fresh()
            ck("Control+B opens it", w.open())
            a = w.rect()
            ck(
                "its size, in the middle of the main window",
                (a[2] - a[0], a[3] - a[1]) == (400, 370)
                and abs(a[0] + a[2] - 1920) <= 2
                and abs(a[1] + a[3] - 1080) <= 2,
                a,
            )
            ck("the command is lit", L('return ts(ids"BOUNCE_REGIONS")') == "1")
            w.finish("Return, nothing changed", "Riff_bip", "")
            ck(
                "... the regions were muted",
                w.list()[1].startswith("Guitar/0[(m)1.000-3.000 3.000"),
                w.list(),
            )
            T.until(
                "... the command is dark again", lambda: L('return ts(ids"BOUNCE_REGIONS")') == "0"
            )
            T.until(
                "... the main window has the keyboard: Space plays",
                lambda: (
                    w.K.press("space", seen=False),
                    time.sleep(0.4),
                    L("return r.GetPlayState()") == "1",
                )[2],
                timeout=1,
            )
            L("r.OnStopButton()")
            L("r.Undo_DoUndo2(0)")
            ck(
                "one Undo: all as before",
                w.list()[1].replace("*", "") == "Guitar/0[1.000-3.000 3.000-5.000 6.000-8.000]"
                and len(w.list()) == 7,
                w.list(),
            )
            w.fresh()
            w.open()
            w.finish("a name is typed over the old one", "lead", "", "l", "e", "a", "d")
            w.fresh()
            w.open()
            w.finish(
                "arrows, Backspace, Delete, a space, the end",
                " xf_bipz",
                "",
                "left",
                "delete",
                "delete",
                "right",
                "backspace",
                "space",
                "x",
                "end",
                "z",
            )
            w.fresh()
            w.open()
            w.finish(
                "mouse: every field",
                "Riff_bip",
                "automation=0;bypass=1;source=leave;tail_region=1",
                "@leave",
                "@bypass",
                "@region",
                "@automation",
            )
            ck("... left as they are", w.list()[1].startswith("Guitar/0[1.000-3.000"), w.list())
            w.fresh(o="automation=0;bypass=1;source=leave;tail_region=1")
            w.open()
            w.finish("Restore Defaults", "Riff_bip", "", "x", "y", "@restore")
            w.fresh()
            w.open()
            w.finish(
                "a name, then a click elsewhere: the name stays",
                "riffy",
                "source=delete",
                "r",
                "i",
                "f",
                "f",
                "@delete",
                "y",
            )
            w.fresh()
            w.open()
            w.finish(
                "Tab, Space and arrows",
                "Riff_bip",
                "bypass=1;source=delete",
                "tab",
                "tab",
                "right",
                "tab",
                "space",
            )  # name, destination, source, bypass (one region: no file, no outputs)
            w.fresh()
            w.open()
            w.finish(
                "Shift+Tab goes back",
                "Riff_bip",
                "tail=0",
                "shift+tab",
                "shift+tab",
                "shift+tab",
                "shift+tab",
                "shift+tab",
                "shift+tab",
                "shift+tab",
                "space",
            )  # ok, cancel, restore, normalize, automation, tail to region, tail
        elif part == "2":

            def menu(field, downs):
                w.click(field)
                ck(f"{field}: a menu", wait(lambda: "'menu'" in r.windows(), 3), r.windows())
                for _ in range(downs):
                    w.K.press("down", seen=False)
                    time.sleep(0.06)
                w.K.press("enter", seen=False)
                time.sleep(0.4)

            w.fresh('pick({"Guitar",1},{"Guitar",3},{"Synth",1})')
            w.open()
            menu("files", 3)
            menu("normalize", 1)
            w.finish("both menus", "Riff_bip_Guitar", "files=region;normalize=off")
            ck(
                "... a file for each region",
                w.p.files()
                == ["Riff_bip_Guitar_1.wav", "Riff_bip_Guitar_2.wav", "Riff_bip_Synth.wav"],
                w.p.files(),
            )
            for q, z in (('pick({"Guitar",1},{"Synth",1})', True), ('pick({"Guitar",1})', False)):
                w.fresh(q)
                w.open()
                L('r.SetExtState("ReaPertinoLive","Tip","none",false)')
                w.finish(
                    "sends of one of two tracks: a hint" if z else "... none for one track",
                    "Riff_bip",
                    "",
                )
                ck(
                    "... it is there" if z else "... there is none",
                    (L('return r.GetExtState("ReaPertinoLive","Tip")') != "none") == z,
                )
            w.fresh()
            w.open()
            w.finish("on the selected track", "Guitar", "dest=sel", "@sel")
            ck(
                "... in place of the region",
                w.list()[1].startswith("*Guitar/0[*1.000-3.000 3.000") and len(w.list()) == 7,
                w.list(),
            )
        else:
            # grey fields do nothing
            w.fresh('pick({"Synth",1})')
            L('r.TrackFX_Delete(tr"Out 3-4",0)')
            w.open()
            w.finish(
                "fields that are not possible do nothing: selected track, file, automation",
                "Chords_bip",
                "",
                "@sel",
                "@files",
                "@automation",
            )
            w.fresh()
            w.open()
            w.finish(
                "no tail in the file: none in the region", "Riff_bip", "tail=0", "@tail", "@region"
            )
            # follows the selection
            w.fresh()
            w.open()
            L('pick({"Voice",1})')
            time.sleep(0.4)
            w.finish("another region is selected meanwhile", "Verse_bip", "")
            w.fresh()
            w.open()
            w.press("z")
            L('pick({"Voice",1})')
            time.sleep(0.4)
            w.finish("... a typed name stays", "z", "")
            w.fresh()
            w.open()
            L("r.SelectAllMediaItems(0,false)")
            time.sleep(0.4)
            im = w.picture()
            ck(
                "nothing is selected any more: OK is grey",
                im.getpixel((315, 334))[2] - im.getpixel((315, 334))[0] < 30,
                im.getpixel((315, 334)),
            )
            w.press("enter", "@ok")
            time.sleep(0.5)
            ck("... and does nothing", bool(w.rect()) and w.p.files() == [])
            w.press("escape")
            w.gone()
            # a bounce that says no: the window comes back
            w.fresh()
            L(
                'r.SetMediaTrackInfo_Value(tr"Guitar","D_VOL",0) local e=r.GetTrackEnvelopeByName(tr"Guitar","Volume") r.GetSetEnvelopeInfo_String(e,"ACTIVE","0",true)'
            )
            a = w.p.snap()
            w.open()
            w.press("h", "i", "@delete", "enter")
            time.sleep(1.5)
            T.until("silence: the window comes back", w.rect, timeout=15)
            time.sleep(0.5)
            im = w.picture()
            b = w.p.snap()
            ck(
                "... nothing has changed, nothing is remembered",
                not diff(a, b) and w.saved() == "" and w.p.files() == [],
                (diff(a, b), w.saved(), w.p.files()),
            )
            ck(
                "... with a message",
                sum(1 for y in range(230, 316) if im.getpixel((12, y)) != im.getpixel((12, 40)))
                > 12,
                [im.getpixel((12, y)) for y in range(230, 316, 8)],
            )
            L('r.SetMediaTrackInfo_Value(tr"Guitar","D_VOL",1)')
            time.sleep(0.3)
            w.press("escape")
            ck("Escape closes the message first", bool(w.rect()))
            w.finish("... name and choices are still there", "hi", "source=delete")
        ck("no script error", "ReaScript" not in r.windows(), r.windows())
    return T.end()


def modal(var="dark13"):
    T = Report(f"bounce modal {var}")
    ck = T.check
    with installed_(variant=var) as r:
        w = Dialog(r, T)
        L = w.L
        K = w.K
        dirty = lambda: L(
            'return r.IsProjectDirty(0).." "..r.GetExtState("ReaPertino","bounce_regions")'
        )
        w.fresh()
        a = w.p.snap()
        d = dirty()
        for what, keys in (
            ("Escape", ["escape"]),
            ("its own key", ["ctrl+b"]),
            (
                "Cancel after many changes",
                [
                    "x",
                    "y",
                    "@delete",
                    "@sel",
                    "@bypass",
                    "@tail",
                    "@automation",
                    "tab",
                    "space",
                    "@cancel",
                ],
            ),
            (
                "keys that REAPER would use",
                [
                    "ctrl+m",
                    "cmd+m",
                    "cmd+i",
                    "ctrl+h",
                    "cmd+z",
                    "cmd+a",
                    "cmd+t",
                    "f1",
                    "tab",
                    "r",
                    "m",
                    "s",
                    "delete",
                    "home",
                    "cmd+d",
                    "escape",
                ],
            ),
        ):
            ck(f"{what}: open", w.open())
            w.press(*keys)
            ck(f"{what}: closed", w.gone(3), w.rect())
            b = w.p.snap()
            ck(
                f"{what}: nothing has changed",
                not diff(a, b) and dirty() == d and L("return r.GetPlayState()") == "0",
                (diff(a, b), d, dirty()),
            )
            time.sleep(1.1)
        for how in ("escape", "ctrl+b"):
            w.main()
            w.open()
            w.press(how)
            w.gone()
            time.sleep(0.3)
            K.press("space", seen=False)
            T.until(f"closed with {how}: Space plays", lambda: L("return r.GetPlayState()") == "1")
            L("r.OnStopButton()")
            time.sleep(1)
        w.main()
        w.open()
        L('run"BOUNCE_REGIONS"')
        ck("the command again closes it", w.gone(3))
        time.sleep(1.2)
        w.open("command")
        ck("... and once more: open", bool(w.rect()))
        w.press("escape")
        w.gone()
        time.sleep(1.1)
        w.fresh("r.SelectAllMediaItems(0,false)")
        K.press("ctrl+b", seen=False)
        time.sleep(1.5)
        ck(
            "nothing is selected: no window, a hint",
            not w.rect() and L('return ts(ids"BOUNCE_REGIONS")') == "0",
            w.rect(),
        )
        # Cancel in the window of REAPER
        w.fresh()
        L(
            'for i=1,14 do r.TrackFX_AddByName(tr"Guitar","ReaXcomp",false,-1) end r.SetMediaItemInfo_Value(it("Guitar",3),"D_LENGTH",2500) r.SetMediaItemInfo_Value(it("Guitar",3),"B_LOOPSRC",1) pick({"Guitar",3})'
        )
        a = w.p.snap()
        w.open()
        w.press("enter")
        ck(
            "it renders, our window is away",
            wait(lambda: "Rendering to file" in r.windows(), 15) and TITLE + "'" not in r.windows(),
            r.windows(),
        )
        time.sleep(1)
        r.xkey("focus:Rendering to file", "Escape")
        if wait(lambda: "Render Incomplete" in r.windows(), 6):
            r.xkey("focus:REAPER Render Incomplete", "Return")
        T.until("Cancel in the window of REAPER: ours comes back", w.rect, timeout=15)
        b = w.p.snap()
        ck(
            "... nothing has changed, no file is left",
            not diff(a, b) and w.p.files() == [],
            (diff(a, b), w.p.files()),
        )
        time.sleep(0.5)
        w.press("escape", "escape")
        ck("... Escape closes it", w.gone(3))
        ck("no script error", "ReaScript" not in r.windows(), r.windows())
    return T.end()


def ink(im, x0, y0, x1, y1, t=50):
    x0, y0, x1, y1 = (round(v) for v in (x0, y0, x1, y1))
    b = im.getpixel((x0, y0))
    p = [
        (x, y)
        for y in range(y0, y1)
        for x in range(x0, x1)
        if max(abs(a - c) for a, c in zip(im.getpixel((x, y)), b)) > t
    ]
    return p and (
        min(x for x, _ in p),
        min(y for _, y in p),
        max(x for x, _ in p) + 1,
        max(y for _, y in p) + 1,
    )


def look(var="dark13"):
    var = {"classic": "classic"}.get(var, "dark13")
    T = Report(f"bounce look {var}")
    ck = T.check

    def one(k):
        with installed_(variant=var, **({} if k == 1 else {"scale": k})) as r:
            w = Dialog(r, T, scale=k)
            n = f"{k * 100:.0f}%"
            S = lambda v: round(v * k)
            w.fresh('pick({"Guitar",1},{"Synth",1})', o="source=delete;tail_region=1")
            w.open()
            w.press("tab")
            w.K.move(5, 5)
            im = w.picture()
            a = w.rect()
            ck(
                f"{n}: size and middle of the screen",
                im.size == (S(400), S(370))
                and abs(a[0] + a[2] - 1920) <= 2
                and abs(a[1] + a[3] - 1080) <= 2,
                a,
            )
            b = ink(im, 60 * k, 6 * k, 340 * k, 33 * k)
            ck(f"{n}: title in the middle", b and abs(b[0] + b[2] - 400 * k) <= 2 * k, b)
            for q in (56, 88, 116, 146, 284):
                b = ink(im, 4 * k, (q - 9) * k, 113 * k, (q + 9) * k)
                ck(
                    f"{n}: the name of the field at {q} ends before it",
                    b and S(12) <= b[0] and 107 * k <= b[2] <= 111.5 * k,
                    b,
                )
            box = [ink(im, 115 * k, (y - 9) * k, 135 * k, (y + 9) * k, 20) for y in w.BOX.values()]
            ck(
                f"{n}: boxes below one another",
                all(b and b[2] - b[0] == b[3] - b[1] == S(14) for b in box)
                and len({b[0] for b in box}) == 1,
                box,
            )
            for t, x, m in (("Restore Defaults", 78, 60), ("Cancel", 262, 36), ("OK", 346, 36)):
                b = ink(im, (x - m) * k, 324 * k, (x + m) * k, 344 * k, 70)
                ck(
                    f"{n} {t}: text in the middle",
                    b
                    and abs(b[0] + b[2] - 2 * x * k) <= 2.6 * k
                    and abs(b[1] + b[3] - 2 * 334 * k) <= 3.4 * k,
                    b,
                )
            b = ink(im, (284 - 19) * k, (146 - 11) * k, (284 - 1) * k, (146 + 11) * k, 20)
            ck(f"{n}: a radio button is round, its dot in the middle", b is not None)
            e = [
                im.getpixel(q)
                for q in (
                    (0, im.size[1] // 2),
                    (im.size[0] - 1, im.size[1] // 2),
                    (im.size[0] // 2, 0),
                    (im.size[0] // 2, im.size[1] - 1),
                )
            ]
            ck(
                f"{n}: an edge on all sides",
                len(set(e)) == 1 and e[0] != im.getpixel((S(4), S(4))),
                e,
            )
            # a long name stays in its field
            w.press("escape")
            w.gone()
            time.sleep(1.1)
            L = w.L
            L(
                'r.GetSetMediaItemTakeInfo_String(r.GetActiveTake(it("Guitar",1)),"P_NAME",("A very long name "):rep(8),true)'
            )
            w.main()
            w.open()
            im = w.picture()
            f = im.getpixel((S(121), S(56)))
            ck(
                f"{n}: a long name stays in its field",
                all(
                    max(abs(p - q) for p, q in zip(im.getpixel((S(381), y)), f)) <= 12
                    for y in range(S(50), S(62))
                ),
                [im.getpixel((S(381), y)) for y in range(S(50), S(62), 2)],
            )
            ck(f"{n}: no script error", "ReaScript" not in r.windows())

    for k in (1, 1.5, 2):
        one(k)
    return T.end()


def wm():
    """with a window manager: the keyboard goes to the main window and comes back, and REAPER's own window while it renders"""
    from test_newtracks import I3

    T = Report("bounce wm")
    ck = T.check
    if subprocess.run("command -v i3", shell=True, capture_output=True).returncode:
        print("no i3 here: skipped")
        return T.end()
    with installed_() as r:
        i = I3(r)
        try:
            w = Dialog(r, T)
            L = w.L
            K = w.K
            time.sleep(1)
            i.msg('[title="^About"] kill')
            time.sleep(0.5)
            me = lambda: i.windows().get(TITLE)
            main = lambda: next(v for n, v in i.windows().items() if " - REAPER v" in n)
            w.fresh()
            w.open()
            ck(
                "it floats and has the keyboard",
                wait(lambda: me() and me()["float"] and me()["focused"], 4),
                me(),
            )
            w.press("a", "b")
            x, y, *_ = w.rect()
            K.click(x - 150, y + 345)
            time.sleep(0.5)
            ck(
                "a click into the main window: it stays in front",
                main()["focused"] and bool(w.rect()),
            )
            L('pick({"Guitar",1})')
            K.click(*w.at((60, 20)))
            time.sleep(0.5)
            ck("a click back: it has the keyboard", me()["focused"])
            w.press("c")
            w.finish("... the name goes on", "abc", "")
            ck("... then the main window has it", wait(lambda: main()["focused"], 3), i.windows())
            w.fresh()
            w.open()
            w.press("d", "e")
            x, y, *_ = w.rect()
            K.click(x - 150, y + 345)
            time.sleep(0.5)
            K.press("ctrl+b", seen=False)
            ck("its key closes it from the main window too", w.gone(3))
            w.fresh()
            L(
                'r.SetMediaTrackInfo_Value(tr"Guitar","D_VOL",0) local e=r.GetTrackEnvelopeByName(tr"Guitar","Volume") r.GetSetEnvelopeInfo_String(e,"ACTIVE","0",true)'
            )
            w.open()
            w.press("enter")
            time.sleep(1.5)
            T.until("silence: the window comes back", w.rect, timeout=15)
            ck(
                "... with the keyboard",
                wait(lambda: me() and me()["float"] and me()["focused"], 3),
                me(),
            )
            w.press("escape", "escape")
            ck("... Escape closes it", w.gone(3))
            ck(
                "nothing asks for attention",
                not any(v["urgent"] for v in i.windows().values()),
                i.windows(),
            )
            ck("no script error", "ReaScript" not in r.windows())
        finally:
            i.p.terminate()
            i.p.wait(5)
    return T.end()


def bare():
    """REAPER without SWS"""
    T = Report("bounce bare")
    ck = T.check
    r = installed_()
    for f in os.listdir(r.dir + "/UserPlugins"):
        if "sws" in f:
            os.remove(f"{r.dir}/UserPlugins/{f}")
    with r:
        r.close_about()
        K = Keys(r.d, r)
        K.numlock()
        for n, q, z in (("a", 220, 4), ("b", 330, 4), ("c", 523, 4)):
            tone(f"{r.dir}/{n}.wav", q, z)
        p = Song(r)
        p.lua(SONG, 60)
        p.load("song")
        ck("SWS is not there", p.lua("return tostring(r.BR_Win32_GetFocus)") == "nil")
        p.lua(
            'r.SetExtState("ReaPertino","bounce_regions","",false) pick({"Guitar",1}) r.Main_OnCommand(r.NamedCommandLookup("_RSREAPERTINO_BOUNCE_REGIONS"),0)'
        )
        ck("the command opens it", wait(lambda: TITLE in r.windows(), 6), r.windows())
        time.sleep(0.6)
        r.xkey("focus:" + TITLE, "s", "o", "l", "o", "Return")
        ok = wait(lambda: p.lua("return undo()") == "ReaPertino: Bounce regions in place", 25)
        ck(
            "a name, Return: bounced",
            ok and "*solo/0" in p.lua("return list()") and TITLE + "'" not in r.windows(),
            (p.lua('return undo().." "..list()'), r.windows()),
        )
        ck("no script error", "ReaScript" not in r.windows(), r.windows())
    return T.end()


PARTS_ = {
    "heard": heard,
    "odd": odd,
    "options": options,
    "marquee": marquee,
    "places": places,
    "files": files_,
    "safe": safe,
    "window": window,
    "modal": modal,
    "look": look,
    "wm": wm,
    "bare": bare,
}
if __name__ == "__main__":
    a = sys.argv[1:] or list(PARTS_)
    sys.exit(PARTS_[a[0]](*a[1:]))
