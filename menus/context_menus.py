"""Right-click menus with the commands and the order of Logic. build.py puts them into both menu files.

Each menu ends with the submenu "REAPER": the complete menu of REAPER 7.86 (reaper-7.86-context.ini, exported with SWS loaded like reaper-7.86-menus.ini), so nothing is lost.
Its dynamic parts live on there: REAPER fills the places "(take list)", "(folder list)", "(track template list)", the layouts and the name of the envelope at any depth, and greys out
what does not apply (tested). What gets lost: entries that other extensions than SWS add to REAPER's own menus. Without SWS its entries stay visible and do nothing.

Which menu REAPER shows where (tested in 7.86):
  Media item context           region
  Ruler/arrange context        empty arrange area, ruler, marker: always the same one. A project region in the ruler has a short menu of its own that cannot be changed
  Track control panel context  track header and mixer strip
  Empty TCP context            below the last track header
  Mixer context                beside the last mixer strip
  Envelope point/Envelope context   a point / the line between two points or the empty automation lane
  MIDI piano roll context      note and empty area
Left alone: Track fixed lane controls, FX and Sends extended mixer, Transport, Automation item, Track spacer, MIDI CC lane and event list. They are short or are mostly made of names
that REAPER fills in, and Logic has nothing of the kind.

Format: as in build.py; ">Name" begins a submenu, "<" ends it. REAPER does not number the entries of these menus. A few commands (such as
40154 Set point value) only exist in REAPER's own right-click menu, for the thing under the mouse; they are not in the list of actions."""

REGION = """@cut/40059 Cut|@copy/40057 Copy|42398 Paste|@delete/40006 Delete|-
>Select|@select_following/- All Following|@select_following_track/- All Following of Same Track|@select_inside/40717 All Inside Locators|@select_overlapped/- Overlapped Regions|@select_muted/- Muted Regions|@select_color/- Same-Colored Regions|-|@select_all/40182 Select All|40769 Deselect All|@select_invert/41115 Invert Selection|<|-
@split/40012 Split at Playhead|@split_locators/40061 Split at Locators or Marquee|@join/40362 Join Regions|@repeat_region/41295 Repeat|-
40175 Mute On/Off|@loop_region/40636 Loop On/Off|@quantize/40316 Quantize Regions|>Transpose|@transpose_up/40204 +1 Semitone|@transpose_down/40205 -1 Semitone|@transpose_octave_up/40515 +12 Semitones|@transpose_octave_down/40516 -12 Semitones|<
>Processing|42460 Normalize Region Gain...|42461 Normalize Again|41051 Reverse On/Off|-|40315 Remove Silence...|41059 Crossfade Overlaps|-|40109 Open in External Editor|<
>Move|@to_playhead/41205 To Playhead|40299 To Recorded Position|@to_focused_track/- To Focused Track|@shuffle_left/- Shuffle Left|@shuffle_right/- Shuffle Right|<|>Trim|@start_to_playhead/41305 Region Start to Playhead|@end_to_playhead/41311 Region End to Playhead|@trim_to_next/- Region End to Next Region|@crop/40508 Crop Outside Locators or Marquee|@remove_overlaps/40930 Remove Overlaps|<|>Time Stretch|@stretch_to_locators/41206 To Locators|@stretch_to_bar/- To Nearest Bar|<|-
41999 Bounce Regions in Place|>Convert|@join/40362 Convert to New Audio File|@loops_to_regions/- Convert Loops to Regions|<|>MIDI|40920 Separate by Note Pitch|40894 Separate by MIDI Channel|<
>Folder|@take_next/40125 Next Take|@take_prev/40126 Previous Take|@take_delete/40129 Delete Take|-|40131 Flatten|@flatten_merge/- Flatten and Merge|-|40543 Pack Take Folder|40224 Unpack Take Folder to New Tracks|<|-
>Name and Color|@rename_regions/41589 Rename Regions...|@name_regions/- Name Regions by Track Name|@name_tracks/- Name Tracks by Region Name|-|40704 Region Color...|40707 Color Regions by Track Color|@color_tracks/- Color Tracks by Region Color|<|-
@piano_roll_open/40153 Open in Piano Roll|@score_open/- Open in Score Editor|@event_list_open/- Open in Event List|-|41589 Region Settings..."""
TRACK = """@new_tracks/41067 New Tracks...|@new_audio/40001 New Audio Track|@new_inst/40701 New Software Instrument Track|@duplicate_track/- New Track with Duplicate Settings|40062 New Track with Duplicate Settings and Content|-|@delete_tracks/40005 Delete Track|-
@create_stack/42785 Create Track Stack|@flatten_stack/- Flatten Track Stack|@stack_open/- Open Track Stack|@stack_close/- Close Track Stack|-
@rename_track/40696 Rename Track|40357 Assign Track Color...|@icons_choose/- Assign Track Icon...|@icons_selected/- Track Icon by Name|-|@hide_tracks/41593 Hide Selected Tracks|@unhide_all/41594 Unhide All Tracks|-
>Automation|@automation_view/40926 Show Automation|-|40401 Read|40402 Touch|40404 Latch|40403 Write|-|@automation_del_visible/- Delete Visible Automation|@automation_del_all/- Delete All Automation|<
>Freeze|@freeze_on/41223 Freeze Track|@freeze_off/41644 Unfreeze Track|<|40405 Bounce Track in Place|-
_S&M_COPYFXCHAIN5 Copy Channel Strip Setting|_S&M_COPYFXCHAIN7 Paste Channel Strip Setting|40772 Group Settings..."""
RULER = """42398 Paste|@select_all/40182 Select All|40769 Deselect All|-|@region_here/40214 Create MIDI Region|40018 Import Audio File...|-
1068 Cycle On/Off|@cycle_selection/41039 Set Locators by Selection and Enable Cycle|@cycle_marker/- Set Locators by Marker|@zoom_locators/40031 Zoom to Locators|-
@marker_here/40157 Create Marker|@marker_selection/40348 Create Marker for Selection|@marker_rename_here/40614 Rename Marker...|@marker_delete_here/40613 Delete Marker|@lists_marker/40326 Marker List...|-|40256 Tempo or Signature Change...|-
>Section Between Locators|@cut_section/40201 Cut Section|@insert_silence/40200 Insert Silence|@repeat_section/- Repeat Section|@split_locators/40061 Split Regions at Locators|<
>Global Tracks|42323 Show All|-|43485 Marker Track|43487 Arrangement Track|41046 Tempo Track|<
>Ruler Shows|41916 Bars|40367 Bars and Beats|-|43204 Minutes and Seconds|40370 SMPTE Time|40369 Samples|<"""
EMPTY_TRACKS = """@new_tracks/41067 New Tracks...|@new_audio/40001 New Audio Track|@new_inst/40701 New Software Instrument Track|-|42398 Paste|-|@hide_view/- Toggle Hide View|@unhide_all/41594 Unhide All Tracks|40075 Show Output Track"""
MIXER = """@new_tracks/41067 New Tracks...|@new_audio/40001 New Audio Track|@new_inst/40701 New Software Instrument Track|-|41209 Show Output Track|40389 Stereo Out at the Right|40549 Show Plug-ins|40557 Show Sends|40903 Show Track Icons|-|40078 Show Mixer|40083 Dock Mixer|-|@hide_view/- Toggle Hide View|@unhide_all/41594 Unhide All Tracks"""
CURVE = ">Curve|{0} Linear|{1} Hold|{2} S-Curve|{3} Fast Start|{4} Fast End|{5} Bezier|<"
SELECTED = "40335 Copy Selected Points|40336 Cut Selected Points|40333 Delete Selected Points|-|40332 Select All Points|40330 Select Points Inside Locators|-|43588 Delete Redundant Points|-"
LANE = "40883 Bypass Automation|40851 Own Lane|40884 Hide Lane"
POINT = (
    "40154 Set Value...|"
    + CURVE.format(40191, 40192, 40423, 40426, 40427, 40682)
    + "|40054 Delete Point|-|"
    + SELECTED
    + "|"
    + LANE
)
ENVELOPE = (
    "40055 Create Point|"
    + CURVE.format(40191, 40192, 40423, 40426, 40427, 40682)
    + "|-|"
    + SELECTED
    + "|"
    + LANE
)
NOTES = """40012 Cut|40010 Copy|@midi_paste/40011 Paste|40667 Delete|-|40006 Select All|>Select|@midi_highest/- Highest Notes|@midi_lowest/- Lowest Notes|40434 Notes with Same Pitch|40803 Muted Notes|@select_inside/40746 Notes Inside Locators|@midi_following/- All Following|-|40214 Deselect All|40501 Invert Selection|<|-
40046 Split Notes at Playhead|40456 Join Notes|40055 Mute On/Off|@midi_repeat/40882 Repeat Notes|-|40469 Quantize to Grid|40402 Undo Quantization|40765 Force Legato|40457 Humanize...
>Transpose|40177 +1 Semitone|40178 -1 Semitone|40179 +12 Semitones|40180 -12 Semitones|<|>Velocity|40463 +10|40465 -10|<|-|40004 Event Settings..."""
MENUS = [
    ("Media item context", 0, REGION),
    ("Track control panel context", 0, TRACK),
    ("Ruler/arrange context", 0, RULER),
    ("Empty TCP context", 0, EMPTY_TRACKS),
    ("Mixer context", 0, MIXER),
    ("Envelope point context", 0, POINT),
    ("Envelope context", 0, ENVELOPE),
    ("MIDI piano roll context", 32060, NOTES),
]


