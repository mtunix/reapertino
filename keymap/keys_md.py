"""The text of KEYS.md, the page with all keys. build.py calls it and writes the file."""

import re

from chords import linux

# Function of Logic -> shorter words for the page
SHORT = {
    "Set Locators/Loop by Regions/Events/Marquee and Enable Cycle/Loop": "Cycle exactly around the selection",
    "Set Rounded Locators/Loop by Regions/Events/Marquee and Enable Cycle/Loop": "Cycle around the selection, whole bars",
    "Move Locators Forward by Cycle Length / Loop Forward by Loop Length": "Move the cycle right by its length",
    "Move Locators Backwards by Cycle Length / Loop Backwards by Loop Length": "Move the cycle left by its length",
    "Move Region/Event to Playhead Position and Select Next Region/Event (Pickup Clock+)": "Move region to the playhead, select the next",
    "Move Region/Event to Playhead Position (Pickup Clock)": "Move region to the playhead",
    "Crop Regions/Cells outside Locators/Playable Range or Marquee Selection": "Crop regions to locators or marquee",
    "Zoom to Fit Locators, Store Navigation Snapshot": "Zoom to fit the locators",
    "Discard Recording and Return to Last Play Position": "Discard recording and go back",
    "Trim Note End to Following Notes (8 Ticks Gap)": "Trim note ends to the next note",
    "Trim Note End to Remove Overlaps to Following Notes (8 Ticks Gap)": "Trim note overlaps",
    "Toggle Zoom to Fit Selection or All Contents": "Zoom to fit selection or everything, and back",
    "Next Patch, Plug-in Setting or Sampler Instrument": "Next plug-in setting",
    "Previous Patch, Plug-in Setting or Sampler Instrument": "Previous plug-in setting",
    "Toggle Take Folder Quick Swipe Comping Mode": "Quick swipe comping on/off",
    "Toggle Selected Tracks or Channel Strips Automation Latch/Read": "Selected tracks: automation Latch/Read",
    "Toggle Selected Tracks or Channel Strips Automation Off/Read": "Selected tracks: automation Off/Read",
    "Mute Notes/Regions/Cells/Folders On/Off": "Mute regions on/off",
    "Bounce": "Bounce",
    "Select First, or Shift Marquee Selection Left": "Select first region",
    "Select Last, or Shift Marquee Selection Right": "Select last region",
    "Increase Last Clicked Parameter by 1": "Velocity +1",
    "Decrease Last Clicked Parameter by 1": "Velocity -1",
    "Increase Last Clicked Parameter by 10": "Velocity +10",
    "Decrease Last Clicked Parameter by 10": "Velocity -10",
}

# grade of mapping.tsv -> sign in the last column
MARK = {"same": "", "close": "≈", "partial": "◐"}
HEAD = """# Keys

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

"""
MOUSE = """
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
"""
TAIL = """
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
"""

LOOK = {
    "both": "",
    "classic": " *(Classic)*",
    "classic11": " *(Classic, Logic 11.2)*",
    "classic12": " *(Classic, Logic 12.3)*",
    "classic12+dark13": " *(Classic, Logic 12.3; Dark 13)*",
    "dark13": " *(Dark 13)*",
}


# ---------------- Names ----------------


def name(function, midi):
    """a function of Logic in short words. midi: it is for the piano roll, where it means notes"""
    result = SHORT.get(function) or shortened(function)
    if midi:
        for word, new in (
            ("Regions", "Notes"),
            ("regions", "notes"),
            ("Region", "Note"),
            ("region", "note"),
        ):
            result = re.sub(rf"\b{word}\b", new, result)
    return result


