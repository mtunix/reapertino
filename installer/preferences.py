"""The settings of REAPER that an installation changes in reaper.ini.

To leave one of them as it is in your REAPER, delete its line here and install again. uninstall
brings the old values back.
"""

import re

# (key, value, how, what it does)
#
# key:  a key of the section [reaper]. For another section: "[section]key"
# how:  "set"        replaces the value
#       "new"        writes the value only when there is none yet
#       "bits"       the value is a sum of switches (1, 2, 4, 8 ...). These are turned on, the
#                    others stay as they are
#       "bits5"      the same. 5 is what REAPER takes when the key is not in the file
#       "bits5-8"    the same, and 8 is turned off
PREFS = [
    # ---- the control bar (REAPER calls it the transport)
    ("transflags", 3, "bits", 'no playrate control (1), no "Stopped" text (2)'),
    ("transport_vis", 1, "set", "it is shown"),
    ("transport_dock", 1, "set", "it is part of the main window"),
    ("transport_dock_pos", 3, "set", "it stands at the top of the main window"),
    ("projtimemode", 6, "set", "the ruler counts bars (new projects)"),
    ("projtimemode2", 2, "set", "the control bar shows bars and beats (new projects)"),
    ("custommenu", 0, "bits5-8", "the toolbar below it is hidden, the button Toolbar shows it"),
    # In each of these places REAPER can show any toolbar ("Switch toolbar" in the right-click menu)
    # and remembers its number. Ours only fit where they belong: after a switch to toolbar 2 the
    # entries of our Edit menu would stand above the tracks, as text
    ("toolbar:header", 0, "set", "the toolbar below the control bar is toolbar 1"),
    ("toolbar:main", 12, "set", "above the tracks is the main toolbar"),
    ("toolbar:midi_pianoroll", 13, "set", "the piano roll has its own toolbar ..."),
    ("toolbar:midi_evtlist", 14, "set", "... and the event list too"),
    #
    # ---- regions (REAPER calls them items)
    ("labelitems2", 1031, "set", "the name stands on top of the region"),
    ("itemlabel_hideheight", 14, "set", "... also on low tracks"),
    # So that notes and waveforms do not run through the name
    ("peaksedges", 8, "bits7", "... on a field in the colour of the region"),
    ("unselitem_tintalpha", 4, "set", "that field has exactly the track colour (4 of 4) ..."),
    ("selitem_tintalpha", 1, "set", "... on a selected region the light tone of its title band"),
    # Colours come from the track, the region or the take
    ("tinttcp", 1832, "set", "regions and waveforms are coloured, track names have no field"),
    ("itemicons", 4181, "set", "fewer buttons on regions"),
    ("trackitemgap", 0, "set", "regions fill the whole track height"),
    #
    # ---- the arrange window
    ("griddot", 0, "set", "solid grid lines"),
    ("gridinbg", 1, "set", "grid lines run over the regions, under notes and waveforms"),
    ("leftpanewid", 408, "set", "width of the track headers"),
    ("defvzoom", 2, "set", "track height of new projects"),
    ("toppane", 50, "set", "height of the ruler"),
    # Lines of markers and regions stay in the ruler (32), named regions (256) and markers (131072)
    # show no number, no empty row for tempo changes (2048)
    ("rulerlayout", 133408, "bits", "a tidy ruler"),
    ("zoomshowarm", 0, "set", "a record enabled track keeps its height"),
    # It cuts a step into the level line
    ("midivu", 3, "bits", "no MIDI activity in the track meters"),
    # Neither "Bass [items] 3 [FX] 2" nor "Marquee select items" (65536)
    ("help", 65536, "set", "no text under the track headers"),
    #
    # ---- recording, playing and editing
    ("loopnewitems", 32, "set", "new regions do not repeat by themselves, key L does that"),
    ("promptendrec", 0, "set", "no question after recording"),
    ("scrubmode", 0, "set", "no scrub sound when a key moves the playhead"),
    ("undomask", 0, "set", "selecting something is no undo step"),
    ("stopprojlen", 0, "set", "playing goes on behind the last region"),
    ("itemclickmovecurs", 8, "bits3", "the playhead stays when something is pasted"),
    ("screenset_autosave", 1, "set", "screensets remember their changes"),
    #
    # ---- where windows open
    ("[reaper_sexplorer]docked", 1, "new", "the Media Explorer opens like Logic's browsers ..."),
    ("[REAPERdockpref]explorer", "0.50000000 2", "new", "... in docker 2, at the right"),
    ("[regmgr]dock", 1, "new", "the list of markers and regions too ..."),
    ("[REAPERdockpref]regmgr", "0.50000000 2", "new", "... in docker 2"),
    ("[regmgr]flags", 65, "new", "... and it shows the markers, not only the regions"),
    #
    # ---- the mixer
    # New projects: always one row (1), Stereo Out stands at the right end (4)
    ("mixrowflags", 5, "bits48", "one row, Stereo Out at the right"),
    # Without it REAPER does not answer a click on the arrow that the theme draws there
    # (2). REAPER 7.75 or newer: the list of plug-ins can have empty slots (64), where our scripts show
    # "MIDI FX" and "Instrument". An older one does not look at this bit
    ("mixerflag", 66, "bits", "the arrow on a track stack opens and closes it, empty slots"),
    # In the mixer the part above 0 dB holds the peak field and the space below it
    ("vumaxvol", 18, "set", "the meters go up to +18 dB"),
    ("dockermode1", 1, "set", "docker 1 stands at the left: the inspector"),
    ("dockermode2", 3, "set", "docker 2 stands at the right: the library"),
    #
    # ---- the piano roll
    # Only the selected region is shown and can be edited, the others do not pile up
    ("midieditor", 0, "bits198273-1152", "one region at a time"),
    ("midioctoffs", 0, "set", "middle C is C3, as in Logic"),
    ("[midiedit]uselastlen", 1, "set", "new notes are as long as the last one"),
    ("[midiedit]dock", 1, "new", "it opens at the bottom, where the mixer is"),
    (
        "[midiedit]lastvelhand",
        0,
        "new",
        "dragging a note by its middle does not change its velocity",
    ),
    # The button MIDI Draw or key A shows it
    ("[midiedit]lane0", "0 -1 0", "set", "it opens without the velocity lane ..."),
    ("[midiedit]numlanes", 1, "set", "... which is the only lane"),
    ("[midiedit]shownotenames", 4, "bits", "the velocity lane shows how long the notes are"),
    # REAPER would snap its end too, 1 turns that off
    ("[midiedit]snapflags", 1, "set", "a dragged note lands on the grid with its start"),
    ("[midiedit]lastspac", "0.25000000", "new", "the grid is 1/16"),
    #
    # ---- sizes. Some of them grow with the scale of the screen, see scaled_value()
    ("dock_mini_tab_size", 2000, "set", "a docker with a single window has no tab strip"),
    # REAPER writes it only when somebody drags the edge. Until then a panel of ours that opens there
    # gets 80 pixels, whatever height it asks for: the Step Sequencer without a single step
    ("dockheight", 285, "new", "height of the mixer and of the panels at the bottom"),
    ("dockheight_l", 235, "new", "width of the inspector"),
    ("dockheight_r", 300, "new", "width of the library"),
    # REAPER takes 32, which cuts "Final" off at 200 %
    ("lanenamewid", 40, "new", "room for the names of shown track alternatives"),
]

