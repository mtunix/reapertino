"""What is in the right-click menus: the commands and the order of Logic. This is the file to change
for other entries. menus/build.py puts them into both menu files.

An action is written as in menus/toolbars.py. ">Name" begins a submenu, "<" ends it. REAPER does not
number the entries of these menus. A few actions (such as 40154 Set Value) only exist in REAPER's
own right-click menu, for the thing under the mouse; they are not in the list of actions.

Each menu ends with the submenu "REAPER": the complete menu of REAPER 7.86 (reaper-7.86-context.ini,
exported with SWS loaded like reaper-7.86-menus.ini), so nothing is lost. Its dynamic parts live on
there: REAPER fills the places "(take list)", "(folder list)", "(track template list)", the layouts
and the name of the envelope at any depth, and greys out what does not apply (tested). What gets
lost: entries that other extensions than SWS add to REAPER's own menus. Without SWS its entries stay
visible and do nothing.

Left alone: Track fixed lane controls, FX and Sends extended mixer, Transport, Automation item,
Track spacer, MIDI CC lane and event list. They are short or are mostly made of names that REAPER
fills in, and Logic has nothing of the kind.
"""

from toolbars import MAIN, MIDI_EDITOR

# ---------------- Arrange window ----------------

REGION = """
@cut/40059                    Cut
@copy/40057                   Copy
42398                         Paste
@delete/40006                 Delete
-
>Select
    @select_following/-           All Following
    @select_following_track/-     All Following of Same Track
    @select_inside/40717          All Inside Locators
    @select_overlapped/-          Overlapped Regions
    @select_muted/-               Muted Regions
    @select_color/-               Same-Colored Regions
    -
    @select_all/40182             Select All
    40769                         Deselect All
    @select_invert/41115          Invert Selection
<
-
@split/40012                  Split at Playhead
@split_locators/40061         Split at Locators or Marquee
@join/40362                   Join Regions
@repeat_region/41295          Repeat
-
40175                         Mute On/Off
@loop_region/40636            Loop On/Off
@quantize/40316               Quantize Regions
>Transpose
    @transpose_up/40204           +1 Semitone
    @transpose_down/40205         -1 Semitone
    @transpose_octave_up/40515    +12 Semitones
    @transpose_octave_down/40516  -12 Semitones
<
>Processing
    42460                         Normalize Region Gain...
    42461                         Normalize Again
    @reverse/41051                Reverse On/Off
    -
    40315                         Remove Silence...
    41059                         Crossfade Overlaps
    -
    40109                         Open in External Editor
<
>Move
    @to_playhead/41205            To Playhead
    40299                         To Recorded Position
    @to_focused_track/-           To Focused Track
    @shuffle_left/-               Shuffle Left
    @shuffle_right/-              Shuffle Right
    -
    @rotate_left/-                Rotate Left
    @rotate_right/-               Rotate Right
<
>Trim
    @start_to_playhead/41305      Region Start to Playhead
    @end_to_playhead/41311        Region End to Playhead
    @trim_to_next/-               Region End to Next Region
    @crop/40508                   Crop Outside Locators or Marquee
    @remove_overlaps/40930        Remove Overlaps
<
>Time Stretch
    @stretch_to_locators/41206    To Locators
    @stretch_to_bar/-             To Nearest Bar
<
-
@bounce_regions/41999         Bounce Regions in Place...
>Convert
    @join/40362                   Convert to New Audio File
    @loops_to_regions/-           Convert Loops to Regions
    @convert_pattern/-            Convert to MIDI Region
    @sampler_track/-              Convert to New Sampler Track...
<
>MIDI
    40920                         Separate by Note Pitch
    40894                         Separate by MIDI Channel
    -
    @transform/-                  MIDI Transform...
<
>Folder
    @take_next/40125              Next Take
    @take_prev/40126              Previous Take
    @take_delete/40129            Delete Take
    -
    40131                         Flatten
    @flatten_merge/-              Flatten and Merge
    -
    40543                         Pack Take Folder
    40224                         Unpack Take Folder to New Tracks
<
-
>Name and Color
    @rename_regions/41589         Rename Regions...
    @name_regions/-               Name Regions by Track Name
    @name_tracks/-                Name Tracks by Region Name
    -
    40704                         Region Color...
    40707                         Color Regions by Track Color
    @color_tracks/-               Color Tracks by Region Color
<
-
@piano_roll_open/40153        Open in Piano Roll
@score_open/-                 Open in Score Editor
@event_list_open/-            Open in Event List
-
41589                         Region Settings...
"""

# The empty arrange area, the ruler and markers: REAPER has only one menu for them. A project region
# in the ruler has a short menu of its own that cannot be changed
RULER = """
42398                      Paste
@select_all/40182          Select All
40769                      Deselect All
-
@region_here/40214         Create MIDI Region
40018                      Import Audio File...
-
1068                       Cycle On/Off
@skip_cycle/-              Skip Cycle
@cycle_selection/41039     Set Locators by Selection and Enable Cycle
@cycle_marker/-            Set Locators by Marker
@zoom_locators/40031       Zoom to Locators
-
@marker_here/40157         Create Marker
@marker_selection/40348    Create Marker for Selection
@marker_rename_here/40614  Rename Marker...
@marker_delete_here/40613  Delete Marker
@lists_marker/40326        Marker List...
-
40256                      Tempo or Signature Change...
-
>Section Between Locators
    @cut_section/40201         Cut Section
    @copy_section/-            Copy Section
    @insert_section/-          Insert Section at Playhead
    @insert_silence/40200      Insert Silence
    @repeat_section/-          Repeat Section
    @split_locators/40061      Split Regions at Locators
<
>Global Tracks
    42323                      Show All
    -
    43485                      Marker Track
    43487                      Arrangement Track
    41046                      Tempo Track
<
>Ruler Shows
    41916                      Bars
    40367                      Bars and Beats
    -
    43204                      Minutes and Seconds
    40370                      SMPTE Time
    40369                      Samples
<
"""

