#!/usr/bin/env python3
"""Skip Cycle, playing jumps over the cycle area: test_skip_cycle.py sound (what is heard, to the sample), ways (every way to start, stop and change it while it plays), project (saved, two
projects, recording, rendering), signs (key, menu, button, ruler, the dark area) [classic].

Each sample of the test sound is its own number, so the sound that arrives at the Stereo Out says from which place of the project it comes. An effect there writes it down."""

from common import *
import array, io, wave

SR = 44100
SECONDS = 40
PROBE = b"""desc:probe
options:gmem=skipprobe
@sample
gmem[0]==1 && gmem[1]<6000000 ? (gmem[10+gmem[1]]=spl0; gmem[1]+=1;);
"""
# an echo without the sound itself, or an effect that is late by 4096 samples and says so
DELAY = b"""desc:delay
slider1:0<0,1,1>latency
@init
memset(0,0,13230); p=0;
@slider
n=slider1?4096:13230; pdc_delay=slider1?4096:0; pdc_bot_ch=0; pdc_top_ch=2;
@sample
now=b[p]; b[p]=spl0; p=(p+1)%n; spl0=now; spl1=spl0;
"""
# the notes that are held, as one number: note 60 counts 1000, 61 2000, 62 4000
GATE = b"""desc:gate
@block
while(midirecv(o,m,n,v)) (
  s=m&0xF0; s==0x90 && v>0 ? on[n]=1 : (s==0x80 || s==0x90) ? on[n]=0 : s==0xB0 && (n==123 || n==120) ? memset(on,0,128);
);
@sample
spl0=spl1=(on[60]*1000+on[61]*2000+on[62]*4000)/8388608;
"""
LUA = """local r=reaper r.gmem_attach("skipprobe")
local function A(n) r.Main_OnCommand(n,0) end
local function own(n) A(r.NamedCommandLookup("_RSREAPERTINO_"..n)) end
local function area(a,b) r.GetSet_LoopTimeRange2(0,true,true,a,b,false) end
local function at(t) r.SetEditCurPos2(0,t,false,false) end
local function skips() local _,v=r.GetProjExtState(0,"ReaPertino","skip_cycle") return v=="1" and r.GetSetRepeat(-1)==1 end
"""


def ramp():
    """sample n has the value n, 24 bits"""
    data = b"".join(i.to_bytes(3, "little") for i in range(SECONDS * SR))
    f = io.BytesIO()
    with wave.open(f, "wb") as w:
        w.setnchannels(1)
        w.setsampwidth(3)
        w.setframerate(SR)
        w.writeframes(data)
    return f.getvalue()


def jumps(values, step=1):
    """[(sample of the project before it, sample behind it)]: where the sound does not go on with the next sample. step: 2 when two tracks play the same"""
    v = [x / step for x in values]
    return [
        (round(a, 1), round(b, 1))
        for a, b in zip(v, v[1:])
        if abs(b - a - 1) > 0.2 and (abs(a) > 60 or abs(b) > 60)
    ]


