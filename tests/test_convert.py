#!/usr/bin/env python3
"""Regions that become an instrument track: Replace or Double Drum Track, Convert to New Sampler Track.

  test_convert.py drums|sampler|windows [dark13|classic]
drums: which notes come from which hits, for regions with an offset, a speed, a loop, stretch markers, a gain; sampler: the song sounds the same before and after; windows: keys and mouse."""

from project import *
from rendering import render
from test_bounce import KITB, differ, installed_, loud
from array import array
import math, shutil, wave

SR = 48000
SCRIPTS = ROOT + "/scripts/"
# seconds and strength of each hit in drums.wav, 6 s long
HITS = [(0.5, 1.0), (1.0, 0.5), (1.5, 1.0), (2.25, 0.25), (3.0, 1.0), (3.5, 0.02), (4.5, 0.5)]


def ringing(path):
    """two loud low hits that ring for long, each with a softer high one of another drum in its tail"""
    a = [0.0] * (3 * SR)
    for at, strength, hz, fall in (
        (0.5, 0.8, 70, 0.25),
        (0.8, 0.1, 1900, 0.02),
        (1.5, 0.8, 70, 0.25),
        (1.8, 0.1, 1900, 0.02),
    ):
        for i in range(int(0.9 * SR)):
            a[int(at * SR) + i] += (
                strength * math.sin(2 * math.pi * hz * i / SR + 1) * math.exp(-i / (fall * SR))
                if int(at * SR) + i < len(a)
                else 0
            )
    with wave.open(path, "wb") as f:
        f.setparams((1, 2, SR, 0, "NONE", ""))
        f.writeframes(array("h", [int(32767 * max(-1, min(1, v))) for v in a]).tobytes())


def sides(path):
    """two channels with hits at other times: .5 1.5 2.5 left, 1.0 2.0 right"""
    a = [0.0] * (2 * 3 * SR)
    for side, hz, times in ((0, 180, (0.5, 1.5, 2.5)), (1, 900, (1.0, 2.0))):
        for at in times:
            for i in range(int(0.15 * SR)):
                a[2 * (int(at * SR) + i) + side] = (
                    0.5 * math.sin(2 * math.pi * hz * i / SR + 1) * math.exp(-i / (0.03 * SR))
                )
    with wave.open(path, "wb") as f:
        f.setparams((2, 2, SR, 0, "NONE", ""))
        f.writeframes(array("h", [int(32767 * v) for v in a]).tobytes())


def drums(path):
    """decaying noisy hits with silence in between"""
    a = [0.0] * (6 * SR)
    noise = 12345
    for time_, strength in HITS:
        at = int(time_ * SR)
        for i in range(int(0.12 * SR)):
            noise = (noise * 1103515245 + 12345) & 0x7FFFFFFF
            v = 0.6 * math.sin(2 * math.pi * 180 * i / SR) + 0.3 * (noise / 0x40000000 - 1)
            a[at + i] += 0.9 * strength * v * math.exp(-i / (0.03 * SR))
    with wave.open(path, "wb") as f:
        f.setparams((1, 2, SR, 0, "NONE", ""))
        f.writeframes(array("h", [int(32767 * max(-1, min(1, v))) for v in a]).tobytes())


def many_channels(path, mono):
    """the same sound in the last of 64 channels, the others are silent"""
    with wave.open(mono) as f:
        one = array("h", f.readframes(f.getnframes()))
    a = array("h", bytes(2 * 64 * len(one)))
    a[63::64] = one
    with wave.open(path, "wb") as f:
        f.setparams((64, 2, SR, 0, "NONE", ""))
        f.writeframes(a.tobytes())


