# MIDI effects: how they are meant to work

Logic has a slot **MIDI FX** in front of the instrument, with plug-ins that change notes before they are heard. REAPER has the slot (the Inspector
shows it), but its own MIDI effects look and work differently. ReaPertino brings four of its own, in this order of importance:

| Effect | Does |
|---|---|
| Arpeggiator | plays the held keys one after the other |
| Chord Trigger | plays a chord for one key |
| Transposer | moves notes, and puts them into a scale |
| Velocity Processor | makes the velocities more even, more different, louder, softer or random |

They are JSFX: plain text that REAPER runs by itself on every system, with nothing to compile. The names of the controls and what they do follow
Logic's public user guide. Texts, pictures and presets are our own.

## Principles

- **The same every time.** What an effect plays depends only on the notes, the controls and the place in the project. Playing twice, a render, another
  block size or another sample rate give the same events. Chance too: it is worked out from the place in the project and the number *Dice*.
- **No note hangs.** Each note that was begun is ended: on stop, seek, at the end of the cycle, when a control moves, when the effect is
  switched off.
- **What is not a note goes through** untouched: controllers, pitch bend, system exclusive.
- **Everything is a slider.** The drawn interface only moves sliders, so automation, Smart Controls, Undo and presets work. The one exception are
  the chords of the Chord Trigger, which are kept with the effect. *Show Sliders* in the lower right corner shows REAPER's own sliders. They push the
  drawing out of the window, so only as many are shown as fit, and the last one, *Back to the Drawing*, hides them again. The others (steps, user
  scale) are in REAPER's list of parameters.
- The interface has the colours of the look that is installed.

## Files

| File | What |
|---|---|
| `effects/reapertino_arpeggiator.jsfx`, `..._chord_trigger.jsfx`, `..._transposer.jsfx`, `..._velocity.jsfx` | the effects |
| `effects/reapertino_midi_notes.jsfx-inc` | what they share about notes: which ones sound, ending them, passing on the rest, chance |
| `effects/reapertino_midi_drawing.jsfx-inc` | what they share about the window: knobs, menus, buttons, a keyboard |
| `reapertino_midi_colours.jsfx-inc` | the colours of the look. Written by `panels/build.py` into `dist/panels*`, the installer puts it beside the effects |
| `scripts/reapertino_midi_quiet.lua` | ends the notes of an effect that was bypassed, see below |
| `tests/test_midi_fx.py` | the tests |

Projects refer to an effect by its path `ReaPertino/<file>` and to a control by its number. So files keep their names, and sliders their numbers and
ranges; a new control comes behind the last one (REAPER counts
them without gaps, so one in the middle would move all automation behind it).

## Facts about REAPER

Tried with 7.86:

- A note lands on the *nearest* sample. The effects round in the same way, so a chord on a beat is there when the step on that beat is played. At the
  same sample the order is: notes that end, what comes in, the step.
- `beat_position` counts in the lower number of the time signature, `tempo` in quarters. All places here are in quarters: `beat_position * 4 / ts_denom`.
  So the count jumps where the lower number changes. An arpeggio that began with a key goes on as if nothing had happened. *Start With: Project* and
  chance follow the new count from there on, always in the same way.
- A block is *not* cut at a tempo marker. `tempo` belongs to its first sample, so a step between the marker and the end of that block can be early or
  late by a part of the block. The next block puts it right: a step that is late is played at once, none is lost or played twice.
- Stop, seek and the end of the cycle send the ends of the notes from regions, Pause does not. While it is paused REAPER asks no effect
  for sound, so nothing is heard and nothing can be ended: our effects end their notes in the first block after it. Play then sends the beginnings
  of held notes once more, but their end only once. So an effect counts each key once, however often it begins. Where two regions overlap
  with the same note, it ends with the first end, as without an effect.
