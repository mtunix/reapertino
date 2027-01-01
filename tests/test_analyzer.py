#!/usr/bin/env python3
"""The Analyzer of the Smart Controls, the live spectrum behind the curve of a ReaEQ: test_analyzer.py chain (it stays behind its ReaEQ whatever REAPER does with the plug-ins, Undo, copies, other projects), playing (nobody hears when it is moved, nothing gets lost, Redo stays), sound (renders with and
without it are the same sample for sample, no latency), hear (the levels and the frequencies are right, each effect has its own place, it sleeps when nobody looks), panel (the switch with a real mouse: Undo, Stereo Out, frozen, bypassed,
offline, several equalizers), paint [variant scale] (only the picture is painted while it moves), lists (the Inspector, settings, the menus and the Library do not count it as a plug-in), without (its projects on a computer without ReaPertino), look [variant scale]"""

from common import *
import array, math, tempfile, wave

ANALYZER = ROOT + "/scripts/reapertino_analyzer.lua"
EAR = ROOT + "/scripts/reapertino_analyzer_ear.lua"
JSFX = "Effects/ReaPertino/reapertino_analyzer.jsfx"
# inside REAPER: A the module, T(i) track i, 0 is the Stereo Out; add(track, letters) puts plug-ins on a track: C ReaComp, D ReaDelay, E1 E2 ... ReaEQs with this name, a the Analyzer of the ReaEQ in front of it; show(track) gives these letters back
LUA = f"""local r=reaper A=A or dofile("{ANALYZER}")
local function T(i) return i==0 and r.GetMasterTrack(0) or r.GetTrack(0,i-1) end
local NAMES={{C="ReaComp",D="ReaDelay",E="ReaEQ",S="ReaSynth",M="JS: Volume Adjustment"}}
local function add(t,s) for x in s:gmatch("%S+") do local n=r.TrackFX_GetCount(t) if x=="a" then A.switch_on(t,n-1) else r.TrackFX_AddByName(t,NAMES[x:sub(1,1)],false,-1) r.TrackFX_SetNamedConfigParm(t,n,"renamed_name",x) end end end
local function show(t) local o={{}} for i=0,r.TrackFX_GetCount(t)-1 do local _,n=r.TrackFX_GetNamedConfigParm(t,i,"renamed_name") o[#o+1]=A.is_ours(t,i) and "a" or n end return table.concat(o," ") end
local function all() local o={{}} for i=0,r.CountTracks(0) do o[#o+1]=show(T(i)) end return table.concat(o," / ") end
local function at(t,x) for i=0,r.TrackFX_GetCount(t)-1 do local _,n=r.TrackFX_GetNamedConfigParm(t,i,"renamed_name") if n==x and not A.is_ours(t,i) then return i end end return -1 end
local function clear() r.Main_OnCommand(40769,0) for i=r.CountTracks(0),1,-1 do r.DeleteTrack(T(i)) end local m=T(0) while r.TrackFX_GetCount(m)>0 do r.TrackFX_Delete(m,0) end end
local function undo() return tostring(r.Undo_CanUndo2(0)) end
"""


def begin(**k):
    r = installed(**k)
    r.start()
    r.close_about()
    L = lambda c, t=60: r.lua(LUA + c, timeout=t)
    return r, L


# ---------------- Staying behind its ReaEQ ----------------


