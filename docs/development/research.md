# ReaPertino: research

Date: 2026-12-23. REAPER 7.86 (Linux, X11), SWS 2.14.0.7, i3, one 1920x1080 screen at 100%.
This is where the project started. The first plan, the prototype and the drafts are in the history of the repository (`PLAN.md`, `evidence/`).

**This is the research from before the build.** Where building and testing showed something else, a line marked *Update* says so.
The final key mapping is `keymap/mapping.tsv`, the readable list is [KEYS.md](../../KEYS.md).

Research from later: [how REAPER keeps the categories of plug-ins](plugin-categories.md).

How to read the labels:

- **[tested]**: tried in an isolated copy of REAPER 7.86 on this laptop.
- **[doc]**: stated in official documentation, REAPER's own files or Apple's guide.
- **[seen]**: read off a picture or a web page. Good, but less exact.
- **[open]**: not checked, or not decided.

## 1. Short answer

It is feasible, and most of it needs no code beyond a theme and a keymap.

| Area | How close can it get | Means |
|---|---|---|
| Track headers | Very close | Theme (WALTER + images) |
| Mixer strips | Close | Theme |
| Control bar with LCD | Close; the display shows one position text, not separate bar and beat fields | Theme |
| Regions | Close: full track colour, own label and corners. Label and note colours are chosen by REAPER | Theme + preferences |
| Dark menus and dialogs | Colours only, layout stays REAPER's | Linux colour file |
| Key commands | About 135 commands map to REAPER actions, 9 of 10 well | Keymap + a few scripts |
| Piano Roll | Colours and keys, not the layout | Theme + keymap |
| Inspector on the left | Not possible with a theme. A script window could do it later | Script |
| Smart Controls, Library, Live Loops, Flex, Drummer | No equivalent | none |

**Recommendation:** build an own theme with a small generator instead of editing PNG files by hand, aim at the Logic 11/12 look first,
and generate a second colour variant for Logic 13. Put the keys in REAPER's normal Main section.

## 2. Which Logic?

Logic Pro 13 (November 2026) brought a redesign with glass-like controls. **[doc]** Logic 11 and 12 share one look. **[seen]**

| | Logic 11/12 | Logic 13 |
|---|---|---|
| Arrange background | about `#303030` | about `#16181A` |
| Track header | `#575757`, selected `#737373` | `#262626`, selected `#404040` |
| Control bar | light grey, about `#A6A6A6` | dark, round button groups |
| Can REAPER draw it | Yes, flat shapes | Colours and shapes yes, live glass blur no |

Colours were sampled from Apple's guide pictures, which are scaled and compressed. They are close, not exact.

The key commands also moved a little between versions. These are the changes that matter here. **[doc]**