# Which part of the installation a setting belongs to: --no-prefs and so on leave these alone. All
# others belong to the look: without them the theme is not drawn as it is meant
GROUPS = {
    "panels": [
        "projtimemode2",
        "dockermode1",
        "dockermode2",
        "dockheight",
        "dockheight_l",
        "dockheight_r",
    ],
    "menus": [
        "custommenu",
        "toolbar:header",
        "toolbar:main",
        "toolbar:midi_pianoroll",
        "toolbar:midi_evtlist",
    ],
    "prefs": [
        "projtimemode",
        "zoomshowarm",
        "loopnewitems",
        "promptendrec",
        "scrubmode",
        "undomask",
        "stopprojlen",
        "itemclickmovecurs",
        "screenset_autosave",
        "[reaper_sexplorer]docked",
        "[REAPERdockpref]explorer",
        "[regmgr]dock",
        "[REAPERdockpref]regmgr",
        "[regmgr]flags",
        "midieditor",
        "midioctoffs",
        "[midiedit]uselastlen",
        "[midiedit]dock",
        "[midiedit]lastvelhand",
        "[midiedit]lane0",
        "[midiedit]numlanes",
        "[midiedit]shownotenames",
        "[midiedit]snapflags",
        "[midiedit]lastspac",
    ],
}

# Bits of a setting that only one part needs. The setting itself belongs to another one
BITS_OF_GROUPS = {"panels": {"mixerflag": 64}}

# The mixer is drawn for these factory values, status warns when they differ
EXPECTED = {"vuminvol": -62, "sliderminv": -72, "slidermaxv": 12, "slidershex": -1}


def place(key):
    """[section, key] of a key in PREFS"""
    match = re.fullmatch(r"\[(.+?)\](.+)", key)
    return [match[1], match[2]] if match else ["reaper", key]


def bit_rule(how):
    """(REAPER's own value, the bits to turn off) of a "bits" rule in PREFS, None for the other
    rules"""
    match = re.fullmatch(r"bits(\d*)-?(\d*)", how)
    return (int(match[1] or 0), int(match[2] or 0)) if match else None


def screen_scale(ini):
    """how much larger than 100 % REAPER draws, from reaper.ini"""
    match = re.match(r"\s*(\d+(?:\.\d+)?)", ini.get(".swell", "ui_scale") or "")
    return min(4, max(1, float(match[1]))) if match else 1


def scaled_value(key, value, scale):
    """the sizes of dockers and the width of the names of lanes count pixels of the screen; all other
    values are the same everywhere"""
    return round(value * scale) if key.startswith(("dockheight", "lanenamewid")) else value