def test_chain(T):
    """REAPER's own functions move, copy and delete, only the helper that runs in the background puts things right"""
    r, L = begin(ini={"undomaxmem": 100})
    with_tracks = lambda *chains: L(
        "clear() "
        + " ".join(
            f'r.InsertTrackAtIndex({i},false) add(T({i + 1}),"{c}")' for i, c in enumerate(chains)
        )
        + ' r.Undo_OnStateChangeEx2(0,"scene",-1,-1)'
    )
    chains = lambda: L("return all()")
    undo = lambda: L("return undo()")

    def after(what, code, expect, step=None):
        """step: the undo step that must stand at the top"""
        L(code)
        T.until(what, lambda: chains() == expect, lambda: f"{chains()!r} instead of {expect!r}")
        r.rounds(12)
        T.check(what + ", and it stays so", chains() == expect, chains())
        if step:
            T.check(what + ": no undo step of ours", step in undo(), undo())

    try:
        with_tracks("C E1 a D")
        T.check("it stands right behind", chains() == " / C E1 a D", chains())
        r.rounds(12)
        # moved by REAPER
        after(
            "the ReaEQ goes to the end",
            'r.TrackFX_CopyToTrack(T(1),at(T(1),"E1"),T(1),3,true)',
            " / C D E1 a",
            "FX",
        )
        L("r.Undo_DoUndo2(0)")
        T.until("one Undo is enough", lambda: chains() == " / C E1 a D", chains)
        L("r.Undo_DoRedo2(0)")
        T.until("Redo", lambda: chains() == " / C D E1 a", chains)
        r.rounds(12)
        L("r.Undo_DoUndo2(0)")
        T.until("and Undo again", lambda: chains() == " / C E1 a D", chains)
        after(
            "a plug-in is dropped between the two",
            'r.TrackFX_CopyToTrack(T(1),at(T(1),"D"),T(1),2,true)',
            " / C E1 a D",
        )
        after(
            "the Analyzer itself is dragged away",
            "r.TrackFX_CopyToTrack(T(1),2,T(1),0,true)",
            " / C E1 a D",
        )
        after(
            "a new plug-in between the two",
            'r.TrackFX_AddByName(T(1),"ReaGate",false,-1002) r.TrackFX_SetNamedConfigParm(T(1),2,"renamed_name","G") r.Undo_OnStateChangeEx2(0,"named",-1,-1)',
            " / C E1 a G D",
        )
        # deleted
        after("the ReaEQ is deleted", 'r.TrackFX_Delete(T(1),at(T(1),"E1"))', " / C G D", "FX")
        L("r.Undo_DoUndo2(0)")
        T.until("Undo brings both back", lambda: chains() == " / C E1 a G D", chains)
        r.rounds(12)
        T.check("and they stay", chains() == " / C E1 a G D", chains())
        after("only the Analyzer is deleted: it is off", "r.TrackFX_Delete(T(1),2)", " / C E1 G D")
        after("another plug-in is deleted", "r.TrackFX_Delete(T(1),0)", " / E1 G D")

        # several on a track
        with_tracks("E1 a E2 a E3 C")
        after(
            "three, the first one goes to the end",
            "r.TrackFX_CopyToTrack(T(1),0,T(1),5,true)",
            " / E2 a E3 C E1 a",
        )
        after(
            "one that is off is dropped between",
            'r.TrackFX_CopyToTrack(T(1),at(T(1),"E3"),T(1),1,true)',
            " / E2 a E3 C E1 a",
        )
        after(
            "one of them is deleted, the one that is off stays off",
            'r.TrackFX_Delete(T(1),at(T(1),"E2"))',
            " / E3 C E1 a",
        )
        with_tracks("E1 E2 a")
        after(
            "the second of two is deleted, the first one stays off",
            "r.TrackFX_Delete(T(1),1)",
            " / E1",
        )
        with_tracks("E1 a E2 a")
        after(
            "two change their places", "r.TrackFX_CopyToTrack(T(1),2,T(1),0,true)", " / E2 a E1 a"
        )

        # other tracks
        with_tracks("C E1 a", "D")
        after(
            "the ReaEQ goes to another track",
            "r.TrackFX_CopyToTrack(T(1),1,T(2),0,true)",
            " / C / E1 a D",
            "FX",
        )
        L("r.Undo_DoUndo2(0)")
        T.until("Undo", lambda: chains() == " / C E1 a / D", chains)
        after("to the Stereo Out", "r.TrackFX_CopyToTrack(T(1),1,T(0),0,true)", "E1 a / C / D")
        after("and back", "r.TrackFX_CopyToTrack(T(0),0,T(2),1,true)", " / C / D E1 a")
        after(
            "a copy of the ReaEQ alone is off",
            "r.TrackFX_CopyToTrack(T(2),1,T(1),0,false)",
            " / E1 C / D E1 a",
        )
        after(
            "a copy of the Analyzer alone goes",
            "r.TrackFX_CopyToTrack(T(2),2,T(1),2,false)",
            " / E1 C / D E1 a",
        )

        # copies of tracks
        with_tracks("C E1 a D E2 a")
        L("r.SetOnlyTrackSelected(T(1)) r.Main_OnCommand(40062,0)")
        T.until(
            "a track is duplicated", lambda: chains() == " / C E1 a D E2 a / C E1 a D E2 a", chains
        )
        r.rounds(12)
        links = lambda i: L(
            f'local _,s=r.GetSetMediaTrackInfo_String(T({i}),"P_EXT:reapertino_analyzer","",false) local n=0 for a,e in s:gmatch("({{%S+}}) ({{%S+}})") do for x=0,5 do if r.TrackFX_GetFXGUID(T({i}),x)==a and r.TrackFX_GetFXGUID(T({i}),x-1)==e then n=n+1 end end end return n'
        )
        T.until("the copy knows its own pairs", lambda: links(2) == "2", lambda: links(2))
        T.check("the first one keeps its pairs", links(1) == "2", links(1))
        after(
            "in the copy each one stays with its own",
            'r.TrackFX_CopyToTrack(T(2),at(T(2),"E1"),T(2),5,true)',
            " / C E1 a D E2 a / C D E2 a E1 a",
        )
        after("the first one is deleted, the copy stays", "r.DeleteTrack(T(1))", " / C D E2 a E1 a")
        L("r.SetOnlyTrackSelected(T(1)) r.Main_OnCommand(40210,0) r.Main_OnCommand(42398,0)")
        T.until(
            "copy and paste of a track",
            lambda: chains() == " / C D E2 a E1 a / C D E2 a E1 a",
            chains,
        )

        # offline REAPER does not know the file of a plug-in
        with_tracks("C E1 a D")
        after(
            "ReaEQ and Analyzer are set offline",
            "for i=1,2 do r.TrackFX_SetOffline(T(1),i,true) end",
            " / C E1 a D",
        )
        after(
            "moved while they are offline",
            "r.TrackFX_CopyToTrack(T(1),1,T(1),3,true)",
            " / C D E1 a",
        )
        after("and online again", "r.TrackFX_SetOffline(T(1),2,false)", " / C D E1 a")

        # what must not be touched
        with_tracks("C E1 a D")
        r.rounds(12)
        n = L("return r.GetProjectStateChangeCount(0)")
        time.sleep(1)
        T.check("at rest nothing is written", n == L("return r.GetProjectStateChangeCount(0)"))
        L(
            'r.TrackFX_SetNamedConfigParm(T(1),3,"parallel","1") r.TrackFX_AddByName(T(1),"ReaEQ",false,-1000) r.TrackFX_SetNamedConfigParm(T(1),0,"renamed_name","E9") r.TrackFX_SetNamedConfigParm(T(1),1,"parallel","1")'
        )
        T.check(
            "nothing comes between two parallel plug-ins",
            "parallel" in L("return tostring(A.why_not(T(1),0))"),
            L("return tostring(A.why_not(T(1),0))"),
        )
        T.check(
            "elsewhere it can be switched",
            L('return tostring(A.why_not(T(1),at(T(1),"C")))') == "nil",
        )
        # a parallel plug-in keeps its mark, and all values stay when the state of the track is written
        with_tracks("C E1 a D M")
        L(
            'r.TrackFX_SetNamedConfigParm(T(1),3,"parallel","1") r.TrackFX_SetNamedConfigParm(T(1),4,"parallel","1") r.TrackFX_SetNamedConfigParm(T(1),3,"parallel","0") r.TrackFX_SetParam(T(1),1,1,.4) r.TrackFX_SetParam(T(1),0,0,.3) r.TrackFX_SetEnabled(T(1),0,false) r.GetFXEnvelope(T(1),0,1,true) r.TrackFX_Show(T(1),3,3) r.SetMediaTrackInfo_Value(T(1),"D_VOL",.5)'
        )
        look = lambda: L(
            'local t=T(1) local o={} for i=0,r.TrackFX_GetCount(t)-1 do if not A.is_ours(t,i) then local x={show(t):sub(1,0),r.TrackFX_GetFXGUID(t,i),tostring(r.TrackFX_GetEnabled(t,i)),tostring(r.TrackFX_GetFloatingWindow(t,i)~=nil),select(2,r.TrackFX_GetNamedConfigParm(t,i,"parallel")),tostring(r.GetFXEnvelope(t,i,1,false)~=nil)} for p=0,5 do x[#x+1]=("%.5f"):format(r.TrackFX_GetParam(t,i,p)) end o[#o+1]=table.concat(x," ") end end table.sort(o) return r.GetMediaTrackInfo_Value(t,"D_VOL").."\\n"..table.concat(o,"\\n")'
        )
        r.rounds(12)
        before = look()
        after(
            "moved among them",
            'r.TrackFX_CopyToTrack(T(1),at(T(1),"E1"),T(1),0,true)',
            " / E1 a C D M",
        )
        T.check("everything else is as it was", look() == before, (before, look()))

        # saved, opened again and in another project
        L(
            'r.Main_SaveProjectEx(0,os.getenv("RP_OUT").."/a.rpp",0) r.Main_openProject("noprompt:"..os.getenv("RP_OUT").."/a.rpp")'
        )
        T.until("saved and opened", lambda: chains() == " / E1 a C D M", chains)
        after(
            "it still belongs to it", "r.TrackFX_CopyToTrack(T(1),0,T(1),4,true)", " / C D M E1 a"
        )
        L(
            "r.SetOnlyTrackSelected(T(1)) r.Main_OnCommand(40210,0) r.Main_OnCommand(41929,0) r.Main_OnCommand(42398,0)"
        )
        T.until("pasted into another project", lambda: chains() == " / C D M E1 a", chains)
        after("there too", "r.TrackFX_CopyToTrack(T(1),3,T(1),0,true)", " / E1 a C D M")

        # a recording is not disturbed
        with_tracks("E1 a C")
        L("r.SetMediaTrackInfo_Value(T(1),'I_RECARM',1) r.Main_OnCommand(1013,0)")
        if T.until("it records", lambda: int(L("return r.GetPlayState()").split(".")[0]) & 4):
            L("r.TrackFX_CopyToTrack(T(1),0,T(1),2,true)")
            r.rounds(15)
            T.check("while it records nothing is moved", chains() == " / a C E1", chains())
            L("r.Main_OnCommand(40668,0)")
            T.until("but afterwards", lambda: chains() == " / C E1 a", chains)
        # what it costs in a large project. The helper asks A.keep_settled ten times a second
        for with_ours in (False, True):
            L(
                f'clear() r.PreventUIRefresh(1) for i=1,500 do r.InsertTrackAtIndex(i-1,false) for _=1,5 do r.TrackFX_AddByName(T(i),"JS: Volume Adjustment",false,-1) end {"if i%10==0 then local n=r.TrackFX_AddByName(T(i),NAMES.E,false,-1) r.TrackFX_AddByName(T(i),'JS:ReaPertino/reapertino_analyzer.jsfx',false,-1) end" if with_ours else ""} end r.PreventUIRefresh(-1)',
                300,
            )
            r.rounds(12)
            idle, change = (
                float(x)
                for x in L(
                    "A.keep_settled() local t=r.time_precise() for _=1,1000 do A.keep_settled() end local idle,sum=r.time_precise()-t,0 for i=1,10 do r.SetMediaTrackInfo_Value(T(1),'D_VOL',i/10) r.Undo_OnStateChangeEx2(0,'x',-1,-1) t=r.time_precise() A.keep_settled() sum=sum+r.time_precise()-t end return idle..' '..sum*100"
                ).split()
            )
            name = "500 tracks with 2500 plug-ins" + (" and 50 Analyzers" if with_ours else "")
            print(f"  {name}: {idle:.4f} ms at rest, {change:.1f} ms after a change")
            T.check(name + ": next to nothing at rest", idle < 0.05, idle)
            T.check(name + ": little after a change", change < 30, change)
    finally:
        r.stop()


# ---------------- While it plays ----------------

# writes what comes out of REAPER into shared memory, each sample at its place in the project
TAP = """desc:tap
options:gmem=RPTap
@init
ext_noinit=1;
@block
at=floor(play_position*srate+.5); on=play_state&1;
@sample
on && at>=0 && at<400000 ? gmem[at]=spl0; at+=1;
"""


