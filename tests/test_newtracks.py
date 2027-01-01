#!/usr/bin/env python3
"""The New Tracks window (scripts/reapertino_newtracks.lua makes the tracks, scripts/reapertino_panel_newtracks.lua is the window).
  test_newtracks.py engine|load|sounds|window|modal|handover|look [classic]|wm|bare
engine: what each choice makes, exactly, and one step for Undo; load: instruments that take long, that fail, that are stopped; sounds: a favorite of the Library; window: every field with mouse and keys;
modal: nothing happens when it is cancelled, the keyboard comes and goes back; look: places and centred text at 100, 150 and 200%, both looks; wm: under i3 with a private
configuration (skipped without i3); bare: without SWS, without instruments, without an audio device"""

from project import *
from PIL import Image
import itertools, json, re, subprocess

MOD = ROOT + "/scripts/reapertino_newtracks.lua"
# an interface with eight inputs and six outputs, two MIDI outputs, and instruments of our own.
# "Slow" needs a third of a second, "Broken" is in REAPER's list but does not start
FAKE = r"""if not FAKED then FAKED=true local r=reaper INS,OUTS,MIDIS,DEVICE=8,6,{[0]="Prophet Rev2",[2]="MIDI Mix 4"},"Scarlett 18i8 USB"
r.GetNumAudioInputs=function() return INS end r.GetNumAudioOutputs=function() return OUTS end r.GetInputChannelName=function(i) return i<INS and "Analog In "..i+1 or nil end r.GetOutputChannelName=function(i) return i<OUTS and "Line Out "..i+1 or nil end
r.GetNumMIDIOutputs=function() return 4 end r.GetMIDIOutputName=function(i) return MIDIS[i]~=nil,MIDIS[i] or "" end r.GetAudioDeviceInfo=function() return DEVICE~="",DEVICE end
local own={"VST3i: Slow One (Test)","VST3i: Broken (Test)","VST3i: Fast (Test)","VST3: No Instrument (Test)"} r.EnumInstalledFX=function(i) local n=own[i+1] if n then return true,n,"/x/"..i end return false end
local function wait_() local e=r.time_precise()+.35 repeat until r.time_precise()>e end local put=r.SetTrackStateChunk r.SetTrackStateChunk=function(t,s,u) if SLOW and s:find("ReaSynth") then wait_() end return put(t,s,u) end
local add=r.TrackFX_AddByName r.TrackFX_AddByName=function(t,n,rec,how) if n:find("Broken") then return -1 end SLOW=n:find("Slow") if SLOW then wait_() end return add(t,(n:find("Slow") or n:find("Fast")) and "ReaSynth" or n,rec,how) end end
"""
KITN = r"""
function info(i) local t=T(i) local o={} for _,k in ipairs{"I_RECINPUT","I_RECMON","I_RECARM","B_AUTO_RECARM","B_MAINSEND","I_MIDIHWOUT","I_CUSTOMCOLOR"} do o[#o+1]=k.."="..math.floor(r.GetMediaTrackInfo_Value(t,k)) end
  for s=0,r.GetTrackNumSends(t,1)-1 do o[#o+1]="hw="..math.floor(r.GetTrackSendInfo_Value(t,1,s,"I_DSTCHAN")) end return select(2,r.GetTrackName(t)).."|"..table.concat(o," ").."|"..r.TrackFX_GetCount(t) end
"""
AUDIO, GREEN = 52 << 16 | 120 << 8 | 212 | 1 << 24, 58 << 16 | 166 << 8 | 85 | 1 << 24


def want(name, rec=0, mon=0, arm=0, auto=0, main=1, midi=-1, color=AUDIO, hw="", fx=0):
    return (
        f"{name}|I_RECINPUT={rec} I_RECMON={mon} I_RECARM={arm} B_AUTO_RECARM={auto} B_MAINSEND={main} I_MIDIHWOUT={midi} I_CUSTOMCOLOR={color}"
        + (f" hw={hw}" if hw != "" else "")
        + f"|{fx}"
    )


ALL = 4096 | 63 << 5


def inst(name, **k):
    return want(name, **{**dict(rec=ALL, mon=1, arm=1, auto=1, color=GREEN), **k})


def engine():
    T = Report("new tracks engine")
    ck = T.check
    with project_lab(only=("one", "hidden")) as p:
        L = lambda c, **k: p.lua(KITN + c, **k)
        L(FAKE + f'NT=dofile("{MOD}")')

        def make(o, n=1, base="", load="one", at=3):
            """the tracks that come out, from the saved project with track `at` selected"""
            p.load(load)
            L(
                f'tsel({at}) r.Main_OnCommand(40914,0) r.Undo_BeginBlock2(0) r.AddProjectMarker2(0,false,99,0,"redo",77,0) r.Undo_EndBlock2(0,"redo",8) r.Undo_DoUndo2(0)'
            )
            a = p.snap()
            res = L(
                f'r.SetExtState("ReaPertino","new_tracks","{base}",false) local o=NT.read() for k,v in pairs({o}) do o[k]=v end local j=NT.start(o,{n}) while NT.step(j) do end return tostring(j.fault).." "..r.CountTracks(0)'
            )
            f, m = res.rsplit(" ", 1)
            new = int(m) - 12
            return (
                f,
                new,
                [L(f"return info({at + 1 + i})") for i in range(max(0, new))],
                a,
                p.snap(),
            )

        def same(what, o, w, n=1, step=None, **k):
            f, new, got, a, b = make(o, n, **k)
            ck(f"{what}: made", f == "nil" and new == len(w), (f, new))
            [
                ck(f"{what}: track {i + 1}", g == x, f"got {g} wanted {x}")
                for i, (g, x) in enumerate(zip(got, w))
            ]
            if step:
                ck(
                    f"{what}: one step with its name",
                    b["undo"] == f"ReaPertino: {step}|nil",
                    b["undo"],
                )
            p.undo()
            c = p.snap()
            ck(
                f"{what}: one Undo takes back all",
                not diff(a, c) and not diff(a, c, "view") and c["undo"].startswith("nil|"),
                (diff(a, c), diff(a, c, "view"), c["undo"]),
            )
            p.redo()
            d = p.snap()
            q = [
                x
                for x in diff(b, d, most=99)
                if not re.search(" REC |LANEREC -1 -1 -1 0|<FXCHAIN$|\\+ >$", x)
            ]
            ck(f"{what}: Redo brings them again", not q, q)
            return b

        same("audio", '{kind="audio"}', [want("Audio 1")], step="New audio track")
        same(
            "several audio tracks",
            '{kind="audio"}',
            [want(f"Audio {i + 1}", rec=i) for i in range(4)],
            4,
            "New audio tracks (4)",
        )
        same(
            "no ascending inputs",
            '{kind="audio",input_up=false,input=2}',
            [want(f"Audio {i + 1}", rec=2) for i in range(3)],
            3,
        )
        same(
            "stereo, ascending",
            '{kind="audio",stereo=true,input=2,monitor=true,arm=true}',
            [want(f"Audio {i + 1}", rec=1024 | 2 + 2 * i, mon=1, arm=1) for i in range(3)],
            3,
        )
        same(
            "more tracks than inputs",
            '{kind="audio",input=6}',
            [
                want("Audio 1", rec=6),
                want("Audio 2", rec=7),
                want("Audio 3", rec=-1),
                want("Audio 4", rec=-1),
            ],
            4,
        )
        same(
            "more tracks than stereo inputs",
            '{kind="audio",stereo=true,input=6}',
            [want("Audio 1", rec=1024 | 6), want("Audio 2", rec=-1)],
            2,
        )
        same(
            "no input",
            '{kind="audio",input=-1}',
            [want(f"Audio {i + 1}", rec=-1) for i in range(2)],
            2,
        )
        same("no output", '{kind="audio",out="none"}', [want("Audio 1", main=0)])
        same(
            "a hardware output",
            '{kind="audio",out="hw",out_ch=2}',
            [want(f"Audio {i + 1}", rec=i, main=0, hw=2) for i in range(2)],
            2,
        )
        same(
            "ascending outputs, stereo",
            '{kind="audio",out="hw",out_ch=2,out_up=true}',
            [
                want("Audio 1", rec=0, main=0, hw=2),
                want("Audio 2", rec=1, main=0, hw=4),
                want("Audio 3", rec=2, main=0),
            ],
            3,
        )
        same(
            "ascending outputs, mono",
            '{kind="audio",out="hw",out_ch=4,out_stereo=false,out_up=true}',
            [want("Audio 1", main=0, hw=1024 | 4), want("Audio 2", rec=1, main=0, hw=1024 | 5)],
            2,
        )
        same(
            "software instrument",
            '{kind="inst"}',
            [inst("Inst 1")],
            step="New software instrument track",
        )
        same(
            "... several: only the selected one is armed",
            '{kind="inst"}',
            [inst("Inst 1"), inst("Inst 2", arm=0), inst("Inst 3", arm=0)],
            3,
            "New software instrument tracks (3)",
        )
        same(
            "with an instrument",
            '{kind="inst",inst="fx:VST3i: Fast (Test)",inst_name="Fast"}',
            [inst("Inst 1", fx=1), inst("Inst 2", arm=0, fx=1)],
            2,
        )
        same(
            "the settings of other kinds do not count",
            '{kind="inst",input=3,arm=false,monitor=false,stereo=true,dest=2,channel=4}',
            [inst("Inst 1")],
        )
        same(
            "... for audio neither",
            '{kind="audio",inst="fx:VST3i: Fast (Test)",dest=2,channel=4}',
            [want("Audio 1")],
        )
        same(
            "pattern",
            '{kind="pattern",inst="fx:VST3i: Fast (Test)"}',
            [inst("Inst 1", fx=1)],
            step="New pattern track",
        )
        same("external MIDI", '{kind="midi"}', [inst("Inst 1")], step="New external MIDI track")
        same(
            "... with a destination and ascending channels",
            '{kind="midi",dest=2,channel=15,out="none"}',
            [
                inst(f"Inst {i + 1}", arm=int(i == 0), midi=2 << 5 | c)
                for i, c in enumerate((15, 16, 1))
            ],
            3,
        )
        same(
            "... all to one channel",
            '{kind="midi",dest=2,channel=5,channel_up=false}',
            [inst(f"Inst {i + 1}", arm=int(i == 0), midi=2 << 5 | 5) for i in range(2)],
            2,
        )
        same(
            "... all channels",
            '{kind="midi",dest=0,channel=0}',
            [inst(f"Inst {i + 1}", arm=int(i == 0), midi=0) for i in range(2)],
            2,
        )
        f, new, *_ = make('{kind="audio"}', 9999)
        ck("at most 255", (f, new) == ("nil", 255), (f, new))
        f, new, *_ = make('{kind="audio"}', 0)
        ck("at least one", new == 1, new)
        # where they go, what is selected
        for at, par in ((3, ""), (4, "Drum Stack"), (7, "Drum Stack"), (12, "")):
            f, new, got, a, b = make('{kind="audio"}', 2, at=at)
            q = L(
                f'local o={{}} for i={at + 1},{at + 2} do local x=r.GetParentTrack(T(i)) o[#o+1]=x and select(2,r.GetTrackName(x)) or "" end return table.concat(o,"|").." "..trk()'
            )
            ck(
                f"below track {at}: in the stack or not, the first new one is selected",
                q == f"{par}|{par} {at + 1}"
                and got[0].startswith("Audio 1|")
                and got[1].startswith("Audio 2|"),
                (q, got),
            )
            p.undo()
            ck(
                f"below track {at}: the window knew the stack",
                L(
                    f'tsel({at}) r.Main_OnCommand(40914,0) local s=NT.stack() return s and select(2,r.GetTrackName(s)) or ""'
                )
                == par,
            )
        p.load("one")
        q = L(
            'tsel(8) r.Main_OnCommand(40914,0) tsel(2,3) local o=NT.read() o.kind="audio" local j=NT.start(o,1) NT.step(j) return trk()'
        )
        ck("another track was touched last: below the selected one", q == "3", q)
        p.load("one")
        q = L(
            'r.Main_OnCommand(40297,0) r.SetTrackSelected(r.GetMasterTrack(0),true) local o=NT.read() o.kind="audio" local j=NT.start(o,2) while NT.step(j) do end return tostring(j.fault).." "..r.CountTracks(0)'
        )
        ck("with the output selected", q == "nil 14", q)
        q = L(
            'r.Main_openProject("noprompt:"..os.getenv("RP_OUT").."/demo.rpp") for i=r.CountTracks(0),1,-1 do r.DeleteTrack(T(i)) end local s=NT.output_name(NT.read()) local o=NT.read() o.kind="audio" local j=NT.start(o,3) while NT.step(j) do end return s.." "..r.CountTracks(0).." "..info(1)'
        )
        ck("an empty project", q == f"Stereo Out 3 {want('Audio 1')}", q)
        # in view
        p.load("one")
        q = L(
            'for i=1,60 do r.InsertTrackAtIndex(r.CountTracks(0),false) end tsel(70) r.Main_OnCommand(40914,0) local o=NT.read() o.kind="audio" local j=NT.start(o,3) while NT.step(j) do end return ""'
        )
        T.until(
            "60 tracks: the new ones are in view",
            lambda: (
                L(
                    'local _,_,_,h=0 local y=tv(71,"I_TCPY") return tostring(y>=0 and tv(73,"I_TCPY")+tv(73,"I_TCPH")<=925)'
                )
                == "true"
            ),
            lambda: L('return tv(71,"I_TCPY").." "..tv(73,"I_TCPY")'),
        )
        L(
            'r.Undo_DoUndo2(0) tsel(30) r.Main_OnCommand(40914,0) local o=NT.read() o.kind="audio" local j=NT.start(o,40) while NT.step(j) do end'
        )
        T.until(
            "more new ones than fit: the first one is in view",
            lambda: (
                L(
                    'local y=tv(31,"I_TCPY") return tostring(y>=0 and y+tv(31,"I_TCPH")<=925 and select(2,r.GetTrackName(T(31)))=="Audio 1")'
                )
                == "true"
            ),
            lambda: L('return tv(31,"I_TCPY").." "..tv(70,"I_TCPY").." "..r.CountTracks(0)'),
        )
        # what is remembered
        rt = lambda c: L(
            'r.SetExtState("ReaPertino","new_tracks","",false) local o=NT.read() '
            + c
            + ' NT.write(o) local n=NT.read() local d={} for k,v in pairs(o) do if n[k]~=v then d[#d+1]=k.."="..tostring(n[k]) end end table.sort(d) return table.concat(d," ").."/"..r.GetExtState("ReaPertino","new_tracks")'
        )
        ck("nothing chosen, nothing written", rt("") == "/", rt(""))
        q = rt(
            'o.kind="audio" o.stereo=true o.input=4 o.input_up=false o.arm=true o.monitor=true o.out="hw" o.out_ch=2 o.inst="fx:VST3i: A;b=c%d (Ü)" o.inst_name="A;b=c%d" o.library=false o.dest=2 o.dest_name="MIDI Mix 4" o.channel=7 o.details=false'
        )
        ck(
            "everything comes back",
            q.startswith("/kind=") or q.startswith("/") and "kind=audio" in q,
            q,
        )
        rd = lambda s, k: L(
            f'r.SetExtState("ReaPertino","new_tracks",{json.dumps(s)},false) local o=NT.read() return tostring(o.{k})'
        )
        for s, k, w in (
            ("input=8", "input", "0"),
            ("input=7", "input", "7"),
            ("stereo=1;input=7", "input", "0"),
            ("input=-1", "input", "-1"),
            ("input=x", "input", "0"),
            ("out=hw;out_ch=5", "out", "main"),
            ("out=hw;out_ch=4", "out", "hw"),
            ("out=zz", "out", "main"),
            ("kind=drummer", "kind", "inst"),
            ("dest=1;dest_name=MIDI Mix 4", "dest", "2"),
            ("dest=2;dest_name=Gone", "dest", "-1"),
            ("channel=99", "channel", "0"),
            ("inst=rubbish", "inst", ""),
            ("nonsense=1;;==;kind=midi", "kind", "midi"),
        ):
            q = rd(s, k)
            ck(f"remembered {s}: {k}", q == w, q)
        q = L(
            'INS=0 r.SetExtState("ReaPertino","new_tracks","",false) local o=NT.read() o.input=5 o.kind="audio" local a=NT.input_name(o) local j=NT.start(o,3) while NT.step(j) do end INS=8 return a.." "..tv(71,"I_RECINPUT").." "..NT.enough(o,3)'
        )
        ck(
            "a closed device: the numbers go on",
            q.startswith("Input 6 5.0") or q.startswith("Input 6"),
            q,
        )
        q = L(
            'INS=1 r.SetExtState("ReaPertino","new_tracks","stereo=1",false) local o=NT.read() INS=8 return tostring(o.stereo)'
        )
        ck("one input: no stereo", q == "false", q)
        q = L(
            'local o={} for _,s in ipairs{false,true} do local l=NT.inputs(s) o[#o+1]=#l..":"..l[1][2]..":"..l[#l][1].."="..l[#l][2] end INS=5 o[#o+1]=#NT.inputs(true) INS=8 o[#o+1]=#NT.midi_outputs()..NT.midi_outputs()[2][1]..NT.midi_outputs()[2][2] return table.concat(o,"/")'
        )
        ck(
            "names of the inputs",
            q
            == "8:Input 1: Analog In 1:7=Input 8: Analog In 8/4:Input 1-2: Analog In 1 / Analog In 2:6=Input 7-8: Analog In 7 / Analog In 8/2/22MIDI Mix 4",
            q,
        )
        q = L(
            'local o={kind="audio",input=6,input_up=true,stereo=false} local a=NT.enough(o,4) o.stereo=true local b=NT.enough(o,4) o.input_up=false local c=NT.enough(o,4) o.kind="inst" return a..b..c..NT.enough(o,4)'
        )
        ck("how many get an input", q == "2144", q)
        # the same place as the command New audio track, everywhere, also in stacks within stacks
        # and below closed ones, and the window knows the stack
        for st in ("one", "hidden", "nested", "closed"):
            own = st in ("nested", "closed")
            bad = []

            def back():
                p.load("one" if own else st)
                if own:
                    L(
                        'r.SetMediaTrackInfo_Value(T(5),"I_FOLDERDEPTH",1) r.SetMediaTrackInfo_Value(T(7),"I_FOLDERDEPTH",-2) '
                        + (
                            'r.SetMediaTrackInfo_Value(T(5),"I_FOLDERCOMPACT",2) '
                            if st == "closed"
                            else ""
                        )
                        + 'r.Undo_OnStateChangeEx2(0,"nested",-1,-1)'
                    )

            for at in range(0, 13):
                o = 'local o={} for i=1,r.CountTracks(0) do local u=r.GetParentTrack(T(i)) o[i]=select(2,r.GetTrackName(T(i))).."/"..(u and select(2,r.GetTrackName(u)) or "").."/"..tv(i,"I_FOLDERDEPTH").."/"..tv(i,"I_SELECTED").."/"..tv(i,"B_SHOWINTCP") end return table.concat(o," ")'
                s = f"tsel({at or ''}) " + ("r.Main_OnCommand(40914,0) " if at else "")
                back()
                L(s + 'run"NEW_AUDIO"')
                x = L(o)
                back()
                w = L(
                    s
                    + 'local w=NT.stack() local o=NT.read() o.kind="audio" local j=NT.start(o,1) NT.step(j) return w and select(2,r.GetTrackName(w)) or ""'
                )
                y = L(o)
                if x != y or x.count("Audio 1/") != 1 or f"Audio 1/{w}/" not in y:
                    bad.append((at, w, x, y))
            ck(f"{st}: each track, the same place as with the command", not bad, bad[:2])
    return T.end()