class Song:
    """an installed REAPER with a track that plays the numbers"""

    def __init__(s, T, r):
        s.T, s.r = T, r
        r.close_about()
        s.L(
            f'''r.InsertTrackAtIndex(0,true) local t=r.GetTrack(0,0) r.SetOnlyTrackSelected(t) local it=r.AddMediaItemToTrack(t) local tk=r.AddTakeToMediaItem(it)
            r.SetMediaItemTake_Source(tk,r.PCM_Source_CreateFromFile("{r.dir}/ramp.wav")) for k,v in pairs{{D_LENGTH={SECONDS},D_FADEINLEN=0,D_FADEOUTLEN=0,D_FADEINLEN_AUTO=0,D_FADEOUTLEN_AUTO=0,B_LOOPSRC=0,C_BEATATTACHMODE=0}} do r.SetMediaItemInfo_Value(it,k,v) end
            r.SetMediaTrackInfo_Value(t,"D_PANLAW",1) r.TrackFX_AddByName(r.GetMasterTrack(0),"JS:probe.jsfx",false,-1)'''
        )
        s.reset()

    def L(s, code):
        return s.r.lua(LUA + code)

    def reset(s, area="1,3", start=0.5, skip=True):
        """stopped, playhead at start, this cycle area, and skipped or a normal cycle"""
        s.start = start
        s.L(f"A(1016) at({start}) area({area})")
        s.r.rounds(3)
        s.L(f'r.GetSetRepeat(1) if skips()~={str(skip).lower()} then own("SKIP_CYCLE") end')
        s.r.rounds(3)

    def ear(s, on=True):
        s.L("r.gmem_write(1,0) r.gmem_write(0,%d)" % on)

    def pos(s):
        return float(s.L("return r.GetPlayPosition()"))

    def heard(s):
        """the samples since ear()"""
        s.L(
            f"""r.gmem_write(0,0) local f=io.open("{s.r.dir}/heard","wb") local n=r.gmem_read(1)
          for i=0,n-1,1000 do local t={{}} for k=i,math.min(i+999,n-1) do t[#t+1]=string.pack("<d",r.gmem_read(10+k)) end f:write(table.concat(t)) end f:close()"""
        )
        a = array.array("d")
        with open(s.r.dir + "/heard", "rb") as f:
            a.frombytes(f.read())
        return [x * 8388608 for x in a]

    def play(s, until, start='own("PLAY")', during="", at=0, there=None):
        """plays until the playhead has passed this time, does something on the way. there: a function that says when it is there. The jumps in what was heard, without beginning and end"""
        s.ear()
        s.L(start)
        if during:
            wait(lambda: s.pos() > at, 10, 0.01)
            s.L(during)
        ok = wait(there or (lambda: s.pos() > until), 12, 0.02)
        s.L("r.gmem_write(0,0) A(1016)")
        s.r.rounds(2)
        s.last = s.heard()
        return jumps(s.from_start(s.last)) if ok else "it did not get there"

    def from_start(s, v):
        """without the silence at both ends. An effect may begin with the rest of what it played before"""
        while v and abs(v[-1]) < 60:
            v.pop()
        start = next((i for i, x in enumerate(v) if abs(x - s.start * SR) < 2), None)
        if start is None:
            start = next((i for i, x in enumerate(v) if abs(x) >= 60), 0)
        return v[start:]

    def check(s, what, got, want, changed=False):
        """want: [(from, to)] in seconds of the project; a jump leaves out exactly what lies between them. changed: it goes on in another way at some moment, and on a busy machine one block of
        512 samples may be played twice there"""
        if changed and isinstance(got, list):
            got = [(a, b) for a, b in got if not -512 <= b - a <= 0]
        exact = [(round(a * SR) - 1, round(b * SR)) for a, b in want]
        good = isinstance(got, list) and len(got) == len(exact)
        # REAPER and round() may disagree about half a sample
        good = good and all(
            abs(a - c) <= 1 and abs(b - d) <= 1 for (a, b), (c, d) in zip(got, exact)
        )
        # and the time that is left out is right to the sample
        good = good and all(abs((b - a) - (d - c)) <= 1 for (a, b), (c, d) in zip(got, exact))
        s.T.check(what, good, (got, exact))


def song(offset=0, variant="dark13", bsize=512):
    r = installed(
        offset,
        variant=variant,
        ini={"linux_audio_srate": SR, "linux_audio_srateor": 1, "linux_audio_bsize": bsize},
    )
    r.put("Effects/probe.jsfx", PROBE)
    r.put("Effects/delay.jsfx", DELAY)
    r.put("Effects/gate.jsfx", GATE)
    r.put("ramp.wav", ramp())
    return r


