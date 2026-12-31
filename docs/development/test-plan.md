# Plan: closing the gaps in the tests

Written 2026-12-25, for the state after round 6. **Rows 1 to 5 of section 5 are built (2026-12-25), rows 6 to 10 are open.**

**Numbers here are measurements with a date, or how it was when the plan was written.** They are not kept up to date. What there is now, the
project says itself:

| Question | Answer |
|---|---|
| Which commands are there? | the lines of `keymap/scripts.tsv`. The sweep reads this file, so a new command is in it without a change to the test |
| In which states does the sweep try them? | `STATES` in `tests/project.py`, and while playing |
| Which keys are there? | the lines of `keymap/mapping.tsv`; those with a number as the action run a command of REAPER's own |
| Which parts has the suite? | `PARTS` in `tests/run_all.py`. Each part prints how many checks it made |
| Which lines run in no test? | `tests/coverage.py` |

## Status

| Row | What exists now | Where |
|---|---|---|
| 1 Recorder, checks that depend on speed | a tool for the lines that ran; clicks and keys wait until REAPER has seen them, results are waited for | `tests/coverage.py`, `tests/common.py` |
| 2 Sweep | every command in every state and while playing, the piano roll commands also with the editor open | `tests/test_sweep.py`, states in `tests/project.py` |
| 3 Mistakes on purpose | a tool, first measured with the old tests, then with the new ones, see section 3 | `tests/mutate.py` |
| 4 Results of commands | the exact result, the name of the undo step, one Undo and one Redo | `tests/test_results_regions.py`, `tests/test_results_tracks.py` |
| 5 Sessions | written ones, random ones, and the short sequences that once showed a mistake | `tests/test_sessions.py` |

**Numbers at the end (2026-12-25)**

| | Before | Now |
|---|---|---|
| Parts of the suite | 72 | 117 |
| Mistakes made on purpose that a test noticed | 70 of 98, 71 % | 32 of 38, 84 % (margin about 12 points either way) |
| Script lines that run | not comparable, the recorder counted one-line functions that were only loaded | 5007 of 5240, 95.6 %; partly from older runs for lines that did not change |

The six mistakes not noticed in the second measurement, and ten older ones, have checks of their own since then. The effect of that is not measured: it needs new mistakes (`tests/mutate.py` with a new seed).

Not reached: the sweep takes about 40 minutes of REAPER time instead of 10, and three complete runs in a row without a repeated part are not done.

**Since then (2026-12-26):** Smart Controls, Step Sequencer, New Tracks, List Editors and Loop Browser came with tests of their own, the suite had 213 parts then. New in all parts: an error inside a script fails the test, also when the panel catches it and goes on. A REAPER of the lab ends with its test, also when that is killed. The table above was not measured again for the new panels.

**Decisions made on the way**

- Section commands (Cut Section, Insert Silence, Repeat Section) also cut and move locked regions, else the song would be torn apart. KEYS.md says so.
- Moving the locators and switching the cycle make no undo step. Showing automation (A) and hidden tracks (H) do: REAPER notes the change in any case and would give it to the next command.
- Exceptions of the sweep and the sessions stand in the tests, each with its reason. An exception of the sweep that is not needed any more fails the test.

## 1. Where the tests stand

This section is from 2026-12-25, before the plan. The whole suite had 72 parts and took 30 minutes with three REAPERs at a time on a busy machine
(load 35 to 50).

### Measured: script lines that run during the tests

These numbers are from the time before the files were split: the commands were all in `reapertino_core.lua`, each panel was one file, and many
statements shared a line.

A recorder in a copy of the project noted every line that ran. The parts that never start our scripts (key presses, most of the installer, mixer and header pictures) were left out.

| File | Lines run | Not run |
|---|---|---|
| Commands (`reapertino_core.lua`) | 1519 of 1543, 98 % | 24 |
| Helper for the control bar | 240 of 240, 100 % | 0 |
| Inspector | 777 of 864, 90 % | 87 |
| Library, the panel | 638 of 720, 89 % | 82 |
| Library, sounds and presets | 506 of 530, 95 % | 24 |
| Quantize per region | 169 of 191, 88 % | 22 |
| Shared code of the panels | 458 of 467, 98 % | 9 |
| Plug-ins, track names, track icons, loop notes, menus | 492 of 494, over 99 % | 2 |
| **All** | **4799 of 5049, 95 %** | **250** |

