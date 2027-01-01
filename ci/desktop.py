"""What ci/smoke.py and ci/drive.py do with the screen, the windows, the keys and the mouse, on macOS,
Windows and Linux."""

import ctypes
import shutil
import subprocess
import sys
import time

MAC = sys.platform == "darwin"
WINDOWS = sys.platform == "win32"

# Messages, keys and flags of Windows
WM_CLOSE = 0x10
WM_COMMAND = 0x111
ID_NO = 7
VK_CONTROL = 0x11
VK_SHIFT = 0x10
VK_ALT = 0x12
KEY_UP = 2
CURRENT_SETTINGS = -1
WIDTH_AND_HEIGHT = 0x180000
SCREEN_WIDTH, SCREEN_HEIGHT = 0, 1
# for a window in the way, in seconds. The question about WSL goes away by itself after 60
LONGEST_WAIT = 75
FREE_SCREEN = 0x30  # the screen without the taskbar
CLASS_OF_DIALOGS = "#32770"
# "Still Evaluating" in the notice of REAPER, from its top left corner
NOTICE_BUTTON_ON_LINUX = ("488", "395")

LIST_WINDOWS_ON_MAC = (
    'tell application "System Events" to get {name, name of windows, '
    "value of static texts of windows, name of buttons of windows} "
    "of (processes whose background only is false)"
)
LIST_WINDOWS_ON_WINDOWS = (
    "Get-Process | Where-Object MainWindowTitle | "
    'ForEach-Object { $_.ProcessName + ": " + $_.MainWindowTitle }'
)
ANSWER_NO_ON_MAC = """
tell application "System Events"
tell process "REAPER"
repeat with w in windows
if exists button "No" of w then
click button "No" of w
return "answered"
end if
end repeat
end tell
end tell
"""
CLOSE_NOTICES_ON_MAC = """
tell application "System Events"
tell process "REAPER"
repeat with w in windows
if exists button "Still Evaluating" of w then click button "Still Evaluating" of w
if exists button "Close" of w then click button "Close" of w
end repeat
end tell
end tell
"""


def apple_script(script):
    """runs the script; each line is an argument of its own"""
    command = ["osascript"]
    for line in script.strip().split("\n"):
        command += ["-e", line]
    return subprocess.run(command, capture_output=True, text=True, errors="replace", timeout=30)


def user32():
    """the library of Windows for windows and keys. Handles are pointers: without these types they
    would be cut to 32 bits"""
    library = ctypes.windll.user32
    handle = ctypes.c_void_p
    text = ctypes.c_wchar_p
    library.FindWindowW.restype = handle
    library.FindWindowExW.restype = handle
    library.FindWindowExW.argtypes = [handle, handle, text, text]
    library.GetDlgItem.restype = handle
    library.GetDlgItem.argtypes = [handle, ctypes.c_int]
    library.PostMessageW.argtypes = [handle, ctypes.c_uint, ctypes.c_size_t, ctypes.c_ssize_t]
    library.GetWindowTextW.argtypes = [handle, text, ctypes.c_int]
    library.SetForegroundWindow.argtypes = [handle]
    library.GetDesktopWindow.restype = handle
    library.WindowFromPoint.restype = handle
    library.WindowFromPoint.argtypes = [WindowsPoint]
    library.GetWindowThreadProcessId.argtypes = [handle, ctypes.POINTER(ctypes.c_ulong)]
    library.GetWindowRect.argtypes = [handle, ctypes.POINTER(WindowsBox)]
    return library


class WindowsPoint(ctypes.Structure):
    _fields_ = [("x", ctypes.c_long), ("y", ctypes.c_long)]


class WindowsBox(ctypes.Structure):
    _fields_ = [(side, ctypes.c_long) for side in ("left", "top", "right", "bottom")]


def program_of(window):
    number = ctypes.c_ulong()
    user32().GetWindowThreadProcessId(window, ctypes.byref(number))
    return number.value


def foreign_window_at(places):
    """the first window of another program on one of these places, None when there is none. The
    empty desktop hides nothing"""
    library = user32()
    reaper = program_of(library.FindWindowW("REAPERwnd", None))
    desktop = library.GetDesktopWindow()
    for x, y in places:
        window = library.WindowFromPoint(WindowsPoint(x, y))
        if window and window != desktop and program_of(window) != reaper:
            return window
    return None


