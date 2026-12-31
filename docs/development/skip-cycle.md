# Skip Cycle: can REAPER jump over a range while it plays?

In Logic the locators can be swapped. Playing then jumps over the cycle area instead of repeating it, to hear a possible cut in a song before
anything is cut. This page says what was measured before it was built, and how it works now.

**Verdict: yes, exactly to the sample.** REAPER has an action for it, `Transport: Play (skip time selection)` (40317).

## How it was measured

Each sample of the test sound is its own number (a 24-bit ramp), so every sample that arrives at the Stereo Out says from which place of the project
it comes. A small effect on the Stereo Out writes them down. A jump is the place where the next sample is not the next number; silence is a zero.
REAPER 7.86 on Linux with its dummy audio device, 44.1 kHz, no sound card. The area was 1 s to 3 s. `tests/test_skip_cycle.py` measures the same way.

## The ways

| Way | Last sound before the jump | First sound behind it | Verdict |
|---|---|---|---|
| Play (skip time selection) | 1.0000 s | 3.0000 s | exact, no silence. Chosen |
| Smooth seek to a region (`GoToRegion`), which is also what SWS's region playlist is built on | 1.0000 s | 3.0000 s | exact too, but needs two arrangement markers in the user's project, and a new order before each jump |
| A script that waits for the left locator and moves the playhead | 1.011 to 1.034 s | 3.0000 s | 11 to 34 ms of the area are heard, so its first beat sounds before the jump, and the song is late by as much |
| The same, moved on by the time it was late | 1.011 to 1.034 s | 3.011 to 3.034 s | in time, but the first beat behind the area is cut off |
| Smooth seek with REAPER's setting for whole bars | | | not measured: the locators may stand anywhere, and it would change a setting of the user |
| Marker actions of SWS | | | not measured: a timer in the main thread runs them, like the script |

## Does it hold?

| What | Result |
|---|---|
| Blocks of 64, 128, 512 and 2048 samples | exact |
| Locators at crooked places (1.234567 s to 2.71828 s), an area shorter than one block (1 ms) | exact, at most one sample of rounding |
| A script that blocks REAPER for 0.2 s again and again | exact: no script takes part in the jump |
| 60 tracks with 180 reverbs, blocks of 512 | exact. With blocks of 64 the busy test machine could not play that at all, so nothing is known about it |
| Tempo changes and a ramp inside the area | exact |
| An echo of 0.3 s | the echo goes on over the jump and makes the same jump 0.3 s later: tails ring out |
| An effect with 4096 samples of latency, beside a track without | both jump at the same sample |
| Held notes | they end at the jump. A note that begins in the area and lasts longer than it begins at the jump |
| REAPER 7.42 and 7.18 | exact |
| Another project tab in front | exact |

No crossfade is made at the jump. Sustained sound can click there, as at a cut without a fade.

## What REAPER does not do, and what we do about it

- **It skips the time selection, not the cycle.** Usually both are linked (Options > Loop points linked to time selection). When they are not, we set
  the time selection to the cycle area.
- **REAPER's normal play action (1007) does not skip**, and a pause ends the skipping. No function of REAPER tells which of the two ways it plays.
  So the commands note it for the session, and the helper changes over when it is the wrong one: it orders to go on in the other way at
  `GetPlayPosition2`, where the next block begins. That makes no seam when the order arrives before the block does. In 80 changes each: with
  blocks of 2048 samples none was heard, with 512 one, with 128 fifteen, each time one block played twice. Waiting for the begin of a
  block first (`start_of_next_block`) leaves none with 512 and two with 128, 3 ms each. (At `GetPlayPosition` it would be 35 ms each time.)
  Held notes begin again there.
- **Right after the start `GetPlayPosition2` still gives the place where the last playing ended.** The helper waits until it moves.
- **Moving the area while it plays:** REAPER renders ahead. When the old left locator comes less than about half a second later, one block of silence can be
  heard there.
- **Recording never skips.** With the cycle on, REAPER would go back at the end of the area and record a second round. So the cycle is off during a
  recording and on again afterwards.
- **Rendering ignores it.** People report the same of Logic's bounce, so it stays that way.

- **The dark area** is REAPER's time selection with another colour. Scripts can set how strongly it covers since 7.82, so older versions show only
  the orange strip and button.

## Decisions that Logic's guide does not settle

Playing starts at the playhead, not at the left locator, because else the jump would never be heard. Stop, pressed again, goes to the start of the project. Playing
that starts inside the area plays from there. Apple's guide of version 9 also mentions drawing the area from right to left. The present one could not be read
for this, so it is left out: many people draw a normal cycle in that direction, too.

## Where it is

| File | What |
|---|---|
| `scripts/reapertino_core_skip.lua` | everything about playing. The project keeps `skip_cycle` = 1 |
| `menus/reapertino_control_bar_state.lua` | the helper: calls `follow_skip`, the orange strip, the dark area, `lgSkip` for the button |
| `theme/rtconfig/8-transport.txt`, `skipButton` | the button in the control bar |
| `tests/test_skip_cycle.py` | the tests |
