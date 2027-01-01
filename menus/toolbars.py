"""What is on the toolbars and in their menus. This is the file to change for other buttons or
entries. menus/build.py makes reaper-menu.ini, the icons and scripts/reapertino_menus.lua from it.

An action is written in one of these ways:

  40012          number of an action of REAPER, see keymap/reaper-7.86-actions.tsv
  @cut/40059     runs scripts/reapertino_cut.lua, so that REAPER shows the key of this script beside
                 the entry. An installation without our keys gets the action behind the slash
  @loops/-       only our script. Without our keys the entry is left out, unless REAPER knows
                 the script without them too, see known_without_keys() in installer/names.py

A toolbar is a list of groups. The buttons of a group are drawn as one connected control, like
Logic's segmented buttons.

A menu is a text with one entry in each line: the action, then the name. "-" is a line between two
groups. Without our keys the buttons open REAPER's own menu, which numbers the first ten entries. So
there the tenth entry must be the last one of its group (build.py checks it).
"""

import re

# The colour of a button while it is switched on. GREY: for buttons that only do something
BLUE = "blue"
GREEN = "green"
AMBER = "amber"
YELLOW = "yellow"
RED = "red"
GREY = "grey"


class Button:
    """icon: its name in theme/parts/icons.py. label: a text in place of the icon, with a small
    arrow for a menu. width: in pixels, None is that of a button with an icon"""

    def __init__(self, icon, action, tooltip, colour_on=BLUE, label=None, width=None):
        self.icon = icon
        self.action = action
        self.tooltip = tooltip
        self.colour_on = colour_on
        self.label = label
        self.width = width


def menu_button(label, action, tooltip, width):
    name = "menu_" + re.sub(r"\W+", "", label.lower())
    return Button(name, action, tooltip, GREY, label, width)


# ---------------- Toolbars of the main window ----------------

# Above the track headers
TRACKS = [
    [
        Button("plus", "@new_audio/40001", "New audio track", GREY),
        Button("keys", "@new_inst/40701", "New software instrument track", GREY),
    ],
    [Button("dup", 40062, "Duplicate track", GREY)],
    [
        Button(
            "folder",
            "@create_stack/42785",
            "Track stack: move selected tracks to a new folder",
            GREY,
        )
    ],
    [
        Button("sletter", 40340, "Clear all solos", YELLOW),
        Button("mletter", 40339, "Clear all mutes", GREY),
    ],
]

# Logic's toolbar under the control bar. It is hidden until the button Toolbar shows it. The row
# with the menus above the tracks is a part of the control bar, see theme/parts/transport.py
TOOLS = [
    [Button("undo", 40029, "Undo", GREY), Button("redo", 40030, "Redo", GREY)],
    [
        Button("split", "@split/40012", "Split regions at the playhead", GREY),
        Button("join", "@join/40362", "Join regions", GREY),
    ],
    [Button("dup", "@repeat_region/41295", "Repeat regions once", GREY)],
    [
        Button("marquee", 42616, "Marquee tool: drag in the arrange view selects"),
        Button("razor", 42618, "Razor tool: drag in the arrange view marks a range"),
    ],
    [Button("group", 1156, "Use region and track groups"), Button("lock", 1135, "Lock")],
    [Button("wave", 42073, "Spectral view of audio regions")],
    [
        Button("fitv", 40110, "Tracks as low as possible, again: back", GREY),
        Button("fith", 40295, "Show the whole project", GREY),
    ],
    [Button("zoomout", 1011, "Zoom out", GREY), Button("zoomin", 1012, "Zoom in", GREY)],
]

# ---------------- Toolbars of the MIDI editor ----------------