KIT_HERE = (
    KITB
    + r"""
local function drum(t,a,b,off) return wav(t,"drums.wav",a,b,off or 0,"Drums.wav") end
local function tset(it,k,v) r.SetMediaItemTakeInfo_Value(r.GetActiveTake(it),k,v) end
local function iset(it,k,v) r.SetMediaItemInfo_Value(it,k,v) end
local function wipe() for i=r.CountTracks(0),1,-1 do r.DeleteTrack(r.GetTrack(0,i-1)) end for i=r.CountTempoTimeSigMarkers(0),1,-1 do r.DeleteTempoTimeSigMarker(0,i-1) end local m=r.GetMasterTrack(0) for i=r.TrackFX_GetCount(m),1,-1 do r.TrackFX_Delete(m,i-1) end
  r.SetMediaTrackInfo_Value(m,"D_VOL",1) r.SetCurrentBPM(0,120,false) r.GetSet_LoopTimeRange2(0,true,true,0,0,false) r.GetSetRepeatEx(0,0) r.SetEditCurPos2(0,0,false,false)
  r.GetSetProjectInfo(0,"PROJECT_SRATE",48000,true) r.GetSetProjectInfo(0,"PROJECT_SRATE_USE",1,true) r.GetSetProjectInfo_String(0,"RECORD_PATH","Audio",true) end
local function notes(t) local o={} for i=0,r.CountTrackMediaItems(t)-1 do local x=r.GetTrackMediaItem(t,i) local k=r.GetActiveTake(x) local q={} if k and r.TakeIsMIDI(k) then for n=0,select(2,r.MIDI_CountEvts(k))-1 do local _,_,_,a,_,_,p,v=r.MIDI_GetNote(k,n) q[#q+1]=("%.2f:%d/%d"):format(r.MIDI_GetProjTimeFromPPQPos(k,a),p,v) end end
  o[#o+1]=("%.3f+%.3f "):format(r.GetMediaItemInfo_Value(x,"D_POSITION"),r.GetMediaItemInfo_Value(x,"D_LENGTH"))..table.concat(q," ") end return table.concat(o," | ") end
local function find_track(n) for i=0,r.CountTracks(0)-1 do local t=r.GetTrack(0,i) if select(2,r.GetTrackName(t))==n then return t end end end
local function pick_track(n) r.SelectAllMediaItems(0,false) r.SetOnlyTrackSelected(find_track(n)) end
local function pick_all(n) r.SelectAllMediaItems(0,false) local t=find_track(n) for i=0,r.CountTrackMediaItems(t)-1 do r.SetMediaItemSelected(r.GetTrackMediaItem(t,i),true) end end
-- saved and opened again, REAPER writes the tracks as it will after an Undo
local function again(name) local f=os.getenv("RP_OUT").."/again.rpp" r.Main_SaveProjectEx(0,f,0) r.Main_openProject("noprompt:"..f) end
local function alternative(t,x) r.SetMediaTrackInfo_Value(t,"I_FREEMODE",2) r.UpdateTimeline() iset(x,"I_FIXEDLANE",1) r.UpdateTimeline() r.SetMediaTrackInfo_Value(t,"C_LANEPLAYS:0",1) r.SetMediaTrackInfo_Value(t,"C_LANESCOLLAPSED",2) r.UpdateTimeline() end
local function base() r.Undo_EndBlock("base",-1) end
"""
)


@contextlib.contextmanager
def convert_lab():
    with lab(files=files("dark13"), ini={"undomaxmem": 256, "undomask": 0}) as r:
        r.close_about()
        drums(r.dir + "/drums.wav")
        ringing(r.dir + "/ringing.wav")
        sides(r.dir + "/sides.wav")
        many_channels(r.dir + "/many.wav", r.dir + "/drums.wav")
        p = Project(r)
        lua = p.lua
        p.lua = lambda c, timeout=60: lua(KIT_HERE + c, timeout)
        p.mix = lambda: render(r, (0, 12))
        yield p


def state(p):
    """without the names of the steps, the view and the selection, which Undo gives back only when
    Preferences say so"""
    x = dict(zip(PARTS, p.lua("return snap()").split("\1")))
    project = "\n".join(l for l in x["project"].split("\n") if not re.match(r"\s*SEL ", l))
    return {"project": project, "level": x["level"]}


def changed(before, after):
    return [line for part in before for line in diff(before, after, part)]


def undone(p, before):
    """one Undo -> what is not as before"""
    p.undo()
    return changed(before, state(p))


def same_notes(got, want, near=0.011):
    """the same regions and notes; times may differ by the rounding, velocities by 3"""
    number = re.compile(r"(-?[\d.]+):(\d+)/(\d+)")
    a, b = number.findall(got), number.findall(want)
    return (
        number.sub("", got).split() == number.sub("", want).split()
        and len(a) == len(b)
        and all(
            abs(float(x[0]) - float(y[0])) <= near
            and x[1] == y[1]
            and abs(int(x[2]) - int(y[2])) <= 3
            for x, y in zip(a, b)
        )
    )