def load():
    """rounds with REAPER in between, as the window does it"""
    T = Report("new tracks load")
    ck = T.check
    with project_lab(only=("one",)) as p:
        L = lambda c, **k: p.lua(KITN + c, **k)
        # the installed one, it knows what the library is called in this look
        L(FAKE + f'NT=dofile("{p.r.dir}/{SCR_DIR}/reapertino_newtracks.lua")')

        def begin(inst, n, at=5):
            p.load("one")
            L(
                f'tsel(2,{at}) r.SetTrackSelected(T({at}),true) r.Undo_BeginBlock2(0) r.AddProjectMarker2(0,false,99,0,"redo",77,0) r.Undo_EndBlock2(0,"redo",8) r.Undo_DoUndo2(0)'
            )
            a = p.snap()
            L(
                f'O=NT.read() O.kind="inst" O.inst="fx:VST3i: {inst} (Test)" O.inst_name="{inst}" J=NT.start(O,{n})'
            )
            return a

        step = lambda: L(
            'local a=NT.step(J) return tostring(a).." "..J.done.." "..tostring(J.fault)'
        )
        a = begin("Slow One", 3)
        s = [step() for _ in range(4)]
        b = p.snap()
        ck(
            "one track for each round",
            s == ["true 0 nil", "true 1 nil", "true 2 nil", "false 3 nil"],
            s,
        )
        ck(
            "one step for all",
            b["undo"] == "ReaPertino: New software instrument tracks (3)|nil",
            b["undo"],
        )
        ck(
            "three instruments",
            L(
                'local o={} for i=1,r.CountTracks(0) do if select(2,r.GetTrackName(T(i))):find("^Inst") then o[#o+1]=r.TrackFX_GetCount(T(i)) end end return table.concat(o)'
            )
            == "111",
        )
        v = L(
            'local o={} for i=3,5 do o[#o+1]=("%d%d"):format(r.GetMediaTrackInfo_Value(T(i),"I_RECARM"),r.GetMediaTrackInfo_Value(T(i),"B_AUTO_RECARM")) end r.SetOnlyTrackSelected(T(4)) for i=3,5 do o[#o+1]=("%d"):format(r.GetMediaTrackInfo_Value(T(i),"I_RECARM")) end r.SetOnlyTrackSelected(T(3)) return table.concat(o," ")'
        )
        ck("the selected one is armed, the next one when it is selected", v == "11 01 01 0 1 0", v)
        q = L(
            'local o={} for i=1,r.CountTracks(0) do for g in select(2,r.GetTrackStateChunk(T(i),"",false)):gmatch("FXID ({[^}]*})") do o[#o+1]=g end end return table.concat(o," ")'
        ).split()
        ck("each plug-in has a number of its own", len(q) >= 3 and len(set(q)) == len(q), q)
        p.undo()
        c = p.snap()
        ck(
            "one Undo takes back all",
            not diff(a, c) and c["undo"].startswith("nil|"),
            (diff(a, c), c["undo"]),
        )
        p.redo()
        ck("Redo", L("return r.CountTracks(0)") == "15")
        a = begin("Slow One", 1)
        q = step()
        b = p.snap()
        ck(
            "a single one: one round, one step",
            q == "false 1 nil" and b["undo"] == "ReaPertino: New software instrument track|nil",
            (q, b["undo"]),
        )
        a = begin("Slow One", 4)
        step()
        step()
        step()
        q = L('return r.CountTracks(0).." "..tostring(r.Undo_CanUndo2(0))')
        ck("in between: no step", q == "14 nil", q)
        L("NT.stop(J)")
        c = p.snap()
        ck(
            "stopped: as before",
            not any(diff(a, c, x) for x in ("project", "view", "select", "undo")),
            [diff(a, c, x) for x in ("project", "view", "select", "undo")],
        )
        ck("... it stays stopped", step().startswith("false"))
        ck("... no tracks", L("return r.CountTracks(0)") == "12")
        a = begin("Broken", 2)
        q = step()
        c = p.snap()
        ck(
            "an instrument that does not start: says so",
            q == "false 0 Broken could not be loaded. Nothing was created.",
            q,
        )
        ck(
            "... everything as before, Redo too",
            not any(diff(a, c, x) for x in ("project", "view", "select", "undo")),
            [diff(a, c, x) for x in ("project", "view", "select", "undo")],
        )
        for at in (5, 7):
            a = begin("Broken", 1, at)
            L(f"tsel({at})")
            a = p.snap()
            q = step()
            c = p.snap()
            ck(
                f"a single one that does not start, below track {at}: as before",
                q == "false 0 Broken could not be loaded. Nothing was created."
                and not any(diff(a, c, x) for x in ("project", "view", "select", "undo")),
                (q, [diff(a, c, x) for x in ("project", "view", "select", "undo")]),
            )
        a = begin("Slow One", 3)
        step()
        step()
        L(
            "local f=reaper.SetTrackStateChunk reaper.SetTrackStateChunk=function() reaper.SetTrackStateChunk=f return false end"
        )
        q = step()
        c = p.snap()
        ck(
            "the second one fails: none is left",
            q.startswith("false ")
            and q.endswith(" Slow One could not be loaded. Nothing was created.")
            and not any(diff(a, c, x) for x in ("project", "select", "undo")),
            (q, diff(a, c), c["undo"]),
        )
        a = begin("Slow One", 2)
        L(
            'local f=reaper.TrackFX_AddByName reaper.TrackFX_AddByName=function() reaper.TrackFX_AddByName=f error("bang") end'
        )
        q = step()
        c = p.snap()
        ck(
            "an error in a script: a message, everything as before",
            q == "false 0 The tracks could not be made. Nothing was created."
            and not any(diff(a, c, x) for x in ("project", "select", "undo")),
            (q, diff(a, c), c["undo"]),
        )
        a = begin("Slow One", 3)
        step()
        step()
        L("tsel(1) r.Main_OnCommand(40914,0)")
        step()
        step()
        q = L(
            'local o={} for i=1,r.CountTracks(0) do if select(2,r.GetTrackName(T(i))):find("^Inst") then o[#o+1]=i end end return table.concat(o," ").." "..trk()'
        )
        ck(
            "another track is clicked meanwhile: they stay together, below the first selected one",
            q == "3 4 5 3",
            q,
        )
        # a favorite of the library: its own name; gone: a message
        p.load("one")
        q = L("""local calls={} local S={find=function(id) return id=="a|b;c" and {name="Warm Pad",id=id} or nil end,load=function(t,e) r.TrackFX_AddByName(t,"ReaSynth",false,-1) return true end}
          local o=NT.read() o.kind="inst" o.inst="sound:a|b;c" o.inst_name="Warm Pad" local j=NT.start(o,2,S) while NT.step(j) do end local a=info(4):match("^[^|]*").."/"..info(5):match("^[^|]*").."/"..r.TrackFX_GetCount(T(5)) o.inst="sound:x" j=NT.start(o,2,S) while NT.step(j) do end
          S.load=function() return false,"Its samples are missing." end o.inst="sound:a|b;c" local k=NT.start(o,2,S) while NT.step(k) do end return a.."|"..j.fault.."|"..k.fault.."|"..r.CountTracks(0)""")
        ck(
            "a favorite",
            q
            == "Warm Pad/Warm Pad/1|Warm Pad is no longer in the Browser. Nothing was created.|Its samples are missing. Nothing was created.|14",
            q,
        )
        q = L(
            'local a={} local real=r.Main_OnCommand r.Main_OnCommand=function(i) a[#a+1]=r.ReverseNamedCommandLookup(i) or i end local function f(o) a={} r.DeleteExtState("ReaPertinoLive","StepsNew",false) NT.after(o) return table.concat(a," ")..r.GetExtState("ReaPertinoLive","StepsNew") end local o={f{kind="inst",library=true},f{kind="inst",library=false,audio_library=true},f{kind="audio",library=true},f{kind="audio",audio_library=true},f{kind="midi",library=true,audio_library=true},f{kind="pattern"},f{kind="pattern",library=true}} r.Main_OnCommand=real r.DeleteExtState("ReaPertinoLive","StepsNew",false) return table.concat(o,"/")'
        )
        ck(
            "what opens afterwards",
            q
            == "RSREAPERTINO_LIBRARY///RSREAPERTINO_LIBRARY//RSREAPERTINO_STEPS1/RSREAPERTINO_LIBRARY RSREAPERTINO_STEPS1",
            q,
        )
    return T.end()