def shortened(function):
    """Logic's names list everything that a function works on: "Regions/Cells/Events" """
    transpose = re.match(r"Transpose .*?([+-]\d+) Semitone", function)
    if transpose:
        steps = transpose[1]
        return f"Transpose {steps} semitone" + ("s" if "12" in steps else "")
    neighbour = re.match(r"(Select|Toggle) (Next|Previous) Region/Cell/Event or", function)
    if neighbour:
        which = neighbour[2].lower()
        if neighbour[1] == "Select":
            return f"Select {which} region"
        return f"Add {which} region to the selection"
    result = re.sub(
        r"Regions?/Cells?/(Folders?|Scenes|Events)|Regions?/(Cells?|Events?)(/Marquee)?|Notes/Regions",
        lambda words: "Regions" if "Regions" in words[0] else "Region",
        function,
    )
    for long, short in (
        (" (Global)", ""),
        ("/Notes", ""),
        (" per Tracks / Fill Cell", " per Track"),
        ("Cycle/Loop", "Cycle"),
        (" Take Folder/Cell", " Take Folder"),
        ("Cells/Events", ""),
        ("Toggle Channel Strip ", "Track "),
        (" or Marquee Selection", " or Marquee"),
    ):
        result = result.replace(long, short)
    return result


def key_name(chord, extra_keys):
    """extra_keys: {chord: the key that works in its place}, for those that i3 keeps"""
    result = linux(chord)
    if "super" in result.lower() and chord in extra_keys:
        return linux(extra_keys[chord])
    return result


# ---------------- Tables ----------------


def numbered(row):
    """the rows for a function that Logic has once for each number: [] for all but the first one.
    None: it is not such a function"""
    function = row["logic_function"]
    if not re.match(r"(Go to Marker Number|Recall Screenset) \d+$", function):
        return None
    if function == "Go to Marker Number 1":
        return [
            "| Keypad 1 ... 9 | Go to marker 1 ... 9 |  |\n",
            "| Super+Keypad 0 ... 9 | Go to marker 10 ... 19 |  |\n",
        ]
    if function == "Recall Screenset 1":
        return [f"| 1 ... 9 | Screenset 1 ... 9 | {row['note']} |\n"]
    return []


def table_line(keys, row):
    """keys: all keys that do the same"""
    does = name(row["logic_function"], row["section"] == "midi") + LOOK[row["variant"]]
    info = " ".join(part for part in (MARK.get(row["grade"], ""), row["note"]) if part)
    line = f"| {' or '.join(keys)} | {does} | {info} |\n"
    return line.replace("| \\ |", "| \\\\ |")


def group_table(group, rows, extra_keys):
    lines = []  # texts, and [keys, row] where another key may follow
    entry_of = {}
    for row in rows:
        ready = numbered(row)
        if ready is not None:
            lines += ready
            continue
        same = (
            name(row["logic_function"], row["section"] == "midi"),
            row["variant"],
            row["grade"],
            row["note"],
        )
        if same not in entry_of:
            entry_of[same] = [[], row]
            lines.append(entry_of[same])
        entry_of[same][0].append(key_name(row["chord"], extra_keys))
    texts = [line if isinstance(line, str) else table_line(*line) for line in lines]
    return f"## {group}\n\n| Key | Does | |\n|---|---|---|\n" + "".join(texts) + "\n"


def extra_line(chord, extra, mapping):
    """a key that i3 keeps, and the one in its place"""
    does = [
        name(row["logic_function"], False) + LOOK[row["variant"]]
        for row in mapping
        if row["chord"] == chord and row["section"] == "main"
    ]
    return f"| {linux(chord)} | {linux(extra)} | {', '.join(does)} |\n"


def text(mapping, extra):
    """mapping, extra: the rows of mapping.tsv and extra-keys.tsv"""
    extra_keys = {row["chord"]: row["extra"] for row in extra}
    groups = {}
    for row in mapping:
        groups.setdefault(row["group"], []).append(row)
    result = [HEAD]
    result += [group_table(group, rows, extra_keys) for group, rows in groups.items()]
    result.append(MOUSE.lstrip("\n"))
    result += [extra_line(row["chord"], row["extra"], mapping) for row in extra]
    result.append(TAIL)
    return "".join(result)
