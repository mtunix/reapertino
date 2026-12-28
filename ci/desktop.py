"""What ci/smoke.py does with the screen, the windows and the keys, on macOS, Windows and Linux."""

import ctypes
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
KEY_UP = 2
CURRENT_SETTINGS = -1
WIDTH_AND_HEIGHT = 0x180000
SCREEN_WIDTH, SCREEN_HEIGHT = 0, 1
CLASS_OF_DIALOGS = "#32770"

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
    return library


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


def close_notices_on_windows():
    library = user32()

    def look_at(window, _):
        title = ctypes.create_unicode_buffer(99)
        library.GetWindowTextW(window, title, 99)
        if title.value.startswith("About REAPER") or title.value == "Error opening devices":
            library.PostMessageW(window, WM_CLOSE, 0, 0)
        return True

    callback = ctypes.WINFUNCTYPE(ctypes.c_bool, ctypes.c_void_p, ctypes.c_void_p)(look_at)
    # closing one can bring the next
    for _ in range(2):
        library.EnumWindows(callback, None)
        time.sleep(1)


# ---------------- Keys ----------------


def press(key, cmd=False, ctrl=False):
    """a real key press. cmd: Command on a Mac, Ctrl elsewhere; ctrl: Control on a Mac, Super on
    Linux"""
    if MAC:
        press_on_mac(key, cmd, ctrl)
    elif WINDOWS:
        press_on_windows(key, cmd)
    else:
        chord = ("ctrl+" if cmd else "") + ("super+" if ctrl else "") + key
        subprocess.run(["xdotool", "key", chord], timeout=10)
    time.sleep(1.2)


def press_on_mac(key, cmd, ctrl):
    held = []
    if cmd:
        held.append("command down")
    if ctrl:
        held.append("control down")
    using = f" using {{{', '.join(held)}}}" if held else ""
    result = apple_script(
        f"""
tell application "System Events"
set frontmost of process "REAPER" to true
delay 0.3
keystroke "{key}"{using}
end tell
"""
    )
    if result.returncode:
        print("  key", key, result.stderr)


def press_on_windows(key, cmd):
    library = user32()
    in_front = library.SetForegroundWindow(library.FindWindowW("REAPERwnd", None))
    time.sleep(0.4)
    if not in_front:
        print("  the window does not come to the front")
    codes = [ord(key.upper())]
    if cmd:
        codes.insert(0, VK_CONTROL)
    for code in codes:
        library.keybd_event(code, 0, 0, 0)
    time.sleep(0.05)
    for code in reversed(codes):
        library.keybd_event(code, 0, KEY_UP, 0)
