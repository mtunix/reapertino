# ReaPertino

A look, keys and panels in the style of Logic Pro for REAPER. It uses the words of Logic Pro's user guide; the words REAPER has for the same
things appear only where its own functions and settings are meant. **Own word** marks a term that Logic does not have or calls differently.

## Language

### The project and its parts

**Look**:
One of the two appearances: Dark 13, after Logic 13, and Classic, after Logic 11 and 12. Own word.
_Avoid_: skin, style

**Variant**:
A look together with its keys, as the installer offers it. Dark 13 has the keys of Logic 13, Classic those of Logic 11.2 or 12.3.
_Avoid_: look (when the keys are meant too), version

**Part**:
Something the user can leave out when installing: panels, keys, mouse actions, menus, behaviour of REAPER. Own word.
_Avoid_: component, module, feature

**Only the look**:
An installation without any script, so also without the buttons that need one. The ReaPack package "ReaPertino Look" has
the same theme, but leaves the settings of REAPER alone.
_Avoid_: theme-only, light version

**Panel**:
A window of our own, such as the Inspector, the Smart Controls or the Step Sequencer. The mixer and the piano roll are REAPER's and no panels.
Own word: Logic says area, pane or window.
_Avoid_: dialog, plug-in window

**Command**:
One thing a key, a menu entry or a button does, as a script of ours or as an action of REAPER.
_Avoid_: macro

**Key command**:
A command that can be run with a key, and that key.
_Avoid_: shortcut, hotkey

### The main window

**Control bar**:
The bar at the top with the transport buttons and the LCD.
_Avoid_: transport, toolbar (the toolbar is a row of its own that is hidden at first)

**Tracks area menu bar**:
The row above the tracks with the menus Edit, Functions and View, the tools, Snap and zoom. For REAPER it is a part of the control bar.
_Avoid_: toolbar, second row

**LCD**:
The field in the control bar with position, tempo, time signature and key.
_Avoid_: display, counter, transport status

**Track header**:
The controls of a track at the left of its regions.
_Avoid_: TCP, track panel

**Channel strip**:
The controls of a track as a column, in the mixer and in the Inspector.
_Avoid_: MCP, mixer track

**Stereo Out**:
The channel strip on which everything ends, REAPER's master track. In Logic it is an output channel strip; the master channel strip there is
another one, which ReaPertino does not have.
_Avoid_: master, main out

**Track stack**:
A **main track** that holds other tracks, its **subtracks**, and can be closed. Short: stack. Logic has folder stacks and summing stacks; in
REAPER every stack sums, so there is one kind.
_Avoid_: folder, folder track, group (a group links volume, mute and solo)

**Track icon**:
The picture of a track. ReaPertino chooses it by the name of the track, unless the user has chosen one.

### Time and selection

**Region**:
A piece of audio or MIDI on a track.
_Avoid_: item, media item, clip

**Arrangement marker**:
A named, coloured section of the project in the ruler, such as a verse. REAPER calls it a region.
_Avoid_: region, project region

**Playhead**:
Where playing is, or where it will start when the project stands still.
_Avoid_: edit cursor, play cursor

**Cycle area**:
The range between the locators that plays again and again while **Cycle mode** is on.
_Avoid_: loop (a loop is a sound or a repeated region), repeat, time selection

**Skip Cycle**:
Cycle mode with swapped locators: playing jumps over the cycle area instead of repeating it.
_Avoid_: mute range, skip region

**Locators**:
The left and right end of the cycle area.
_Avoid_: loop points

**Marquee selection**:
A selected range on some of the tracks, without regard to where regions begin and end. Short: marquee.
_Avoid_: razor edit, time selection

### Sounds

**Library**:
The panel that finds sounds and effects. Users of Classic see this name, as in Logic 11 and 12. In Dark 13 it is the **Browser**, as in Logic
13, where the Library is gone: say Browser to those users, and Library in code, issues and documents for both. `LIBRARY` in
`installer/names.py` has both names, a panel gets the right one from `ui.look.library`.
_Avoid_: Media Explorer (that is REAPER's own)

**Loop Browser**:
The view of the Library that shows loops and one-shots. In Logic 11 and 12 it is a pane of its own; in 13 it is a view of the
Browser.

**Sound**:
Anything in the Library that can be heard: a patch, a loop or a one-shot.
_Avoid_: item, file

**Patch**:
A sound that makes an instrument track sound in a certain way, whatever its plug-in calls it. In Logic it also brings effects and routing; ours
changes only the instrument.
_Avoid_: preset, program, voice (words of the plug-ins)

**Loop**:
An audio or MIDI file made to be repeated, which follows the tempo of the project.
_Avoid_: sample

**One-shot**:
A sound file made to be played once. It keeps its length, whatever the tempo.

**Live Loops**:
The panel with a grid of loops that are started and stopped while the project plays: a row for each track, a column for each scene.
_Avoid_: clip launcher, session view

**Cell**:
One place in the grid of Live Loops, and the loop in it.
_Avoid_: clip, slot

**Scene**:
A column of Live Loops. Its cells start together.

**Quantize Start**:
Where a cell begins and ends: at the next beat, or the next line of 1, 2 or 4 bars.
_Avoid_: launch quantization

**Channel strip setting**:
All plug-ins of a channel strip, saved under a name. Short: setting, where no other settings are near.
_Avoid_: FX chain, preset (that belongs to a single plug-in)

**Screen control**:
A knob or switch in the panel **Smart Controls** that turns one or more parameters of a plug-in.
_Avoid_: Smart Control (that is the whole set), macro

**Standard**:
The user's own screen controls for a plug-in, used in all projects. Own word.
_Avoid_: default, template

**Analyzer**:
The live spectrum behind the curve of a ReaEQ in the **Smart Controls**, and the small effect of ours behind that ReaEQ which hears the sound for it.
The user has not added it, so our lists of plug-ins leave it out.
_Avoid_: spectrum (in the panel), meter

### Editing

**Pattern**:
The rows and steps of the Step Sequencer. It belongs to a MIDI region, the **pattern region**, and writes the notes of it.
_Avoid_: sequence, clip

**Row**:
One line of a pattern: a note, a controller or pitch bend, with a length, direction and step rate of its own.
_Avoid_: lane, track

**Flex Time**, **Flex Pitch**:
Moving the timing or the pitch inside of an audio region. Both are in the panel **Flex**, as its sides Time and Pitch; in Logic they are in the
tracks and in the Audio Track Editor.
_Avoid_: warp, elastic audio

**Hit**:
A place where Flex Time hears a sound begin. Own word: Logic calls it a transient marker, and a flex marker once it can be moved. The other words
of Flex Time are in `docs/development/flex.md`.
_Avoid_: transient, onset

**Bounce in Place**:
Making an audio file out of regions, with their plug-ins, which stands where they stood.
_Avoid_: render, glue, freeze

**Track alternative**:
One of several sets of regions on one track. One is **active** and heard, the others are **inactive**. Short: alternative.
_Avoid_: lane (that is how REAPER keeps them), playlist, version, take

**Freeze**:
Playing a track or stack from an audio file for the time being, with its plug-ins switched off. Unfreezing brings everything back.
_Avoid_: bounce