def test_playing(T):
    """plug-ins are moved while the project plays: the sound that comes out is the same as without it. What waits is put right after Stop"""
    r = installed(ini={"undomaxmem": 100})
    with open(r.dir + "/Effects/rptap.jsfx", "w") as f:
        f.write(TAP)
    with open(r.dir + "/Effects/inert.jsfx", "w") as f:
        f.write("desc:inert\nin_pin:l\nin_pin:r\nout_pin:none\n@sample\nx=spl0;\n")
    r.start()
    r.close_about()
    L = lambda c, t=60: r.lua(LUA + c, timeout=t)
    chains = lambda: L("return all()")
    undo = lambda: L("return undo()")
    position = lambda: float(L("return r.GetPlayPosition()"))
    SECONDS = 6

    def scene(chain):
        L(
            f"""clear() r.GetSetRepeatEx(0,0) r.TrackFX_AddByName(T(0),"JS:rptap.jsfx",false,-1) r.TrackFX_SetNamedConfigParm(T(0),0,"renamed_name","tap")
            r.InsertTrackAtIndex(0,false) r.InsertTrackAtIndex(1,false) add(T(1),"{chain}") local d=at(T(1),"D") r.TrackFX_SetParamNormalized(T(1),d,0,.9)
            local k=r.GetActiveTake(r.CreateNewMIDIItemInProj(T(1),0,30)) r.MIDI_InsertNote(k,false,false,200,30000,0,48,100) r.Undo_OnStateChangeEx2(0,"scene",-1,-1)"""
        )
        r.rounds(12)

    def play(code=None, while_playing=None):
        L(
            'r.gmem_attach("RPTap") for i=0,400000 do r.gmem_write(i,0) end r.SetEditCurPos(0,false,true) r.OnPlayButton()'
        )
        if code:
            wait(lambda: position() > 2, 20, 0.02)
            L(code)
        wait(lambda: position() > SECONDS - 0.5, 20, 0.05)
        if while_playing:
            while_playing()
        wait(lambda: position() > SECONDS, 20, 0.05)
        L(
            f'r.OnStopButton() r.gmem_attach("RPTap") local f=io.open("{r.dir}/heard","wb") for i=0,{int(44100 * (SECONDS - 0.5))} do f:write(string.pack("<d",r.gmem_read(i))) end f:close() r.gmem_attach("ReaPertinoAnalyzer")'
        )
        heard = array.array("d")
        with open(r.dir + "/heard", "rb") as f:
            heard.frombytes(f.read())
        return heard

    def compare(what, before, code, then, after_stop=None):
        """before: the plug-ins. then: the order while it plays on, after_stop: and later"""
        scene(before)
        plain = play()
        T.check(what + ": a note is heard", max(map(abs, plain)) > 0.05)
        time.sleep(1)
        heard = play(
            code,
            lambda: T.check(what + ": the order while it plays", chains() == then, chains()),
        )
        differ = [i for i, (a, b) in enumerate(zip(plain, heard)) if abs(a - b) > 1e-9]
        T.check(
            what + ": nobody hears it",
            not differ,
            differ and f"{len(differ)} samples from {differ[0] / 44100:.2f} s on",
        )
        after_stop = after_stop or then
        T.until(what + ": after Stop", lambda: chains() == after_stop, chains, timeout=15)

    step = lambda code: f'r.Undo_BeginBlock2(0) {code} r.Undo_EndBlock2(0,"ours",-1)'
    try:
        # by REAPER: it waits
        compare(
            "the ReaEQ is moved",
            "S E1 a D",
            "r.TrackFX_CopyToTrack(T(1),1,T(1),3,true)",
            "tap / S a D E1 / ",
            "tap / S D E1 a / ",
        )
        T.check("the undo step is still that of REAPER", "FX" in undo(), undo())
        compare(
            "the ReaEQ is deleted",
            "S E1 a D",
            "r.TrackFX_Delete(T(1),1)",
            "tap / S a D / ",
            "tap / S D / ",
        )
        compare(
            "the ReaEQ goes to another track",
            "E1 a S D",
            "r.TrackFX_CopyToTrack(T(1),0,T(2),0,true)",
            "tap / a S D / E1",
            "tap / S D / E1 a",
        )
        # by us, in one undo step: at once
        compare(
            "moved in a step of ours",
            "S E1 a D",
            step("r.TrackFX_CopyToTrack(T(1),1,T(1),3,true) A.settle()"),
            "tap / S D E1 a / ",
        )
        T.check("one undo step", undo() == "ours", undo())
        L("r.Undo_DoUndo2(0)")
        T.until("one Undo", lambda: chains() == "tap / S E1 a D / ", chains)
        compare(
            "deleted in a step of ours",
            "S E1 a D",
            step("r.TrackFX_Delete(T(1),1) A.settle()"),
            "tap / S D / ",
        )
        compare(
            "moved to another track in a step of ours",
            "E1 a S D",
            step("r.TrackFX_CopyToTrack(T(1),0,T(2),0,true) A.settle()"),
            "tap / S D / E1 a",
        )
        compare(
            "switched on",
            "S E1 D",
            step('A.switch_on(T(1),at(T(1),"E1"))'),
            "tap / S E1 a D / ",
        )
        compare(
            "switched off",
            "S E1 a D",
            step('A.switch_off(T(1),at(T(1),"E1"))'),
            "tap / S E1 D / ",
        )

        # Again and again, because a gap comes by chance: 20 times on and off, beside any other plug-in
        def again(on, off):
            scene("S E1 D")
            plain = play()
            time.sleep(1)
            heard = play(
                f"""TIMES=0 local next_one,is_on=0,false local function f() local now=r.time_precise() if now>next_one then next_one=now+.05
                r.Undo_BeginBlock2(0) if is_on then {off} else {on} end r.Undo_EndBlock2(0,"ours",-1) is_on=not is_on TIMES=TIMES+1 end if TIMES<40 then r.defer(f) end end f()"""
            )
            T.check("40 changes were made", L("return TIMES")[:2] == "40", L("return TIMES"))
            return sum(abs(a - b) > 1e-9 for a, b in zip(plain, heard))

        T.check(
            "a plug-in without a sound added and removed 20 times: nobody hears it",
            0
            == again(
                'r.TrackFX_AddByName(T(1),"JS:inert.jsfx",false,-1002)', "r.TrackFX_Delete(T(1),2)"
            ),
        )
        differ = again("A.switch_on(T(1),1)", "A.switch_off(T(1),1)")
        T.check("the switch 20 times on and off: nobody hears it", differ == 0, differ)

        # the switch while something waits
        scene("S E1 a D E2")
        L("r.SetEditCurPos(0,false,true) r.OnPlayButton()")
        time.sleep(0.5)
        L("r.TrackFX_CopyToTrack(T(1),2,T(1),4,true)")
        r.rounds(8)
        T.check("it waits", chains() == "tap / S E1 D E2 a / ", chains())
        T.check(
            "it does not count for the other ReaEQ",
            L('return tostring(A.of(T(1),at(T(1),"E2")))') == "nil",
        )
        L(step('A.switch_on(T(1),at(T(1),"E1"))'))
        T.check("the switch brings it back at once", chains() == "tap / S E1 a D E2 / ", chains())
        L("r.OnStopButton()")

        # what is still heard after Stop is not cut either
        scene("S E1 a D")
        L(
            "r.SetMediaTrackInfo_Value(T(1),'I_RECARM',1) r.SetMediaTrackInfo_Value(T(1),'I_RECMON',1) r.SetMediaTrackInfo_Value(T(1),'I_RECINPUT',4096+(62<<5))"
        )
        time.sleep(0.7)
        L("r.StuffMIDIMessage(0,0x90,60,100)")
        peak = "r.Track_GetPeakInfo(T(1),0)"
        if T.until("a key is held", lambda: float(L("return " + peak)) > 0.01, timeout=8):
            L("r.TrackFX_CopyToTrack(T(1),1,T(1),3,true)")
            time.sleep(2)
            T.check("it waits for the hand", chains() == "tap / S a D E1 / ", chains())
            T.check("the note is still there", float(L("return " + peak)) > 0.01)
            L("r.StuffMIDIMessage(0,0x80,60,0)")
            T.until("it is quiet: now", lambda: chains() == "tap / S D E1 a / ", chains, timeout=30)
            L("r.StuffMIDIMessage(0,0x90,60,100)")
            time.sleep(0.5)
            L("r.TrackFX_CopyToTrack(T(1),2,T(1),1,true)")
            begun = time.time()
            T.until(
                "somebody plays all the time: it does not wait for ever",
                lambda: chains() == "tap / S E1 a D / ",
                chains,
                timeout=15,
            )
            T.check("but some seconds", 4 < time.time() - begun < 9, time.time() - begun)
            L("r.StuffMIDIMessage(0,0x80,60,0)")
        T.check(
            "the track is still armed and monitored",
            L(
                "return r.GetMediaTrackInfo_Value(T(1),'I_RECARM')+r.GetMediaTrackInfo_Value(T(1),'I_RECMON')"
            )[:1]
            == "2",
        )

        # nothing gets lost when the state is written
        scene("S E1 a D")
        L(
            "r.TrackFX_Show(T(1),3,3) r.TrackFX_Show(T(1),1,3) r.SetTrackAutomationMode(T(1),2) r.SetMediaTrackInfo_Value(T(1),'I_RECARM',1) local e=r.GetFXEnvelope(T(1),3,1,true) r.InsertEnvelopePoint(e,1,.3,0,0,false,false) r.Undo_OnStateChangeEx2(0,'set',-1,-1)"
        )
        look = lambda: L(
            """local d,e=at(T(1),"D"),at(T(1),"E1") local v=r.GetFXEnvelope(T(1),d,1,false) local function place(x) local w=r.TrackFX_GetFloatingWindow(T(1),x) if not w then return "closed" end local _,a,b,c,d=r.JS_Window_GetRect and r.JS_Window_GetRect(w) return table.concat({"open",tostring(a),tostring(b)},",") end return table.concat({place(d),place(e),r.GetTrackAutomationMode(T(1)),r.GetMediaTrackInfo_Value(T(1),"I_RECARM"),v and r.CountEnvelopePoints(v) or "none",r.TrackFX_GetFXGUID(T(1),d),r.TrackFX_GetFXGUID(T(1),e)}," ")"""
        )
        time.sleep(0.5)
        before = look()
        L("r.TrackFX_CopyToTrack(T(1),1,T(1),3,true)")
        T.until("put right", lambda: chains() == "tap / S D E1 a / ", chains, timeout=10)
        T.check(
            "windows, automation, record button and GUIDs are the same",
            look() == before and "closed" not in before,
            (before, look()),
        )

        # Redo stays, also when something has to be put right after Undo
        L("r.TrackFX_SetParam(T(1),at(T(1),'D'),0,.4) r.Undo_OnStateChangeEx2(0,'later',-1,-1)")
        r.rounds(8)
        L("r.Undo_DoUndo2(0)")
        r.rounds(20)
        T.check("after Undo it is right", chains() == "tap / S D E1 a / ", chains())
        T.check("Redo is still there", L("return tostring(r.Undo_CanRedo2(0))") == "later")
        L("r.Undo_DoUndo2(0)")
        r.rounds(20)
        T.check("two steps back", chains() == "tap / S E1 a D / ", chains())
        L("r.Undo_DoRedo2(0)")
        r.rounds(20)
        T.check("Redo, and it is put right", chains() == "tap / S D E1 a / ", chains())
        T.check("the next Redo too", L("return tostring(r.Undo_CanRedo2(0))") == "later")

        # which tracks are written, and a project that was only opened
        L(
            "WRITTEN={} if not OLD_WRITE then OLD_WRITE=r.SetTrackStateChunk r.SetTrackStateChunk=function(t,...) for i=0,r.CountTracks(0) do if T(i)==t then WRITTEN[#WRITTEN+1]=i end end return OLD_WRITE(t,...) end end"
        )
        scene("S E1 a D")
        L('add(T(2),"E5 C") WRITTEN={}')
        L("r.TrackFX_CopyToTrack(T(2),0,T(2),1,true)")
        r.rounds(20)
        T.check("a track without one is never written", L("return #WRITTEN") == "0")
        L(
            "r.SetEditCurPos(0,false,true) r.OnPlayButton() r.TrackFX_CopyToTrack(T(1),1,T(1),3,true)"
        )
        time.sleep(0.5)
        L(f'r.Main_SaveProjectEx(0,"{r.dir}/waits.rpp",8)')
        is_clean = L("return r.IsProjectDirty(0)")[:1] == "0"
        L("r.OnStopButton()")
        r.rounds(20)
        # REAPER 7.18 leaves the mark "changed" after such a save by a script
        if is_clean:
            T.check(
                "saved while it waits: the project is not changed afterwards",
                L("return r.IsProjectDirty(0)")[:1] == "0" and L("return #WRITTEN") == "0",
                L("return r.IsProjectDirty(0)..' '..#WRITTEN..' '..undo()..' '..all()"),
            )
        L(f'r.Main_openProject("noprompt:{r.dir}/waits.rpp")')
        r.rounds(30)
        T.check("only opened: not changed", L("return r.IsProjectDirty(0)")[:1] == "0")
        T.check("and as it was saved", chains() == "tap / S a D E1 / C E5", chains())
        L("r.SetMediaTrackInfo_Value(T(2),'D_VOL',.5) r.Undo_OnStateChangeEx2(0,'work',-1,-1)")
        T.until(
            "with the first change it is put right",
            lambda: chains() == "tap / S D E1 a / C E5",
            chains,
            timeout=10,
        )
        T.check("only on its track", L("return table.concat(WRITTEN,' ')") == "1")
        T.check("without an undo step", undo() == "work", undo())
    finally:
        r.stop()