def items(body, sec, own, command):
    """the entries as they stand in the file. own: those of REAPER's menu. command: from the text before the name to REAPER's command, '-' leaves the entry out"""
    o = []
    there = {x.split(" ", 1)[0] for x in own}
    for e in body.replace("\n", "|").split("|"):
        e = e.strip()
        if e == "-":
            o += ["-1"] if o and o[-1] != "-1" and o[-1][:2] != "-2" else []
        elif e == "<":
            while o[-1] == "-1":
                o.pop()
            # nothing left in it
            if o[-1][:2] == "-2":
                o.pop()
            else:
                o.append("-3")
        elif e[:1] == ">":
            o.append("-2 " + e[1:])
        elif e:
            a, t = e.split(" ", 1)
            n = a if a in there or a[:2] == "_S" else command(a, sec)
            if n != "-":
                o.append(f"{n} {t}")
    while o[-1] == "-1":
        o.pop()
    return o


def native(path):
    """{menu: its entries} of an exported file"""
    o = {}
    for l in open(path):
        if l[0] == "[":
            n = l.strip()[1:-1]
            o[n] = []
        elif l.startswith("item_"):
            o[n].append(l.rstrip("\n").split("=", 1)[1])
    return o


def text(path, command, script):
    """script: puts the script of a key into the place of REAPER's command"""
    own = native(path)
    return "\n".join(
        f"[{n}]\n"
        + "".join(
            f"item_{i}={x}\n"
            for i, x in enumerate(
                items(body, sec, own[n], command)
                + ["-1", "-2 REAPER"]
                + [x if sec else script(x) for x in own[n]]
                + ["-3"]
            )
        )
        for n, sec, body in MENUS
    )
