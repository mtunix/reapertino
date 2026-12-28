"""Keys: how mapping.tsv writes them, and what REAPER calls them.

A chord is a text in Logic's words, such as "ctrl+shift+r" or "kp:enter". The modifiers are cmd,
alt, ctrl and shift. On this keyboard cmd is Ctrl, and ctrl is Super (REAPER calls it Logo).

The key codes were tested with REAPER 7.86 on Linux.
"""

# name -> (code, character, character with Shift)
PUNCT = {
    "semicolon": (186, ";", ":"),
    "equal": (187, "=", "+"),
    "comma": (188, ",", "<"),
    "minus": (189, "-", "_"),
    "period": (190, ".", ">"),
    "slash": (191, "/", "?"),
    "backquote": (192, "`", "~"),
    "bracketleft": (219, "[", "{"),
    "backslash": (220, "\\", "|"),
    "bracketright": (221, "]", "}"),
    "quote": (222, "'", '"'),
}

# name -> (code, name in REAPER)
NAMED = {
    "left": (32805, "Left"),
    "up": (32806, "Up"),
    "right": (32807, "Right"),
    "down": (32808, "Down"),
    "home": (32804, "Home"),
    "end": (32803, "End"),
    "pageup": (32801, "Page Up"),
    "pagedown": (32802, "Page Down"),
    "insert": (32813, "Insert"),
    "delete": (32814, "Delete"),
    "backspace": (8, "Backspace"),
    "enter": (13, "Enter"),
    "tab": (9, "Tab"),
    "space": (32, "Space"),
    "escape": (27, "ESC"),
    **{f"f{i}": (111 + i, f"F{i}") for i in range(1, 13)},
}

# the numeric keypad, "kp:" + name -> (code, name in REAPER)
KEYPAD = {
    "0": (96, "0"),
    **{str(i): (96 + i, str(i)) for i in range(1, 10)},
    "multiply": (106, "*"),
    "plus": (107, "+"),
    "minus": (109, "-"),
    "period": (110, "."),
    "slash": (111, "/"),
    "enter": (32781, "Enter"),
}

# the mouse wheel, name -> (code, name in REAPER)
WHEEL = {"wheel": (248, "Mousewheel"), "hwheel": (216, "HorizWheel")}
WHEEL_FLAGS = 255
WHEEL_MODIFIER = {"cmd": 1, "alt": 2, "shift": 4}  # REAPER adds them to the code

# The flags of a key: this one says that a key code follows, without it a character follows
IS_KEY_CODE = 1
MODIFIER = {"shift": 4, "cmd": 8, "alt": 16, "ctrl": 32}

SHIFTED_DIGITS = ")!@#$%^&*("  # on a US keyboard

# in the order in which REAPER writes them, and in which people do
REAPER_MODIFIERS = {"cmd": "Ctrl", "alt": "Alt", "shift": "Shift", "ctrl": "Logo"}
PEOPLES_MODIFIERS = {"cmd": "Ctrl", "ctrl": "Super", "alt": "Alt", "shift": "Shift"}


def split(chord):
    """(set of modifiers, key)"""
    *modifiers, key = chord.split("+")
    return frozenset(modifiers), key


def norm(chord):
    """the same chord with its modifiers in a fixed order"""
    modifiers, key = split(chord)
    return "+".join([m for m in ("ctrl", "alt", "shift", "cmd") if m in modifiers] + [key])


def code(chord):
    """chord -> (flags, code, name as REAPER writes it)"""
    modifiers, key = split(chord)
    before = "".join(REAPER_MODIFIERS[m] + "+" for m in REAPER_MODIFIERS if m in modifiers)
    before_shifted = before.replace("Shift+", "")
    flags = IS_KEY_CODE + sum(MODIFIER[m] for m in modifiers)

    if key in WHEEL:
        number, name = WHEEL[key]
        number += sum(WHEEL_MODIFIER[m] for m in modifiers)
        return WHEEL_FLAGS, number, before + name
    if key.startswith("kp:"):
        number, name = KEYPAD[key.removeprefix("kp:")]
        return flags, number, before + "NumPad " + name
    if key in NAMED:
        number, name = NAMED[key]
        return flags, number, before + name
    if key in PUNCT:
        number, plain, shifted = PUNCT[key]
        character, name = plain, before + plain
        if "shift" in modifiers:
            character, name = shifted, before_shifted + shifted
        # REAPER stores these as characters
        if modifiers <= {"shift"}:
            return 0, ord(character), name
        return flags, number, name
    # Shift+digit arrives as the character too (US keyboard); KEY 5 49 never fires
    if key.isdigit() and "shift" in modifiers:
        character = SHIFTED_DIGITS[int(key)]
        return flags - IS_KEY_CODE - MODIFIER["shift"], ord(character), before_shifted + character
    return flags, ord(key.upper()), before + key.upper()


_chord_of_name = {}


def by_name(name):
    """name in REAPER's list of actions -> chord, None when there is no such key"""
    if not _chord_of_name:
        keys = [*"abcdefghijklmnopqrstuvwxyz0123456789", *PUNCT, *NAMED]
        keys += ["kp:" + key for key in KEYPAD]
        for bits in range(16):
            all_modifiers = enumerate(("ctrl", "alt", "shift", "cmd"))
            modifiers = [m for bit, m in all_modifiers if bits >> bit & 1]
            # REAPER knows no wheel with Super
            wheels = [] if "ctrl" in modifiers else list(WHEEL)
            for key in keys + wheels:
                chord = "+".join([*modifiers, key])
                _chord_of_name[code(chord)[2]] = chord
    return _chord_of_name.get(name)


def linux(chord):
    """chord -> its name on this keyboard, for people"""
    modifiers, key = split(chord)
    special = {
        "pageup": "Page Up",
        "pagedown": "Page Down",
        "wheel": "wheel",
        "hwheel": "sideways wheel",
    }
    if key.startswith("kp:"):
        name = "Keypad " + KEYPAD[key.removeprefix("kp:")][1]
    elif key in PUNCT:
        name = PUNCT[key][1]
    elif key in special:
        name = special[key]
    else:
        name = key.capitalize()
    return "+".join([PEOPLES_MODIFIERS[m] for m in PEOPLES_MODIFIERS if m in modifiers] + [name])