222 of the 247 commands of that day were started at least once.

Two limits of these numbers:

- Many lines hold several statements. A line counts as run even if only its first half ran, so the true figure is lower.
- Some inspector checks failed in the copy because the recorder makes panels slow. The inspector's true figure may be a little higher.

### What the number does not say

"The line ran" is not "a test would notice a mistake in it". The reviews of 2026-12-25 show the difference: they found more than 40 problems in code that the tests mostly ran. These are the kinds that were missed:

| Kind of problem | Examples found by the reviews |
|---|---|
| Something changes that nobody looked at | Remove Overlaps moved automation; deleting automation made the track louder; Redo was lost |
| An unusual state of the project | locked regions, hidden tracks, takes, a shortened MIDI region |
| Several steps in a row | click in the Library, then B; select a track, then Space, then Redo |
| Two ways to do one thing | Play, Stop, Rewind and Record did something else as a button than as a key |
| Keyboard focus | D and O opened a window that swallowed the next keys |

So the plan does not chase the last 5 % of lines first. It starts with tests that catch these five kinds.

### Other gaps, counted in the test files

| Area | On 2026-12-25 | Gap |
|---|---|---|
| Keys with a command of REAPER's own | 183 key rows; each is pressed, and REAPER sees the right key and command | for about 140 no test looks at the effect |
| Dark 13, the look in use | its own key test, the new session test, all pictures | the big script test and most key-effect tests use the Classic keys |
| Screen scale | pictures are compared at 100 %, buttons and icons of track headers and mixer also at 125 % (`tests/test_layout_125.py`) | few at 150 % and 200 % |
| Mouse | 48 mouse settings, a good part used by the drag tests | no list of which are covered |
| i3 | checked by hand in one review | no automatic test. Since then: the parts of the suite with "wm" in their name |
| Big projects | names and icons with 200 to 300 tracks | no time limits for commands and panels in a project like v12 (53 tracks) |
| Real sound, real MIDI keyboard, other makers' plug-ins | not tested | only partly possible, see step 8 |

## 2. Order of work

The order follows the damage a mistake can do: first commands that change a project, then whole sessions, then everything that only looks wrong.

### Step 1: the sweep, every command in every difficult state

One table-driven test, `tests/test_sweep.py`, instead of hundreds of single ones.

- **Commands:** all, except the few that open a file dialog or quit. Those are named in a list with the reason.
- **States of the project (10):** nothing selected; one region; several regions on two tracks; a locked region; regions with takes and take automation; hidden and closed-stack tracks; volume line and automation items; a looped and shortened MIDI region; a marquee; while playing.
- **After each command the test checks rules that always hold:**
  1. no error window and no script error
  2. at most one undo step, named "ReaPertino: ..."
  3. one Undo gives back exactly the project from before (track, region and automation data compared as text)
  4. a command that changed nothing leaves Undo and Redo alone
  5. locked regions and tracks that are not visible are unchanged
  6. the level at the playhead is unchanged, unless the command is about volume or automation
  7. the playhead and the keyboard focus are where they were, unless the command is about them
  8. it takes less than 200 ms
- Exceptions are written down per command, with one line that says why.
- **Size:** about 2,400 combinations with the commands of 2026-12-25. REAPER stays open and only the project is reset, so about 0.3 s each is realistic: 12 minutes in one run, 4 minutes in three.

This step alone would have caught most problems of the first two groups in the table above.

**Done when** every command is in the sweep or in the list of exceptions, and all rules hold.

### Step 2: the result of each command that changes the project

The sweep sees damage, not wrong results. 118 of the 247 commands of 2026-12-25 change the project directly with their own undo step. Each gets a check of its exact result: positions, lengths, names, values.

