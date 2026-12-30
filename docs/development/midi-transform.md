# MIDI Transform: how it is meant to work

The panel MIDI Transform changes many notes at once by a rule: which notes (the **conditions**) and what happens to them (the **operations**).
In Logic it is a window of its own; here it is a panel that floats at first.

## Files

| File | What |
|---|---|
| `scripts/reapertino_transform_sets.lua` | the conditions and operations there are, their limits, the presets, a set as text. Knows nothing about notes or windows |
| `scripts/reapertino_transform_engine.lua` | the engine: which notes count, the plan, writing it. Knows nothing about the window |
| `scripts/reapertino_panel_transform.lua` | the panel, drawn with `reapertino_ui.lua` |
| `tests/test_transform.py` | the tests of all three |

Reading and writing the events is the work of the List Editors' `reapertino_list_data_events.lua`: only what is edited moves, all other events
keep their bytes and their order. The steps of a grid come from `reapertino_region_quantize.lua`.

## Which notes

1. The notes of the active takes of the selected MIDI regions, or of the regions that can be edited in the open piano roll. The panel shows
   which of the two, and the user can switch. Opened with a key of the piano roll it begins with that, else with the regions.
2. Only notes. Controllers, pitch bend, texts and all others stay as they are, byte for byte. Only their selection goes, as with every new selection.
3. Only notes that the region plays: what lies outside of its edges is neither selected nor changed.
4. Locked regions are left out, and the panel says so.
5. Regions that share their notes (pooled) count once. A position condition is met when the note is played there in any of the selected ones.
6. The same goes for the rounds of a loop: a note is taken when it plays in the range in any round, and its place is then the first such one.

## Conditions

All conditions have to be met. Each column has one of: All, =, Unequal, <=, >=, Inside, Outside.

- Position: a place in the project (bar, beat, division, tick). Inside: from the first place up to, but not including, the second.
- Channel (1 to 16), pitch, velocity, length: both ends of Inside belong to it.
- Lengths are musical, in the bars and beats at the start of the project, whatever the play rate of the region.

## Operations

| Operation | What it does | Columns |
|---|---|---|
| Thru | nothing | all |
| Fix | the value itself | channel, pitch, velocity, length |
| Add, Sub | adds, subtracts | all |
| Mul, Div | multiplies, divides. Positions count from the start of the range, without one from the start of the region | position, velocity, length |
| Scale | multiplies, then adds | velocity |
| Min, Max | not below, not above the value | pitch, velocity, length |
| Range | both together | pitch, velocity, length |
| Flip | mirrors at the value | position, pitch, velocity |
| Reverse | the last note comes first: each note is mirrored with its length in the range, without one in the region | position |
| Random | any value between the two | pitch, velocity, length |
| +-Random | goes up or down by at most the value | position, pitch, velocity, length |
| Crescendo | a straight line from the first value to the second over the range, without one from the first to the last note | pitch, velocity |
| Quantize | to the nearest step of the grid, counted from the bar. A length becomes a multiple of the step, at least one | position, length |

The range is that of the condition "Position: Inside".

Limits:

- Channel, pitch and velocity stop at their lowest and highest value, a length at one tick and at the end of the source.
- A note whose new place would be outside of the region stays where it is, and the panel says how many. Only +-Random stops at the edge instead.
- In a loop a note that leaves its round comes into the next one.
- Mul and Div never lose notes: when the source gets too short for them, it grows by its own length, as often as needed, so a loop stays in step.
  The region keeps its place and length, and the panel says how many notes now lie behind its end.
- Notes of one pitch do not overlap in REAPER: the first one ends where the next one begins, as in the List Editors.

## The three buttons

- **Select Only** selects the notes that meet the conditions, and no others.
- **Operate Only** changes the notes that are selected already. The conditions choose nothing, only their range still counts.
- **Select and Operate** does both.

Each one is exactly one undo step, or none when nothing changes. The numbers above the buttons are those of the real plan: the same random
numbers are used when a button is pressed, and only then new ones are drawn.

## Presets

As in Logic, except: *Exponential Velocity* and *Scale 14 Bit PitchBd* are missing (the shape of the first is not documented, the second is not
about notes). *Exact Quantize* is our own. A preset with a range begins with the locators, without them with the selected regions.

A set of one's own is saved in the project, also as in Logic.

## The window

It floats at first and keeps the keyboard after a click, unlike a docked panel: some window managers (i3) go on sending the keys to the window
that was clicked, and REAPER then takes `Ctrl+9` for another command. So the panel hands all keys on itself. Delete and Backspace go nowhere,
they would hit the regions.

The set that was there last stays until REAPER quits. In another project only its preset stays, because its places belong to the project.

## Not there

Other events than notes, the modes that delete or copy events, the map, the exchange of columns, Rel.Cres, Expon.