MIDI_MENU_BUTTONS = [
    menu_button("Edit", "@midi_menu_edit/43433", "Edit menu", 54),
    menu_button("Functions", "@midi_menu_functions/43434", "Functions menu", 88),
    menu_button("View", "@midi_menu_view/43435", "View menu", 62),
]
# They follow the menus in both toolbars, so they stay in place when you switch
MIDI_VIEW_BUTTONS = [
    Button("region", 40042, "Piano roll"),
    Button("drum", 40043, "Drum editor: named notes"),
    Button("events", 40056, "Event list"),
    Button("score", 40954, "Score"),
]
MIDI_CATCH_BUTTON = [Button("catch", 40750, "Catch playhead: the view follows during playback")]
MIDI_IN_OUT_BUTTONS = [
    Button("midiin", 40481, "MIDI In: step input from the keyboard", RED),
    Button("midiout", 40041, "MIDI Out: hear notes while editing", GREEN),
]
MIDI_QUANTIZE_BUTTONS = [
    menu_button(
        "Quantize", "@midi_menu_quantize/43436", "Quantize the selected notes to a value", 84
    ),
    Button("quant", 40728, "Quantize to the grid", GREY),
]

# The drum and score views show it too
PIANO_ROLL = [
    MIDI_MENU_BUTTONS,
    MIDI_VIEW_BUTTONS,
    [Button("collapse", "@midi_collapse/40454", "Collapse Mode: only the keys that have notes")],
    [
        Button(
            "automation", "@midi_draw/40237", "MIDI Draw: velocity and controllers below the notes"
        )
    ],
    MIDI_IN_OUT_BUTTONS,
    MIDI_CATCH_BUTTON,
    [Button("link", 40826, "Link: the editor follows the selected region", AMBER)],
    MIDI_QUANTIZE_BUTTONS,
    [
        Button("power", 1014, "Snap on or off"),
        menu_button("Snap", "@midi_menu_snap/43437", "Grid and snap value", 62),
    ],
    [Button("fith", 40466, "Show all notes", GREY)],
]

EVENT_LIST = [
    MIDI_MENU_BUTTONS,
    MIDI_VIEW_BUTTONS,
    MIDI_CATCH_BUTTON,
    [Button("filter", 40471, "Filter events")],
    MIDI_IN_OUT_BUTTONS,
    MIDI_QUANTIZE_BUTTONS,
    [
        Button("textadd", 40458, "Insert a text event", GREY),
        Button("trash", 40667, "Delete the selected events", GREY),
    ],
]

# ---------------- Menus of the main window ----------------

EDIT = """
40029                  Undo
40030                  Redo
40072                  Undo History...
-
@cut/40059             Cut
@copy/40057            Copy
42398                  Paste
@delete/40697          Delete
-
@select_all/40035      Select All
40769                  Deselect All
@select_invert/41115   Invert Selection
-
@select_following/-    Select All Following
@select_inside/40717   Select All Inside Locators
@select_overlapped/-   Select Overlapped Regions
@select_muted/-        Select Muted Regions
@select_color/-        Select Same-Colored Regions
-
@split/40012           Split at Playhead
@split_locators/40061  Split at Locators or Marquee
@join/40362            Join Regions
40548                  Heal Splits
-
@repeat_region/41295   Repeat
@loop_region/40636     Loop On/Off
40175                  Mute On/Off
-
40009                  Region Settings...
"""

FUNCTIONS = """
@transpose_up/40204           Transpose +1
@transpose_down/40205         Transpose -1
@transpose_octave_up/40515    Transpose +12
@transpose_octave_down/40516  Transpose -12
-
@quantize/40316               Quantize Regions
42460                         Normalize Region Gain...
@reverse/41051                Reverse On/Off
40315                         Remove Silence...
@remove_overlaps/40930        Remove Overlaps
41059                         Crossfade Overlaps
-
@stretch_to_locators/41206    Fit Regions to Locators
@start_to_playhead/41305      Region Start to Playhead
@end_to_playhead/41311        Region End to Playhead
-
@bounce_regions/41999         Bounce Regions in Place...
@transform/-                  MIDI Transform...
@piano_roll_open/40153        Open in Piano Roll
-
40704                         Region Color...
40357                         Assign Track Color...
@icons_choose/-               Assign Track Icon...
@icons_selected/-             Track Icon by Name
"""