1. Make the list: command, existing check, or "none". The tests already have many, so expect 30 to 50 real gaps.
2. Commands that delete, cut or overwrite come first: Crop, Cut Section, Insert Silence, Split at Locators, Remove Overlaps, Delete Automation, Flatten and Merge, Paste Replace.
3. Then moving and trimming, tracks, MIDI, markers, automation points.
4. The commands that never ran in the measurement: the automation points at region borders (two of them), rename marker (two), next cycle by marker, new audio track, play from the left window edge, previous preset, open the score, collapse notes, previous note, export all tracks, the display's divisions, six of nine screensets, one zoom memory, and the five menus of the piano roll.

**Done when** the list has no "none" left.

### Step 3: keys with REAPER's own commands

About 140 rows, in three groups:

| Group | About | Check |
|---|---|---|
| Changes the project (reverse, normalize, crossfade, bounce in place, takes, note edits, solo, record arm) | 40 | exact result, one Undo brings it back |
| Moves, zooms, shows or hides something | 60 | the state before and after, pressing again brings it back where that applies |
| Opens a window or dialog | 40 | the window opens, a second press or Esc closes it, Space plays afterwards |

The third group repeats the focus test that D and O failed. Quit, render and save dialogs are only opened and cancelled, in the hidden test REAPER.

**Done when** each row with a command of REAPER's own has an effect test or a reason why not.

### Step 4: one thing, several ways

- **Same result:** for each command that has a key, a toolbar button, a menu entry and a right-click entry, all ways are run from the same state, and the projects must be equal. The list comes from the files that build the menus, so new entries are included by themselves.
- **Lamps:** for each button with a state, the lamp is compared with REAPER's state after the key, the button and the menu.

**Done when** all pairs are compared, and differences that are intended stand in MANUAL.md.

### Step 5: whole sessions

- **Written sessions (6), each with about 40 steps by mouse and keyboard:** a song from nothing; recording with takes and comping; editing regions with automation; the piano roll; mixing with inserts, sends and stacks; the Library and changing sounds. Each ends with save, restart, open again and compare.
- **Random sessions:** 200 steps drawn from all keys, clicks and drags, with a start number so that a failure can be repeated. Rules: no error window; lamps and panels match; Space still plays; undoing everything gives back the project from the start. The test shortens a failing session to the few steps that matter.
- In daily use 3 random sessions with new start numbers run each time, and 50 before a release. Start numbers that once failed are kept and run always.

**Done when** the six sessions pass and 50 random sessions in a row pass in both looks.

### Step 6: panels

The menu parts that never ran:

- **Inspector:** channel strip settings (save, load, reset), choosing inputs and buses, adding a send, renaming several regions, region groups, insert EQ.
- **Library:** the side list with folders of your own (add, remove), the menu "More", the right-click menu of a sound, saving and deleting your own setting, removing an instrument.
- **Quantize:** shifting regions together (12 lines that never ran).

Each menu entry is chosen once with the mouse and its result checked, also with a frozen track and with no track selected. Deleting a setting is only tested on copies in the test folder.

**Done when** both panels are at 97 % or more of their lines, and each remaining line has a reason.

### Step 7: look, scale, i3 and speed

- **Dark 13 as standard:** the script and key-effect tests run with the Dark 13 keys. Classic keeps the tests of the keys that differ, and one full run before a release.
- **150 % and 200 %:** existing picture checks for mixer, track headers, control bar, inspector and library, with positions multiplied by the scale. Plus very small windows, such as the 110 px mixer.
- **i3:** the session tests once in a hidden i3 with your own key bindings. It is skipped when i3 is not installed.
- **Speed:** a project with 53 tracks and one with 300. Limits: 100 ms for commands, 250 ms for opening a panel, and the start of REAPER not more than 20 % slower than the version before. Times are measured several times and the best counts, so a busy machine causes no false alarm.

**Done when** all of this runs in the normal suite.

### Step 8: what a machine cannot check

A list for you, about 15 minutes at the real computer after an installation:

1. Record a take with a microphone, and one with the MIDI keyboard.
2. Load a sound of Vital and one of a Windows plug-in from the Library, play it, change to the next sound.
3. Bounce a song and listen to the start and the end.
4. Work for five minutes in a real song: is anything slow, does a key do something unexpected?
5. Move REAPER to another i3 workspace and back, once in full screen.
6. Look at the mixer and the colours on your own screen.

