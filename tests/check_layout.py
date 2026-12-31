#!/usr/bin/env python3
"""Checks theme/rtconfig (the layout of the theme) without REAPER.

REAPER reports hardly any mistake in a layout: a wrong name simply is 0, and the element is missing. So this looks for the traps that
have caught us, and for the numbers that must be the same in the layout, in the pictures and in the scripts."""

from common import *
import glob, importlib.util, re

sys.path.insert(0, ROOT + "/theme")
import kit
import walter
from parts import mcp, symbols

# keymap/ has a build.py, too
spec = importlib.util.spec_from_file_location("theme_build", ROOT + "/theme/build.py")
build = importlib.util.module_from_spec(spec)
spec.loader.exec_module(build)

SCALES = (1, 1.25, 1.5, 2)
report = Report("layout")
ck = report.check


def without_comments(text):
    """and a statement that goes on behind a backslash becomes one line"""
    return re.sub(r"\\\n", " ", re.sub(r"(?m)[ \t]*;.*$", "", text))


def check_names(look, text):
    """REAPER replaces the name of a def everywhere, also at the beginning of a longer word, and it does not
    distinguish capitals: "def TRACK" would also change "track_selected"."""
    code = without_comments(text)
    defs = re.findall(r"(?m)^def[ \t]+(\w+)", code)
    words = set(re.findall(r"[A-Za-z_]\w*", code))
    for name in defs:
        longer = [w for w in words if w != name and w.lower().startswith(name.lower())]
        ck(f"{look}: {name} is not the beginning of another name", not longer, longer)
    ck(f"{look}: no name twice", len(defs) == len(set(defs)))

    # The comment would become a part of the value, and hide the rest of each line that uses it.
    comments = re.findall(r"(?m)^def[ \t].*;.*$", text)
    ck(f"{look}: no comment behind a def", not comments, comments[:3])


def check_macros(look, text):
    """every word at the beginning of a line is one of REAPER or a macro, and every macro is used"""
    lines = without_comments(text).split("\n")
    macros = set(re.findall(r"(?m)^macro (\w+)", text))
    used = set()
    for line in lines:
        words = line.split()
        if not words:
            continue
        if words[0] in macros:
            used.add(words[0])
        elif words[0] not in REAPER_WORDS:
            ck(f"{look}: {words[0]} is known", False, line.strip())
    ck(f"{look}: every macro is used", macros == used, sorted(macros - used))


REAPER_WORDS = set(
    """def macro endmacro set clear custom front define_parameter Layout EndLayout layout_dpi_translate
    tinttcp""".split()
)
with open(ROOT + "/theme/rtconfig/1-settings.txt") as f:  # the global switches
    REAPER_WORDS |= set(re.findall(r"(?m)^\w+", f.read()))


def check_arguments(look, text):
    """each macro gets as many arguments as it has parameters"""
    code = without_comments(text)
    macros = {name: rest.split() for name, rest in re.findall(r"(?m)^macro (\w+)(.*)$", code)}
    for line in code.split("\n"):
        name, _, rest = line.strip().partition(" ")
        if name in macros:
            given = re.findall(r"'[^']*'|\S+", rest)
            wanted = macros[name]
            ck(
                f"{look}: arguments of {name}",
                len(given) == len(wanted),
                line.strip(),
            )


def check_elements(look, text):
    """whoever searches for the name of an element, like tcp.mute, finds the line that places it. A name that is put together
    ("panel##.mute") cannot be found. Only in a row of our own elements the end may be added: tcp.custom.sym + _kick"""
    PANEL = r"(?:(?:master\.)?(?:tcp|mcp)|envcp|trans)\."
    written = set(re.findall(rf"(?<![\w.]){PANEL}[\w.]+", without_comments(text)))
    placed = set()
    for statement in walter.expand(text):
        placed |= set(re.findall(rf"^(?:set|custom|front) ({PANEL}[\w.]+)", statement))

    def can_be_found(name):
        if any(name == w or name.startswith(w + ".") for w in written):
            return True
        return ".custom." in name and any(
            re.fullmatch(re.escape(w) + r"(?:_\w+|\d+)(?:\.\w+)*", name) for w in written
        )

    hidden = sorted(name for name in placed if not can_be_found(name))
    ck(f"{look}: every element can be found by its name", placed and not hidden, hidden[:8])


def check_symbols(look, text):
    names = re.findall(r"(?m)^\ttrackSymbol elements \w+ place\t(\w+) (\d+)", text)
    ck(
        f"{look}: the icons have the numbers of theme/parts/symbols.py",
        names == [(name, str(i + 1)) for i, name in enumerate(symbols.ART)],
        names,
    )


def check_meters(look, text, variant):
    """the meter pictures are drawn for exactly these places"""
    sizes = mcp.look(kit.Ctx(variant))
    macros = dict(re.findall(r"(?ms)^macro (\w+).*?\n(.*?)^endmacro", text))
    strips = zip(("stripSizesNormal", "stripSizesNarrow", "stripSizesWide"), sizes["widths"])
    strips = [(name, width, False) for name, width in strips]
    strips.append(("stripSizesMaster", sizes["widths"][0], True))
    for name, width, master in strips:
        meters = [mcp.Meter(sizes, width, kit.Scale(s), master) for s in SCALES]
        for value, want in (
            ("meterLeft", [m.x for m in meters]),
            ("meterWidth", [m.w for m in meters]),
        ):
            found = re.search(rf"setPerScale {value}\s+(\d+) (\d+) (\d+) (\d+)", macros[name])
            found = [int(x) for x in found.groups()] if found else None
            ck(f"{look}: {value} in {name}", found == want, (found, want))


def check_parameters(look, text):
    """scripts find a parameter by its name, and an unknown one does nothing"""
    here = set(re.findall(r"(?m)^define_parameter (lg\w+)", without_comments(text)))
    here |= {f"lg{kind}{i}" for i in range(88) for kind in ("Icon", "Letter")}
    here |= {f"lgSlots{i}" for i in range(270)}
    if "lgLevelFrom" in text:
        here |= {f"lg{kind}{i}" for i in range(32) for kind in ("Level", "Peak")}
    else:  # a theme without scripts, the script looks for them first
        here |= {"lgLevelFrom"}
    files = glob.glob(ROOT + "/scripts/**/*.lua", recursive=True) + glob.glob(ROOT + "/menus/*.lua")
    wanted = set()
    for path in files:
        with open(path) as f:
            wanted |= set(re.findall(r"\blg[A-Z]\w*", f.read()))
    wanted = {name for name in wanted if name not in ("lgIcon", "lgSlots", "lgLetter", "lgLevel")}
    ck(f"{look}: scripts use only parameters that exist", wanted <= here, sorted(wanted - here))


for variant, name in build.LOOKS.items():
    for scripts in (True, False):
        look = name if scripts else name + " without scripts"
        text = build.rtconfig(kit.Ctx(variant), scripts)
        check_names(look, text)
        check_macros(look, text)
        check_arguments(look, text)
        check_elements(look, text)
        check_symbols(look, text)
        check_meters(look, text, variant)
        check_parameters(look, text)
        if not scripts:
            ck(f"{look}: calls no script", "_RS" not in text and "_SWS" not in text)
sys.exit(report.end())
