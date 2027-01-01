# Flex: how it is meant to work

The Flex panel shows the audio of the selected region with its hits, how early or late each one is, and moves them by hand or by quantise. The result is normal
REAPER stretch markers, so a project opens without this project too.

## Files

| File | What |
|---|---|
| `scripts/reapertino_flex_ear.lua` | listens: finds the hits, gives the waveform. Knows nothing about regions or markers |
| `scripts/reapertino_ear_reader.lua` | opens a source for this ear and that of Flex Pitch: its peaks, a name for its sound, clean samples of the channels that play, how loud it is around a time |
| `scripts/reapertino_flex_engine.lua` | the engine: regions, markers, the grid, the plan, writing, memory in the take. Knows nothing about the window. This file is only the list of what others may call; the work is done by its parts, see below |
| `scripts/reapertino_panel_flex.lua` | the window, drawn with `reapertino_ui.lua`. This file has the layout, the keys and what happens in each round; the rest is in its parts, see below |
| `scripts/reapertino_flex.lua`, `scripts/reapertino_flex_power.lua` | only the commands: open the panel, Flex on and off |
| `panels/parts/flex.py` | its colours and pictures, prefix `fx_` |
| `tests/test_flex_ear.py`, `tests/test_flex.py`, `tests/test_flex_panel.py` | the tests of the three |

### I want to change ...

| ... | Look here |
|---|---|
| how much Quantize leaves alone, the grid or the sound of a new region | `memory.defaults` in `reapertino_flex_memory.lua` |
| the grids in the menu | `grid.NAMES` in `reapertino_flex_grid.lua` |
| the sounds in the menu | `member.SOUNDS` in `reapertino_flex_member.lua`; what the menu says about them: `ABOUT_SOUND` in `reapertino_flex_panel_menus.lua` |
| what stands in a menu | `reapertino_flex_panel_menus.lua` |
| what a menu entry, button or key does | `commands.run` in `reapertino_flex_panel_commands.lua` |
| the keys | `key` in `reapertino_panel_flex.lua` |
| sizes in the window | "Sizes" at the top of `reapertino_panel_flex.lua` and of the part that draws the thing |
| colours and pictures | `panels/parts/flex.py`, then build |
| how sensitive the ear is | "Settings" at the top of `reapertino_flex_ear.lua` |

### Parts of the engine

`reapertino_flex_engine.lua` loads each one once with `part("grid")`; they load each other in the same way.

| `scripts/reapertino_flex_...` | What | Rules |
|---|---|---|
| `grid.lua` | the lines of the grid | |
| `maps.lua` | stretch markers as a map from places to the source | |
| `memory.lua` | the text in the take, the settings with their limits | 9 |
| `member.lua` | one region: its source, its markers, its sound | |
| `follow.lua` | finds the base again after trimming, splitting, another tempo, a change by others | 10 |
| `document.lua` | several regions that get one plan | 5, 7, 12 |
| `plan.lua` | which hit goes where | 1 to 6, 14 |
| `hand.lua` | what the user moves by hand | 3 |
| `fit.lua` | does the grid fit? Is there a feel to keep? | |
| `markers.lua` | the stretch markers for a plan | 7, 14 |
| `write.lua` | writes them and removes them, `F.apart` and `F.together` | 8, 9, 13, 15 |
| `shift.lua` | moves whole regions | |
| `sets.lua` | which regions belong together | 11, 12 |
| `players.lua` | microphones of one take, or several players? | 13, 15 |

### Parts of the window

`reapertino_panel_flex.lua` loads them in this order. Each file returns a function that gets the table `panel` (all that the parts share, `state.lua` lists it) and returns its own functions.

| `scripts/reapertino_flex_panel_...` | In the code | What |
|---|---|---|
| `state.lua` | `panel` | the table: settings, what is shown, what is going on |
| `regions.lua` | `panel.Regions` | which regions, and has anything changed about them? |
| `listen.lua` | `panel.Listen` | reads them, listens to them, makes the plan |
| `changes.lua` | `panel.Changes` | from the first move of the mouse to the undo step |
| `view.lua` | `panel.Timeline` | the time line: zoom, scrolling, what is where |
| `commands.lua` | `panel.Commands` | what menus, buttons and keys do |
| `notes.lua` | `panel.Notes` | "Set Hits Where Notes Begin": asks the ear for notes |
| `widgets.lua` | `panel.Widgets` | buttons, sliders, colours, words |
| `menus.lua` | `panel.Menus` | what stands in the menus |
| `waveform.lua` | `panel.Waveform` | draws the waveforms |
| `picture.lua` | `panel.Picture` | draws ruler, waveforms, grid, lines and numbers |
| `timing.lua` | `panel.Timing` | the small picture in the settings |
| `hint.lua` | `panel.Hint` | the line below it: what would fit better |
| `bar.lua` | `panel.Bar` | the bar at the top |
| `settings.lua` | `panel.Settings` | the settings at the left |
| `overlay.lua` | `panel.Overlay` | what lies over the picture, and the playhead |
| `mouse.lua` | `panel.Mouse` | the mouse on the ruler and the lanes |
| `modes.lua` | `panel.Modes` | the switch Time / Pitch, and what Flex Pitch gets from here (`modes.shared`, listed at its top) |

