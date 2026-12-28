"""Writes KEYS.md out of mapping.tsv (called by build.py)."""

import re
import build as B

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


def name(f, midi):
    if f in SHORT:
        t = SHORT[f]
    else:
        t = f
        m = re.match(r"Transpose .*?([+-]\d+) Semitone", t)
        if m:
            t = f"Transpose {m.group(1)} semitone" + ("s" if "12" in m.group(1) else "")
        m = re.match(r"(Select|Toggle) (Next|Previous) Region/Cell/Event or", t)
        if m:
            t = (
                f"Select {m.group(2).lower()} region"
                if m.group(1) == "Select"
                else f"Add {m.group(2).lower()} region to the selection"
            )
        t = re.sub(
            r"Regions?/Cells?/(Folders?|Scenes|Events)|Regions?/(Cells?|Events?)(/Marquee)?|Notes/Regions",
            lambda x: "Regions" if "Regions" in x.group(0) else "Region",
            t,
        )
        t = (
            t.replace(" (Global)", "")
            .replace("/Notes", "")
            .replace(" per Tracks / Fill Cell", " per Track")
            .replace("Cycle/Loop", "Cycle")
            .replace(" Take Folder/Cell", " Take Folder")
            .replace("Cells/Events", "")
            .replace("Toggle Channel Strip ", "Track ")
            .replace(" or Marquee Selection", " or Marquee")
        )
    if midi:
        t = re.sub(r"\bRegions\b", "Notes", t)
        t = re.sub(r"\bregions\b", "notes", t)
        t = re.sub(r"\bRegion\b", "Note", t)
        t = re.sub(r"\bregion\b", "note", t)
    return t


MARK = {"same": "", "close": "≈", "partial": "◐"}
HEAD = """# Keys

Logic's keys on this keyboard: **Ctrl** = Command, **Alt** = Option, **Super** = Control.

≈ does nearly the same. ◐ does only a part of it. No mark: does the same as in Logic.
*Classic* follows Logic 11.2, *Dark 13* follows Logic 13. Most keys are equal; where they differ, the row says which one it is.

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


def text():
    rows = B.load("mapping.tsv")
    L = [HEAD]
    extra = B.load("extra-keys.tsv")
    order = []
    for r in rows:
        if r["group"] not in order:
            order.append(r["group"])

    def keycell(k):
        return " or ".join(k)

    for g in order:
        L.append(f"## {g}\n\n| Key | Does | |\n|---|---|---|\n")
        out = []
        for r in rows:
            if r["group"] != g:
                continue
            if re.match(r"(Go to Marker Number|Recall Screenset) \d+$", r["logic_function"]):
                if r["logic_function"] == "Go to Marker Number 1":
                    out.append([["Keypad 1 ... 9"], "Go to marker 1 ... 9", "both", "", ""])
                    out.append([["Super+Keypad 0 ... 9"], "Go to marker 10 ... 19", "both", "", ""])
                if r["logic_function"] == "Recall Screenset 1":
                    out.append([["1 ... 9"], "Screenset 1 ... 9", "both", "", r["note"]])
                continue
            n = name(r["logic_function"], r["section"] == "midi")
            k = B.linux(r["chord"])
            if "super" in k.lower():
                x = [e["extra"] for e in extra if e["chord"] == r["chord"]]
                if x:
                    k = B.linux(x[0])
            key = (n, r["variant"], r["grade"], r["note"])
            for o in out:
                if (o[1], o[2], o[3], o[4]) == key:
                    o[0].append(k)
                    break
            else:
                out.append([[k], n, *key[1:]])
        for k, n, v, gr, note in out:
            info = " ".join(x for x in (MARK.get(gr, ""), note) if x)
            n += {"both": "", "classic": " *(Classic)*", "dark13": " *(Dark 13)*"}[v]
            L.append(f"| {keycell(k)} | {n} | {info} |\n".replace("| \\ |", "| \\\\ |"))
        L.append("\n")
    L.append(MOUSE.lstrip("\n"))
    for e in extra:
        n = [
            (name(r["logic_function"], False), r["variant"])
            for r in rows
            if r["chord"] == e["chord"] and r["section"] == "main"
        ]
        L.append(
            f"| {B.linux(e['chord'])} | {B.linux(e['extra'])} | "
            + ", ".join(
                a + {"both": "", "classic": " *(Classic)*", "dark13": " *(Dark 13)*"}[v]
                for a, v in n
            )
            + " |\n"
        )
    L.append(TAIL)
    return "".join(L)