# ---------------- The sound ----------------


def sound_file(path, f, seconds=4, channels=2, rate=44100):
    """f(t, channel) -> -1 to 1"""
    out = array.array("h")
    for i in range(int(seconds * rate)):
        for c in range(channels):
            out.append(int(max(-1, min(1, f(i / rate, c))) * 32767))
    with wave.open(path, "wb") as w:
        w.setparams((channels, 2, rate, 0, "NONE", ""))
        w.writeframes(out.tobytes())
    return path


def noise(seed=1, level=0.4):
    import random

    rand = random.Random(seed)
    return lambda t, c: rand.uniform(-level, level)


def test_sound(T):
    """64-bit renders with and without the Analyzer, also while it listens. Nothing may differ"""
    r, L = begin()
    file = r.dir + "/ren/x.wav"
    try:
        sound_file(r.dir + "/n2.wav", noise())
        sound_file(r.dir + "/n4.wav", noise(2), channels=4)
        # evaw and 64: WAV with 64-bit floating point, no dither
        L(
            f'for k,v in pairs{{RENDER_FILE="{r.dir}/ren",RENDER_PATTERN="x",RENDER_FORMAT="ZXZhd0AAAA=="}} do r.GetSetProjectInfo_String(0,k,v,true) end for k,v in pairs{{RENDER_BOUNDSFLAG=0,RENDER_STARTPOS=0,RENDER_ENDPOS=4.5,RENDER_SETTINGS=0,RENDER_ADDTOPROJ=0,RENDER_TAILFLAG=0,RENDER_DITHER=0,RENDER_NORMALIZE=0}} do r.GetSetProjectInfo(0,k,v,true) end'
        )

        def render(rate, channels):
            if os.path.exists(file):
                os.remove(file)
            # the last thing before the render: somebody asks every Analyzer, so the first second is heard by it
            L(
                f'r.GetSetProjectInfo(0,"RENDER_SRATE",{rate},true) r.GetSetProjectInfo(0,"RENDER_CHANNELS",{channels},true) r.gmem_attach("ReaPertinoAnalyzer") for i=0,r.CountTracks(0) do for f=0,r.TrackFX_GetCount(T(i))-1 do if A.is_ours(T(i),f) then local n=r.TrackFX_GetParam(T(i),f,0) local p=16+(n%100)*4096 r.gmem_write(p,n) r.gmem_write(p+1,r.gmem_read(p+1)+1) end end end r.Main_OnCommand(42230,0)',
                120,
            )
            if not wait(lambda: os.path.exists(file) and os.path.getsize(file) > 100000, 60, 0.05):
                raise RuntimeError("nothing was rendered: " + str(r.windows()))
            time.sleep(0.2)
            data = open(file, "rb").read()
            at = data.index(b"data")
            size = int.from_bytes(data[at + 4 : at + 8], "little")
            return data[at + 8 : at + 8 + size]

        def frames(data):
            v = array.array("d")
            v.frombytes(data)
            return v

        def item(track, name):
            L(
                f'r.SetOnlyTrackSelected(T({track})) r.SetEditCurPos(0,false,false) local x=r.AddMediaItemToTrack(T({track})) local k=r.AddTakeToMediaItem(x) r.SetMediaItemTake_Source(k,r.PCM_Source_CreateFromFile("{r.dir}/{name}")) r.SetMediaItemInfo_Value(x,"D_LENGTH",4)'
            )

        def curve(track, name):
            L(
                f'local t=T({track}) local e=at(t,"{name}") r.TrackFX_SetParam(t,e,1,.6) r.TrackFX_SetParam(t,e,4,.1) r.TrackFX_SetParam(t,e,10,.4)'
            )

        def compare(what, switch, channels=2, rates=(44100, 48000, 96000)):
            """switch: Lua for "on" and "off" as a list of {track, ReaEQ}"""
            for rate in rates:
                without = render(rate, channels)
                T.check(
                    f"{what}, {rate} Hz: two renders without it are the same",
                    render(rate, channels) == without,
                )
                L(
                    f"for _,x in ipairs{{{switch}}} do assert(A.switch_on(T(x[1]),at(T(x[1]),x[2]))) end"
                )
                time.sleep(0.3)
                count = L(
                    "local n=0 for i=0,r.CountTracks(0) do for f=0,r.TrackFX_GetCount(T(i))-1 do if A.is_ours(T(i),f) then n=n+1 end end end return n"
                )
                with_it = render(rate, channels)
                latency = L(
                    'local o={} for i=0,r.CountTracks(0) do for f=0,r.TrackFX_GetCount(T(i))-1 do if A.is_ours(T(i),f) then local _,v=r.TrackFX_GetNamedConfigParm(T(i),f,"pdc") o[#o+1]=v end end end return table.concat(o," ")'
                )
                L(f"for _,x in ipairs{{{switch}}} do A.switch_off(T(x[1]),at(T(x[1]),x[2])) end")
                loudest = max(map(abs, frames(without)[: 8 * rate]))
                T.check(f"{what}, {rate} Hz: something is heard", loudest > 0.01, loudest)
                differ = (
                    sum(a != b for a, b in zip(frames(without), frames(with_it)))
                    if without != with_it
                    else 0
                )
                T.check(
                    f"{what}, {rate} Hz: every sample is the same, {len(without) // 8} of them",
                    without == with_it,
                    f"{len(without)} and {len(with_it)} bytes, {differ} samples differ by up to {max(abs(a - b) for a, b in zip(frames(without), frames(with_it)))}",
                )
                T.check(
                    f"{what}, {rate} Hz: no latency",
                    latency.split() == ["0"] * int(count) and count != "0",
                    latency,
                )

        L('clear() r.InsertTrackAtIndex(0,false) add(T(1),"C E1 D")')
        item(1, "n2.wav")
        curve(1, "E1")
        compare("one track", '{1,"E1"}')
        L('add(T(0),"E5 C") r.TrackFX_SetEnabled(T(1),1,false)')
        curve(0, "E5")
        compare("the Stereo Out, and a bypassed ReaEQ", '{1,"E1"},{0,"E5"}', rates=(44100,))
        L(
            'clear() r.InsertTrackAtIndex(0,false) r.SetMediaTrackInfo_Value(T(1),"I_NCHAN",4) r.SetMediaTrackInfo_Value(T(0),"I_NCHAN",4) add(T(1),"E1 E2") '
        )
        item(1, "n4.wav")
        curve(1, "E1")
        L('r.SetMediaTrackInfo_Value(T(1),"C_MAINSEND_NCH",4)')
        compare("four channels, two of them", '{1,"E1"},{1,"E2"}', channels=4, rates=(48000,))
        # MIDI runs through both to the instrument
        L(
            'clear() r.InsertTrackAtIndex(0,false) add(T(1),"E1 S E2") local k=r.GetActiveTake(r.CreateNewMIDIItemInProj(T(1),0,3)) for i=0,5 do r.MIDI_InsertNote(k,false,false,i*480,i*480+400,0,48+i*5,100) end'
        )
        compare("notes run through it", '{1,"E1"},{1,"E2"}', rates=(48000,))
    finally:
        r.stop()


# ---------------- What it hears ----------------

