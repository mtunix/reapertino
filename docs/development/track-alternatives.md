# Track alternatives: how they are meant to work

A track can have several alternatives. Each has regions of its own, and one of them is active: it is the one that is heard and edited.
Everything else belongs to the track and is there once: plug-ins, volume, sends, and the automation of the track. What is part of a region,
such as its take automation, its fades and its Flex markers, goes with the region.

## What Logic does

| In Logic | Here |
|---|---|
| New: an empty alternative, which is active at once. They are called A, B, C ... | the same. It takes the first free letter |
| Duplicate: a new one with copies of the regions | the same |
| Rename, Rename by Region | the same |
| Next and Previous, or a choice from the menu in the track header | the same. After the last comes the first |
| Show Inactive: the others are seen below the active one, with grey regions, and can be edited there | the same, with REAPER's lanes. Their buttons play a lane, so they do what Prelisten and Exchange do in Logic |
| Delete Inactive, Delete | the same |
| The settings of a group can make the alternatives of its tracks change together | not yet. The commands work on all selected tracks |

## Where the regions are

Two ways were compared. The first was tried in REAPER 7.86, the drawbacks of the second follow from how it works:

| | A lane of its own for each alternative | Inactive regions as text in the track |
|---|---|---|
| Without ReaPertino | the project plays the active one; REAPER's menu of the track shows the others | they are there, but nobody can get at them |
| Undo, saving, copies of the track | go along | go along |
| The tempo changes, or a section is cut out or inserted | they move with the project | they would stand in the wrong place |
| "Save project as" with its media files | their files go along | REAPER does not know that they are used: not copied, and "Clean project directory" would offer them for deletion |
| Other commands and scripts | can reach them, see below | cannot |

So each alternative is one of REAPER's fixed lanes, and its name is the name of the lane. REAPER can hide lanes that do not play ("Disable
lanes", `C_LANESCOLLAPSED` = 2): the track then looks like any other one, and most of REAPER's own actions leave the hidden regions alone.
This also keeps the promise of [ADR 1](../adr/0001-projects-stay-normal-reaper-projects.md).

The text `reapertino_alternatives` of the track (P_EXT) says that these lanes are alternatives, which one is uppermost, and what the
settings of the lanes were before. With one alternative left the track is a normal one again and the text is gone.

## Rules

1. **No region is lost.** Before anything is changed, every region of the track must have a place in the new order. Else nothing is changed.
2. **The active one is in the uppermost lane**, the others follow in a circle: A B C with B active is B C A. REAPER puts new, pasted and
   recorded regions into the uppermost lane, whatever plays.
3. **Only one plays.** When somebody has let REAPER play others, the first one that plays counts as active. The next command makes it one again.
4. **A hidden region is not there for our commands and panels** (`reapertino_hidden_regions.lua`). It is taken out of the
   selection when a command begins: REAPER's Select All selects it, and REAPER's Join would bring it into the active alternative.
5. **A region that a script makes** goes into the lowest lane at first. `put_into_active` in `reapertino_alternatives.lua` puts it where it is heard.
6. **Copies are regions of their own**: new identities, so that notes do not change in both, and groups among themselves, so that moving a
   copy does not move a hidden original.
7. **We say no** and change nothing: on a frozen track, while recording, on a track with free positioning, with lanes that are not ours, and with comp
   areas in the lanes, because these name the lanes by number. Alternatives with locked regions are not deleted.

8. **Join takes one alternative of a track.** REAPER would join the regions of all lanes that are selected into one.
9. **Show Other Regions shows the active alternative only.** REAPER would show the others too; its option "Avoid setting MIDI items on non-playing
   track lanes visible" (40903, 0x4000 of `midieditor`) keeps them out.
10. **The piano roll never stays on a hidden region** (`leave_hidden` in `reapertino_other_regions.lua`, called by the helper in every round, so
    after Undo and Redo too). REAPER would keep it, and notes would go where nobody hears them. It shows the MIDI region of the active
    alternative at the same place, else the nearest one of the track. When there is none, it closes. While the inactive ones are shown it stays.

11. **Neighbours lie in the same lane.** While the inactive ones are shown, "next region", "overlap" and "what lies there" mean the lane of the
    selected region (`neighbour_item` and `items_in_lane_of` in `reapertino_core_base.lua`). Selecting many, as Select All, takes all that is seen.
12. **Sections hold all alternatives.** Cut Section takes the time out of every lane, so Insert Section puts each region back into the
    alternative with the same name, or at the same place when it was renamed. When the track has no alternatives any more, only what was heard comes.

## What REAPER still does with hidden regions

- A region that is grouped with a hidden one moves it along.
- Its own Split, when no region is selected, cuts all tracks and lanes at the playhead. Ours does nothing then.
- Its own "Select all" and then Join puts the regions of all alternatives into one, also hidden ones. Ours joins the active one only.

## Files

| File | What |
|---|---|
| `scripts/reapertino_alternatives.lua` | reads and changes the lanes. No window, no undo steps |
| `scripts/reapertino_hidden_regions.lua` | which regions are hidden, which are heard, and which lane plays; the regions of a track and the selection without the hidden ones |
| `scripts/reapertino_core_alternatives.lua` | the commands, the menu, the texts |
| `scripts/reapertino_track_icons.lua`, `theme/rtconfig/8b-with-scripts.txt` | the letter in the track header: A to F, dots for any other name |
| `tests/test_alternatives.py` | the tests; `random` takes a thousand random steps against a model and compares every region |