def test_drums():
    rep = Report("convert drums")
    T = rep.check
    with convert_lab() as p:
        p.lua(f'D=dofile("{SCRIPTS}reapertino_drums.lua")')

        def go(what, song, want, options=""):
            """want: the notes on the new track, nil: nothing may happen"""
            p.lua(
                f'wipe() local t=add("Drums",0) {song} add("Last",0) again() r.Undo_BeginBlock() pick_track("Drums") base()'
            )
            A = state(p)
            q = p.lua(
                f"""local s,why=D.look() if not s then return "no: "..why end local l=D.Hits.listen(s.items) local n=0 while not l:step(.05) do n=n+1 if n>2000 then return "never" end end
                local o=D.normal() {options} NOTES=tostring(D.go(s,l.hits,o)) return NOTES"""
            )
            if want is None:
                T(
                    f"{what}: nothing changes",
                    q != "true" and not changed(A, state(p)),
                    q,
                )
                return
            name = p.lua(
                'local t=r.GetTrack(0,1) return select(2,r.GetTrackName(t)).."\\1"..notes(t)'
            )
            track, got = name.split("\1") if "\1" in name else (name, "")
            T(what, q == "true" and same_notes(got, want), (q, track, got, want))
            step = p.lua("return undo()").split("|")[0]
            T(
                f"{what}: one step, Undo gives back everything",
                step in ("ReaPertino: Replace drum track", "ReaPertino: Double drum track")
                and not undone(p, A),
                (step, changed(A, state(p))[:6]),
            )

        # the strength .5 is 6 dB softer: velocity 127*10^(-6/40)
        FULL = "0.50:36/127 1.00:36/90 1.50:36/127 2.25:36/64 3.00:36/127 4.50:36/90"
        go("a region", "drum(t,0,6)", "0.000+6.000 " + FULL)
        go(
            "Threshold -10 dB: only the loud ones",
            "drum(t,0,6)",
            "0.000+6.000 0.50:36/127 1.00:36/90 1.50:36/127 3.00:36/127 4.50:36/90",
            "o.threshold=-10",
        )
        go(
            "Threshold -40 dB: also the softest",
            "drum(t,0,6)",
            "0.000+6.000 0.50:36/127 1.00:36/90 1.50:36/127 2.25:36/64 3.00:36/127 3.50:36/18 4.50:36/90",
            "o.threshold=-40",
        )
        go(
            "Snare plays 38",
            "drum(t,0,1.2)",
            "0.000+1.200 0.50:38/127 1.00:38/90",
            'o.instrument="snare"',
        )
        go(
            "a note of its own",
            "drum(t,0,1.2)",
            "0.000+1.200 0.50:61/127 1.00:61/90",
            'o.instrument="snare" o.note=61',
        )
        go(
            "Offset 20 ms late",
            "drum(t,0,1.2)",
            "0.000+1.200 0.52:36/127 1.02:36/90",
            "o.offset=20",
        )
        go(
            "Offset 30 ms early, a region that begins with its hit: the MIDI region begins earlier",
            "drum(t,4,4.7,.5)",
            "3.970+0.730 3.97:36/127 4.47:36/90",
            "o.offset=-30",
        )
        go(
            "two regions, one with an offset: a region for each",
            "drum(t,1,3) drum(t,10,12,1)",
            "1.000+2.000 1.50:36/127 2.00:36/90 2.50:36/127 | 10.000+2.000 10.00:36/90 10.50:36/127 11.25:36/64",
        )
        go(
            "twice as fast",
            'local x=drum(t,2,5) tset(x,"D_PLAYRATE",2)',
            "2.000+3.000 2.25:36/127 2.50:36/90 2.75:36/127 3.13:36/64 3.50:36/127 4.25:36/90",
        )
        go(
            "a loop",
            'local x=drum(t,0,8,1.2) iset(x,"B_LOOPSRC",1)',
            "0.000+8.000 0.30:36/127 1.05:36/64 1.80:36/127 3.30:36/90 5.30:36/127 5.80:36/90 6.30:36/127 7.05:36/64 7.80:36/127",
        )
        go(
            "stretch markers: the hit at 1.0 comes at 1.25",
            "local x=drum(t,0,6) local k=r.GetActiveTake(x) r.SetTakeStretchMarker(k,-1,0,0) r.SetTakeStretchMarker(k,-1,1.25,1) r.SetTakeStretchMarker(k,-1,2,2) r.SetTakeStretchMarker(k,-1,6,6)",
            "0.000+6.000 0.63:36/127 1.25:36/90 1.63:36/127 2.25:36/64 3.00:36/127 4.50:36/90",
        )
        go(
            "a region that is 12 dB softer gives softer notes",
            'drum(t,0,1.2) local x=drum(t,2,3.2) iset(x,"D_VOL",.25)',
            "0.000+1.200 0.50:36/127 1.00:36/90 | 2.000+1.200 2.50:36/64 3.00:36/45",
        )
        go(
            "muted and locked regions stay out",
            'drum(t,0,1.2) iset(drum(t,2,3),"B_MUTE",1) iset(drum(t,4,5),"C_LOCK",1)',
            "0.000+1.200 0.50:36/127 1.00:36/90",
        )
        go(
            "another drum leaks into the tail of a loud one: with -12 dB it does not count",
            'wav(t,"ringing.wav",0,3,0,"Ring")',
            "0.000+3.000 0.50:36/127 1.50:36/127",
            "o.threshold=-12",
        )
        # both regions hear the hits from 1.0 to 3.0
        go(
            "two regions overlap by several hits: one note for each",
            "drum(t,0,3.2) drum(t,.9,6,.9)",
            "0.000+3.200 0.50:36/127 1.00:36/90 1.50:36/127 2.25:36/64 3.00:36/127 | 0.900+5.100 4.50:36/90",
        )
        go(
            "the region that comes first is 12 dB softer: the louder hit gives the velocity",
            'iset(drum(t,0,3.2),"D_VOL",.25) drum(t,.9,6,.9)',
            "0.000+3.200 0.50:36/64 1.00:36/90 1.50:36/127 3.00:36/127 | 0.900+5.100 2.25:36/64 4.50:36/90",
        )
        go(
            "the same with the louder one first",
            'drum(t,0,3.2) iset(drum(t,.9,6,.9),"D_VOL",.25)',
            "0.000+3.200 0.50:36/127 1.00:36/90 1.50:36/127 2.25:36/64 3.00:36/127 | 0.900+5.100 4.50:36/45",
        )
        go(
            "the regions of an alternative that is not shown stay out",
            "drum(t,0,1.2) alternative(t,drum(t,2,3))",
            "0.000+1.200 0.50:36/127 1.00:36/90",
        )
        for mode, side, want in (
            (0, "both sides", "0.50:36/127 1.00:36/127 1.50:36/127 2.00:36/127 2.50:36/127"),
            (2, "both sides as one", "0.50:36/127 1.00:36/127 1.50:36/127 2.00:36/127 2.50:36/127"),
            (3, "only the left side", "0.50:36/127 1.50:36/127 2.50:36/127"),
            (4, "only the right side", "1.00:36/127 2.00:36/127"),
        ):
            go(
                f"a region that plays {side} of its file",
                f'tset(wav(t,"sides.wav",0,3,0,"Sides"),"I_CHANMODE",{mode})',
                "0.000+3.000 " + want,
            )
        go(
            "a file with 64 channels",
            'wav(t,"many.wav",0,3.2,0,"Many")',
            "0.000+3.200 0.50:36/127 1.00:36/90 1.50:36/127 2.25:36/64 3.00:36/127",
        )
        go("only silence", "drum(t,0,.4)", None)
        go("no audio regions", "midi(t,0,2,'x')", None)
        # muted or not, and where the track goes
        for mode, muted in (("replace", "1"), ("double", "0")):
            p.lua(
                'wipe() add("Stack",1) local t=add("Drums",-1) drum(t,0,3) add("Last",0) again() r.Undo_BeginBlock() pick_track("Drums") base()'
            )
            x = p.lua(
                f"""local s=D.look() local l=D.Hits.listen(s.items) while not l:step(.05) do end local o=D.normal() o.mode="{mode}" o.instrument="snare" D.go(s,l.hits,o) local t=r.GetTrack(0,2)
                return select(2,r.GetTrackName(t)).." "..r.GetTrackDepth(t).." "..tostring(r.IsTrackSelected(t)).." "..math.floor(r.GetMediaItemInfo_Value(r.GetTrackMediaItem(r.GetTrack(0,1),0),"B_MUTE")).." "..r.CountTracks(0)"""
            )
            T(
                f"{mode}: the new track is below, in the same stack",
                x == f"Drums Snare 1 true {muted} 4",
                x,
            )
        # what the new track does not replace goes on sounding
        p.lua(
            'wipe() local t=add("Drums",0) drum(t,0,3) iset(drum(t,8,11),"D_VOL",.01) again() wav(find_track("Drums"),"not there.wav",4,7) r.UpdateTimeline() r.Undo_BeginBlock() pick_track("Drums") base()'
        )
        A = state(p)
        x = p.lua(
            """local s=D.look() local l=D.Hits.listen(s.items) while not l:step(.05) do end local done=D.go(s,l.hits,D.normal()) local o={tostring(done)}
            for i=0,2 do o[#o+1]=math.floor(r.GetMediaItemInfo_Value(r.GetTrackMediaItem(r.GetTrack(0,0),i),"B_MUTE")) end return table.concat(o," ").." "..notes(r.GetTrack(0,1))"""
        )
        T(
            "replace: a region whose file is missing is not muted, one that is too soft is",
            x.startswith("true 1 0 1 0.000+3.000") and "|" not in x,
            x,
        )
        T("... one Undo gives back everything", not undone(p, A), changed(A, state(p))[:6])
        x = p.lua(
            """wipe() local t=add("Drums",0) drum(t,0,3) r.SetMediaTrackInfo_Value(t,"I_PLAY_OFFSET_FLAG",0) r.SetMediaTrackInfo_Value(t,"D_PLAY_OFFSET",.03) pick_track("Drums") base()
            local s=D.look() local l=D.Hits.listen(s.items) while not l:step(.05) do end local o=D.normal() o.mode="double" D.go(s,l.hits,o) local new=r.GetTrack(0,1) return ("%.3f %d"):format(r.GetMediaTrackInfo_Value(new,"D_PLAY_OFFSET"),r.GetMediaTrackInfo_Value(new,"I_PLAY_OFFSET_FLAG"))"""
        )
        T("a track with a delay: the notes come as late as the drums", x == "0.030 0", x)
        # one of two regions is deleted while the ear works
        p.lua(
            'wipe() local t=add("Drums",0) drum(t,0,3) drum(t,4,7) again() pick_track("Drums") base()'
        )
        x = p.lua(
            """local s=D.look() local l=D.Hits.listen(s.items) local gone,region=l.regions[1],s.items[1] r.DeleteTrackMediaItem(r.GetMediaItemTrack(region),region)
            for i=1,2000 do if l:step(.05) then break end end local tops,lows,ready=D.Hits.wave(gone,0,1,10) return tostring(l.done).." "..#l.hits[1].." "..tostring(#l.hits[2]>0).." "..#tops..tostring(ready)"""
        )
        T("a region that is gone has no hits, the other one has", x == "true 0 true 0true", x)
        # a region that cannot be heard is not one without hits: a missing file, and an error while the ear
        # listens, which comes out once
        shutil.copy(p.r.dir + "/drums.wav", p.r.dir + "/tired.wav")
        x = p.lua(
            """wipe() local t=add("Drums",0) drum(t,0,3) wav(t,"not there.wav",4,7) wav(t,"tired.wav",8,11) drum(t,12,12.3) pick_track("Drums")
            local l,peaks=D.Hits.listen(D.look().items),r.PCM_Source_GetPeaks r.PCM_Source_GetPeaks=function(source,...) if source==l.regions[3].source then error("REAPER is tired") end return peaks(source,...) end
            local errors=0 for i=1,2000 do local ok,ready=pcall(l.step,l,.05) if not ok then errors=errors+1 elseif ready then break end end r.PCM_Source_GetPeaks=peaks
            local o={} for i,h in ipairs(l.hits) do o[i]=#h..": "..tostring(h.fault) end local count,why=l:not_heard() return table.concat(o,", ")..". "..count.." "..why.." "..errors"""
        )
        T(
            "regions that cannot be heard say why, one that is silent has no hits",
            x
            == "4: nil, 0: The file is missing or offline, 0: Listening to the audio failed, 0: nil. 2 The file is missing or offline 1",
            x,
        )
        # the picture in the window
        for what, song in (
            ("a region with an offset", "drum(t,1,5,.4)"),
            ("twice as fast", 'tset(drum(t,2,5),"D_PLAYRATE",2)'),
            ("a loop", 'local x=drum(t,0,17,1.2) iset(x,"B_LOOPSRC",1)'),
            (
                "stretch markers",
                "local x=drum(t,0,6) local k=r.GetActiveTake(x) for _,q in ipairs{{0,0},{1.4,1,.5},{2,2},{4.4,4.8},{6,6}} do r.SetTakeStretchMarker(k,-1,q[1],q[2]) end r.SetTakeStretchMarkerSlope(k,1,.5)",
            ),
        ):
            x = p.lua(
                f"""wipe() local t=add("Drums",0) {song} pick_track("Drums") local l=D.Hits.listen(D.look().items) while not l:step(.05) do end
                local g=l.regions[1] local a,b,up,ready=g.start,g.start+g.length repeat up,_,ready=D.Hits.wave(g,a,b,400) until ready
                local o,loudest={{}},-99 for _,h in ipairs(l.hits[1]) do loudest=math.max(loudest,h.loud) end
                for _,h in ipairs(l.hits[1]) do if h.loud>loudest-15 then local c=math.floor((h.time-a)/(b-a)*400)+1 local top=0 for i=math.max(1,c-1),math.min(400,c+1) do top=math.max(top,up[i]) end o[#o+1]=("%.2f:%.2f"):format(h.time,top/10^(h.loud/20)) end end return table.concat(o," ")"""
            )
            heights = [float(q.split(":")[1]) for q in x.split()]
            T(
                f"the picture of {what}: the waveform stands where its hits are",
                len(heights) >= 5 and min(heights) > 0.8,
                x,
            )
        # what is remembered
        x = p.lua(
            'local o=D.normal() o.instrument="tom" o.threshold=-12 o.offset=-3 o.mode="double" o.note=50 D.write(o) local n=D.read() local s=("%s %s %d %d %d"):format(n.instrument,n.mode,n.threshold,n.note,n.offset) r.SetExtState("ReaPertino","drums","rubbish",false) local m=D.read() return s.." "..m.instrument..m.threshold'
        )
        T("the choices are remembered, rubbish is not", x == "tom double -12 50 -3 kick-24", x)
        x = p.lua(
            'r.SetExtState("ReaPertino","drums","cowbell double -12 50 -3",false) return D.read().instrument'
        )
        T("an instrument that does not exist counts as rubbish", x == "kick", x)
    return rep.end()