# in REAPER: ears[i] listens to the first Analyzer of track i as the panel does. level(i, hz): what it shows there
EARS = (
    LUA
    + f"""ears=ears or {{}}
local function listen(i) local e=dofile("{EAR}") ears[i]=e e.on=true local function f() if ears[i]==e then local ticket for x=0,r.TrackFX_GetCount(T(i))-1 do if A.is_ours(T(i),x) then ticket=r.TrackFX_GetParam(T(i),x,0) break end end e.listen(e.on and ticket or nil,r.time_precise()) if e.watch then e.watch(e) end r.defer(f) end end f() end
local function level(i,hz) return ears[i].levels[math.floor(1+math.log(hz/20)/math.log(1000)*120+.5)] end
local function top(i) local b,v=0,-999 for n,x in ipairs(ears[i].levels) do if x>v then b,v=n,x end end return 20*1000^((b-1)/120),v end
local function frames(i) for x=0,r.TrackFX_GetCount(T(i))-1 do if A.is_ours(T(i),x) then r.gmem_attach("ReaPertinoAnalyzer") return r.gmem_read(16+(r.TrackFX_GetParam(T(i),x,0)%100)*4096+3) end end end
local function item(i,name,length) local x=r.AddMediaItemToTrack(T(i)) local k=r.AddTakeToMediaItem(x) local s=r.PCM_Source_CreateFromFile(os.getenv("RP_OUT").."/"..name) r.SetMediaItemTake_Source(k,s) r.SetMediaItemInfo_Value(x,"D_LENGTH",length or (r.GetMediaSourceLength(s))) return x end
"""
)


def test_hear(T):
    r, L = begin()
    L = lambda c, t=60: r.lua(EARS + c, timeout=t)
    numbers = lambda c: [float(x) for x in L(c).split()]
    sine = lambda hz, level, left=1, right=1: (
        lambda t, c: level * (right if c else left) * math.sin(math.tau * hz * t)
    )
    play = lambda at=0: L(f"r.OnStopButton() r.SetEditCurPos({at},false,true) r.OnPlayButton()")
    try:
        tones = {
            "low": (55, 0.5, 1, 1, -6.0),
            "mid": (1000, 0.5, 1, 1, -6.0),
            "high": (12000, 0.1, 1, 1, -20.0),
            "left": (440, 0.5, 1, 0, -9.0),  # half of the power
        }
        for name, (hz, level, left, right, _) in tones.items():
            sound_file(f"{r.dir}/{name}.wav", sine(hz, level, left, right), 2)
        L(
            'clear() r.GetSetRepeatEx(0,0) for i=1,4 do r.InsertTrackAtIndex(i-1,false) add(T(i),"E1 a") end'
        )
        for i, name in enumerate(tones, 1):
            L(f'item({i},"{name}.wav",60) listen({i})')
        play()
        time.sleep(2)
        for i, (name, (hz, _, _, _, db)) in enumerate(tones.items(), 1):
            where, loud = numbers(f"local a,b=top({i}) return a..' '..b")
            T.check(f"{name}: the frequency", abs(math.log2(where / hz)) < 0.12, (where, hz))
            T.check(f"{name}: the level", abs(loud - db) < 1, (loud, db))
            others = [f"level({i},{o[0]})" for n, o in tones.items() if n != name]
            quiet = max(numbers("return " + '.." "..'.join(others)))
            T.check(f"{name}: nothing of the other tracks", quiet < db - 40, quiet)
        # nobody asks the first two any more
        L("ears[1].on=false ears[2].on=false")
        time.sleep(2)
        a = numbers('return frames(1).." "..frames(2).." "..frames(3).." "..frames(4)')
        time.sleep(1)
        b = numbers('return frames(1).." "..frames(2).." "..frames(3).." "..frames(4)')
        T.check("those that nobody asks sleep", a[:2] == b[:2], (a, b))
        T.check(
            "the others go on, 30 times a second",
            all(20 < y - x < 45 for x, y in zip(a[2:], b[2:])),
            (a, b),
        )
        T.check(
            "the levels of those fall to nothing", numbers("local _,v=top(1) return v")[0] == -90
        )
        # behind the ReaEQ, not in front of it
        L("r.TrackFX_SetParam(T(3),0,r.TrackFX_GetNumParams(T(3),0)-4,.25)")
        time.sleep(1.5)
        cut, text = L(
            'local _,v=top(3) local _,s=r.TrackFX_GetFormattedParamValue(T(3),0,r.TrackFX_GetNumParams(T(3),0)-4,"") return ("%.2f"):format(v).." "..s'
        ).split()[:2]
        T.check(
            "it hears what the ReaEQ does", abs(float(cut) - (-20 + float(text))) < 1.5, (cut, text)
        )
        L("r.OnStopButton()")
        time.sleep(0.6)
        half = numbers("local _,v=top(4) return v")[0]
        T.check("after Stop it falls slowly", -45 < half < -12, half)
        T.until(
            "and is gone then", lambda: numbers("local _,v=top(4) return v")[0] == -90, timeout=6
        )

        # it shows a sound when it is heard, though REAPER calculates ahead
        sound_file(
            r.dir + "/late.wav",
            lambda t, c: 0.5 * math.sin(math.tau * 1000 * t) if t >= 2 else 0,
            4,
        )
        L(
            'clear() ears={} r.InsertTrackAtIndex(0,false) add(T(1),"E1 a") item(1,"late.wav") listen(1)'
        )
        time.sleep(0.3)
        L(
            "SEEN=nil ears[1].watch=function() if not SEEN and level(1,1000)>-30 then SEEN=r.GetPlayPosition() end end"
        )
        for start in (0, 1):
            L("SEEN=nil")
            play(start)
            T.until("the sound is seen", lambda: L("return SEEN and 1 or 0") == "1", timeout=8)
            seen = float(L("return SEEN or 0"))
            T.check("not before it is heard and soon after", 1.9 < seen < 2.2, seen)
            L("r.OnStopButton()")
            time.sleep(2.5)
        # the cycle
        L("r.GetSet_LoopTimeRange2(0,true,true,2.2,3.2,false) r.GetSetRepeatEx(0,1)")
        play(2.2)
        time.sleep(1.5)
        L("LOW=0 ears[1].watch=function() LOW=math.min(LOW,level(1,1000)) end")
        time.sleep(3)
        low = float(L("return LOW"))
        T.check("the picture goes on when the cycle starts again", low > -13, low)
        L("r.OnStopButton() r.GetSetRepeatEx(0,0) r.GetSet_LoopTimeRange2(0,true,true,0,0,false)")

        # the project gets another sample rate
        L(
            'clear() ears={} r.InsertTrackAtIndex(0,false) add(T(1),"E1 a") item(1,"low.wav",60) listen(1)'
        )
        for rate in (192000, 44100):
            L(
                f'r.GetSetProjectInfo(0,"PROJECT_SRATE",{rate},true) r.GetSetProjectInfo(0,"PROJECT_SRATE_USE",1,true) r.Audio_Quit() r.Audio_Init()'
            )
            play()
            time.sleep(2)
            count = []
            for _ in range(2):
                count += numbers('return frames(1).." "..r.GetPlayPosition()')
                time.sleep(1.5)
            a, at, b, now = count
            where, loud = numbers("local a,b=top(1) return a..' '..b")
            T.check(
                f"another sample rate, {rate}: still 30 times a second",
                25 < (b - a) / (now - at) < 36,
                (b - a) / (now - at),
            )
            T.check(
                "  a low tone is in its place, and narrow",
                abs(math.log2(where / 55)) < 0.12
                and abs(loud + 6) < 1
                and numbers("return level(1,110)")[0] < -40,
                (where, loud, numbers("return level(1,110)")),
            )
            L("r.OnStopButton()")
        L('r.GetSetProjectInfo(0,"PROJECT_SRATE_USE",0,true)')

        # more effects than there are places: 1 and 101 share one
        L(
            'clear() ears={} r.PreventUIRefresh(1) for i=1,101 do r.InsertTrackAtIndex(i-1,false) add(T(i),"E1 a") end r.PreventUIRefresh(-1) item(1,"low.wav",60) item(101,"mid.wav",60)',
            120,
        )
        time.sleep(1.5)
        tickets = numbers(
            "local o={} for i=1,101 do o[i]=('%.0f'):format(r.TrackFX_GetParam(T(i),1,0)) end return table.concat(o,' ')"
        )
        T.check(
            "101 effects have 101 tickets",
            len(set(tickets)) == 101 and min(tickets) > 0,
            len(set(tickets)),
        )
        play()
        for i, hz in ((1, 55), (101, 1000), (1, 55)):
            L(f"ears={{}} listen({i})")
            time.sleep(1.2)
            where, loud = numbers(f"local a,b=top({i}) return a..' '..b")
            T.check(
                f"track {i} of 101 shows its own sound",
                abs(math.log2(where / hz)) < 0.12 and loud > -8,
                (where, loud),
            )
        L("r.OnStopButton()")
        # a copy has a ticket of its own at once
        L("r.SetOnlyTrackSelected(T(1)) r.Main_OnCommand(40062,0)")
        T.until(
            "a copy has a ticket of its own",
            lambda: (
                len(
                    set(
                        numbers(
                            "return r.TrackFX_GetParam(T(1),1,0)..' '..r.TrackFX_GetParam(T(2),1,0)"
                        )
                    )
                )
                == 2
            ),
        )
        # pink noise is a level line
        b = [0.0] * 3

        def pink(t, c):
            if c:
                return pink.last
            w = pink.noise(t, c)
            b[0] = 0.99765 * b[0] + w * 0.0990460
            b[1] = 0.96300 * b[1] + w * 0.2965164
            b[2] = 0.57000 * b[2] + w * 1.0526913
            pink.last = (sum(b) + w * 0.1848) * 0.1
            return pink.last

        pink.noise = noise(3, 1)
        sound_file(r.dir + "/pink.wav", pink, 6)
        L(
            'clear() ears={} r.InsertTrackAtIndex(0,false) add(T(1),"E1 a") item(1,"pink.wav") listen(1)'
        )
        time.sleep(0.5)
        L(
            "SUM={} N=0 ears[1].watch=function() if r.GetPlayPosition()>1 then N=N+1 for i=1,121 do SUM[i]=(SUM[i] or 0)+ears[1].levels[i] end end end"
        )
        play()
        time.sleep(5)
        mean = numbers("local o={} for i=1,121 do o[i]=SUM[i]/N end return table.concat(o,' ')")
        # 80 Hz to 16 kHz
        part = mean[24:116]
        T.check("pink noise is a level line", max(part) - min(part) < 6, (min(part), max(part)))
    finally:
        r.stop()