FINDW = "local function find(t) local n,o=0,nil local function look(h) while h and not o and n<9999 do n=n+1 if select(2,r.BR_Win32_GetWindowText(h))==t then o=h return end local c=r.BR_Win32_GetWindow(h,5) if c then look(c) end h=r.BR_Win32_GetWindow(h,2) end end look(r.BR_Win32_GetWindow(r.GetMainHwnd(),0)) return o end "


class Window:
    """the window in a real installation. Places in points from its upper left corner"""

    KIND = {"inst": (89, 90), "pattern": (243, 90), "audio": (397, 90), "midi": (551, 90)}
    AT = dict(
        details=(40, 163),
        left=(162, 220),
        format=(31, 220),
        input=(200, 220),
        up=(60, 250),
        row2=(60, 270),
        row3=(60, 290),
        row4=(60, 310),
        right=(478, 220),
        right_up=(380, 250),
        number=(350, 352),
        cancel=(496, 352),
        create=(584, 352),
    )

    def __init__(s, r, T, fake=FAKE, scale=1):
        s.r, s.T, s.k = r, T, scale
        if fake:
            p = f"{r.dir}/{SCR_DIR}/reapertino_core.lua"
            t = open(p).read()
            open(p, "w").write(fake + t)
        r.close_about()
        r.scene()
        s.K = Keys(r.d, r)
        s.K.numlock()
        s.L('if ts(ids"INSPECTOR")==1 then run"INSPECTOR" end ')
        time.sleep(1.2)
        s.L(
            'r.Main_SaveProjectEx(0,os.getenv("RP_OUT").."/a.rpp",0) r.Main_openProject("noprompt:"..os.getenv("RP_OUT").."/a.rpp")'
        )
        s.main()

    def L(s, c, **k):
        return s.r.lua(KITN_ + c, **k)

    def main(s):
        s.L("r.BR_Win32_SetFocus(r.GetMainHwnd()) r.SetCursorContext(1,nil)")

    def rect(s):
        v = s.L(
            'local h=find("New Tracks") if not h then return "" end local _,a,b,c,d=r.BR_Win32_GetWindowRect(h) return string.format("%d %d %d %d",a,b,c,d)'
        )
        return tuple(map(int, v.split())) if v else None

    def open(s, key=True):
        if key:
            s.K.press("cmd+alt+n")
        else:
            s.L('run"NEW_TRACKS"')
        ok = wait(s.rect, 5)
        s.K.seen(3)
        return ok

    def gone(s, t=5):
        ok = wait(lambda: not s.rect(), t)
        s.K.seen(2)
        return ok

    def at(s, n):
        x, y, *_ = s.rect()
        a, b = n if isinstance(n, tuple) else {**s.AT, **s.KIND}[n]
        return x + a * s.k, y + b * s.k

    def click(s, n):
        s.K.click(*s.at(n))

    def tracks(s):
        return int(s.L("return r.CountTracks(0)"))

    def picture(s):
        f = s.r.dir + "/w.png"
        s.r.shot(f)
        return Image.open(f).convert("RGB").crop(s.rect())

    def make(s, what, press, want_, step=None):
        """does something in the open window, then Return; the tracks it made, one Undo takes them away again"""
        n = s.tracks()
        for x in press:
            s.click(x[1:]) if x[0] == "@" else s.K.press(x)
        s.K.press("enter")
        s.T.check(f"{what}: the window closes", s.gone(15))
        got = [s.L(f"return info({4 + i})") for i in range(s.tracks() - n)]
        s.T.check(f"{what}: made", got == want_, f"got {got} wanted {want_}")
        # the Step Sequencer makes the pattern, a step of its own
        if step and "pattern" in step:
            s.T.until(
                f"{what}: the pattern",
                lambda: s.L("return undo()") == "ReaPertino: Create pattern region",
                lambda: s.L("return undo()"),
            )
            s.L("r.Undo_DoUndo2(0)")
        if step:
            q = s.L("return undo()")
            s.T.check(f"{what}: the step", q == "ReaPertino: " + step, q)
        s.L(
            'if ts(ids"LIBRARY")==1 then run"LIBRARY" end if ts(ids"STEPS")==1 then run"STEPS" end r.Undo_DoUndo2(0) tsel(3) r.Main_OnCommand(40914,0)'
        )
        s.T.check(f"{what}: one Undo", s.tracks() == n, s.tracks())
        time.sleep(1.1)
        s.main()


KITN_ = (
    KIT
    + KITN
    + FINDW
    + 'local ids=function(n) return r.NamedCommandLookup("_RSREAPERTINO_"..n) end '
)


def window(var="dark13"):
    T = Report(f"new tracks window {var}")
    ck = T.check
    with installed(0, variant=var, ini={"dockheight": 398, "undomask": 0}) as r:
        w = Window(r, T)
        K = w.K
        A = lambda i, **k: want(f"Audio {i}", **k)
        ck("Ctrl+Alt+N opens it", w.open())
        a = w.rect()
        ck(
            "its size, in the middle of the main window",
            (a[2] - a[0], a[3] - a[1]) == (640, 376)
            and abs(a[0] + a[2] - 1920) <= 2
            and abs(a[1] + a[3] - 1080) <= 2,
            a,
        )
        ck("the command is lit", w.L('return ts(ids"NEW_TRACKS")') == "1")
        n = w.tracks()
        K.press("enter")
        ck("Return creates", w.gone() and w.tracks() == n + 1)
        T.until(
            "... and the Library opens for its sound", lambda: w.L('return ts(ids"LIBRARY")') == "1"
        )
        ck("... the command is dark again", w.L('return ts(ids"NEW_TRACKS")') == "0")
        w.L('run"LIBRARY" r.Undo_DoUndo2(0) tsel(3)')
        time.sleep(1.1)
        w.main()
        w.open()
        w.make(
            "arrow keys, a number",
            ["right", "right", "3"],
            [A(i + 1, rec=i) for i in range(3)],
            "New audio tracks (3)",
        )
        w.open()
        w.make("the last choices are there, the number is 1 again", [], [A(1)], "New audio track")
        w.open()
        w.make("the arrows stop at the ends", ["right", "right", "right", "left"], [A(1)])
        w.open()
        w.make(
            "a digit replaces 1, the next one follows; Backspace",
            ["1", "2", "backspace", "kp:2", "backspace", "backspace", "4", "up", "down", "down"],
            [A(i + 1, rec=i) for i in range(3)],
        )
        w.open()
        w.make("an empty number is 1", ["backspace"], [A(1)])
        w.open()
        w.make(
            "mouse: monitoring, record enable, stereo",
            ["@row3", "@row4", "@format", "2"],
            [A(i + 1, rec=1024 | 2 * i, mon=1, arm=1) for i in range(2)],
            "New audio tracks (2)",
        )
        w.open()
        w.make(
            "mouse: all back, no ascending",
            ["@row3", "@row4", "@format", "2", "@up"],
            [A(i + 1) for i in range(2)],
        )
        w.open()
        w.make(
            "no ascending is remembered; Ctrl+3 is no digit",
            ["2", "cmd+3", "@up"],
            [A(i + 1, rec=i) for i in range(2)],
        )
        # Tab: number, cancel, create, kind, details, format, input, library, monitor, arm, out, device
        w.open()
        w.make(
            "Tab and Space",
            ["tab"] * 5 + ["space"] + ["tab"] * 3 + ["space", "2"],
            [A(i + 1, rec=1024 | 2 * i, mon=1) for i in range(2)],
        )
        # back to arm, then monitor
        w.open()
        w.make(
            "Shift+Tab goes back",
            ["shift+tab"] * 3 + ["space"] + ["shift+tab"] + ["space"],
            [A(1, rec=1024, arm=1)],
        )

        def menu(field, downs):
            w.click(field)
            ck(f"{field}: a menu", wait(lambda: "'menu'" in r.windows(), 3), r.windows())
            for _ in range(downs):
                K.press("down", seen=False)
                time.sleep(0.05)
            K.press("enter", seen=False)
            time.sleep(0.4)

        w.open()
        w.click("format")
        w.click("row4")
        menu("input", 5)
        w.make("an input from the menu", [], [A(1, rec=3)])
        w.open()
        menu("input", 1)
        w.make(
            "no input: nothing to monitor or to arm", ["2"], [A(i + 1, rec=-1) for i in range(2)]
        )
        w.open()
        menu("input", 2)
        menu("right", 2)
        w.make("no output", [], [A(1, main=0)])
        w.open()
        menu("right", 1)
        w.make("the stereo output again", ["@pattern"], [inst("Inst 1")], "New pattern track")
        w.open()
        menu("left", 4)
        w.make(
            "an instrument from the menu",
            ["@inst", "2"],
            [inst("Inst 1", fx=1), inst("Inst 2", arm=0, fx=1)],
            "New software instrument tracks (2)",
        )
        w.open()
        menu("left", 2)
        K.press("enter")
        wait(lambda: w.L("return r.CountTracks(0)") != "", 3)
        time.sleep(0.5)
        ck(
            "one that does not start: the window stays, nothing was made",
            w.rect() and w.tracks() == 12 and w.L("return undo()") == "nil",
            (w.rect(), w.tracks(), w.L("return undo()")),
        )
        im = w.picture()
        y = [y for y in range(180, 330) if sum(im.getpixel((400, y))) < 120 * 3]
        ck("... with a message over the details", len(y) > 5, len(y))
        K.press("escape")
        ck("Escape closes the message first", bool(w.rect()))
        K.press("escape")
        ck("... then the window", w.gone())
        time.sleep(1.1)
        w.main()
        w.open()
        K.press("right")
        K.press("right")
        K.press("right")
        menu("left", 3)
        menu("right", 4)
        w.make(
            "external MIDI: destination and channel",
            ["3"],
            [inst(f"Inst {i + 1}", arm=int(i == 0), midi=2 << 5 | 3 + i) for i in range(3)],
            "New external MIDI tracks (3)",
        )
        # the details close, the window becomes smaller at the same place
        w.open()
        a = w.rect()
        w.click("details")
        T.until("details closed", lambda: w.rect()[3] - w.rect()[1] == 224, w.rect)
        b = w.rect()
        ck("... the upper edge stays", a[:3] == b[:3], (a, b))
        K.press("enter")
        w.gone()
        w.L("r.Undo_DoUndo2(0) tsel(3)")
        time.sleep(1.1)
        w.main()
        w.open()
        ck("... they stay closed", w.rect()[3] - w.rect()[1] == 224, w.rect())
        for x in ["tab"] * 4 + ["space"]:
            K.press(x)
        T.until("... Tab and Space open them", lambda: w.rect()[3] - w.rect()[1] == 376, w.rect)
        K.press("escape")
        w.gone()
        time.sleep(1.1)
        w.main()
        # slow instruments: progress, stop
        w.L(
            'r.SetExtState("ReaPertino","new_tracks","inst=fx:VST3i%3A Slow One (Test);inst_name=Slow One;library=0",false)'
        )
        w.open()
        K.press("9", seen=False)
        K.press("enter", seen=False)
        time.sleep(1.6)
        n = w.tracks()
        ck("slow instruments come one after the other", 12 < n < 21, n)
        im = w.picture()
        blue = [
            x
            for x in range(16, 460)
            if im.getpixel((x, 360))[2] > 150 and im.getpixel((x, 360))[0] < 90
        ]
        ck("... a bar shows how far it is", 10 < len(blue) < 300, len(blue))
        K.press("escape", seen=False)
        T.until(
            "Escape stops: nothing is left",
            lambda: w.tracks() == 12 and w.L("return undo()") == "nil",
            lambda: (w.tracks(), w.L("return undo()")),
        )
        ck("... the window is still open", bool(w.rect()))
        K.press("2")
        K.press("enter")
        ck(
            "... and it works again",
            w.gone(8)
            and w.tracks() == 14
            and w.L("return undo()") == "ReaPertino: New software instrument tracks (2)",
            (w.tracks(), w.L("return undo()")),
        )
        w.L("r.Undo_DoUndo2(0) tsel(3)")
        time.sleep(1.1)
        w.main()
        w.open()
        K.press("9", seen=False)
        K.press("enter", seen=False)
        time.sleep(1.2)
        w.L('run"NEW_TRACKS"')
        T.until(
            "its command while it loads: closed, nothing is left",
            lambda: not w.rect() and w.tracks() == 12 and w.L("return undo()") == "nil",
            lambda: (w.rect(), w.tracks(), w.L("return undo()")),
        )
        ck("no script error", "ReaScript" not in r.windows(), r.windows())
    return T.end()


