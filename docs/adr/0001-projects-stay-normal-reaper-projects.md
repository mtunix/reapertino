# Projects stay normal REAPER projects

What a panel makes is written as something REAPER knows itself: a pattern becomes MIDI notes, Flex Time becomes stretch markers, a
channel strip setting is an FX chain. What only we need, such as the pattern behind the notes, goes as a text into the region or the
track (`P_EXT`), so undo, copies and saving take it along. So a project opens and plays on a computer without ReaPertino too, and somebody
who uninstalls it keeps their music.

## Consequences

- Others can change the notes or markers behind our back. A panel has to notice that, say so, and overwrite nothing by itself.
- The names of the `P_EXT` keys are in the projects of users and cannot change any more.
- Flex Pitch is the exception: an effect of ours makes the sound, because it measured better on voices than REAPER's own pitch modes
  (`docs/development/pitch.md`). Without it the notes are heard as they were sung. Bounce Regions in Place makes the result final.
- Live Loops need an effect of ours too (`docs/development/live-loops.md`). Without it the arrangement plays as always, only the cells are not heard.
