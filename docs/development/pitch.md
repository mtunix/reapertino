# Flex Pitch: how it is meant to work

The Flex panel gets a second mode beside Time: **Pitch**. It shows the notes of a sung or played single line as bars over a piano, as in Logic, and changes them:
drag a bar to another note, pull it to perfect pitch, straighten a drift, take away or add vibrato, change gain and formants. One slider corrects all of them.

## Principles

- Simple as in Logic: open, see the notes, one slider (Pitch Correction), a scale, and handles on the note under the mouse. No settings that need explaining.
- Nothing is written before the user changes something. One change = one undo step. Everything can be taken back exactly (Remove).
- The project opens without ReaPertino and sounds the same, or as near as it can be.
- What cannot work is said in one short sentence (several notes at once, no pitch found), not done badly.
- A note keeps its natural life: transitions, vibrato and consonants stay as sung unless the user changes them. Unvoiced sound is never shifted.
- Works together with Flex Time on the same region, in any order.

## Files

| File | What |
|---|---|
| `scripts/reapertino_pitch_ear.lua` | listens: pitch curve, voicing, loudness, notes. Knows nothing about regions |
| `scripts/reapertino_pitch_engine.lua` | notes and edits -> curves; reads and writes the region; memory in the take. Knows nothing about the window |
| `effects/reapertino_voice.jsfx` | our own pitch shifter for single voices, if it proves better than what REAPER has |
| `scripts/reapertino_panel_flex.lua` | the window (Time and Pitch) |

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