def places_of_reaper():
    """a net of places all over the main window of REAPER, as far as the taskbar leaves it free"""
    library = user32()
    box, free = WindowsBox(), WindowsBox()
    library.GetWindowRect(library.FindWindowW("REAPERwnd", None), ctypes.byref(box))
    library.SystemParametersInfoW(FREE_SCREEN, 0, ctypes.byref(free), 0)
    # not at the edge: the frame of a window is wider than what is seen of it
    rows = range(max(box.top, free.top) + 20, min(box.bottom, free.bottom) - 20, 60)
    columns = range(max(box.left, free.left) + 20, min(box.right, free.right) - 20, 60)
    return [(x, y) for y in rows for x in columns]


def make_way(places):
    """A new Windows opens windows by itself, and one over REAPER takes the click and hides what is
    behind it. Names it, closes it or waits until it is gone. Then REAPER comes to the front: else the
    first click would only do that. Returns whether REAPER is free"""
    library = user32()
    main = library.FindWindowW("REAPERwnd", None)
    named = set()
    begin = time.time()
    while time.time() < begin + LONGEST_WAIT:
        window = foreign_window_at(places)
        if window is None:
            if named:
                library.SetForegroundWindow(main)
                time.sleep(0.4)
            return True
        title = ctypes.create_unicode_buffer(99)
        library.GetWindowTextW(window, title, 99)
        if title.value not in named:
            named.add(title.value)
            print(f"  in the way: a window named '{title.value}'", flush=True)
        close_notices_on_windows()
        if time.time() > begin + 15:
            library.SetForegroundWindow(main)
        time.sleep(0.5)
    return False


def reaper_is_covered():
    """whether a window of another program hides a part of REAPER. Only Windows can tell, and only
    there it happens"""
    return WINDOWS and foreign_window_at(places_of_reaper()) is not None


def uncover_reaper():
    """returns whether all of REAPER can be seen now"""
    return not WINDOWS or make_way(places_of_reaper())


# ---------------- The screen ----------------


def take_picture(path):
    if MAC:
        subprocess.run(["screencapture", "-x", path], timeout=30, check=True)
    elif WINDOWS:
        from PIL import ImageGrab

        ImageGrab.grab().save(path)
    else:
        subprocess.run(["import", "-window", "root", path], timeout=30, check=True)


def enlarge_screen(width=1920, height=1080):
    """the machines at GitHub start with a very small screen"""
    try:
        if WINDOWS:
            enlarge_on_windows(width, height)
        elif MAC:
            enlarge_on_mac(width, height)
    except Exception as e:
        print("  screen stays as it is:", repr(e))


def enlarge_on_windows(width, height):
    class ScreenMode(ctypes.Structure):
        """DEVMODEW, only the fields that we need have a real name"""

        _fields_ = [
            ("unused1", ctypes.c_ubyte * 68),
            ("size", ctypes.c_ushort),
            ("unused2", ctypes.c_ubyte * 2),
            ("fields", ctypes.c_ulong),
            ("unused3", ctypes.c_ubyte * 92),
            ("bits", ctypes.c_ulong),
            ("width", ctypes.c_ulong),
            ("height", ctypes.c_ulong),
            ("unused4", ctypes.c_ulong * 10),
        ]

    mode = ScreenMode()
    mode.size = ctypes.sizeof(ScreenMode)
    library = ctypes.windll.user32
    library.EnumDisplaySettingsW(None, CURRENT_SETTINGS, ctypes.byref(mode))
    mode.width, mode.height, mode.fields = width, height, WIDTH_AND_HEIGHT
    print(
        "  screen:",
        ctypes.sizeof(ScreenMode),
        library.ChangeDisplaySettingsW(ctypes.byref(mode), 0),
        library.GetSystemMetrics(SCREEN_WIDTH),
        library.GetSystemMetrics(SCREEN_HEIGHT),
    )