VIEW = """
@inspector/-            Inspector
@library/-              Library
@loops/-                Loops
@lists/-                List Editors
-
40078                   Mixer
@smart/-                Smart Controls
@steps/-                Step Sequencer
@live_loops/-           Live Loops
@flex/-                 Flex
-
40036                   Catch Playhead
-
40145                   Grid
40651                   Region Names
@automation_view/40926  Automation
41046                   Tempo Track
40075                   Master Track
@icons_by_name/-        Track Icons by Name
-
@marker_list/40326      Markers and Regions
@project_bay/41157      Project Files
40268                   Navigator
40346                   Full Screen
-
@zoom_toggle/41622      Zoom to Selection, Again: Back
40295                   Zoom to Whole Project
-
42073                   Spectral View
40155                   Waveform Zoom In
40156                   Waveform Zoom Out
"""

SNAP = """
1157   Snap to Grid
41054  Snap Regions to Relative Value
42304  Swing
-
40725  Bar
40780  1/2 Note
40779  1/4 Note
40778  1/8 Note
40776  1/16 Note
40775  1/32 Note
40774  1/64 Note
-
41214  1/4 Triplet
40777  1/8 Triplet
41213  1/16 Triplet
-
42010  Same Grid in the MIDI Editor
40071  Snap and Grid Settings...
"""

DRAG = """
41117  No Overlap: Cut What Lies Behind
40041  X-Fade: Crossfade Overlaps
40507  Show Overlaps Staggered
-
40309  Shuffle Off
40310  Shuffle: Later Regions of the Track Move Along
40311  Shuffle All Tracks
-
40070  Automation Moves with Regions
1156   Groups On/Off
"""

# The arrow in the display of the control bar
DISPLAY = """
40411             Beats
@lcd_divisions/-  Show Divisions
40410             Time
40412             Seconds
40413             Samples
40414             SMPTE
-
42366             Only This Unit
42367             Also Show Time
-
40378             Open Giant Display
-
41819             Pre-roll Before Recording
41818             Pre-roll Before Playing
@autopunch/40076  Autopunch
40363             Metronome Settings...
-
40021             Project Settings...
"""

# The tempo in the display of the control bar
TEMPO = """
1134               Tap Tempo
41597              Detect Tempo of the Time Selection
40256              Insert Tempo Change...
41046              Tempo Track
-
@timebase_beats/-  Regions Follow the Tempo
@timebase_time/-   Regions Keep Their Time
"""

# ---------------- Menus of the MIDI editor ----------------

MIDI_EDIT = """
40013                 Undo
40014                 Redo
-
40012                 Cut
40010                 Copy
@midi_paste/40011     Paste
40667                 Delete
-
40006                 Select All
40214                 Deselect All
40501                 Invert Selection
@select_inside/40746  Select Notes Inside Locators
-
@midi_following/-     Select All Following
@midi_highest/-       Select Highest Notes
@midi_lowest/-        Select Lowest Notes
40803                 Select Muted Notes
-
@midi_repeat/40882    Repeat Notes
40046                 Split Notes at Playhead
40456                 Join Notes
40055                 Mute On/Off
-
40004                 Event Settings...
"""

MIDI_FUNCTIONS = """
40469  Quantize to Grid
40009  Quantize...
40402  Undo Quantization
40457  Humanize...
-
40765  Force Legato
@midi_correct_overlaps/40659  Note Overlap Correction
40902  Reverse
40906  Invert
40463  Velocity +10
40465  Velocity -10
-
40404  Delete Duplicates
-
@midi_transpose_up/40177  Transpose +1
@midi_transpose_down/40178  Transpose -1
@midi_transpose_octave_up/40179  Transpose +12
@midi_transpose_octave_down/40180  Transpose -12
40759  Transpose...
-
@midi_transform/-  MIDI Transform...
"""

