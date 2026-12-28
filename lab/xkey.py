"""Sends key presses and clicks to the display in $DISPLAY:  python3 xkey.py STEP [STEP ...]

ctrl+shift+m    a key with its modifiers (names of X11)
focus:TITLE     the window whose name contains TITLE gets the keys
click:x,y
sleep:0.5
list            prints the windows: [(number, name), ...]
"""

import ctypes
import sys
import time

MODIFIERS = {"ctrl": "Control_L", "alt": "Alt_L", "shift": "Shift_L", "super": "Super_L"}
LEFT_BUTTON = 1
REVERT_TO_PARENT = 2  # who gets the keys when the window is closed
CURRENT_SCREEN = -1

# ---------------- The libraries of X11 ----------------

number = ctypes.c_ulong
pointer = ctypes.POINTER
display_type = ctypes.c_void_p

x11 = ctypes.CDLL("libX11.so.6")
x11.XOpenDisplay.restype = display_type
x11.XOpenDisplay.argtypes = [ctypes.c_char_p]
x11.XStringToKeysym.restype = number
x11.XStringToKeysym.argtypes = [ctypes.c_char_p]
x11.XKeysymToKeycode.argtypes = [display_type, number]
x11.XKeysymToKeycode.restype = ctypes.c_ubyte
x11.XDefaultRootWindow.argtypes = [display_type]
x11.XDefaultRootWindow.restype = number
x11.XSync.argtypes = [display_type, ctypes.c_int]
x11.XRaiseWindow.argtypes = [display_type, number]
x11.XSetInputFocus.argtypes = [display_type, number, ctypes.c_int, number]
x11.XQueryTree.argtypes = [
    display_type,
    number,
    pointer(number),
    pointer(number),
    pointer(pointer(number)),
    pointer(ctypes.c_uint),
]
x11.XFetchName.argtypes = [display_type, number, pointer(ctypes.c_char_p)]

xtest = ctypes.CDLL("libXtst.so.6")
xtest.XTestFakeKeyEvent.argtypes = [display_type, ctypes.c_uint, ctypes.c_int, number]
xtest.XTestFakeMotionEvent.argtypes = [
    display_type,
    ctypes.c_int,
    ctypes.c_int,
    ctypes.c_int,
    number,
]
xtest.XTestFakeButtonEvent.argtypes = [display_type, ctypes.c_uint, ctypes.c_int, number]

display = x11.XOpenDisplay(None)

# ---------------- The steps ----------------


def send_key(name, down):
    code = x11.XKeysymToKeycode(display, x11.XStringToKeysym(name.encode()))
    xtest.XTestFakeKeyEvent(display, code, down, 0)
    x11.XSync(display, 0)
    time.sleep(0.03)


def windows():
    """(number, name) of each window"""
    root, parent = number(), number()
    children = pointer(number)()
    count = ctypes.c_uint()
    x11.XQueryTree(display, x11.XDefaultRootWindow(display), root, parent, children, count)
    for i in range(count.value):
        name = ctypes.c_char_p()
        x11.XFetchName(display, children[i], name)
        yield children[i], (name.value or b"").decode(errors="replace")


def focus(title):
    for window, name in windows():
        # the evaluation notice is called 'About REAPER v7...': only take it when asked for by name
        is_notice = name.startswith("About ") and not title.startswith("About")
        if title in name and not is_notice:
            x11.XRaiseWindow(display, window)
            x11.XSetInputFocus(display, window, REVERT_TO_PARENT, 0)
            x11.XSync(display, 0)
            time.sleep(0.2)
            return
    print("no window", "focus:" + title)


def click(x, y):
    xtest.XTestFakeMotionEvent(display, CURRENT_SCREEN, x, y, 0)
    xtest.XTestFakeButtonEvent(display, LEFT_BUTTON, 1, 0)
    xtest.XTestFakeButtonEvent(display, LEFT_BUTTON, 0, 0)
    x11.XSync(display, 0)
    time.sleep(0.2)


def press(chord):
    *modifiers, key = chord.split("+")
    for modifier in modifiers:
        send_key(MODIFIERS[modifier], 1)
    send_key(key, 1)
    send_key(key, 0)
    for modifier in reversed(modifiers):
        send_key(MODIFIERS[modifier], 0)
    time.sleep(0.25)


def main(steps):
    for step in steps:
        kind, _, value = step.partition(":")
        if step == "list":
            print(list(windows()))
        elif kind == "sleep" and value:
            time.sleep(float(value))
        elif kind == "focus" and value:
            focus(value)
        elif kind == "click" and value:
            click(*map(int, value.split(",")))
        else:
            press(step)


if __name__ == "__main__":
    main(sys.argv[1:])