def enlarge_on_mac(width, height):
    """takes the mode of the screen that comes closest"""
    pointer = ctypes.c_void_p
    frameworks = "/System/Library/Frameworks"
    graphics = ctypes.CDLL(f"{frameworks}/CoreGraphics.framework/CoreGraphics")
    foundation = ctypes.CDLL(f"{frameworks}/CoreFoundation.framework/CoreFoundation")
    graphics.CGDisplayCopyAllDisplayModes.restype = pointer
    graphics.CGDisplayCopyAllDisplayModes.argtypes = [ctypes.c_uint32, pointer]
    foundation.CFArrayGetCount.argtypes = [pointer]
    foundation.CFArrayGetValueAtIndex.restype = pointer
    foundation.CFArrayGetValueAtIndex.argtypes = [pointer, ctypes.c_long]
    for function in (graphics.CGDisplayModeGetWidth, graphics.CGDisplayModeGetHeight):
        function.restype = ctypes.c_size_t
        function.argtypes = [pointer]
    graphics.CGDisplaySetDisplayMode.argtypes = [ctypes.c_uint32, pointer, pointer]

    display = graphics.CGMainDisplayID()
    array = graphics.CGDisplayCopyAllDisplayModes(display, None)
    modes = []
    for number in range(foundation.CFArrayGetCount(array)):
        mode = foundation.CFArrayGetValueAtIndex(array, number)
        mode_width = graphics.CGDisplayModeGetWidth(mode)
        mode_height = graphics.CGDisplayModeGetHeight(mode)
        distance = abs(mode_width - width) + abs(mode_height - height)
        modes.append((distance, mode_width, mode_height, mode))
    modes.sort()
    _, best_width, best_height, best = modes[0]
    print(
        "  screen:",
        (best_width, best_height),
        graphics.CGDisplaySetDisplayMode(display, best, None),
        [mode[1:3] for mode in modes[:12]],
    )


# ---------------- Windows ----------------


def open_windows():
    """the titles and texts of what is open, to see which question REAPER is waiting with"""
    if MAC:
        command = ["osascript", "-e", LIST_WINDOWS_ON_MAC]
    elif WINDOWS:
        command = ["powershell", "-NoProfile", "-Command", LIST_WINDOWS_ON_WINDOWS]
    else:
        command = ["xwininfo", "-root", "-tree"]
    try:
        result = subprocess.run(
            command, capture_output=True, text=True, errors="replace", timeout=30
        )
        return (result.stdout + result.stderr)[:1500]
    except Exception as e:
        return repr(e)


def answer_no():
    """REAPER asks for an audio device at its first start, and nothing goes on before the answer.
    Returns whether there was a question"""
    if MAC:
        return "answered" in apple_script(ANSWER_NO_ON_MAC).stdout
    if not WINDOWS:
        return False
    library = user32()
    window = None
    while True:
        window = library.FindWindowExW(None, window, CLASS_OF_DIALOGS, "REAPER")
        if not window:
            return False
        if library.GetDlgItem(window, ID_NO):
            library.PostMessageW(window, WM_COMMAND, ID_NO, 0)
            return True


def close_notices():
    """closes REAPER's own notices (unregistered copy, no sound card), they would cover the
    pictures"""
    if MAC:
        apple_script(CLOSE_NOTICES_ON_MAC)
    elif WINDOWS:
        close_notices_on_windows()
    else:
        close_notice_on_linux()


def close_notice_on_linux():
    """presses the button of the notice about the unregistered copy, which takes no click in the first
    seconds"""
    if not shutil.which("xdotool"):
        return
    for _ in range(20):
        find = ["xdotool", "search", "--name", "^About REAPER"]
        windows = subprocess.run(find, capture_output=True, text=True, timeout=10).stdout.split()
        if not windows:
            return
        place = ["xdotool", "mousemove", "--window", windows[0], *NOTICE_BUTTON_ON_LINUX]
        subprocess.run([*place, "click", "1"], capture_output=True, timeout=10)
        time.sleep(0.5)