The other side of the window, Pitch, is `reapertino_panel_pitch.lua` with parts of its own, see [pitch.md](pitch.md). It is loaded when it is opened for the first time.

What happens when a slider is dragged: `Settings` sees the mouse, `Changes.begin` remembers the settings, `Changes.preview` changes the document and makes a new plan, everything draws that plan. When the button goes up, `Changes.commit` writes the stretch markers of all regions as one undo step. Escape is `Changes.cancel`.

## Facts about REAPER 7.86 (measured, not from the documentation)

- A stretch marker is `pos < src`. `pos` = seconds from the start of the region **times the play rate** of the take. `src` = seconds in the source, start offset included.
- Between two markers the sound is stretched evenly. **Outside the outermost markers it runs at 1:1, hung on the nearest marker**, so one marker alone moves the whole region. Both edges of the region therefore need a marker of their own.
- With markers `D_STARTOFFS` does not matter any more, only without them.
- Trimming the left edge keeps the markers and shifts every `pos` by the same amount (they may be negative). A split gives both halves all markers. Changing the length by rate leaves `pos` and `src` as they are.
- A second marker at the same `pos` is refused (-1). Setting an index does not sort. So: write = delete all, then add in order.
- Writing 500 markers takes 0.1 ms.
- A slope (`GetTakeStretchMarkerSlope`) bends the segment: rate from `mean*(1-s)` to `mean*(1+s)`. Slopes of the base are kept, ours are 0.
- A stretched piece, or a take with another play rate, is up to about 1 % beside the line between two markers. At a play rate other than 1 every hit therefore gets a marker.
- REAPER cross-fades at each marker (`F_STRETCHFADESIZE`, 2.5 ms): an attack right before a piece at half length is heard 2.3 ms late.
- A tempo change scales `pos` of a region that follows the beats and leaves the rate alone. An edge without a marker (after a split or a trim) gets one then, on the line between its neighbours; it stays when the tempo goes back.
- A tempo change inside of the region leaves every marker on its beat, in between it stays a straight line. A region without markers only gets another rate. With auto-stretch (`C_AUTOSTRETCH`) there is a marker at the tempo change as well, and the last marker is there twice. Between two of our markers it divides evenly by time, or by quarters when there was a tempo change at that place before.
- Locking: `GetToggleCommandState` of 1135 (locking on), 40576 (whole regions), 41854 (stretch markers). A script may write all the same, so it has to ask.
- Freezing puts the regions of the track, with their memory, as plain text into the state chunk of the track; what is seen is a new, locked region.
- `GetProjectStateChangeCount` counts undo steps and selections, not what a script changes without an undo step.
- `I_STRETCHFLAGS & 7`: 0 what the project says (balanced), 1 balanced, 2 tonal, 4 transient, 5 no pre-echo reduction. See "Sounds".
- A bent piece (slope) is played about 33 ms behind its bend, in every mode: a slope of .3 is 20 ms beside its end, whatever the length. Straight pieces are exact in mode 5 and up to 1 % beside in mode 0.
- When the last marker is there twice, pulling out the edge makes one whose source is no number (nan).
- Undo needs `undomaxmem` above 0: `lab()` switches it off, `installed()` does not.
- `CreateTakeAudioAccessor` gives the sound after stretching, right to about 1 ms. That is how tests hear what a user would hear.
- `PCM_Source_GetPeaks` with the sample rate as the peak rate gives the samples themselves (first block of the buffer: maxima). 3 minutes stereo in 0.12 s. 2000 FFTs of 1024 (`reaper.array.fft_real`) in 0.012 s.
- A reversed region has a source of the type SECTION.

## Words

