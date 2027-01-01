# Live Loops: who plays the cells?

Before there was a panel, a test had to show whether loops can be started, repeated and changed in time with the project at all. This page says
what was measured, what was decided, and how the parts work together.

## The verdict

**An effect of our own on each track passes, the previews of the SWS extension do not.** The effect changes and repeats loops to the sample, with
small and large buffers, beside a busy project, and while the script stands still. The previews are exact as long as nothing else happens; a busy
project or a slow window makes holes of some hundred milliseconds. Regions that a script writes into the arrangement come late too when the project is
busy, and they would leave traces in it.

So `effects/reapertino_live_loops.jsfx` plays the cells. It needs no SWS.

## The test

`lab/live_loops.py` starts a hidden REAPER with a dummy audio device. Each cell is a file in which every sample says who it is: the left
side has the number of the cell, the right side the place in the file. The tracks are recorded while the project plays, together with a track with an
ordinary looped region. So it is known for each recorded sample which one was heard, and which one was due. Nobody has to listen.

```
python3 lab/live_loops.py effect rounds preview items
python3 lab/live_loops.py effect --minutes 4 --block 2048 --busy --stall 1.5
```

The four ways:

| Way | How it plays | How it changes |
|---|---|---|
| effect | an effect on the track reads the file into its memory and copies it out by the position of the project | the script tells it the beat some time before |
| rounds | an SWS preview for each round (`CF_CreatePreview` with `D_MEASUREALIGN`), as the Loop Browser does it beside the playing project | the next round is another file |
| preview | one SWS preview that repeats (`B_LOOP`) | the new one waits for the bar, the old one is stopped when the script sees the bar |
| items | looped regions on the track | the old one is cut, the new one written, one or two seconds before the bar |

Three tracks, REAPER 7.86 on Linux, 48 kHz, 120 bpm, loops of one bar. 27 changes a minute, 72 in four minutes. *Wrong* are all
samples away from the changes that are not the next one of their cell: holes, jumps, the wrong cell. *Silent* and *both* are the longest hole
and the longest overlap within a beat around a change.

| | effect | rounds | preview | items |
|---|---|---|---|---|
| buffer of 512, 4 minutes: wrong | **0** | **0** | 54,984 | 77,496 |
| silent / both | 0 / 0 ms | 0 / 0 ms | 0 / 43 ms | 0 / 0 ms |
| buffer of 64: wrong | **0** | **0** | 14,096 | 48,576 |
| silent / both | 0 / 0 ms | 0 / 0 ms | 0 / 23 ms | 1 / 0 ms |
| buffer of 2048: wrong | **0** | 55,536 | 17,304 | 47,296 |
| silent / both | 0 / 0 ms | 32 / 0 ms | 0 / 37 ms | 0 / 0 ms |
| busy: 24 more tracks with four effects each: wrong | **0** | 836,088 | 1,737,120 | 1,587,536 |
| silent / both | 0 / 0 ms | 185 / 0 ms | 160 / 32 ms | 623 / 0 ms |
| busy, and the script stands still for 0.3 s again and again: wrong | **0** | 3,307,328 | 4,064,592 | 6,602,032 |
| the script stands still for 1.5 s again and again: wrong | 55,072 (see below) | 2,301,000 | 443,200 | 337,112 |

- No way drifts: whatever plays stands on its sample after four minutes as at the beginning. The faults are holes and late changes, not another speed.
- With 1.5 seconds of standing still in bars of two seconds, 4 of 27 orders reached the effect after their bar line. It then begins at the place
  where it would be now, so it is still in step. That is the only fault it made. The panel gives the order before anything else can happen, and takes the next bar when it is too late.
- An SWS preview that is stretched to another tempo is less exact than these numbers, because REAPER stretches it in blocks of the audio device
  (`rate_for_next_round` in `reapertino_loop_preview.lua` tells about it). The test plays all files at their own speed.

**What this does not show.** The dummy device never runs out of time as a real one does, it only becomes slower. Measured on one Linux
computer that other work kept busy too; macOS and Windows are open. The effect uses only what REAPER documents for all systems, but somebody should run
`tests/run_all.py live` or listen there.

## How it works

| File | What |
|---|---|
| `effects/reapertino_live_loops.jsfx` | plays the cells of one track, first effect of the track. Without a cell the track passes through it unchanged |
| `scripts/reapertino_live_link.lua` | the link to the effect: memory that both share (gmem) |
| `scripts/reapertino_live_sound.lua` | makes the sound of a cell: tempo, pitch, length |
| `scripts/reapertino_live_grid.lua` | the cells in the project, and what becomes a cell |
| `scripts/reapertino_live_engine.lua` | start, stop, scenes, quantizing, tempo. Loads the three above, knows nothing about a window |
| `scripts/reapertino_panel_live.lua` | the window |