def close_notices_on_windows():
    library = user32()

    def look_at(window, _):
        title = ctypes.create_unicode_buffer(99)
        library.GetWindowTextW(window, title, 99)
        ours = title.value.startswith("About REAPER") or title.value == "Error opening devices"
        # the machines at GitHub ask in a terminal whether they may update WSL, for 60 seconds
        if ours or title.value.lower().endswith("wsl.exe"):
            library.PostMessageW(window, WM_CLOSE, 0, 0)
        return True

    callback = ctypes.WINFUNCTYPE(ctypes.c_bool, ctypes.c_void_p, ctypes.c_void_p)(look_at)
    # closing one can bring the next
    for _ in range(2):
        library.EnumWindows(callback, None)
        time.sleep(1)
    close_start_menu()


def close_start_menu():
    """Windows 11 opens it by itself on a new machine, and it covers half of REAPER"""
    library = user32()
    library.GetForegroundWindow.restype = ctypes.c_void_p
    library.GetClassNameW.argtypes = [ctypes.c_void_p, ctypes.c_wchar_p, ctypes.c_int]
    kind = ctypes.create_unicode_buffer(99)
    for _ in range(3):
        library.GetClassNameW(library.GetForegroundWindow(), kind, 99)
        if kind.value != "Windows.UI.Core.CoreWindow":
            return
        print("  closed the start menu of Windows", flush=True)
        press("escape", to_main=False)
        time.sleep(1)


def menu_is_open():
    """whether a context menu is on the screen. None: this system cannot tell"""
    if MAC:
        return MAC_MENU_LAYER in mac_window_layers()
    if WINDOWS:
        library = user32()
        menu = library.FindWindowW("#32768", None)
        return bool(menu and library.IsWindowVisible(ctypes.c_void_p(menu)))
    return None


def mac_window_layers():
    """the layers of all windows on the screen: 0 are usual windows, 101 are open menus"""
    graphics = mac_graphics()
    foundation = ctypes.CDLL("/System/Library/Frameworks/CoreFoundation.framework/CoreFoundation")
    pointer, number = ctypes.c_void_p, ctypes.c_long
    graphics.CGWindowListCopyWindowInfo.restype = pointer
    graphics.CGWindowListCopyWindowInfo.argtypes = [ctypes.c_uint32, ctypes.c_uint32]
    foundation.CFArrayGetCount.restype = number
    foundation.CFArrayGetCount.argtypes = [pointer]
    foundation.CFArrayGetValueAtIndex.restype = pointer
    foundation.CFArrayGetValueAtIndex.argtypes = [pointer, number]
    foundation.CFDictionaryGetValue.restype = pointer
    foundation.CFDictionaryGetValue.argtypes = [pointer, pointer]
    foundation.CFNumberGetValue.argtypes = [pointer, number, pointer]
    foundation.CFRelease.argtypes = [pointer]
    key = pointer.in_dll(graphics, "kCGWindowLayer")
    windows = graphics.CGWindowListCopyWindowInfo(1, 0)  # 1: only what is on the screen
    layers = []
    for i in range(foundation.CFArrayGetCount(windows)):
        value = foundation.CFDictionaryGetValue(foundation.CFArrayGetValueAtIndex(windows, i), key)
        layer = ctypes.c_int32()
        foundation.CFNumberGetValue(value, 3, ctypes.byref(layer))  # 3: a number of 32 bits
        layers.append(layer.value)
    foundation.CFRelease(windows)
    return layers


# ---------------- Keys ----------------

# Keys that are no letter or digit: (macOS: key code, Windows: virtual key, Linux: name)
NAMED_KEYS = {
    "space": (49, 0x20, "space"),
    "backspace": (51, 0x08, "BackSpace"),
    "escape": (53, 0x1B, "Escape"),
    "return": (36, 0x0D, "Return"),
}


HOLD_SECONDS = 0.12


def press(key, cmd=False, ctrl=False, shift=False, alt=False, to_main=True):
    """a real key press. cmd: Command on a Mac, Ctrl elsewhere; ctrl: Control on a Mac, Super on
    Linux. to_main: bring REAPER's main window to the front first; a panel that is being typed into
    would lose the keyboard"""
    if MAC:
        press_on_mac(key, cmd, ctrl, shift, alt, to_main)
    elif WINDOWS:
        press_on_windows(key, cmd, shift, alt, to_main)
    else:
        press_on_linux(key, cmd, ctrl, shift, alt)
    time.sleep(1.2)