def test_sampler():
    rep = Report("convert sampler")
    T = rep.check
    with convert_lab() as p:
        p.lua(f'S_=dofile("{SCRIPTS}reapertino_sampler.lua")')
        CONVERT = """local s,why=S_.look() if not s then return "no: "..why end local o=S_.normal() %s local hits if o.zones=="transients" then local l=S_.Hits.listen(s.items) while not l:step(.05) do end hits=l.hits end
          local z=S_.zones(s,o,hits) local w=S_.go(s,z,o,"Kit") return tostring(w).." "..#z"""

        def go(what, song, zones, options="", want=None, limit=0.002, new_file=False):
            p.lua(
                f'wipe() local t=add("Drums",0) {song} again() r.Undo_BeginBlock() pick_all("Drums") base()'
            )
            A = state(p)
            before = p.mix()
            q = p.lua(CONVERT % options)
            T(f"{what}: {zones} zones", q == f"nil {zones}", q)
            after = p.mix()
            d = differ(before, after)
            T(
                f"{what}: it sounds the same",
                loud(before) > 0.05 and d[0] < limit,
                (d, loud(before), loud(after)),
            )
            x = p.lua(
                'local t=find_track("Kit") local f=select(2,r.TrackFX_GetNamedConfigParm(t,0,"FILE0")) return r.TrackFX_GetCount(t).."\\1"..notes(t).."\\1"..f:match("[^/]*$").."\\1"..undo()'
            ).split("\1")
            T(f"{what}: one plug-in each", x[0] == str(zones), x)
            T(
                f"{what}: {'a new file' if new_file else 'the file of the region itself'}",
                (x[2] not in ("drums.wav", "sides.wav")) == new_file,
                x[2],
            )
            if want:
                T(f"{what}: the notes", same_notes(x[1], want), (x[1], want))
            left = undone(p, A)
            T(
                f"{what}: one step",
                x[3].split("|")[0] == "ReaPertino: Convert to new sampler track" and not left,
                (x[3], left),
            )

        go("a region", "drum(t,0,6)", 1, want="0.000+6.000 0.00:36/100")
        go(
            "three regions, in the order of time",
            'for _,q in ipairs{{1,3,1},{5,6,.4},{3.5,4.5,2}} do local x=drum(t,q[1],q[2],q[3]) iset(x,"D_FADEINLEN",0) iset(x,"D_FADEOUTLEN",0) end',
            3,
            want="1.000+5.000 1.00:36/100 3.50:37/100 5.00:38/100",
        )
        go(
            "gain and fader",
            'iset(drum(t,0,3),"D_VOL",.5) r.SetMediaTrackInfo_Value(t,"D_VOL",.7) r.SetMediaTrackInfo_Value(t,"D_PAN",-.5)',
            1,
        )
        go(
            "a slower region: a new file",
            'local x=drum(t,0,6) tset(x,"D_PLAYRATE",.8)',
            1,
            new_file=True,
            limit=0.01,
        )
        go(
            "a loop: a new file",
            'local x=drum(t,1,9,2) iset(x,"B_LOOPSRC",1)',
            1,
            new_file=True,
            limit=0.01,
        )
        go(
            "a long fade: a new file",
            'iset(drum(t,0,5),"D_FADEINLEN",2)',
            1,
            new_file=True,
            limit=0.01,
        )
        go(
            "automation of the region: a new file",
            'local x=drum(t,0,3) r.SelectAllMediaItems(0,false) r.SetMediaItemSelected(x,true) r.Main_OnCommand(40693,0) local e=r.GetTakeEnvelopeByName(r.GetActiveTake(x),"Volume") r.InsertEnvelopePoint(e,0,r.ScaleToEnvelopeMode(r.GetEnvelopeScalingMode(e),1),0,0,false,true) r.InsertEnvelopePoint(e,3,r.ScaleToEnvelopeMode(r.GetEnvelopeScalingMode(e),.2),0,0,false,true) r.Envelope_SortPoints(e)',
            1,
            new_file=True,
            limit=0.01,
        )
        go("a muted region stays out", 'drum(t,0,3) iset(drum(t,3,6,3),"B_MUTE",1)', 1)
        go(
            "a region of an alternative that is not shown stays out",
            "drum(t,0,3) alternative(t,drum(t,3,6,3))",
            1,
        )
        FADER = 'r.SetMediaTrackInfo_Value(t,"D_VOL",.2)'
        go(
            "12 dB louder than its file, and one that is not",
            f'iset(drum(t,0,3),"D_VOL",4) drum(t,3.2,6,3.2) {FADER}',
            2,
        )
        go(
            "12 dB louder with a long fade: the new file is not cut off",
            f'local x=drum(t,0,3) iset(x,"D_VOL",4) iset(x,"D_FADEINLEN",.3) {FADER}',
            1,
            new_file=True,
            limit=0.01,
        )
        go(
            "12 dB louder and turned over, by its take",
            f'tset(drum(t,0,3),"D_VOL",-4) {FADER}',
            1,
            new_file=True,
            limit=0.01,
        )
        go(
            "12 dB louder into an effect that ends at 0 dB",
            f'local x=drum(t,0,3) iset(x,"D_VOL",4) r.TakeFX_AddByName(r.GetActiveTake(x),"JS: utility/volume",1) {FADER}',
            1,
            new_file=True,
            limit=0.01,
        )
        go(
            "louder than 0 dB behind an effect",
            f'local x=drum(t,0,3) iset(x,"D_VOL",4) r.TakeFX_AddByName(r.GetActiveTake(x),"ReaEQ",1) {FADER}',
            1,
            new_file=True,
            limit=0.01,
        )
        go(
            "louder than 0 dB because all takes play",
            f'local x=drum(t,0,3) local k=r.AddTakeToMediaItem(x) r.SetMediaItemTake_Source(k,r.PCM_Source_CreateFromFile(os.getenv("RP_OUT").."/drums.wav")) iset(x,"B_ALLTAKESPLAY",1) {FADER}',
            1,
            new_file=True,
            limit=0.01,
        )
        T(
            "the format for glued files is as before",
            p.lua(
                'local o={} for _,n in ipairs{"OPENCOPY_CFGIDX","APPLYFX_FORMAT"} do o[#o+1]=select(2,r.GetSetProjectInfo_String(0,n,"",false)) end return table.concat(o,"|")'
            )
            == "0|",
        )
        SIDES = 'wav(t,"sides.wav",0,3,0,"Sides")'
        for what, name, value in (
            ("the phase", "B_PHASE", 1),
            ("the width", "D_WIDTH", 0.2),
        ):
            go(f"{what} of the track", f'{SIDES} r.SetMediaTrackInfo_Value(t,"{name}",{value})', 1)
        go(
            "the delay of the track",
            f"{SIDES} for k,v in pairs{{I_PLAY_OFFSET_FLAG=0,D_PLAY_OFFSET=.03}} do r.SetMediaTrackInfo_Value(t,k,v) end",
            1,
        )
        go(
            "a pan for each side",
            f"{SIDES} for k,v in pairs{{I_PANMODE=6,D_DUALPANL=.3,D_DUALPANR=-.8}} do r.SetMediaTrackInfo_Value(t,k,v) end",
            1,
        )
        go(
            "all takes play: a new file",
            'local x=drum(t,0,3) local k=r.AddTakeToMediaItem(x) r.SetMediaItemTake_Source(k,r.PCM_Source_CreateFromFile(os.getenv("RP_OUT").."/sides.wav")) r.SetActiveTake(k) iset(x,"B_ALLTAKESPLAY",1)',
            1,
            new_file=True,
            limit=0.01,
        )
        # from the hits: the notes stand on them
        p.lua(
            'wipe() local t=add("Drums",0) drum(t,1,7) again() r.Undo_BeginBlock() pick_all("Drums") base()'
        )
        before = p.mix()
        q = p.lua(CONVERT % 'o.zones="transients" o.low=48')
        x = p.lua('return notes(find_track("Kit"))')
        starts = [float(a) for a in re.findall(r"([\d.]+):\d+/", x)]
        T(
            "from hits: a note on each, and one for what is before the first",
            starts
            and starts[0] == 1
            and all(any(abs(s - 1 - h) < 0.02 for s in starts) for h, v in HITS if v > 0.1),
            (q, x),
        )
        pitches = [int(a) for a in re.findall(r":(\d+)/", x)]
        T(
            "from hits: one note after the other from the lowest",
            pitches == list(range(48, 48 + len(pitches))),
            pitches,
        )
        after = p.mix()
        T("from hits: it sounds the same", differ(before, after)[0] < 0.01, differ(before, after))
        # what cannot be done
        for what, song, options in (
            ("more zones than notes", "drum(t,0,1) drum(t,1,2) drum(t,2,3)", "o.low=60 o.high=61"),
            ("only MIDI regions", 'midi(t,0,2,"x")', ""),
            ("a locked region", 'iset(drum(t,0,2),"C_LOCK",1)', ""),
            ("a muted region", 'iset(drum(t,0,2),"B_MUTE",1)', ""),
        ):
            p.lua(
                f'wipe() local t=add("Drums",0) {song} again() r.Undo_BeginBlock() pick_all("Drums") base()'
            )
            A = state(p)
            q = p.lua(CONVERT % options)
            T(
                f"{what}: nothing changes",
                not q.startswith("nil") and not changed(A, state(p)),
                q,
            )
        p.lua(
            'wipe() local t=add("Drums",0) drum(t,0,2) sel=wav(t,"sides.wav",2,4,0,"Sides") r.SelectAllMediaItems(0,false) r.SetMediaItemSelected(sel,true) r.Main_OnCommand(40440,0) pick_all("Drums") r.Undo_BeginBlock() base()'
        )
        A = state(p)
        q = p.lua(CONVERT % "")
        T(
            "one of two files is offline: nothing changes",
            q == "no: A file is missing or offline" and not changed(A, state(p)),
            q,
        )
    return rep.end()


