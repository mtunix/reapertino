# Keys

Logic's keys on this keyboard: **Ctrl** = Command, **Alt** = Option, **Super** = Control. Super is the key with the Windows logo, REAPER calls it Logo in its menus on Linux.

≈ does nearly the same. ◐ does only a part of it. No mark: does the same as in Logic.
*Classic* follows Logic 11.2 or 12.3, as you choose in the setup, *Dark 13* follows Logic 13. Most keys are equal; where they differ, the row says which one it is.

Print this page from a Markdown viewer, or press **Shift+/** in REAPER for the full list.

## The most used

| | | | |
|---|---|---|---|
| Space | Play / stop | R | Record |
| Enter | Back to the beginning | , . | One bar back / forward |
| C | Cycle on/off | U | Cycle around the selection |
| K | Metronome | X | Mixer |
| M | Mute track | S | Solo track |
| Ctrl+T | Split at the playhead | Ctrl+J | Join |
| Ctrl+R | Repeat | Ctrl+Z | Undo |
| P | Piano roll | A | Automation |
| Z | Zoom to the selection and back | Ctrl+arrows | Zoom |
| Ctrl+D | New track, same settings | Q | Quantize |
| Delete | Delete regions | Ctrl+S | Save |

## Play and record

| Key | Does | |
|---|---|---|
| Space | Play or Stop | starts at the left locator while the cycle is on; stop leaves the playhead where it is |
| R | Record | arms the selected track when none is armed; starts at the left locator while the cycle is on |
| Keypad * | Record/Record Toggle |  |
| Ctrl+. | Discard recording and go back | stops, deletes the new recording, playhead returns to where recording began |
| Shift+R | Flashback Capture as Recording | ◐ MIDI only, for armed or selected tracks |
| Keypad Enter | Play |  |
| Keypad . | Pause |  |
| Keypad 0 | Stop | second press returns to the cycle start or the project start |
| Shift+Keypad Enter | Play from Left Window Edge |  |
| Shift+Space | Play from Selection | marquee or selected regions |
| Enter | Go to Beginning |  |
| Alt+Enter | Go to End of Last Region |  |
| , | Rewind | one bar |
| . | Forward | one bar |
| Shift+, | Fast Rewind | eight bars |
| Shift+. | Fast Forward | eight bars |
| Super+. | Forward by Transient | ◐ next transient inside the selected regions |
| Super+, | Rewind by Transient | ◐ previous transient inside the selected regions |
| / | Go to Position |  |
| Super+Home | Go to Selection Start |  |
| Super+End | Go to Selection End |  |
| K | Toggle Metronome Click |  |
| Shift+K | Toggle Count-in | needs SWS (installed) |
| Keypad / | Toggle Replace | new recordings cut away what lies under them |

## Cycle and markers

| Key | Does | |
|---|---|---|
| C | Toggle Cycle Mode |  |
| Ctrl+U | Cycle exactly around the selection |  |
| U | Cycle around the selection, whole bars | rounds each end to the nearest bar |
| = | Skip Cycle | playing jumps over the area between the locators. REAPER does not tell the = of the keypad from the other one |
| Super+Shift+, | Go to Left Locator |  |
| Super+Shift+. | Go to Right Locator |  |
| Ctrl+Shift+. | Move the cycle right by its length |  |
| Ctrl+Shift+, | Move the cycle left by its length |  |
| Ctrl+Alt+Shift+. | Double Cycle Length |  |
| Ctrl+Alt+Shift+, | Halve Cycle Length |  |
| Ctrl+Super+Alt+I | Set Punch In Locator by Playhead | ≈ punch range and cycle range are the same in REAPER |
| Ctrl+Super+Alt+Shift+I | Set Punch In Locator by Rounded Playhead | ≈ punch range and cycle range are the same in REAPER |
| Ctrl+Super+Alt+O | Set Punch Out Locator by Playhead | ≈ punch range and cycle range are the same in REAPER |
| Ctrl+Super+Alt+Shift+O | Set Punch Out Locator Point by Rounded Playhead | ≈ punch range and cycle range are the same in REAPER |
| Ctrl+Super+Alt+P | Toggle Autopunch Mode | ≈ punches in the cycle range |
| Alt+' | Create Marker | on the nearest bar |
| Super+Alt+' | Create Marker Without Rounding |  |
| Alt+Shift+' | Create Marker for Region/Marquee Selection | ≈ makes an arrangement marker (REAPER: region) as long as the marquee, or one for each selected region with its name and colour |
| Alt+Backspace | Delete Marker | marker at the playhead |
| Shift+' | Rename Marker | ≈ renames the marker at or before the playhead |
| Alt+/ | Go to Marker Number | asks for the number |
| Alt+, | Go to Previous Marker and Set Locators |  |
| Alt+. | Go to Next Marker and Set Locators |  |
| Keypad 1 ... 9 | Go to marker 1 ... 9 |  |
| Super+Keypad 0 ... 9 | Go to marker 10 ... 19 |  |
| Super+Alt+C | Set Locators by Marker and Enable Cycle |  |
| Super+Alt+, | Set Locators by Previous Marker and Enable Cycle |  |
| Super+Alt+. | Set Locators by Next Marker and Enable Cycle |  |

## Tracks

| Key | Does | |
|---|---|---|
| Up | Select Previous Track |  |
| Down | Select Next Track |  |
| Shift+Up | Extend Track Selection Up |  |
| Shift+Down | Extend Track Selection Down |  |
| Ctrl+Alt+N | New Tracks |  |
| Ctrl+Alt+A | New Audio Track |  |
| Ctrl+Alt+S | New Software Instrument Track | choose its sound in the Library |
| Ctrl+Alt+X | New External MIDI Track | ≈ plays from every MIDI keyboard while it is selected; choose its MIDI output in the routing window |
| Ctrl+D | New Track with Duplicate Settings | no regions, no automation |
| Ctrl+Alt+Shift+D | New Track with Duplicate Settings and Content |  |
| Ctrl+Backspace | Delete Track | Ctrl+Delete does the same |
| Ctrl+Super+T | Search and Select Track | ≈ track manager with a filter field |
| Shift+Enter | Rename Track |  |
| Ctrl+Shift+D | Create Track Stack | ≈ new folder track around the selected tracks |
| Ctrl+Shift+F | Create Folder Stack | ≈ new folder track around the selected tracks |
| Ctrl+Shift+G | Create Summing Stack | a REAPER folder sums its tracks |
| Ctrl+Shift+U | Flatten Stack | ≈ the folder track goes, its tracks stay |
| Ctrl+Super+Right | Open Track Stack |  |
| Ctrl+Super+Left | Close Track Stack |  |
| Super+Alt+H | Hide/Show Selected Tracks | ≈ they disappear at once; H shows and hides them |
| H | Toggle Hide View |  |
| Super+Shift+H | Unhide All Tracks |  |
| Super+Alt+Shift+1 | Toggle Hide Group 1 | ≈ they appear and disappear at once, as with Super+H |
| Super+Alt+Shift+2 | Toggle Hide Group 2 | ≈ they appear and disappear at once, as with Super+H |
| Super+Alt+Shift+3 | Toggle Hide Group 3 | ≈ they appear and disappear at once, as with Super+H |
| Super+Alt+Shift+4 | Toggle Hide Group 4 | ≈ they appear and disappear at once, as with Super+H |
| Super+Alt+Shift+5 | Toggle Hide Group 5 | ≈ they appear and disappear at once, as with Super+H |
| Super+Alt+Shift+6 | Toggle Hide Group 6 | ≈ they appear and disappear at once, as with Super+H |
| Super+Alt+Shift+7 | Toggle Hide Group 7 | ≈ they appear and disappear at once, as with Super+H |
| Super+Alt+Shift+8 | Toggle Hide Group 8 | ≈ they appear and disappear at once, as with Super+H |
| Super+Alt+Shift+9 | Toggle Hide Group 9 | ≈ they appear and disappear at once, as with Super+H |
| Super+Alt+R | Toggle Track Record Enable |  |
| M | Track Mute |  |
| S | Track Solo |  |
| Super+I | Track Input Monitoring |  |
| Alt+S | Clear/Recall Solo |  |
| Super+Alt+Shift+S | Engage Solo Tracks (Channel Strips) of Selected Regions |  |
| Super+Shift+M | Mute Off for All |  |
| Ctrl+Super+B | Bounce Tracks in Place | ≈ new audio track on top, the original is muted |
| Ctrl+Alt+Shift+C | Color Tracks by Region Color |  |
| Ctrl+Alt+Shift+N | Name Tracks by Region Name |  |
| Ctrl+Super+Alt+N | New Track Alternative |  |
| Ctrl+Super+Alt+D | Duplicate Track Alternative |  |
| Ctrl+Super+Alt+Enter | Rename Track Alternative |  |
| Super+Alt+Up | Activate Next Track Alternative | after the last comes the first |
| Super+Alt+Down | Activate Previous Track Alternative |  |
| Super+Alt+A | Show/Hide Inactive Track Alternatives | for the selected tracks |
| Ctrl+Super+Alt+Delete | Delete Inactive Track Alternatives |  |

## Mixer and plug-ins

| Key | Does | |
|---|---|---|
| X | Show/Hide Mixer |  |
| Ctrl+2 | Open Mixer | ≈ the same mixer, no second window |
| V | Show/Hide All Plug-in Windows | ≈ the plug-in windows that are open |
| Ctrl+Super+P | Search and Add Plug-in | FX browser |
| ] | Next plug-in setting | ≈ preset of the focused plug-in, else of the instrument on the track |
| [ | Previous plug-in setting | ≈ preset of the focused plug-in, else of the instrument on the track |
| Ctrl+Alt+C | Copy Channel Strip Setting | ≈ plug-ins only, no volume or sends; needs SWS (installed) |
| Ctrl+Alt+V | Paste Channel Strip Setting | ≈ plug-ins only, no volume or sends; needs SWS (installed) |
| Shift+] | Next Channel Strip Setting of Focused Track | ≈ plug-ins only, no volume or sends; in the order of the menu |
| Shift+[ | Previous Channel Strip Setting of Focused Track | ≈ plug-ins only, no volume or sends; in the order of the menu |
| Shift+G | Enable/Disable Groups |  |
| Alt+Shift+G | Show/Hide Groups Window | ≈ grouping matrix |
| Ctrl+Super+G | Create Group for Selected Channel Strips/Tracks | ≈ opens the grouping window |
| Ctrl+Shift+M | Show/Hide Output Track | master track |
| Ctrl+L | Learn new Controller Assignment | for the plug-in knob touched last |

## Regions: select

| Key | Does | |
|---|---|---|
| Left | Select previous region | on the same track |
| Right | Select next region | on the same track |
| Shift+Left | Add previous region to the selection |  |
| Shift+Right | Add next region to the selection |  |
| Shift+Home | Select first region | on the track of the selection |
| Shift+End | Select last region | on the track of the selection |
| Ctrl+A | Select All | all regions |
| Shift+D | Deselect All | ≈ tracks too |
| Shift+I | Invert Selection |  |
| Shift+F | Select All Following |  |
| Super+Shift+F | Select All Following of Same Track/Pitch |  |
| Shift+L | Select All Inside Locators |  |
| Shift+O | Select Overlapped Regions |  |
| Shift+M | Select Muted Regions |  |
| Shift+C | Select Same-Colored Regions |  |
| Shift+E | Select Equal Regions | ≈ the same file or notes, and the same length |
| Shift+S | Select Similar Regions | ≈ the same file or notes, any length |
| Shift+P | Select Same Subpositions |  |
| Alt+Shift+A | Select All Aliases of Region |  |

## Regions: edit

| Key | Does | |
|---|---|---|
| Ctrl+Z | Undo |  |
| Ctrl+Shift+Z | Redo |  |
| Ctrl+Alt+Z | Undo History *(Classic, Logic 11.2)* |  |
| Ctrl+Super+Alt+Z | Undo History *(Classic, Logic 12.3; Dark 13)* |  |
| Ctrl+X | Cut | selected regions, else what was clicked last |
| Ctrl+C | Copy | selected regions, else what was clicked last |
| Ctrl+V | Paste | at the playhead |
| Ctrl+Shift+V | Paste Replace |  |
| Backspace or Delete | Delete | marquee, automation points, regions, then empty selected tracks |
| Ctrl+R | Repeat Regions | ≈ one copy per press, no dialog |
| Ctrl+Super+Alt+Shift+A | Convert Alias to a Region Copy | MIDI regions that share their notes |
| L | Loop Regions On/Off *(Classic)* | repeats until the next region on the track or the project end |
| Super+Alt+L | Convert Loops to Regions *(Classic)* | ≈ for regions looped with the key L |
| Super+Alt+L | Loop Regions On/Off *(Dark 13)* | repeats until the next region on the track or the project end |
| Ctrl+Super+L | Convert Loops to Regions *(Dark 13)* | ≈ for regions looped with Super+L |
| Ctrl+Super+Alt+M | Convert to MIDI Region | for pattern regions of the Step Sequencer |
| Ctrl+T | Split Regions at Playhead Position | selected regions |
| Ctrl+Alt+T | Split Regions at Locators or Marquee |  |
| Ctrl+J | Join Regions | ≈ "glue": audio becomes a new file; each track by itself |
| J | Join Regions per Track | ≈ "glue": audio becomes a new file |
| Super+M | Mute regions on/off |  |
| Q | Quantize Selected Regions | ≈ note starts in MIDI regions, start of audio regions; to the grid of the arrange window |
| Ctrl+Page Down | Lock SMPTE Position | ≈ locks the regions completely |
| Ctrl+Page Up | Unlock SMPTE Position |  |
| Super+Alt+Shift+R | Reverse On/Off |  |
| Alt+Up | Transpose +1 semitone |  |
| Alt+Down | Transpose -1 semitone |  |
| Alt+Shift+Up | Transpose +12 semitones |  |
| Alt+Shift+Down | Transpose -12 semitones |  |
| Alt+Right | Nudge Region Position Right by Nudge Value |  |
| Alt+Left | Nudge Region Position Left by Nudge Value |  |
| Alt+Shift+Right | Nudge Region Length Right by Nudge Value |  |
| Alt+Shift+Left | Nudge Region Length Left by Nudge Value |  |
| Super+Alt+Right | Slip Right by Nudge Value |  |
| Super+Alt+Left | Slip Left by Nudge Value |  |
| Ctrl+Super+Alt+Right | Rotate Right by Nudge Value | an audio region stays one region |
| Ctrl+Super+Alt+Left | Rotate Left by Nudge Value | an audio region stays one region |
| Super+Alt+M | Set Nudge Value to Bar |  |
| Super+Alt+B | Set Nudge Value to Beat |  |
| Super+Alt+D | Set Nudge Value to Division | REAPER's grid; the value at the start |
| Super+Alt+T | Set Nudge Value to Tick | 1/3840 note |
| Super+Alt+F | Set Nudge Value to SMPTE Frame |  |
| Super+Alt+S | Set Nudge Value to Sample |  |
| Super+Alt+1 | Set Nudge Value to 1 ms |  |
| Super+Alt+0 | Set Nudge Value to 10 ms |  |
| ; | Move region to the playhead |  |
| Shift+; | Move region to the playhead, select the next |  |
| Ctrl+Super+Alt+Shift+T | Move Selected Regions to Focused Track |  |
| Ctrl+[ | Set Region Start to Playhead Position |  |
| Ctrl+] | Set Region End to Playhead Position |  |
| Super+] | Trim Region End to Next Transient | ≈ audio regions; grows four seconds at most for the search |
| Super+[ | Trim Region End to Previous Transient | ≈ audio regions |
| Super+Shift+] | Trim Region Start to Next Transient | ≈ audio regions |
| Super+Shift+[ | Trim Region Start to Previous Transient | ≈ audio regions; grows four seconds at most for the search |
| Alt+[ | Shuffle Left |  |
| Alt+] | Shuffle Right |  |
| \\ | Remove Overlaps |  |
| Alt+\ | Trim Regions to Fill within Locators |  |
| Super+\ | Set Optimal Region Lengths Rounded by Bar | ≈ audio regions grow only as far as their file goes |
| Shift+\ | Trim Region End to Next Region |  |
| Ctrl+\ | Crop regions to locators or marquee |  |
| Super+B | Bounce Regions in Place |  |
| Super+Alt+E | Convert Regions to New Sampler Track | ≈ each zone is one ReaSamplOmatic5000; from regions or from their hits |
| Super+Alt+Shift+D | Drum Replacement/Doubling | ≈ no preview, and the sound has to be chosen in the Library |
| Super+Alt+G | Normalize Region Gain |  |
| Super+G | Apply Normalize Region Gain Again |  |
| Super+Alt+Shift+X | Remove Silence from Audio Region |  |
| Super+Alt+X | Apply Default Crossfade | ◐ only where regions already overlap |
| Ctrl+Alt+L | Time Stretch Region Length to Locators |  |
| Ctrl+Alt+B | Time Stretch Region Length to Nearest Bar |  |
| Ctrl+Alt+Shift+R | Move Region to Recorded Position | for files with a time stamp |
| Ctrl+Alt+F | Convert Regions to New Audio Files | ≈ "glue" |
| Alt+Shift+C | Color Regions by Track Color |  |
| Alt+Shift+N | Name Regions by Track Name |  |
| Shift+N | Rename Regions | asks for the name; for several regions a number at its end counts up |
| Shift+W | Open in External Sample Editor | ≈ the editor has to be set in Preferences once |
| Ctrl+G | Toggle Snap to Grid |  |
| Ctrl+Super+X | Cut Section Between Locators | also cuts and moves locked regions, like the other section commands |
| Ctrl+Super+V | Insert Section at Playhead | what was cut with Ctrl+Super+X or copied with Copy Section, also its automation, tempo and markers |
| Ctrl+Super+I | Insert Silence Between Locators | also divides and moves locked regions, like the other section commands |
| Ctrl+Super+R | Repeat Section Between Locators | the section commands (cut, silence, repeat) also cut and move locked regions |
| Super+Alt+Shift+T | Create Time Signature Change |  |
| Super+Alt+Shift+F | Flex On/Off *(Dark 13)* | ≈ opens the Flex panel first when it is closed |
| Super+Alt+Shift+F | Flex/Follow Tempo On/Off *(Classic)* | ≈ opens the Flex panel first when it is closed; the tempo part is missing |

## Takes

| Key | Does | |
|---|---|---|
| Ctrl+Shift+Down | Select Next Take or Comp | classic takes and fixed lanes |
| Ctrl+Shift+Up | Select Previous Take or Comp | classic takes and fixed lanes |
| Alt+F | Un/disclose Take Folder | ≈ classic takes: for the whole project |
| Alt+Q | Quick swipe comping on/off | ≈ switches the track to fixed lanes, where swiping makes the comp |
| Alt+Shift+U | Flatten Take Folder | keeps the active take |
| Alt+U | Flatten and Merge Take Folder |  |
| Alt+Shift+Backspace | Delete Take or Comp | ≈ classic takes; a region with one take stays |
| Shift+T | Rename Take or Comp | the active take of the region |
| Ctrl+Super+Shift+F | Pack Take Folder | selected regions on one track become takes |
| Ctrl+Super+Shift+U | Unpack Take Folder to New Tracks |  |
| Ctrl+Super+U | Unpack Take Folder to Existing Tracks | ≈ always makes new tracks |

## Automation

| Key | Does | |
|---|---|---|
| A | Hide/Show Track Automation |  |
| Ctrl+Super+Shift+O | Set All Tracks to Automation Off | bypasses all automation until one of the next three keys; every track stays as loud as it is at the playhead |
| Ctrl+Super+Shift+R | Set All Tracks to Automation Read |  |
| Ctrl+Super+Shift+T | Set All Tracks to Automation Touch |  |
| Ctrl+Super+Shift+L | Set All Tracks to Automation Latch |  |
| Ctrl+Super+O | Selected tracks: automation Off/Read | ◐ REAPER's "trim/read" still plays the curve |
| Ctrl+Super+A | Selected tracks: automation Latch/Read |  |
| Ctrl+Y | Automation: Cycle Through Used Parameters |  |
| Ctrl+Shift+Y | Automation: Display Off |  |
| Ctrl+Super+Backspace | Delete Visible Automation on Selected Track |  |
| Ctrl+Super+Shift+Backspace | Delete All Automation on Selected Track |  |
| Super+Backspace | Delete Redundant Automation Points | for the selected lane |
| Ctrl+Super+Shift+1 | Create 1 Track Automation Point at Region Borders | ≈ one point per border on the visible automation lines of the selected regions |
| Ctrl+Super+1 | Create 1 Track Automation Point at Every Region Border | ≈ one point per border on the visible automation lines of the selected tracks |
| Ctrl+Super+Shift+2 | Create 2 Track Automation Points at Region Borders | ≈ two points per border, 5 ms apart |
| Ctrl+Super+2 | Create 2 Track Automation Points at Every Region Border | ≈ two points per border, 5 ms apart |

## View and zoom

| Key | Does | |
|---|---|---|
| Ctrl+Right | Zoom Horizontal In |  |
| Ctrl+Left | Zoom Horizontal Out |  |
| Ctrl+Down | Zoom Vertical In |  |
| Ctrl+Up | Zoom Vertical Out |  |
| Z | Zoom to fit selection or everything, and back | in time and track heights, the next press goes back |
| Super+Shift+Z | Zoom to fit the locators |  |
| Alt+Z | Navigation: Back |  |
| Alt+Shift+Z | Navigation: Forward |  |
| Ctrl+Super+Alt+1 | Recall Zoom 1 |  |
| Ctrl+Super+Alt+2 | Recall Zoom 2 |  |
| Ctrl+Super+Alt+3 | Recall Zoom 3 |  |
| Ctrl+Super+Alt+Shift+1 | Save as Zoom 1 | kept in the project |
| Ctrl+Super+Alt+Shift+2 | Save as Zoom 2 | kept in the project |
| Ctrl+Super+Alt+Shift+3 | Save as Zoom 3 | kept in the project |
| Super+Z | Toggle Zoom Focused Track or Row |  |
| Ctrl+Super+Alt+Down | Individual Track Zoom In *(Classic, Logic 11.2)* |  |
| Ctrl+Alt+Down | Individual Track Zoom In *(Classic, Logic 12.3; Dark 13)* |  |
| Ctrl+Super+Alt+Up | Individual Track Zoom Out *(Classic, Logic 11.2)* |  |
| Ctrl+Alt+Up | Individual Track Zoom Out *(Classic, Logic 12.3; Dark 13)* |  |
| Ctrl+Super+Alt+Z | Toggle Individual Track Zoom *(Classic, Logic 11.2)* |  |
| Ctrl+Alt+Z | Toggle Individual Track Zoom *(Classic, Logic 12.3; Dark 13)* |  |
| Ctrl+Super+Alt+Backspace | Reset Individual Track Zoom *(Classic, Logic 11.2)* |  |
| Ctrl+Alt+Backspace | Reset Individual Track Zoom *(Classic, Logic 12.3; Dark 13)* |  |
| Super+Alt+Backspace | Individual Track Zoom Reset for All Tracks *(Classic, Logic 11.2)* |  |
| Ctrl+Alt+Shift+Backspace | Individual Track Zoom Reset for All Tracks *(Classic, Logic 12.3; Dark 13)* |  |
| Ctrl+= | Waveform Vertical Zoom In |  |
| Ctrl+- | Waveform Vertical Zoom Out |  |
| Page Up | Page Up |  |
| Page Down | Page Down |  |
| Home | Page Left |  |
| End | Page Right |  |
| ` | Catch Playhead Position |  |
| Super+` | Scroll in Play |  |
| Shift+` | Scroll to Selection |  |
| G | Show/Hide Global Tracks | ≈ the lanes in the ruler |
| Ctrl+Shift+K | Show/Hide Marker Track |  |
| ' | Show/Hide Marker Track Only | ◐ leaves the other lanes alone |
| Ctrl+Shift+A | Show/Hide Arrangement Track | ≈ REAPER's project regions |
| Ctrl+Shift+T | Show/Hide Tempo Track | tempo curve on the master track |
| Ctrl+Shift+O | Show/Hide Movie Track | ≈ video window |

## Windows

| Key | Does | |
|---|---|---|
| Ctrl+Alt+O | Open Movie | ≈ shows or hides the video window |
| Ctrl+Alt+K | Show/Hide Step Input Keyboard | ≈ virtual keyboard; Alt+I in the piano roll switches step input on |
| P | Show/Hide Piano Roll | for the selected MIDI region |
| Tab | Cycle Through Window Views | ≈ goes to and fro between tracks and piano roll |
| Shift+Tab | Cycle Through Window Views (counterclockwise) | ≈ goes to and fro between tracks and piano roll |
| Ctrl+1 | Open Main Window | ≈ the keys go to the tracks |
| Ctrl+` | Cycle Through Windows | ≈ goes through the open plug-in windows |
| Ctrl+Shift+` | Cycle Through Windows (counterclockwise) | ≈ goes through the open plug-in windows |
| T | Show Tool Menu | ≈ the tools of the row above the tracks; T T takes the pointer |
| Alt+Page Down | Set Next Tool or Edit Mode | ≈ the tools of the row above the tracks |
| Alt+Page Up | Set Previous Tool or Edit Mode | ≈ the tools of the row above the tracks |
| Ctrl+4 | Open Piano Roll | for the selected MIDI region |
| E | Show/Hide Editor | ≈ always the piano roll |
| N | Show/Hide Score Editor |  |
| Ctrl+5 | Open Score Editor |  |
| Ctrl+7 | Open Event List |  |
| I | Show/Hide Inspector |  |
| Alt+Shift+R | Region Inspector Float | ≈ region properties window |
| Alt+E | Show/Hide Event Float | ≈ opens the item properties window |
| F | Show/Hide Browsers *(Classic)* | ≈ Media Explorer |
| O | Show/Hide Loop Browser *(Classic)* | a view of the library |
| Y | Show/Hide Library *(Classic)* |  |
| B | Show/Hide Browser *(Dark 13)* | the Library |
| Y | Show/Hide Smart Controls *(Dark 13)* |  |
| B | Show/Hide Smart Controls *(Classic)* |  |
| Ctrl+3 | Open Step Sequencer |  |
| Alt+B | Show Both, Live Loops Grid and Tracks View *(Classic)* | ≈ in a panel at the bottom, the tracks stay |
| Alt+L | Show Both, Live Loops Grid and Tracks View *(Dark 13)* | ≈ in a panel at the bottom, the tracks stay |
| F | Show/Hide Flex Pitch/Time *(Dark 13)* | ≈ in a panel at the bottom, not in the tracks |
| Ctrl+F | Show/Hide Flex Pitch/Time *(Classic)* | ≈ in a panel at the bottom, not in the tracks |
| Alt+Shift+T | Open Tempo List |  |
| Ctrl+F | Search in Browser *(Dark 13)* | ≈ opens the library and types into its search field |
| O | Show/Hide Project Files *(Dark 13)* | ≈ project bay |
| Ctrl+8 | Open Project Audio | ≈ project bay |
| Ctrl+9 | Open Transform | notes only |
| Ctrl+Shift+R | Show Files in Finder | opens the folder of the file in the file manager |
| D | Show/Hide List Editors |  |
| Super+Shift+P | Show/Hide Note Pad | needs SWS (installed) |
| Alt+C | Show/Hide Colors | ≈ color picker for the selected track or region |
| Ctrl+K | Show/Hide Play Surface | virtual keyboard |
| Ctrl+0 | Open Environment | ◐ routing matrix |
| Ctrl+Super+Alt+T | Show/Hide Toolbar |  |
| Ctrl+, | Open Settings |  |
| Alt+K | Open Key Command Assignments | action list |
| Shift+/ | Show/Hide Quick Help | ≈ list of all keys and mouse actions |
| Ctrl+Super+F | Enter/Exit Full Screen |  |
| 1 ... 9 | Screenset 1 ... 9 | the layout you leave is kept by itself; the first time REAPER asks for a name (Enter) |

## File

| Key | Does | |
|---|---|---|
| Ctrl+N | New from Template | ◐ the default template, no chooser |
| Ctrl+Shift+N | New Empty Project | in a new tab |
| Ctrl+O | Open |  |
| Ctrl+S | Save |  |
| Ctrl+Shift+S | Save Project as |  |
| Ctrl+Alt+W | Close Project |  |
| Alt+P | Project Settings |  |
| Ctrl+I | Import |  |
| Ctrl+Shift+I | Import Audio File |  |
| Ctrl+B | Bounce |  |
| Ctrl+E | Export Track as Audio File | ≈ opens the render window, set to one file per selected track |
| Ctrl+Shift+E | Export All Tracks as Audio Files | ≈ opens the render window, set to one file per track |
| Ctrl+Alt+E | Export Selection as MIDI File | ≈ a window asks for the whole project or the selection |
| Ctrl+Q | Quit |  |

## Piano roll

| Key | Does | |
|---|---|---|
| Left | Select previous note |  |
| Right | Select next note |  |
| Shift+Left | Add previous note to the selection |  |
| Shift+Right | Add next note to the selection |  |
| Shift+Home | Select first note |  |
| Shift+End | Select last note |  |
| Shift+Up | Select Highest Notes |  |
| Shift+Down | Select Lowest Notes |  |
| Shift+F | Select All Following |  |
| Super+Shift+F | Select All Following of Same Track/Pitch |  |
| Shift+L | Select All Inside Locators |  |
| Shift+E | Select Equal Notes |  |
| Shift+S | Select Similar Notes | ◐ the same note names in every octave |
| Shift+P | Select Same Subpositions |  |
| Shift+H | Select Same Channels |  |
| Shift+O | Select Overlapped Notes | ≈ notes of the same pitch |
| Shift+M | Select Muted Notes |  |
| Ctrl+A | Select All |  |
| Shift+D | Deselect All |  |
| Shift+I | Invert Selection |  |
| Ctrl+Z | Undo |  |
| Ctrl+Shift+Z | Redo |  |
| Ctrl+X | Cut |  |
| Ctrl+C | Copy |  |
| Ctrl+V | Paste |  |
| Ctrl+Shift+V | Paste Replace |  |
| Backspace or Delete | Delete |  |
| Ctrl+R | Repeat Notes | ≈ one copy per press, directly behind the notes in whole beats |
| Q | Quantize Selected Notes | note starts to the grid |
| Ctrl+Alt+Q | Dequantize |  |
| Alt+Up | Transpose +1 semitone |  |
| Alt+Down | Transpose -1 semitone |  |
| Alt+Shift+Up | Transpose +12 semitones |  |
| Alt+Shift+Down | Transpose -12 semitones |  |
| Alt+Right | Nudge Note Position Right by Nudge Value | a division is the grid of the piano roll |
| Alt+Left | Nudge Note Position Left by Nudge Value | a division is the grid of the piano roll |
| Alt+Shift+Right | Nudge Note Length Right by Nudge Value | a division is the grid of the piano roll |
| Alt+Shift+Left | Nudge Note Length Left by Nudge Value | a division is the grid of the piano roll |
| = | Velocity +1 | ≈ |
| - | Velocity -1 | ≈ |
| Shift+= | Velocity +10 | ≈ |
| Shift+- | Velocity -10 | ≈ |
| Ctrl+J | Join Notes |  |
| Ctrl+T | Split Notes at Playhead Position |  |
| Ctrl+Alt+T | Split Notes at Locators or Marquee |  |
| Super+M | Mute notes on/off |  |
| ; | Move note to the playhead |  |
| Shift+; | Move note to the playhead, select the next |  |
| Ctrl+[ | Set Note Start to Playhead Position |  |
| Ctrl+] | Set Note End to Playhead Position |  |
| \\ | Trim note overlaps | ≈ no gap |
| Shift+\ | Trim note ends to the next note | ≈ legato, no gap |
| Alt+D | Delete Duplicated MIDI Events | ≈ among the selected notes |
| Ctrl+G | Toggle Snap to Grid |  |
| Ctrl+U | Cycle exactly around the selection | selected notes |
| U | Cycle around the selection, whole bars | selected notes, each end rounded to the nearest bar |
| Ctrl+Right | Zoom Horizontal In |  |
| Ctrl+Left | Zoom Horizontal Out |  |
| Ctrl+Down | Zoom Vertical In |  |
| Ctrl+Up | Zoom Vertical Out |  |
| Z | Zoom to fit selection or everything, and back |  |
| Page Up | Page Up | ≈ scrolls a part of a page |
| Page Down | Page Down | ≈ scrolls a part of a page |
| Home | Page Left | ≈ scrolls a part of a page |
| End | Page Right | ≈ scrolls a part of a page |
| ` | Catch Playhead Position |  |
| Alt+O | Toggle MIDI Out (Note Preview) |  |
| Alt+I | Toggle MIDI In (Step Record) |  |
| A | Show/Hide Automation | the lanes under the notes |
| P | Show/Hide Piano Roll | closes the editor |
| Ctrl+W | Close Window |  |
| Tab | Cycle Through Window Views | ≈ goes to and fro between tracks and piano roll |
| Shift+Tab | Cycle Through Window Views (counterclockwise) | ≈ goes to and fro between tracks and piano roll |
| Ctrl+1 | Open Main Window | ≈ the keys go to the tracks |
| Alt+E | Show/Hide Event Float | ≈ the window for a note or event |
| E | Show/Hide Editor | closes the editor |
| Ctrl+4 | Open Piano Roll |  |
| Ctrl+5 | Open Score Editor |  |
| N | Show/Hide Score Editor | switches to the score, Ctrl+4 goes back |
| Ctrl+7 | Open Event List |  |
| Ctrl+9 | Open Transform | notes only |

## Mouse

| Do this | Result |
|---|---|
| Alt-drag a region or note | copies it |
| Alt+Shift-drag a region | copy that shares its MIDI notes (alias) |
| Ctrl-drag | marquee; with Shift: add to it |
| Ctrl+Alt-drag a region | slips its content |
| Ctrl+Alt-click a region | marquee over the whole region |
| Shift-double-click a region | selects all regions of the track |
| Click a marquee | splits the regions at its borders |
| Shift-click a marquee | its nearer edge goes there; with Alt too: the other edge |
| Alt-drag a marquee | copies what is inside it |
| Alt-drag on empty space | zooms to that part; Alt-click goes back |
| Drag on empty space | rubber band; with Shift: add to the selection |
| Right-click empty space > Create MIDI Region | one bar long, on that track and at that bar |
| Drag in the ruler | sets the cycle range and switches the cycle on; with Alt: zoom |
| Click the yellow or grey cycle strip | cycle on/off |
| Alt-click the flag of a marker | the playhead goes to it |
| Double-click an automation line | new point, also beside the line; drag a point to move it, Alt-drag copies it, Delete removes the selected ones |
| Click a region or empty space | selects or deselects, the playhead stays |
| Shift-click empty space, or click the ruler | moves the playhead; Shift-double-click plays from there |
| Piano roll: Ctrl-click or Ctrl-drag | new note (Logic's pencil); with Shift: several notes |
| Piano roll: Ctrl-drag a note up or down | its velocity |
| Piano roll: Shift-drag a note | up and down or sideways only; with Ctrl too: ignores the grid |
| Piano roll: double-click empty space | new note; on a note it does nothing (REAPER would erase it) |
| Wheel | scrolls; Shift: sideways; Alt: track height; Ctrl: time zoom |

To switch only the mouse, open the action list (Alt+K) and run "ReaPertino: Mouse actions: apply" or "... back to my old ones".

## Keys that i3 keeps

i3 uses Super+letter for itself, so some of Logic's Control keys never reach REAPER. These work instead:

| Logic | Here | Does |
|---|---|---|
| Super+R | Super+Alt+R | Toggle Track Record Enable |
| Super+Shift+R | Super+Alt+Shift+R | Reverse On/Off |
| Super+L | Super+Alt+L | Convert Loops to Regions *(Classic)*, Loop Regions On/Off *(Dark 13)* |
| Super+H | Super+Alt+H | Hide/Show Selected Tracks |
| Super+X | Super+Alt+Shift+X | Remove Silence from Audio Region |
| Super+A | Ctrl+Super+Alt+Shift+A | Convert Alias to a Region Copy |
| Super+F | Super+Alt+Shift+F | Flex On/Off *(Dark 13)*, Flex/Follow Tempo On/Off *(Classic)* |
| Super+S | Super+Alt+Shift+S | Engage Solo Tracks (Channel Strips) of Selected Regions |
| Super+Shift+T | Ctrl+Super+Alt+Shift+T | Move Selected Regions to Focused Track |
| Super+D | Super+Alt+Shift+D | Drum Replacement/Doubling |
| Super+E | Super+Alt+E | Convert Regions to New Sampler Track |
| Super+Shift+1 | Super+Alt+Shift+1 | Toggle Hide Group 1 |
| Super+Shift+2 | Super+Alt+Shift+2 | Toggle Hide Group 2 |
| Super+Shift+3 | Super+Alt+Shift+3 | Toggle Hide Group 3 |
| Super+Shift+4 | Super+Alt+Shift+4 | Toggle Hide Group 4 |
| Super+Shift+5 | Super+Alt+Shift+5 | Toggle Hide Group 5 |
| Super+Shift+6 | Super+Alt+Shift+6 | Toggle Hide Group 6 |
| Super+Shift+7 | Super+Alt+Shift+7 | Toggle Hide Group 7 |
| Super+Shift+8 | Super+Alt+Shift+8 | Toggle Hide Group 8 |
| Super+Shift+9 | Super+Alt+Shift+9 | Toggle Hide Group 9 |

Super+arrows, Super+1 ... 0 and Super+Space also stay with i3. Logic's Control-drag is not possible because i3 moves windows with it.

## Good to know

- **Esc** clears the marquee and keeps the cycle.
- **While there is a marquee**, these keys change it and not the regions: Left and Right move its end to the next note, transient or region border, with Shift its start. Alt+arrows move it by the nudge value, Alt+Up/Down change its first track, with Shift its last. Ctrl+[ and Ctrl+] take an edge to the playhead, Shift+Home/End move all of it by its length.
- In the piano roll, keys for playing, cycle, mixer, zoom and windows (Space, C, K, M, S, ...) work as in the arrange window. Keys that edit regions do nothing there. **Esc** closes a floating piano roll.
- While a plug-in window has the focus, only **Space** reaches REAPER. Click the arrange window for the other keys.
- **Delete** removes, in this order: the marquee, selected automation points, selected regions, empty selected tracks. Tracks and stacks with regions: Ctrl+Backspace or Ctrl+Delete.
- The keypad needs Num Lock.
- **Track icons** follow the name of the track ("Lead Vox", "Bassdrum", "Geige"). To pick one yourself: Functions menu, Assign Track Icon. To switch them off: View menu, Track Icons by Name. A track whose name says nothing takes the symbol of the stack it is in, "Lead double" in the stack "Vocals" for example; without one it shows the sound wave.
- Track icons end at track 264, later tracks show the sound wave.
- Keys of REAPER that have another meaning in Logic but no counterpart here are switched off, so nothing unexpected happens. All others still work.