# ---------------- The panel ----------------

EQ, CONTROLS, SWITCH, WHICH = (1115, 800), (1038, 800), (1805, 800), (1190, 800)
TRACK, MASTER = (316, 800), (390, 800)
PLOT = (1500, 955)  # in the picture, near its lower end and away from the curve


def begin_panel(chain, sound="noise", **k):
    """the Smart Controls below, playing noise on the first track"""
    r, L = begin(ini={"undomaxmem": 100, "dockheight": 300}, **k)
    LL = lambda c, t=60: r.lua(EARS + c, timeout=t)
    sound_file(r.dir + "/noise.wav", noise(), 3)
    LL(
        f'clear() r.GetSetRepeatEx(0,0) r.InsertTrackAtIndex(0,false) r.InsertTrackAtIndex(1,false) add(T(1),"{chain}") add(T(2),"E8") item(1,"noise.wav",600) r.SetOnlyTrackSelected(T(1)) r.Undo_OnStateChangeEx2(0,"scene",-1,-1)'
    )
    k = Keys(r.d, r)
    k.move(1500, 300)
    r.xkey("focus:REAPER v7")
    k.opens("smart") or k.press("y")
    time.sleep(1)
    k.click(*EQ)
    k.move(1500, 300)
    time.sleep(0.4)
    return r, LL, k


def test_panel(T):
    r, L, k = begin_panel("C E1 D")
    from PIL import Image

    chains = lambda: L("return all()")
    undo = lambda: L("return undo()")
    keep = os.environ.get("ANALYZER_SHOTS")

    def picture(name=None):
        path = f"{keep}/{name}.png" if keep and name else r.dir + "/shot.png"
        r.shot(path)
        return Image.open(path).convert("RGB")

    def is_shown(name=None):
        # the ground is almost black (67), a line of the grid has 123, the area of the Analyzer 167
        return sum(picture(name).getpixel(PLOT)) > 145

    count = lambda i=1: float(L(f"return frames({i}) or -1"))

    def runs(i=1):
        a = count(i)
        time.sleep(0.6)
        return count(i) > a

    def press(place):
        k.click(*place)
        k.move(1500, 300)
        time.sleep(0.3)

    try:
        T.check("off at first", chains() == " / C E1 D / E8", chains())
        L("r.SetEditCurPos(0,false,true) r.OnPlayButton()")
        time.sleep(0.8)
        T.check("nothing is shown while it is off", not is_shown("off"))
        press(SWITCH)
        T.until("the switch adds it", lambda: chains() == " / C E1 a D / E8", chains)
        T.check("as one undo step", undo() == "ReaPertino: Analyzer on", undo())
        T.until("the spectrum is shown", is_shown)
        is_shown("on")
        T.check("no window opens", L("return tostring(r.TrackFX_GetOpen(T(1),2))") == "false")
        T.check("only one is there and it runs", runs())
        time.sleep(1.5)
        T.check("showing makes no undo step", undo() == "ReaPertino: Analyzer on", undo())
        L("r.Undo_DoUndo2(0)")
        T.until(
            "Undo takes it away", lambda: chains() == " / C E1 D / E8" and not is_shown(), chains
        )
        L("r.Undo_DoRedo2(0)")
        T.until(
            "Redo brings it back", lambda: chains() == " / C E1 a D / E8" and is_shown(), chains
        )
        press(SWITCH)
        T.until(
            "the switch removes it", lambda: chains() == " / C E1 D / E8" and not is_shown(), chains
        )
        T.check("as one undo step too", undo() == "ReaPertino: Analyzer off", undo())
        L("r.Undo_DoUndo2(0)")
        T.until("and Undo", lambda: chains() == " / C E1 a D / E8" and is_shown(), chains)

        # it only calculates while the panel shows this track
        press(CONTROLS)
        time.sleep(1.5)
        T.check("the view Controls: it sleeps", not runs())
        press(EQ)
        T.until("the view EQ: it runs", runs)
        L("r.SetOnlyTrackSelected(T(2))")
        time.sleep(1.8)
        T.check("another track: it sleeps", not runs())
        T.check("and its spectrum is not shown there", not is_shown())
        press(SWITCH)
        T.until("the second track gets its own", lambda: chains() == " / C E1 a D / E8 a", chains)
        T.until("that one runs", lambda: runs(2))
        T.check("the first one still sleeps", not runs(1))
        T.check("a silent track shows nothing", not is_shown())
        L("r.SetOnlyTrackSelected(T(1))")
        T.until("back to the first one", lambda: runs(1) and is_shown())
        L('r.Main_OnCommand(r.NamedCommandLookup("_RSREAPERTINO_SMART"),0)')
        time.sleep(1.8)
        T.check("the panel is closed: it sleeps", not runs())
        L('r.Main_OnCommand(r.NamedCommandLookup("_RSREAPERTINO_SMART"),0)')
        time.sleep(1)
        press(EQ)
        T.until("open again", lambda: runs() and is_shown())
        L("r.Main_OnCommand(40078,0)")  # the mixer is in the same docker and covers the panel
        time.sleep(1.8)
        T.check("another tab covers the panel: it sleeps", not runs())
        L("r.Main_OnCommand(40078,0)")
        time.sleep(0.5)
        if not runs():
            L('r.Main_OnCommand(r.NamedCommandLookup("_RSREAPERTINO_SMART"),0)')
            time.sleep(0.8)
            press(EQ)
        T.until("in front again", lambda: runs() and is_shown())

        # bypassed and offline. The page of an offline one has no picture
        L("r.TrackFX_SetEnabled(T(1),1,false)")
        time.sleep(1)
        T.check("a bypassed ReaEQ: it stays visible", is_shown("bypassed") and runs())
        L("r.TrackFX_SetEnabled(T(1),1,true) r.TrackFX_SetOffline(T(1),1,true)")
        time.sleep(1.8)
        picture("offline")
        T.check("an offline ReaEQ: no spectrum", not runs())
        T.check("the Analyzer is still there", chains() == " / C E1 a D / E8 a", chains())
        L("r.TrackFX_SetOffline(T(1),1,false)")
        T.until("online again", lambda: runs() and is_shown())

        # work goes on in front of it
        L('r.TrackFX_SetParam(T(1),1,4,.25) r.Undo_OnStateChangeEx2(0,"flat",-1,-1)')
        time.sleep(0.5)
        gain = lambda: float(L("return (r.TrackFX_GetParam(T(1),1,4))"))
        old = gain()
        k.drag(890, 897, 890, 870)
        T.until("a point can be dragged while it moves", lambda: gain() > old + 0.02, gain)
        T.until("in one undo step", lambda: undo() == "ReaPertino: EQ Bell", undo)

        # the Stereo Out
        L('add(T(0),"E7") r.Undo_OnStateChangeEx2(0,"scene 2",-1,-1)')
        time.sleep(0.8)
        press(MASTER)
        time.sleep(0.6)
        T.check("the Stereo Out has a switch of its own", not is_shown())
        press(SWITCH)
        T.until("it goes on there", lambda: chains().startswith("E7 a / "), chains)
        T.until("the spectrum of the Stereo Out", lambda: runs(0) and is_shown("master"))
        L("r.Undo_DoUndo2(0)")
        T.until("Undo on the Stereo Out", lambda: chains().startswith("E7 / "), chains)
        press(TRACK)

        # several equalizers
        L('add(T(1),"E2")')
        time.sleep(0.8)
        press(WHICH)
        k.press("down")
        k.press("down")
        k.press("enter")
        time.sleep(0.6)
        T.check("the second equalizer is off", not is_shown("second"))
        press(SWITCH)
        T.until(
            "each has its own switch", lambda: chains().endswith("/ C E1 a D E2 a / E8 a"), chains
        )
        T.until("the second one is shown", is_shown)
        press(SWITCH)
        T.until(
            "and off again, the first one stays",
            lambda: chains().endswith("/ C E1 a D E2 / E8 a"),
            chains,
        )

        # frozen
        L(
            "r.OnStopButton() r.SetOnlyTrackSelected(T(1)) local x=r.GetTrackMediaItem(T(1),0) r.SetMediaItemInfo_Value(x,'D_LENGTH',2) r.Main_OnCommand(41223,0)"
        )
        T.until(
            "frozen", lambda: L("return r.GetMediaTrackInfo_Value(T(1),'I_FREEZECOUNT')")[:1] == "1"
        )
        L("r.SetEditCurPos(0,false,true) r.OnPlayButton()")
        time.sleep(1)
        shot = picture("frozen")
        # the page says "is frozen" and has no picture: nothing changes there
        same = (
            picture().crop((640, 830, 1900, 1040)).tobytes()
            == picture().crop((640, 830, 1900, 1040)).tobytes()
        )
        T.check("a frozen track shows no spectrum", same)
        edge = shot.getpixel((SWITCH[0] - 28, SWITCH[1]))
        T.check("its switch is grey", max(edge) < 60 and max(edge) - min(edge) < 8, edge)
        top = undo()
        press(SWITCH)
        T.check(
            "and does nothing",
            undo() == top and L("return r.TrackFX_GetCount(T(1))") == "0",
            (undo(), chains()),
        )
        L("r.OnStopButton() r.SetOnlyTrackSelected(T(1)) r.Main_OnCommand(41644,0)")
        T.until("unfrozen it is back", lambda: chains().endswith("/ C E1 a D E2 / E8 a"), chains)
        links = L(
            'local _,s=r.GetSetMediaTrackInfo_String(T(1),"P_EXT:reapertino_analyzer","",false) return s'
        )
        T.check(
            "with its mark",
            links == L('return r.TrackFX_GetFXGUID(T(1),2).." "..r.TrackFX_GetFXGUID(T(1),1)'),
            links,
        )

        # no equalizer, no switch
        L("r.TrackFX_Delete(T(2),0) r.SetOnlyTrackSelected(T(2))")
        time.sleep(0.8)
        edge = picture("none").getpixel((SWITCH[0] - 28, SWITCH[1]))
        T.check("without a ReaEQ the switch is grey", max(edge) < 60, edge)
    finally:
        r.stop()


