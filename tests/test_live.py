#!/usr/bin/env python3
"""Live Loops: test_live.py sound (the round of a cell: length, beats, seam, pitch, volume), engine (what is heard, sample by sample: start, change, stop,
scenes, cycle, a moved playhead, pause, tempo), grid (cells in the project, undo, saving, what becomes a cell),
making (REAPER's window while the sound of a long loop is made), moves and tempo (more of the engine), times (bars, cycles, time signatures), taken (cells that go away), window (the panel with the mouse).

The tracks are recorded while the project plays. Cells in which every sample says where it comes from (lab/live_loops.py) show which one is heard and at which place."""

from common import *
from rendering import TIME_SELECTION, Sound, render
import array, math, os, struct, time
import live_loops as LL
import test_loops
from test_loops import acid, clicks, library, put, wav

SCRIPTS = ROOT + "/scripts/"
RATE = LL.RATE
BAR = LL.BAR
BEAT = BAR // 4
EFFECT = "Effects/ReaPertino/" + LL.EFFECT


def live_lab(offset=0, block=512, **ini):
    r = lab(
        offset,
        sws=True,
        ini={
            "linux_audio_bsize": block,
            "linux_audio_srate": RATE,
            "linux_audio_bufs": 2,
            "undomaxmem": 100,
            "stopprojlen": 0,
            **ini,
        },
    )
    r.put(EFFECT, ROOT + "/effects/" + LL.EFFECT)
    return r


def round_of(path):
    """a sound that was made for the effect: left, right"""
    with open(path, "rb") as f:
        data = f.read()
    values = array.array("f")
    values.frombytes(data[44:])
    assert struct.unpack("<HHI", data[20:28]) == (3, 2, RATE), data[:44]
    return values[0::2], values[1::2]


def onsets(v, share=0.12, apart=0.2):
    """samples where a click begins"""
    top = max(map(abs, v))
    found, last = [], -RATE
    for i, x in enumerate(v):
        if abs(x) > share * top:
            if i - last > apart * RATE:
                found.append(i)
            last = i
    return found


# ---------------- The sound of a cell ----------------


def test_sound(T):
    C = T.check
    r = live_lab()
    d = r.dir + "/sounds/"
    put(d + "clicks.wav", wav(clicks(8, 110, tail=0.3)))
    put(
        d + "tone.wav",
        wav(
            array.array(
                "h",
                [int(12000 * math.sin(2 * math.pi * 220 * i / 44100)) for i in range(4 * 44100)],
            )
        ),
    )
    put(d + 'with a, "name".wav'.replace('"', "'"), wav(clicks(4, 120)))
    with r:
        r.close_about()
        L = lambda c: r.lua("local r=reaper " + c)
        L(
            f'r.InsertTrackAtIndex(0,true) S=dofile("{SCRIPTS}reapertino_live_sound.lua") r.Undo_OnStateChange("before") CHANGES=r.GetProjectStateChangeCount(0)'
        )

        def make(
            name,
            tempo,
            beats,
            length=0.0,
            start=0.0,
            sound=99.0,
            speed=1.0,
            semitones=0.0,
            gain=1.0,
        ):
            path = L(
                f'local p,why=S.make({{path="{d}{name}",start={start},sound={sound},length={length},speed={speed},beats={beats},semitones={semitones},gain={gain}}},{tempo},{RATE}) return p or "!"..why'
            )
            return round_of(path) if path[0] != "!" else path

        for tempo in (110, 132, 87.3, 61.7, 200):
            left, right = make("clicks.wav", tempo, 8, 8 * 60 / 110)
            long = 8 * 60 / tempo * RATE
            # stretching puts the next round's first click a few samples before the end of this one
            off = [(x - i * long / 8) / RATE * 1000 for i, x in enumerate(onsets(left[:-48]))]
            C(
                f"at {tempo}: a round is as long as its beats, {len(left)} samples",
                0 <= len(left) - long < 1,
                (len(left), long),
            )
            C(
                f"at {tempo}: a click on each beat, at most {max(map(abs, off)):.2f} ms beside it",
                len(off) == 8 and max(map(abs, off)) < 0.5,
                off,
            )
        left, _ = make("tone.wav", 133, 8, 4.0)
        loud = [max(map(abs, left[i : i + 240])) for i in range(0, len(left) - 240, 240)]
        C(
            "a stretched tone is as loud at the ends of its round as in the middle",
            min(loud) > 0.9 * max(loud),
            (min(loud), max(loud)),
        )
        largest = max(abs(a - b) for a, b in zip(left, left[1:]))
        C(
            "... and its end meets its beginning",
            abs(left[-1] - left[0]) < 1.6 * largest,
            (left[-1], left[0], largest),
        )
        at_150, _ = make("tone.wav", 150, 8, 4.0)
        peaks = [max(map(abs, at_150[i : i + 240])) for i in range(0, len(at_150) - 240, 240)]
        C(
            "... at 150 as well, where what follows the round used to be another sound",
            min(peaks) > 0.9 * max(peaks),
            (min(peaks), max(peaks)),
        )
        left, _ = make("tone.wav", 120, 8, 4.0, semitones=12)
        turns = sum(a < 0 <= b for a, b in zip(left, left[1:]))
        C("an octave higher", abs(turns / 4 - 440) < 3, turns / 4)
        quiet, _ = make("tone.wav", 120, 8, 4.0, gain=0.5)
        C("half as loud", abs(max(map(abs, quiet)) / max(loud) - 0.5) < 0.01, max(map(abs, quiet)))
        left, _ = make("tone.wav", 120, 8, sound=1.0)
        C(
            "a short sound: silence for the rest of the round",
            len(left) == 4 * RATE
            and max(map(abs, left[RATE:])) == 0
            and max(map(abs, left[RATE - 960 : RATE - 200])) > 0.3,
        )
        left, _ = make("clicks.wav", 120, 4, 4 * 60 / 110, start=2 * 60 / 110)
        C("a part of the file", len(onsets(left)) == 4 and onsets(left)[0] < 30, onsets(left))
        C(
            "a file with odd signs in its name",
            len(onsets(make("with a, 'name'.wav", 120, 4, 2.0)[0])) == 4,
        )
        why = make("gone.wav", 120, 4)
        C("a file that is gone: a word", why == "!This file is gone: gone.wav", why)
        why = make("tone.wav", 40, 128, 4.0)
        C("too long: a word", why == "!This loop is too long for a cell.", why)
        state = L(
            'return r.CountMediaItems(0).." "..tostring(r.Undo_CanUndo2(0)).." "..r.CountTracks(0)'
        )
        C("nothing is left in the project, and nothing to undo", state == "0 before 1", state)
        folder = r.dir + "/Data/ReaPertino/live"
        C("the files lie in one folder", len(os.listdir(folder)) > 5, os.listdir(folder))
        L("S.clean()")
        C("... which is emptied", not os.listdir(folder), os.listdir(folder))


# ---------------- What is heard ----------------


class Stage:
    """a project with tracks for cells and a recorder for each. Cells: number -> file that says in each sample where it comes from"""

    def __init__(s, r, tracks=2, tempo=120):
        s.r, s.tracks = r, tracks
        r.close_about()
        s.L = lambda c, t=30: r.lua("local r=reaper " + c, timeout=t)
        for cell in range(1, 8):
            bars = 2 if cell > 5 else 1
            put(r.dir + f"/cells/{cell}.wav", LL.cell_file(cell, bars * BAR))
        s.L(f"""r.GetSetProjectInfo_String(0,"RECORD_PATH","{r.dir}/recorded",true) r.SetCurrentBPM(0,{tempo},false) E=dofile("{SCRIPTS}reapertino_live_engine.lua")
          local function run() E.step() r.defer(run) end run()
          TRACK,RECORDER={{}},{{}} for i=1,{tracks} do r.InsertTrackAtIndex(i-1,false) TRACK[i]=r.GetTrack(0,i-1) r.SetMediaTrackInfo_Value(TRACK[i],"B_MAINSEND",0) end
          for i=1,{tracks} do local n=r.CountTracks(0) r.InsertTrackAtIndex(n,false) local t=r.GetTrack(0,n) RECORDER[i]=t r.CreateTrackSend(TRACK[i],t) r.SetMediaTrackInfo_Value(t,"I_RECMODE",1) r.SetMediaTrackInfo_Value(t,"I_RECMON",0) r.SetMediaTrackInfo_Value(t,"I_RECARM",1) end
          PUT=function(track,scene,cell,bars,semis) E.grid.set(TRACK[track],scene,{{name="cell "..cell,path="{r.dir}/cells/"..cell..".wav",start=0,sound=(bars or 1)*2,length=0,speed=1,beats=(bars or 1)*4,semitones=0,gain=1}}) end""")  # fmt: skip

    def record(s, at=0.0):
        s.L(f"for i=r.CountMediaItems(0)-1,0,-1 do local it=r.GetMediaItem(0,i) if r.GetMediaTrackInfo_Value(r.GetMediaItemTrack(it),'I_RECARM')==1 then r.DeleteTrackMediaItem(r.GetMediaItemTrack(it),it) end end r.SetEditCurPos({at},false,false) r.Main_OnCommand(1013,0)")  # fmt: skip

    def wait_until(s, time_, timeout=30):
        # in the first moments REAPER tells the place of another clock
        time.sleep(0.25)
        return wait(lambda: float(s.L("return r.GetPlayPosition()")) >= time_, timeout, 0.02)

    def states(s, track=1):
        return s.L(
            f'local o={{}} for k=1,8 do o[k]=E.cell_state(TRACK[{track}],k) or "-" end return table.concat(o," ")'
        ).split()

    def stop(s):
        s.L("r.Main_OnCommand(40667,0)")
        wait(lambda: s.L("return r.GetPlayState()") == "0")
        time.sleep(0.4)
        out = []
        for i in range(1, s.tracks + 1):
            q = s.L(f'local it=r.GetTrackMediaItem(RECORDER[{i}],0) return it and r.GetMediaItemInfo_Value(it,"D_POSITION").."|"..r.GetMediaSourceFileName(r.GetMediaItemTake_Source(r.GetActiveTake(it))) or ""')  # fmt: skip
            at, path = q.split("|")
            left, right = LL.recorded(path)
            out.append(Heard(left, right, round(float(at) * RATE)))
        fault = s.L("local p=E.problem E.problem=nil return tostring(p)")
        s.problem = fault
        return out