def sound(T):
    """what is heard, with small and large blocks of sound"""
    for bsize in (512, 128, 2048):
        with song(bsize=bsize) as r:
            s = Song(T, r)
            w = f"blocks of {bsize}: "
            T.check(
                w + "REAPER uses them",
                s.L('return select(2,r.GetAudioDeviceInfo("BSIZE",""))') == str(bsize),
            )
            s.check(w + "the jump is exact to the sample", s.play(3.6), [(1, 3)])
            s.reset("1.234567,2.71828")
            s.check(w + "... also at crooked places", s.play(3.4), [(1.234567, 2.71828)])
            if bsize != 512:
                continue
            s.reset("0.6,0.601")
            s.check("an area shorter than a block", s.play(1.2), [(0.6, 0.601)])
            s.reset("0,2", 0)
            s.check("an area at the start of the project: it begins behind it", s.play(2.5), [])
            s.reset("1,3", 2)
            s.check("started inside the area: it plays from there", s.play(3.5), [])
            s.reset(skip=False)
            s.check(
                "a normal cycle repeats",
                s.play(
                    0, "r.SetEditCurPos2(0,2.4,false,false) A(1007)", there=lambda: s.pos() < 1.4
                ),
                [(3, 1)],
            )
            # effects
            s.reset()
            s.L('r.TrackFX_AddByName(r.GetTrack(0,0),"JS:delay.jsfx",false,-1)')
            s.check("the tail of an effect goes on over the jump", s.play(3.8), [(1, 3)])
            s.L("r.TrackFX_SetParam(r.GetTrack(0,0),0,0,1)")
            s.check("an effect with latency", s.play(3.8), [(1, 3)])
            s.L(
                "r.SetOnlyTrackSelected(r.GetTrack(0,0)) A(40062) r.TrackFX_Delete(r.GetTrack(0,0),0) r.SetMediaTrackInfo_Value(r.GetTrack(0,0),'D_VOL',.5) r.SetMediaTrackInfo_Value(r.GetTrack(0,1),'D_VOL',.5)"
            )
            s.check("... beside a track without: both jump together", s.play(3.8), [(1, 3)])
            s.L(
                "r.DeleteTrack(r.GetTrack(0,1)) r.SetMediaTrackInfo_Value(r.GetTrack(0,0),'D_VOL',1)"
            )
            # notes: 60 goes into the area, 61 begins in it and ends behind it, 62 begins where it ends
            s.reset()
            s.L(
                "r.SetMediaTrackInfo_Value(r.GetTrack(0,0),'B_MUTE',1) r.InsertTrackAtIndex(1,false) local t=r.GetTrack(0,1) r.SetMediaTrackInfo_Value(t,'D_PANLAW',1) r.TrackFX_AddByName(t,'JS:gate.jsfx',false,-1) local it=r.CreateNewMIDIItemInProj(t,0,20) local tk=r.GetActiveTake(it) for i,n in ipairs{{.6,2},{2,3.5},{3,3.2}} do r.MIDI_InsertNote(tk,false,false,r.MIDI_GetPPQPosFromProjTime(tk,n[1]),r.MIDI_GetPPQPosFromProjTime(tk,n[2]),0,59+i,90) end"
            )
            s.play(4)
            v = [round(x / 1000) for x in s.last]
            held = [(v[i], i) for i in range(1, len(v)) if v[i] != v[i - 1]]
            T.check(
                "a held note ends at the jump, one from inside the area that lasts longer begins there, one at its end is in time",
                [x for x, _ in held] == [1, 6, 2]
                and all(
                    abs(b - a - d * SR) < 600
                    for (_, a), (_, b), d in zip(held, held[1:], (0.4, 0.2))
                ),
                held,
            )
            s.L(
                "r.DeleteTrack(r.GetTrack(0,1)) r.SetMediaTrackInfo_Value(r.GetTrack(0,0),'B_MUTE',0)"
            )
            # a script that lets nobody else run
            s.reset()
            s.L(
                "BUSY=r.time_precise()+4 local function f() local t=r.time_precise() while r.time_precise()-t<.2 do end if t<BUSY then r.defer(f) end end f()"
            )
            s.check("while a script blocks REAPER for 0.2 s at a time", s.play(3.6), [(1, 3)])
            wait(lambda: s.L("return tostring(r.time_precise()>BUSY)") == "true")
            # tempo: the item keeps its time, the area its place
            s.L(
                "r.SetTempoTimeSigMarker(0,-1,0,-1,-1,97,3,4,true) r.SetTempoTimeSigMarker(0,-1,1.5,-1,-1,143,0,0,false) r.SetTempoTimeSigMarker(0,-1,3.2,-1,-1,71,0,0,false) local it=r.GetMediaItem(0,0) r.SetMediaItemInfo_Value(it,'D_POSITION',0) r.SetMediaItemInfo_Value(it,'D_LENGTH',40) r.SetMediaItemTakeInfo_Value(r.GetActiveTake(it),'D_PLAYRATE',1)"
            )
            s.reset()
            s.check("tempo changes and a ramp inside the area", s.play(3.8), [(1, 3)])


