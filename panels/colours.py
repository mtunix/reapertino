"""The colours that all panels share. Those of a single panel are in parts/<panel>.py.

This is the file to change for other colours. Then run panels/build.py and install.py.

Each line is one of these:

  "name": ("#262626", "#4E4E4E"),    Dark 13 and Classic
  "name": "#F7CC26",                 the same in both looks
  "name": "mixer.text",              a colour of the mixer, see look() in theme/parts/mcp.py
  "name": "theme.mute",              a colour of theme/palettes/dark13.toml or classic.toml

A few colours need a calculation, they are functions. The scripts of the panels use the names, see
dist/panels/look.lua.
"""

from kit import mix


def preview(theme, mixer):
    return mix(theme["mute"], mixer["btn"], 0.3)


COLOURS = {
    # All panels. dim, faint: small print that has to be read, 4:1 or more on panel and card
    "panel": ("mixer.strip", "#4E4E4E"),
    "head": ("#262626", "#424242"),
    "line": ("#121212", "#303030"),
    "card": ("#1A1B1C", "#545454"),
    "row": ("#27282A", "#4A4A4A"),
    "field": ("#0F0F10", "#383838"),
    "grid": ("#2C2D2F", "#303030"),  # lines on a field
    "text": "mixer.text",
    "dim": ("#A0A0A2", "#D0D0D0"),
    "faint": ("#8A8A8C", "#BEBEBE"),
    # Buttons
    "button": "mixer.btn",
    "button_text": "mixer.text",
    "off": ("#29292A", "#484848"),
    "off_text": ("#78787A", "#A0A0A0"),
    # Slots of plug-ins
    "fx": "mixer.fx",
    "instrument": ("#007D2A", "theme.slot_instr"),
    "midifx": ("#3A3C40", "#646464"),
    # The modes of automation
    "read": "mixer.read",
    "touch": "mixer.touch",
    "latch": "mixer.latch",
    "preview": preview,
    "write": "mixer.write",
    # As in the track headers and the mixer. well: behind a number, empty: a free slot
    "mute": "theme.mute",
    "solo": "theme.solo",
    "rec": "theme.rec",
    "input": "theme.input",
    "accent": "theme.accent",
    "well": "mixer.well",
    "empty": ("#1E1E1E", "#505050"),
    "groove": "mixer.bar",
    # The number above the level meter
    "peak": ("#00D544", "mixer.green"),
    "clip": "#FF4A42",
    # The inspector, measured in Apple's picture. title, sub: headers. value: units and pop-ups
    "title": ("#E0E0E0", "#B8B8B8"),
    "sub": ("#9D9D9D", "mixer.text"),
    "value": ("#A9A9AA", "mixer.text"),
    # box, stripe: the lines of the sections, in turns. rowline, group: thin lines between them
    "box": ("#1C1C1C", "#515151"),
    "stripe": "#4D4D4D",
    "rowline": ("#232323", "#515151"),
    "group": ("#343434", "#464646"),
    # entry: a field. set_text, empty_text: what is written on fields and on free slots
    "entry": ("#141414", "#424242"),
    "empty_text": ("#707070", "#969696"),
    "set_text": ("#828282", "#BEBEBE"),
    # Lines between the parts. seam: sections, edge: above the strips, split: between two strips
    "seam": ("#171717", "#3A3A3A"),
    "edge": ("#000000", "#303030"),
    "split": ("#3E3E3E", "#464646"),
    # Fader and level meter. block: behind the meter, axis, dash, dot: the scale, slit: the fader
    # runs in it, gain: gain reduction. green, yellow, top: the meter from the bottom to the top
    "number_field": ("#171717", "mixer.well"),
    "block": ("#171717", "mixer.bar"),
    "axis": ("#060606", "#1E1E1E"),
    "dash": ("#5C5C5C", "#8C8C8C"),
    "dot": ("#383838", "#707070"),
    "slit": ("#080808", "mixer.well"),
    "gain": ("#7C2AC6", "#9654D6"),
    "top": ("#FF8C00", "#EB5A28"),
    "yellow": "#FED400",
    "green": ("#00D544", "#3CCD55"),
    "meter": ("#00CD42", "#3DD658"),
    "hot": "#F7CC26",
    "over": "#FF781E",
    "tick": ("#707072", "#969696"),
    "number": ("#969698", "#C4C4C4"),
    # The library, measured in Apple's pictures of the browser (Logic 13) and the library (Logic
    # 11). row_a, row_b: stripes of the list
    "b_head": ("#262626", "#313131"),
    "b_line": ("#1A1A1A", "#282828"),
    "b_list": ("#1C1C1C", "#3D3D3D"),
    "row_a": ("#191919", "#3D3D3D"),
    "row_b": ("#141414", "#383838"),
    "b_track": ("#272727", "#383838"),
    "b_thumb": ("#686868", "#767676"),
    "b_foot": ("#222222", "#474747"),
    "b_field": ("#181818", "#3A3A3A"),
    "b_edge": ("#2F2F2F", "#4A4A4A"),
    "b_hint": ("#979797", "#8C8C8C"),
    "b_text": "#DBDBDB",
    "b_path": ("#999999", "#AAAAAA"),
    "b_small": ("#767676", "#A0A0A0"),
    "b_mark": ("#959595", "#B0B0B0"),
    # chosen: the row that is chosen, way: chosen on the way to the last column
    "chosen": ("#0A3B61", "#2C5C96"),
    "way": ("#393939", "#535353"),
    # Its buttons. b_dead: does nothing now, on: switched on
    "b_button": ("#373737", "#595959"),
    "b_dead": ("#2D2D2D", "#505050"),
    "on": ("#0062AD", "#346EB6"),
    "on_text": ("#D8E7F2", "#F0F0F0"),
    # Its cards and tags. t_...: the kinds of plug-ins, each with a lighter second colour
    "b_card": ("#303031", "#464646"),
    "b_group": ("#3D3E3F", "#545454"),
    "b_tag": ("#252526", "#363636"),
    "t_kind": "#983CB9",
    "t_kind2": "#CE60E2",
    "t_plug": "#239941",
    "t_plug2": "#46CE68",
    "t_fx": "#B39500",
    "t_fx2": "#DEBE28",
    "t_type": "#4C5CD6",
    "t_type2": "#828FFF",
    # Entries of menus and lists: chosen, under the mouse. curve: of the equalizer
    "select": ("#0058A0", "#346EB6"),
    "hover": "#FFFFFF",
    "curve": ("#00C6EC", "#76B0E8"),
    # The mixer
    "name": "mixer.name",
    "ring": "mixer.ring",
    "knob": "mixer.knob",
}