- **A JSFX is not told that it is bypassed**, and the instrument behind it is not told either: the last note would hang. So the effects write into
  shared memory (`gmem`) how many notes they have sounding and that they are alive. When one of ours was bypassed and one stands still with
  notes sounding, our helper in REAPER switches the bypassed one on for a moment with the order to end its notes, and off again: all in one go
  within an undo block, else REAPER makes two undo steps of it. In a pause it waits until REAPER plays again. The button *On* in the effect needs
  no helper. Not covered: an effect that is deleted or set offline while it plays, one in a container, effects of a take,
  and REAPER's Bypass envelope: the project does not change with it and the effect is not told. An envelope of the effect's own control `On` ends the notes.

## Arpeggiator

### Which steps

- **Rate** is the distance of two steps, from 1/2 to 1/32 with dotted and triplet values. Steps are on the grid of the project.
- **Start With: First Key** (as in Logic): the arpeggio begins with its first note at the first step after the first key. The start is on the grid of
  the plain note value (1/8 for 1/8 dotted), the steps are counted from there, so a dotted or triplet rate begins on the beat with each chord.
  **Start With: Project** counts from the start of the project: pattern and order run on under changing chords, and playing from the middle gives
  exactly what playing from the start gives.
- A first key that comes a little too late still gets its step: up to a third of a step, at most 60 ms, when that step was silent so far.
- **Swing** moves every second step later, at 100 % by half a step. 67 % is triplet feel.
- While the project stands still, the effect has its own clock, and the first key begins at once. *While Stopped: Pass Through* gives the keys to the
  instrument instead, as Logic does.

### Which notes

- **Order:** Up, Down, Up/Down (the ends are played twice), Up/Down Once (each end once), Outside In (highest, lowest, second highest ...), Inside Out,
  Random, Random Once (each note once, then anew), As Played.
- **Range** 1 to 4: how often the notes are repeated before it starts over. **Octaves:** each time an octave higher. **Inversions:** each time the
  lowest note goes to the top. Above the highest MIDI note it goes down by octaves.
- When keys are added or released in the middle the count goes on.

### Pattern

1 to 16 steps. Each is a note, a tie (the note before goes on), a rest or a chord (all notes at once), and has a velocity in percent. Ties, rests and
chords use up no note of the order.

### Velocity and length

- Velocity of a note = the played one and the *Fixed Velocity* mixed by *Key Velocity* (100 %: as played), times the velocity of the step, plus or
  minus chance (*Random*, up to 64).
- **Length** 1 to 150 % of a step. The same note never sounds twice at once: it is ended before it begins again.
- When all keys are released, a tied note ends with the step that is playing.

### Latch

*Off*, *Reset* (the first key of a new chord takes away the old one), *Transpose* (a single key moves the chord, two or more make a new one), *Add*
(each key is added, also the same one again), *Through* (the first chord stays, all further keys go to the instrument). 128 keys at most. Clear takes everything away.
Stop does, too: else the start of a song would depend on what was played before. The end of the cycle does not.

Not there: Logic's splits of the keyboard, remote keys, live pattern, cycle length, crescendo, the locked order and the variations beyond those above.
A scale is the job of the Transposer behind it.

## Chord Trigger

- **Single:** one chord follows the key. It comes from a list or is learned. **Multi:** each key has its own learned chord; a key in the range
  without one is silent, as in Logic.
- **Learn:** the first key is the trigger, the keys after it are the chord. When all of them are released the chord is kept, and the next key is
  the next trigger. Learn switched off while they are held keeps it too. Or click both on the two keyboards.
- Keys outside the range go through. **Transpose** moves the chords.

## Transposer

Up to 24 semitones up or down, then to the nearest note of the scale (between two notes: the lower one). *Order* turns the two round. A held note
keeps its pitch when a control moves. Scale *User* has a switch for each of the 12 notes.

## Velocity Processor

- **Compress/Expand:** above the threshold the distance to it is divided by the ratio; below 1 it grows. **Value/Range:** everything between a
  lowest and a highest value; both the same: a fixed velocity. **Add/Scale:** times, then plus.
- Then chance. For the velocities of beginnings, of ends, or both. Only keys inside a range, or, when the range is turned round, only those outside of it.
