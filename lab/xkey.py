"""xkey.py combo [combo...] : send key chords with XTEST to $DISPLAY. 'focus:TITLE' focuses the window whose name contains TITLE. 'click:x,y'"""

import ctypes as C, sys, time

X = C.CDLL("libX11.so.6")
T = C.CDLL("libXtst.so.6")
X.XOpenDisplay.restype = C.c_void_p
X.XOpenDisplay.argtypes = [C.c_char_p]
X.XStringToKeysym.restype = C.c_ulong
X.XStringToKeysym.argtypes = [C.c_char_p]
X.XKeysymToKeycode.argtypes = [C.c_void_p, C.c_ulong]
X.XKeysymToKeycode.restype = C.c_ubyte
X.XDefaultRootWindow.argtypes = [C.c_void_p]
X.XDefaultRootWindow.restype = C.c_ulong
X.XSync.argtypes = [C.c_void_p, C.c_int]
X.XRaiseWindow.argtypes = [C.c_void_p, C.c_ulong]
X.XSetInputFocus.argtypes = [C.c_void_p, C.c_ulong, C.c_int, C.c_ulong]
X.XQueryTree.argtypes = [
    C.c_void_p,
    C.c_ulong,
    C.POINTER(C.c_ulong),
    C.POINTER(C.c_ulong),
    C.POINTER(C.POINTER(C.c_ulong)),
    C.POINTER(C.c_uint),
]
X.XFetchName.argtypes = [C.c_void_p, C.c_ulong, C.POINTER(C.c_char_p)]
T.XTestFakeKeyEvent.argtypes = [C.c_void_p, C.c_uint, C.c_int, C.c_ulong]
T.XTestFakeMotionEvent.argtypes = [C.c_void_p, C.c_int, C.c_int, C.c_int, C.c_ulong]
T.XTestFakeButtonEvent.argtypes = [C.c_void_p, C.c_uint, C.c_int, C.c_ulong]
d = X.XOpenDisplay(None)
M = {"ctrl": "Control_L", "alt": "Alt_L", "shift": "Shift_L", "super": "Super_L"}


def key(n, down):
    T.XTestFakeKeyEvent(d, X.XKeysymToKeycode(d, X.XStringToKeysym(n.encode())), down, 0)
    X.XSync(d, 0)
    time.sleep(0.03)


def wins():
    r = C.c_ulong()
    p = C.c_ulong()
    ch = C.POINTER(C.c_ulong)()
    n = C.c_uint()
    X.XQueryTree(d, X.XDefaultRootWindow(d), r, p, ch, n)
    for i in range(n.value):
        s = C.c_char_p()
        X.XFetchName(d, ch[i], s)
        yield ch[i], (s.value or b"").decode(errors="replace")


for a in sys.argv[1:]:
    if a == "list":
        print(list(wins()))
        continue
    if a.startswith("sleep:"):
        time.sleep(float(a[6:]))
        continue
    if a.startswith("focus:"):
        for w, t in wins():
            # the evaluation notice is called 'About REAPER v7...': only take it when asked for by name
            if a[6:] in t and (not t.startswith("About ") or a[6:].startswith("About")):
                X.XRaiseWindow(d, w)
                X.XSetInputFocus(d, w, 2, 0)
                X.XSync(d, 0)
                time.sleep(0.2)
                break
        else:
            print("no window", a)
        continue
    if a.startswith("click:"):
        x, y = map(int, a[6:].split(","))
        T.XTestFakeMotionEvent(d, -1, x, y, 0)
        T.XTestFakeButtonEvent(d, 1, 1, 0)
        T.XTestFakeButtonEvent(d, 1, 0, 0)
        X.XSync(d, 0)
        time.sleep(0.2)
        continue
    *m, k = a.split("+")
    for x in m:
        key(M[x], 1)
    key(k, 1)
    key(k, 0)
    for x in reversed(m):
        key(M[x], 0)
    time.sleep(0.25)