def type_text(text):
    """small letters and digits, to whatever has the keyboard"""
    for letter in text:
        press(letter, to_main=False)


def press_on_linux(key, cmd, ctrl, shift, alt):
    """as long as a person does: a panel with the keyboard sees Ctrl a moment after the key, and
    "xdotool key" is over by then"""
    held = (("ctrl", cmd), ("super", ctrl), ("shift", shift), ("alt", alt))
    names = [name for name, wanted in held if wanted]
    names.append(NAMED_KEYS[key][2] if key in NAMED_KEYS else key)
    subprocess.run(["xdotool", "keydown", *names], timeout=10)
    time.sleep(HOLD_SECONDS)
    subprocess.run(["xdotool", "keyup", *reversed(names)], timeout=10)


# the number of each key on the American keyboard, which the Macs at GitHub have
MAC_KEYS = {
    **dict(zip("asdfhgzxcv", range(10), strict=True)),
    **dict(zip("bqweryt123465=97-80]ou[ip", range(11, 36), strict=True)),
    **dict(zip("lj'k;\\,/nm.", range(37, 48), strict=True)),
}
# modifier: (number of its key, its flag in an event)
MAC_MODIFIERS = {
    "command": (55, 0x100000),
    "shift": (56, 0x20000),
    "option": (58, 0x80000),
    "control": (59, 0x40000),
}
MAC_KEYBOARD = 1  # kCGEventSourceStateHIDSystemState
MAC_SESSION = 0  # kCGEventSourceStateCombinedSessionState


def press_on_mac(key, cmd, ctrl, shift, alt, to_main):
    """like a keyboard, and as long as a person does, see press_on_linux. A panel with the keyboard
    asks macOS whether Command is down. With "keystroke" of AppleScript, also with "key down" before
    it, Command+F was F there"""
    if to_main:
        front = 'tell application "System Events" to set frontmost of process "REAPER" to true'
        result = apple_script(front)
        if result.returncode:
            print("  key", key, result.stderr)
        time.sleep(0.3)
    wanted = (("command", cmd), ("control", ctrl), ("shift", shift), ("option", alt))
    held = [MAC_MODIFIERS[name] for name, is_wanted in wanted if is_wanted]
    number = NAMED_KEYS[key][0] if key in NAMED_KEYS else MAC_KEYS[key]
    graphics = mac_graphics()
    source = graphics.CGEventSourceCreate(MAC_KEYBOARD)

    def send(number, down, flags):
        event = graphics.CGEventCreateKeyboardEvent(source, number, down)
        graphics.CGEventSetFlags(event, flags)
        graphics.CGEventPost(MAC_TO_ALL, event)
        graphics.CFRelease(event)
        time.sleep(0.02)

    flags = 0
    for modifier, flag in held:
        flags |= flag
        send(modifier, True, flags)
    send(number, True, flags)
    time.sleep(HOLD_SECONDS)
    if graphics.CGEventSourceFlagsState(MAC_SESSION) & flags != flags:
        print("  key", key, "- macOS does not know that Command, Option, Control or Shift is down")
    send(number, False, flags)
    for modifier, flag in reversed(held):
        flags &= ~flag
        send(modifier, False, flags)
    graphics.CFRelease(source)


def press_on_windows(key, cmd, shift, alt, to_main):
    library = user32()
    if to_main:
        uncover_reaper()
        in_front = library.SetForegroundWindow(library.FindWindowW("REAPERwnd", None))
        time.sleep(0.4)
        if not in_front:
            print("  the window does not come to the front")
    held = ((VK_CONTROL, cmd), (VK_SHIFT, shift), (VK_ALT, alt))
    codes = [code for code, wanted in held if wanted]
    codes.append(NAMED_KEYS[key][1] if key in NAMED_KEYS else ord(key.upper()))
    for code in codes:
        library.keybd_event(code, 0, 0, 0)
    time.sleep(0.05)
    for code in reversed(codes):
        library.keybd_event(code, 0, KEY_UP, 0)


# ---------------- The mouse ----------------

