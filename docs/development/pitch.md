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
| `scripts/reapertino_pitch_ear.lua` | listens: pitch curve, voicing, loudness, notes. Knows nothing about regions |
| `scripts/reapertino_pitch_engine.lua` | notes and edits -> curves, the text a take remembers. Knows nothing about REAPER |
| `scripts/reapertino_pitch_region.lua` | which regions; reads them, writes effect, envelopes and memory; follows Flex Time |
| `scripts/reapertino_pitch_tune.lua` | Transpose and Fine Tune in the inspector use it: the sung pitch in the effect goes along, also while the panel is closed |
| `effects/reapertino_voice.jsfx` | our own pitch shifter for single voices |
| `scripts/reapertino_panel_pitch.lua` | the Pitch side of the window |
| `scripts/reapertino_panel_flex.lua` | the window itself: Time, and the switch between both |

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

Measured on made-up phrases with known notes: 98.2 % of the notes found, 97.2 % of those found are right, octave errors in 0.05 % of the time. None of 36 chords and mixes and 12 drum loops gave notes. Five minutes take about 17 s of computing.

Known limits: long reverb, slow glides (the border comes 50 to 70 ms late), very short notes at the edge of a recording, two voices exactly an octave apart are heard as one, bass together with drums is not told as several.

The Time side uses this ear too, see F.mark in flex.md. Both sides share one copy, `T.voice()`, so nothing is listened to twice.

## The setting tune

`tune` (cents) says how far a whole line lies beside the pitch. A note that is 44 cents above C, sung by somebody who is always 39 flat, was meant as a C#: `E.meant` takes the tuning off before it looks for the nearest note. Notes still go to the pitch of the project. How far off a note is, everywhere in the panel: `E.beside`.

## The region

- The effect is the first of the take. Its four sliders are, in this order: shift (semitones), pitch sung (MIDI note, 0 = pass through), formants (semitones), gain (dB). Take envelopes move them, projects depend on this order: never change it.
- An envelope point stands at (project time - start of the region) x play rate. Envelopes know nothing about stretch markers, so `R.before` and `R.follow` write them anew in the same undo step when Flex Time moves something.
- `P_EXT:reapertino_pitch` remembers the notes and settings. Notes live in seconds of the source, so trimming, splitting and looping keep them.
- Between two notes the correction changes once, over the glide the singer really made, not at the border of the notes.
- When somebody edits the envelopes by hand the panel says so. It compares the middle of each note only, REAPER rounds the rest a little.

## Why an effect of our own (REAPER 7.86, measured from renders)

Mean over -5, -2, +0.3, +2 and +5 semitones. Synthetic voices are compared with the exact result, real ones (2 singers, 2 speakers) with the original.

| | own effect | Soloist mono | Pro, formants most | Rubber Band, formants |
|---|---|---|---|---|
| synthetic: pitch, median / 95 % in cents | 0.9 / 4.0 | 2.3 / 6.4 | 2.5 / 8.8 | 1.8 / 20.8 |
| synthetic: formants, dB off | 0.8 | 2.0 | 2.7 | 4.0 |
| synthetic: spectral distance, dB | 1.6 | 2.1 | 2.8 | 3.4 |
| real: pitch, median / 95 % in cents | 1.9 / 8.8 | 3.6 / 12.9 | 5.8 / 19.9 | 4.4 / 27.8 |
| real: colour, dB changed | 0.6 | 1.0 | 1.8 | 3.3 |
| real: clarity, dB changed | -1.3 | -0.6 | -1.1 | -1.4 |
| notes after a changed one | identical | identical, up to 26 samples off | changed | changed |

The formants of the synthetic voices are poles, which is what our effect expects, so they favour it a little.

Where REAPER is better:

- Clarity when a real voice goes down: ours loses 1.9 dB at -2 and 4.0 dB at -5, Soloist mono 0.5 and 3.4. Blending neighbouring periods gained half a dB and cost more in formants, so it is not in.
- Pitch of speech, measured with 12 recordings instead of 4: Pro is up to 1 cent closer from -1 on, Soloist mono 1.7 cents at -3 and -7.
- Load: 13 % of a core for a mono voice at 48 kHz while it shifts (Pro 11, Rubber Band 10, Soloist 6), 2 % while there is nothing to do.

Limits of the effect: one voice, 50 Hz and above. An untouched note that is joined to a changed one can change in its first 40 ms or so. 60 ms of latency, made up for by REAPER.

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