def modal(var="dark13"):
    T = Report(f"new tracks modal {var}")
    ck = T.check
    with installed(0, variant=var, ini={"dockheight": 398}) as r:
        w = Window(r, T)
        K = w.K
        L = w.L
        look = lambda: L(
            SNAP
            + 'local f=io.open(r.GetResourcePath().."/reaper-extstate.ini") local s=f and f:read("a") or "" if f then f:close() end return snap().."\\1"..r.IsProjectDirty(0).." "..r.GetProjectStateChangeCount(0).." "..r.GetExtState("ReaPertino","new_tracks").." "..tostring(s:find("newtracks") or s:find("new_tracks"))'
        )
        L(
            'r.Undo_BeginBlock2(0) r.AddProjectMarker2(0,false,99,0,"redo",77,0) r.Undo_EndBlock2(0,"redo",8) r.Undo_DoUndo2(0)'
        )
        a = look()
        for what, keys, end in (
            ("Escape", [], "escape"),
            ("its own key", [], "cmd+alt+n"),
            (
                "everything changed, then Cancel",
                [
                    "right",
                    "right",
                    "7",
                    "@row2",
                    "@row3",
                    "@row4",
                    "@format",
                    "@up",
                    "@details",
                    "@midi",
                    "tab",
                    "space",
                ],
                None,
            ),
            ("Escape after changes", ["@audio", "@row4", "tab", "tab"], "escape"),
        ):
            w.open()
            for x in keys:
                w.click(x[1:]) if x[0] == "@" else K.press(x)
            if end:
                K.press(end)
            ck(f"{what}: closed", w.gone(3))
            b = look()
            ck(
                f"{what}: nothing has changed",
                a == b,
                [(x[:200], y[:200]) for x, y in zip(a.split("\1"), b.split("\1")) if x != y],
            )
            time.sleep(1.1)
        # what is not for the window goes nowhere
        w.open()
        [
            K.press(x)
            for x in (
                "r",
                "x",
                "i",
                "b",
                "cmd+z",
                "cmd+a",
                "cmd+shift+z",
                "m",
                "s",
                "delete",
                "f1",
                "cmd+w",
                "period",
                "home",
                "z",
                "cmd+n",
            )
        ]
        K.press("tab")
        K.press("space")
        b = look()
        K.press("escape") if w.rect() else None
        w.gone()
        ck(
            "other keys do nothing, neither here nor in REAPER",
            a == b and L("return r.GetPlayState()") == "0",
            [(x[:200], y[:200]) for x, y in zip(a.split("\1"), b.split("\1")) if x != y],
        )
        time.sleep(1.1)
        # the keyboard comes and goes back
        for how in ("escape", "cmd+alt+n", "enter"):
            w.main()
            w.open()
            K.press(how)
            w.gone()
            time.sleep(0.3)
            K.press("space")
            T.until(f"closed with {how}: Space plays", lambda: L("return r.GetPlayState()") == "1")
            K.press("space")
            wait(lambda: L("return r.GetPlayState()") == "0")
            L(
                'if ts(ids"LIBRARY")==1 then run"LIBRARY" end if r.CountTracks(0)>12 then r.Undo_DoUndo2(0) end tsel(3)'
            )
            time.sleep(1.1)
        # only once, and its command closes it from outside
        # r.keys(): what a window manager does at a click, the lab has none
        w.main()
        w.open()
        L('run"NEW_TRACKS"')
        ck("the command again: closed", w.gone(3))
        time.sleep(1.2)
        w.open(False)
        ck("... and once more: open", bool(w.rect()))
        x, y, *_ = w.rect()
        K.click(1500, 250)
        r.keys()
        time.sleep(0.2)
        K.press("cmd+alt+n")
        ck("its key pressed in the main window closes it", w.gone(3))
        time.sleep(1.2)
        w.open()
        q = L(
            'local n=0 local function look(h) while h do if select(2,r.BR_Win32_GetWindowText(h))=="New Tracks" then n=n+1 end h=r.BR_Win32_GetWindow(h,2) end end look(r.BR_Win32_GetWindow(r.GetMainHwnd(),0)) return n'
        )
        ck("there is one", q == "1", q)
        for how in ("escape", "cmd+alt+n"):
            K.press(how)
            w.gone()
            K.press("cmd+alt+n")
            ck(f"closed with {how}, its key again at once: open", wait(w.rect, 3))
            K.seen(3)
        # playing goes on, an idle window costs nothing
        L("for i=1,60 do r.InsertTrackAtIndex(r.CountTracks(0),false) end r.OnPlayButton()")
        time.sleep(0.5)
        q = float(L("local a=r.GetPlayPosition() return a"))
        time.sleep(0.5)
        ck("playing goes on while it is open", float(L("return r.GetPlayPosition()")) > q)
        L("r.OnStopButton()")
        K.press("escape")
        w.gone()
        time.sleep(0.3)
        restart(r)
        time.sleep(2)
        ck("it does not open with REAPER", not w.rect())
        ck("no script error", "ReaScript" not in r.windows(), r.windows())
    return T.end()