**The effect only copies samples.** Its file has as many samples as a round at the tempo of the project. REAPER makes it, with a region that is there
only while a script runs, far behind the project. A round is read out of the middle of a repeated region and its end goes over into its beginning within 8 ms: by itself, REAPER's stretching is
quieter in the first 30 ms, and the waves of two rounds do not meet.

**Making a sound takes many rounds.** REAPER's stretching needs about 0.3 seconds for a loop of 8 bars, several times that on a busy computer, and
the window must not stand still for so long. The region needs no longer than before: it is laid, opened with `CreateTakeAudioAccessor` and deleted in one go, so there is nothing of it
in the project, in Undo or in a saved file when the script comes to its end. The accessor keeps all it needs and reads on without the region, sample for sample the same. That was measured with
7.18, 7.42 and 7.86 on Linux, also while other regions come and go, when the project is saved, closed or opened anew, and when the audio device starts again. `Sound.begin` gives such a job,
`Engine.step` works on it for `WORK_TIME` in each round, and the order goes out when all sounds of a group are there. `tests/test_live.py making` looks after it.

In how many pieces a round is read changes its sound at two places: the time before the round has to be read in one piece, and the samples behind its end
together with its last piece. Otherwise the ends of the round fit together much worse (a tone at its seam: 0.25 to 0.5 of its loudness instead of 0.9 and more).

**Files are read in `@gfx`**, which REAPER calls some ten times a second on the main thread, also with the window closed (`options:gfx_idle`). Reading them
where the sound is made would stop the sound. `@gfx` runs at the same time as `@sample`: functions of JSFX keep their local variables in one place, so none
is called from both.

**REAPER works ahead**, about 200 ms: what an effect calculates now is heard a moment later. So the effect reports up to which beat it has calculated, and an
order names a beat behind that, the same one for all tracks of a scene.

**A change** has no overlap: the old sound fades out within the last 3 ms before the bar, the new one begins on the bar with its first sample.
When something jumps that nobody knew before (the playhead was moved, a cell joins late), the step is smoothed over 3 ms.

**The place in a round** is counted from the beat where the cell began, so a loop stays with the bars wherever the playhead goes. Only at the end of the cycle
area the count goes on: a loop of four bars is heard as a whole in a cycle of two.

**Traps in REAPER** that cost time:

- `beat_position` in an effect counts eighths in 6/8, and adds them up since the beginning of the project. The effect works in quarter
  notes like the scripts: `reapertino_live_link.lua` tells it where the lower number of the time signature changes, `quarters_at` converts.
- For a moment after the start `GetPlayPosition2` tells the place of a clock that ran while REAPER stood still, for example second 10.
- When REAPER bounces while it plays, an effect only sees that the place jumps. A cell would be heard in the file. The script stands still during a bounce,
  so after a jump to a place where a bounce would begin, the track passes unchanged until the script has counted on (`HEARTBEAT`). The same goes for the
  beginning of the project (Freeze, stems) and of each selected region (Apply track FX). The price: when the user
  moves the playhead exactly there while cells play, they are gone for about 0.2 seconds. Our own commands announce themselves (`Link.without_cells`).
- Many effects start at the same time in several threads. Counting in the shared memory needs `atomic_add`, or two tracks could get the same number and
  play each other's cells (`tests/test_live.py numbers`).
- REAPER asks the effects of a muted track for nothing, so they do not see that the project stops. The script tells them, else the cell would be heard
  when the track is.
- Adding or removing an effect is an undo step too, whatever the script does. So the effect goes in the step that takes the last cell away, and when that
  cell plays, the script waits some 0.3 seconds until its fade is heard: without the effect the track jumps out of the middle of the sound.
- Switching an effect online is an undo step in REAPER, also when it is online already.
- The names of variables in JSFX do not differ by capital letters, and `&&` and `||` have the same rank.
- An undo step brings the parameters of effects back. The number by which script and effect find each other therefore belongs to the effect, which writes
  it into its parameter again and again.

## Decisions

- The project stays a normal one ([ADR 0001](../adr/0001-projects-stay-normal-reaper-projects.md)): the cells are a text of the track (`P_EXT:reapertino_live`), the sounds are the user's
  files. Without ReaPertino the effect is missing, and the arrangement plays as always. Cells never play by themselves, also not in a bounce: they need the panel.
- While a cell plays, the regions of its track are silent. When it stops they are heard again from that bar on. In Logic they stay silent until a
  button brings them back; here nothing is ever silent without a visible reason.
- A scene is everything in its column: tracks without a cell in it stop.
- Stop ends all cells, as in Logic. A pause keeps them.
