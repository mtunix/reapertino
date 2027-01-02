# ReaPertino: Manual

Everything in detail. For a short overview and the installation in a few steps see the [README](README.md), for the keys see [KEYS.md](KEYS.md). In this manual Command is Ctrl, Option is Alt, Control is Super, the key with the Windows logo (REAPER calls it Logo in its menus on Linux).

## Install

The easy ways, the setup program and ReaPack, are in the [README](README.md#install). Both open the same window, and that window calls `install.py`. Everything below about backups and removing is true for it too. The window installs Dark 13 when nothing else is chosen.

**In a terminal** you need Python 3.11 or newer. Download the ZIP file of the [latest release](https://github.com/mtunix/reapertino/releases/latest) and unpack it. Or build it yourself, which also needs Pillow (`sudo apt install python3-pil`) and takes about 2 minutes:

       git clone https://github.com/mtunix/reapertino.git
       cd reapertino
       python3 build.py

Then install it, in a terminal in that folder:

1. Save your work and close REAPER. Also stop jobs that start REAPER by themselves, such as renders.
2. See what would happen. This changes nothing:

       python3 install.py install --dry-run

3. Install:

       python3 install.py install

The first installation is Classic. For the Logic 13 look and keys add `--variant dark13`.

Classic has the keys of Logic 11.2. For those of Logic 12.3 add `--logic 12.3`, or choose them in the setup window beside *Key commands*. Six keys differ: Undo History and the zoom of single tracks.

**Installing again** keeps the variant, the keys of Logic 11.2 or 12.3 and the options you chose. To change the look, name the other variant. To add a part you left out, use its name without `no-`, for example `--keys`.

**Your own buttons:** installing again replaces the toolbars of ReaPertino. A button that you added to one of them is gone then; the installer names the toolbar, and the backup has the old one. Put your own buttons into a toolbar that ReaPertino leaves alone, for example floating toolbar 9. A menu that you changed stays as it is, and does not get what is new in it.

| Option | Meaning |
|---|---|
| `--logic 11.2`, `--logic 12.3` | whose keys Classic gets |
| `--no-panels` | only the theme, without scripts. The buttons that need them are left out, and so are the keys, mouse actions and menus |
| `--no-keys` | REAPER keeps its keys |
| `--no-mouse` | the mouse stays as it is |
| `--no-menus` | your menus and toolbars stay as they are |
| `--no-prefs` | REAPER behaves as before when it plays, records and edits. Only the settings that the look and the panels need are changed |
| `--no-level` | the track headers have REAPER's own meters. They cross the round thumb of the volume, but need less processing power. The setup window asks for this on its second page |
| `--no-startup` | nothing is added to `Scripts/__startup.lua`. The control bar buttons then never light up, track icons only appear after you use one of the icon commands, and Follow Track Stacks does nothing. The track headers have REAPER's own meters, as with `--no-level`. The inspector does not open with REAPER, key `I` opens it |
| `--wait` | wait until no REAPER is running |

**Undo:** close REAPER, then `python3 install.py uninstall`. REAPER looks and works as it did before the first installation (not like an older version of ReaPertino), and changes you made since then stay. A toolbar or menu of this project that you added something to stays too, and uninstall names it, because those buttons no longer work.
Keep the folder `~/.config/REAPER/ReaPertino-Backups` until you have uninstalled.

### Older versions of REAPER

REAPER 7.78 or newer is recommended; ReaPertino was made and tested with 7.86. It also works with 7.61 or newer, tested with 7.61, 7.73 and 7.77. Versions from 7.18 on work too (tested with 7.18 and 7.42), with a few limits of REAPER itself. Older ones are not supported. The installer looks up which REAPER ran last with your settings and leaves out of the menus and keys what that version does not know. What is different:

- before 7.83: in the window Browse FX no plug-in can be hidden, and there is no MIDI/OSC Learn in the submenu REAPER of a track. Before 7.81: `Alt+C` opens the older colour window
- before 7.82: with Skip Cycle the part that is left out is not dark, only the cycle strip and the button are orange
- before 7.80 and 7.75: no Repair Pops/Clicks, no spectral repair, and no options for empty slots in the lists of plug-ins and sends. So the mixer has no places for MIDI FX and the instrument: it shows all plug-ins in one list. The command to sort them says so
- before 7.66: Alt-click on a marker deletes it instead of moving the playhead there. REAPER has no setting for it yet. Undo brings the marker back
- before 7.62: `G` shows and hides markers and regions instead of the lanes in the ruler, and the row of the numbers there has another height. Before 7.36 `G`, `'`, `Ctrl+Shift+K` and `Ctrl+Shift+A` do nothing
- before 7.61: step patterns behind a time signature in the middle of a bar can land beside the beat. 7.42 does that, 7.61 does not
- before 7.55: no dark line between two regions that touch. In 7.42 and older a muted region is paler
- before 7.50: Undo also brings back which regions were selected before, with 7.18 also the height of the velocity lane. A command that finds nothing to change can leave an empty step in the undo history, and Redo is gone then
- before 7.46: no submenu Curve in the menu of an automation line. In the menu of a point it is there
- before 7.43: no Delete Redundant Automation Points. Before 7.67 REAPER deletes all points of a line that is flat from end to end, Undo brings them back
- 7.18: REAPER's own Select All also selects regions in hidden track alternatives, and its own Remove Items then deletes those further right than the window shows. Undo brings them back. Select All and Delete of ReaPertino leave them alone, and 7.42 does too
- before 7.40: when you take back transposing in the piano roll within a second, Redo does not bring it back. With pooled regions no version does
- before 7.19: while the piano roll shows the score, it stays with its region when you select another one. Double-click the other one to open it. This REAPER would end otherwise

After updating REAPER, start and close it once, then install ReaPertino again. That brings the complete menus. A menu that you changed yourself stays as it is.

**From the time before the name:** until 26 December 2026 the project was called "Logic look and keys for REAPER". Install ReaPertino as usual: it replaces that version and takes over your settings, favourites and own shortcuts. The old folder `LogicPro-Backups` stays.

## What it changes

- Theme, toolbars, menus, menu colours, keys, mouse actions, and a few settings such as region titles, track height and middle C as C3.
- REAPER can show any of its toolbars above the tracks. If yours was switched to another one, the main toolbar comes back there. Floating toolbars 2 to 6 and MIDI toolbars 1 to 5 become the menus of ReaPertino. If one of them was open, it is closed. Uninstall brings all of that back.
- One marked block at the top of `Scripts/__startup.lua`. It starts the small scripts that light up the control bar buttons, show the track icons and open and close track stacks in the mixer together with the track list. Your own lines stay.
- The icon pictures go to `Data/track_icons/ReaPertino`.
- Existing projects keep their own track height, ruler height and ruler units. Colours and the look of the regions change in all projects at once.
- **Dockers:** docker 1 moves to the left for the inspector, docker 2 to the right for the library. Windows you keep in them move along, and the installer names them. The Media Explorer and the list of markers and regions open at the right too, unless you have put them somewhere else. The docker at the bottom, for the mixer and the piano roll, is 285 pixels high until you drag its upper edge.
- All meters go up to +18 dB (`vumaxvol`). In the mixer the part above 0 dB holds the peak field.
- The lists of plug-ins in the mixer and in the track headers can have empty slots (`mixerflag`, REAPER's option "Allow empty slots in TCP/MCP FX lists"). Projects open as before in a REAPER without ReaPertino: without that option the plug-ins stand there without gaps.
- A docker with a single window has no tab strip, from REAPER 7.68 on. Older versions keep a narrow strip with the name of the window at the edge of the inspector, the library and the mixer.
- The piano roll opens at the bottom, shows only the selected region, and gives new notes the length of the last one. It opens without the velocity lane and with the grid at 1/16. If you had chosen another grid, that one stays.
- In the piano roll a dragged note snaps with its start, not with its end too (`[midiedit] snapflags`).
- Selecting something is no undo step, playing goes on behind the last region, and the playhead stays where it is when you paste.
- New projects: the mixer has one row, with Stereo Out at the right.
- The Edit and Item menus in the menu bar are REAPER's own, saved from version 7.86, so that Cut, Copy and Split show their keys. After a REAPER update they stay as they were in 7.86. An [older REAPER](#older-versions-of-reaper) gets them without the commands it does not have.

## Control bar

- **The row above the tracks** (menus, tools, Snap, Drag, zoom) belongs to the control bar. It shows the values that are really set, and hides its last parts on narrow windows.
- **Toolbar:** hidden at first, the button at the left (`Ctrl+Super+Alt+T`) shows it. It holds undo, split, join, group, lock and more. Right-click it to change it. [Installing again](#install) brings ours back.
- **Text buttons above the tracks** in place of plus, duplicate, S and M: REAPER shows another toolbar there. Right-click between them > Switch toolbar > "ReaPertino: tracks", or install again. The same goes for the piano roll, with "ReaPertino: Piano Roll".
- **Display:** bar and beat. The arrow at its right end has Show Divisions, time, samples and SMPTE, the big clock, pre-roll, autopunch and the project settings.
- **Tempo and time signature:** click to type. Double-click the position to jump to a bar. The word below the tempo says what regions do when the tempo changes: BEATS, they follow, or TIME, they stay. Click it for tap tempo.
- **Key:** a note for you, saved in the project. It changes no sound.
- **Tuner:** puts ReaTune on the input of the selected audio track and record enables it. Click again and the track is as before.
- **Snap:** the blue button switches it, the field beside it sets the value. A value of REAPER that is not in the menu shows as "Own Value".
- The numbers of the display use the font Noto Mono (`fonts-noto-mono`), on macOS Menlo and on Windows Lucida Console.
- All other texts use the font Inter, which REAPER brings along from 7.70 on. Older versions on Linux take a font of the system and write the names of the tracks, the menus above the tracks and the volume in the mixer a little smaller. To have Inter there too, copy the two `Inter` files from the folder `fonts` of this project to `~/.local/share/fonts` and start REAPER again. On Windows the panels use Segoe UI when there is no Inter, or when an old Inter (version 3) is installed in Windows: it goes before the one of REAPER, and some of its letters are broken there. Remove "Inter Medium" in the Windows settings under Fonts, or install version 4, and the panels use Inter again.

## Inspector

Opens at the left with REAPER. `I` or the button in the control bar closes and opens it, and REAPER remembers which.

- **Region:** the groups General, Quantize and Details, for audio regions also Fades. A click on the name of a group opens and closes it, REAPER remembers that. In the classic look it is one list with "More" at its end, as in older versions of Logic.
- **Quantize, Q-Swing, Q-Strength, Q-Range, Delay, Transpose, Velocity Offset, Dynamics and Gate Time do not change the notes for good.** "Off", 0 and 100 % bring the played notes back, also after saving and reopening. Notes you edit in between keep their new place. Choose the same value again to quantize notes you added. Joining or bouncing regions fixes the quantized notes for good.
- A region that refers to a `.mid` file is copied into the project when you quantize it. The file stays as it is.
- **Position and Length** are bars, beats, sixteenths and ticks. Drag one of the numbers, or double-click and type all four.
- **The small arrows** beside a number open a list of common values.
- **Track:** colour, icon, input, MIDI channel, delay, and under "More" monitoring.
- **Channel strips:** the selected track, and next to it where it goes (stack or stereo output). The region and track settings lie over the upper end of the strips. Turn the wheel over a strip to see what is under them, or close a section.
- **Group slot:** puts the track into one of 16 groups. Volume, mute and solo of a group go together. The name of a group and more settings are in REAPER's window, last entry of the menu.
- **Gain reduction:** the narrow field under Setting shows how much the compressors of the strip turn down, for plug-ins that tell REAPER (ReaComp does). Click it to open the first one.
- **Two rings beside an audio input:** mono or stereo input. **S of the output** is lit while any track is solo, a click ends all solos.
- **Plug-in slots:** click opens the plug-in, the left end switches it off, the right end shows a menu. Drag to move it, also to the other strip. Alt-drag copies. On a frozen track they cannot be changed, unfreeze it first.
- **The menu of plug-ins** sorts them into Logic's categories: by what a plug-in says about itself, else by words in its name. What says nothing is under **Other**. **All Plug-ins** at the end has every plug-in that REAPER has found, by maker. What you hide in REAPER's window *FX Browser* (right-click, *Hide FX from non-folder views*) is not in our menus either.
- **Put a plug-in into another category** in REAPER's own window: open *View > FX Browser*, click *All Plugins* and drag the plug-in to a name under *Categories*. The next menu has it there, and so has the Library when you open it again. With several categories it stands in each. To take it out again, click the category and choose *Remove from category* in the right-click menu of the plug-in.
    - REAPER's names count as Logic's where they mean the same: *Compressor*, *Gate* and *Limiter* are Dynamics, *Analyzer* is Metering, *Surround* and *Spatial* are Imaging. If one is missing, such as *Amps and Pedals* or *Imaging*, right-click *Categories*, choose *Add category* and write it as it stands in our menu. Categories that our menu does not have change nothing.
    - Your choice stays when REAPER looks for plug-ins again and when you update ReaPertino. Instruments always stay in the menu of instruments.
- **Numbers:** drag up or down, or double-click and type. Alt-click resets faders, knobs and numbers.
- **Setting:** save and load a whole channel strip. It is stored as a normal REAPER FX chain. A setting with an instrument replaces all plug-ins of the track. One without an instrument replaces only the Audio FX: the instrument stays with its patch, and so do the MIDI effects in front of it. MIDI effects of the setting are added in front of the instrument. For this one time you can decide it yourself, in the menu under **Load Audio FX Only** and **Replace Everything**.
- The panel is 230 pixels wide, as in Logic. Drag its edge for a wider or narrower one, below 150 it shows one strip.

## Mixer

- Built after Logic's: two number fields above the fader, the volume at the left and the highest peak at the right. Click the peak to reset it.
- The fader always has the same length, as in Logic. The higher the mixer, the more rows stand above it: pan, automation, output, plug-ins and sends, input, track icon, Audio FX button.
- At the bottom of a 1080 pixel screen (`X`) everything up to the sends is visible. Drag its upper edge about 50 pixels higher for input and icon.
- A thin purple line at the right edge of a strip is the gain reduction of a compressor that reports it to REAPER.
- **Type a volume:** right-click the fader, the window that opens has the volume selected. A double click on the number does not open it for typing as in Logic, it sets 0 dB, and digits typed after that are key commands.
- A low mixer has no Audio FX button: click a free slot to add a plug-in.
- **MIDI FX, instrument and Audio FX have places of their own** (REAPER 7.75 or newer). On a track with an instrument or a MIDI input the list begins with the MIDI effects, then comes the instrument, and below a thin line the Audio FX. Where nothing is loaded yet the slot says "MIDI FX" or "Instrument" in grey: click it to choose one from the same menu as in the Inspector, or drop a plug-in on it. A click on any other free slot opens REAPER's own window. Audio tracks have Audio FX only.
- ReaPertino sorts the plug-ins of a track into these places whenever you add, move or remove one with it. What you drag in the mixer or add with REAPER's own window stays where you put it. **Sort plug-ins into MIDI FX, instrument and Audio FX** in the action list (`Alt+K`) sorts the selected tracks, or all when none is selected. Only the slots change, never the order in which the plug-ins work, their settings or their automation. A plug-in that is offline keeps its slot.
- When you scroll the list the names and the line go, so that they never cover a plug-in, and they come back when its first row is on top again. They are also gone when the lists are very low, on a frozen track, while the mixer shows parameters of plug-ins or groups sends with them, and from track 270 on.
- **Moving plug-ins:** drag one to another place in the list. Dragging it to another track copies it, with Alt it moves there. The mouse wheel scrolls a long list. REAPER shows no line where the plug-in will land and does not scroll while you drag, so make the mixer higher to see more rows.
- **Move Plug-in Up** and **Move Plug-in Down** move the plug-in under the mouse by one place, also on the Stereo Out. They need REAPER 7.75 or newer. Logic has no key for them. To give them one, open the action list (`Alt+K`), search for `Move plug-in` and choose Add. Press the key again while the mouse rests to move the same plug-in further.
- **Track stacks:** a click on the arrow of a stack hides its tracks in the mixer, another one shows them again. The installer turns on REAPER's option for it. With the package *ReaPertino Look* alone, run the action `Mixer: Clickable icon for folder tracks to show/hide children` once.
- **Follow Track Stacks:** a stack that you open or close in the track list does the same in the mixer, and the other way round. When a project opens and the two differ, the track list counts. To keep them apart, right-click beside the strips and switch off Follow Track Stacks; it holds for all projects. Following is no undo step and does not mark the project as changed. While the project plays, the track list follows the mixer at once, but the mixer waits until you stop: changing it earlier could leave a short gap in the sound.
- Narrow and Wide strips: run REAPER's action `View: Show screensets/layouts window`, tab Layouts, and choose Narrow or Wide for the mixer. On a screen with another scale REAPER takes the fitting size of them by itself.

## Library

`Y` opens it at the right, with the Logic 13 keys `B`. The button at the left of the control bar and the View menu do the same.

In Dark 13 it is the Browser of Logic 13, in Classic the Library of Logic 11. Its window, the menus and all texts on the screen use the name of your look. This manual says Library for both.

- **Click a sound** and the selected track plays it. The arrow keys go to the next one, left and right change the column. Effects, sends and volume stay, Undo brings the old sound back.
- It finds the sounds of Surge XT, Diva, Hive, Dexed, Decent Sampler, sfizz, Vital and Six Sines, sorted by kind. All other instruments are listed under Instruments. When several sounds have the same name, the right side shows the author, bank or folder. Dexed 1.1.0 cannot take sounds from here and says so, older and newer versions can.
- **Search** looks at names, categories and authors. `Ctrl+F` jumps into it (Dark 13). The heart at the end of a line makes a favourite (in a list). Right-click a sound for more. Your own settings load as in the Inspector: without an instrument in them, the instrument of the track stays. The right-click menu has *Load Audio FX Only* and *Replace Everything*.
- **Views** (Dark 13): All, Instruments, Effects and your own folders. The wave shows the loops, see below. REAPER's Media Explorer is in the menu with the three dots. In Classic the views are in the menu All Sounds.
- **Filters** (Dark 13): the button beside the search field shows only favourites, your own sounds, one kind or one plug-in.
- **Two blue buttons at the top** (Dark 13): with Link to Selection an audio track shows the effects, an instrument track the instruments. With Replace Mode a click loads the sound. Without it a click only chooses, and a double click makes a new track with the sound.
- **Below the list** (Dark 13) are the track and its sound. The arrow loads the sound again, without your changes to it. The other button keeps the track's plug-ins as your own setting. In Classic they are called Revert and Save... For the sound before, use Undo.
- **The three dots** hold the rest: one list instead of columns, plug-in names, sorting, more sound folders (Add Location...), and a list of the views at the side.
- **A large folder** takes a while the first time. REAPER goes on working, and a line at the bottom of the Library counts the files. First it counts them, then it reads the loops that are new or have changed. **Stop** ends the search: what it has read stays in the list, and so does everything from before. While it still counts, no loop has been read yet. "Search for Sounds Again" and "Search for Loops Again" in the three dots look for the rest, as does opening the Library again.
- **Closing the Library** ends the search as well. The loops it has read are saved about every 30 seconds, so at most the last bit is read again. Only the counting begins anew.
- Tracks with audio regions refuse sounds, because an instrument would silence the audio. Right-click the sound and choose New Track with Patch. Frozen tracks refuse sounds and effects.
- Decent Sampler presets with key switches ("KS") are left out, they crash the plug-in.
- Favourites and folders are in `~/.config/REAPER/Data/ReaPertino`. They stay after an uninstall.
- **Decent Sampler can hang REAPER while rendering**, about once in 20 to 75 renders in our tests. It also happened without the Library changing sounds. Save before you render.

## Loops

[Picture](docs/loops.png)

The loops are a view of the Library: the button with the loop at the right of the control bar shows them, in Classic also `O`. The same button closes the panel again. In Dark 13 the wave in the Browser does it as well.

- **Your loops** come from the folders `~/Samples` and `~/Loops`, your sound folders (Add Location...), the folders and databases of the Media Explorer, and the folder of the project. WAV, AIFF, FLAC, OGG, MP3 and MIDI. Your folders are only read. The samples of an instrument (SFZ, Decent Sampler) are left out, so a folder with nothing but instruments shows no loops.
- **Click a loop** to hear it, click again to stop. The arrow keys go through the list and play. A loop plays in the tempo and at the play rate of the project, and starts on the beat while the project runs. When another panel covers the Library, it stops. The volume is at the bottom.
- **Double-click or press Return** to put it at the playhead: on the selected track if it fits, else on a new one. Or **drag it into the tracks**, onto a track or below them. The pointer shows the region and where it will land. `Escape` puts it back. After a drop the keyboard belongs to the tracks: `Delete` removes the new region. After Return it stays in the list. While the project plays and Snap is on, Return puts the loop on the grid.
- The region follows the tempo without changing its pitch, also when the tempo changes in the middle of it, and is exactly as many bars long as the loop. Loops with a tempo snap to the grid when Snap is on. One-shots and sounds without a tempo keep their length.
- **Use Project Key** in the menu with the three dots also moves loops to the key of the project. It is off at first, drums never move.
- **Search and filters**: name, instrument, Loops or One-Shots, key (also with related keys), tempo, favorites. Show Attributes makes it a table with key, bars and tempo. Click a column to sort.
- Tempo and key come from the file itself, or from its name (`120bpm Am`). A `~` before the tempo means that it was worked out from the length and may be wrong.
- MIDI loops need a track with an instrument, also to be heard.
- **Add Region to Loops...** in the same menu saves the selected region in `~/Documents/My Loops`, with its tempo and key, its fades and its automation. The fader and the plug-ins of the track are not in it. With several regions selected, each becomes a loop with its own name. Muted regions are left out.
- Loops are not copied into the project unless REAPER is set to copy imported media. REAPER keeps its peak files where its own settings say, that may be beside the loop.
- Not there: REX files (REAPER for Linux does not play them), Loop Chords, several loops at once, and the first loop does not set the tempo of the project.

## Live Loops

[Picture](docs/live-loops.png)

A grid of loops to try out ideas and to play with. `Alt+L` (`Alt+B` in the classic look) or View > Live Loops opens it at the bottom. Each track is a row and has eight cells. A column is a scene.

- **Fill a cell:** drag a loop from the Loop Browser or a file from the file manager onto it. Or right-click it and choose Add Selected Region or Add File. Dropped below the tracks, a loop gets a track of its own. Drag a cell to move it, with Alt to copy it.
- **Click a cell** to start it, click again to stop it. When the project stands still, it starts to play too. A cell begins at the next bar; Quantize Start at the top changes that to a beat, 2 or 4 bars. Only one cell plays on a track: the next one takes over exactly on the bar.
- **What you see:** the triangle of a cell blinks while it waits. A bright cell with a line running through it plays. A blinking square means that it stops soon. Click a waiting cell again to take the click back.
- **Click a scene** at the bottom to start all its cells together. Tracks without a cell in it stop.
- **Stop:** the square beside the name of a track, a click on an empty cell of the track, or Stop All. Stopping REAPER stops all cells at once. A pause keeps them.
- Cells go through the plug-ins, the fader and the sends of their track. **While a cell plays, the regions of its track are silent.** When it stops they are heard again.
- Loops follow the tempo of the project and keep their pitch. The first start of a long loop at another tempo can take a moment, until its sound is ready: the triangle blinks, and the cell begins at the next bar after that. When you change the tempo while they play, the pitch follows for a moment, until the loops are ready for the new tempo.
- With Cycle on, the cells play on in time. A loop that is longer than the cycle is still heard to its end.
- The cells are saved in the project, and Undo takes changes back. Starting and stopping is no undo step. The sounds stay where they are, REAPER only copies them when it is set to copy imported media.
- **Cells are not in a bounce.** They play only while the panel is open. Drag the loops into the tracks for the finished song.
- The effect "Live Loops" at the first place of a track plays its cells. It comes with the first cell and goes with the last one. Leave it there: with a MIDI input on the track, MIDI FX begins in the second slot of the mixer. Other plug-ins cannot move in front of it, and channel strip settings leave it alone. On a computer without ReaPertino REAPER reports it as missing, and the regions play as always.
- Cells play audio and need an audio track that is not frozen. Not there yet: MIDI cells, recording into cells, recording what you play into the tracks, and grid controllers.

## Smart Controls

[Picture](docs/smart-controls.png)

The most important knobs of the selected track without opening a plug-in: `Y` (`B` in the classic look) or the knob button in the control bar. `Track` shows the selected track, `Master` the Stereo Out; the arrows next to it choose a stack or a send target instead.

- **Prepared controls** for Surge XT, Diva, Hive, Dexed, Vital, Odin2, TAL-U-No-LX, Six Sines, Surge XT Effects, the Dragonfly reverbs, CHOWTapeModel and REAPER's own plug-ins. Decent Sampler and sfizz show the knobs of the sound that is loaded. Every other plug-in gets a choice by the names of its parameters, marked `Automatic`.
- **Turn:** drag up and down, with Shift or Ctrl in small steps, or use the mouse wheel. Double-click to type a value, Alt-click for the default. One drag is one undo step. A dim knob is not heard now, because another setting is off: its help text says which one.
- **Your own knobs:** right-click a control, or open the inspector with the button at the left. `Learn`: click a control, then move a knob in the window of the plug-in; the bar above says what to do next, `Done` ends it. The name of a mapping opens the list of all parameters. One control can turn up to 8 parameters, each with its own range or turned round. This is kept with the plug-in in the project, also when it moves to another place or track, or the track is duplicated.
- **For all projects:** click the name of the plug-in and choose `Save as Standard`. The files are in `~/.config/REAPER/Data/ReaPertinoSmartControls` and stay after an uninstall.
- **Compare** switches between the sound before you turned the first knob here and the sound with your changes.
- **EQ** shows ReaEQ as a curve. Drag the points; the wheel over a point changes its width. Right-click a point to turn its band on or off. With several ReaEQs on a strip, the button beside `EQ` chooses one.
- **Analyzer** shows the sound behind that curve while the project plays ([picture](docs/equalizer.png)): low notes at the left, high ones at the right, the louder the higher. It hears what comes out of the ReaEQ, and goes on when the ReaEQ is bypassed. Each ReaEQ has its own, off at first and kept with the project. In a narrow window the switch is in the menu beside `EQ`.
  - It is a small effect of ReaPertino right behind the ReaEQ. It does not change the sound, adds no delay, and calculates only while you look at it. The inspector and saved settings leave it out; the mixer and the FX chain window show it as `Analyzer`. The commands that move a plug-in in the mixer pass over it, and on its row they move its ReaEQ.
  - It follows when you move, copy or delete the ReaEQ. In the inspector at once; after a move in REAPER's own windows as soon as the project stands still and the track has faded out (5 seconds at most), so that nothing is cut off. Until then its switch is off, and a click brings it back at once. Only when you copy a ReaEQ by itself in REAPER's own windows, the copy starts with the Analyzer off.
  - It is not there on frozen tracks, for a ReaEQ inside an FX container, or when the next plug-in runs in parallel.
  - Without ReaPertino a project sounds the same. REAPER then says when it opens the project that `reapertino_analyzer.jsfx` is missing.
- **Automation:** in Touch or Latch a drag is written while the project plays. In Read and Trim a line decides, so its knob does not turn. A small sign beside the value marks a control with an automation line, right-click shows or hides the line.
- The two buttons at the right open the window of the plug-in and the FX chain.

## MIDI effects

[Picture](docs/midi-fx.png)

Four effects that change notes before the instrument plays them. Click the free field **MIDI FX** above the instrument in the Inspector: they are at the top of the menu. The Smart Controls show their most important knobs.

- **Arpeggiator:** plays the keys you hold one after the other. The nine buttons choose the order. Rate has dotted and triplet values, Range goes up to four octaves.
  - **Pattern:** up to 16 steps. Drag the bars for the velocity. A click on the field below changes the step: note, tie, rest, chord. A click on a number makes this step the last one.
  - **Latch** goes on when you let go. **Clear** ends that, and so does Stop.
  - **Start With: First Key** begins the pattern anew with each new chord. **Project** counts from the start of the project, so it plays the same from wherever you start.
  - Random orders are the same in each playback and in a bounce. Another number under **Dice** gives another result.
- **Chord Trigger:** one key plays a chord. **Single** moves one chord with the key, **Multi** has another one for each key. For a chord of your own click **Learn**, play the key, let go, then play the chord. Click Learn again to finish.
- **Transposer:** moves notes by up to 24 semitones and puts them on the nearest note of a scale. Click the keys in the window for a scale of your own.
- **Velocity Processor:** makes velocities more even or more different, keeps them between two values, or makes all louder, softer or a little random.
- **Knobs:** drag, with Shift in small steps, or use the wheel. Double-click for the normal value. **Show Sliders** shows REAPER's own sliders, the last of them brings the drawing back.
- Switch an effect off with its bypass or the button in its window, both end its notes. To switch it by automation, use its own control **On**: REAPER's Bypass envelope does not end them. Deleting it or setting it offline in the middle of a note can leave that note sounding: press Stop, or use REAPER's action "Send all-notes-off and all-sounds-off to all MIDI outputs/plug-ins".
- Where the tempo changes, a step can be a few milliseconds off. The next one is right again.

## Step Sequencer

[Picture](docs/step-sequencer.png)

Ctrl+3 opens the Step Sequencer at the bottom. It shows the pattern of the selected region, or of the region under the playhead on the selected track. Without one, a button creates a pattern of 16 steps at the playhead.

A pattern is a normal MIDI region: the panel writes its notes, and the piano roll, the mixer and the export see plain MIDI. The pattern itself is kept in the region, so it is still there after saving, copying, cutting and Undo. It repeats up to the end of the region.

- Click a step to switch it on or off, drag to paint or erase. The menu at the top chooses what a drag changes: velocity, gate, tie, note, octave, loop, repeat, chance, offset, step rate or skip. The arrow of a row shows several of them at once.
- `+` adds rows from a list, for drums, notes, controllers and pitch bend. Learn adds the note that you play. Each row has its own length, direction and step rate, for polymeters.
- The browser holds patterns for drums, bass and melodies, and your own (Save Pattern).
- With the panel in focus: arrows choose a step, `'` switches it, Alt+Up/Down changes its pitch. Space and all other keys go to REAPER.
- Chance and the random direction are decided when the notes are written, and differ in every repetition. "Roll Again" throws the dice anew.
- When the notes were changed elsewhere, the panel says so and overwrites nothing. You choose: take over the changes, or use the pattern again. Taking over changes only the steps in question, so swing, chance and muted rows stay; when that is not possible, it asks first.
- Live record puts each note on the nearest step and goes on in the next region of the track. What you type, drag or play belongs to the region where you began.
- After a click in the panel the keys for deleting work on steps and rows only: Delete clears the selected steps, Ctrl+Backspace deletes the selected rows.
- Edit > Convert to Pattern Region turns a MIDI region into a pattern and says before what does not fit. The other way, also with `Ctrl+Super+Alt+M` for all selected regions, gives a plain region.

Not as in Logic: rows for plug-in parameters are missing, and so are rows that follow the chord track. A pattern region can be edited in the piano roll as well.

## Flex

[Picture](docs/flex.png)

Flex shows how early or late each hit of a recording is, and moves the hits into time. Open it with `F` (`Ctrl+F` in the classic look), or View > Flex. Opening it changes nothing.

It is best on drums, percussion, guitars and keys, recorded one by one. Check the lines yourself with singing, bowed strings, basses with much finger noise, fast quiet piano, and whole mixes.

In three steps:

1. **Select** an audio region. For drums with several microphones select the regions of all of them.
2. **Look at the line below the small picture.** Mostly it is empty. Otherwise it says what to do first:
   - `Fits 1/8 Triplet better`: click it to use that grid.
   - `All 25 ms early: move region`: the playing is good, only the whole region lies beside the grid. Click it, that is better than stretching. If the take was cut into pieces, select them all: pieces that touch each other move together, so no gap opens.
   - `Several players: flex separately`: click it when these are different players. Do not click it for the microphones of one drum kit.
   - `Too loose for 1/16`: Quantize may take the wrong line for some hits, check them.
   - `These hits follow no grid`: do not quantize, move single hits by hand.
3. Click **Quantize**, and compare with **the power button** (`Super+F`), also while the project plays. Your settings stay when Flex is off.

What you see and can change:

- **The numbers below the hits** are milliseconds: `+18` is late, `-7` is early. Grey is close enough, amber and red are not. The small picture at the left shows all hits together: faint as played, strong as it is now.
- **Leave alone** does not touch hits that are closer to the grid than this. **Strength** decides how far the others move. You see the result while you drag a slider, the region changes when you let go. Each change is one Undo step.
- **Keep the feel** is for a drummer who always plays some beats a little late or early, often 2 and 4. When Flex notices that, the panel offers `2 and 4 are 13 ms late: keep it`. Then Quantize brings these hits to their usual place, not to the line, and only takes away what is loose.
- **Hits**: to the right the panel also counts quiet hits, to the left only the clear ones.
- **Singing without a break** has no hits between the notes. Functions > Set Hits Where Notes Begin listens for the notes and gives each one a hit, so Quantize can move them. When Quantize is on already, they move at once. Hits you removed stay away.
- **By hand:** drag a line. It jumps to the grid while Snap is on, `Ctrl` does the opposite, `Shift` is for small steps. Double-click between the lines to set a point of your own, double-click a line to take back what you did with it. Drag a frame over several lines to move them together. Right-click for more. Quantize never moves what you placed by hand.
- **Colors:** blue parts are played faster than recorded, pale green ones slower, small arrows show the same. A dashed line shows where a hit was.
- **Several regions:** Quantize and the settings change all selected regions in one Undo step. The panel shows the hits of one, the arrows beside `1 of 20 selected` go to the others.
- **Drums with several microphones:** their regions get the same changes and stay together. Later one selected region is enough to change all of them. Regions that you grouped in REAPER always stay together too.
- **Several players** selected at once each get their own timing. Flex takes them apart by itself only when it is sure, otherwise it asks with the button above. Functions > Flex Separately and Flex Together change it at any time, Flex remembers that. The arrows beside `Player 1 of 4` go from one to the next.
- **Sound** chooses how REAPER stretches. Keep Precise, or take Default when the panel says that a stretch is very long.
- **Keys** after a click into the panel: the left and right arrows go from hit to hit, with `Alt` they move it by 1 ms, with `Alt+Shift` by 10 ms. `Q` is Quantize. `Delete` takes back or removes hits, never regions. All other keys go to REAPER.
- **After you move a region** or change the tempo, the panel offers `Update`. It does not move anything by itself.
- **Functions > Remove Flex** takes everything back. The results are REAPER's own stretch markers, so the project also opens without ReaPertino. When you change the markers in the tracks, the panel says so and goes on from there.

### Flex Pitch

[Picture](docs/flex-pitch.png)

Flex Pitch shows the notes of a singer, or of an instrument that plays one note at a time, and moves them. Open Flex and click **Pitch** at the top. Opening it changes nothing.

1. Select the region. Each note is a bar beside the piano. The white line is the pitch as it was sung, with its vibrato and glides. The number below a note says how many cents (hundredths of a semitone) it is off: `+20` is sharp, `-20` is flat.
2. Choose a **Scale**. When the notes have a clear key, the panel offers it: `Sounds like A minor: use it`.
3. Click **Correct** (`Q`), or drag the slider to the left for less. The click also sets **Steady** to 30 %, which calms the notes a little. Vibrato, glides and breath stay as they were sung. Compare with **the power button** (`Super+F`).
4. Change single notes by hand. Where a note was sung stays visible as a shadow.

| To | Do this |
|---|---|
| move a note | drag it up or down, or select it and press Up or Down. With Shift, 10 cents; with Alt, 1 cent |
| fine-tune it | drag the point above its middle. Hold Shift for smaller steps |
| bend its beginning or end | drag the point above its left or right end |
| calm one note more or less than the others | select it and drag **Steady** below `Note`. Alt-click: as all others again |
| change its vibrato | drag the point below its middle. All the way down there is none left |
| change its loudness, or make the voice bigger or smaller (formants) | drag the point below its left or right end |
| select several | Shift-click, or drag a frame around them. Click beside the notes to deselect |
| take back what you did to a note | double-click it, or press Delete |
| keep a note exactly as it was sung, also with Correct and Steady | right-click it > Leave as Sung |
| cut a note in two, or join two | right-click it |

- **All 39 cents flat: allow for it** appears when a whole line lies beside the pitch. Click it, and each note goes to the one that was meant, not to the one that happens to be nearest. `Sounds like A minor: use it` does this too. The Scale menu switches it on and off.
- **Steady** calms a note: it takes out how it wanders, wavers, or goes too far at its beginning. A regular vibrato stays, from about two full swings on. **Correct** alone moves each note as a whole. The upper slider is for all notes, the one below `Note` for those you selected. 30 to 50 % sounds natural, 100 % is flat as a ruler and sounds robotic.
- Notes you moved by hand stay where you put them, whatever the Correct slider does.
- **Several regions** selected: the settings change all of them, as one undo step.
- **Time and Pitch** work on the same region, in any order.
- **Pull an edge of the region out**, and the new part is corrected too, also while Flex is closed. A long piece takes a few seconds.
- **Transpose and Reverse** take the corrected notes and the scale along. When something else has changed the region, for example a script or the item properties of REAPER, the panel says so and offers `Update`.
- **Functions > Create MIDI Track from Notes** writes the notes as a MIDI region on a new track, for example to double a voice with a synth.
- Flex Pitch cannot separate chords. The panel says so. A voice in a room with much echo can sound like several notes too: click **It is one voice: show its notes**. Look over the notes then, echo hides some and joins others. The drier the recording, the better.
- **Functions > Remove Flex Pitch** takes everything back. The sound is made by the effect `ReaPertino Voice` on the region. On a computer without ReaPertino that effect is missing and you hear the notes as they were sung, so bounce the region first, with `Super+B`.

Not as in Logic: there is no slicing. The lines are in the panel, not on the tracks.

## New Tracks

[Picture](docs/new-tracks.png)

`Ctrl+Alt+N`, or New Tracks... in the right-click menu of a track, of the empty space below the tracks and of the mixer. The window has the four kinds from Logic: Software Instrument, Pattern, Audio and External MIDI. Session Players do not exist in REAPER.

- **By keys**: the left and right arrows choose the kind, a digit sets the number, `Enter` creates, `Esc` or `Ctrl+Alt+N` closes. `Tab` walks through the fields, `Space` presses the one with the blue ring.
- All tracks are one step for Undo. They stand below the selected track, the first one is selected. Names and colours are those of New Audio Track and New Software Instrument Track.
- **Instrument**: an empty channel strip, one of your instruments, or one of your Library favorites. The instrument is loaded into each new track. For several slow ones a bar shows how far it is, and Stop takes all of them away again. You can go on working meanwhile. After a change of yours Stop keeps the tracks that are ready and says so. In another project tab the window waits until its project is in front again.
- **Open Library** (*Open Browser* in Dark 13) shows the instruments, also when the Library is open with the loops or behind another tab. The loops keep their search for later. For an audio track it shows the effects.
- **Audio**: mono or stereo, the input, and Ascending, which gives each track the next input. When there are not enough inputs, an orange line says how many tracks get one, the others get No Input.
- **Output**: Stereo Out (or the stack), none, or a hardware output.
- **External MIDI**: the output and channel of your synthesizer. Its sound comes back over an audio track of its own.
- Your choices are remembered when you press Create, not when you cancel. The number always starts at 1.
- **Pattern** makes an instrument track and opens the Step Sequencer.

## Bounce Regions in Place

[Picture](docs/bounce.png)

`Super+B` (Logic's `Control-B`), or Bounce Regions in Place... in the right-click menu of a region and in the Functions menu. It makes an audio file out of the selected regions, with everything the track does to them, and puts it at the same place. With a marquee only what lies inside it is bounced, the regions are cut there. Muted and locked regions are left out.

- **By keys**: what you type becomes the name, `Enter` is OK, `Esc` or `Super+B` closes. `Tab` walks through the fields, the arrows choose, `Space` presses the one with the blue ring.
- **Destination**: a new track below the old one, in the same stack, with the same output, sends, track delay and solo. Or the selected track, when that one plays audio: there the file runs through fader and effects once more. For the same sound as before, switch Bypass Effect Plug-ins on and Include Volume/Pan Automation off.
- **Destination File**: one file for everything, one for each track (all of the same length), or one for each region.
- **Source**: the old regions stay, are muted, or are deleted. On the destination track the new region always takes their place.
- **Include Instrument Multi-Outputs**: the drums of a sampler that go to tracks of their own are in the file too.
- **Add Effects Tail to File**: the file goes on until reverb and echoes are silent, 30 seconds at most. **To Region**: you hear the tail too. Without it the region ends where the old one did, and you can drag its end to the right.
- **Include Volume/Pan Automation**: off means that fader, pan and their automation are not in the file. The new track gets a copy, so you can still change them.
- **Normalize**: Overload Protection Only makes the file softer when it would be too loud, On makes it as loud as possible. Off: what is louder than 0 dB is cut off.
- The file is a stereo WAV with 24 bits in the recording folder of the project. An older file is never overwritten, the new one gets a number. The effects of a stack and of the output are not in the file, they still work on the new track.
- Your regions are touched only when the whole file is there. After Cancel, or when the bounce would be silent, everything is as before and no file is left. One Undo takes all of it back, only the file stays.
- Reverbs, echoes and compressors start anew with the file: what sounded before the first region is not in it. Regions out of different stacks come together below both, without the effects of those stacks.
- Several tracks in one file: the new track keeps only the sends that all of them have in the same way. With a file for each track every one keeps its own. What a further output of an instrument sends to a reverb cannot be kept either, nor sends of channel 3 and up. A hint names the sends that are missing.
- Several tracks in one file, one of them ducks another one: it does that only with the regions that are bounced. With a file for each track it does it with all of them.
- A marquee edge inside a fade: the regions are cut as REAPER cuts them, and it does not go on with the fade behind the cut. The volume there changes. Put the edges outside of fades.
- A region on a muted track is bounced too, and the new track is not muted.
- Only when you have switched REAPER to let regions replace the ones they lie on: a region under a bounced one is heard again when that one is muted.
- With volume and pan in the file, a send that takes its signal before the fader gets it behind the fader from now on. You hear that when the pan is not in the middle or the volume is automated.
- A MIDI region whose instrument is on another track cannot be bounced, its own track is silent. The window says so, and nothing is changed.
- `Ctrl+Super+B` still bounces whole tracks, without a window.

## List editors

[Picture](docs/list-editors.png)

`D` opens them at the right, as tabs beside the Library. Events, markers, tempo and time signatures stand there as exact numbers.

- **Event** first lists the regions. Double-click a region and it lists its notes, controllers, pitch bend and all other events. The arrow at the left goes back. A region you select in the arrange window opens itself. While the Piano Roll is open, both show the same selection. Walk through the list with the arrows, and the Piano Roll follows as soon as you rest.
- **Change a number:** drag it up or down. Bar, beat, division and tick move by themselves. Or double-click it and type, from the left: `5 3` is bar 5, beat 3. Tab goes to the next number, Enter takes it, Escape leaves it.
- **Several lines:** choose them with Shift or Ctrl. A change moves them all by the same amount and stops when one reaches its limit. With Alt the others go on, with Alt+Shift all get the same value.
- **Keys:** the arrows walk through the list, Delete removes, `Ctrl+A`, `Ctrl+C`, `Ctrl+X` and `Ctrl+V` (paste at the playhead) work on the events of a region. The space bar and all other keys work as always.
- **+** creates an event, marker, tempo change or time signature at the playhead. The menu beside it chooses the kind. `Q` moves the selected events to the grid, or all notes when nothing is selected.
- **The blue buttons** hide kinds of events. Hidden events are never changed or deleted.
- **Marker** has markers and arrangement markers (REAPER's regions). A click goes there. REAPER's own Region/Marker Manager is in the Options menu.
- **Tempo:** click the small line to change between a step and a ramp. A new tempo moves the music as in REAPER's own tempo dialog: the time base of the project decides.
- **Signature:** time signatures always start at a bar line. The key is the one of the control bar. It has no Undo there either.
- A drag is one Undo step. The region changes when you let go, Escape before that leaves it as it was.
- When something else changes the region while you drag or type, only your own events change in it. Are they gone, the list says so and leaves the edit out.
- Bank, program, RPN and NRPN always keep their order, also when they stand at the same tick. Locked regions and markers cannot be changed.
- The View menu shows times instead of bars, the end instead of the length, and positions from the start of the region.

## MIDI Transform

[Picture](docs/midi-transform.png)

`Ctrl+9`, or MIDI Transform... in the Functions menu, or under MIDI in the right-click menu of a region. It changes many notes at once by a rule. It is a window of its own. The docker at the bottom has room for it too, those at the sides are too narrow.

- **Selected Regions** or **Piano Roll**: whose notes are meant. Opened from the piano roll it begins with the notes there.
- **Preset**: 17 rules to begin with, for example Humanize, Crescendo, Half Speed, Reverse Position or Velocity Limiter. You can change everything in them. Save Transform Set... in the same menu keeps your own rule in the project.
- **Select by Conditions**: which notes. A note has to meet all five conditions, All lets every note through. Inside Locators in the menu of Position takes the cycle range.
- **Operations on Selected Notes**: what happens to position, channel, pitch, velocity and length. Thru leaves them alone.
- **Values**: drag a number up or down, with Shift in small steps, turn the wheel over it, or double-click it and type. Bar, beat, division and tick move by themselves.
- **Select Only** selects the notes and changes nothing. **Operate Only** changes the notes that are selected already, for example the ones you clicked in the piano roll. **Select and Operate** does both. Each is one Undo step.
- The lines above the buttons say how many notes meet the conditions and how many would change, before you press.
- Only notes change. Controllers, pitch bend and all other events stay where they are.
- A note whose new place is outside of its region stays where it is, and the panel says so. After Half Speed a part of the notes lies behind the end of the region: drag its right edge to hear them.
- Humanize and the random presets give other values each time you press the button.
- Locked regions are left out. Pooled regions change together.

## Freeze button

The snowflake beside `M S R I` in the track header. Click it and the track plays from an audio file, with its plug-ins switched off, to save processing power. It is blue while the track is frozen. Click again and the regions, notes and plug-ins are back.

- A click on one of several selected tracks freezes or unfreezes all of them.
- **A stack** becomes one audio file. The tracks in it are muted meanwhile, because they would still use processing power, and get their old state back afterwards. A track that also feeds a track outside the stack, such as a reverb, is not muted.
- The click also selects the track, REAPER does that for all buttons of a theme.
- A track without regions, or with only muted ones, cannot be frozen, and nothing is frozen while you record.
- A track list narrower than 300 pixels has no room for the button. Right-click the track and choose Freeze there.

## Track alternatives

[Picture](docs/track-alternatives.png)

A track can have several sets of regions, for example three versions of a solo. One is active, the others are silent and out of the way. Plug-ins, volume, sends and track automation are the same for all.

| | Key |
|---|---|
| New, empty | `Ctrl+Super+Alt+N` |
| Duplicate the active one | `Ctrl+Super+Alt+D` |
| Next, previous | `Super+Alt+Up`, `Super+Alt+Down` |
| Rename | `Ctrl+Super+Alt+Enter` |
| Show or hide the inactive ones | `Super+Alt+A` |
| Delete the inactive ones | `Ctrl+Super+Alt+Delete` |

- **The letter in the track header** shows which one is active: A to F, or three dots for any other name. Click it for a menu with all of them. Tracks without alternatives have no letter. Right-click any track and choose Track Alternatives to begin.
- The commands work on all selected tracks, so the microphones of a drum kit change together. The setting for this in Logic's groups is missing.
- **Shown, the inactive ones** are below the active one and can be edited. The small button beside a name plays that one instead. The arrow at the right of the track header is REAPER's own and shows them too.
- **An open piano roll goes along:** it shows the region of the new active one at the same place, else the nearest on the track. It closes when there is no MIDI region, so that you never write into something you do not hear.
- Every step can be undone. Only the active one is recorded into, and nothing is switched while you record or while the track is frozen.
- A track where you use REAPER's lanes for comping, or free positioning, cannot have alternatives. Alternatives with locked regions are not deleted.
- **Without ReaPertino** your project plays the active one. The others are REAPER's own fixed lanes, hidden: right-click the track, or click the arrow in its header, to see them.
- A header with one row that is narrower than 300 pixels has no room for the letter.
- **Grouped regions:** moving one also moves its partners in inactive alternatives. REAPER's own Split without a selected region cuts the inactive ones too; the Split of ReaPertino does not.

## Plug-ins and sends in the track headers

Logic does not have them there, so they are off at first. Right-click the empty area below the track headers and choose **REAPER > Show FX inserts in TCP**, **REAPER > Show sends in TCP**, or both.

- **Drag the right edge of the track headers** to make room. From 480 pixels on, a column with slots is at the right. With both options on it holds the plug-ins, and from 584 pixels on a second one the sends. At first the headers are 408 pixels wide. These are pixels at 100 %, on a screen at 200 % it is twice as many.
- In narrower headers the slots stand below the buttons, on tracks of 100 pixels height and more. Tracks with only one row have no slots.
- **Colours:** blue is on, grey is a bypassed plug-in or a muted send, dark red a plug-in that is offline.
- A thin bar beside the slots says that there are more. Turn the wheel over them, or make the track higher.

## Track icons

- As in Logic, an icon is a drawing in the colour of the track. Only audio tracks, MIDI tracks and stacks without a fitting name have a small tile.
- The name decides: "Kick", "BD", "Klavier", "Lead Vox 2" or "Flöte" get a fitting picture, in English and German. A track whose name says nothing takes the picture of its stack.
- The pictures are only displayed. Nothing is written into your projects unless you choose an icon yourself.
- **Choose one:** Functions > Assign Track Icon... **Back to automatic:** Functions > Track Icon by Name. **Switch all off or on:** View > Track Icons by Name.
- In the mixer they appear above the pan knob when it is about 450 pixels high or more, see Mixer.
- The words are in `scripts/reapertino_track_names.lua`. Install again after changing them.

## Convert to New Sampler Track

[Picture](docs/sampler-track.png)

`Super+E` (Logic's `Control-E`), or Convert > Convert to New Sampler Track... in the right-click menu of an audio region. The selected audio regions become the sounds of a sampler on a new instrument track, and a MIDI region plays them where they were. So you can play and rearrange a recording by notes. The old regions are muted.

- **Create Zones From Regions**: each region gets a note, in the order of time. **Transient Markers**: each hit gets one, found as in [Flex](#flex). What lies before the first hit is a zone too, so nothing gets lost.
- **Trigger Note Range**: the first zone gets the lowest note. When there are more zones than notes the window says so, and OK stays grey.
- Each zone is one ReaSamplOmatic5000, REAPER's own sampler. It plays the part of your file that the region shows, no new file is written. Regions with another speed or pitch, a loop, long fades, stretch markers, effects or automation of their own are written into a new file first. The new track sounds as the regions did, with the fader, the pan, the phase and the delay of their track, but without its plug-ins and its automation. Regions of several tracks lose these settings.
- When a region is more than 6 dB louder than its file, the zones get softer and the fader of the new track goes up instead: a zone cannot be louder.
- Muted and locked regions are left out.
- All notes play equally loud, whatever their velocity. To change that, open a sampler and raise or lower its volume for the lowest velocity.

## Replace or Double Drum Track

[Picture](docs/drum-replacement.png)

`Super+D` (Logic's `Control-D`), or Replace or Double Drum Track... in the right-click menu of a track. It listens to the audio regions of the selected track and writes a note for each hit onto a new instrument track below. Then the Library opens for the sound.

- The picture shows the region at the playhead, with a blue line at each hit that counts.
- **Mode**: Replacement mutes the audio regions, Doubling lets them sound along.
- **Relative Threshold**: hits that are softer than the loudest one by more than this are left out. Raise it when the microphone also heard the other drums.
- **Trigger Note**: Auto takes C1 for a kick, D1 for a snare, A1 for a tom and C3 for other sounds.
- **Timing Offset**: moves all notes, for a sound that comes in early or late.
- Louder hits give higher velocities. Muted and locked regions are left out.
- A region that cannot be heard, for example because its file is missing, gets no notes, and Replacement does not mute it. The window says how many there are.
- In Logic the window has a Preview button and the new track a drum sound at once. Here you choose the sound after OK.

## Good to know

- **Larger screens:** track headers, mixer, control bar and toolbars have pictures of their own for 100, 125, 150 and 200 %. REAPER chooses by the scale of the screen: 125 % from 112 % on, 150 % from 134 % and 200 % from 174 %. To choose one yourself, run the action `View: Show screensets/layouts window`, open the tab Layouts and double-click the value of Track Panel, Mixer Panel, Master Mixer Panel, Envelope Panel or Transport. `125%`, `Narrow 125%` and `Wide 125%` are in the list, and the empty entry at the top goes back to REAPER's own choice. At 125 % the panels of ReaPertino, such as the inspector, and REAPER's own windows stay as large as at 100 %.
- **i3 uses Super too.** A few of Logic's Control keys never reach REAPER. They work with Super+Alt instead, for example Super+Alt+R for record enable.
- **New tracks:** Ctrl+Alt+A makes an audio track, Ctrl+Alt+S an instrument track that is ready to play and opens the library. Both get a name and a colour.
- **R records on the selected tracks**, as long as you armed none yourself. You can select other tracks while it records, the take goes on.
- **A held Delete or Ctrl+Backspace takes one track**, not all of them. Two presses about half a second apart look like a held key too, then press once more.
- **Piano roll and mixer share the bottom of the window.** `P` or a double click on a region shows the piano roll, `X` the mixer.
- **Delete does not remove tracks that contain regions.** Use Ctrl+Backspace for that.
- **Selecting something is no undo step**, so Ctrl+Z takes back the last real change. In the piano roll REAPER still counts selections.
- **Projects you already have keep their mixer layout.** For Logic's order right-click beside the strips and choose Stereo Out at the Right.
- **Right-click menus may show a key that i3 keeps**, for example Super+L for Loop. Add Alt. The menus of the row above the tracks show the one that works.
- **Clicking an empty spot no longer moves the playhead**, as in Logic. Click in the ruler.
- **A click on the cycle strip** switches Cycle on or off. A cycle without a range gets the first four bars.
- **Skip Cycle** leaves out a part while playing, to hear what a cut would sound like. Set the locators around the part and press `=` (also the one of the keypad), or right-click the ruler. The strip in the ruler and the cycle button turn orange, and the part is dark on all tracks.
  - Playing starts at the playhead and jumps over the part, exactly in time. Effects go on over the jump, so a reverb rings out. If you start inside the part, it plays from there.
  - `=` again makes a normal cycle of it, `C` switches the cycle off and on. The commands that move the locators or change their length move the part. `U` and the commands that set the locators by a marker make a normal cycle.
  - Recording goes through the part, and the cycle is off as long as you record. Bouncing and exporting ignore Skip Cycle, as in Logic: cut the part out with Cut Section if you want it gone.
  - The project remembers it. Without ReaPertino the project opens with a normal cycle.
- **A click on a marquee splits the regions** at its borders. Esc takes the marquee away.
- **Sections:** `Ctrl+Super+X` cuts what lies between the locators out of the whole song, and `Ctrl+Super+V` inserts it at the playhead: the regions and automation of all tracks, tempo and markers. Regions in track alternatives that are hidden go along, each in its own alternative. Copy Section is in the right-click menu of the ruler, under Section Between Locators. What was cut or copied stays until you close REAPER, so you can insert it several times. Regions at the playhead are divided. As long as a track is frozen, all commands for sections and Insert Silence do nothing, and a hint names the track to unfreeze first. Else its own regions would come back at their old places.
- **Rotate:** `Ctrl+Super+Alt+Left` and `Right` move the content of a region by the nudge value. What leaves it at one end comes back at the other. An audio region stays one region and repeats its file for that. Regions with stretch markers or automation of their own are left as they are.
- **Hide a group:** `Super+Shift+1` to `9` hide the tracks of a group and show them again, and so does the menu of the Group slot. `H` and `Super+Shift+H` work with them too.
- **Try channel strip settings:** `Shift+]` and `Shift+[` load the next and the previous one, in the order of the menu. Automation of the plug-ins that a setting replaces is deleted with them. A hint says so, and Undo brings it back.
- **Right-click menus** have Logic's names and order. The last entry, REAPER, holds the complete original menu. If you already have menus of your own, yours stay and these are left out.
- **The piano roll follows the selected region** and only edits that one. The yellow link button switches this off.
- **The other regions of the track in the piano roll:** View > Show Other Regions shows them faded. They are only there to look at: clicks, frames, Select All and Delete change the notes of the active region alone. Double-click a faded note to make its region the active one. Only one region can be edited at a time, also when several are selected. In the score and the event list you see one region.
- **Velocity and controllers in the piano roll:** the button with the curve, or `A`, shows and hides them. Regions you opened before keep the lanes they had.
- **The two boxes above the keyboard** show the position and the note under the mouse. They are empty when the mouse is elsewhere.
- **Panels without a tab:** a mixer or panel that stands alone has no tab strip. Right-click its thin left edge for REAPER's docker menu.
- **A plug-in window in front** gets most keys itself. Only Space still reaches REAPER.

## Not like Logic

- Dark 13: the header of a selected track is brighter than the header of a stack. In Logic 13 both have the same grey and are hard to tell apart.
- The menus of the row above the tracks and of the piano roll open at the pointer, not below their button.
- Live Loops: only audio, eight scenes, and one Quantize Start for all cells. The regions of a track come back when its cell stops, Logic waits for a click on a button. The grid is a panel below the tracks, so Logic's keys for switching between both do nothing.
- No Session Players. Flex Pitch works with single notes, not with chords. Smart Controls have one look for all plug-ins, no scaling graphs. The Arpeggiator is a [MIDI effect](#midi-effects) and has no window of its own there; it has no keyboard splits, remote keys or live pattern. Of Logic's other MIDI plug-ins there are three, not Modifier, Modulator, Note Repeater and Scripter. Input FX are not shown.
- Notes and waveforms use the full height of a region. Behind the name a field in the colour of the region hides them.
- A region that starts left of the view shows its name with `<<` in front. No stereo or loop sign follows a name.
- The lanes for markers and regions are above the bar numbers, Logic's are below. All lines in the ruler have the colour of the bar numbers.
- Mute and solo buttons: Ctrl-click on M switches all mutes off and Alt-click mutes all other tracks, Ctrl-click on S switches all solos off. In Logic, Alt-click is for this track alone and Ctrl-click for all tracks. REAPER has these built in.
- Clicking a track header does not select the regions of the track, a double click does. So Delete after a click never takes them all.
- The upper right corner of a region does not loop it. Press the loop key, then drag the right edge.
- Shift-dragging a region ignores the grid. In Logic it keeps the direction, REAPER has no such drag.
- Super with the mouse (Logic's Control) stays with i3.
- MIDI Transform works with notes only, not with controllers. It cannot delete or copy events and has no map. The presets Exponential Velocity and Scale 14 Bit PitchBd are missing, Exact Quantize is extra.
- Skip Cycle: the cycle strip is orange, not striped, and drawing it from right to left does not switch it on. Press `=`.
- No Smart Tempo or Audio File Editor, so their keys do nothing.
- The yellow cycle strip is thin and at the bottom of the ruler. It turns grey while Cycle is off.
- There are two playheads: the grey one with the handle shows where playing starts, the white one runs.
- Piano roll: no line for the velocity inside the notes, only their colour. The keyboard is wider and the ruler higher than in Logic, REAPER fixes both. The bar with the region name is off, View > Region Lane shows it at the bottom.
- Piano roll: holding Shift while you change the length of several notes does not give them the same end.
- Browser: a click on a sound loads it instead of playing a preview, plug-ins of other makers have none. There is no search for similar sounds.
- One position number in the display instead of separate fields. The word KEEP is BEATS or TIME here.
- No master volume slider with a meter in the control bar: REAPER's transport has none. The master is at the right end of the mixer and in the inspector.
- Zoom has buttons for smaller and larger instead of two sliders.
- Long names in the mixer fade out instead of being shortened.
- Mixer: a silent track shows `-inf` in its peak field, Logic leaves it empty. Volumes between -10 and +10 dB have two decimals. A selected strip stays dark behind fader and meter. All three are drawn by REAPER itself.
- Track headers: the level runs behind the round thumb of the volume, as in Logic. It can be seen through the thumb. A thin line stays at the highest level for two seconds. REAPER draws its own meters on top of everything, so a script tells the theme the levels, up to 30 times a second. While tracks sound this takes more processing power than REAPER's meters, and no more in silence. In a test on a screen of 1920 x 1080 the windows of REAPER needed 15 instead of 6 % of one processor core with 10 sounding tracks, 21 instead of 7 % with 50 or 100, and 26 instead of 8 % with 300. Most of it is there from the first tracks on, because only the headers in the window are drawn: so there is no number of tracks from which on one way is better. If your computer has no power left while it plays, REAPER's meters give back a tenth to a fifth of one core. A track in the red does not stay red until you click it, as it does in the mixer. There is room for 96 tracks from the first one in the window on, where the largest group of hidden tracks does not count. Tracks further down have REAPER's meter: that happens only in a very large project with several pinned tracks or closed track stacks. If you want REAPER's meters instead, choose *Across the round thumb* in the setup, or install with `--no-level`: then the level crosses the middle of the thumb, and a grey rail stands there where there is no level.
- Automation lanes: the text is yellow for volume and green for pan as in Logic, and white for everything else. REAPER does not tell the theme more. The slider, the power switch and the red record button are extras of REAPER.
- Inspector: no Pitch Source, Default Region Type, Internal MIDI In, MIDI Out Channel, Clip Length, Q-Flam or Flex. Flex has a panel of its own, for the rest REAPER has nothing like it. Reverse and Velocity Scale are extra. The faders go up to +12 dB, so 0 dB sits a little lower than in Logic.
- Mixer: the meter numbers go in equal steps (0, 6, 12 ... 60), because REAPER's meters are linear.
- The regions of a muted track, and of all others while one is soloed, are dark in their own colour instead of grey. REAPER has one setting for regions and lane together: with grey regions the lane would be black and dark track colours could not be seen any more.
- Menus: the keys have the same white as the entries (grey in Logic), the corners are square and some letters are underlined. Windows: a check box has a cross instead of a blue field with a tick, the OK button is not blue, all rows of a list have one colour. REAPER draws these, a theme can only colour them.

## Not tested

- Recording from a real microphone or MIDI keyboard. All tests ran without sound hardware.
- macOS and Windows, apart from the short test in `ci/smoke.py`. The sound folders of the synthesizers there come from their manuals.
- Your real screen with i3. All tests ran on a hidden screen.

## For changes

- Your own colours, sizes and pictures: [CUSTOMIZING.md](CUSTOMIZING.md)
- Working on ReaPertino itself, with a map of all folders: [CONTRIBUTING.md](CONTRIBUTING.md)

Sources and names: [NOTICE.md](NOTICE.md).