def ways(T):
    """every way to start and to change it while it plays"""
    with song() as r:
        s = Song(T, r)
        for name in ("PLAY", "PLAY_ONLY"):
            s.reset()
            s.check(
                f"{name} starts at the playhead and skips", s.play(3.4, f'own("{name}")'), [(1, 3)]
            )
        s.reset()
        s.check(
            "REAPER's own play: the helper corrects it without a seam",
            s.play(3.4, "A(1007)"),
            [(1, 3)],
            changed=True,
        )
        s.reset()
        s.check(
            "Play from Left Window Edge",
            s.play(3.4, 'r.GetSet_ArrangeView2(0,true,0,0,.5,20) own("PLAY_FROM_LEFT_EDGE")'),
            [(1, 3)],
        )
        s.reset(skip=False, start=0.5)
        s.L("at(.5)")
        s.check(
            "switched on while it plays: no seam, then the jump",
            s.play(3.4, "A(1007)", 'own("SKIP_CYCLE")', 0.65),
            [(1, 3)],
            changed=True,
        )
        s.reset()
        s.check(
            "switched off while it plays: no seam, the area is heard",
            s.play(2.0, during='own("SKIP_CYCLE")', at=0.65),
            [],
            changed=True,
        )
        s.reset()
        s.check(
            "Cycle off while it plays: everything is heard",
            s.play(3.4, during="A(1068)", at=0.65),
            [],
            changed=True,
        )
        s.L("A(1068)")
        s.reset("2,4")
        s.check(
            "the locators move while it plays",
            s.play(5.6, during="area(3,5)", at=0.6),
            [(3, 5)],
            changed=True,
        )
        s.reset("2,4")
        s.check(
            "moved by their key",
            s.play(6.6, during='own("CYCLE_RIGHT")', at=0.6),
            [(4, 6)],
            changed=True,
        )
        s.reset("2,4")
        s.check(
            "moved away: what was dark is heard",
            s.play(3.0, during="area(6,7)", at=0.6),
            [],
            changed=True,
        )
        # the playhead jumps
        s.reset()
        j = s.play(3.3, during="r.SetEditCurPos2(0,1.5,false,true)", at=0.7)
        T.check(
            "into the area: it plays from there to the end",
            len(j) == 1 and abs(j[0][1] - 1.5 * SR) < 2,
            j,
        )
        s.reset("2,4")
        j = s.play(4.3, during="r.SetEditCurPos2(0,.8,false,true)", at=1.2)
        T.check(
            "before it: it is skipped afterwards",
            len(j) == 2 and abs(j[1][0] - 2 * SR) <= 1 and abs(j[1][1] - 4 * SR) <= 1,
            j,
        )
        # REAPER's play action while it plays starts normal playing: nobody hears of that
        s.reset("1.5,3")
        j = s.play(3.4, during="A(1007)", at=0.8)
        T.check(
            "REAPER's own play action in the middle: the area is left at once, in time",
            len(j) == 2
            and 1.5 * SR <= j[1][0] < 1.8 * SR
            and abs(j[1][1] - j[1][0] - 1.5 * SR) <= 2,
            j,
        )
        for what, code in (
            ("the pause key", "A(1008)"),
            ("Play", 'own("PLAY_ONLY")'),
            ("REAPER's play", "A(1007)"),
        ):
            s.reset()
            s.L('own("PLAY")')
            wait(lambda: s.pos() > 0.65, 5, 0.01)
            s.L("A(1008)")
            r.rounds(4)
            s.check(f"after a pause, on with {what}", s.play(3.4, code), [(1, 3)], changed=True)
        # stop
        s.reset()
        s.L("at(5)")
        s.L('own("STOP")')
        T.check(
            "Stop again: to the start of the project, not into the area",
            s.L("return r.GetCursorPosition()") == "0.0",
            s.L("return r.GetCursorPosition()"),
        )
        s.reset(skip=False)
        s.L('at(5) own("STOP")')
        T.check(
            "... with a normal cycle to its start", s.L("return r.GetCursorPosition()") == "1.0"
        )
        # REAPER's option that the cycle and the time selection are two ranges
        s.L(
            "if r.GetToggleCommandState(40621)==1 then A(40621) end r.GetSet_LoopTimeRange2(0,true,false,0,0,false)"
        )
        s.reset()
        s.check("unlinked from the time selection", s.play(3.4), [(1, 3)])
        s.reset()
        s.check(
            "... moved while it plays",
            s.play(4.6, during="area(2,4)", at=0.6),
            [(2, 4)],
            changed=True,
        )
        s.reset(skip=False)
        T.check(
            "... off again: no time selection stays",
            s.L("local a,b=r.GetSet_LoopTimeRange2(0,false,false,0,0,false) return a..' '..b")
            == "0.0 0.0",
        )
        s.L("A(40621)")
        # behind the end of the project
        s.L("r.SetMediaItemInfo_Value(r.GetMediaItem(0,0),'D_LENGTH',4)")
        s.reset()
        s.play(5.0)
        s.L('at(3.5) own("PLAY")')
        T.until(
            "it goes on behind the last region, as without the cycle", lambda: s.pos() > 4.8, s.pos
        )
        s.L("A(1016)")