# ---------------- What is painted ----------------


def test_paint(T, variant="dark13", scale="1"):
    """while the sound moves only the picture is painted, not the page, and it looks the same as when the whole page is drawn"""
    from PIL import Image, ImageChops

    k = float(scale)
    r, L = begin(
        variant=variant,
        scale=k,
        size=(int(1920 * k), int(1080 * k)),
        ini={"undomaxmem": 100, "dockheight": int(300 * k), "mixwnd_vis": 0},
    )
    L = lambda c, t=60: r.lua(EARS + c, timeout=t)
    path = r.dir + "/Scripts/ReaPertino/"

    def patch(file, *pairs):
        with open(path + file) as f:
            text = f.read()
        for old, new in pairs:
            assert text.count(old) == 1, (file, old)
            text = text.replace(old, new)
        with open(path + file, "w") as f:
            f.write(text)

    # T_PAGES, T_PARTS and T_TURNS (of the script) count, T_DO "hold": the levels stay, "page": and the whole page is drawn
    count = 'local n="{0}" r.SetExtState("T",n,tostring((tonumber(r.GetExtState("T",n)) or 0)+1),false) '
    patch(
        "reapertino_panel_smart.lua",
        ('view = "controls", -- or "eq"', 'view = "eq",'),
        ("local function draw()\n", "local function draw()\n" + count.format("pages")),
        (
            "  Panel.step_analyzer()\n",
            '  local order=r.GetExtState("T","do") if order=="" then '
            + count.format("turns")
            + 'Panel.step_analyzer() elseif order=="page" then U.dirty=true r.SetExtState("T","do","hold",false) end\n',
        ),
    )
    patch(
        "reapertino_smart_panel_analyzer.lua",
        ("    compose(WINDOW)\n", "    compose(WINDOW) " + count.format("parts") + "\n"),
    )
    counted = lambda: [
        int(x)
        for x in L(
            'return r.GetExtState("T","pages").." "..r.GetExtState("T","parts").." "..r.GetExtState("T","turns")'
        ).split()
    ]
    panel = lambda: (
        Image.open(r.dir + "/shot.png")
        .convert("RGB")
        .crop((int(235 * k), int(780 * k), int(1920 * k), int(1055 * k)))
    )

    def shot():
        r.shot(r.dir + "/shot.png")
        return panel()

    try:
        sound_file(r.dir + "/noise.wav", noise(), 3)
        L(
            'clear() r.InsertTrackAtIndex(0,false) add(T(1),"E1 a") r.TrackFX_SetParam(T(1),0,1,.4) r.TrackFX_SetParam(T(1),0,4,.15) item(1,"noise.wav",600) r.SetOnlyTrackSelected(T(1)) r.Main_OnCommand(r.NamedCommandLookup("_RSREAPERTINO_SMART"),0)'
        )
        time.sleep(1)
        L("r.SetEditCurPos(0,false,true) r.OnPlayButton()")
        time.sleep(1.5)
        before = counted()
        time.sleep(3)
        pages, parts, turns = (b - a for a, b in zip(before, counted()))
        T.check("the page is not drawn again and again", pages <= 3, pages)
        T.check("the picture moves, no more than 36 times a second", 5 <= parts <= 110, parts)
        # a busy computer gives the script fewer turns, which is not its fault
        T.check("... in most turns of the script", parts >= 0.6 * turns, (parts, turns))
        for round_ in (1, 2):
            L('r.SetExtState("T","do","hold",false)')
            time.sleep(0.4)
            part = shot()
            L('r.SetExtState("T","do","page",false)')
            time.sleep(0.4)
            page = shot()
            differ = ImageChops.difference(part, page).getbbox()
            T.check(f"part and page look the same ({round_})", differ is None, differ)
            L('r.SetExtState("T","do","",false)')
            time.sleep(0.7)
            T.check("and it moves on", ImageChops.difference(page, shot()).getbbox() is not None)
        L("r.OnStopButton()")
        time.sleep(5)
        before = counted()
        time.sleep(1.5)
        T.check(
            "after Stop, when all has fallen, nothing is painted",
            counted()[:2] == before[:2],
            (before, counted()),
        )
        L("r.TrackFX_SetParam(T(1),0,1,.2)")
        time.sleep(0.8)
        T.check("a new curve draws the page", counted()[0] > before[0])
    finally:
        r.stop()


# ---------------- Other lists ----------------


def test_lists(T):
    r, L = begin(ini={"undomaxmem": 100})
    from PIL import Image

    chains = lambda: L("return all()")
    undo = lambda: L("return undo()")
    P = f'P=P or dofile("{ROOT}/scripts/reapertino_plugins.lua") '
    try:
        L(
            'clear() r.InsertTrackAtIndex(0,false) r.InsertTrackAtIndex(1,false) add(T(1),"E1 a C") add(T(2),"C") r.SetOnlyTrackSelected(T(1)) r.Undo_OnStateChangeEx2(0,"scene",-1,-1)'
        )
        k = Keys(r.d, r)
        k.move(900, 500)
        time.sleep(1)
        # the slots of the Inspector: the first at y 604, one every 21 pixels
        slot = lambda i, strip=0: (57 + 115 * strip, 604 + 21 * i)

        def blue(i, strip=0):
            r.shot(r.dir + "/shot.png")
            x, y = slot(i, strip)
            red, _, b = Image.open(r.dir + "/shot.png").convert("RGB").getpixel((x - 32, y))
            return b > red + 60

        T.until(
            "two slots for two plug-ins",
            lambda: [blue(i) for i in range(3)] == [True, True, False],
            lambda: [blue(i) for i in range(3)],
        )

        def drag(what, a, b, expect, step, mods=()):
            k.drag(*a, *b, mods)
            k.move(900, 500)
            T.until(what, lambda: chains() == expect, lambda: f"{chains()!r} instead of {expect!r}")
            T.check(what + ": one undo step", undo() == "ReaPertino: " + step, undo())

        drag("the ReaEQ is moved down", slot(0), slot(1), " / C E1 a / C", "Move plug-in")
        L("r.Undo_DoUndo2(0)")
        T.until("Undo", lambda: chains() == " / E1 a C / C", chains)
        drag(
            "another one is moved up in front of it",
            slot(1),
            slot(0),
            " / C E1 a / C",
            "Move plug-in",
        )
        drag("to the free slot", slot(0), slot(2), " / E1 a C / C", "Move plug-in")
        drag("to the Stereo Out", slot(0), slot(0, 1), "E1 a / C / C", "Move plug-in")
        L("r.Undo_DoUndo2(0)")
        T.until("Undo there", lambda: chains() == " / E1 a C / C", chains)
        drag(
            "a copy has one too", slot(0), slot(0, 1), "E1 a / E1 a C / C", "Copy plug-in", ("alt",)
        )
        drag(
            "a copy on the same strip",
            slot(0),
            slot(2),
            "E1 a / E1 a C E1 a / C",
            "Copy plug-in",
            ("alt",),
        )
        L("r.Undo_DoUndo2(0)")
        T.until("Undo of the copy", lambda: chains() == "E1 a / E1 a C / C", chains)

        def right_click(x, y):
            k.move(x, y)
            time.sleep(0.3)
            k.button(3, 1)
            time.sleep(0.1)
            k.button(3, 0)
            time.sleep(0.5)

        right_click(*slot(0))
        k.press("down", seen=False)
        k.press("enter")
        T.until("No Plug-in removes both", lambda: chains() == "E1 a / C / C", chains)
        T.check("in one step", undo() == "ReaPertino: Remove plug-in", undo())
        L("r.Undo_DoUndo2(0)")
        T.until("Undo of that", lambda: chains() == "E1 a / E1 a C / C", chains)

        # channel strip settings
        L(P + 'assert(P.save(T(1),"With Analyzer"))')
        text = open(r.dir + "/FXChains/With Analyzer.RfxChain").read()
        T.check(
            "a setting has the plug-ins without it",
            "reapertino_analyzer" not in text
            and text.count("BYPASS") == 2
            and text.count("WAK") == 2,
            text,
        )
        L(P + 'assert(P.load(T(2),"With Analyzer.RfxChain"))')
        T.until("and it can be loaded", lambda: chains() == "E1 a / E1 a C / E1 C", chains)
        L(P + 'assert(P.load(T(1),"With Analyzer.RfxChain"))')
        r.rounds(12)
        T.check("in the place of a ReaEQ that has one", chains() == "E1 a / E1 C / E1 C", chains())
        L("r.Undo_DoUndo2(0) A.switch_on(T(1),0)") if not chains().startswith(
            "E1 a / E1 a"
        ) else None

        # the lists of plug-ins
        T.check(
            "it is not among the plug-ins to choose from",
            L(
                P
                + 'local n,all=0,P.all(true) for _,x in ipairs(all) do if x.name:find("Analyzer (ReaPertino)",1,true) then n=n+1 end end return n.." "..(#all>20 and "many" or #all)'
            )
            == "0 many",
        )
        T.check(
            "REAPER itself knows it",
            L(
                'local i=0 while true do local ok,n=r.EnumInstalledFX(i) if not ok then return "no" end if n:find("Analyzer (ReaPertino)",1,true) then return "yes" end i=i+1 end'
            )
            == "yes",
        )
        L('clear() r.InsertTrackAtIndex(0,false) add(T(1),"E1 a C")')
        T.check(
            "the Smart Controls have no part for it",
            L(
                f'E=dofile("{ROOT}/scripts/reapertino_smart_engine.lua") local o={{}} for _,b in ipairs(E.layout(T(1)).blocks) do o[#o+1]=b.name end return table.concat(o," ")'
            )
            == "E1 C",
        )
        T.check(
            "the plug-ins of the user",
            L('return table.concat(A.plugins_of_user(T(1))," ")') == "0 2",
        )

        # Bounce Regions in Place without effects: all is as before
        sound_file(r.dir + "/noise.wav", noise(), 2)
        r.lua(
            EARS
            + 'item(1,"noise.wav") r.SelectAllMediaItems(0,true) r.SetMediaItemInfo_Value(r.GetMediaItem(0,0),"D_POSITION",1) r.Undo_OnStateChangeEx2(0,"scene",-1,-1)'
        )
        answer = L(
            f'local B=dofile("{ROOT}/scripts/reapertino_bounce.lua") local o=B.options and B.options() or {{}} o.bypass=true local ok,why=B.go(o,"bounced") return tostring(ok).." "..tostring(why).." "..tostring(B.raw)',
            60,
        )
        T.check("Bounce Regions in Place", L("return r.CountTracks(0)") == "2", answer)
        T.check(
            "leaves it on",
            "E1 a C" in chains() and L("return tostring(r.TrackFX_GetEnabled(T(1),1))") == "true",
            chains(),
        )
    finally:
        r.stop()


