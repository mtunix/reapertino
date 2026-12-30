#!/usr/bin/env python3
"""Live Loops: test_live.py sound (the round of a cell: length, beats, seam, pitch, volume), engine (what is heard, sample by sample: start, change, stop,
scenes, cycle, a moved playhead, pause, tempo), grid (cells in the project, undo, saving, what becomes a cell).

The tracks are recorded while the project plays. Cells in which every sample says where it comes from (lab/live_loops.py) show which one is heard and at which place."""

from common import *
import array, math, struct
import live_loops as LL
from test_loops import acid, clicks, put, samples, wav

SCRIPTS = ROOT + "/scripts/"
RATE = LL.RATE
BAR = LL.BAR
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
    put(d + "tone.wav", wav(array.array("h", [int(12000 * math.sin(2 * math.pi * 220 * i / 44100)) for i in range(4 * 44100)])))
    put(d + "with a, \"name\".wav".replace('"', "'"), wav(clicks(4, 120)))
    with r:
        r.close_about()
        L = lambda c: r.lua("local r=reaper " + c)
        L(f'r.InsertTrackAtIndex(0,true) S=dofile("{SCRIPTS}reapertino_live_sound.lua") r.Undo_OnStateChange("before") CHANGES=r.GetProjectStateChangeCount(0)')

        def make(name, tempo, beats, length=0.0, start=0.0, sound=99.0, speed=1.0, semitones=0.0, gain=1.0):
            path = L(
                f'local p,why=S.make({{path="{d}{name}",start={start},sound={sound},length={length},speed={speed},beats={beats},semitones={semitones},gain={gain}}},{tempo},{RATE}) return p or "!"..why'
            )
            return round_of(path) if path[0] != "!" else path

        for tempo in (110, 132, 87.3, 61.7, 200):
            left, right = make("clicks.wav", tempo, 8, 8 * 60 / 110)
            long = 8 * 60 / tempo * RATE
            off = [(x - i * long / 8) / RATE * 1000 for i, x in enumerate(onsets(left))]
            C(f"at {tempo}: a round is as long as its beats, {len(left)} samples", 0 <= len(left) - long < 1, (len(left), long))
            C(f"at {tempo}: a click on each beat, at most {max(map(abs, off)):.2f} ms beside it", len(off) == 8 and max(map(abs, off)) < 0.5, off)
        left, _ = make("tone.wav", 133, 8, 4.0)
        loud = [max(map(abs, left[i : i + 240])) for i in range(0, len(left) - 240, 240)]
        C("a stretched tone is as loud at the ends of its round as in the middle", min(loud) > 0.9 * max(loud), (min(loud), max(loud)))
        largest = max(abs(a - b) for a, b in zip(left, left[1:]))
        C("... and its end meets its beginning", abs(left[-1] - left[0]) < 1.6 * largest, (left[-1], left[0], largest))
        left, _ = make("tone.wav", 120, 8, 4.0, semitones=12)
        turns = sum(a < 0 <= b for a, b in zip(left, left[1:]))
        C("an octave higher", abs(turns / 4 - 440) < 3, turns / 4)
        quiet, _ = make("tone.wav", 120, 8, 4.0, gain=0.5)
        C("half as loud", abs(max(map(abs, quiet)) / max(loud) - 0.5) < 0.01, max(map(abs, quiet)))
        left, _ = make("tone.wav", 120, 8, sound=1.0)
        C("a short sound: silence for the rest of the round", len(left) == 4 * RATE and max(map(abs, left[RATE:])) == 0 and max(map(abs, left[RATE - 960 : RATE - 200])) > 0.3)
        left, _ = make("clicks.wav", 120, 4, 4 * 60 / 110, start=2 * 60 / 110)
        C("a part of the file", len(onsets(left)) == 4 and onsets(left)[0] < 30, onsets(left))
        C("a file with odd signs in its name", len(onsets(make("with a, 'name'.wav", 120, 4, 2.0)[0])) == 4)
        why = make("gone.wav", 120, 4)
        C("a file that is gone: a word", why == "!This file is gone: gone.wav", why)
        why = make("tone.wav", 40, 128, 4.0)
        C("too long: a word", why == "!This loop is too long for a cell.", why)
        state = L('return r.CountMediaItems(0).." "..tostring(r.Undo_CanUndo2(0)).." "..r.CountTracks(0)')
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
        return s.L(f'local o={{}} for k=1,8 do o[k]=E.cell_state(TRACK[{track}],k) or "-" end return table.concat(o," ")').split()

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
            C("the old one still plays, the new one waits", s.states()[:2] == ["stopping", "waiting"], s.states())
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
                [(a, c, p) for a, c, p, n in one.rounds() if c] == [(BAR, 1, 0), (3 * BAR, 2, 0), (6 * BAR, 6, 0)],
                one.rounds(),
            )
            want = [2 * BAR, 2 * BAR]
            got = [n for a, c, p, n in one.rounds() if c][:2]
            C("... and up to the next one, but for 3 ms", all(0 <= w - g <= 150 for w, g in zip(want, got)), got)
            C(
                "the scene is one: the other track begins with it",
                [(a, c, p) for a, c, p, n in two.rounds() if c] == [(3 * BAR, 4, 0)],
                two.rounds(),
            )
            C("nothing went wrong", s.problem == "nil", s.problem)
            if block != 512:
                continue

            # from a standstill
            L("for i=1,2 do r.SetMediaTrackInfo_Value(RECORDER[i],'I_RECARM',1) end r.SetEditCurPos(4,false,false) E.start_scene(1)")
            T.until("a click while REAPER stands still: it plays", lambda: L("return r.GetPlayState()&1") == "1", timeout=8)
            T.until("... with the cell", lambda: s.states()[0] == "playing", s.states)
            L("r.OnStopButton()")
            T.until("Stop: nothing plays and nothing waits", lambda: s.states() == ["-"] * 8, s.states)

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
                [(a, c, p) for a, c, p, n in one.rounds() if c] == [(2 * BAR, 1, 0)] and 0 <= 3 * BAR - one.rounds()[-2][3] <= 150,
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
            C("the regions of the track are silent while a cell plays, and go on after it", q == [(0, 5, 0), (BAR, 1, 0), (3 * BAR, 5, 0)], one.rounds())
            L("r.DeleteTrackMediaItem(TRACK[1],ITEM)")
        T.check("no script failed", not [x for x in [r.dir] if os.path.exists(x + "/faults.txt")])


PARTS = {"sound": test_sound, "engine": test_engine}

if __name__ == "__main__":
    T = Report("live " + " ".join(sys.argv[1:]))
    PARTS[sys.argv[1]](T)
    sys.exit(T.end())
