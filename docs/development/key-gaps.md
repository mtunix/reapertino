# Key commands of Logic that do nothing

`keymap/logic-keys.tsv` has the key commands of Logic 11.2, 12.3 and 13, `keymap/mapping.tsv` those that ReaPertino knows. This is what is left between them, as of version 1.1.

Left out here: the keys of windows that ReaPertino does not have (Score Editor, Sampler, Environment, Project Audio, Audio File Editor, Step Input Keyboard), the letters of tool menus, and keys that Logic itself uses only while the mixer or the Step Sequencer is in front. Skip Cycle, track alternatives and Live Loops have pages of their own.

The keys are Logic's: Control is Super, Option is Alt, Command is Ctrl.

## Built

In the order in which a Logic user is likely to press them.

| Command | Key | How it is done |
|---|---|---|
| Insert Section at Playhead | Control-Command-V | same. Only Cut Section was there, and what it cut was gone. Copy Section has no key in Logic, it is in the menu |
| Next/Previous Channel Strip Setting | Shift-] and Shift-[ | close: without volume and sends, like the settings themselves |
| Toggle Hide Group 1 to 9 | Control-Shift-1 to 9 | close: at once, without the view that H switches |
| Rotate Left/Right by Nudge Value | Control-Option-Command-arrow | same. Logic makes two regions of an audio region, here it stays one |
| Drum Replacement/Doubling | Control-D | close: no preview, no sound of its own |
| Convert Regions to New Sampler Track | Control-E | close: the sampler is REAPER's, with one plug-in for each zone |
| Convert to MIDI Region | Control-Option-Command-M | same, for pattern regions |

## Not built

| Command | Key | Why |
|---|---|---|
| Toggle Track On | Option-M | REAPER has mute, and it can take the plug-ins of a track offline, which loads them anew each time. Neither is a track that is off |
| Create Key Signature Change | Control-Option-Shift-K | REAPER has no key signature for the project, only for MIDI regions |
| Apply Quantization Settings and All Region Parameters Permanently | Control-Q, Control-N | possible later: the Inspector already keeps the played notes, and joining a region fixes the new ones |
| Apply Last Edited Fade Again, Audio Crossfade Options | Option-Shift-X, Option-X | REAPER does not tell which fade was changed last, and its crossfade window works differently |
| Delete Unused Tracks | Option-Command-Delete | possible, but from 12.3 on Logic has the same key for the zoom of a track, and here it does that. A key that deletes in one version and zooms in the other is a trap |
| Move Region Data to Track Automation and back | four keys | REAPER has no automation in MIDI regions other than controllers, so the way back would lose something |
| Cut Sections of Selected Arrangement Markers | Option-Command-Forward Delete | arrangement markers cannot be selected. Cut Section with the cycle set by the marker does the same |
| Convert Regions to New Regions | Option-Command-R | every audio region in REAPER is independent already |
| Toggle Snap Edits to Zero Crossings | Control-0 on the number pad | the key is a marker in ReaPertino |
| Recall Screenset 1x to 9x | Control and a number pad key | the keys are markers in ReaPertino |
| Set Nudge Value to 0.5 SMPTE Frame | Control-Option-H | the key hides tracks for users of i3 |
| Secondary Ruler | Control-Option-Shift-R | the key belongs to users of i3. The ruler menu has the second unit |
| Store Navigation Snapshot | Shift-Z | REAPER keeps its own list of views, and each step of zoom is in it already |
| Automation Settings, Configure Track Header, Configure Global Tracks | Option-A, Option-T, Option-G | there is no such window. REAPER's settings are in several places, and one of them would surprise |
| Toggle Channel Strip Format | Control-Shift-S | only the input has a mono or stereo form in REAPER, and the Inspector shows it |
| Free Tempo Recording, Detect Tempo | Control-Option-Command-R, Option-Shift-Command-T | there is no Smart Tempo |
| Note Repeat, Spot Erase | Control-Option-Return, Control-Option-Delete | they change what a MIDI keyboard plays while it records. REAPER's record modes have nothing like it |
| Beat Mapping, chord track, Session Players | several | these tracks do not exist |
| New Track with Same Channel Strip | Control-Shift-Return | nearly the same as New Track with Duplicate Settings, which has its key |
| Add to Loop Library | Control-Shift-O | Add Region to Loops in the menu of the Loop Browser does it. The key is free |
| Print, Minimize, Zoom Window, Hide | Command-P and others | belong to macOS or to the window manager |
