# Flex Pitch: how it is meant to work

The Flex panel gets a second mode beside Time: **Pitch**. It shows the notes of a sung or played single line as bars over a piano, as in Logic, and changes them:
drag a bar to another note, pull it to perfect pitch, straighten a drift, take away or add vibrato, change gain and formants. One slider corrects all of them.

## Principles

- Simple as in Logic: open, see the notes, one slider (Pitch Correction), a scale, and handles on the note under the mouse. No settings that need explaining.
- Nothing is written before the user changes something. One change = one undo step. Everything can be taken back exactly (Remove).
- The sound is made by our own effect on the take. Without ReaPertino that effect is missing and the notes are heard as they were sung. Nothing is lost, and Bounce Regions in Place makes it final. The manual says so.
- What cannot work is said in one short sentence (several notes at once, no pitch found), not done badly.
- A note keeps its natural life: transitions, vibrato and consonants stay as sung unless the user changes them. Unvoiced sound is never shifted.
- Works together with Flex Time on the same region, in any order.

## Files

| File | What |
|---|---|
| `scripts/reapertino_pitch_ear.lua` | listens: pitch curve, voicing, loudness, notes. Knows nothing about regions. This file has the jobs, the work is done by its parts, see below |
| `scripts/reapertino_ear_reader.lua` | opens a source for this ear and that of Flex Time: its peaks, a name for its sound, clean samples of the channels that play, how loud it is around a time |
| `scripts/reapertino_pitch_engine.lua` | notes and edits -> curves, the text a take remembers. Knows nothing about REAPER. This file is only the list of what others may call |
| `scripts/reapertino_pitch_region.lua` | which regions; reads them, writes effect, envelopes and memory; follows Flex Time. Also only a list |
| `scripts/reapertino_pitch_effect.lua` | the effect on a take: finds it, adds it, its sliders and envelopes. For the region and for `tune` |
| `scripts/reapertino_pitch_tune.lua` | Transpose, Fine Tune and Reverse use it: the envelopes of the effect go along, also while the panel is closed |
| `scripts/reapertino_pitch_pulled.lua` | the helper calls it all the time: a region that was made longer without the panel gets the corrections of its new part |
| `effects/reapertino_voice.jsfx` | our own pitch shifter for single voices |
| `scripts/reapertino_panel_pitch.lua` | the Pitch side of the window: layout, keys and what happens in each round; the rest is in its parts, see below |
| `scripts/reapertino_panel_flex.lua` | the window itself: Time, and the switch between both |

### I want to change ...

| ... | Look here |
|---|---|
| the scales in the menu | `SCALES` in `reapertino_pitch_scale.lua` |
| the settings of a new region, how far a slider or a handle goes | `notes.defaults` and `RANGE` in `reapertino_pitch_notes.lua` |
| what stands in a menu | `reapertino_pitch_panel_menus.lua` |
| what a menu entry, button or key does | `reapertino_pitch_panel_commands.lua` |
| the keys | `pitch.key` in `reapertino_panel_pitch.lua` |
| the sliders in the settings | `reapertino_pitch_panel_settings.lua` |
| the handles around a note | `HANDLES` in `reapertino_pitch_panel_handles.lua` |
| sizes in the window | "Sizes" at the top of `reapertino_panel_pitch.lua` and of the part that draws the thing |
| where a note ends and the next one begins | the numbers at the top of each section in `reapertino_pitch_ear_notes.lua`, then run `tests/test_pitch_ear.py` |

### Parts of the ear

In the order in which a sound goes through them. `reapertino_pitch_ear.lua` loads each one once with `part("sound")`; they load each other in the same way. The engine and the region do the same.

| `scripts/reapertino_pitch_ear_...` | What |
|---|---|
| `units.lua` | frames, decibels, semitones |
| `memory.lua` | what was heard before |
| `sound.lua` | brings the samples to a lower rate |
| `frames.lua` | one frame: which pitches can it have? Do its partials belong to two notes? |
| `path.lua` | the best path through the candidates of all frames, and how a block is remembered |
| `judge.lua` | several voices? What hums, thuds or echoes? |
| `vibrato.lua` | the pitch without its vibrato, the centre of a note, `E.measure` |
| `notes.lua` | where notes begin and end |