| Command | Logic 11.2 | Logic 13 |
|---|---|---|
| Browser | `F` | `B` |
| Loop browser / project files | `O` loop browser | `O` project files |
| Smart Controls | `B` | `Y` |
| Library | `Y` | part of the browser |
| Loop region on/off | `L` | `Control-L` |
| Undo history | `Option-Command-Z` | `Control-Option-Command-Z` |
| Flex Pitch/Time | `Command-F` | `F` |
| Musical Typing / Play Surface | `Command-K` | `Command-K` |
| Individual track zoom | `Control-Option-Command` + arrows/`Z` | `Option-Command` + arrows/`Z` |
| Convert loops to regions | `Control-L` | `Control-Command-L` |
| Tracks / Live Loops views | `Option-V`, `Option-L`, `Option-N`, `Option-B` | `L`, `Option-L` |
| Detect tempo of a region | `Option-Shift-Command-T` | not in the list |
| Inspector | `I` | `I` (missing in Apple's key table, but on another page of the guide) |

## 3. What exists already

| Project | What it is | Use for us |
|---|---|---|
| [I Logic](https://forum.cockos.com/showthread.php?t=214879) (Blankfiles) | The known Logic theme, made for REAPER 6. First post last edited October 2023 | Look only. Its author does not allow changed versions to be shared |
| [I Logic Revisited](https://forum.cockos.com/showthread.php?t=286958) | Follow-up announced January 2024 | No download found. I could read page 1 of 4 only |
| [Logic Pro X key commands](https://stash.reaper.fm/v/41033) (Ekidio, 2021) | Keymap | Only 19 real assignments, plus the author's own script list |
| [ReaPersona](https://github.com/FmsJay/ReaPersona) | "Personas" for REAPER, active, GPL-3.0. Has a Logic persona: about 110 keys, a toolbar and a recoloured Default 7 | Good reference. It recolours REAPER, it does not rebuild Logic's layout |
| [shortcut-mapper](https://github.com/federico-pepe/shortcut-mapper) | MIT. Apple's key tables as JSON, 847 rows | Source for exact Logic keys. Several of its REAPER matches are wrong, see 6.4 |

None of them combines a Logic layout, a full keymap and Linux support.

## 4. What the theme engine can and cannot do

Official docs: [WALTER](https://www.reaper.fm/sdk/walter/walter.php), [image list](https://www.reaper.fm/sdk/walter/images.php).

### 4.1 Works

- WALTER lays out these panels: track, master track, envelope, mixer, master mixer, transport. **[doc]**
- `custom` elements (REAPER 7) add own boxes, texts and buttons, each with an action and an image. **[doc]**
- The number strip in the track colour works through `trackcolor_r/g/b`. **[tested]**
- Meter and volume in one pill works: transparent slider background, meter underneath. **[tested]**
- A level behind the thumb of the volume slider, when it is no meter for REAPER: bars made of `custom` elements. Theme parameters say how
  long they are, and `scripts/reapertino_header_level.lua` writes them. `TrackList_AdjustWindows(true)` shows the change and takes 0.04 ms,
  `ThemeLayout_RefreshAll` 4 ms.
  REAPER's own meters go in a line from `vuminvol` to `vumaxvol`. **[tested]**
- `M S R I` buttons with own "on" colours work. **[tested]**
- A transport as a light bar with a dark LCD in the middle, own metronome button included, works. **[tested]**
- Regions filled with the full track colour work. The theme needs `tinttcp 298`, as in Default 7. **[tested]**
- Dark menu bar on Linux works through a file `libSwell-user.colortheme` in REAPER's resource folder. **[tested]**
- The Default 7 mixer shows and can be docked in the test setup. FX slot images (`mcp_fxlist_*.png`) are documented. **[doc]**
- Fonts: REAPER ships Inter, which is close to Apple's San Francisco. **[tested]**

### 4.2 Pitfalls found

- Without `use_overlays 1` the play and record buttons stay invisible. **[tested]**
- Text in a narrow, tall element is turned by 90 degrees. The number strip needs enough width. **[tested]**
- The `.ReaperTheme` font entries end with a checksum: the sum of all bytes before it, modulo 256. **[tested]**
- The number text of the meter scale must be switched off for the pill look. **[tested]**
- Rounded region corners are an image trick (`item_bg.png` with corners in the background colour). The first try showed notches. **[open]**
  *Update:* solved, regions have clean 3 px corners.

### 4.3 Does not work

- REAPER's own meter behind the thumb of the volume slider. REAPER fills the whole place of a meter with `col_vuintcol` first, then
  draws the pictures, and all of it above every other element. Clear or missing `meter_bg_*`, `meter_strip_h` with alpha, other values
  of `col_vuintcol` and `col_vudoint`, gaps between the channels and `front` do not change that. **[tested]** A layout cannot know the
  volume either, so it cannot leave a gap for the thumb. **[doc]** So with `--no-level` the meter is a rail across the thumb, see
  `volume_thumb_across` in `theme/parts/tcp.py`. The way around it is in 4.1.
- A thumb that a script paints above the window (`JS_Composite` of js_ReaScriptAPI). Its source warns of flicker on Windows and says that
  nothing may be seen on macOS with Metal. **[doc]**, not tried.
- Moving or redesigning the arrange view, ruler, piano roll, menus and dialogs. Only colours, a few images and preferences apply. **[doc]**
- A docked inspector as in Logic. WALTER has no such panel. **[doc]**
- Separate LCD fields for bar and beat: `trans.status` is one text. **[doc]**
- EQ thumbnail: WALTER has no element for it. **[doc]**

## 5. Legal

- **Apple's San Francisco font** may only be used for mock-ups of software for Apple's systems ([Apple's licence](https://developer.apple.com/fonts/)). So: Inter.
- **Apple's icons and pictures** are not used. All icons get drawn by our own code.
- **Default 7**: its `rtconfig.txt` says LGPL v2 or later. I found no licence for its images. The build therefore reads them from
  your own REAPER installation. For private use this is no issue; ask Cockos before publishing the built theme file.
- **ReaPersona** is GPL-3.0. We copy nothing from it.
- "Logic Pro" is Apple's trademark. A published version would need a neutral name.

## 6. Key commands

### 6.1 Modifier keys

| Logic (Mac) | REAPER on Linux | Value in the keymap file |
|---|---|---|
| Command | Ctrl | 8 |
| Option | Alt | 16 |
| Shift | Shift | 4 |
| Control | Super | 32 |

A key line is `KEY <1 + modifiers> <key code> <action> <section>`. **[tested]**

### 6.2 Facts about REAPER's keymap

- Command `0` removes a factory shortcut: `KEY 1 82 0 0`. **[tested]**
- *Update:* REAPER stores Shift+digit as a character, so its own Shift+digit shortcuts never fire on a US keyboard under Linux. The key maps handle this. **[tested]**
- Linux needs its own codes for arrows and similar keys: Left 32805, Up 32806, Right 32807, Down 32808. A keymap exported on a Mac does not
  work for these. **[tested]**
- **All 138 drafted key combinations were pressed in REAPER and all fired**, keypad and Super combinations included. **[tested]**
- Alternative key layers ("alt 1-16") are a poor fit: they do not survive a restart, and they inherit the factory keys rather than your own. **[tested]**

### 6.3 Conflict with i3

i3 uses Super as its own modifier, so REAPER never sees the combinations i3 has bound. Logic's main areas use Control in 160 key combinations.
i3 takes 32 of them, and only three of those are in the mapping:

| Logic | Meaning | Way out |
|---|---|---|
| `Control-R` | Record enable | extra key Super+Alt+R |
| `Control-Shift-R` | Reverse | extra key Super+Alt+Shift+R |
| `Control-L` (Logic 13 only) | Loop region | extra key Super+Alt+L. Logic 11's plain `L` has no conflict |

i3 also uses Super + mouse for moving windows, so mouse actions with Control cannot be copied.

### 6.4 Matches in other projects that are wrong or weak

| Logic command | Seen elsewhere | Better | Why |
|---|---|---|---|
| Nudge region left/right | 40039 / 40040 | 41250 / 41249 | the first pair moves the time selection |
| Play or Stop | 40044 | 40328 | Logic leaves the playhead where it stopped |
| Duplicate track (`Command-D`) | 40062 | own script | Logic makes an empty track with the same settings |

### 6.5 First draft of the mapping

*Update:* this was the starting point. Trying the actions one by one replaced several of them, for example 41039 (cycle around the selection)
and 40495 (monitoring) by own scripts, and the list grew to 365 rows. Use [KEYS.md](../../KEYS.md).

Checked by script: every Logic command exists in Apple's table with this key, every action ID exists in REAPER 7.86, no key is used twice.
The keys are Logic 13's; section 2 lists the differences to Logic 11.

- **same**: does the same thing, judged by the action's name.
- **close**: same purpose, small difference.
- **partial**: only part of it.

The names were compared, the behaviour of each action was not tried one by one. **[open]**

| Logic command | Logic key | REAPER on Linux | Action | Match | Note |
|---|---|---|---|---|---|
| Record | R | r | 1013 Transport: Record | same |  |
| Discard Recording and Return to Last Play Position | Command-Period (.) | Ctrl+period | 40668 Transport: Stop (DELETE all recorded media) | close | stops and deletes the new recording; where the cursor lands not checked |
| Flashback Capture as Recording | Shift-R | Shift+r | 40211 MIDI: Insert recent retroactively recorded MIDI for armed and selected tracks | partial | MIDI only |
| Play or Stop | Space bar | space | 40328 Transport: Play/stop (move edit cursor on stop) | same | leaves the cursor where it stopped, as Logic does |
| Rewind | Comma (,) | comma | 41043 Move edit cursor back one measure | close | one bar per press |
| Forward | Period (.) | period | 41042 Move edit cursor forward one measure | close | one bar per press |
| Forward by Transient | Control-Period (.) | Super+period | 40375 Item navigation: Move cursor to next transient in items | partial | works on selected items |
| Rewind by Transient | Control-Comma (,) | Super+comma | 40376 Item navigation: Move cursor to previous transient in items | partial | works on selected items |
| Go to Left Locator | Control-Shift-Comma (,) | Super+Shift+comma | 40632 Go to start of loop | same | loop start |
| Go to Right Locator | Control-Shift-Period (.) | Super+Shift+period | 40633 Go to end of loop | same | loop end |
| Go to Position | Slash (/) | slash | 40069 View: Jump (go) to time window | same |  |
| Set Locators/Loop by Regions and Enable Cycle/Loop | Command-U | Ctrl+u | 41039 Loop points: Set loop points to items | partial | does not switch the loop on; small script needed |
| Go to End of Last Region | Option-Return (↩) | Alt+enter | 40043 Transport: Go to end of project | close | goes to the project end |
| Go to Beginning | Return (↩) | enter | 40042 Transport: Go to start of project | same |  |
| Create Marker | Option-Apostrophe (’) | Alt+quote | 40157 Markers: Insert marker at current position | close | no rounding to the bar |
| Delete Marker | Option-Delete (⌫) | Alt+backspace | 40613 Markers: Delete marker near cursor | close | marker near the cursor |
| Rename Marker | Shift-Apostrophe (’) | Shift+quote | 40614 Markers: Edit marker near cursor | close | marker near the cursor |
| Go to Previous Marker and Set Locators | Option-Comma (,) | Alt+comma | 40172 Markers: Go to previous marker/project start | partial | moves the cursor only |
| Go to Next Marker and Set Locators | Option-Period (.) | Alt+period | 40173 Markers: Go to next marker/project end | partial | moves the cursor only |
| Toggle Cycle Mode | C | c | 1068 Transport: Toggle repeat | same |  |
| Toggle Autopunch Mode | Control-Option-Command-P | Ctrl+Super+Alt+p | 40076 Record: Set record mode to time selection auto-punch | partial | sets the mode, does not toggle back |
| Clear/Recall Solo | Option-S | Alt+s | 40340 Track: Unsolo all tracks | partial | clears only |
| Mute Off for All | Control-Shift-M | Super+Shift+m | 40339 Track: Unmute all tracks | same |  |
| Toggle Metronome Click | K | k | 40364 Options: Toggle metronome | same |  |
| Toggle Count-in | Shift-K | Shift+k | SWS_AWCOUNTRECTOG (SWS) SWS_AWCOUNTRECTOG | same | needs SWS (installed) |
| Open Settings | Command-Comma (,) | Ctrl+comma | 40016 Options: Preferences... | same |  |
| Open Mixer | Command-2 | Ctrl+2 | 40078 View: Toggle mixer visible | close | toggles the mixer |
| Show/Hide Mixer | X | x | 40078 View: Toggle mixer visible | same |  |
| Open Piano Roll | Command-4 | Ctrl+4 | 40153 Item: Open in built-in MIDI editor (set default behavior in preferences) | close | opens the selected item |
| Show/Hide Piano Roll | P | p | 40153 Item: Open in built-in MIDI editor (set default behavior in preferences) | partial | opens; closing needs a key in the MIDI editor |
| Show/Hide Browser | B | b | 50124 Media explorer: Show/hide media explorer | close | Media Explorer |
| Open Key Command Assignments | Option-K | Alt+k | 40605 Show action list | same | action list |
| Enter/Exit Full Screen | Control-Command-F | Ctrl+Super+f | 40346 Toggle fullscreen | same |  |
| Select Previous Track | Up Arrow (↑) | up | 40286 Track: Go to previous track | same |  |
| Select Next Track | Down Arrow (↓) | down | 40285 Track: Go to next track | same |  |
| Set All Tracks to Automation Off | Control-Shift-Command-O | Ctrl+Super+Shift+o | 40088 Automation: Set all tracks automation mode to trim/read | close | trim/read |
| Set All Tracks to Automation Read | Control-Shift-Command-R | Ctrl+Super+Shift+r | 40086 Automation: Set all tracks automation mode to read | same |  |
| Set All Tracks to Automation Touch | Control-Shift-Command-T | Ctrl+Super+Shift+t | 40087 Automation: Set all tracks automation mode to touch | same |  |
| Set All Tracks to Automation Latch | Control-Shift-Command-L | Ctrl+Super+Shift+l | 40266 Automation: Set all tracks automation mode to latch | same |  |
| Quit | Command-Q | Ctrl+q | 40004 File: Quit REAPER | same |  |
| New Empty Project | Shift-Command-N | Ctrl+Shift+n | 41929 New project tab, ignore default template | same | new tab, no default template |
| New from Template | Command-N | Ctrl+n | 40023 File: New project | partial | uses the default template, no chooser |
| Open | Command-O | Ctrl+o | 40025 File: Open project | same |  |
| Project Settings | Option-P | Alt+p | 40021 File: Project settings... | same |  |
| Close Project | Option-Command-W | Ctrl+Alt+w | 40860 Close current project tab | same | closes the tab |
| Save | Command-S | Ctrl+s | 40026 File: Save project | same |  |
| Save Project as | Shift-Command-S | Ctrl+Shift+s | 40022 File: Save project as... | same |  |
| Import | Command-I | Ctrl+i | 40018 Insert/import media files... | close |  |
| Toggle Channel Strip Mute | M | m | 6 Track: Toggle mute for selected tracks | same |  |
| Toggle Channel Strip Solo | S | s | 7 Track: Toggle solo for selected tracks | same |  |
| Toggle Channel Strip Input Monitoring | Control-I | Super+i | 40495 Track: Cycle track record monitor | close | cycles three states |
| Show/Hide All Plug-in Windows | V | v | 41077 Toggle show all floating windows (except mixer) | close | all floating windows except the mixer |
| New Tracks | Option-Command-N | Ctrl+Alt+n | 41067 Track: Insert multiple new tracks... | close |  |
| New Audio Track | Option-Command-A | Ctrl+Alt+a | 40001 Track: Insert new track | same |  |
| New Software Instrument Track | Option-Command-S | Ctrl+Alt+s | 40701 Insert virtual instrument on new track... | same |  |
| New Track with Duplicate Settings and Content | Option-Shift-Command-D | Ctrl+Alt+Shift+d | 40062 Track: Duplicate tracks | same |  |
| Delete Track | Command-Delete (⌫) | Ctrl+backspace | 40005 Track: Remove tracks | same |  |
| Import Audio File | Shift-Command-I | Ctrl+Shift+i | 40018 Insert/import media files... | close |  |
| Select All Inside Locators | Shift-L | Shift+l | 40717 Item: Select all items in current time selection | close | uses the time selection |
| Select Muted Regions/Cells/Events | Shift-M | Shift+m | SWS_SELMUTEDITEMS (SWS) SWS_SELMUTEDITEMS | same | needs SWS (installed) |
| Select Previous Region/Cell/Event | Left Arrow (←) | left | 40416 Item navigation: Select and move to previous item | same |  |
| Select Next Region/Cell/Event | Right Arrow (→) | right | 40417 Item navigation: Select and move to next item | same |  |
| Loop Regions/Cells/Folder On/Off | Control-L | Super+l | 40636 Item properties: Loop item source | close | repeats only where the item is longer than its source |
| Reverse On/Off | Control-Shift-R | Super+Shift+r | 41051 Item properties: Toggle take reverse | same |  |
| Quantize Selected Regions/Cells/Events | Q | q | 40316 Item: Quantize item positions to grid... | partial | opens a dialog |
| Repeat Regions/Cells/Events | Command-R | Ctrl+r | 41295 Item: Duplicate items | close | one copy, no dialog |
| Join Regions/Notes | Command-J | Ctrl+j | 40362 Item: Glue items, ignoring time selection | close | glue renders a new source file |
| Split Regions/Events at Locators or Marquee Selection | Option-Command-T | Ctrl+Alt+t | 40061 Item: Split items at time selection or razor edit | same | time selection or razor edit |
| Split Regions/Events at Playhead Position | Command-T | Ctrl+t | 40012 Item: Split items at edit or play cursor (select right) | same |  |
| Transpose Region +1 Semitone | Option-Up Arrow (↑) | Alt+up | 40204 Item properties: Pitch item up one semitone | same |  |
| Transpose Region -1 Semitone | Option-Down Arrow (↓) | Alt+down | 40205 Item properties: Pitch item down one semitone | same |  |
| Transpose Region/Event +12 Semitone | Option-Shift-Up Arrow (↑) | Alt+Shift+up | 40515 Item properties: Pitch item up one octave | same |  |
| Transpose Region/Event -12 Semitone | Option-Shift-Down Arrow (↓) | Alt+Shift+down | 40516 Item properties: Pitch item down one octave | same |  |
| Move Region/Event to Playhead Position (Pickup Clock) | Semicolon (;) | semicolon | 41205 Item edit: Move position of item to edit cursor | same |  |
| Set Region/Event/Marquee Start to Playhead Position | Command-Left Bracket ([) | Ctrl+bracketleft | 41305 Item edit: Trim left edge of item to edit cursor | close | trims the edge |
| Set Region/Event/Marquee End to Playhead Position | Command-Right Bracket (]) | Ctrl+bracketright | 41311 Item edit: Trim right edge of item to edit cursor | close | trims the edge |
| Nudge Region/Event/Marquee Position Right by Nudge Value | Option-Right Arrow (→) | Alt+right | 41249 Item edit: Nudge right by last nudge dialog settings | close | set the value once in the Nudge/Set dialog (41226) |
| Nudge Region/Event/Marquee Position Left by Nudge Value | Option-Left Arrow (←) | Alt+left | 41250 Item edit: Nudge left by last nudge dialog settings | close | set the value once in the Nudge/Set dialog (41226) |
| Nudge Region/Event/Marquee Length Right by Nudge Value | Option-Shift-Right Arrow (→) | Alt+Shift+right | 40228 Item edit: Grow right edge of items | close | own step, not the nudge value |
| Nudge Region/Event/Marquee Length Left by Nudge Value | Option-Shift-Left Arrow (←) | Alt+Shift+left | 40227 Item edit: Shrink right edge of items | close | own step, not the nudge value |
| Slip Right by Nudge Value | Control-Option-Right Arrow (→) | Super+Alt+right | 40124 Item edit: Move contents of items right | close | own step, not the nudge value |
| Slip Left by Nudge Value | Control-Option-Left Arrow (←) | Super+Alt+left | 40123 Item edit: Move contents of items left | close | own step, not the nudge value |
| Mute Notes/Regions/Cells/Folders On/Off | Control-M | Super+m | 40175 Item properties: Toggle mute | same |  |
| Toggle Snap to Grid | Command-G | Ctrl+g | 1157 Options: Toggle snapping | same |  |
| Bounce | Command-B | Ctrl+b | 40015 File: Render project to disk... | same |  |
| Create Time Signature Change | Control-Option-Shift-T | Super+Alt+Shift+t | 40256 Tempo envelope: Insert tempo/time signature change marker at edit cursor... | same |  |
| Undo | Command-Z | Ctrl+z | 40029 Edit: Undo | same |  |
| Redo | Shift-Command-Z | Ctrl+Shift+z | 40030 Edit: Redo | same |  |
| Undo History | Control-Option-Command-Z | Ctrl+Super+Alt+z | 40072 Edit: Show undo history window | same |  |
| Cut | Command-X | Ctrl+x | 40059 Edit: Cut items/tracks/envelope points (depending on focus) ignoring time selection | same |  |
| Copy | Command-C | Ctrl+c | 40057 Edit: Copy items/tracks/envelope points (depending on focus) ignoring time selection | same |  |
| Paste | Command-V | Ctrl+v | 42398 Item: Paste items/tracks | same |  |
| Select All | Command-A | Ctrl+a | 40035 Select all items/tracks/envelope points (depending on focus) | same |  |
| Deselect All | Shift-D | Shift+d | 40769 Unselect (clear selection of) all tracks/items/envelope points | same |  |
| Invert Selection | Shift-I | Shift+i | 41115 Item: Invert selection | same |  |
| Zoom Horizontal Out | Command-Left Arrow (←) | Ctrl+left | 1011 View: Zoom out horizontal | same |  |
| Zoom Horizontal In | Command-Right Arrow (→) | Ctrl+right | 1012 View: Zoom in horizontal | same |  |
| Zoom Vertical Out | Command-Up Arrow (↑) | Ctrl+up | 40112 View: Zoom out vertical | same |  |
| Zoom Vertical In | Command-Down Arrow (↓) | Ctrl+down | 40111 View: Zoom in vertical | same |  |
| Toggle Zoom to Fit Selection or All Contents | Z | z | 41622 View: Toggle zoom to selected items | close | toggles zoom to the selected items |
| Navigation: Back | Option-Z | Alt+z | 40869 View: Restore previous zoom level | same |  |
| Navigation: Forward | Option-Shift-Z | Alt+Shift+z | 40875 View: Restore next zoom level | same |  |
| Catch Playhead Position | Grave Accent (`) | backquote | 40036 View: Toggle auto-view-scroll during playback | same |  |
| Toggle Track Record Enable | Control-R | Super+r | 9 Track: Toggle record arm for selected tracks | same |  |
| Hide/Show Track Automation | A | a | 40926 Envelope: Toggle show all active envelopes for all tracks | same |  |
| Create Track Stack | Shift-Command-D | Ctrl+Shift+d | 42785 Track: Move tracks to new folder | close | moves the selected tracks to a new folder |
| Remove Overlaps | Backslash (\) | backslash | 40930 Item: Remove content (trim) behind items | close | trims what lies behind |
| Rename Track | Shift-Return (↩) | Shift+enter | 40696 Track: Rename last touched track | same | last touched track |
| Waveform Vertical Zoom Out | Command-Hyphen (-) | Ctrl+minus | 40156 Peaks: Decrease peaks display zoom for project | same |  |
| Waveform Vertical Zoom In | Command-Equal Sign (=) | Ctrl+equal | 40155 Peaks: Increase peaks display zoom for project | same |  |
| Bounce Regions/Cells in Place | Control-B | Super+b | our own window, `scripts/reapertino_bounce.lua` | same | was 41999, Item: Render items to new take |
| Cut Section Between Locators (Global) | Control-Command-X | Ctrl+Super+x | 40201 Time selection: Remove contents of time selection (moving later items) | same | time selection |
| Insert Silence Between Locators (Global) | Control-Command-I | Ctrl+Super+i | 40200 Time selection: Insert empty space at time selection (moving later items) | same | time selection |
| Show/Hide Tempo Track | Shift-Command-T | Ctrl+Shift+t | 41046 Toggle show master tempo envelope | same | tempo envelope |
| Play | keypad enter | NumPad enter | 1007 Transport: Play | same |  |
| Pause | keypad period | NumPad period | 1008 Transport: Pause | same |  |
| Stop | keypad 0 | NumPad 0 | 1016 Transport: Stop | same |  |
| Go to Marker Number 1 | keypad 1 | NumPad 1 | 40161 Markers: Go to marker 01 | same |  |
| Go to Marker Number 2 | keypad 2 | NumPad 2 | 40162 Markers: Go to marker 02 | same |  |
| Go to Marker Number 3 | keypad 3 | NumPad 3 | 40163 Markers: Go to marker 03 | same |  |
| Go to Marker Number 4 | keypad 4 | NumPad 4 | 40164 Markers: Go to marker 04 | same |  |
| Go to Marker Number 5 | keypad 5 | NumPad 5 | 40165 Markers: Go to marker 05 | same |  |
| Go to Marker Number 6 | keypad 6 | NumPad 6 | 40166 Markers: Go to marker 06 | same |  |
| Go to Marker Number 7 | keypad 7 | NumPad 7 | 40167 Markers: Go to marker 07 | same |  |
| Go to Marker Number 8 | keypad 8 | NumPad 8 | 40168 Markers: Go to marker 08 | same |  |
| Go to Marker Number 9 | keypad 9 | NumPad 9 | 40169 Markers: Go to marker 09 | same |  |
| Recall Screenset 1 | 1 | 1 | 40454 Screenset: Load window set #01 | close |  |
| Recall Screenset 2 | 2 | 2 | 40455 Screenset: Load window set #02 | close |  |
| Recall Screenset 3 | 3 | 3 | 40456 Screenset: Load window set #03 | close |  |
| Recall Screenset 4 | 4 | 4 | 40457 Screenset: Load window set #04 | close |  |
| Recall Screenset 5 | 5 | 5 | 40458 Screenset: Load window set #05 | close |  |
| Recall Screenset 6 | 6 | 6 | 40459 Screenset: Load window set #06 | close |  |
| Recall Screenset 7 | 7 | 7 | 40460 Screenset: Load window set #07 | close |  |
| Recall Screenset 8 | 8 | 8 | 40461 Screenset: Load window set #08 | close |  |
| Recall Screenset 9 | 9 | 9 | 40462 Screenset: Load window set #09 | close |  |

### 6.6 No REAPER counterpart

Smart Controls, Library, Step Sequencer, Live Loops, Flex, Smart Tempo, Session Players, Drum Replacement, Channel Strip Settings (next/previous patch), Score Sets, Alchemy-style plug-ins, Quick Help.

## 7. Environment

- Your REAPER is still at factory settings for keys, menus and mouse, so installing cannot destroy own shortcuts. A backup is still needed.
- `Scripts/__startup.lua` exists and starts the MCP bridge. It must never be overwritten.
- Another job was rendering with your real REAPER profile during this research. Installing must wait until no REAPER process runs, because
  REAPER writes `reaper.ini` when it quits.

## 8. Decisions

You were asleep, so I chose. Each one can be changed.

| Question | Choice | Reason |
|---|---|---|
| Which look | Logic 11/12, plus a Logic 13 colour variant from the same code | flat shapes are what REAPER can draw well |
| Which keys | Logic 11 set for the first, Logic 13 set for the second | plain `L` avoids an i3 conflict |
| Main section or key layer | Main section | see 6.2 |
| Control key | Super, plus extra keys for the i3 conflicts | keeps Command and Option in familiar places |
| Install now | No. An installer with backup and undo is prepared | it changes your live setup |

## 9. Evidence

`keymap/reaper-7.86-actions.tsv` is the action list of REAPER 7.86.
`lab/` is the isolated test setup.