def project(T):
    with song() as r:
        s = Song(T, r)
        s.reset()
        # undo and locks of the state
        n = s.L("return tostring(r.Undo_CanUndo2(0))")
        s.L('own("SKIP_CYCLE") own("SKIP_CYCLE")')
        T.check("no undo step", s.L("return tostring(r.Undo_CanUndo2(0))") == n)
        s.L(
            "r.Undo_BeginBlock() r.SetMediaTrackInfo_Value(r.GetTrack(0,0),'D_VOL',.5) r.Undo_EndBlock('x',-1) r.Undo_DoUndo2(0)"
        )
        T.check("Undo of something else leaves it on", s.L("return tostring(skips())") == "true")
        # what sets a new area
        s.L('r.SetMediaItemSelected(r.GetMediaItem(0,0),true) own("CYCLE_SELECTION")')
        T.check(
            "U makes a normal cycle",
            s.L("return tostring(skips())..r.GetSetRepeat(-1)") == "false1",
        )
        s.reset()
        for name, want in (
            ("CYCLE_RIGHT", "3.0 5.0"),
            ("CYCLE_DOUBLE", "3.0 7.0"),
            ("CYCLE_HALVE", "3.0 5.0"),
            ("CYCLE_LEFT", "1.0 3.0"),
        ):
            got = s.L(
                f'own("{name}") local a,b=r.GetSet_LoopTimeRange2(0,false,true,0,0,false) return string.format("%.1f %.1f",a,b)..tostring(skips())'
            )
            T.check(f"{name} moves the area that is skipped", got == want + "true", got)
        s.L("area(0,0)")
        r.rounds(6)
        s.L('own("SKIP_CYCLE")')
        T.check(
            "without locators: a hint and nothing else",
            s.L('return r.GetExtState("ReaPertinoLive","Tip")~="" and tostring(skips())') == "true",
        )
        s.reset()
        # recording: from before the area through it
        s.L(
            f'r.GetSetProjectInfo_String(0,"RECORD_PATH","{r.dir}/rec",true) r.InsertTrackAtIndex(1,false) local t=r.GetTrack(0,1) r.SetOnlyTrackSelected(t) r.SetMediaTrackInfo_Value(t,"I_RECMODE",1) r.CreateTrackSend(r.GetTrack(0,0),t) r.SetMediaTrackInfo_Value(t,"B_MAINSEND",0)'
        )
        s.check(
            "recording runs through the area, no second round", s.play(3.6, 'own("RECORD")'), []
        )
        T.until(
            "... and Skip Cycle is on again afterwards",
            lambda: s.L("return tostring(skips())") == "true",
        )
        got = s.L(
            "local t=r.GetTrack(0,1) local it=r.GetTrackMediaItem(t,0) return r.CountTrackMediaItems(t)..' '..string.format('%.1f',it and r.GetMediaItemInfo_Value(it,'D_POSITION') or -1)"
        )
        T.check("... one region from the playhead", got == "1 0.5", got)
        s.reset(start=0.5)
        s.check("REAPER's own record action too", s.play(3.6, "A(1013)"), [])
        T.until("... on again", lambda: s.L("return tostring(skips())") == "true")
        s.L("r.DeleteTrack(r.GetTrack(0,1))")
        # a mix of the whole project
        s.reset()
        s.L(
            f'for k,v in pairs{{RENDER_SETTINGS=0,RENDER_BOUNDSFLAG=1,RENDER_SRATE={SR},RENDER_CHANNELS=1,RENDER_ADDTOPROJ=0}} do r.GetSetProjectInfo(0,k,v,true) end r.GetSetProjectInfo_String(0,"RENDER_FILE","{r.dir}/out",true) r.GetSetProjectInfo_String(0,"RENDER_PATTERN","mix",true) r.GetSetProjectInfo_String(0,"RENDER_FORMAT","ZXZhdxgAAA==",true)'
        )
        s.L("A(42230)")
        T.until(
            "the project is rendered",
            lambda: os.path.exists(r.dir + "/out/mix.wav") and "Render" not in str(r.windows()),
            timeout=40,
        )
        with wave.open(r.dir + "/out/mix.wav") as w:
            T.check(
                "... whole, as Logic bounces it",
                abs(w.getnframes() - SECONDS * SR) < 10,
                w.getnframes(),
            )
        # saved with the project
        s.reset()
        p = r.dir + "/song.rpp"
        s.L(f'r.Main_SaveProjectEx(0,"{p}",0)')
        s.L("A(40859)")
        r.rounds(6)
        T.check("a new tab: not on there", s.L("return tostring(skips())") == "false")
        T.until(
            "... and nothing is dark",
            lambda: s.L('return r.GetThemeColor("col_tl_bgsel",0)') == "16777215",
        )
        # both tabs: it plays on in the first one
        s.L("r.SelectProjectInstance((r.EnumProjects(0)))")
        r.rounds(6)
        T.check("back in the first: on", s.L("return tostring(skips())") == "true")
        s.ear()
        s.L('own("PLAY")')
        s.L("local p=r.EnumProjects(1) r.SelectProjectInstance(p)")
        time.sleep(1.4)
        s.L("r.SelectProjectInstance((r.EnumProjects(0))) A(1016)")
        v = s.from_start(s.heard())
        j = jumps(v)
        T.check(
            "the other tab in front while it plays: the same jump",
            len(j) == 1 and abs(j[0][0] - SR) <= 1 and abs(j[0][1] - 3 * SR) <= 1,
            j,
        )
        s.L("r.SelectProjectInstance((r.EnumProjects(1))) A(40860)")
        s.L(f'r.Main_openProject("noprompt:{p}")')
        r.rounds(6)
        T.check("opened again: on", s.L("return tostring(skips())") == "true")
        s.check("... and it is skipped", s.play(3.4), [(1, 3)])