# ---------------- Tracks and mixer ----------------

# Track header and mixer strip
TRACK = """
@new_tracks/41067          New Tracks...
@new_audio/40001           New Audio Track
@new_inst/40701            New Software Instrument Track
@duplicate_track/-         New Track with Duplicate Settings
40062                      New Track with Duplicate Settings and Content
-
@delete_tracks/40005       Delete Track
-
@create_stack/42785        Create Track Stack
@flatten_stack/-           Flatten Track Stack
@stack_open/-              Open Track Stack
@stack_close/-             Close Track Stack
-
@rename_track/40696        Rename Track
40357                      Assign Track Color...
@icons_choose/-            Assign Track Icon...
@icons_selected/-          Track Icon by Name
-
@hide_tracks/41593         Hide Selected Tracks
@unhide_all/41594          Unhide All Tracks
-
>Automation
    @automation_view/40926     Show Automation
    -
    40401                      Read
    40402                      Touch
    40404                      Latch
    40403                      Write
    -
    @automation_del_visible/-  Delete Visible Automation
    @automation_del_all/-      Delete All Automation
<
>Track Alternatives
    @alternative_new/-               New
    @alternative_duplicate/-         Duplicate
    -
    @alternatives_menu/-             Choose...
    @alternative_next/-              Next
    @alternative_prev/-              Previous
    -
    @alternative_rename/-            Rename...
    @alternative_rename_by_region/-  Rename by Region
    @alternative_show/-              Show or Hide Inactive
    -
    @alternative_delete/-            Delete Active
    @alternative_delete_inactive/-   Delete Inactive
<
>Freeze
    @freeze_on/41223           Freeze Track
    @freeze_off/41644          Unfreeze Track
<
40405                      Bounce Track in Place
@drum_replace/-            Replace or Double Drum Track...
-
_S&M_COPYFXCHAIN5          Copy Channel Strip Setting
_S&M_COPYFXCHAIN7          Paste Channel Strip Setting
40772                      Group Settings...
"""

# Below the last track header
EMPTY_TRACKS = """
@new_tracks/41067  New Tracks...
@new_audio/40001   New Audio Track
@new_inst/40701    New Software Instrument Track
-
42398              Paste
-
@hide_view/-       Toggle Hide View
@unhide_all/41594  Unhide All Tracks
40075              Show Output Track
"""

# Beside the last mixer strip
MIXER = """
@new_tracks/41067  New Tracks...
@new_audio/40001   New Audio Track
@new_inst/40701    New Software Instrument Track
-
41209              Show Output Track
40389              Stereo Out at the Right
40549              Show Plug-ins
40557              Show Sends
40903              Show Track Icons
@follow_stacks/-   Follow Track Stacks
-
40078              Show Mixer
40083              Dock Mixer
-
@hide_view/-       Toggle Hide View
@unhide_all/41594  Unhide All Tracks
"""

# ---------------- Automation ----------------

CURVE = """
>Curve
    40191  Linear
    40192  Hold
    40423  S-Curve
    40426  Fast Start
    40427  Fast End
    40682  Bezier
<
"""

SELECTED_POINTS = """
40335  Copy Selected Points
40336  Cut Selected Points
40333  Delete Selected Points
-
40332  Select All Points
40330  Select Points Inside Locators
-
43588  Delete Redundant Points
-
"""

LANE = """
40883  Bypass Automation
40851  Own Lane
40884  Hide Lane
"""

# The menu of a point
POINT = f"""
40154  Set Value...
{CURVE}
40054  Delete Point
-
{SELECTED_POINTS}
{LANE}
"""

# The menu of the line between two points and of the empty automation lane
ENVELOPE = f"""
40055  Create Point
{CURVE}
-
{SELECTED_POINTS}
{LANE}
"""

# ---------------- Piano roll ----------------

# Notes and the empty area
NOTES = """
40012                 Cut
40010                 Copy
@midi_paste/40011     Paste
40667                 Delete
-
40006                 Select All
>Select
    @midi_highest/-       Highest Notes
    @midi_lowest/-        Lowest Notes
    40434                 Notes with Same Pitch
    40803                 Muted Notes
    @select_inside/40746  Notes Inside Locators
    @midi_following/-     All Following
    -
    40214                 Deselect All
    40501                 Invert Selection
<
-
40046                 Split Notes at Playhead
40456                 Join Notes
40055                 Mute On/Off
@midi_repeat/40882    Repeat Notes
-
40469                 Quantize to Grid
40402                 Undo Quantization
40765                 Force Legato
40457                 Humanize...
>Transpose
    @midi_transpose_up/40177          +1 Semitone
    @midi_transpose_down/40178        -1 Semitone
    @midi_transpose_octave_up/40179   +12 Semitones
    @midi_transpose_octave_down/40180 -12 Semitones
<
>Velocity
    40463                 +10
    40465                 -10
<
-
40004                 Event Settings...
"""

# ---------------- Where they stand in REAPER ----------------

# (name in REAPER, list of actions, menu)
MENUS = [
    ("Media item context", MAIN, REGION),
    ("Track control panel context", MAIN, TRACK),
    ("Ruler/arrange context", MAIN, RULER),
    ("Empty TCP context", MAIN, EMPTY_TRACKS),
    ("Mixer context", MAIN, MIXER),
    ("Envelope point context", MAIN, POINT),
    ("Envelope context", MAIN, ENVELOPE),
    ("MIDI piano roll context", MIDI_EDITOR, NOTES),
]