### Parts of the engine and of the region

| `scripts/reapertino_pitch_...` | What |
|---|---|
| `scale.lua` | scales and the names of notes |
| `notes.lua` | the fields of a note and of the settings, and what the hand does |
| `layers.lua` | takes a note apart into centre, drift and vibrato |
| `curve.lua` | glides, and the curve of the correction |
| `melody.lua` | the tuning of the singer and the key |
| `text.lua` | the text a take remembers |
| `region_find.lua` | which regions, and has anything changed about them? |
| `region_source.lua` | which part of a file a region plays |
| `region_read.lua` | reads a region into a `doc` |
| `region_write.lua` | writes effect, envelopes and memory, and takes them away |
| `region_midi.lua` | "Create MIDI Track from Notes" |

### Parts of the window

`reapertino_panel_pitch.lua` loads them in this order. Each file returns a function that gets the table `panel` (all that the parts share, `state.lua` lists it) and returns its own functions, as in Flex Time.

| `scripts/reapertino_pitch_panel_...` | In the code | What |
|---|---|---|
| `state.lua` | `panel` | the table: what is shown, what is going on |
| `listen.lua` | `panel.Listen` | reads the regions and listens to them |
| `changes.lua` | `panel.Changes` | from the first move of the mouse to the undo step |
| `view.lua` | `panel.Canvas` | zoom, scrolling, what is where |
| `commands.lua` | `panel.Commands` | what menus, buttons and keys do |
| `picture.lua` | `panel.Picture` | draws the piano, the ruler and the notes |
| `handles.lua` | `panel.Handles` | the handles of a note, and which note is under the mouse |
| `card.lua` | `panel.Card` | the numbers of the note under the mouse |
| `menus.lua` | `panel.Menus` | what stands in the menus |
| `bar.lua` | `panel.Bar` | the bar at the top |
| `tuning.lua` | `panel.Tuning` | the small picture in the settings |
| `settings.lua` | `panel.Settings` | the settings at the left |
| `overlay.lua` | `panel.Overlay` | what lies over the picture, and the playhead |
| `mouse.lua` | `panel.Mouse` | the mouse on the ruler and the lanes |

What it gets from the Time side (colours, buttons, the ear, what is switched on) is `modes.shared`, listed at the top of `reapertino_flex_panel_modes.lua`.

## The ear

    local E = dofile(HERE .. "reapertino_pitch_ear.lua")
    local job = E.job(source[, from, to])     -- memory per source as in reapertino_flex_ear.lua
    job:step(0.008)                           -- works about that many seconds, true when all is done
    job.done, job.progress, job.fault         -- fault: a sentence
    job.track  -- {t0 =, dt =, n =, p = {MIDI pitch as a float, or false where nothing is sung}, c = {0..1 how sure}, e = {loudness in dB}}, seconds of the source
    job.notes  -- {{s0, s1, p = pitch as heard (float MIDI)}, ...} in order, not overlapping
    job.poly   -- true: more than one note at once most of the time, single notes cannot be told
    E.measure(track, s0, s1) -> {p, d0, d1, vib, rate}  -- centre; drift at the beginning and the end in semitones from the centre; depth of the vibrato in semitones, its rate in Hz

Time grid dt about 5 ms. Never octave errors that last; better no pitch than a wrong one.

Measured on made-up phrases with known notes: 98.3 % of the notes found, 98.7 % of those found are right, no octave errors. None of 36 chords and mixes and 12 drum loops gave notes. Five minutes take about 17 s of computing. On 204 other phrases that are hard on purpose (rooms, hum, breath, wide vibrato, repeated notes) 5.4 % of the notes need a correction by hand.

Known limits: speech in a room that rings is often refused as several notes at once (letting it pass also let notes through from mixes, so the user decides, see below), long reverb, slow glides (the border comes 50 to 70 ms late), very short notes at the edge of a recording, two voices exactly an octave apart are heard as one, bass together with drums is not told as several.

`E.job(source, from, to, alone)`: alone = true means the user says it is one voice (the button in the panel, and every region whose notes are saved). What was judged as several then gets notes all the same and `job.forced` is true, for everything else nothing changes. Of 100 notes 30 (small room) to 60 (loud church) need a correction by hand, dry recordings of the same voices 0 to 7.