def ink(im, x0, y0, x1, y1, t=50):
    """box of what differs from the colour of the corner"""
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
    T = Report(f"new tracks look {var}")
    ck = T.check
    dark = var == "dark13"
    for k in (1, 1.5, 2):
        with installed(
            0, variant=var, ini={"dockheight": 398}, **({} if k == 1 else {"scale": k})
        ) as r:
            # how far from the middle
            w = Window(r, T, scale=k)
            K = w.K
            S = lambda v: round(v * k)
            R = 0.75 if k == 1 else 1.3

            def state(s, *keys):
                w.L(f'r.SetExtState("ReaPertino","new_tracks","{s}",false)')
                w.open()
                for x in keys:
                    w.click(x[1:]) if x[0] == "@" else K.press(x)
                K.move(5, 5)
                K.seen(3)
                return w.picture()

            def shut():
                K.press("escape")
                w.gone()
                time.sleep(1.1)
                w.main()

            def mid(b, x=None, y=None, m=R):
                return (
                    b
                    and (x is None or abs((b[0] + b[2]) / 2 - x * k) <= m)
                    and (y is None or abs((b[1] + b[3]) / 2 - y * k) <= m)
                )

            im = state("kind=audio;input_up=1;monitor=1")
            a = w.rect()
            n = f"{k * 100:.0f}%"
            ck(
                f"{n}: size and middle of the screen",
                (a[2] - a[0], a[3] - a[1]) == (S(640), S(376))
                and abs(a[0] + a[2] - 1920) <= 2
                and abs(a[1] + a[3] - 1080) <= 2,
                a,
            )
            b = ink(im, 60 * k, 6 * k, 580 * k, 33 * k)
            ck(f"{n}: title in the middle", mid(b, 320), b)
            for name, (x, y) in w.KIND.items():
                b = ink(im, (x - 69) * k, 104 * k, (x + 69) * k, 130 * k)
                ck(
                    f"{n} {name}: name in the middle, away from the edges",
                    mid(b, x) and b[0] >= (x - 73 + 8) * k and b[2] <= (x + 73 - 8) * k,
                    b,
                )
                c = im.getpixel((round((x - 19) * k), round(74 * k)))
                q = ink(im, (x - 60) * k, 46 * k, (x + 60) * k, 102 * k, 20)
                ck(
                    f"{n} {name}: picture in the middle",
                    mid(q, x, 74) and q[2] - q[0] == q[3] - q[1] == S(44),
                    q,
                )
            for t, x in (("Cancel", 496), ("Create", 584)):
                b = ink(im, (x - 34) * k, 341.5 * k, (x + 34) * k, 362 * k, 70)
                h = (b[1] + b[3]) / 2 / k
                ck(f"{n} {t}: text in the middle", mid(b, x) and abs(h - 352) <= 1, (b, h))
            for num in ("1", "4", "7", "11", "28", "64", "101", "255"):
                for c in num:
                    K.press(c)
                K.press("tab")
                K.seen(3)
                f = w.picture()
                q = ink(f, 325 * k, 336 * k, 378 * k, 368 * k, 20)
                b = ink(f, q[0] + 4 * k, 343 * k, q[2] - 4 * k, 361 * k, 60)
                K.press("shift+tab")
                ck(
                    f"{n}: {num} in the middle of its field",
                    b
                    and abs(b[0] + b[2] - q[0] - q[2]) <= 2 * R
                    and abs(b[1] + b[3] - q[1] - q[3]) <= 2 * R,
                    (b, q),
                )
            shut()
            # all fields end where the window has its margin; ticks in the middle of their boxes;
            # the two columns on one line
            im = state("kind=audio;stereo=1;monitor=1;arm=1;out=hw;out_ch=2;out_up=1", "9")
            box = [
                ink(im, 12 * k, (y - 9) * k, 33 * k, (y + 9) * k, 20) for y in (250, 270, 290, 310)
            ]
            ck(
                f"{n}: boxes below one another, 20 apart",
                len({b[0] for b in box}) == 1
                and all(b[2] - b[0] == b[3] - b[1] == S(14) for b in box)
                and all(abs(q[1] - p[1] - 20 * k) <= 1 for p, q in zip(box, box[1:])),
                box,
            )
            for i in (0, 2, 3):
                b = box[i]
                e = round(2 * k)
                t = ink(im, b[0] + e, b[1] + e, b[2] - e, b[3] - e, 60)
                ck(
                    f"{n}: tick {i} in the middle",
                    t
                    and abs(t[0] + t[2] - b[0] - b[2]) <= 2 * k
                    and abs(t[1] + t[3] - b[1] - b[3]) <= 2 * k,
                    (b, t),
                )
            l, q = (
                ink(im, 10 * k, 212 * k, 328 * k, 228 * k, 14),
                ink(im, 312 * k, 212 * k, 637 * k, 228 * k, 14),
            )
            ck(
                f"{n}: the columns end at the margins",
                l
                and q
                and all(
                    abs(v - m * k) <= 1
                    for v, m in ((l[0], 16), (l[2], 308), (q[0], 332), (q[2], 624))
                ),
                (l, q),
            )
            warm = [
                im.getpixel((x, y))
                for x in range(S(100), S(300))
                for y in range(S(242), S(258))
                if im.getpixel((x, y))[0] - im.getpixel((x, y))[2] > 70
            ]
            ck(f"{n}: too few inputs: the words are orange", len(warm) > 20, len(warm))
            shut()
            im = state("kind=audio;out=hw;out_ch=0", "2")
            b = ink(im, 120 * k, 242 * k, 310 * k, 258 * k)
            ck(
                f"{n}: enough inputs: grey words",
                b
                and not [
                    1
                    for x in range(S(120), S(300))
                    for y in range(S(242), S(258))
                    if im.getpixel((x, y))[0] - im.getpixel((x, y))[2] > 40
                ],
                b,
            )
            shut()
            # long names stay in their fields
            im = state(
                "inst=fx:VST3i%3A Fast (Test);inst_name=" + "A long name of an instrument " * 4
            )
            g = [
                any(
                    max(
                        abs(a - c)
                        for a, c in zip(im.getpixel((x, y)), im.getpixel((S(22), S(213))))
                    )
                    > 50
                    for y in range(S(213), S(227))
                )
                for x in range(S(262), S(302))
            ]
            gap = max((sum(1 for _ in q) for v, q in itertools.groupby(g) if not v), default=0)
            ck(f"{n}: a long name, a gap, the arrows", g[0] and 6 * k <= gap <= 14 * k, (gap, g))
            shut()
            # the ring of the keyboard is around the field, all round
            im = state(
                "kind=midi;dest=0;dest_name=Prophet Rev2;channel=15",
                "tab",
                "tab",
                "tab",
                "tab",
                "tab",
            )
            blue = lambda c: c[2] - c[0] > 60
            y = S(220)
            ck(
                f"{n}: ring",
                blue(im.getpixel((S(16) - max(1, S(1)), y)))
                and blue(im.getpixel((S(308) + max(1, S(1)) - 1, y)))
                and blue(im.getpixel((S(160), S(208) - max(1, S(1)))))
                and blue(im.getpixel((S(160), S(232) + max(1, S(1)) - 1))),
                [
                    im.getpixel(q)
                    for q in ((S(16) - 1, y), (S(308), y), (S(160), S(208) - 1), (S(160), S(232)))
                ],
            )
            shut()
            # a small, bordered window: the edge all around
            im = state("details=0")
            a = im.size
            e = [
                im.getpixel(q)
                for q in (
                    (0, a[1] // 2),
                    (a[0] - 1, a[1] // 2),
                    (a[0] // 2, 0),
                    (a[0] // 2, a[1] - 1),
                )
            ]
            ck(
                f"{n}: an edge on all sides",
                len(set(e)) == 1
                and e[0] != im.getpixel((3 * S(1), 3 * S(1)))
                and a == (S(640), S(224)),
                (a, e),
            )
            shut()
            ck(f"{n}: no script error", "ReaScript" not in r.windows())
    return T.end()


I3CONF = "font pango:monospace 8\nfloating_modifier Mod4\nfocus_on_window_activation urgent\ndefault_border pixel 2\ndefault_floating_border pixel 2\nbindsym Mod4+f fullscreen toggle\nbar {\n status_command while true; do echo x; sleep 60; done\n}\n"


class I3:
    """an i3 of its own, with its own configuration and socket, on the hidden display. Never the one of the user"""

    def __init__(s, r):
        d = s.dir = r.dir + "/i3"
        os.makedirs(d)
        open(d + "/config", "w").write(f"# i3 config file (v4)\n{I3CONF}ipc-socket {d}/sock\n")
        e = {**r.env, "XDG_RUNTIME_DIR": d}
        e.pop("I3SOCK", None)
        s.env = {**e, "I3SOCK": d + "/sock"}
        s.p = subprocess.Popen(
            ["i3", "-c", d + "/config"],
            env=e,
            stdout=open(d + "/log", "w"),
            stderr=subprocess.STDOUT,
            start_new_session=True,
        )
        if not wait(lambda: os.path.exists(d + "/sock"), 10):
            s.p.terminate()
            raise RuntimeError("i3 does not start")

    def msg(s, *a):
        return subprocess.run(
            ["i3-msg", "-s", s.dir + "/sock", *a], env=s.env, capture_output=True, text=True
        ).stdout

    def windows(s):
        o = {}

        def go(n, fl):
            if n.get("window"):
                o[n["name"]] = dict(
                    float=fl,
                    focused=n["focused"],
                    rect=n["rect"],
                    full=n["fullscreen_mode"],
                    urgent=n["urgent"],
                )
            for c in n.get("nodes", []):
                go(c, fl)
            for c in n.get("floating_nodes", []):
                go(c, True)

        go(json.loads(s.msg("-t", "get_tree")), False)
        return o


def wm():
    T = Report("new tracks wm")
    ck = T.check
    if subprocess.run("command -v i3", shell=True, capture_output=True).returncode:
        print("no i3 here: skipped")
        return T.end()
    with installed(0, ini={"dockheight": 398}) as r:
        i = I3(r)
        try:
            w = Window(r, T)
            K = w.K
            time.sleep(1)
            i.msg('[title="^About"] kill')
            time.sleep(0.5)
            me = lambda: i.windows().get("New Tracks")
            main = lambda: next(v for n, v in i.windows().items() if " - REAPER v" in n)

            def middle():
                a, b = me()["rect"], main()["rect"]
                return (
                    abs(a["x"] * 2 + a["width"] - b["x"] * 2 - b["width"]) <= 6
                    and abs(a["y"] * 2 + a["height"] - b["y"] * 2 - b["height"]) <= 6
                )

            w.open()
            ck(
                "it floats, in the middle of the main window, with the keyboard",
                wait(lambda: me() and me()["float"] and me()["focused"], 4) and middle(),
                (me(), main()),
            )
            n = w.tracks()
            K.press("3")
            K.press("enter")
            ck("keys reach it at once", w.gone() and w.tracks() == n + 3)
            ck(
                "afterwards the main window has the keyboard again",
                wait(lambda: main()["focused"], 3),
                i.windows(),
            )
            w.L('if ts(ids"LIBRARY")==1 then run"LIBRARY" end r.Undo_DoUndo2(0)')
            time.sleep(1.2)
            for how in ("escape", "cmd+alt+n"):
                w.open()
                K.press(how)
                w.gone()
                ck(
                    f"closed with {how}: the keyboard is back",
                    wait(lambda: main()["focused"], 3),
                    i.windows(),
                )
                K.press("space")
                T.until("... Space plays", lambda: w.L("return r.GetPlayState()") == "1")
                K.press("space")
                time.sleep(1.2)
            w.open()
            x, y, *_ = w.rect()
            K.click(x - 150, y + 200)
            a = main()["focused"]
            ck("a click into the main window: it stays in front", a and me() is not None, (a, me()))
            im = w.picture()
            ck(
                "... and is still seen",
                im.getpixel((584 - 34, 352))[2] > 200,
                im.getpixel((550, 352)),
            )
            K.press("cmd+alt+n")
            ck("... the key closes it from there too", w.gone(3))
            time.sleep(1.2)
            i.msg('[title=" - REAPER v"] fullscreen enable')
            time.sleep(1)
            w.main()
            w.open()
            ck(
                "the main window fills the screen: it is seen all the same",
                w.picture().getpixel((550, 352))[2] > 200 and me()["focused"],
                (me(), main()),
            )
            K.press("escape")
            w.gone()
            i.msg('[title=" - REAPER v"] fullscreen disable')
            time.sleep(1.2)
            w.main()
            w.open()
            i.msg('[title="New Tracks"] resize set 900 600')
            time.sleep(0.8)
            im = w.picture()
            b = ink(im, 160, 120, 860, 150)
            ck(
                "somebody makes it larger: what it shows stays in the middle",
                im.size[0] > 850 and b and abs((b[0] + b[2]) / 2 - im.size[0] / 2) <= 2,
                (im.size, b),
            )
            K.press("escape")
            w.gone()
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
    """REAPER without SWS and without instruments; then without an audio device. The window is found by what the screen shows"""
    T = Report("new tracks bare")
    ck = T.check
    for what, fake in (
        (
            "without SWS and instruments",
            "do local r=reaper r.EnumInstalledFX=function() return false end end\n",
        ),
        (
            "without an audio device",
            'do local r=reaper r.GetNumAudioInputs=function() return 0 end r.GetNumAudioOutputs=function() return 0 end r.GetAudioDeviceInfo=function() return false,"" end r.GetInputChannelName=function() return nil end r.GetOutputChannelName=r.GetInputChannelName end\n',
        ),
    ):
        r = installed(0, ini={"dockheight": 398})
        p = f"{r.dir}/{SCR_DIR}/reapertino_core.lua"
        t = open(p).read()
        open(p, "w").write(fake + t)
        for f in os.listdir(r.dir + "/UserPlugins"):
            if "sws" in f:
                os.remove(f"{r.dir}/UserPlugins/{f}")
        with r:
            r.close_about()
            K = Keys(r.d, r)
            K.numlock()
            L = lambda c: r.lua(KIT + KITN + c)
            ck(f"{what}: SWS is not there", L("return tostring(r.BR_Win32_GetFocus)") == "nil")
            there = lambda: "New Tracks" in r.windows()
            cmd = 'r.Main_OnCommand(r.NamedCommandLookup("_RSREAPERTINO_NEW_TRACKS"),0)'
            for n in (0, 1):  # an empty project, then one with a track
                L(cmd)
                ck(f"{what}, {n} tracks: opens", wait(there, 5))
                K.seen(3)
                [K.press(x) for x in ((), ("right", "right"))[n == 0] + ("2",)]
                K.press("enter")
                ck(
                    f"... two tracks",
                    wait(lambda: not there(), 5) and L("return r.CountTracks(0)") == str(2 * n + 2),
                    (r.windows(), L("return r.CountTracks(0)")),
                )
                time.sleep(1.2)
            ck(
                f"{what}: names and inputs",
                [L(f"return info({i})").split(" I_RECMON")[0] for i in (1, 2, 3, 4)]
                == [f"Audio {i}|I_RECINPUT={v}" for i, v in ((1, 0), (3, 0), (4, 1), (2, 1))],
                [L(f"return info({i})") for i in (1, 2, 3, 4)],
            )
            L(cmd)
            wait(there, 5)
            K.seen(3)
            K.press("left")
            K.press("left")
            x, y = 960 - 320, 540 - 188
            K.click(x + 162, y + 220)
            ck(
                f"{what}: the instruments open as a menu",
                wait(lambda: "'menu'" in r.windows(), 3),
                r.windows(),
            )
            K.press("escape")
            K.press("enter")
            ck(
                f"... an empty one is made",
                wait(lambda: not there() and L("return r.CountTracks(0)") == "5", 5),
                (r.windows(), L("return r.CountTracks(0)")),
            )
            time.sleep(1.2)
            L(cmd)
            wait(there, 5)
            K.seen(3)
            K.press("escape")
            wait(lambda: not there(), 5)
            time.sleep(0.3)
            K.press("space")
            ck(
                f"{what}: the keyboard goes back",
                wait(lambda: L("return r.GetPlayState()") == "1", 4),
            )
            K.press("space")
            ck(f"{what}: no script error", "ReaScript" not in r.windows(), r.windows())
    return T.end()


def sounds():
    """a real favorite of the Library, from the menu of the window"""
    from test_library import presets

    T = Report("new tracks sounds")
    ck = T.check
    r = installed(0, ini={"dockheight": 398, "undomask": 0})
    presets(r)
    with r:
        w = Window(r, T, fake="")
        K = w.K
        SND = f'S=S or dofile("{r.dir}/{SCR_DIR}/reapertino_sounds.lua") '
        q = w.L(
            SND
            + 'S.scan(true) while S.version==0 or S.step(.5) do if not S.step(.5) then break end end local n="none" for _,e in ipairs(S.list or S.all or {}) do if e.name=="Test Bass" then S.set_favorite(e.id,true) n=e.id end end return n',
            timeout=60,
        )
        ck("the favorite is there", os.path.exists(r.dir + "/Data/ReaPertino/favorites.txt"), q)
        w.main()
        w.open()
        w.click("left")
        ck("a menu", wait(lambda: "'menu'" in r.windows(), 3))
        [
            (K.press(x, seen=False), time.sleep(0.3))
            for x in ("down", "down", "right", "down", "enter")
        ]
        K.seen(3)
        n = w.tracks()
        a = w.L('return r.CountTracks(0).." "..tostring(r.Undo_CanUndo2(0))')
        st = 'return select(2,r.GetTrackName(T(%d))).."|"..r.TrackFX_GetCount(T(%d)).."|"..tostring(select(2,r.GetSetMediaTrackInfo_String(T(%d),"P_EXT:reapertino_sound","",false))~="")'
        for m in ("2", "1"):
            w.open() if not w.rect() else None
            K.press(m)
            K.press("enter")
            ck(f"{m}: closes", w.gone(20))
            got = [w.L(st % (i, i, i)) for i in range(4, 4 + int(m))]
            ck(
                f"{m}: with the sound, its name, known to the Library",
                got == ["Test Bass|1|true"] * int(m) and w.tracks() == n + int(m),
                got,
            )
            q = w.L("return undo()")
            ck(
                "... one step",
                q == "ReaPertino: New software instrument track" + ("s (2)" if m == "2" else ""),
                q,
            )
            w.L('if ts(ids"LIBRARY")==1 then run"LIBRARY" end r.Undo_DoUndo2(0) tsel(3)')
            ck(
                "... one Undo",
                w.L('return r.CountTracks(0).." "..tostring(r.Undo_CanUndo2(0))') == a,
                (a, w.L('return r.CountTracks(0).." "..tostring(r.Undo_CanUndo2(0))')),
            )
            time.sleep(1.2)
            w.main()
        ck("no script error", "ReaScript" not in r.windows(), r.windows())
    return T.end()


def handover(var="dark13"):
    """a Pattern track and the Step Sequencer together: an empty pattern on the new track, wherever the playhead and the old selection are; the panel closed, open, hidden behind the mixer"""
    T = Report("new tracks handover")
    ck = T.check
    with installed(variant=var, ini={"diskcheck": 0}) as r:
        w = Window(r, T)
        K = w.K
        on = lambda: w.L('return ts(ids"STEPS")')

        def front():
            return w.L(
                'local h=find("Step Sequencer") return tostring(h~=nil and r.BR_Win32_IsWindowVisible(h))'
            )

        def pats():
            return w.L(
                'local o={} for i=0,r.CountMediaItems(0)-1 do local x=r.GetMediaItem(0,i) local k=r.GetActiveTake(x) if k and select(2,r.GetSetMediaItemTakeInfo_String(k,"P_EXT:reapertino_pattern","",false))~="" then o[#o+1]=math.floor(r.GetMediaTrackInfo_Value(r.GetMediaItemTrack(x),"IP_TRACKNUMBER"))..":"..string.format("%.2f",r.GetMediaItemInfo_Value(x,"D_POSITION"))..":"..tostring(r.IsMediaItemSelected(x)) end end return table.concat(o," ")'
            )

        def go(what, at, n="1", select=True, where="4:2.00:true"):
            """the first region of track 2 is selected (or none), the playhead stands in bar 2, track 3 is selected: the new one becomes track 4"""
            w.L(
                f"r.SelectAllMediaItems(0,false) tsel(3) r.Main_OnCommand(40914,0) r.SetEditCurPos({at},false,false) if {str(select).lower()} then r.SetMediaItemSelected(r.GetTrackMediaItem(T(2),0),true) end"
            )
            time.sleep(0.6)
            w.main()
            c0 = w.L("return r.CountMediaItems(0)")
            n0 = w.tracks()
            w.open()
            w.click("pattern")
            K.press(n)
            K.press("enter")
            w.gone(15)
            ok = wait(lambda: pats() == where, 5)
            time.sleep(0.8)
            ck(
                f"{what}: one pattern on the new track, in the bar of the playhead, selected",
                ok and pats() == where and w.tracks() == n0 + int(n),
                (pats(), w.tracks() - n0),
            )
            ck(
                f"{what}: no other region was made or changed",
                int(w.L("return r.CountMediaItems(0)")) == int(c0) + 1,
                (c0, w.L("return r.CountMediaItems(0)")),
            )
            ck(
                f"{what}: the panel is open and in front",
                on() == "1" and front() == "true",
                (on(), front()),
            )
            ck(
                f"{what}: the wish is used up",
                w.L('return r.GetExtState("ReaPertinoLive","StepsNew")') == "",
            )
            u = w.L("return undo()")
            ck(f"{what}: its own step", u.startswith("ReaPertino: Create pattern region"), u)
            w.L("r.Undo_DoUndo2(0)")
            time.sleep(0.3)
            ck(
                f"{what}: Undo takes the pattern",
                pats() == "" and w.tracks() == n0 + int(n),
                (pats(), w.tracks() - n0),
            )
            w.L("r.Undo_DoUndo2(0)")
            time.sleep(0.8)
            ck(
                f"{what}: Undo again takes the tracks, no new pattern comes",
                w.tracks() == n0 and pats() == "",
                (w.tracks() - n0, pats()),
            )

        if on() == "1":
            w.L('run"STEPS"')
            time.sleep(1)
        go("the panel is closed", 2.7)
        go("the panel is open", 2.7)
        go("three tracks", 2.7, "3")
        go("nothing selected", 2.7, select=False)
        w.L(
            'for _,n in ipairs{40078} do if ts(n)~=1 then r.Main_OnCommand(n,0) end end local h=find("Mixer") if h then r.DockWindowActivate(h) end'
        )
        wait(lambda: front() == "false", 4)
        ck("(the mixer covers the panel)", front() == "false", front())
        go("the panel is behind the mixer", 2.7)
        if on() == "1":
            w.L('run"STEPS"')
            time.sleep(1.2)
        w.L('run"STEPS"')
        time.sleep(2)
        ck("opened by its key later: nothing is made", pats() == "", pats())
        ck("no script error", "ReaScript" not in r.windows(), r.windows())
    return T.end()


def library(var="dark13"):
    """Open Library ends on the instruments, in front, from every state. The loops keep their search, their filters and the chosen loop"""
    import test_loops as TL

    T = Report("new tracks library")
    ck = T.check
    r = installed(0, variant=var, ini={"dockheight": 398, "diskcheck": 0, "undomask": 0})
    d = r.dir + "/home/Samples/Pack"
    TL.library(d)
    TL.probe(r)
    with r:
        w = Window(r, T)
        K = w.K
        L = w.L
        see = lambda: dict(
            zip(
                ("page", "what", "now", "key", "rows", "text"),
                L('return r.GetExtState("LoopTest","s")').split("|"),
            )
        )
        lamps = lambda: L('return ts(ids"LIBRARY").." "..ts(ids"LOOPS")')
        front = lambda: L(
            'local h=find("Browser") return tostring(h~=nil and r.BR_Win32_IsWindowVisible(h))'
        )

        def shut():
            if lamps()[0] == "1":
                L('run"LIBRARY"')
                time.sleep(1.2)
            if lamps()[0] == "1":
                L('run"LIBRARY"')
                time.sleep(1.2)

        def view(p):  # with the button of the bar, as a user does it
            L(
                'run"%s"' % ("LOOPS" if p == "loops" else "LIBRARY")
            ) if lamps() != "1 1" or p != "loops" else None
            wait(lambda: see().get("page") == p, 8)
            time.sleep(0.4)

        def new(how):
            w.main()
            n = w.tracks()
            if how == "NEW_INST":
                L('run"NEW_INST"')
            else:
                w.open()
                [K.press(x) for x in (["2"] if how == "two" else [])]
                K.press("enter")
                w.gone()
            wait(lambda: w.tracks() > n, 5)
            return n

        def good(what, how, page="sounds", text=""):
            n = new(how)
            ok = wait(
                lambda: see().get("page") == page and front() == "true" and lamps() == "1 0", 5
            )
            time.sleep(0.5)
            q = see()
            ck(
                f"{what}, {how}: the instruments in front",
                ok
                and q["page"] == page
                and q["text"] == text
                and int(q["rows"]) >= 0
                and front() == "true"
                and lamps() == "1 0",
                (q, front(), lamps()),
            )
            ck(
                "... the wish is used up",
                L('return r.GetExtState("ReaPertinoLive","LibrarySounds")') == "",
            )
            c = L(
                'return r.GetCursorContext2(true)..(find("Browser")==r.BR_Win32_GetFocus() and "library" or "")'
            )
            ck("... the keyboard stays with the tracks", "library" not in c, c)
            ck(
                "... on the new track",
                L("return trk()") == "4" and w.tracks() > n,
                L("return trk()"),
            )
            L("r.Undo_DoUndo2(0) tsel(3) r.Main_OnCommand(40914,0)")
            time.sleep(0.3)

        HOW = ("NEW_INST", "one")
        for page in ("sounds", "fx", "all"):
            for how in HOW:
                shut()
                L(f'r.SetExtState("ReaPertino","library_page","{page}",true)')
                good(f"closed, last view {page}", how)
        # the loops: searched, a loop chosen, it plays
        shut()
        L('run"LOOPS"')
        wait(lambda: see().get("rows") == "8", 12)
        time.sleep(0.5)
        for i, how in enumerate(HOW + ("two",)):
            if see()["text"] != "ba":
                K.click(1755, 150)
                [K.press(c, seen=False) for c in "ba"]
                K.press("down")
                K.press("enter")
                wait(lambda: see()["rows"] == "2", 4)
                K.click(1720, TL.ROW(1))
                time.sleep(0.5)
            a = see()
            ck(
                "(the loops, two found, one chosen)",
                (a["page"], a["text"], a["rows"]) == ("loops", "ba", "2") and a["key"] != "-",
                a,
            )
            good("the loops, searched", how)
            ck("... the loop is silent", see()["now"] == "-", see())
            L('run"LOOPS"')
            wait(lambda: see()["page"] == "loops", 5)
            time.sleep(0.5)
            b = see()
            ck(
                "... back to the loops: search and chosen loop are there",
                [a[x] for x in ("text", "rows", "key")] == [b[x] for x in ("text", "rows", "key")],
                (a, b),
            )
        # typing in the search field just then
        K.click(1755, 150)
        K.press("s", seen=False)
        good("typing a search for loops", "NEW_INST")
        L('run"LOOPS"')
        wait(lambda: see()["page"] == "loops", 5)
        time.sleep(0.4)
        ck("... its text is there again", see()["text"] != "", see())
        K.click(1755, 150)
        K.press("escape")
        K.press("escape")
        time.sleep(0.3)
        # covered by another tab
        for page in ("loops", "sounds"):
            for how in HOW:
                shut()
                view(page) if page == "loops" else (
                    L('r.SetExtState("ReaPertino","library_page","sounds",true)'),
                    view("sounds"),
                )
                L('if ts(ids"LISTS")~=1 then run"LISTS" end')
                wait(lambda: front() == "false", 5)
                ck(f"(covered: {page})", front() == "false", front())
                good(f"covered, {page}", how)
                L('if ts(ids"LISTS")==1 then run"LISTS" end')
                time.sleep(1.2)
                L('if ts(ids"LISTS")==1 then run"LISTS" end')
                time.sleep(1)
        # a window of its own, the main window or another one over it
        shut()
        place = L('return r.GetExtState("ReaPertino","place_library")')
        L('r.SetExtState("ReaPertino","place_library","0 300 700 200 150",true)')
        for page in ("sounds", "loops"):
            for how in HOW:
                view(page)
                ck("(it floats)", L('return r.DockIsChildOfDock(find("Browser"))') == "-1")
                good(f"floating, {page}", how)
        shut()
        L(f'r.SetExtState("ReaPertino","place_library","{place}",true)')
        # an audio track gets the effects, that is what the Library follows a recording with;
        # nothing is opened that is not wanted
        L('r.SetExtState("ReaPertino","new_tracks","kind=audio;audio_library=1",false)')
        view("loops")
        good("an audio track with Open Library", "one", "fx")
        L('r.SetExtState("ReaPertino","new_tracks","kind=inst;library=0",false)')
        shut()
        new("one")
        time.sleep(1.5)
        ck(
            "without Open Library it stays closed, no wish is left",
            lamps() == "0 0" and L('return r.GetExtState("ReaPertinoLive","LibrarySounds")') == "",
            lamps(),
        )
        TL.faults(T, L)
        ck("no script error", "ReaScript" not in r.windows(), r.windows())
    return T.end()


def busy(var="dark13"):
    """the same through the real window, with a slow instrument"""
    T = Report("new tracks busy")
    ck = T.check
    r = installed(0, variant=var, ini={"dockheight": 398, "undomask": 0, "projmaxlen": 0})
    p = f"{r.dir}/{SCR_DIR}/reapertino_ui.lua"
    s = open(p).read()
    a = "function U.say(text, bad, seconds)"
    assert s.count(a) == 1
    open(p, "w").write(s.replace(a, a + ' if text then r.SetExtState("NT","said",text,false) end '))
    with r:
        w = Window(r, T)
        K = w.K
        L = w.L
        said = lambda: L('return r.GetExtState("NT","said")')
        ours = lambda: L(
            'local o={} for i=1,r.CountTracks(0) do local _,s=r.GetTrackName(T(i)) if s:find("^Inst") then o[#o+1]=i..":"..r.TrackFX_GetCount(T(i)) end end return table.concat(o," ")'
        )
        hist = lambda: L('return tostring(r.Undo_CanUndo2(0)).."|"..tostring(r.Undo_CanRedo2(0))')
        raw = lambda: "ReaScript" not in r.windows() and not RAW.search(said())
        ALL = "4:1 5:1 6:1 7:1 8:1 9:1"
        SIX = "ReaPertino: New software instrument tracks (6)|nil"
        L(
            'r.SetExtState("ReaPertino","new_tracks","inst=fx:VST3i%3A Slow One (Test);inst_name=Slow One;library=0",false)'
        )

        def begin(ready=2, pre=""):
            if w.rect():
                K.press("escape")
                K.press("escape")
                w.gone(3)
            time.sleep(1.1)
            L(
                'r.Main_OnCommand(1016,0) while r.EnumProjects(1) do r.Main_openProject("noprompt:"..os.getenv("RP_OUT").."/a.rpp") r.Main_OnCommand(40860,0) end r.Main_openProject("noprompt:"..os.getenv("RP_OUT").."/a.rpp") tsel(3) r.Main_OnCommand(40914,0) r.SetMediaTrackInfo_Value(T(1),"D_VOL",.7) r.Undo_OnStateChangeEx2(0,"mine",-1,-1) r.SetExtState("NT","said","",false) N0=r.CountTracks(0) '
                + pre
            )
            w.main()
            w.open()
            K.press("6", seen=False)
            K.press("enter", seen=False)
            wait(lambda: len(ours().split()) >= ready, 8, 0.02)

        def good(what, tracks=ALL, step=SIX, said_=""):
            ok = w.gone(15)
            time.sleep(0.3)
            ck(
                f"{what}: ready, the window closes",
                ok and ours() == tracks and hist() == step,
                (ok, ours(), hist(), said()),
            )
            ck(f"{what}: no message", said() == said_ and raw(), (said(), r.windows()))

        def stays(what, text, tracks, step):
            T.until(
                f"{what}: a sentence, the window stays",
                lambda: said() == text and bool(w.rect()),
                lambda: (said(), w.rect()),
                8,
            )
            time.sleep(0.8)
            ck(
                f"{what}: the tracks",
                ours() == tracks and hist() == step and raw(),
                (ours(), hist(), r.windows()),
            )

        begin()
        good("nothing")
        begin()
        L("r.Main_OnCommand(40029,0)")
        good("Undo")
        L("r.Main_OnCommand(40029,0)")
        ck("... one Undo takes them", ours() == "", ours())
        begin(pre="r.Undo_DoUndo2(0)")
        L("r.Main_OnCommand(40030,0)")
        good("Redo")
        begin()
        L("for i=1,r.CountTracks(0) do r.SetTrackSelected(T(i),i==4) end r.Main_OnCommand(40005,0)")
        good("one deleted", "4:1 5:1 6:1 7:1 8:1", SIX.replace("6", "5"))
        begin(3)
        L(
            'for i=1,r.CountTracks(0) do r.SetTrackSelected(T(i),select(2,r.GetTrackName(T(i))):find("^Inst")~=nil) end GONE=r.CountSelectedTracks(0) r.Main_OnCommand(40005,0)'
        )
        k = 6 - int(L("return GONE"))
        good("all deleted", " ".join(f"{4 + i}:1" for i in range(k)), SIX.replace("6", str(k)))
        begin()
        L(
            'r.SetOnlyTrackSelected(T(4)) r.ReorderSelectedTracks(1,0) r.Undo_OnStateChangeEx2(0,"moved",-1,-1)'
        )
        good("one moved", "2:1 5:1 6:1 7:1 8:1 9:1")
        begin()
        L('r.SetMediaTrackInfo_Value(T(2),"D_VOL",.4) r.Undo_OnStateChangeEx2(0,"volume",-1,-1)')
        good("a step in between")
        begin()
        L('r.SetMediaTrackInfo_Value(T(2),"D_VOL",.4) r.Undo_OnStateChangeEx2(0,"volume",-1,-1)')
        K.press("escape", seen=False)
        T.until(
            "... then Escape: a sentence",
            lambda: (
                re.fullmatch(
                    r"The project was changed while the instruments were loading\. The \d tracks that are ready stay\.",
                    said(),
                )
                is not None
                and bool(w.rect())
            ),
            lambda: (said(), w.rect()),
        )
        k = len(ours().split())
        ck(
            "... and that many tracks",
            k >= 2 and f" {k} tracks" in said() and hist() == SIX.replace("6", str(k)) and raw(),
            (ours(), said(), hist()),
        )
        im = w.picture()
        y = [y for y in range(180, 330) if sum(im.getpixel((400, y))) < 120 * 3]
        ck("... it can be read in the window", len(y) > 5, len(y))
        for _ in range(3):
            L("r.Main_OnCommand(40029,0)")
        ck("... Undo takes them, Redo of the older step", ours() == "", ours())
        begin()
        K.press("escape", seen=False)
        T.until(
            "Escape alone: nothing is left, no message",
            lambda: ours() == "" and hist() == "mine|nil" and said() == "" and bool(w.rect()),
            lambda: (ours(), hist(), said()),
        )
        # tabs, projects
        begin()
        L("PRJ=r.EnumProjects(-1) r.Main_OnCommand(40859,0)")
        time.sleep(1.5)
        a = (L("return r.CountTracks(0)"), bool(w.rect()))
        ck(
            "another project tab: nothing goes there, the window waits",
            a == ("0", True) and raw(),
            a,
        )
        L("r.SelectProjectInstance(PRJ)")
        good("... back again")
        begin()
        L("PRJ=r.EnumProjects(-1) r.Main_OnCommand(40859,0)")
        time.sleep(0.6)
        K.press("escape", seen=False)
        time.sleep(0.6)
        ck(
            "Stop while it waits: none is left",
            L("return r.CountTracks(PRJ)-N0") == "0" and bool(w.rect()) and raw(),
            L("return r.CountTracks(PRJ)-N0"),
        )
        begin()
        L(
            'r.Main_OnCommand(40859,0) r.SelectProjectInstance(r.EnumProjects(0)) r.Main_openProject("noprompt:"..os.getenv("RP_OUT").."/a.rpp") r.Main_OnCommand(40860,0)'
        )
        stays("its tab closed", "The project was closed, so loading has stopped.", "", "nil|nil")
        begin()
        L('r.Main_openProject("noprompt:"..os.getenv("RP_OUT").."/a.rpp")')
        stays(
            "the project opened again",
            "The project was closed, so loading has stopped.",
            "",
            "nil|nil",
        )
        K.press("2", seen=False)
        K.press("enter")
        ck("... then it works again", w.gone(8) and len(ours().split()) == 2, (ours(), said()))
        # playing with the key, saving, the window once more, recording
        begin()
        w.main()
        K.press("space", seen=False)
        good("playing")
        ck("... it plays", L("return r.GetPlayState()") == "1")
        L("r.Main_OnCommand(1016,0)")
        begin()
        L(
            'local f=io.open(os.getenv("RP_OUT").."/a.rpp") KEEP=f:read("a") f:close() r.Main_OnCommand(40026,0)'
        )
        good("saved")
        L('local f=io.open(os.getenv("RP_OUT").."/a.rpp","w") f:write(KEEP) f:close()')
        ck("... not saved yet as it is now", L("return r.IsProjectDirty(0)") == "1")
        begin()
        w.main()
        K.press("cmd+alt+n", seen=False)
        T.until(
            "its key in the main window: closed, nothing is left",
            lambda: not w.rect() and ours() == "" and hist() == "mine|nil" and raw(),
            lambda: (w.rect(), ours(), hist(), r.windows()),
        )
        begin()
        L('run"NEW_TRACKS" run"NEW_TRACKS"')
        time.sleep(3)
        ck(
            "its command twice at once: one window at most, all of them or none",
            ours() in ("", ALL) and raw(),
            (ours(), r.windows()),
        )
        begin()
        L('run"NEW_INST" r.Undo_OnStateChange("x")')
        time.sleep(0.3)
        ok = w.gone(15)
        n = ours()
        ck(
            "New Software Instrument Track meanwhile: both are there",
            ok and len(n.split()) == 7 and raw(),
            (ok, n, said()),
        )
        begin(
            pre='r.SetMediaTrackInfo_Value(T(3),"I_RECINPUT",4096|63<<5) r.SetMediaTrackInfo_Value(T(3),"I_RECARM",1) r.Undo_OnStateChangeEx2(0,"armed",-1,-1) ITEMS=r.CountTrackMediaItems(T(3)) r.Main_OnCommand(1013,0)'
        )
        good("recording")
        ck("... it goes on", L("return r.GetPlayState()") == "5")
        L("r.Main_OnCommand(40667,0)")
        time.sleep(0.6)
        ck(
            "... the recording is there, on its track only",
            int(L("return r.CountTrackMediaItems(T(3))-ITEMS")) > 0
            and hist() == "Recorded media|nil"
            and len(ours().split()) == 6,
            (L("return r.CountTrackMediaItems(T(3))-ITEMS"), hist()),
        )
        L('for i=1,r.CountTracks(0) do r.SetMediaTrackInfo_Value(T(i),"I_RECARM",0) end')
        ck("no script error", raw(), (said(), r.windows()))
    return T.end()


RAW = re.compile(r"\.lua|traceback|attempt to|bad argument|\[string|nil value")


def meanwhile():
    """what the user or REAPER does between two rounds: no script text, no lost tracks, and stopped tracks never come back"""
    T = Report("new tracks meanwhile")
    ck = T.check
    with project_lab(only=("one",)) as p:
        L = lambda c, **k: p.lua(KITN + c, **k)
        L(FAKE + f'NT=dofile("{MOD}")')

        def begin(rounds, n=4, redo=False, pre=""):
            p.load("one")
            L(
                'tsel(3) r.Main_OnCommand(40914,0) r.SetMediaTrackInfo_Value(T(1),"D_VOL",.7) r.Undo_OnStateChangeEx2(0,"mine",-1,-1) '
                + (
                    'r.SetMediaTrackInfo_Value(T(1),"D_VOL",.6) r.Undo_OnStateChangeEx2(0,"later",-1,-1) r.Undo_DoUndo2(0) '
                    if redo
                    else ""
                )
                + pre
                + f' O=NT.read() O.kind="inst" O.inst="fx:VST3i: Slow One (Test)" O.inst_name="Slow One" J=NT.start(O,{n})'
            )
            a = p.snap()
            [L("NT.step(J)") for _ in range(rounds)]
            return a

        def end():
            return L("local n=0 while NT.step(J) and n<99 do n=n+1 end return tostring(J.fault)")

        ours = lambda: L(
            'local o={} for i=1,r.CountTracks(0) do local _,s=r.GetTrackName(T(i)) if s:find("^Inst") then o[#o+1]=i..":"..r.TrackFX_GetCount(T(i)) end end return table.concat(o," ")'
        )
        hist = lambda: L('return tostring(r.Undo_CanUndo2(0)).."|"..tostring(r.Undo_CanRedo2(0))')
        VOL = 'r.SetMediaTrackInfo_Value(T(1),"D_VOL",.5) r.Undo_OnStateChangeEx2(0,"%s",-1,-1)'
        STEP = "ReaPertino: New software instrument tracks (%d)|nil"

        def good(what, n=4, places=None, step=None):
            f = end()
            q = ours()
            ck(f"{what}: no message", f == "nil", f)
            ck(
                f"{what}: the tracks are there, with their instrument",
                q == (places or " ".join(f"{4 + i}:1" for i in range(n))),
                q,
            )
            h = hist()
            ck(f"{what}: one step for them", h == (step or STEP % n), h)

        # Undo and Redo of an older step: they do what they say, the tracks that they take along are made again
        begin(3)
        L("r.Undo_DoUndo2(0)")
        good("Undo")
        L("r.Undo_DoUndo2(0)")
        ck(
            "Undo: Undo takes all of them",
            ours() == "" and hist().startswith("nil|"),
            (ours(), hist()),
        )
        L("r.Undo_DoRedo2(0)")
        ck("Undo: Redo brings all of them", ours() == "4:1 5:1 6:1 7:1", ours())
        begin(3, redo=True)
        L("r.Undo_DoRedo2(0)")
        good("Redo")
        L("r.Undo_DoUndo2(0)")
        ck(
            "Redo: Undo leaves the redone step",
            ours() == "" and hist().startswith("later|"),
            (ours(), hist()),
        )
        begin(3, redo=True)
        L("r.Undo_DoUndo2(0) r.Undo_DoRedo2(0)")
        good("Undo and Redo at once")
        begin(1)
        L("r.Undo_DoUndo2(0)")
        good("Undo before the first track")
        begin(3)
        L("r.Undo_DoUndo2(0)")
        L("NT.stop(J)")
        ck(
            "Undo, then Stop: none is left, Redo brings only the older step",
            ours() == "" and hist() == "nil|mine",
            (ours(), hist()),
        )
        L("r.Undo_DoRedo2(0)")
        ck("... none comes back", ours() == "", ours())
        # deleting: those stay away, the others come
        for w, c in (
            (
                "with the command of REAPER",
                "r.SetOnlyTrackSelected(J.tracks[%d]) r.Main_OnCommand(40005,0)",
            ),
            ("by a script", "r.DeleteTrack(J.tracks[%d])"),
        ):
            begin(4)
            L(c % 1)
            good(f"the first one deleted {w}", 3)
            begin(4)
            L(c % 3)
            good(f"the last one deleted {w}", 3)
            begin(2)
            L(c % 1)
            good(f"the only one so far deleted {w}", 3)
            begin(3, n=3)
            L("for i=2,1,-1 do " + c.replace("%d", "i") + " end")
            good(f"all so far deleted {w}", 1, step="ReaPertino: New software instrument track|nil")
        begin(4)
        L(
            "for i=3,1,-1 do r.SetOnlyTrackSelected(J.tracks[i]) r.Main_OnCommand(40005,0) end r.DeleteTrack(T(1))"
        )
        good(
            "all of them and another track deleted",
            1,
            places="3:1",
            step="ReaPertino: New software instrument track|nil",
        )
        begin(3)
        L("r.SetOnlyTrackSelected(T(3)) r.Main_OnCommand(40005,0)")
        good("the track above them deleted", 4, places="3:1 4:1 5:1 6:1")
        # moved: the others follow the last one
        begin(3)
        L(
            'r.SetOnlyTrackSelected(J.tracks[2]) r.ReorderSelectedTracks(12,0) r.Undo_OnStateChangeEx2(0,"moved",-1,-1)'
        )
        f = end()
        q = ours()
        ck(
            "one is moved: nothing is lost",
            f == "nil" and len(q.split()) == 4 and "0" not in [x.split(":")[1] for x in q.split()],
            (f, q),
        )
        begin(3)
        L(
            'r.SetOnlyTrackSelected(J.tracks[1]) r.SetTrackSelected(J.tracks[2],true) r.ReorderSelectedTracks(7,0) r.Undo_OnStateChangeEx2(0,"moved",-1,-1)'
        )
        k = L(
            'local o={} for i=1,r.CountTracks(0) do if r.GetMediaTrackInfo_Value(T(i),"I_FOLDERDEPTH")~=0 then o[#o+1]=r.GetMediaTrackInfo_Value(T(i),"I_FOLDERDEPTH") end end return table.concat(o," ")'
        )
        f = end()
        q = ours()
        d = L(
            'local d=0 for i=1,r.CountTracks(0) do d=d+r.GetMediaTrackInfo_Value(T(i),"I_FOLDERDEPTH") end return d'
        )
        ck(
            "moved into a stack: nothing is lost, the stack still ends",
            f == "nil" and len(q.split()) == 4 and float(d) == 0,
            (f, q, d, k),
        )
        # own steps in between
        for name in ("volume", "mine"):
            begin(3)
            L(VOL % name)
            good(f'a step "{name}"')
            L("r.Undo_DoUndo2(0)")
            L("r.Undo_DoUndo2(0)")
            ck(f'a step "{name}": two more Undo, all is as before', ours() == "", ours())
            begin(3)
            L(VOL % name)
            L("NT.stop(J)")
            f = L("return tostring(J.fault)")
            a = ours()
            h = hist()
            ck(
                f'a step "{name}", then Stop: the ready ones stay, it says so',
                a == "4:1 5:1"
                and f
                == "The project was changed while the instruments were loading. The 2 tracks that are ready stay.",
                (a, f, h),
            )
            seen = []
            for _ in range(4):
                L("r.Undo_DoUndo2(0)")
                seen.append(ours())
            ck(
                f"... Undo takes them and none comes back",
                seen[-1] == "" and all(len(x) >= len(y) for x, y in zip([a] + seen, seen)),
                seen,
            )
        a = begin(3, redo=True)
        L("NT.stop(J)")
        c = p.snap()
        ck(
            "nothing in between, Stop: as before, Redo too",
            not any(diff(a, c, x) for x in ("project", "view", "select", "undo")),
            [diff(a, c, x) for x in ("project", "view", "select", "undo")],
        )
        begin(3)
        L(VOL % "volume")
        L("r.Undo_DoUndo2(0)")
        L("NT.step(J)")
        L("NT.stop(J)")
        a = ours()
        q = []
        for c in ("Redo", "Redo", "Undo", "Undo", "Undo", "Redo"):
            L(f"r.Undo_Do{c}2(0)")
            q.append(ours())
        ck(
            "a step, Undo, Stop: ready ones stay, or none ever comes back",
            (a != "" and q[4] == "") or not any([a] + q),
            (a, q),
        )
        begin(3)
        L(VOL % "volume")
        L("r.Undo_DoUndo2(0)")
        L("NT.stop(J)")
        a = ours()
        q = []
        for c in ("Redo", "Undo", "Undo", "Redo"):
            L(f"r.Undo_Do{c}2(0)")
            q.append(ours())
        ck(
            "a step, Undo and Stop at once: Redo cannot bring stopped ones",
            a == "4:1" and q[0] == a and q[2] == "",
            (a, q),
        )
        begin(3)
        L(VOL % "volume")
        L(
            "r.SetOnlyTrackSelected(J.tracks[1]) r.SetTrackSelected(J.tracks[2],true) r.Main_OnCommand(40005,0)"
        )
        L("NT.step(J)")
        L("r.Undo_DoUndo2(0)")
        good("a step, both deleted, Undo", 4)
        begin(4, n=4)
        L("for i=3,1,-1 do r.DeleteTrack(J.tracks[i]) end")
        L("NT.step(J)")
        L("r.DeleteTrack(J.tracks[4])")
        ck("all deleted after the last one: no message", end() == "nil" and ours() == "", ours())
        begin(3)
        L(VOL % "volume")
        L(
            "local f=reaper.SetTrackStateChunk reaper.SetTrackStateChunk=function() reaper.SetTrackStateChunk=f return false end"
        )
        f = end()
        ck(
            "a step, then one that fails: a sentence, the ready ones stay",
            f == "Slow One could not be loaded. The 2 tracks that are ready stay."
            and ours() == "4:1 5:1",
            (f, ours()),
        )
        # another project tab: waits, and goes on when this one is in front again
        begin(3)
        L("PRJ=r.EnumProjects(-1) r.Main_OnCommand(40859,0)")
        q = [L('return tostring(NT.step(J)).." "..tostring(J.waiting)') for _ in range(3)]
        ck(
            "another project in front: it waits",
            q == ["true true"] * 3 and L("return r.CountTracks(0)") == "0",
            q,
        )
        L("r.SelectProjectInstance(PRJ)")
        good("... back again")
        L(
            "for i=9,0,-1 do local q=r.EnumProjects(i) if q and q~=PRJ then r.SelectProjectInstance(q) r.Main_OnCommand(40860,0) end end"
        )
        a = begin(3)
        L("PRJ=r.EnumProjects(-1) r.Main_OnCommand(40859,0) NT.step(J) NT.stop(J)")
        q = L(
            'return r.CountTracks(PRJ).." "..tostring(r.Undo_CanUndo2(PRJ)).." "..tostring(J.fault)'
        )
        ck("Stop while it waits: none is left", q == "12 mine nil", q)
        L("r.Main_OnCommand(40860,0)")
        begin(3)
        L(
            'PRJ=r.EnumProjects(-1) r.Main_OnCommand(40859,0) NT.step(J) r.SetMediaTrackInfo_Value(r.GetTrack(PRJ,0),"D_VOL",.5) r.Undo_OnStateChangeEx2(PRJ,"volume",-1,-1) NT.stop(J)'
        )
        q = L(
            'return r.CountTracks(PRJ).." "..tostring(r.Undo_CanUndo2(PRJ)).." "..tostring(J.fault)'
        )
        ck(
            "... a step there meanwhile: the ready ones stay there",
            q.startswith("14 ") and "ready stay" in q,
            q,
        )
        L("r.Main_OnCommand(40860,0)")
        for r0 in (1, 3):
            begin(r0)
            L(
                'P1=os.getenv("RP_OUT").."/other.rpp" local f=io.open(P1,"w") f:write("<REAPER_PROJECT 0.1 \\"7.86\\" 1\\n  <TRACK\\n    NAME other\\n  >\\n>\\n") f:close() r.Main_openProject("noprompt:"..P1)'
            )
            f = end()
            ck(
                f"another project opened in its place, round {r0}: a sentence, nothing goes into it",
                f == "The project was closed, so loading has stopped."
                and L('return r.CountTracks(0).." "..tostring(r.Undo_CanUndo2(0))') == "1 nil",
                (f, L("return r.CountTracks(0)")),
            )
        L("r.Main_OnCommand(40859,0) BEG=1")
        L("KEEP=r.EnumProjects(-1)")
        begin(3)
        L(
            'PRJ=r.EnumProjects(-1) r.Main_OnCommand(40859,0) NT.step(J) OTHER=r.EnumProjects(-1) r.SelectProjectInstance(PRJ) r.Main_openProject("noprompt:"..os.getenv("RP_OUT").."/other.rpp") r.Main_OnCommand(40860,0)'
        )
        f = end()
        ck("its tab closed: a sentence", f == "The project was closed, so loading has stopped.", f)
        L("NT.stop(J)")
        L(
            'while r.EnumProjects(1) do r.Main_openProject("noprompt:"..os.getenv("RP_OUT").."/other.rpp") r.Main_OnCommand(40860,0) end'
        )
        # playing goes on; saving
        begin(2)
        L("r.Main_OnCommand(1007,0)")
        good("playing")
        ck("... it still plays", L("return r.GetPlayState()") == "1")
        L("r.Main_OnCommand(1016,0)")
        SAVED = 'r.Main_SaveProjectEx(0,os.getenv("RP_OUT").."/mid.rpp",0) r.Main_openProject("noprompt:"..os.getenv("RP_OUT").."/mid.rpp") tsel(3) r.Main_OnCommand(40914,0) '
        for stop in (0, 1):
            begin(0)
            L(SAVED + " J=NT.start(O,4) NT.step(J) NT.step(J) NT.step(J) r.Main_OnCommand(40026,0)")
            if stop:
                L("NT.stop(J)")
                ck(
                    "saved, then Stop: the project is not saved as it is now",
                    ours() == "" and L("return r.IsProjectDirty(0)") == "1",
                    (ours(), L("return r.IsProjectDirty(0)")),
                )
            else:
                good("saved meanwhile")
                ck("... there is something to save again", L("return r.IsProjectDirty(0)") == "1")
        begin(0)
        L(SAVED + " J=NT.start(O,4) NT.step(J) NT.step(J) NT.step(J) NT.stop(J)")
        ck("not saved, then Stop: nothing to save", L("return r.IsProjectDirty(0)") == "0")
        # an empty project
        p.load("one")
        L(
            'for i=r.CountTracks(0),1,-1 do r.DeleteTrack(T(i)) end r.Undo_OnStateChangeEx2(0,"mine",-1,-1) J=NT.start(O,3)'
        )
        [L("NT.step(J)") for _ in range(3)]
        ck("no track before: no step in between", hist() == "mine|nil", hist())
        good("no track before", 3, places="1:1 2:1 3:1")
        # recording
        REC = 'r.GetSetRepeat(0) tsel(3) r.SetMediaTrackInfo_Value(T(3),"I_RECINPUT",4096|63<<5) r.SetMediaTrackInfo_Value(T(3),"I_RECARM",1) r.Undo_OnStateChangeEx2(0,"armed",-1,-1) ITEMS=r.CountMediaItems(0) r.Main_OnCommand(1013,0) '
        for stop in (0, 1):
            begin(0, pre=REC)
            [L("NT.step(J)") for _ in range(3)]
            ck("recording goes on", L("return r.GetPlayState()") == "5")
            if stop:
                L("NT.stop(J)")
            else:
                good("recording")
            time.sleep(0.4)
            L("r.Main_OnCommand(40667,0)")
            time.sleep(0.4)
            q = L("return r.CountMediaItems(0)-ITEMS")
            h = hist()
            v = (
                L(
                    'local o={} for i=1,r.CountTracks(0) do if select(2,r.GetTrackName(T(i))):find("^Inst") then o[#o+1]=r.CountTrackMediaItems(T(i)) end end return table.concat(o," ")'
                )
                if not stop
                else "1 0 0 0"
            )
            ck(
                "... nothing is recorded on the tracks that were loading; the first one is selected at the end and records from there",
                v in ("1 0 0 0", "2 0 0 0"),
                v,
            )
            ck(
                "... the recording is there, on its track"
                + (", the new ones are not" if stop else ""),
                q != "0" and h == "Recorded media|nil" and (ours() == "") == bool(stop),
                (q, h, ours()),
            )
        # an error in the script
        begin(3)
        L(
            'local f=reaper.InsertTrackAtIndex reaper.InsertTrackAtIndex=function() reaper.InsertTrackAtIndex=f error("bang") end'
        )
        f = end()
        ck(
            "an error in the script: a plain sentence",
            f == "The tracks could not be made. Nothing was created."
            and not RAW.search(f)
            and ours() == "",
            (f, ours()),
        )
    return T.end()


PARTS_ = {
    "handover": handover,
    "library": library,
    "busy": busy,
    "meanwhile": meanwhile,
    "sounds": sounds,
    "engine": engine,
    "load": load,
    "window": window,
    "modal": modal,
    "look": look,
    "wm": wm,
    "bare": bare,
}
if __name__ == "__main__":
    sys.exit(PARTS_[sys.argv[1]](*sys.argv[2:]))