## 3. Do the tests notice mistakes?

`tests/mutate.py` makes one small mistake on purpose in a copy, such as a swapped comparison, a left-out line, `true` instead of `false`, or 1 more or less. Then it runs the parts of the suite that touch this line, and notes whether one fails.

- **First run right after step 1,** with 60 mistakes drawn at random from the commands that change a project. This gives the starting value, which nobody knows today.
- **Again after steps 2, 5 and 6,** with 150 mistakes over all scripts.
- Each mistake that no test notices becomes a new check, or gets a note that it changes nothing.
- **Goal:** 85 % noticed in commands that change the project, 75 % elsewhere.

This number, not the percentage of lines, says how good the tests are.

**Result (2026-12-25):** 71 % with the tests from before this plan, 84 % with the new ones. Only 38 mistakes with an effect were tried with the new tests, not 150, all in the commands and not in the panels. So the goal of 85 % is within the margin, but not proven, and the 75 % elsewhere is not measured. Mistakes without an effect stand in `tests/tools/equivalent.tsv` with the reason.

## 4. Upkeep

- **Recorder:** becomes `tests/coverage.py`, with one command and a list of the lines that never ran. It ran only in a copy today, and it stays out of the installed files.
- **Three sizes of the suite:**

| Run | Content | Goal |
|---|---|---|
| Quick | file checks, sweep of the commands that changed, one session | under 5 minutes, after each change |
| Normal | everything in the main look, 3 random sessions | under 30 minutes, before each commit to main |
| Release | both looks, all scales, i3, 50 random sessions, mistakes on purpose | about 2 hours, before an installation |

- **Slow parts:** the two longest installer parts (over 7 minutes each) are split, so that they run side by side.
- **Rule for new work:** each fixed bug gets a check that fails without the fix.
- **Waiting instead of pausing:** checks wait for a state with a limit, not a fixed time. Today's slow copy showed which ones depend on speed: some in the inspector, the wheel test and the test of 200 names. They are changed first.

## 5. Order, effort and result

The times are estimates.

| Order | Step | New checks, about | Time, about |
|---|---|---|---|
| 1 | Recorder as a tool, checks that depend on speed | 10 | 30 min |
| 2 | Step 1: sweep | 2,400 combinations | 1 h |
| 3 | First run with mistakes on purpose | - | 45 min |
| 4 | Step 2: results of commands | 50 to 80 | 1 h |
| 5 | Step 5: sessions, written and random | 150 | 1 h 15 min |
| 6 | Step 3: REAPER's own commands | 140 | 45 min |
| 7 | Step 4: one thing, several ways | 100 | 30 min |
| 8 | Step 6: panels | 60 | 45 min |
| 9 | Step 7: scale, i3, speed | 80 | 1 h |
| 10 | Second run with mistakes on purpose, three sizes of the suite | - | 1 h |

Together about 8 to 9 hours. After row 5 (about 4 h 30 min) the most dangerous gaps are closed. That is a good place to stop and look at the results.

**Finished when all of this is true:**

- each command is in the sweep, and each that changes a project has a check of its result
- each row with REAPER's own commands has an effect test or a reason
- 97 % of the script lines run, and each other line has a reason
- 85 % of the mistakes made on purpose are noticed in commands that change a project, 75 % elsewhere
- 50 random sessions in a row pass in both looks
- the normal run passes three times in a row without a repeated part

## 6. Risks

- **False alarms.** Tests with a real mouse and real windows can fail on a busy machine. That is why checks wait for a state, and why three clean runs in a row belong to the goal.
- **Rules that are too strict.** The sweep will first report many differences that are intended. Each gets a decision: mistake, or exception with a reason. Exceptions must not become a way to make a test green.
- **New bugs will turn up.** Fixes that change how something works for you are listed separately, and not decided in passing.
- **Safety.** All tests run in hidden REAPERs with their own settings folder. Your REAPER, your songs and your presets are not touched.