# Events of macOS: (left, right)
MAC_DOWN, MAC_UP, MAC_DRAGGED = (1, 3), (2, 4), (6, 7)
MAC_MOVED = 5
MAC_CLICK_COUNT = 1  # the field of an event that says "this is the second click"
MAC_TO_ALL = 0  # kCGHIDEventTap
MAC_MENU_LAYER = 101  # kCGPopUpMenuWindowLevel
# Flags of Windows: (left, right)
WINDOWS_DOWN, WINDOWS_UP = (0x02, 0x08), (0x04, 0x10)


class Mouse:
    """a real mouse. Positions are pixels from the top left corner of the screen"""

    def __init__(self):
        self.at = (0, 0)
        if MAC:
            self.graphics = mac_graphics()

    def move(self, x, y, button=None):
        """button: the one that is held, 0 left, 1 right"""
        self.at = (int(x), int(y))
        if MAC:
            kind = MAC_MOVED if button is None else MAC_DRAGGED[button]
            self._mac_event(kind, button or 0, 1)
        elif WINDOWS:
            user32().SetCursorPos(*self.at)
        else:
            subprocess.run(["xdotool", "mousemove", str(self.at[0]), str(self.at[1])], timeout=10)
        time.sleep(0.04)

    def button(self, button, down, count=1):
        if MAC:
            self._mac_event((MAC_DOWN if down else MAC_UP)[button], button, count)
        elif WINDOWS:
            user32().mouse_event((WINDOWS_DOWN if down else WINDOWS_UP)[button], 0, 0, 0, 0)
        else:
            number = "3" if button else "1"
            subprocess.run(["xdotool", "mousedown" if down else "mouseup", number], timeout=10)
        time.sleep(0.06)

    def _mac_event(self, kind, button, count):
        event = self.graphics.CGEventCreateMouseEvent(None, kind, MacPoint(*self.at), button)
        self.graphics.CGEventSetIntegerValueField(event, MAC_CLICK_COUNT, count)
        self.graphics.CGEventPost(MAC_TO_ALL, event)
        self.graphics.CFRelease(event)

    def _arrive(self, x, y):
        """rests on a place where nothing is in the way"""
        place = [(int(x), int(y))]
        # a window can open while the mouse is on its way
        for _ in range(3):
            if WINDOWS:
                make_way(place)
            self.move(x - 3, y)
            self.move(x, y)
            time.sleep(0.25)
            if not WINDOWS or foreign_window_at(place) is None:
                return

    def click(self, x, y, button=0, count=1, wait=0.8):
        self._arrive(x, y)
        for number in range(1, count + 1):
            self.button(button, True, number)
            self.button(button, False, number)
        time.sleep(wait)

    def drag(self, x, y, to_x, to_y, steps=12):
        self._arrive(x, y)
        self.button(0, True)
        for i in range(1, steps + 1):
            self.move(x + (to_x - x) * i / steps, y + (to_y - y) * i / steps, 0)
        time.sleep(0.2)
        self.button(0, False)
        time.sleep(0.8)


class MacPoint(ctypes.Structure):
    _fields_ = [("x", ctypes.c_double), ("y", ctypes.c_double)]


def mac_graphics():
    frameworks = "/System/Library/Frameworks/ApplicationServices.framework/ApplicationServices"
    library = ctypes.CDLL(frameworks)
    pointer = ctypes.c_void_p
    library.CGEventCreateMouseEvent.restype = pointer
    library.CGEventCreateMouseEvent.argtypes = [pointer, ctypes.c_uint32, MacPoint, ctypes.c_uint32]
    library.CGEventSetIntegerValueField.argtypes = [pointer, ctypes.c_uint32, ctypes.c_int64]
    library.CGEventSourceCreate.restype = pointer
    library.CGEventSourceCreate.argtypes = [ctypes.c_int32]
    library.CGEventSourceFlagsState.restype = ctypes.c_uint64
    library.CGEventSourceFlagsState.argtypes = [ctypes.c_int32]
    library.CGEventCreateKeyboardEvent.restype = pointer
    library.CGEventCreateKeyboardEvent.argtypes = [pointer, ctypes.c_uint16, ctypes.c_bool]
    library.CGEventSetFlags.argtypes = [pointer, ctypes.c_uint64]
    library.CGEventPost.argtypes = [ctypes.c_uint32, pointer]
    library.CFRelease.argtypes = [pointer]
    return library