- **hit**: an onset the ear found, a time in the source and a strength 0..1.
- **base**: where things sound without us: the markers that were in the take before Flex touched it, or none.
- **point**: a hit (or a place set by hand) with `t0`, its project time in the base, and `t1`, its project time in the plan.
- **member**: one region. Several together (drums with many microphones) all get the same warp in project time, so they stay in phase.
- **set**: the members that are flexed together. Its span goes from the earliest beginning to the latest end.
- **cut**: an edge of a region that lies inside of what was flexed together: after a split or a trim, or when one member is read alone.
- **pin**: where an edge was before the region was pulled out. It keeps the sound around it and is no point.
- **line**: a line of the grid. The **goal** of a point is its line, or with `feel` a place beside it.
- **document** (`doc`): what `F.read` gives: a set with its settings, its base and what was done by hand.
- **plan**: all points in order, with the edges of the set. `t0 -> t1`, in between evenly. The markers of a member are its base sent through the plan.

## The ear

    local ear = dofile(HERE .. "reapertino_flex_ear.lua")
    local job = ear.job(source[, from, to[, channels]])   -- channels: a list of one or two, nil = all; from the memory when this source was heard already (file name, size, section)
    job:step(0.008)                           -- works for about that many seconds; true when all is done
    job.done, job.progress (0..1), job.fault  -- fault: text when the source cannot be read (offline, empty)
    job.hits                                  -- {{s = seconds in the source, v = strength 0..1, l = loudness in dB against the loudest of the seconds around, nil when very weak}, ...} in order, all candidates
    ear.pick(job.hits, sense)                 -- sense 0..100 (50 = default): the ones that count, a new list
    ear.merge({hits, hits, ...})              -- several members, times already on one time line: hits closer than 12 ms become one, the loudest within its own microphone gives the place (l, without it v), v = the strongest
    ear.wave(source, from, to, n[, channels]) -- n columns between two source times: two plain Lua lists, maxima and minima over all channels (a sum would hide sides that cancel out), not to be changed; quick enough for each frame while zooming, with a small memory. A third value: false while REAPER still makes the peaks, ask again then

`s` is where the attack begins, not where it is loudest: a marker there keeps the attack whole. Where a quiet hit is followed by one at least 12 dB louder within 18 ms (hat before a snare), the loud one gives the place. Samples that are no numbers or huge count as silence.