class Heard:
    def __init__(s, left, right, first):
        s.left, s.right, s.first = left, right, first

    def stretches(s):
        """[(first sample in the project, cell, place in its file, samples)]: where the samples follow each other. Short ones (fades) are left out"""
        unit, out = LL.RIGHT_UNIT, []
        begin = None
        for i in range(len(s.left) + 1):
            cell = LL.cell_at(s.left, i) if i < len(s.left) else None
            place = (s.right[i] + unit // 2) // unit - 1 if i < len(s.left) else None
            follows = begin and cell == begin[1] and (cell == 0 or place == before + 1)
            if not follows:
                if begin and i - begin[0] > 20:
                    out.append((begin[0] + s.first, begin[1], begin[2], i - begin[0]))
                begin = (i, cell, place) if cell is not None else None
            before = place
        return out

    def rounds(s):
        """the same, but rounds of a cell that follow each other without a gap count as one: [(sample, cell, place, samples)]"""
        out = []
        for at, cell, place, count in s.stretches():
            if out and cell and out[-1][1] == cell and place == 0 and out[-1][0] + out[-1][3] == at:
                out[-1] = (*out[-1][:3], out[-1][3] + count)
            else:
                out.append((at, cell, place, count))
        return out


def test_engine(T):
    C = T.check
    for block in (512, 64, 2048):
        r = live_lab(block=block)
        with r:
            s = Stage(r)
            L = s.L
            L("PUT(1,1,1) PUT(1,2,2) PUT(1,3,6,2) PUT(2,1,3) PUT(2,2,4)")
            s.record()
            s.wait_until(0.5)
            L("E.click(TRACK[1],1)")
            C(f"{block}: waits first", s.states()[0] == "waiting", s.states())
            s.wait_until(2.4)
            C("... then plays", s.states()[0] == "playing", s.states())
            s.wait_until(4.5)
            L("E.start_scene(2)")
            C(
                "the old one still plays, the new one waits",
                s.states()[:2] == ["stopping", "waiting"],
                s.states(),
            )
            s.wait_until(8.5)
            L("E.click(TRACK[1],2)")
            C("a click on the playing one: it stops", s.states()[1] == "stopping", s.states())
            s.wait_until(10.6)
            C("... and is silent", s.states() == ["-"] * 8, s.states())
            L("E.start(TRACK[1],3)")
            s.wait_until(17.0)
            one, two = s.stop()
            C(
                f"block {block}: each cell on its bar and to the sample",
                [(a, c, p) for a, c, p, n in one.rounds() if c]
                == [(BAR, 1, 0), (3 * BAR, 2, 0), (6 * BAR, 6, 0)],
                one.rounds(),
            )
            want = [2 * BAR, 2 * BAR]
            got = [n for a, c, p, n in one.rounds() if c][:2]
            C(
                "... and up to the next one, but for 3 ms",
                all(0 <= w - g <= 150 for w, g in zip(want, got)),
                got,
            )
            C(
                "the scene is one: the other track begins with it",
                [(a, c, p) for a, c, p, n in two.rounds() if c] == [(3 * BAR, 4, 0)],
                two.rounds(),
            )
            C("nothing went wrong", s.problem == "nil", s.problem)
            if block != 512:
                continue

            # from a standstill
            L(
                "for i=1,2 do r.SetMediaTrackInfo_Value(RECORDER[i],'I_RECARM',1) end r.SetEditCurPos(4,false,false) E.start_scene(1)"
            )
            T.until(
                "a click while REAPER stands still: it plays",
                lambda: L("return r.GetPlayState()&1") == "1",
                timeout=8,
            )
            T.until("... with the cell", lambda: s.states()[0] == "playing", s.states)
            L("r.OnStopButton()")
            T.until(
                "Stop: nothing plays and nothing waits", lambda: s.states() == ["-"] * 8, s.states
            )

            # taking back
            s.record()
            s.wait_until(0.4)
            L("E.click(TRACK[1],1)")
            time.sleep(0.4)
            L("E.click(TRACK[1],1)")
            C("a second click: it does not wait any more", s.states() == ["-"] * 8, s.states())
            s.wait_until(2.3)
            L("E.click(TRACK[1],1)")
            s.wait_until(4.3)
            L("E.click(TRACK[1],1)")
            time.sleep(0.3)
            L("E.click(TRACK[1],1)")
            C("a stop is taken back as well", s.states()[0] == "playing", s.states())
            s.wait_until(8.3)
            L("E.stop_all()")
            s.wait_until(10.4)
            one, two = s.stop()
            C(
                "it goes on without a seam and ends on the bar",
                [(a, c, p) for a, c, p, n in one.rounds() if c] == [(2 * BAR, 1, 0)]
                and 0 <= 3 * BAR - one.rounds()[-2][3] <= 150,
                one.rounds(),
            )

            # the regions of the track
            L(f"""local it=r.AddMediaItemToTrack(TRACK[1]) local tk=r.AddTakeToMediaItem(it) r.SetMediaItemTake_Source(tk,r.PCM_Source_CreateFromFile("{r.dir}/cells/5.wav"))
              for k,v in pairs{{B_LOOPSRC=1,D_LENGTH=60,D_FADEINLEN=0,D_FADEOUTLEN=0,D_FADEINLEN_AUTO=-1,D_FADEOUTLEN_AUTO=-1}} do r.SetMediaItemInfo_Value(it,k,v) end ITEM=it r.UpdateArrange()""")  # fmt: skip
            s.record()
            s.wait_until(0.4)
            L("E.click(TRACK[1],1)")
            s.wait_until(4.4)
            L("E.click(TRACK[1],1)")
            s.wait_until(7.0)
            one, two = s.stop()
            q = [(a, c, p) for a, c, p, n in one.rounds()]
            C(
                "the regions of the track are silent while a cell plays, and go on after it",
                q == [(0, 5, 0), (BAR, 1, 0), (3 * BAR, 5, 0)],
                one.rounds(),
            )
            L("r.DeleteTrackMediaItem(TRACK[1],ITEM)")
        T.check("no script failed", not [x for x in [r.dir] if os.path.exists(x + "/faults.txt")])


def beats_of(heard, bpm=120):
    """[(beat where it begins, cell, beat of the cell, beats long)] of what was heard, for a project at this tempo"""
    one = RATE * 60 / bpm
    return [
        (round(a / one, 3), c, round(p * bpm / 120 / one / (bpm / 120), 3), round(n / one, 2))
        for a, c, p, n in heard.rounds()
        if c
    ]


def test_moves(T):
    """cycle, a moved playhead, a pause, other quantizing, a script that stands still"""
    C = T.check
    r = live_lab()
    with r:
        s = Stage(r)
        L = s.L
        L("PUT(1,1,1) PUT(1,2,6,2) PUT(2,1,3) PUT(2,2,7,2)")
        cycle = lambda a, b, on=1: L(
            f"r.GetSet_LoopTimeRange2(0,true,true,{a},{b},false) if r.GetToggleCommandState(1068)~={on} then r.Main_OnCommand(1068,0) end"
        )
        # Not by recording: with the cycle on REAPER makes takes. The effect says itself where it is
        where = lambda i=1: tuple(
            map(
                float,
                L(
                    f"local o=E.progress(TRACK[{i}]) return (o or -1)..' '..r.GetPlayPosition()"
                ).split(),
            )
        )

        def in_step(what, beats, track=1):
            """the cell is where the bars of the project are"""
            bad = []
            for _ in range(12):
                p, t = where(track)
                if (
                    p < 0
                    or abs(
                        (p * beats - t * 2 + beats / 2) % 1 - 0.5
                        if beats < 4
                        else ((p * beats - t * 2) + 2) % 4 - 2
                    )
                    > 0.02
                ):
                    bad.append((p, t))
                time.sleep(0.11)
            C(what, not bad, bad)

        # a cycle of one bar and a cell of two: it goes on over the end, and is heard as a whole
        cycle(2, 4)
        L("r.SetEditCurPos(2,false,false) E.start(TRACK[1],2)")
        wait(lambda: s.states()[1] == "playing", 8)
        in_step("a cycle of one bar, a cell of two: in step", 8)
        seen = set()
        for _ in range(60):
            seen.add(int(where()[0] * 8))
            time.sleep(0.09)
        C("... and all eight beats are heard", seen >= set(range(8)), seen)
        L("E.start(TRACK[2],1)")
        T.until(
            "a cell that waits for the end of the cycle begins",
            lambda: s.states(2)[0] == "playing",
            lambda: s.states(2),
            6,
        )
        in_step("... in step", 4, 2)
        L("E.quantize='4 Bars' E.start(TRACK[2],2)")
        T.until(
            "the next four bars are never reached: it begins with the cycle",
            lambda: s.states(2)[1] == "playing",
            lambda: s.states(2),
            6,
        )
        L("E.quantize='1 Bar' r.OnStopButton()")
        cycle(0, 0, 0)

        # the seam of the cycle, to the sample: through a file that records behind the last effect
        s.record()
        s.wait_until(0.3)
        L("E.start(TRACK[1],1) E.start(TRACK[2],2)")
        s.wait_until(4.7)
        L("r.SetEditCurPos(20.5,true,true)")
        s.wait_until(22.5)
        in_step("the playhead was moved: in step", 4)
        in_step("... the long one as well", 8, 2)
        L("r.SetEditCurPos(1.25,true,true)")
        time.sleep(1)
        in_step("moved back, in front of its first round", 4)
        L("r.Main_OnCommand(40667,0)")
        wait(lambda: L("return r.GetPlayState()") == "0")

        # waiting while the playhead moves
        L("r.SetEditCurPos(20,false,false) r.OnPlayButton()")
        wait(lambda: 20 < where()[1] < 30)
        L("E.quantize='4 Bars' E.start(TRACK[1],1)")
        wait(lambda: L("return tostring(#E.waiting_groups())") == "0", 4)
        L("r.SetEditCurPos(3,true,true)")
        T.until(
            "moved back while it waits: it begins at the next line",
            lambda: s.states()[0] == "playing",
            s.states,
            9,
        )
        C("... which is bar 5", 7.7 <= where()[1] < 10, where())
        L("E.quantize='1 Beat' E.click(TRACK[1],1)")
        time.sleep(0.9)
        C("quantized to beats: gone within one", s.states()[0] == "-", s.states())

        # a pause
        L("E.quantize='1 Bar' E.start(TRACK[1],1)")
        wait(lambda: s.states()[0] == "playing", 5)
        L("r.OnPauseButton()")
        time.sleep(0.6)
        C("a pause: the cell stays", s.states()[0] == "playing", s.states())
        L("r.OnPauseButton()")
        time.sleep(0.4)
        in_step("... and goes on in step", 4)
        L("r.OnStopButton()")
        time.sleep(0.3)

        # a script that stands still at the change: the order is with the effect already
        s.record()
        s.wait_until(0.3)
        L("E.start(TRACK[1],1)")
        s.wait_until(2.3)
        L("E.start(TRACK[1],2)")
        time.sleep(0.5)
        L("local t=r.time_precise() while r.time_precise()<t+2.5 do end")
        s.wait_until(8.5)
        one, _ = s.stop()
        q = [(a, c, p) for a, c, p, n in one.rounds() if c]
        C(
            "the script stands still for 2.5 seconds: the change is on its bar",
            q == [(BAR, 1, 0), (2 * BAR, 6, 0)],
            one.rounds(),
        )
        C("nothing went wrong", s.problem == "nil", s.problem)

        # making a sound must not disturb what plays
        L("for i=1,4 do PUT(2,i+2,i) end")
        put(r.dir + "/long.wav", wav(clicks(32, 100)))
        s.record()
        s.wait_until(0.3)
        L("E.start(TRACK[1],2)")
        s.wait_until(2.5)
        for i in range(4):
            L(
                f'E.grid.set(TRACK[2],{i + 3},{{name="x",path="{r.dir}/long.wav",start=0,sound=19.2,length=19.2,speed=1,beats=32,semitones={i},gain=1}}) E.start(TRACK[2],{i + 3})',
                60,
            )
            time.sleep(0.8)
        s.wait_until(9)
        one, _ = s.stop()
        q = [(a, c, p) for a, c, p, n in one.rounds() if c]
        C(
            "while other sounds are made, the cell plays on without a fault",
            q == [(BAR, 6, 0)],
            one.rounds(),
        )


def test_tempo(T):
    """cells follow the tempo of the project"""
    C = T.check
    r = live_lab()
    with r:
        s = Stage(r)
        L = s.L
        put(r.dir + "/clicks.wav", wav(clicks(4, 100)))
        CELL = f'{{name="clicks",path="{r.dir}/clicks.wav",start=0,sound=2.4,length=2.4,speed=1,beats=4,semitones=0,gain=1}}'
        L(f"E.grid.set(TRACK[1],1,{CELL}) E.grid.set(TRACK[2],1,{CELL})")

        def play(bpm, bars, setup="", bar=4, middle=None):
            L(
                f"for i=r.CountTempoTimeSigMarkers(0)-1,0,-1 do r.DeleteTempoTimeSigMarker(0,i) end r.SetCurrentBPM(0,{bpm},false) {setup}"
            )
            s.record()
            s.wait_until(0.3)
            L("E.start(TRACK[1],1)")
            if middle:
                middle()
            s.wait_until(bars * bar * 60 / bpm + 0.5, 60)
            return s.stop()[0]

        for bpm in (97.3, 143.21, 60):
            h = play(bpm, 5)
            beat = 60 / bpm * RATE
            on = [x + h.first for x in onsets(h.left)]
            off = [(x - round(x / beat) * beat) / RATE * 1000 for x in on]
            C(
                f"at {bpm}: {len(on)} clicks, each on its beat, at most {max(map(abs, off)):.2f} ms beside it",
                len(on) >= 15
                and max(map(abs, off)) < 0.5
                and [round(x / beat) for x in on] == list(range(4, 4 + len(on))),
                off,
            )
        h = play(120, 6, "r.SetTempoTimeSigMarker(0,-1,0,-1,-1,120,6,8,false)", 3)
        on = [(x + h.first) / RATE * 2 for x in onsets(h.left)]
        C(
            "in 6/8 it begins with a bar",
            abs(on[0] - 3) < 0.002 and all(abs(b - round(b)) < 0.002 for b in on),
            on[:9],
        )

        # the tempo changes while it plays: soon it is on the beat again. Its middle part follows by itself
        h = play(120, 9, middle=lambda: (s.wait_until(4.2), L("r.SetCurrentBPM(0,90,false)")))
        state = L("return r.Master_GetTempo()")
        C("the tempo has changed", float(state) == 90, state)

        L("r.SetEditCurPos(0,false,false) E.start(TRACK[1],1)")
        wait(lambda: s.states()[0] == "playing", 8)
        L("r.SetCurrentBPM(0,133,false)")
        time.sleep(2)
        q = L(
            "local v=E.voice(TRACK[1]) local st=v.line.state() local so=v.sound_of[st.now] return so.tempo..' '..st.tempo..' '..E.progress(TRACK[1])..' '..r.TimeMap2_timeToQN(0,r.GetPlayPosition())"
        )
        made, heard, place, beat = map(float, q.split())
        C(
            "another tempo while it plays: made anew for it",
            made == 133 and abs(heard - 133) < 1e-6,
            q,
        )
        C("... and on in the same place", abs((place * 4 - beat + 2) % 4 - 2) < 0.03, q)
        L("r.CSurf_OnPlayRateChange(1.5)")
        time.sleep(2)
        q = L(
            "local v=E.voice(TRACK[1]) local st=v.line.state() local so=v.sound_of[st.now] return so.tempo..' '..st.tempo"
        )
        made, heard = map(float, q.split())
        C("the play rate counts too", abs(made - 199.5) < 1e-3 and abs(heard - 199.5) < 1e-3, q)
        L("r.CSurf_OnPlayRateChange(1) r.OnStopButton()")


def test_grid(T):
    """cells in the project: undo, saving, tracks, what becomes a cell"""
    C = T.check
    r = live_lab()
    d = r.dir + "/song/"
    put(d + "sounds/Beat 110bpm.wav", wav(clicks(8, 110, tail=0.3), 44100, 1, acid(8, 110)))
    put(d + "sounds/Hit.wav", wav(clicks(1, 200)))
    put(
        d + "sounds/Notes.mid",
        b"MThd\0\0\0\6\0\0\0\1\1\xe0MTrk\0\0\0\x0c\0\x90\x3c\x40\x83\x60\x80\x3c\0\0\xff\x2f\0",
    )
    with r:
        s = Stage(r, 2)
        L = s.L
        show = 'local function show(c,w) if not c then return "!"..tostring(w) end return ("%s|%s|%.4f|%.4f|%.4f|%.4f|%g|%g|%.3f"):format(c.name,c.path:match("[^/]*$"),c.start,c.sound,c.length,c.speed,c.beats,c.semitones,c.gain) end '
        F = lambda name: L(show + f'return show(E.grid.from_file("{d}sounds/{name}"))')
        q = F("Beat 110bpm.wav")
        C(
            "a loop follows the tempo, without its tail",
            q == "Beat 110bpm|Beat 110bpm.wav|0.0000|4.3636|4.3636|1.0000|8|0|1.000",
            q,
        )
        q = F("Hit.wav")
        C(
            "a one-shot: one bar, at its own speed",
            q == "Hit|Hit.wav|0.0000|0.3000|0.0000|1.0000|4|0|1.000",
            q,
        )
        q = F("Notes.mid")
        C("MIDI: a word", q == "!This is a MIDI loop. Cells play audio.", q)
        q = F("nothing.wav")
        C("no file: a word", q == "!This is no sound file: nothing.wav", q)

        put_region = lambda more="": L(
            f"""local it=r.AddMediaItemToTrack(TRACK[1]) local tk=r.AddTakeToMediaItem(it) r.SetMediaItemTake_Source(tk,r.PCM_Source_CreateFromFile("{d}sounds/Beat 110bpm.wav")) r.GetSetMediaItemTakeInfo_String(tk,"P_NAME","Region.wav",true)
              local I,K=function(k,v) r.SetMediaItemInfo_Value(it,k,v) end,function(k,v) r.SetMediaItemTakeInfo_Value(tk,k,v) end I("B_LOOPSRC",0) I("D_POSITION",2) I("D_LENGTH",2) {more} ITEM=it"""
        )
        R = lambda more="": (
            put_region(more),
            L(
                show
                + "local a=show(E.grid.from_region(ITEM)) r.DeleteTrackMediaItem(TRACK[1],ITEM) return a"
            ),
        )[1]
        q = R('K("D_STARTOFFS",.5) K("D_PLAYRATE",1.2) K("D_PITCH",3) I("D_VOL",.5)')
        C(
            "a region: its part of the file, speed, pitch and volume",
            q == "Region|Beat 110bpm.wav|0.5000|2.4000|2.4000|1.0000|4|3|0.500",
            q,
        )
        q = R('I("D_LENGTH",1.7)')
        C(
            "3.4 beats: a round of four, the rest is silent",
            q == "Region|Beat 110bpm.wav|0.0000|1.7000|2.0000|1.0000|4|0|1.000",
            q,
        )
        q = R('I("D_LENGTH",20) I("B_LOOPSRC",1) K("D_PLAYRATE",2)')
        C(
            "a region that repeats its file: one round of it",
            q.startswith("Region|Beat 110bpm.wav|0.0000|4.6636|"),
            q,
        )
        middle = "!This region begins in the middle of its loop. Bounce it in place first."
        for what, more in (
            ("the second half of a repeated region, cut", 'I("D_LENGTH",4) K("D_STARTOFFS",2.5)'),
            ("... with several rounds", 'I("D_LENGTH",20) K("D_STARTOFFS",2.5)'),
        ):
            q = R('I("B_LOOPSRC",1) ' + more)
            C(what + ": a word, else a part would be silent or late", q == middle, q)
        section = """r.UpdateItemInProject(it) local _,c=r.GetItemStateChunk(it,"",false) local a,b=c:find("<SOURCE .-\\n>")
          r.SetItemStateChunk(it,c:sub(1,a-1).."<SOURCE SECTION\\nLENGTH 1.5\\nMODE 0\\nSTARTPOS 1\\nOVERLAP 0\\n"..c:sub(a,b).."\\n>"..c:sub(b+1),false)"""
        q = R('I("D_LENGTH",9) I("B_LOOPSRC",1) ' + section)
        C(
            "a region that repeats a part of its file: one round of this part",
            q.startswith("Region|Beat 110bpm.wav|1.0000|1.5000|"),
            q,
        )
        for what, more in (
            ("Flex Time", "r.SetTakeStretchMarker(tk,-1,.5)"),
            ("a plug-in", 'r.TakeFX_AddByName(tk,"ReaEQ",-1)'),
            ("a pan of its own", 'K("D_PAN",-.5)'),
        ):
            q = R(more)
            C(
                f"{what}: a word",
                q
                == "!This region has Flex, plug-ins, envelopes, a pan or is reversed. Bounce it in place first.",
                q,
            )

        # the text in the project
        L(
            f'r.Undo_BeginBlock() local c=E.grid.from_file("{d}sounds/Beat 110bpm.wav") c.name="A \'b\' %41 \\"c\\"" E.put(TRACK[1],3,c) r.Undo_EndBlock("ReaPertino: Add cell",-1)'
        )
        name = lambda: L(
            'local c=E.grid.cells(TRACK[1])[3] return c and c.name.."|"..c.path or "-"'
        )
        want = "A 'b' %41 \"c\"|" + d + "sounds/Beat 110bpm.wav"
        C("a cell with odd signs in its name", name() == want, name())
        L("r.Undo_DoUndo2(0)")
        C("Undo takes it away", name() == "-", name())
        L("r.Undo_DoRedo2(0)")
        C("Redo brings it back", name() == want, name())
        L(
            f'r.Main_SaveProjectEx(0,"{d}song.rpp",0) r.Main_openProject("noprompt:{d}song.rpp") TRACK[1]=r.GetTrack(0,0) TRACK[2]=r.GetTrack(0,1)',
            60,
        )
        C("saved and opened: it is there", name() == want, name())
        text = open(d + "song.rpp").read()
        C("... in a line of the track", "reapertino_live" in text)
        L(
            "local c=E.grid.cells(TRACK[1])[3] E.grid.set(TRACK[1],4,c) r.Main_SaveProjectEx(0,'%ssong.rpp',0)"
            % d
        )
        os.rename(d, r.dir + "/moved")
        L(
            f'r.Main_openProject("noprompt:{r.dir}/moved/song.rpp") TRACK[1]=r.GetTrack(0,0) TRACK[2]=r.GetTrack(0,1)',
            60,
        )
        q = L("local c=E.grid.cells(TRACK[1])[4] return c.path")
        C(
            "the project was moved with its sounds: the cell finds its file",
            q == r.dir + "/moved/sounds/Beat 110bpm.wav",
            q,
        )

        # playing changes nothing that can be undone
        L(
            "r.Undo_BeginBlock() r.SetMediaTrackInfo_Value(TRACK[1],'D_VOL',.9) r.Undo_EndBlock('mark',-1) r.SetEditCurPos(0,false,false) E.start(TRACK[1],4)"
        )
        T.until("it plays", lambda: s.states()[3] == "playing", s.states, 9)
        q = L("return tostring(r.Undo_CanUndo2(0))")
        C("playing is no undo step", q == "mark", q)
        q = L("return r.TrackFX_GetCount(TRACK[1])..' '..E.link.find(TRACK[1])")
        C("the effect stands on the track, once", q == "1 0", q)
        L(
            "r.Undo_BeginBlock() r.SetMediaTrackInfo_Value(TRACK[1],'D_VOL',.5) r.Undo_EndBlock('volume',-1)"
        )
        time.sleep(0.2)
        L("r.Undo_DoUndo2(0)")
        time.sleep(0.3)
        C(
            "Undo of something else on the track: the cell plays on",
            L("return r.GetMediaTrackInfo_Value(TRACK[1],'D_VOL')") == "0.9"
            and s.states()[3] == "playing",
            s.states(),
        )
        L("r.Main_OnCommand(40297,0) r.SetTrackSelected(TRACK[1],true) r.Main_OnCommand(40062,0)")
        time.sleep(0.3)
        L("COPY=r.GetTrack(0,1) E.start(COPY,3)")
        T.until(
            "a copy of the track plays its own cell",
            lambda: (
                L("return tostring(E.cell_state(COPY,3))..tostring(E.cell_state(TRACK[1],4))")
                == "playingplaying"
            ),
            lambda: s.states(),
            9,
        )
        L("r.TrackFX_Delete(COPY,0)")
        time.sleep(0.4)
        C(
            "its effect is taken away: it does not play",
            L("return tostring(E.cell_state(COPY,3))") == "nil",
        )
        L("E.start(COPY,3)")
        T.until(
            "a click brings it back",
            lambda: L("return tostring(E.cell_state(COPY,3))") == "playing",
            timeout=9,
        )
        L("r.DeleteTrack(COPY)")
        time.sleep(0.3)
        C("a deleted track does no harm", s.states()[3] == "playing", s.states())
        L("r.Undo_BeginBlock() E.put(TRACK[1],4,nil) r.Undo_EndBlock('x',-1)")
        T.until(
            "a cell that is taken away stops",
            lambda: L("local v=E.voice(TRACK[1]) return tostring(v.line.state().now)") == "0.0",
            timeout=6,
        )
        L("r.TrackFX_AddByName(TRACK[2],'ReaSynth',false,-1)")
        q = L("return tostring(E.grid.why_not(TRACK[2]))")
        C("an instrument track: a word", q.startswith("This track has an instrument."), q)
        # another project
        L("E.start(TRACK[1],3)")
        T.until("plays again", lambda: s.states()[2] == "playing", s.states, 9)
        L("LINE=E.voice(TRACK[1]).line r.Main_OnCommand(40859,0)")
        time.sleep(0.6)
        C(
            "a new project tab: the cell stops",
            L("return tostring(LINE.state().now)") == "0.0",
            L("return tostring(LINE.state().now)"),
        )
        left = L("E.close() return r.GetResourcePath()")
        C("no script failed", not os.path.exists(r.dir + "/faults.txt"), left)


# ---------------- The window ----------------


class Window:
    """the installed panel, which also says where everything stands and what it shows"""

    def __init__(s, r):
        path = r.dir + "/" + SCR_DIR + "/reapertino_panel_live.lua"
        text = open(path).read()
        end = "  step = step,\n})"
        assert text.count(end) == 1
        tell = """  step = function() step() local l,o=panel.layout,{} for i,t in ipairs(panel.tracks) do for k=1,8 do local c=grid.cells(t)[k] o[#o+1]=(c and c.name or "").."="..(engine.cell_state(t,k) or "-") end end
          local X,Y=gfx.clienttoscreen(0,0) r.SetExtState("LiveTest","at",table.concat({X,Y,l.head,l.cell,l.top,l.row,l.bottom,l.foot,ui.w,ui.h},"|"),false) r.SetExtState("LiveTest","cells",table.concat(o,"|"),false) r.SetExtState("LiveTest","said",ui.said() and "yes" or "",false)
          local go=r.GetExtState("LiveTest","do") if go~="" then r.DeleteExtState("LiveTest","do",false) assert(load(go,"do","t",setmetatable({panel=panel,engine=engine,grid=grid,ui=ui},{__index=_G})))() end end,\n})"""
        open(path, "w").write(text.replace(end, tell))
        s.r = r
        r.close_about()
        s.L = lambda c, t=30: r.lua("local r=reaper " + c, timeout=t)
        s.k = Keys(r.d, r)
        s.k.numlock()

    def command(s, name="LIVE_LOOPS"):
        s.L(f'r.Main_OnCommand(r.NamedCommandLookup("_RSREAPERTINO_{name}"),0)')

    def place(s):
        names = "x y head cell top row bottom foot w h".split()
        return dict(zip(names, map(float, s.L('return r.GetExtState("LiveTest","at")').split("|"))))

    def cell(s, row, scene):
        p = s.place()
        return p["x"] + p["head"] + (scene - 0.5) * p["cell"], p["y"] + p["top"] + (row - 0.5) * p[
            "row"
        ]

    def cells(s, row=1):
        """["name=state"] of a row"""
        return s.L('return r.GetExtState("LiveTest","cells")').split("|")[8 * (row - 1) : 8 * row]

    def do(s, code):
        """runs inside of the panel"""
        s.L(f'r.SetExtState("LiveTest","do",{lua_text(code)},false)')
        wait(lambda: s.L('return r.GetExtState("LiveTest","do")') == "", 9)

    said = property(lambda s: s.L('return r.GetExtState("LiveTest","said")') == "yes")
    undo = property(lambda s: s.L("return tostring(r.Undo_CanUndo2(0))"))


def lua_text(s):
    return "[==[" + s + "]==]"


def window_lab(variant="dark13"):
    r = installed(
        variant=variant,
        ini={
            "diskcheck": 0,
            "dockheight": 330,
            "linux_audio_bsize": 512,
            "linux_audio_srate": RATE,
            "linux_audio_bufs": 2,
            "undomaxmem": 100,
            "stopprojlen": 0,
        },
    )
    library(r.dir + "/home/Samples/Pack")
    return r


FILL = """r.Main_OnCommand(40296,0) r.Main_OnCommand(40005,0)
  for i,v in ipairs{{"Drums",0x1E9BE8},{"Bass",0xC97A2B},{"Vocals",0x9A4FD0}} do r.InsertTrackAtIndex(i-1,true) local t=r.GetTrack(0,i-1) r.GetSetMediaTrackInfo_String(t,"P_NAME",v[1],true) r.SetTrackColor(t,v[2]|0x1000000) end
  r.InsertTrackAtIndex(3,true) r.GetSetMediaTrackInfo_String(r.GetTrack(0,3),"P_NAME","Synth",true) r.TrackFX_AddByName(r.GetTrack(0,3),"ReaSynth",false,-1) r.SetCurrentBPM(0,120,false) r.SetEditCurPos(0,false,false) r.Main_OnCommand(40769,0)"""


def test_window(T):
    """the panel with the mouse"""
    C = T.check
    r = window_lab()
    pack = r.dir + "/home/Samples/Pack"
    with r:
        w = Window(r)
        L, k = w.L, w.k
        L(FILL)
        w.command()
        T.until(
            "the command opens the window",
            lambda: L('return r.GetExtState("LiveTest","at")') != "" and w.place()["w"] > 100,
            timeout=12,
        )
        T.until(
            "a row for each track",
            lambda: len(w.cells(4)) == 8 and w.cells(4) == ["=-"] * 8,
            lambda: w.cells(4),
            6,
        )
        L('r.Undo_OnStateChange("before")')

        # filling: a region, files, the Loop Browser
        L(
            f'local t=r.GetTrack(0,0) local it=r.AddMediaItemToTrack(t) local tk=r.AddTakeToMediaItem(it) r.SetMediaItemTake_Source(tk,r.PCM_Source_CreateFromFile("{pack}/Drums/Beat One.wav")) r.GetSetMediaItemTakeInfo_String(tk,"P_NAME","Beat",true) r.SetMediaItemInfo_Value(it,"D_LENGTH",4) r.SetMediaItemSelected(it,true)'
        )
        w.do("panel.commands.add_region(panel.tracks[1],1)")
        T.until("the selected region becomes a cell", lambda: w.cells()[0] == "Beat=-", w.cells, 6)
        C("... in one undo step", w.undo == "ReaPertino: Add cell Beat", w.undo)
        L("r.Undo_DoUndo2(0)")
        T.until("... which Undo takes back", lambda: w.cells()[0] == "=-", w.cells)
        C("... with the effect", L("return r.TrackFX_GetCount(r.GetTrack(0,0))") == "0")
        L("r.Undo_DoRedo2(0)")
        w.do(
            f'panel.commands.drop_files({{"{pack}/Drums/House 124bpm.wav","{pack}/Drums/One Shots/Kick 01.wav"}},{{track=panel.tracks[1],scene=2}})'
        )
        T.until(
            "two files: two cells beside each other",
            lambda: (
                [c.split("=")[0] for c in w.cells()[:4]] == ["Beat", "House 124bpm", "Kick 01", ""]
            ),
            w.cells,
            6,
        )
        n = L("return r.CountTracks(0)")
        w.do(
            f'panel.commands.drop_files({{"{pack}/Bass/Deep Bass 90 Am.wav"}},{{track=panel.tracks[4],scene=2}})'
        )
        T.until("an instrument track: a word", lambda: w.said)
        C("... and no cell", w.cells(4) == ["=-"] * 8, w.cells(4))
        w.do("ui.say()")
        w.do(
            f'panel.commands.drop_files({{"{pack}/Bass/Deep Bass 90 Am.wav"}},{{track=panel.tracks[2],scene=1}})'
        )
        T.until(
            "the second track", lambda: w.cells(2)[0].startswith("Deep Bass"), lambda: w.cells(2), 6
        )

        # the Loop Browser, with the mouse
        w.command("LOOPS")
        time.sleep(3)
        r.shot(r.dir + "/open.png")
        p = w.place()
        k.drag(1720, test_loops.ROW(1), *w.cell(2, 2))
        T.until(
            "a loop from the Loop Browser", lambda: w.cells(2)[1] != "=-", lambda: w.cells(2), 6
        )
        C("... no region was made", L("return r.CountMediaItems(0)") == "1")
        C("... one undo step", w.undo.startswith("ReaPertino: Add cell "), w.undo)
        k.drag(1720, test_loops.ROW(1), w.cell(1, 4)[0], p["y"] + p["bottom"] - 12)
        T.until(
            "dropped below the tracks: a track of its own",
            lambda: L("return r.CountTracks(0)") == str(int(n) + 1),
            lambda: L("return r.CountTracks(0)"),
            6,
        )
        T.until("... with the cell in it", lambda: w.cells(5)[3] != "=-", lambda: w.cells(5))
        w.command("LOOPS")
        time.sleep(1.5)

        # playing
        state = lambda row, scene: w.cells(row)[scene - 1].split("=")[1]
        k.click(*w.cell(1, 1))
        T.until(
            "a click starts a cell, and the project", lambda: state(1, 1) == "playing", w.cells, 9
        )
        C("REAPER plays", L("return r.GetPlayState()") == "1")
        undo = w.undo
        p = w.place()
        scene = lambda i: (
            p["x"] + p["head"] + (i - 0.5) * p["cell"],
            p["y"] + p["h"] - p["foot"] / 2,
        )
        w.do('panel.set_quantize("2 Bars")')
        k.click(*scene(2))
        T.until(
            "a scene waits for the bar, the cell plays on",
            lambda: (state(1, 1), state(1, 2)) == ("stopping", "waiting"),
            w.cells,
            3,
        )
        r.shot(r.dir + "/waits.png")
        T.until(
            "then it plays",
            lambda: (state(1, 1), state(1, 2), state(2, 2)) == ("-", "playing", "playing"),
            lambda: (w.cells(), w.cells(2)),
            9,
        )
        r.shot(r.dir + "/plays.png")
        w.do('panel.set_quantize("1 Bar")')
        k.click(*w.cell(2, 5))
        T.until(
            "a click on an empty cell stops the track",
            lambda: state(2, 2) == "-",
            lambda: w.cells(2),
            9,
        )
        C("... only this one", state(1, 2) == "playing", w.cells())
        k.click(p["x"] + p["head"] - 18, p["y"] + p["top"] + p["row"] / 2)
        T.until("the button of the track stops it", lambda: state(1, 2) == "-", w.cells, 9)
        k.click(*scene(1))
        T.until(
            "the first scene",
            lambda: (state(1, 1), state(2, 1)) == ("playing", "playing"),
            lambda: (w.cells(), w.cells(2)),
            9,
        )
        k.click(p["x"] + p["head"] / 2, p["y"] + p["h"] - p["foot"] / 2)
        T.until(
            "Stop All",
            lambda: (state(1, 1), state(2, 1)) == ("-", "-"),
            lambda: (w.cells(), w.cells(2)),
            9,
        )
        k.click(*w.cell(1, 1))
        T.until("... and again", lambda: state(1, 1) == "playing", w.cells, 9)
        k.press("space")
        T.until(
            "Space after a click in the window stops REAPER and the cells",
            lambda: L("return r.GetPlayState()") == "0" and state(1, 1) == "-",
            w.cells,
            6,
        )
        C("playing was no undo step", w.undo == undo, (w.undo, undo))

        # moving and copying
        k.drag(*w.cell(1, 3), *w.cell(1, 6))
        T.until(
            "dragged: the cell moves",
            lambda: (w.cells()[2], w.cells()[5]) == ("=-", "Kick 01=-"),
            w.cells,
            6,
        )
        C("... one undo step", w.undo == "ReaPertino: Move cell Kick 01", w.undo)
        k.drag(*w.cell(1, 6), *w.cell(3, 6), ("alt",))
        T.until(
            "with Alt: a copy",
            lambda: (w.cells()[5], w.cells(3)[5]) == ("Kick 01=-", "Kick 01=-"),
            lambda: (w.cells(), w.cells(3)),
            6,
        )
        before = w.undo
        k.drag(*w.cell(1, 6), *w.cell(4, 6))
        T.until("onto the instrument track: a word", lambda: w.said)
        C("... and nothing changes", w.cells()[5] == "Kick 01=-" and w.undo == before, w.cells())
        w.do("panel.commands.delete(panel.tracks[3],6)")
        T.until("Delete", lambda: w.cells(3) == ["=-"] * 8, lambda: w.cells(3))
        C(
            "... the last cell takes the effect with it",
            L("return r.TrackFX_GetCount(r.GetTrack(0,2))") == "0",
        )
        k.move(*w.cell(1, 6))
        time.sleep(0.2)
        k.button(3, 1)
        k.button(3, 0)
        time.sleep(0.8)
        r.shot(r.dir + "/menu.png")
        k.press("escape", seen=False)
        time.sleep(0.5)
        w.do('panel.set_quantize("4 Bars")')
        w.command()
        T.until(
            "the command closes the window",
            lambda: L('return r.GetExtState("ReaPertinoLive","window")') == "",
            timeout=6,
        )
        time.sleep(1.2)
        w.command()
        time.sleep(1.5)
        w.do('reaper.SetExtState("LiveTest","quantize",engine.quantize,false)')
        C("Quantize Start is kept", L('return r.GetExtState("LiveTest","quantize")') == "4 Bars")
        w.do('panel.set_quantize("1 Bar")')

        # the window is closed while a cell plays: nobody would be there to stop it
        k.click(*w.cell(1, 1))
        T.until("plays", lambda: state(1, 1) == "playing", w.cells, 9)
        w.command()
        time.sleep(1.5)
        L("r.gmem_attach('reapertino_live_loops')")
        q = L(
            "local n=math.floor(r.TrackFX_GetParam(r.GetTrack(0,0),0,0)+.5) return r.gmem_read(512+n*512+18)"
        )
        C("closed while it plays: the cell stops, the regions are heard", float(q) == 0, q)
        L("r.OnStopButton()")
        C(
            "no script failed",
            not os.path.exists(r.dir + "/faults.txt")
            and not [x for x in r.windows() if "ReaScript" in x],
            r.windows(),
        )
        shots = os.environ.get("LIVE_PICTURES")
        if shots:
            for n in ("open", "waits", "plays", "menu"):
                os.replace(f"{r.dir}/{n}.png", f"{shots}/{n}.png")


def left_side(path):
    """the left samples of a file, as LL.cell_at needs them"""
    return [round(x * 2**31) for x in Sound(path).channels[0]]


def test_render(T):
    """a bounce has the arrangement in it and no cells, also when they play just then"""
    C = T.check
    r = live_lab()
    with r:
        s = Stage(r, 1)
        L = s.L
        L(f"""PUT(1,1,3) r.SetMediaTrackInfo_Value(TRACK[1],"B_MAINSEND",1) r.DeleteTrack(RECORDER[1])
          local it=r.AddMediaItemToTrack(TRACK[1]) local tk=r.AddTakeToMediaItem(it) r.SetMediaItemTake_Source(tk,r.PCM_Source_CreateFromFile("{r.dir}/cells/7.wav")) r.SetMediaItemInfo_Value(it,"D_LENGTH",8) r.SetMediaItemInfo_Value(it,"D_FADEINLEN",0) r.SetMediaItemInfo_Value(it,"D_FADEOUTLEN",0)""")

        def rendered(span=(0, 8)):
            return render(r, span, RATE, form="wav32").data

        still = rendered()
        C(
            "the arrangement alone is heard in the file",
            len(still) > 8 * RATE and len(set(still[:60000])) > 50,
            len(still),
        )
        L("r.SetEditCurPos(0,false,false) E.start(TRACK[1],1)")
        T.until("a cell plays", lambda: s.states()[0] == "playing", s.states, 9)
        during = rendered()
        C(
            "rendered while a cell plays: the same file, to the byte",
            during == still,
            (
                len(during),
                len(still),
                next((i for i, (a, b) in enumerate(zip(during, still)) if a != b), None),
            ),
        )
        C("... the cell has stopped", s.states()[0] == "-", s.states())
        # one more waits, and another place where the bounce begins
        play = "r.SetEditCurPos(0,false,false) E.start(TRACK[1],1)"
        L("r.OnStopButton() PUT(1,2,4) " + play)
        T.until("it can play again", lambda: s.states()[0] == "playing", s.states, 9)
        L("E.quantize='4 Bars' E.start(TRACK[1],2)")
        time.sleep(0.4)
        C("the next one waits", s.states()[1] == "waiting", s.states())
        C("rendered now: the same file", rendered() == still)
        L("r.OnStopButton() E.quantize='1 Bar' " + play)
        T.until("it plays", lambda: s.states()[0] == "playing", s.states, 9)
        L("r.OnPauseButton()")
        time.sleep(0.5)
        C("rendered in a pause: the same file", rendered() == still)
        L("r.OnStopButton() r.GetSet_LoopTimeRange2(0,true,false,2,6,false) " + play)
        T.until("it plays", lambda: s.states()[0] == "playing", s.states, 9)
        time.sleep(0.3)
        got = rendered(TIME_SELECTION)
        C(
            "a part of the project, from bar 2",
            len(got) == 4 * RATE * (len(still) // (8 * RATE))
            and got == still[len(still) // 4 : len(still) * 3 // 4],
            len(got),
        )
        # moved to the beginning by the user: the cell is there again after a moment
        L("r.OnStopButton() " + play)
        T.until("it plays", lambda: s.states()[0] == "playing", s.states, 9)
        L("r.SetEditCurPos(0,true,true)")
        time.sleep(0.6)
        C(
            "the playhead goes to the beginning: the cell plays on",
            s.states()[0] == "playing"
            and float(L("return tostring(r.Track_GetPeakInfo(TRACK[1],0))")) > 0,
            s.states(),
        )
        # REAPER's own commands that write the sound of a track into a file. The bounce is set to another place
        part = 'r.GetSetProjectInfo(0,"RENDER_BOUNDSFLAG",2,true) r.GetSet_LoopTimeRange2(0,true,false,5,6,false) '
        os.makedirs(r.dir + "/recorded", exist_ok=True)
        for what, action, first in (
            ("Apply track FX to items", 40209, 1),
            ("Freeze", 41223, 0),
            ("Render tracks to stereo stem tracks", 40788, 0),
        ):
            L(f"""r.OnStopButton() {part} while r.CountTracks(0)>1 do r.DeleteTrack(r.GetTrack(0,0)) end
              local it=r.GetTrackMediaItem(TRACK[1],0) r.SetMediaItemInfo_Value(it,"D_POSITION",{first}) r.SetMediaItemInfo_Value(it,"D_LENGTH",4)
              r.SetMediaItemSelected(it,true) r.SetOnlyTrackSelected(TRACK[1])""")  # fmt: skip
            time.sleep(0.4)
            L(play)
            T.until("it plays", lambda: s.states()[0] == "playing", s.states, 9)
            time.sleep(0.5)
            L(f"r.Main_OnCommand({action},0)", 60)
            time.sleep(0.8)
            path = L(
                "local it=r.GetTrackMediaItem(r.GetTrack(0,0),0) return r.GetMediaSourceFileName(r.GetMediaItemTake_Source(r.GetActiveTake(it)))"
            )
            left = left_side(path)
            heard = {LL.cell_at(left, i) for i in range(500, min(len(left), 4 * RATE) - 500, 500)}
            C(f"{what}, while a cell plays: the region is in the file", heard == {7}, (path, heard))
            L("r.Undo_DoUndo2(0) TRACK[1]=r.GetTrack(0,r.CountTracks(0)-1)")
        L('r.GetSetProjectInfo(0,"RENDER_BOUNDSFLAG",0,true)')
        # freezing
        L("r.OnStopButton()")
        time.sleep(0.3)
        L(
            "r.DeleteTrackMediaItem(TRACK[1],r.GetTrackMediaItem(TRACK[1],0)) r.SetMediaTrackInfo_Value(TRACK[1],'D_VOL',1) "
            + play
        )
        L(
            f"""local it=r.AddMediaItemToTrack(TRACK[1]) local tk=r.AddTakeToMediaItem(it) r.SetMediaItemTake_Source(tk,r.PCM_Source_CreateFromFile("{r.dir}/cells/7.wav")) r.SetMediaItemInfo_Value(it,"D_LENGTH",4) r.SetMediaItemInfo_Value(it,"D_FADEINLEN",0) r.SetMediaItemInfo_Value(it,"D_FADEOUTLEN",0)"""
        )
        T.until("it plays", lambda: s.states()[0] == "playing", s.states, 9)
        L(
            "r.SetOnlyTrackSelected(TRACK[1]) E.link.without_cells(function() r.Main_OnCommand(41223,0) end)",
            60,
        )
        time.sleep(0.5)
        path = L(
            "local it=r.GetTrackMediaItem(TRACK[1],0) return r.GetMediaSourceFileName(r.GetMediaItemTake_Source(r.GetActiveTake(it)))"
        )
        left = left_side(path)
        heard = {LL.cell_at(left, i) for i in range(0, 4 * RATE, 500)}
        C("frozen while a cell plays: the regions are in the file", heard == {7}, heard)
        C(
            "... the cell has stopped, a word says why",
            s.states()[0] == "-"
            and L("return tostring(E.grid.why_not(TRACK[1]))").startswith("This track is frozen"),
            s.states(),
        )


def test_numbers(T):
    """each effect takes a number of its own, also when many of them start at the same time: two with the same one would play each other's cells"""
    r = live_lab()
    with r:
        r.close_about()
        L = lambda c: r.lua("local r=reaper " + c, timeout=60)
        L(
            'r.gmem_attach("reapertino_live_loops") for i=0,79 do r.InsertTrackAtIndex(i,false) end for i=0,79 do r.TrackFX_AddByName(r.GetTrack(0,i),"JS:ReaPertino/reapertino_live_loops.jsfx",false,-1000) end'
        )
        numbers = lambda: L(
            'local o={} for i=0,79 do o[#o+1]=("%d"):format(r.TrackFX_GetParam(r.GetTrack(0,i),0,0)) end return table.concat(o," ")'
        ).split()
        for what in ("80 new effects", "the project opened", "... and once more"):
            time.sleep(1.5)
            q = numbers()
            T.check(what + ": 80 different numbers", len(set(q)) == 80 and "0" not in q, q)
            L(
                f'r.Main_SaveProjectEx(0,"{r.dir}/many.rpp",0) r.Main_openProject("noprompt:{r.dir}/many.rpp") r.OnPlayButton()'
            )


def test_missing(T):
    """without SWS everything works, without our effect the window says so"""
    import glob

    for what in ("SWS", "the effect"):
        r = window_lab()
        gone = glob.glob(r.dir + "/UserPlugins/*sws*") if what == "SWS" else [r.dir + "/" + EFFECT]
        T.check(what + " was there", len(gone) > 0, gone)
        for path in gone:
            os.remove(path)
        with r:
            w = Window(r)
            w.L(FILL)
            w.command()
            T.until(
                f"without {what}: the window opens", lambda: w.cells() == ["=-"] * 8, timeout=12
            )
            w.do(
                f'panel.commands.drop_files({{"{r.dir}/home/Samples/Pack/Drums/Beat One.wav"}},{{track=panel.tracks[1],scene=1}})'
            )
            T.until("... a cell", lambda: w.cells()[0] == "Beat One=-", w.cells, 6)
            if what == "SWS":
                T.check(
                    "... really without it", w.L("return tostring(r.CF_CreatePreview)") == "nil"
                )
                T.check("... and no message", not w.said)
                w.k.click(*w.cell(1, 1))
                T.until(
                    "... a click starts it", lambda: w.cells()[0] == "Beat One=playing", w.cells, 9
                )
            else:
                T.check("... a message", w.said)
                w.do("ui.say()")
                w.k.click(*w.cell(1, 1))
                T.until("... and at a click too", lambda: w.said, timeout=6)
                T.check("... nothing plays", w.cells()[0] == "Beat One=-", w.cells())


def test_doubts(T):
    """what a user does without thinking about cells: a muted track, a plug-in in front, the same loop twice, another REAPER"""
    C = T.check
    r = live_lab()
    with r:
        s = Stage(r, 2)
        L = s.L
        L(
            "for i=1,2 do PUT(i,1,i) PUT(i,2,i+2) r.SetMediaTrackInfo_Value(TRACK[i],'B_MAINSEND',1) r.SetMediaTrackInfo_Value(RECORDER[i],'I_RECARM',0) end"
        )
        mute = lambda on: L(f"r.SetMediaTrackInfo_Value(TRACK[2],'B_MUTE',{on})")
        orders_wait = lambda: L("return #E.waiting_groups()") != "0"

        def loudness(track=1):
            """the highest peak of some moments: 0 without a cell, there are no regions"""
            top = 0
            for _ in range(6):
                top = max(top, float(L(f"return tostring(r.Track_GetPeakInfo(TRACK[{track}],0))")))
                time.sleep(0.05)
            return top

        def play(code, track=1, scene=1, at=0):
            L("r.OnStopButton()")
            time.sleep(0.4)
            L(f"r.SetEditCurPos({at},false,false) {code}")
            return wait(lambda: s.states(track)[scene - 1] == "playing", 12)

        # REAPER asks the effects of a muted track for nothing
        mute(1)
        C("a scene with a muted track: the others play", play("E.start_scene(1)"), s.states())
        T.until("... and wait for nothing more", lambda: not orders_wait(), timeout=4)
        C("... the muted one waits", s.states(2)[0] == "waiting", s.states(2))
        L("r.SetCurrentBPM(0,130,true)")
        T.until(
            "... the others follow the tempo",
            lambda: (
                L(
                    "local v=E.voice(TRACK[1]) return ('%g'):format(v.sound_of[v.line.state().now].tempo)"
                )
                == "130"
            ),
            timeout=8,
        )
        L("r.SetCurrentBPM(0,120,true)")
        mute(0)
        T.until("not muted any more: it plays too", lambda: s.states(2)[0] == "playing", timeout=8)
        mute(1)
        time.sleep(1)
        L("E.start_scene(2)")
        T.until("... muted, the next scene", lambda: s.states()[1] == "playing", timeout=8)
        L("E.stop_all()")
        T.until("Stop All", lambda: s.states()[1] == "-", timeout=8)
        mute(0)
        T.until("... stops the muted one too", lambda: s.states(2) == ["-"] * 8, timeout=4)
        time.sleep(2.5)
        C("... also later", s.states(2) == ["-"] * 8 and loudness(2) < 0.001, s.states(2))
        mute(1)
        time.sleep(1)
        L("E.start(TRACK[2],1)")
        time.sleep(1)
        L("E.click(TRACK[2],1)")
        mute(0)
        time.sleep(3)
        C("a click that was taken back while it was muted", s.states(2) == ["-"] * 8, s.states(2))
        play("E.start_scene(1)", 2, at=20)
        time.sleep(2)
        mute(1)
        time.sleep(1)
        L("r.SetEditCurPos(0,true,true)")
        time.sleep(0.7)
        L("E.start(TRACK[1],2)")
        T.until(
            "a muted track that played further behind: the next cell begins on the next bar",
            lambda: s.states()[1] == "playing",
            timeout=5,
        )
        mute(0)

        # a plug-in is put in front of the effect that plays the cells
        play("E.start(TRACK[1],1)")
        L("r.TrackFX_AddByName(TRACK[1],'JS:utility/volume',false,-1000)")
        time.sleep(0.6)
        C("a plug-in in front: the cell is still known", s.states()[0] == "playing", s.states())
        C("... and heard", loudness() > 0.01, loudness())
        L("E.close()")
        T.until("... it ends when the panel closes", lambda: loudness() < 0.001, loudness, 4)
        L("r.OnStopButton() r.TrackFX_Delete(TRACK[1],0)")

        # the same loop in two scenes
        L("E.grid.set(TRACK[1],5,E.grid.cells(TRACK[1])[1])")
        play("E.start(TRACK[1],5)", scene=5)
        play("E.start(TRACK[1],1)")
        L("E.start(TRACK[1],5)")
        time.sleep(0.7)
        q = s.states()
        C(
            "the same loop once more: one stops, one waits",
            (q[0], q[4]) == ("stopping", "waiting"),
            q,
        )
        L("E.take_back(TRACK[1])")
        time.sleep(0.2)
        C(
            "... taken back: the first one plays",
            (s.states()[0], s.states()[4]) == ("playing", "-"),
            s.states(),
        )
        L("E.start(TRACK[1],5)")
        T.until("... then the other one", lambda: s.states()[4] == "playing", s.states, 6)

        # another cell is put in the place of the one that plays
        play("E.start(TRACK[1],1)")
        L("PUT(1,1,5)")
        T.until(
            "another loop in the place of the one that plays: it is heard from the next bar on",
            lambda: (
                L("local v=E.voice(TRACK[1]) return v.sound_of[v.line.state().now].cell.name")
                == "cell 5"
            ),
            timeout=6,
        )
        L(
            "local c={} for k,v in pairs(E.grid.cells(TRACK[1])[1]) do c[k]=v end c.path=c.path..'x' E.grid.set(TRACK[1],1,c)"
        )
        time.sleep(1)
        L("E.problem=nil")
        time.sleep(1)
        C("... a file that is gone is named once", L("return tostring(E.problem)") == "nil")
        L("PUT(1,1,1)")

        # another REAPER with this panel empties the folder with the sounds
        L("r.OnStopButton()")
        folder = r.dir + "/Data/ReaPertino/live/"
        for name in os.listdir(folder):
            os.remove(folder + name)
        C(
            "the made sounds are gone: they are made again",
            play("E.start(TRACK[1],2)", scene=2),
            L("return tostring(E.problem)"),
        )


def test_alternatives(T):
    """a track with alternatives: a cell silences the regions of the active one, and those of the others are never heard"""
    C = T.check
    with live_lab() as r:
        s = Stage(r)
        L = s.L
        L(f"""local function region(cell) local it=r.AddMediaItemToTrack(TRACK[1]) local tk=r.AddTakeToMediaItem(it) r.SetMediaItemTake_Source(tk,r.PCM_Source_CreateFromFile("{r.dir}/cells/"..cell..".wav"))
          for k,v in pairs{{B_LOOPSRC=1,D_LENGTH=60,D_FADEINLEN=0,D_FADEOUTLEN=0,D_FADEINLEN_AUTO=-1,D_FADEOUTLEN_AUTO=-1}} do r.SetMediaItemInfo_Value(it,k,v) end return it end
          A=dofile("{SCRIPTS}reapertino_alternatives.lua") PUT(1,1,1)
          region(5) A.new(TRACK[1]) A.put_into_active(region(4)) A.new(TRACK[1]) r.UpdateArrange()""")
        lanes = "local o={} for i=0,r.CountTrackMediaItems(TRACK[1])-1 do local it=r.GetTrackMediaItem(TRACK[1],i) o[#o+1]=r.GetMediaItemInfo_Value(it,'I_FIXEDLANE')..':'..r.GetMediaItemInfo_Value(it,'C_LANEPLAYS')..':'..r.GetMediaItemInfo_Value(it,'B_MUTE') end return table.concat(o,' ')"
        # alternative: the cell number of its region
        for place, own in ((1, 5), (2, 4), (3, None)):
            L(f"A.activate(TRACK[1],{place})")
            before = L(lanes)
            s.record()
            s.wait_until(0.4)
            L("E.click(TRACK[1],1)")
            s.wait_until(4.4)
            L("E.click(TRACK[1],1)")
            s.wait_until(7.0)
            heard = [(at, cell, start) for at, cell, start, _ in s.stop()[0].rounds() if cell]
            want = [(0, own, 0), (BAR, 1, 0), (3 * BAR, own, 0)] if own else [(BAR, 1, 0)]
            C(f"alternative {place}: its region, the cell, its region", heard == want, heard)
            C("... the lanes are as before", L(lanes) == before, (before, L(lanes)))


def test_gone(T):
    """tracks that go away while the panel is open, also the one of a cell that is being dragged"""
    r = window_lab()
    with r:
        w = Window(r)
        w.L(FILL)
        w.command()
        T.until("the panel shows the four tracks", lambda: len(w.cells(4)) == 8, timeout=12)
        without_fault = lambda: not os.path.exists(r.dir + "/faults.txt")
        # at another moment between two looks of the panel each time
        for i in range(25):
            w.L("r.DeleteTrack(r.GetTrack(0,3)) r.InsertTrackAtIndex(3,true)")
            time.sleep(0.05 + 0.007 * i)
        T.check("25 times a track is deleted: no fault", without_fault())
        time.sleep(0.5)
        # right after a look of the panel, so the next round comes before the next look
        w.do(
            """panel.carried={track=r.GetTrack(0,3),scene=1,cell={name="Beat",beats=4,path=""}}
          r.DeleteTrack(r.GetTrack(0,3))""".replace("r.", "reaper.")
        )
        w.do('reaper.SetExtState("LiveTest","carried_now",tostring(panel.carried),false)')
        carried = w.L('return r.GetExtState("LiveTest","carried_now")')
        T.check(
            "the track of the dragged cell is deleted: nothing is dragged",
            carried == "nil",
            carried,
        )
        w.L("r.Main_OnCommand(40859,0) r.InsertTrackAtIndex(0,true)")
        T.until("another project: its one track", lambda: w.cells(1) and not w.cells(2), timeout=6)
        w.L("r.Main_OnCommand(40860,0)")
        T.until("back again: three tracks", lambda: w.cells(3) and not w.cells(4), timeout=6)
        T.check("no fault at the end", without_fault())


class Listener(Stage):
    """a stage that hears the cells while the project plays, instead of recording them: also in a cycle"""

    def __init__(s, r, tracks=2):
        super().__init__(r, tracks)
        s.L("""for i,t in ipairs(RECORDER) do r.SetMediaTrackInfo_Value(t,"I_RECARM",0) r.SetMediaTrackInfo_Value(t,"B_MAINSEND",0)
            r.TrackFX_SetParam(t,r.TrackFX_AddByName(t,"JS:live_probe.jsfx",false,-1),0,i) end""")  # fmt: skip

    def with_probe(s, code):
        """the scripts have one shared memory at a time, and the engine needs its own again"""
        return s.L(f"""r.gmem_attach("reapertino_live_probe") local function run() {code} end local answer=run()
            r.gmem_attach("reapertino_live_loops") return answer""")  # fmt: skip

    def listen(s, code=""):
        """from now on"""
        s.with_probe("for i=1,#RECORDER do r.gmem_write(i*8192+1,r.time_precise()) end")
        time.sleep(0.2)
        s.L(code)

    def heard(s, track=1, least=20):
        """[(second, cell, place in its file in beats, samples)] of all that is longer than a fade"""
        text = s.with_probe(f"""local o,b={{}},{track}*8192 for i=0,r.gmem_read(b)-1 do local p=b+16+i*4
            o[#o+1]=("%.6f %d %d %d"):format(r.gmem_read(p),r.gmem_read(p+1),r.gmem_read(p+2),r.gmem_read(p+3)) end return table.concat(o,"|")""")  # fmt: skip
        lines = [line.split() for line in text.split("|") if line]
        return [
            (float(at), int(cell), int(place) / BEAT, int(count))
            for at, cell, place, count in lines
            if int(count) >= least
        ]

    def cells_heard(s, track=1):
        return [line for line in s.heard(track, 200) if line[1] > 0]

    def stop_playing(s):
        s.L("r.OnStopButton()")
        time.sleep(0.4)


def listening_lab(**ini):
    r = live_lab(**ini)
    r.put("Effects/live_probe.jsfx", ROOT + "/lab/live_probe.jsfx")
    return r


def test_times(T):
    """cells and the bars of the project: a cycle that is not whole bars, other time signatures, the very first sample"""
    C = T.check
    with listening_lab() as r:
        s = Listener(r, 1)
        L = s.L
        L("PUT(1,1,1) PUT(1,2,6,2)")
        near = lambda a, b: abs(a - b) < 0.001

        s.listen("r.SetEditCurPos(0,false,false) E.start(TRACK[1],1)")
        time.sleep(2.5)
        s.stop_playing()
        q = s.heard()
        C(
            "from a standstill: heard from the first sample on, a drum keeps its attack",
            q[0][:3] == (0, 1, 0) and q[0][3] > RATE,
            q[:3],
        )

        def cycle(first, last, on=1):
            L(
                f"r.GetSet_LoopTimeRange2(0,true,true,{first},{last},false) if r.GetToggleCommandState(1068)~={on} then r.Main_OnCommand(1068,0) end"
            )

        # three beats from bar 2 on: the next line of the grid is always the beginning of the cycle
        cycle(2, 3.5)
        L("r.SetEditCurPos(2,false,false) r.OnPlayButton()")
        time.sleep(0.3)
        s.listen("E.start(TRACK[1],1)")
        time.sleep(4)
        s.stop_playing()
        q = s.cells_heard()
        # the first 3 ms behind the end of the cycle are smoothed
        C(
            "a cycle of three beats: the cell begins with its first beat, each time",
            len(q) >= 2 and all(at < 2.004 and near(place, (at - 2) * 2) for at, _, place, _ in q),
            q,
        )
        # from beat 6 to 11: bar 3 begins in the middle of it
        cycle(2.5, 5)
        s.listen("r.SetEditCurPos(4.05,false,false) r.OnPlayButton()")
        time.sleep(0.15)
        L("E.start(TRACK[1],1)")
        time.sleep(4)
        s.stop_playing()
        q = s.cells_heard()
        C("a cycle around a bar line: it begins there", q and q[0][:3] == (4, 1, 0), q)
        cycle(0, 0, 0)

        # 6/8 from bar 3 on. Effects count eighths there
        L("r.SetTempoTimeSigMarker(0,-1,4,-1,-1,120,6,8,false)")
        in_step = lambda q: q and all(near(place % 1, at * 2 % 1) for at, _, place, _ in q)
        L("r.SetEditCurPos(4,false,false) r.OnPlayButton()")
        time.sleep(0.3)
        L("E.start(TRACK[1],1)")
        wait(lambda: s.states()[0] == "playing", 8)
        s.listen("r.SetEditCurPos(1,true,true)")
        time.sleep(1.5)
        q = [line for line in s.cells_heard() if line[0] < 4]
        C("from a part in 6/8 back into one in 4/4: on the beat", in_step(q), q)
        s.listen("r.SetEditCurPos(5.75,true,true)")
        time.sleep(1.5)
        q = [line for line in s.cells_heard() if line[0] > 5.7]
        C("... and forward again", in_step(q), q)
        s.stop_playing()

        # what the window shows, in a cycle over both parts
        cycle(2, 7)
        s.listen("r.SetEditCurPos(2,false,false) E.start(TRACK[1],2)")
        for where in (2.8, 5.5):
            wait(lambda: where < float(L("return r.GetPlayPosition()")) < where + 1, 12, 0.02)
            shown, now = map(
                float, L("return E.progress(TRACK[1])*8 ..' '..r.GetPlayPosition()").split()
            )
            C(
                f"the line in the cell is where it plays, at {now:.1f} s",
                abs((shown - (now - 2) * 2 + 4) % 8 - 4) < 0.05,
                (shown, now),
            )
        s.stop_playing()
        cycle(0, 0, 0)

        # the time signature of the project changes while a cell plays
        L("r.DeleteTempoTimeSigMarker(0,0) r.SetEditCurPos(0,false,false) E.start(TRACK[1],1)")
        wait(lambda: s.states()[0] == "playing", 8)
        time.sleep(1)
        s.listen("r.SetTempoTimeSigMarker(0,-1,0,-1,-1,120,6,8,false)")
        time.sleep(1.5)
        s.stop_playing()
        q = s.cells_heard()
        C("another time signature while it plays: it stays on the beat", in_step(q), q)
        problem = L("return tostring(E.problem)")
        C("nothing went wrong", problem == "nil", problem)


def test_making(T):
    """the first start of long loops at another tempo: REAPER goes on, nothing of it is in the project, in Undo or in a saved file, and the cells begin on the bar"""
    C = T.check
    BEATS = 32

    def in_work():
        return L("return tostring(E.is_making())") == "true"

    def cells_in_project():
        return L("""local n=0 for i=0,r.CountMediaItems(0)-1 do local s=r.GetMediaSourceFileName(r.GetMediaItemTake_Source(r.GetActiveTake(r.GetMediaItem(0,i))))
            if s:find("cells/",1,true) then n=n+1 end end return n""")  # fmt: skip

    def files():
        return sorted(os.listdir(r.dir + "/Data/ReaPertino/live"))

    with live_lab() as r:
        s = Stage(r)
        L = s.L
        for n in (1, 2, 3):
            put(f"{r.dir}/cells/long{n}.wav", wav(clicks(BEATS, 90 + n)))
        # the longest time between two rounds of the scripts: so long does the window stand still
        L(f"""LONG=function(track,scene,n) E.grid.set(TRACK[track],scene,{{name="long"..n,path="{r.dir}/cells/long"..n..".wav",start=0,sound=99,length={BEATS}*60/(90+n),speed=1,beats={BEATS},semitones=0,gain=1}}) end
          LAST,LONGEST,MADE=r.time_precise(),0,0 local function watch() local now=r.time_precise() LONGEST=math.max(LONGEST,now-LAST) LAST=now if E.is_making() then MADE=MADE+1 end r.defer(watch) end watch()""")  # fmt: skip

        # a scene with two of them, while the project plays and records
        L("LONG(1,1,1) LONG(2,1,2)")
        time.sleep(0.5)
        s.record()
        s.wait_until(0.3)
        L("LONGEST,MADE=0,0 E.start_scene(1)")
        T.until("a scene is being made", in_work)
        C("... no region of it lies in the project", cells_in_project() == "0", cells_in_project())
        wait(lambda: not in_work(), 20)
        longest, made = float(L("return LONGEST")), int(L("return MADE"))
        C(
            f"... in {made} rounds, REAPER stands still for {longest * 1000:.0f} ms at most",
            made > 5 and longest < 0.2,
            (longest, made),
        )
        T.until("... then both play", lambda: s.states(2)[0] == "playing", s.states, timeout=12)
        time.sleep(1.5)
        for track in s.stop():
            at = [x + track.first for x in onsets(track.left)]
            # stretched clicks are up to half a millisecond beside the beat
            beside = [((x + BEAT // 2) % BEAT - BEAT // 2) / RATE * 1000 for x in at]
            C(
                "... from a bar line on, a click on each beat",
                len(at) > 2
                and min(x % BAR for x in (at[0], BAR - at[0] % BAR)) < 0.001 * RATE
                and max(map(abs, beside)) < 1,
                (at, beside),
            )

        # a hand that works meanwhile
        for n in (1, 2):
            s.L(f'r.SetMediaTrackInfo_Value(RECORDER[{n}],"I_RECARM",0)')
        L("LONG(1,2,3) r.Undo_OnStateChange('before') E.start(TRACK[1],2)")
        T.until("the next one is being made", in_work)
        path = r.dir + "/meanwhile.rpp"
        before = L("return r.CountMediaItems(0)")
        L(f"""r.Main_SaveProjectEx(0,"{path}",0) r.Undo_BeginBlock() r.GetSetMediaTrackInfo_String(TRACK[2],"P_NAME","mine",true) r.Undo_EndBlock("mine",-1)""")  # fmt: skip
        C("... and still is when the project was saved and changed", in_work())
        with open(path) as f:
            saved = f.read()
        C(
            "saved meanwhile: nothing of it is in the file",
            "POSITION 100000" not in saved
            and not [line for line in saved.split("\n") if "FILE " in line and "long3" in line],
        )
        C("one undo step, that of the user", L("return r.Undo_CanUndo2(0)") == "mine")
        L("r.Undo_DoUndo2(0)")
        C("... Undo takes it back", L("return r.Undo_CanUndo2(0)") == "before")
        L("r.Undo_DoRedo2(0)")
        C("... Redo brings it again", L("return r.Undo_CanUndo2(0)") == "mine")
        C("the regions are the same", L("return r.CountMediaItems(0)") == before)
        T.until(
            "the cell begins all the same", lambda: s.states()[1] == "playing", s.states, timeout=12
        )
        L("r.OnStopButton()")
        time.sleep(0.5)
        C("playing made no undo step", L("return r.Undo_CanUndo2(0)") == "mine")

        # nobody wants it any more
        known = files()
        L("LONG(1,3,3) r.SetCurrentBPM(0,131,false) E.click(TRACK[1],3)")
        T.until("another tempo: it is being made", in_work)
        C("... in a file", len(files()) == len(known) + 1, files())
        L("E.click(TRACK[1],3)")
        C("a second click: it does not wait any more", s.states() == ["-"] * 8, s.states())
        T.until("... after a while nobody works on it", lambda: not in_work(), timeout=12)
        C("... and nothing is left of it", files() == known, files())
        L("E.click(TRACK[1],3)")
        T.until("once more", in_work)
        L("E.close()")
        C(
            "the window is closed: nothing is left of it",
            files() == known and not in_work(),
            files(),
        )
        L("E.click(TRACK[1],3)")
        T.until("once more", in_work)
        L("r.Main_OnCommand(40859,0)")
        T.until("another project: nothing is left of it", lambda: files() == known, files)
        L("r.Main_OnCommand(40860,0)")
        C(
            "nothing went wrong",
            L("return tostring(E.problem)") == "nil",
            L("return tostring(E.problem)"),
        )


def test_taken(T):
    """cells that are taken away, replaced, muted or cannot be played, while they wait or play"""
    C = T.check
    with listening_lab() as r:
        s = Listener(r, 2)
        L = s.L
        L("PUT(1,1,1) PUT(1,2,2) PUT(2,1,3) PUT(2,2,4)")
        play = "r.SetEditCurPos(0,false,false) r.OnPlayButton()"
        cells = lambda track=1: [cell for _, cell, _, _ in s.cells_heard(track)]

        # REAPER asks the effects of a muted track for nothing, so they do not see that the project stops
        L("r.SetEditCurPos(0,false,false) E.start_scene(1)")
        wait(lambda: s.states(2)[0] == "playing", 8)
        L("r.SetMediaTrackInfo_Value(TRACK[2],'B_MUTE',1)")
        time.sleep(1.2)
        s.stop_playing()
        C(
            "muted while it plays, then stopped: it does not play",
            s.states(2) == ["-"] * 8,
            s.states(2),
        )
        L(play)
        time.sleep(0.5)
        s.listen("r.SetMediaTrackInfo_Value(TRACK[2],'B_MUTE',0)")
        time.sleep(1.5)
        C("... and is not heard later, when the track is", cells(2) == [], s.heard(2))
        s.stop_playing()

        # taken away or replaced before it begins
        s.listen(play)
        time.sleep(0.3)
        L("E.start(TRACK[1],1)")
        time.sleep(0.4)
        C("it waits", s.states()[0] == "waiting", s.states())
        L("E.put(TRACK[1],1,nil)")
        time.sleep(2.5)
        C("a cell that is deleted while it waits is never heard", cells() == [], s.heard())
        s.stop_playing()
        L("PUT(1,1,1)")
        s.listen(play)
        time.sleep(0.3)
        L("E.start(TRACK[1],1)")
        time.sleep(0.4)
        L("PUT(1,1,5)")
        time.sleep(3)
        C("... replaced while it waits: only the new one", set(cells()) == {5}, s.heard())
        s.stop_playing()

        # the last cell of a track takes the effect with it
        L("PUT(1,1,1) E.put(TRACK[1],2,nil)")
        s.listen("r.SetEditCurPos(0,false,false) E.start(TRACK[1],1)")
        wait(lambda: s.states()[0] == "playing", 8)
        time.sleep(1)
        L("r.Undo_BeginBlock() E.put(TRACK[1],1,nil) r.Undo_EndBlock('Delete',-1)")
        time.sleep(1)
        # what follows the cell: samples of a fade, or silence at once
        lines = s.heard(least=1)
        last = max(i for i, line in enumerate(lines) if line[1] == 1)
        fade = [line for line in lines[last:] if line[1] == -2]
        C(
            "the last cell is deleted while it plays: it fades, no click",
            sum(line[3] for line in fade) >= 100,
            lines[last:][:6],
        )
        state = L("return r.TrackFX_GetCount(TRACK[1])..' '..r.Undo_CanUndo2(0)")
        C("... the effect is gone, in the same undo step", state == "0 Delete", state)
        s.stop_playing()

        # a tempo at which the sound is too long, and back
        L(
            f'E.grid.set(TRACK[1],1,{{name="long",path="{r.dir}/cells/7.wav",start=0,sound=4,length=64,speed=1,beats=128,semitones=0,gain=1}}) r.SetEditCurPos(0,false,false) E.start(TRACK[1],1)'
        )
        wait(lambda: s.states()[0] == "playing", 15)
        L("r.SetCurrentBPM(0,60,false)")
        said = lambda: L("return tostring(E.problem)")
        T.until(
            "too long at this tempo: a word",
            lambda: said() == "This loop is too long for a cell.",
            said,
            6,
        )
        L("E.problem=nil r.SetCurrentBPM(0,120,false)")
        time.sleep(1.5)
        orders = lambda: L(
            "return r.gmem_read(512+math.floor(r.TrackFX_GetParam(TRACK[1],0,0)+.5)*512)"
        )
        before = orders()
        time.sleep(1)
        C("... back again: it plays on and gets no more orders", orders() == before, orders())
        s.stop_playing()

        # nobody would play it
        L(
            "E.problem=nil PUT(1,1,1) r.SetMediaTrackInfo_Value(TRACK[1],'I_FXEN',0) E.start(TRACK[1],1)"
        )
        time.sleep(0.3)
        C(
            "the plug-ins of the track are off: a word instead of waiting for ever",
            said().startswith("The plug-ins of this track are switched off")
            and s.states() == ["-"] * 8,
            (said(), s.states()),
        )


PARTS = {
    "alternatives": test_alternatives,
    "doubts": test_doubts,
    "missing": test_missing,
    "numbers": test_numbers,
    "render": test_render,
    "sound": test_sound,
    "engine": test_engine,
    "making": test_making,
    "moves": test_moves,
    "taken": test_taken,
    "tempo": test_tempo,
    "times": test_times,
    "gone": test_gone,
    "grid": test_grid,
    "window": test_window,
}

if __name__ == "__main__":
    T = Report("live " + " ".join(sys.argv[1:]))
    PARTS[sys.argv[1]](T)
    sys.exit(T.end())