def alternatives(T):
    """a track with alternatives: only the active one is heard, and it jumps to the sample. Switching while it plays"""
    with song() as r:
        s = Song(T, r)
        module = f'dofile("{ROOT}/scripts/reapertino_alternatives.lua")'
        # B plays the same numbers half as loud, so what is heard tells which one it is
        s.L(
            f"""local t=r.GetTrack(0,0) local A={module} A.duplicate(t,A.new_groups())
            for i=0,r.CountTrackMediaItems(t)-1 do local it=r.GetTrackMediaItem(t,i) if r.GetMediaItemInfo_Value(it,"I_FIXEDLANE")==0 then r.SetMediaItemInfo_Value(it,"D_VOL",.5) end end
            r.SetOnlyTrackSelected(t) r.UpdateArrange()"""
        )
        active = lambda: s.L(f"return {module}.active_name(r.GetTrack(0,0))")

        def listen(on_the_way=lambda: None):
            """what is heard from 0.5 s on, over the area"""
            s.reset()
            s.ear()
            s.L('own("PLAY")')
            on_the_way()
            wait(lambda: s.pos() > 3.6, 12, 0.02)
            s.L("r.gmem_write(0,0) A(1016)")
            r.rounds(2)
            return s.heard()

        for name, share in (("B", 0.5), ("A", 1)):
            if active() != name:
                s.L('own("ALTERNATIVE_NEXT")')
            T.check(f"alternative {name} is active", active() == name, active())
            heard = [x / share for x in listen()]
            s.check(f"{name}: only this one is heard", jumps(s.from_start(heard)), [(1, 3)])

        def switch():
            wait(lambda: s.pos() > 0.7, 10, 0.01)
            s.L('own("ALTERNATIVE_NEXT")')

        heard = listen(switch)
        T.check("switched while it plays", active() == "B", active())
        # A has the numbers of the area from 1 s on, B half of them
        behind = [2 * x for x in heard if 1.5 * SR < x < 1.75 * SR]
        in_step = [b - a for a, b in zip(behind, behind[1:]) if abs(b - a - 1) < 0.2]
        T.check(
            "... behind the area B is heard, and nothing of it",
            len(in_step) > 0.3 * SR and max(heard) < 2 * SR,
            (len(in_step), max(heard) / SR),
        )
        T.check("Skip Cycle is still on", s.L("return tostring(skips())") == "true")


