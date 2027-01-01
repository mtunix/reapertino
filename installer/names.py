"""The names of everything that belongs to this project in REAPER's resource folder.

Installed copies and the projects of users depend on them, so they stay as they are.
"""

import re

# the two looks: our name for it -> the name of its theme and key map
VARIANTS = {"classic": "ReaPertinoClassic", "dark13": "ReaPertinoDark13"}
# The classic look can have the keys of two versions of Logic: version -> its key map in
# dist/KeyMaps. Both are installed under the name of the look, so only one can be there
CLASSIC_KEY_MAPS = {"11.2": "ReaPertinoClassic", "12.3": "ReaPertinoClassic12"}
# What the user calls the panel with the sounds: Logic 13 has no Library any more, its sounds are in
# the Browser. The scripts read it in panels/look.lua, where panels/build.py writes it
LIBRARY = {"classic": "Library", "dark13": "Browser"}

# In the resource folder of REAPER
INI_FILE = "reaper.ini"
KEY_FILE = "reaper-kb.ini"
MENU_FILE = "reaper-menu.ini"
MOUSE_FILE = "reaper-mouse.ini"
# what scripts remember between two starts of REAPER
STATE_FILE = "reaper-extstate.ini"

SCRIPTS = "Scripts/ReaPertino"
# keeps the control bar up to date; __startup.lua starts it together with REAPER
HELPER = "reapertino_control_bar_state.lua"
STARTUP = "Scripts/__startup.lua"
# Our effects. Projects that use them look for them at this place. The voice of Flex Pitch:
EFFECTS = "Effects/ReaPertino"
VOICE = "reapertino_voice.jsfx"
# REAPER and its user write to these too. They are swapped in together, at the last moment
SHARED = (KEY_FILE, MENU_FILE, MOUSE_FILE, STATE_FILE, STARTUP, INI_FILE)
# for REAPER's own window for track icons. Stands under dist/ in the project, under Data/ there
PICTURES = "track_icons/ReaPertino"
BACKUPS = "ReaPertino-Backups"
# ends the name of a file that is being written
TMP = ".reapertino-tmp"
# Belongs to the user: favourites, folders and patterns; own pages of the Smart Controls
DATA = ("Data/ReaPertino", "Data/ReaPertinoSmartControls")

# How our entries begin, today's name first: script names in reaper-kb.ini, and file names
ID = ("RSREAPERTINO", "RSLOGIC")
FILE = ("reapertino_", "logic_")


class Before:
    """Until 2026-12-26 this project had no name of its own. Files, scripts and settings from that
    time are found, replaced and taken over"""

    VARIANTS = ("LogicClassic", "LogicDark13")
    PICTURES = "track_icons/Logic"
    SCRIPTS = "Scripts/Logic Pro"
    HELPER = "logic_control_bar_state.lua"
    BACKUPS = "LogicPro-Backups"
    TMP = ".logic-tmp"
    DATA = ("Data/LogicLibrary", "Data/LogicSmartControls")


# The themes that are ours, also those of earlier versions
THEMES = {f"{name}.ReaperThemeZip" for name in (*VARIANTS.values(), *Before.VARIANTS)}

# The scripts of the control bar, the mixer and the menus: REAPER has to know them without our keys
# too, see known_without_keys(). These are their names behind RSREAPERTINO_
WITHOUT_KEYS = set(
    """
    AUTOMATION_VIEW BOUNCE_REGIONS DRUM_REPLACE FLEX INSPECTOR LIBRARY LIVE_LOOPS LOOPS MARKER_LIST
    NEW_TRACKS PROJECT_BAY SAMPLER_TRACK SMART STEPS TRANSFORM
    FORWARD PLAY_ONLY RECORD REPLACE REWIND STOP TUNER
    FOLLOW_STACKS TOOL_POINTER WAVEFORM_ZOOM
    SLOT_INSTRUMENT SLOT_MIDI
    """.split()
)
# ... and how the names of all others begin
FAMILIES_WITHOUT_KEYS = ("ALTERNATIVE", "FREEZE_", "ICONS_", "LCD_", "LISTS", "MENU_", "TIMEBASE_")


def renamed(text):
    """a text of the user with the names of today in place of those before 2026-12-26"""
    text = re.sub(r"\b_RSLOGIC_(?=\w)", f"_{ID[0]}_", text)
    return re.sub(r"\blogic_(?=\w+\.(?:lua|png)\b)", FILE[0], text)


def is_our_command(command):
    """is this command of a key one of our scripts?"""
    return bool(command) and command.startswith(tuple("_" + name for name in ID))


def menus_of_look(content, variant):
    """the bytes of a menu file with the name that the library has in this look. Those in dist/ have
    the one of the classic look"""
    entry = rf"(\b_{ID[0]}_LIBRARY )(?:{'|'.join(LIBRARY.values())})\b".encode()
    return re.sub(entry, lambda found: found[1] + LIBRARY[variant].encode(), content)


def known_without_keys(command):
    """does REAPER know the script of this command in an installation without our keys too?"""
    prefix = f"_{ID[0]}_"
    name = command.removeprefix(prefix)
    return command.startswith(prefix) and (
        name in WITHOUT_KEYS or name.startswith(FAMILIES_WITHOUT_KEYS)
    )