The Time side uses this ear too, see F.mark in flex.md. Both sides share one copy, `panel.Notes.ear()` of Flex Time, so nothing is listened to twice.

## The setting tune

`tune` (cents) says how far a whole line lies beside the pitch. A note that is 44 cents above C, sung by somebody who is always 39 flat, was meant as a C#: `E.meant` takes the tuning off before it looks for the nearest note. Notes still go to the pitch of the project. How far off a note is, everywhere in the panel: `E.beside`.

## The region

- The effect is the first of the take. Its five sliders are, in this order: shift (semitones), pitch sung (MIDI note, 0 = pass through: this alone says that a note is over. A shift that comes to 0 within a note, as with Steady, does not, else the pitch jumps there), formants (semitones), gain (dB), way back. Take envelopes move them, projects depend on this order: never change it.
- An envelope point stands at (project time - start of the region) x play rate. Envelopes know nothing about stretch markers, so `R.before` and `R.follow` write them anew in the same undo step when Flex Time moves something.
- `P_EXT:reapertino_pitch` remembers the notes and settings. Notes live in seconds of the source, so trimming, splitting and looping keep them. The key L repeats the envelopes too (`tune.loop`), REAPER repeats only the sound. When a looped region gets longer in another way, for example with the mouse, the helper does it (`tune.fill_rounds`): not as an undo step, Undo makes the region short again anyway. What stood behind the region when L was pressed waits in `P_EXT:reapertino_pitch_behind` until the loop is switched off. In a loop a note is heard from `doc.heard(note)`: the file may go on beside it.
- The envelopes reach 2 s beside the region (`BESIDE`). When it is pulled out further, `reapertino_pitch_pulled.lua` lets the ear hear the new part, a little in each round of the helper, and writes it with the notes and settings that the take remembers (`R.fill`). It knows how far the envelopes reach from the first and the last point of "pitch sung": `points_of` puts one at both ends, but not behind what the ear has heard (`doc.heard_from`, `doc.heard_to`), and `P_EXT:reapertino_pitch_ends` says that they are there. After a split too, REAPER then takes away the points beside each half. Regions that were written by an older version have no such mark and stay as they are until the panel writes them, and so do those whose envelopes somebody else has changed. This makes no undo step either. That is why `effect.set_to_rest` leaves a control alone that is at rest: REAPER makes a step "Edit FX parameter" half a second after any `TakeFX_SetParam`, and then Undo would only come back to the long region, which is filled again.
- Between two notes the correction changes once, over the glide the singer really made, not at the border of the notes. That holds also when one of the two is untouched: the glide reaches into it.
- "Way back" is written only where a changed note glides into an untouched one: a straight line to 0, which stands at 1 where the glide begins and starts up to .3 s earlier, within the changed note. Value and slope tell the effect how much time is left and how long the glide is. It spreads the missing part of a period over that time, so the periods stand on their own places when the untouched note is reached. At 0 the slider does nothing. Without that line (projects from before) it only finds back afterwards, over 30 to 60 ms.
- Drift and vibrato are told apart only between the glides. A scoop or a fall is drift, never vibrato, and a vibrato that reaches the edge of a note is continued there: else its last swing stays when it is taken out. A vibrato is at least four half swings in a row, alike in length and size (`ALIKE_LENGTH`, `ALIKE_SIZE`). What swings otherwise is a waver or an overshoot: Steady takes it out together with the drift, and so does the vibrato at 0 %.
- Steady of a note (`n.steady`, percent) counts instead of that of all notes, 0 too; nil follows all. "Leave as Sung" sets it to 0. The Correct button brings Steady 30 along unless another amount was chosen, and takes both back; the slider for Correct leaves Steady alone. `E.busy` says whether the sound of a note is changed: only those get a pitch for the effect.
- `E.points` lays as few points as possible. The lane "pitch sung" may be .15 semitones beside the curve, the effect finds the period itself. With .25 speech got worse. If the effect ever leans more on that slider, measure this again.
- The key: how often folk songs use each step of a scale (Temperley). When both halves of a line have another key, or the notes are few, none is offered.
- When somebody edits the envelopes by hand the panel says so. It compares the middle of each note only, REAPER rounds the rest a little.