def signs(T, variant="dark13"):
    from PIL import Image

    with song(variant=variant) as r:
        s = Song(T, r)
        k = Keys(r.d, r)
        s.reset("4,8", skip=False)
        s.L("r.GetSet_ArrangeView2(0,true,0,0,0,20) r.SetOnlyTrackSelected(r.GetTrack(0,0))")
        r.rounds(12)
        P = lambda n: s.L(
            f'for i=0,499 do local a,_,v=r.ThemeLayout_GetParameter(i) if not a then return "?" end if a=="{n}" then return v end end'
        )
        out = os.environ.get("SKIP_PICTURES")
        shot = lambda n: r.shot((out or r.dir) + f"/{variant}-{n}.png")
        normal = Image.open(shot("cycle")).convert("RGB")
        r.xkey("focus:REAPER v7")
        k.press("equal")
        T.until("the key = switches it on", lambda: s.L("return tostring(skips())") == "true")
        T.until(
            "the button in the control bar shows it",
            lambda: P("lgSkip") == "1",
            lambda: P("lgSkip"),
        )
        T.until(
            "a tick in the menu",
            lambda: (
                s.L(
                    'return r.GetToggleCommandState(r.NamedCommandLookup("_RSREAPERTINO_SKIP_CYCLE"))'
                )
                == "1"
            ),
        )
        r.rounds(12)
        time.sleep(3)
        skip = Image.open(shot("skip")).convert("RGB")
        left, top = edges(r)[1:]
        width = 1903 - left
        x = lambda t: int(left + width * t / 20)
        y = top + 12
        light = lambda im, t: sum(im.getpixel((x(t), y + 5)))
        T.check(
            "the area is dark on the tracks, from 7.82 on",
            VERSION < 7082 or light(skip, 6) < light(normal, 6) * 0.75,
            (light(skip, 6), light(normal, 6)),
        )
        T.check(
            "beside it nothing changes",
            abs(light(skip, 2) - light(normal, 2)) < 6
            and abs(light(skip, 10) - light(normal, 10)) < 6,
        )
        strip = [skip.getpixel((x(6), top - d)) for d in range(1, 9)]
        T.check("the strip in the ruler is orange", (226, 112, 46) in strip, strip)
        before, after = (im.crop((550, 25, 850, 60)) for im in (normal, skip))
        T.check("another button", before.tobytes() != after.tobytes())
        orange = [
            px
            for px in range(550, 850)
            if skip.getpixel((px, 33 if variant == "dark13" else 34)) == (226, 112, 46)
        ]
        T.check("... orange, where the cycle button was", orange, orange)
        if orange:
            k.click(sum(orange) // len(orange), 42)
            T.until("a click on it: cycle off", lambda: s.L("return r.GetSetRepeat(-1)") == "0")
            T.until(
                "... nothing is dark any more",
                lambda: s.L('return r.GetThemeColor("col_tl_bgsel",0)') == "16777215",
            )
            r.rounds(12)
            shot("off")
        k.press("c")
        T.until(
            "C: on again, the locators are still swapped",
            lambda: s.L("return tostring(skips())") == "true",
        )
        k.raw("KP_Equal", 1)
        time.sleep(0.05)
        k.raw("KP_Equal", 0)
        T.until(
            "the = of the keypad: a normal cycle",
            lambda: s.L("return tostring(skips())..r.GetSetRepeat(-1)") == "false1",
        )
        T.until("the button is the usual one", lambda: P("lgSkip") == "0")
        r.rounds(12)
        time.sleep(3)
        again = Image.open(shot("again")).convert("RGB")
        box = (left, top - 40, 1900, top + 200)
        T.check(
            "the ruler and the tracks look as before",
            again.crop(box).tobytes() == normal.crop(box).tobytes(),
        )


if __name__ == "__main__":
    args = sys.argv[1:]
    T = Report("skip cycle " + " ".join(args))
    if args[0] == "signs":
        signs(T, *args[1:])
    else:
        {"sound": sound, "ways": ways, "project": project, "alternatives": alternatives}[args[0]](T)
    sys.exit(T.end())