Two microphones may lie in one stereo file, and a region plays one side of it (REAPER's channel mode). `maps.channels_of(take)` tells which channels a region plays. The ear, the waveform and the sorting by players must all be given them: with all channels, such a region would get the hits of the other microphone too, and two players in one file would look like one.

A line that goes from note to note without a break gets louder nowhere, so this ear hears one hit. On demand (Functions > Set Hits Where Notes Begin) the panel asks `reapertino_pitch_ear.lua` and gives the beginnings of the notes to `F.mark`: points of their own without a place, so they are quantized like hits. Never by itself: the timing of a finished project must not change.

Known limits: bowed and sung starts are 3 to 16 ms uncertain, tremolo gives false hits, and some basses with much finger noise do not get tighter.

## The engine

    local F = dofile(HERE .. "reapertino_flex_engine.lua")
    local sets, why = F.sets(items)           -- which of the regions belong together: a list of lists of items, in the order of the selection. why: the first one left out
    sets[i].added                             -- the items that came in by themselves, because they were flexed together with a selected one. sets[i].frozen: one more is on a frozen track
    local parts, far = F.parts(sets[i], lists, .02)      -- after listening: the microphones of one take, or several players? lists[k] = the hits of region k (F.hits). A list of sets, see rule 13
      -- works about that many seconds; nil and how far it is (0 to 1): ask again with the same set and lists. Without seconds it stays until it knows. Without hits ({}): only what is certain
    parts[1].maybe                            -- a list of sets or nil: they stay together, but these could be players of their own, for F.apart when the user wants it
    F.apart(groups, lists), F.together(items) -- what the user says about it, stronger than the hits
    local doc, why = F.read(sets[i])          -- or any list of items. nil and a sentence when it cannot be (MIDI, empty, no source)
    doc.members = {{it, tk, src, pos, len, rate, base = {{p, s, k}, ...}, added}, ...}          -- in the order of the items
    doc.lead                                  -- the member that was selected first, with its own pos and len
    doc.pos, doc.stop                         -- project times: the span of all members. The document is the same whichever one leads
    doc.set = {on, quantize, grid, swing, strength, leave, sense, sound, feel}      -- see below
    doc.hand = {{t = , to = , gone = , own = }, ...}                          -- what was done by hand; t = base time from doc.pos in seconds
    doc.foreign                               -- true when somebody else changed the markers: they are the base now, quantise is off
    F.src(member, t0)                         -- project time in the base -> seconds in the source
    F.base(member, s)                         -- back
    F.plan(doc, hits)                         -- hits = {{t = project time in the base, v = strength, l = loudness or nil}}, already picked and merged. Writes nothing, quick
      -> {points = {{t0, t1, v, w, grid, off, left, how, key, goal, off_line, left_line, second}, ...}, edges = {t0a, t1a, t0b, t1b}, stats = {n, before, after, moved}}
      -- grid: the nearest line; goal: where it should go, the same or with `feel` a little beside it; off: ms late (+) or early (-) of the goal before; left: the same after;
      -- off_line, left_line: the same two to the line; second: a louder hit has the line, this one goes with it (not in stats, and nothing to warn about); how: "hand", "quantise", "near" (within `leave`), "with" (a neighbour took the line), "free"; w: how much it counts, 0..1
    F.forth(plan, t0), F.back(plan, t1)       -- project time through the plan and back
    F.ratio(plan, i)                          -- stretch of the segment after point i (0 = from the edge): new length / old length
    F.move(doc, plan, i, t1), F.free(doc, plan, i), F.add(doc, plan, t1), F.remove(doc, plan, i)      -- change doc.hand only
    F.twice(doc, plan, i)                     -- would the attack at the end of piece i be heard twice? Only at another speed, see Sounds
    F.feel(doc, plan) -> {steps, ms} or nil   -- is something played late or early on purpose? See "Keep the feel"
    F.fit(doc, plan) -> {n, fit, better, shift, loose}      -- does the grid fit the hits as they were played? See "Does the grid fit?"
    F.shift(items, ms) -> ok, why             -- moves all these regions together by -ms, for fit.shift. Undo flags -1. Read again afterwards, and with Quantize on plan and write in the same step
    F.write(doc, plan) -> ok, why             -- markers and memory of all members. The caller makes the undo step
    F.clear(doc)                              -- everything back as it was before Flex ever touched it, see rule 10
    F.grid_lines(set, from, to)               -- {{t, level}, ...} level 1 bar, 2 beat, 3 division
    F.hits(doc, member, job.hits)             -- what the ear found -> project times in the base, with the repeats of a loop: {t, v, l}. `ear.merge` works with {s, v, l}
    F.same(doc, plan)                         -- false: the regions do not sound like the plan, for example after a quantised region was moved
    F.blocked(doc)                            -- why nothing can be written (locked, frozen, locked in the settings of REAPER), or nil
    F.defaults(), F.can_swing(grid), F.GRIDS, F.SOUNDS

`doc.skipped`: regions left out (MIDI, empty). `doc.added`: how many came in by themselves. `doc.mixed`: members with different settings. `F.move` returns where the point really got. After a change by hand make the plan again and find the point by its `key`: its number may be another one. After Undo read again.

    U.change("Flex: ...", function() local ok, why = F.write(doc, plan) ... return ok end, 4)          -- ok = false: no undo step, `why` says the reason if there is one

Settings: `on` (false: the base sounds, the settings stay), `quantize` (false: only what was done by hand), `grid` ("1/4", "1/8", "1/16", "1/32", with "T" for triplets, "1/16D" dotted),
`swing` 50..75 (only for straight 1/8 and 1/16), `strength` 0..100, `leave` 0..60 ms (a hit that close to its goal stays where it is; 5 unless the region remembers another value), `feel` (false: hits go to the line, true: to the line plus the usual offset of their step), `sense` 0..100, `sound` ("precise", "default", "balanced", "tonal", "rhythmic" -> I_STRETCHFLAGS).

Rules:

1. The plan is always made from the base, never from the last result: moving a slider twice is the same as moving it once.
2. Points stay in order, at least 10 ms apart (also from the edges), no segment is squeezed below 1/4 or pulled beyond 4 times (between two hits; the part that is really stretched may be a third more, see rule 14). When that would happen the point moves only as far as it may.
3. A point placed by hand stays where the hand put it, whatever quantise does.
4. A hit that stays is held as well, so that its neighbours cannot drag it along.
5. The outer edges of the set do not move. A cut edge keeps its sound, so its `t0` and `t1` differ and both halves still fit. A region that is pulled out or pushed in sounds as before where it was: the old edge stays as a pin, which only the hand can push away, or a new hit behind it that wants to a line there. New hits that come to light are planned like all others, so quantise asks for them (`F.same` is false then, and rightly).
6. Of two hits that want the same line the louder one gets it, each as loud as it is within its own microphone (`l`): a kick wins over a hi-hat that is nearer. At the same loudness, or without one, the stronger, then the nearer one. The other keeps its distance to it (a flam stays a flam).
7. All members get the same warp in project time, over the whole span. The edge of a member inside of the span is not held: the region keeps its place, its sound goes on with the others. It gets the markers beyond its edges too, as far as its file goes: pulled out later, it is in phase already.
8. Nothing is written before the user changes something.
9. Memory: `P_EXT:reapertino_flex` of each take, a text with a version number: settings, hand, base, the markers we wrote, edges, pins, the tempo under the region, the hits of the whole set, the numbers of the region and its track, the stretch mode before Flex and the one of Flex, and an id that all regions flexed in one step share. So each one alone gives its own part back: ungrouped, copied elsewhere, after the first one was deleted.
10. What is an outside change (`foreign`)? Only what is heard: when the markers in the region do something else than ours, shifted (trimmed, split), scaled (another tempo) or each on its beat (the tempo changes inside). Markers that change nothing do not count. When one member is foreign, the markers of all of them become the base, so that they stay in phase. **The original stays in the memory beside the new base, and `F.clear` brings back the original**, however often others changed the markers in between: "Remove Flex" means as it was before Flex. One exception: when none of the markers of Flex that moved something is left, there is nothing of Flex to remove, and the region stays as somebody made it. Reversing is recognised, and the original comes back reversed. The same goes for the stretch mode: one that somebody chose after Flex is his and stays. Own markers without edges get the edges REAPER would give them under another tempo. What comes to light beyond our outermost markers when a region is pulled out was never ours, whatever REAPER puts there.
11. Which regions belong together (`F.sets`): those of different tracks that sound together for more than 0.1 s or for half of the shorter one, and so on through others. Neighbours on one track never do, whatever their crossfade.
12. When one of them is selected, those that were flexed together with it (same id, other tracks, overlap as in 11) come in by themselves, or it would leave them behind. The two halves of a split set are sets of their own, and so are copies, also those at the same place on another track: of two regions that come from the same one and sound at the same time, the one with the old number and track is the region, the other a copy. Several copied together form a set; when the original is gone, a copy takes its place. A companion that
    - was moved against the others by more than 0.1 s, or is without any marker of Flex that moved something, or lies on another take now: is a region of its own and stays out;
    - was moved by less: comes in, `F.same` tells that it is beside the others;
    - was changed by somebody else (foreign): comes in, and the whole set begins from what is heard now, still in phase;
    - is locked or on a frozen track: comes in, or is known by `frozen`, and `F.blocked` gives a sentence. Nothing is written, or it would fall out of phase silently;
    - was deleted: is not missed, its hits are still known. A frozen copy of a region that is here does not count as `frozen`.
13. Together does not mean one take: drums, bass and piano sound at the same time as well. `F.sets` only sees the regions; `F.parts` hears. **Flex never takes a drum kit apart by itself**: one microphone moved against the others damages the sound of all, and nobody sees where it comes from. In this order:
    - What the user said. Then what was flexed together (one id: together, two ids: apart, or the work of the hand on one of them would be lost). Then a group in REAPER.
    - The lag between their hits. Two microphones of one take hear the same hits with a lag that is always the same: of the common hits (25 ms, at least 12 of them) 38 to 100 % lie within 3 ms, 20 to 33 % for two players. Above .27 + 1.15 / sqrt(n) means one take, below .28 two players, between them and with fewer hits: together. But this alone tears kits apart: a gated kick and the overhead share only the moments where the hi-hat sounds too, and that is the lag between a foot and a hand.
    - So where the lag says two players, the recordings are compared: does one hear the other? Phase correlation (60 to 3500 Hz) of up to 20 loud seconds, the highest peak within 25 ms (within 50 ms for a room microphone, a little stricter) over the noise around it. Two open microphones of a kit: 10 and more; players: under 8 for 99 of 100. Whoever hears the other moves with it, also through a third one: kick, overhead and snare are one kit.
    - And even then they are only taken apart when one of the two is surely no drum: it plays notes. Three things say so together. **It rings on**: 80 to 160 ms after a loud hit a microphone of a kit has lost nearly 7 dB or more between 150 and 1500 Hz, a bass, keys or strings less than 3.5 (a full mix 4.3); what counts is the quarter of the hits that dies away most, so ringing toms and crashes do not matter. That alone is not enough, a long 808 kick or a room microphone behind a hard compressor ring on as well. **What rings is a tone**: of the spectrum from 20 to 140 ms after the hit (each line to the power of .6, so that a dark room does not look like one) the 8 strongest lines hold .51 and more for a bass, keys or strings, .35 at the most for a crushed room, kit or snare, .45 for a bus of crushed toms; the limit is .48, and white noise 30 dB below a bass takes .05 at the most. **It is not always the same one**: at least a quarter of the hits plays another note than the most frequent one, 42 to 75 % for players, up to 6 % for an 808. The crossfade of rule 15 asks for the first one only.
    - In all other cases they stay together, and `maybe` names the groups.
    - Measured on 60 human performances through a sampled kit, each in 14 choices of microphones (natural, gated or replaced kick, room 30 ms late), whole and in four parts, and on 44 other kits, whole and in parts: 4376 cases, none taken apart (763 with `maybe`, all with gated tracks). And 112 performances in 22 harder choices, whole and in two parts: a long 808 or another sample in place of the kick, a room, overheads or the whole kit behind a compressor, reverb on the snare, a late room: 7392 cases, none taken apart (with the first of the three signs alone at least 146 were, all with the 808 or the crushed room). Two players: 37 of 65 pairs are taken apart by themselves, five more come as `maybe`. Those that stay together: the same samples in both, a soft string pad (under 12 common hits), piano with electric piano, a mix that has the other one in it.
    - Two dry, programmed parts whose sounds are clean pulses can look as if one heard the other: together.
    - A stem and its bounce, a click and programmed drums, a unison as tight as 1.5 ms: together, and one map is right for both. A doubled guitar (8 ms), a unison to 4 ms: apart. A player and his click: `maybe`.
    - `F.apart{a, {b, c}}`: each entry is a player of his own, `F.together{a, b}`: one take. Kept in `P_EXT:reapertino_flex_take` of the region, also after Remove Flex. Regions that were flexed as one sound the same right after `F.apart`; each group has its own memory from then on (settings, its own edges, and with `lists` only the hand's work at its own hits). `F.same` may be false then: plan and write each group in the same undo step. Copies keep the word.
    - Comparing takes about 10 ms for each pair of which the lag says two, at most four pairs between two groups: 0.1 to 0.8 s for a song with 2 to 8 regions, 2.4 s for 48 regions with 1500 hits each. So ask in slices; with .02 most take 20 to 40 ms. REAPER fills no array for a call out of a coroutine, so the coroutine hands such calls out to `F.parts`. While nothing changed the very same list comes back.
14. An attack is never stretched. For 40 ms behind every hit the sound runs at its own speed, only the rest of the piece is stretched, so most hits have two markers: the hit, and 40 ms later. Less where the piece is short: the rest is not squeezed to under .6 or pulled over 1.33 times what the whole piece is. A piece pulled so far that the rest is more than 1.9 times as long keeps 12 ms before the next attack as well. The lengths are remembered in quarters, so another tempo gives the same plan. Regions with a play rate other than 1, and those flexed before this was there, are as they were.

`F.sets` may be asked all the time: while nothing changed it returns the very same table (`sets == last`), in some microseconds. 20 of 1000 regions are found in about 6 ms. With 1500 hits and four regions (3000 markers each) a write takes 0.1 s and reading 0.06 s; 500 points are planned in under 3 ms.

15. A held sound (rule 13 says how it is known) gets a crossfade of 25 ms at its markers (`F_STRETCHFADESIZE`) instead of the 2.5 ms of REAPER: between the two markers of an attack the pitch of a held note wobbles for a moment. Decided once for a set, at the first write that moves something, and kept in the memory (`ring`); asked again only when other regions join. All regions that can be told must hold their notes, so a kit never counts, nor a kit with a bass that is flexed as one. The old value comes back with Remove Flex, and while nothing is moved; one that somebody chooses after Flex stays.

### Sounds

A region that Flex touches for the first time and whose stretch mode nobody has chosen gets "precise" (no pre-echo reduction); a mode that somebody has chosen stays, and `F.clear` gives back what was there. A region that somebody has bent (slopes) before keeps the sound of REAPER: in "precise" its hits were up to 5.6 ms beside their markers, in "default" below 1 ms. So does one that is played slower than at 3/4 of its speed. In "precise" and "tonal" REAPER plays an attack twice when the piece before it is more than 2.1 times as long (the play rate and a later tempo count too), first 8 to 16 ms too early. 10 ms at their own speed before the attack cure that, up to 6 times as long, so rule 14 leaves it only in regions with another play rate or a slower tempo later: `F.twice` says where, and the sound "default" helps. Measured on renders of takes quantised to 1/16, difference to the original in dB, smaller is better: the first 40 ms of each hit in three bands / the spectrum all along.

| | precise 5 | default 0 = balanced 1 | tonal 2 | rhythmic 4 |
|---|---|---|---|---|
| kick, own microphone | **2.4** / **1.8** | 3.1 / 2.4 | 4.1 / 2.0 | 4.5 / 4.2 |
| snare, own microphone | **1.8** | 2.2 | 3.6 | 3.8 |
| hi-hat, overhead | **3.2** / **2.7** | 3.2 / 3.3 | 3.9 / 2.8 | 4.1 / 5.3 |
| bass | **3.0** / **1.9** | 3.2 / 2.6 | 4.3 / 1.9 | 4.7 / 4.3 |
| Rhodes | **2.3** / **1.0** | 2.6 / 1.6 | 4.4 / 1.2 | 3.1 / 2.0 |
| piano | **3.4** / **1.4** | 3.7 / 1.8 | 4.3 / 1.5 | 4.3 / 2.6 |
| voice | **4.0** / **2.6** | 4.2 / 3.4 | 4.3 / 2.7 | 5.0 / 6.1 |
| whole song | **3.2** / **2.6** | 3.3 / 3.4 | 3.7 / 2.6 | 4.2 / 5.9 |

(The second number of a drum is that of its track.) Kick and overhead added up, change of the third-octave bands: 1.5, 1.7, 2.0, 2.1 dB. Kicks heard 1 ms or more beside their place, of 24, in the same order: 2, 6, 17, 14. "Rhythmic" is the worst one for drums, whatever its name says.

That was with one marker per hit. What rule 14 changes, in "precise", three takes of drums with two microphones for the kick and the snare each:

| | kick, first 40 ms | snare | microphones more than 0.5 ms apart | at most |
|---|---|---|---|---|
| one marker per hit | 2.2 to 2.6 dB | 1.7 to 2.3 dB | 58 of 320 hits | 6.4 ms |
| 40 ms behind each hit at its own speed | **0.9 to 1.1** | **0.6 to 0.7** | **2 of 320** | 2.4 ms |

REAPER stretches each region alone, probably each at the places that suit its own sound best: two microphones of one drum drifted apart although their markers are the same. The spectrum all along is the same to 0.1 dB. 15 or 25 ms gain less, 60 ms a little more, but leave short pieces too little room. A marker only a little before the attack gains almost nothing.

Held notes, quantised to 1/16: notes whose pitch is more than 20 cents off within 160 ms after the attack, and the first 40 ms in three bands. The second column of numbers is what a held sound gets.

| | two markers, 2.5 ms | two markers, 25 ms | one marker, 2.5 ms | one marker, 25 ms |
|---|---|---|---|---|
| piano, 64 notes | 31, 0.4 dB | **11, 0.7 dB** | 7, 0.8 dB | 5, 0.8 dB |
| Rhodes, 63 | 17, 0.6 dB | **3, 0.9 dB** | 1, 0.9 dB | 6, 0.8 dB |
| bass, 56 | 27, 1.1 dB | **10, 1.2 dB** | 11, 1.5 dB | 4, 1.5 dB |
| short bass notes, 84 | 27, 0.6 dB | **6, 0.8 dB** | 12, 1.2 dB | 6, 1.2 dB |

15 ms help half as much, 40 ms blur the attack. One marker per hit is as good for the pitch, but the attack of a bass gets worse, and the plan would be another one than for drums.

### Does the grid fit?

`fit` = the mean distance of the hits to their lines, divided by what chance would give: 0 all on the lines, 1 like chance. Measured on the places as played, so strength, leave and quantise do not matter. A finer grid is nearer to everything, but by chance as well, so it gains nothing by that. `fit` is nil below 8 hits. A softer hit within 35 ms of a louder one belongs to it and does not count (`n` neither), whatever the grid: `second` would not do, beside 1/4 most sixteenths are second.
`better` = {grid, swing, fit} only when the grid does not fit (above .3) and another one is clearly better: half of the number, and the hits really lie nearer to its lines (or the present one is no better than chance, which happens with a very fine grid). A swing near two thirds is told as triplets. Takes that are merely loose by 20 ms never get another grid, as long as 20 ms are less than a quarter of the step.
What all hits have in common is taken out first (at most 50 ms): real drummers are often 10 to 30 ms late or early as a whole, and that is no wrong grid. `shift` says how many ms, when it is 8 or more, far beyond chance, and there in each quarter of the take; more than 0 is late. `F.shift` moves the regions by that, with REAPER's own nudge, so automation follows or stays as chosen there. It refuses when a region that is not among them touches or crosses one of them (`F.beside`): there would be a gap or a broken crossfade. The panel hands it the shown set and all selected ones that touch it (`touching_sets` in `reapertino_flex_panel_commands.lua`).
`loose`: the grid does not fit (above .6), no other one does either, but the hits do gather around its lines, only widely. So "no grid" is true only without `better` and without `loose`. Of 226 straight takes by real drummers (Groove MIDI Dataset, only for measuring) 113 were told "no grid" before, now 12; 40 are loose, 11 get another grid, and those are shuffles and triplets.
Examples at 1/16: rock .16, bass .22, Rhodes .26, funk .38 (better 1/16 with 62 %: .11), shuffle .46 (better 1/8T: .14), whole song .81, voice .93. Below 4 ms for 500 hits, also when all other grids have to be tried; asked again with the same hits it is only looked up.

### Keep the feel

A snare that is always 12 ms behind the kick is no mistake. With `feel` the goal of a hit is not the line but the usual place of its step. That is what all have in common (in a take of more than 32 bars that of 16 bars to each side, so a drifting take is still pulled straight), and for 2 and 4 what sets them apart from the others. 2 and 4 are one habit: how far is each of them beside the median of the eighths (or triplets) within two beats around it? The sixteenths between do not count, they are often swung. It is a habit from 12 of them on, when the median is 8 to 40 ms, 75 % lie on the same side, and it is far beyond chance; how loose the take is does not matter. In 2/4, 6/8 and 12/8 every second beat, in 3/4 none. A single other step only counts when half of all hits are within 4 ms of the usual place of theirs: then it can only be meant. Several instruments on one step: the one that has the line decides (rule 6), the others go with it. Grid lines and Snap stay at the real grid.

| snare behind the kick, ms | played | feel off | feel on | spread of the kick on |
|---|---|---|---|---|
| 96 bpm | 12.2 | 0.3 | 12.7 | 6.7 > 2.8 |
| 70 bpm | 13.9 | -0.2 | 14.9 | 8.7 > 3.4 |
| 170 bpm | 10.3 | 1.5 | 8.9 | 5.2 > 3.4 |
| 84 bpm | 15.0 | 2.0 | 13.8 | 6.3 > 1.4 |

Straight takes come out as without it. `F.feel` says whether there is one worth keeping: `steps` = {{step (1 = the beginning of the bar), ms, n}, ...}, `ms` = the largest. Only when the grid fits, from 24 hits on. It names exactly the four takes above, none of the others, and 3 of 3000 random ones (loose, with outliers, drifting, wandering, late as a whole). Of 330 real performances 15 get an offer, always for 2 and 4, no longer for single sixteenths.
What it cannot see: a snare less than 12 ms behind a hi-hat is one hit for the ear, with the time of the hi-hat. Both move together, so the snare stays behind it anyway, but there is no offer: 14 real takes have a snare that lies back by 8 ms or more, 5 of them get one.

### Known limits

- Trimmed or split, and a tempo marker inside of the region: Remove Flex must know what came first, because REAPER gives a region without markers one speed for all of it. A marker that REAPER puts at a new end tells. At a new beginning, where the tempo does not change inside of what is left, and when the cut lies exactly on a marker of ours, there is no trace: it is taken as trimmed first. Was the tempo first, the speed is that of the piece and not that of the whole, some percent beside a region that never was flexed. The same when it was trimmed between two tempo changes and has markers of its own.
- A hand drum, a second drummer or plucked strings beside a kit die away like drums: `F.parts` only says `maybe`, the user decides. The same for a bass that plays one note only, for one with less than 12 loud notes that have 165 ms of room behind them, and for a full mix: nothing tells them from an 808, a few strokes or a crushed kit.
- An 808 that plays a melody may count as a bass for `F.parts`: another player beside the rest of the kit.
- A full mix with drums in it counts as held when it rings on. Its kicks lose 0.2 dB more of their attack, its notes are cleaner by half.
- Nothing says that the hits of a full mix or of soft strings are less sure: how sudden their onsets are does not tell them from a piano, a bass or a kick (strings .28, piano .30, mix .53, kicks from .46).

- Own markers (or markers that REAPER made from a tempo change before Flex) and a tempo change inside of the region: after the change `F.same` may be false though nobody did anything. No attack moves by more than 0.6 ms when it is written. "Flex off" is up to 2.4 ms beside a region that never was flexed there, Remove Flex is exact.
- Cut on both sides, a tempo change inside, and a last piece of under 70 ms: `F.same` is false in about one of 350 random sets. In the case looked at, writing it again moved the tail of one hit by 2 ms.
- With auto-stretch: cut in front of its last own marker, another tempo, pulled out behind it: what comes to light there is up to 20 ms beside a region that never was flexed. REAPER moves the marker it had put at the cut along with the edge there, and leaves no trace of the cut in ours.
- A loop with its own speed and two tempo changes that is then slipped or gets another speed: `F.same` may be false, writing it changes the sound by up to 3 ms.
- A region alone does not call others by `F.together`: that needs one write with all of them selected.