def window_of(L, title):
    v = L(
        f'local h=r.BR_Win32_FindWindowEx("0","0","","{title}",false,true) if not h then return "" end local _,a,b,c,d=r.BR_Win32_GetWindowRect(h) return ("%d %d %d %d"):format(a,b,c,d)'
    )
    return tuple(map(int, v.split())) if v else None


def test_windows(variant="dark13"):
    rep = Report(f"convert windows {variant}")
    T = rep.check
    shots = os.environ.get("REAPERTINO_SHOTS")
    with installed_(variant=variant) as r:
        r.close_about()
        drums(r.dir + "/drums.wav")
        p = Project(r)
        L = lambda c: p.lua(KIT_HERE + c, 60)
        k = Keys(r.d, r)
        k.numlock()

        def scene():
            L(
                'wipe() local t=add("Drums",0) drum(t,0,6) drum(t,8,14) add("Last",0) pick_track("Drums") r.SetMediaItemSelected(r.GetTrackMediaItem(t,0),true) r.SetMediaItemSelected(r.GetTrackMediaItem(t,1),true) r.TrackList_AdjustWindows(false) r.Undo_BeginBlock() base() r.BR_Win32_SetFocus(r.GetMainHwnd()) r.SetCursorContext(1,nil)'
            )

        def shot(name):
            time.sleep(0.5)
            if shots:
                r.shot(f"{shots}/{name}-{variant}.png")

        library = lambda: L(
            'return tostring(r.GetToggleCommandState(r.NamedCommandLookup("_RSREAPERTINO_LIBRARY")))'
        )
        track = lambda i: L(f"local t=r.GetTrack(0,{i}) return select(2,r.GetTrackName(t))")
        DRUMS, SAMPLER = "Replace or Double Drum Track", "Convert to New Sampler Track"

        scene()
        k.press("ctrl+d", seen=False)
        T("Super+D opens the window", bool(wait(lambda: window_of(L, DRUMS), 6)), r.windows())
        shot("drums")
        k.press("ctrl+d", seen=False)
        T(
            "... and closes it",
            wait(lambda: not window_of(L, DRUMS), 5) is not False and not window_of(L, DRUMS),
        )
        time.sleep(1.1)
        T("... nothing has changed", L("return undo()").startswith("base"), L("return undo()"))
        k.press("ctrl+d", seen=False)
        wait(lambda: window_of(L, DRUMS), 6)
        time.sleep(1)
        # Instrument: Snare. Mode: Doubling
        for key in ("down", "tab", "right", "enter"):
            k.press(key, seen=False)
            time.sleep(0.2)
        wait(lambda: L("return undo()").startswith("ReaPertino: Double"), 8)
        x = L(
            'return undo().."\\1"..notes(r.GetTrack(0,1)).."\\1"..r.GetMediaItemInfo_Value(it("Drums",1),"B_MUTE")'
        ).split("\1")
        T(
            "arrows and Return: Snare, Doubling",
            x[0].startswith("ReaPertino: Double drum track")
            and track(1) == "Drums Snare"
            and x[1].count(":38/") == 12
            and x[2] == "0.0",
            x,
        )
        T("the Library opens for the sound", wait(lambda: float(library()) == 1, 6), library())
        shot("drums-after")
        L(
            'if r.GetToggleCommandState(r.NamedCommandLookup("_RSREAPERTINO_LIBRARY"))==1 then r.Main_OnCommand(r.NamedCommandLookup("_RSREAPERTINO_LIBRARY"),0) end'
        )
        time.sleep(1)

        scene()
        k.press("ctrl+e", seen=False)
        T("Super+E opens the window", bool(wait(lambda: window_of(L, SAMPLER), 6)), r.windows())
        shot("sampler")
        k.press("escape", seen=False)
        T(
            "... Escape closes it",
            wait(lambda: not window_of(L, SAMPLER), 5) is not False
            and L("return undo()").startswith("base"),
            L("return undo()"),
        )
        time.sleep(1.1)
        k.press("ctrl+e", seen=False)
        wait(lambda: window_of(L, SAMPLER), 6)
        time.sleep(0.6)
        for key in ("right", "tab", "k", "i", "t"):
            k.press(key, seen=False)
            time.sleep(0.2)
        time.sleep(1)
        shot("sampler-hits")
        k.press("enter", seen=False)
        wait(lambda: L("return undo()").startswith("ReaPertino: Convert"), 10)
        x = L(
            'return undo().."\\1"..r.TrackFX_GetCount(r.GetTrack(0,1)).."\\1"..notes(r.GetTrack(0,1)).."\\1"..r.GetMediaItemInfo_Value(it("Drums",1),"B_MUTE")'
        ).split("\1")
        T(
            "Transient Markers, a typed name, Return",
            track(1) == "kit" and int(float(x[1])) >= 12 and x[3] == "1.0",
            (track(1), x),
        )
        shot("sampler-after")
        T("no script error", "ReaScript" not in str(r.windows()), r.windows())
    return rep.end()


PARTS_ = {"drums": test_drums, "sampler": test_sampler, "windows": test_windows}
if __name__ == "__main__":
    a = sys.argv[1:] or ["drums"]
    sys.exit(PARTS_[a[0]](*a[1:]))