MIDI_VIEW = """
40750                 Catch Playhead
40826                 Link to the Selected Region
40640                 Same View as the Arrange Window
1017                  Grid
-
@midi_collapse/40454  Collapse Mode
40453                 Used Keys Only
40452                 All Keys
-
40040                 Velocity on Notes
40045                 Note Labels
40632                 Velocity in Note Labels
-
@midi_draw/-          MIDI Draw
@midi_other_regions/- Show Other Regions
40819                 Region Lane
40818                 Track List
-
40466                 Zoom to All Notes
@zoom_toggle/40725    Zoom to Selection, Again: All
-
40769                 Color by Region
40738                 Color by Velocity
40739                 Color by MIDI Channel
40740                 Color by Pitch
"""

MIDI_QUANTIZE = """
41773                  1/4 Note
41772                  1/8 Note
41771                  1/16 Note
41770                  1/32 Note
41769                  1/64 Note
-
40469                  Quantize to Grid
40729                  Start and End to Grid
@midi_quantize_half/-  Half Way to Grid
40009                  Quantize...
40402                  Undo Quantization
"""

MIDI_SNAP = """
1014   Snap to Grid
40829  Snap Notes to Relative Value
1017   Grid
-
41015  Bar
41014  1/2
41013  1/4
41012  1/8
41011  1/16
41010  1/32
41009  1/64
-
41003  Straight
41004  Triplet
41005  Dotted
41006  Swing
-
41022  Same Grid in the Arrange Window
"""

# ---------------- Where they stand in REAPER ----------------

MAIN = 0  # REAPER's numbers for the two lists of actions
MIDI_EDITOR = 32060

# (name in REAPER, title, list of actions, content)
SECTIONS = [
    ("Main toolbar", "ReaPertino: tracks", MAIN, TRACKS),
    ("Floating toolbar 1", "ReaPertino: tools", MAIN, TOOLS),
    ("Floating toolbar 2", "Edit", MAIN, EDIT),
    ("Floating toolbar 3", "Functions", MAIN, FUNCTIONS),
    ("Floating toolbar 4", "View", MAIN, VIEW),
    ("Floating toolbar 5", "Snap", MAIN, SNAP),
    ("Floating toolbar 6", "Drag", MAIN, DRAG),
    ("MIDI piano roll toolbar", "ReaPertino: Piano Roll", MIDI_EDITOR, PIANO_ROLL),
    ("MIDI event list toolbar", "ReaPertino: Event List", MIDI_EDITOR, EVENT_LIST),
    ("Floating MIDI toolbar 1", "Edit", MIDI_EDITOR, MIDI_EDIT),
    ("Floating MIDI toolbar 2", "Functions", MIDI_EDITOR, MIDI_FUNCTIONS),
    ("Floating MIDI toolbar 3", "View", MIDI_EDITOR, MIDI_VIEW),
    ("Floating MIDI toolbar 4", "Quantize", MIDI_EDITOR, MIDI_QUANTIZE),
    ("Floating MIDI toolbar 5", "Snap", MIDI_EDITOR, MIDI_SNAP),
    # else REAPER draws a round plus there. Double-click still makes a track
    ("Empty TCP area toolbar", "ReaPertino: nothing below the tracks", MAIN, ""),
]

# script that shows a menu below its button -> (list of actions, menu)
MENUS = {
    "menu_edit": (MAIN, EDIT),
    "menu_functions": (MAIN, FUNCTIONS),
    "menu_view": (MAIN, VIEW),
    "menu_snap": (MAIN, SNAP),
    "menu_drag": (MAIN, DRAG),
    "menu_lcd": (MAIN, DISPLAY),
    "menu_tempo": (MAIN, TEMPO),
    "midi_menu_edit": (MIDI_EDITOR, MIDI_EDIT),
    "midi_menu_functions": (MIDI_EDITOR, MIDI_FUNCTIONS),
    "midi_menu_view": (MIDI_EDITOR, MIDI_VIEW),
    "midi_menu_quantize": (MIDI_EDITOR, MIDI_QUANTIZE),
    "midi_menu_snap": (MIDI_EDITOR, MIDI_SNAP),
}