# ---------------- Without ReaPertino ----------------


def test_without(T):
    """the project of somebody who uses the Analyzer, opened where ReaPertino is not installed"""
    r, L = begin()
    folder = tempfile.mkdtemp(prefix="analyzer-")
    render = f'for k,v in pairs{{RENDER_FILE="{folder}",RENDER_PATTERN="NAME",RENDER_FORMAT="ZXZhd0AAAA=="}} do r.GetSetProjectInfo_String(0,k,v,true) end for k,v in pairs{{RENDER_BOUNDSFLAG=0,RENDER_STARTPOS=0,RENDER_ENDPOS=3,RENDER_SETTINGS=0,RENDER_ADDTOPROJ=0,RENDER_TAILFLAG=0,RENDER_DITHER=0,RENDER_NORMALIZE=0,RENDER_SRATE=48000,RENDER_CHANNELS=2}} do r.GetSetProjectInfo(0,k,v,true) end r.Main_OnCommand(42230,0)'

    def sound(name):
        path = f"{folder}/{name}.wav"
        if not wait(lambda: os.path.exists(path) and os.path.getsize(path) > 100000, 60, 0.05):
            raise RuntimeError("nothing was rendered")
        time.sleep(0.3)
        data = open(path, "rb").read()
        return data[data.index(b"data") + 8 :][: 3 * 48000 * 16]

    bare = None
    try:
        sound_file(folder + "/noise.wav", noise(), 2.5)
        r.lua(
            EARS.replace('os.getenv("RP_OUT")', f'"{folder}"')
            + 'clear() r.InsertTrackAtIndex(0,false) add(T(1),"C E1 a D") add(T(0),"E2 a") r.TrackFX_SetParam(T(1),1,1,.6) r.TrackFX_SetParam(T(0),0,4,.1) item(1,"noise.wav")'
        )
        L(f'r.Main_SaveProjectEx(0,"{folder}/song.rpp",0) ' + render.replace("NAME", "with"))
        with_it = sound("with")
        r.stop()
        bare = lab(ini={"undomaxmem": 100})
        with bare:
            bare.close_about()
            B = lambda c, t=60: bare.lua("local r=reaper " + c, timeout=t)
            # REAPER lists the plug-ins that are missing, as for any other one, and goes on after OK
            B(f'r.defer(function() r.Main_openProject("noprompt:{folder}/song.rpp") end)')
            T.until(
                "REAPER says what is missing",
                lambda: "Project Load Warning" in str(bare.windows()),
                bare.windows,
            )
            bare.shot(os.environ.get("ANALYZER_SHOTS", bare.dir) + "/missing.png")
            bare.xkey("focus:Project Load Warning", "Return")
            time.sleep(1.5)
            T.check(
                "the project opens",
                "REAPER v7" in str(bare.windows()) and B("return r.CountTracks(0)") == "1",
                bare.windows(),
            )
            T.check("the effect is not there", not os.path.exists(bare.dir + "/" + JSFX))
            T.check(
                "all plug-ins are in their places",
                B(
                    "return r.TrackFX_GetCount(r.GetTrack(0,0))..' '..r.TrackFX_GetCount(r.GetMasterTrack(0))"
                )
                == "4 2",
            )
            B(render.replace("NAME", "bare"))
            T.check("it sounds the same, sample for sample", sound("bare") == with_it)
            ours = B(
                f'local A=dofile("{ANALYZER}") return tostring(A.is_ours(r.GetTrack(0,0),2))..tostring(A.is_ours(r.GetTrack(0,0),1))'
            )
            T.check("a missing one is still known", ours == "truefalse", ours)
            answer = B(
                f'local A=dofile("{ANALYZER}") r.InsertTrackAtIndex(1,false) local t=r.GetTrack(0,1) r.TrackFX_AddByName(t,"ReaEQ",false,-1) return tostring(A.switch_on(t,0)).." "..r.TrackFX_GetCount(t)'
            )
            T.check("it cannot be switched on there, and says so", answer == "false 1", answer)
            B(f'r.Main_SaveProjectEx(0,"{folder}/again.rpp",0)')
            again = open(folder + "/again.rpp").read()
            T.check(
                "saved there, it is still in the project",
                again.count("reapertino_analyzer.jsfx") == 2,
                again.count("reapertino_analyzer.jsfx"),
            )
    finally:
        r.stop()
        shutil.rmtree(folder)


# ---------------- The look ----------------


def test_look(T, variant="dark13", scale="1"):
    """both looks, sharp screens and narrow windows; ANALYZER_SHOTS=folder keeps the pictures"""
    from PIL import Image

    k = float(scale)
    keep = os.environ.get("ANALYZER_SHOTS")
    for wide in (1920, 1000, 820, 700) if k == 1 else (1920,):
        r, L = begin(
            variant=variant,
            scale=k,
            size=(int(wide * k), int(1080 * k)),
            ini={"undomaxmem": 100, "dockheight": int(300 * k), "mixwnd_vis": 0},
        )
        L = lambda c, t=60, r=r: r.lua(EARS + c, timeout=t)
        try:
            sound_file(r.dir + "/noise.wav", noise(), 3)
            L(
                'clear() r.InsertTrackAtIndex(0,false) add(T(1),"E1 a E2") r.TrackFX_SetParam(T(1),0,1,.4) r.TrackFX_SetParam(T(1),0,4,.15) item(1,"noise.wav",60) r.SetOnlyTrackSelected(T(1))'
            )
            # the view EQ is chosen in the panel itself: no mouse is needed for a picture
            path = r.dir + "/Scripts/ReaPertino/reapertino_panel_smart.lua"
            text = open(path).read()
            assert 'view = "controls", -- or "eq"' in text
            open(path, "w").write(text.replace('view = "controls", -- or "eq"', 'view = "eq",'))
            L('r.Main_OnCommand(r.NamedCommandLookup("_RSREAPERTINO_SMART"),0)')
            time.sleep(1)
            L("r.SetEditCurPos(0,false,true) r.OnPlayButton()")
            time.sleep(1.5)
            a = float(L("return frames(1)"))
            path = f"{keep}/look-{variant}-{scale}-{wide}.png" if keep else r.dir + "/shot.png"
            r.shot(path)
            T.check(f"{variant} {scale} {wide}: it runs", float(L("return frames(1)")) > a)
            shot = Image.open(path).convert("RGB")
            # near the lower end of the picture, and at its upper end, where the sound does not reach
            low, high = (
                sum(shot.getpixel((int((wide - 420) * k), int(y * k)))) for y in (974, 834)
            )
            T.check(
                f"{variant} {scale} {wide}: the area is lighter than the ground",
                low > 1.5 * high,
                (low, high),
            )
        finally:
            r.stop()


def main():
    part = sys.argv[1] if len(sys.argv) > 1 else "chain"
    T = Report("analyzer " + part)
    globals()["test_" + part](T, *sys.argv[2:])
    return T.end()


if __name__ == "__main__":
    sys.exit(main())