## Why an effect of our own (REAPER 7.86, measured from renders)

Mean over -5, -2, +0.3, +2 and +5 semitones. Synthetic voices are compared with the exact result, real ones (1 singer, 5 speakers) with the original. None of these recordings was used while the effect was tuned: keep it like that. Rubber Band was measured on other recordings only, its real column is left out.

| | own effect | Soloist mono | Pro, formants most | Rubber Band, formants |
|---|---|---|---|---|
| synthetic: pitch, median / 95 % in cents | 0.8 / 3.5 | 2.3 / 6.4 | 2.5 / 8.8 | 1.8 / 20.8 |
| synthetic: formants, dB off | 1.0 | 2.0 | 2.7 | 4.0 |
| synthetic: spectral distance, dB | 1.6 | 2.1 | 2.8 | 3.4 |
| real: pitch, median / 95 % in cents | 2.1 / 18.8 | 3.6 / 32.3 | 6.1 / 19.6 | |
| real: colour, dB changed | 0.5 | 0.8 | 1.9 | |
| real: clarity, dB changed | 0.0 | -0.4 | 0.2 | |
| real, clarity at -2 / -5 | -0.6 / -1.8 | -0.8 / -3.1 | -0.9 / -2.2 | |
| notes after a changed one | identical | identical, up to 26 samples off | changed | changed |

The formants of the synthetic voices are poles, which is what our effect expects, so they favour it a little.

Where REAPER is better:

- Pitch of speech, measured with other recordings: Pro and Soloist mono are about as close as ours at larger shifts, sometimes closer.
- Load: Soloist mono takes less. Mono, 48 kHz, while it shifts, percent of a core at +2: ours 5.5 (measured before the changes for going down, which hardly count there), Soloist mono 4.6, Rubber Band 6.8, Pro 7.0. Going down the mixed periods add about 0.7. While there is nothing to do 0.9. (An earlier figure of 13 % counted REAPER's waiting thread twice.)

What made it clear going down: resonances 60 Hz wider (a line through few harmonics gives peaks that are too sharp, they ring beside the harmonics of the new pitch), distances from a smooth period instead of the one that happens to be there, and a mix of the two neighbouring periods. Mixing going up as well takes the breath out of a voice.

One mode only, no choice between quality and performance: leaving things out saves at most 0.7 % of a core, and as much again going down without the mixed periods, spending twice the load gains nothing that can be told apart. A JSFX cannot tell a render from playing, so a better sound for the bounce alone is not possible either.

Limits of the effect: one voice, 50 Hz and above. 60 ms of latency, made up for by REAPER. An untouched note that is joined to a changed one is the sound itself soon after the glide. Measured at 106 places of recordings that were not used while this was made: worst deviation in its first 100 ms 21 cents instead of 88 (median), 12 instead of 80 when the shift is below half a semitone, 1.6 instead of 69 behind the glide. The price is that the end of the changed note bends by 22 instead of 14 cents. Weak: shifts of 4 semitones and more within a short glide.

- A take with a pitch envelope, even at 0, is silent up to the next block of 512 samples. A step is heard 3 to 12 ms late, depending on where in the block it falls. Soloist mono keeps formants, Soloist speech does not.
- Take effects get the sound after stretch markers, fades and the volumes of region and take. `pdc_delay` is made up for completely, also when playback starts within the region. Envelopes arrive once per block, `slider_next_chg` makes them exact to the sample.
- REAPER puts a linear point where a region is split. Points of the shape "square" become a ramp there, so we write pairs of linear ones.
- Trimming by action moves the points along. Reversing does not mirror them.
- In a JSFX a slider with a name (`slider1:val=0`) cannot be read as `slider1` any more.

## Testing

- `tests/test_pitch.py` engine, `tests/test_pitch_region.py write|later` what stands in the project, `sound` renders and lets the ear hear the result, `tests/test_pitch_panel.py` the window.
- An audio accessor of a take gives the sound before its effects, one of a track plays effects but no envelopes. Only a render tells what is heard.
- REAPER keeps the peaks of a file that is overwritten. Give each render a new name.
- A panel gets the key first and reads Alt and Ctrl a round later. On a busy machine a tap of 50 ms is over by then: `Keys.press` holds longer when the load is high.
