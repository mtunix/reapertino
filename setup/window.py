#!/usr/bin/env python3
"""The setup window of ReaPertino:  python3 setup/window.py      installs, changes and removes the theme without a terminal.
All the work is done by install.py. ci/setup_app.py makes a program out of this that needs no Python.

  --resource DIR   REAPER's resource folder        --reaper PATH    REAPER, or the folder it is in, for the button "Start REAPER"
  --ready FILE     is written as soon as the window can be seen: setup/reapertino_setup.lua waits for it before it closes REAPER
  --check FILE     for the tests: installs into an empty folder and out again, opens the window for a moment, writes the result to FILE
"""

import argparse, contextlib, glob, io, os, queue, re, subprocess, sys, tempfile, threading, time, traceback, webbrowser

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.dirname(HERE))
import install as I

PICTURES = os.path.join(I.HERE, "setup")
SITE = "https://github.com/mtunix/reapertino"
NAMES = {
    "dark13": ("Dark 13", "Colours and keys of Logic 13"),
    "classic": ("Classic", "After Logic 11 and 12"),
}
BG, CARD, LINE, TEXT, SOFT, BLUE, RED = (
    "#1b1b1e",
    "#26262a",
    "#3a3a40",
    "#f2f2f4",
    "#a0a0a8",
    "#3e7ce8",
    "#ff8a80",
)


def own_environment():
    """the packed program brings its own libraries, and REAPER or the browser must not get them"""
    if not getattr(sys, "frozen", False):
        return
    for k in ("LD_LIBRARY_PATH", "DYLD_LIBRARY_PATH"):
        old = os.environ.pop(k + "_ORIG", None)
        os.environ.pop(k, None)
        if old:
            os.environ[k] = old
    if sys.platform == "win32":
        import ctypes

        ctypes.windll.kernel32.SetDllDirectoryW(None)


def version():
    try:
        return open(os.path.join(PICTURES, "version.txt"), encoding="utf-8").read().strip()
    except OSError:
        return ""


def call(*a):
    """install.py with these words: (0 when all is well, what it said)"""
    o = io.StringIO()
    with contextlib.redirect_stdout(o), contextlib.redirect_stderr(o):
        c = I.main(list(a))
    return c, o.getvalue().strip()


def plain(t):
    """the messages of install.py speak of commands, here there are buttons"""
    for a, b in (
        (', or "install.py uninstall" to go back', ", or remove ReaPertino to go back"),
        ("run the same command again", "try again"),
        (", or name the folder with --resource", ', or choose the folder with "Change..."'),
        (
            ", or name the right folder with --resource",
            ', or choose the right folder with "Change..."',
        ),
        ('When REAPER is closed, look at "install.py status"', "Close REAPER"),
        (" and install again if it names changes.", " and install once more."),
        ('"install.py uninstall --without-backup"', '"Remove without the backup"'),
        ("run install or uninstall again", "install or remove it again"),
    ):
        t = t.replace(a, b)
    return t


def notes(t):
    """the lines under "Please note:" """
    return (
        re.findall(r"(?m)^  - (.+)$", t.split("Please note:\n", 1)[1].split("\nDone.")[0])
        if "Please note:\n" in t
        else []
    )


def state(root):
    """what is installed there: (manifest or None, its options, a problem or '')"""
    if not os.path.isfile(os.path.join(root, "reaper.ini")):
        return (
            None,
            I.options(None),
            "There are no REAPER settings in this folder. Start REAPER once, then open this window again. Or choose another folder.",
        )
    try:
        m = (I.installation(root)[0] or [None])[0]
    except I.Stop as e:
        return None, I.options(None), plain(str(e))
    return m, I.options(m), ""


def find_reaper(hint=""):
    """REAPER's program, or on a Mac the app"""
    if sys.platform == "darwin":
        inside, usual = "REAPER*.app", ["/Applications", "~/Applications"]
    elif sys.platform == "win32":
        inside, usual = (
            "reaper.exe",
            [
                os.path.join(os.environ.get(k) or "C:\\", n)
                for k in ("ProgramW6432", "ProgramFiles")
                for n in ("REAPER (x64)", "REAPER (arm64ec)", "REAPER")
            ],
        )
    else:
        inside, usual = (
            "reaper",
            [
                "/opt/REAPER",
                "~/opt/REAPER",
                "~/.local/opt/REAPER",
                "/usr/lib/REAPER",
                "/usr/local/bin",
                "~/.local/bin",
                "/usr/bin",
            ],
        )
    if ".app/" in hint + "/":
        return (hint + "/").split(".app/")[0] + ".app"
    if os.path.isfile(hint):
        return hint
    for d in [hint] * bool(hint) + usual:
        l = sorted(glob.glob(os.path.join(glob.escape(os.path.expanduser(d)), inside)))
        if l:
            return l[0]


def start_reaper(exe, root):
    a = []
    beside = os.path.dirname(exe)
    if os.path.realpath(root) not in map(os.path.realpath, (os.path.expanduser(I.usual()), beside)):
        a = ["-cfgfile", os.path.join(root, "reaper.ini")]
    if sys.platform == "darwin":
        c = ["open", "-a", exe] + (["--args", *a] if a else [])
    else:
        c = [exe, *a]
    # it must live on when this window closes
    k = {"creationflags": 0x208} if sys.platform == "win32" else {"start_new_session": True}
    subprocess.Popen(
        c,
        cwd=os.path.expanduser("~"),
        stdin=subprocess.DEVNULL,
        stdout=subprocess.DEVNULL,
        stderr=subprocess.DEVNULL,
        **k,
    )


class Window:
    def __init__(s, resource, reaper="", ready=""):
        import tkinter as tk
        from tkinter import ttk, font

        s.tk, s.ttk = tk, ttk
        if sys.platform == "win32":
            import ctypes

            try:
                ctypes.windll.shcore.SetProcessDpiAwareness(1)
            except (AttributeError, OSError):
                pass
        s.resource = resource
        s.reaper = reaper
        s.ready = ready
        s.events = queue.Queue()
        s.stop = threading.Event()
        s.busy = False
        s.page = None
        w = s.w = tk.Tk(className="ReaPertino Setup")
        w.withdraw()
        w.title("ReaPertino Setup")
        w.configure(bg=BG)
        w.resizable(False, False)
        s.zoom = 1 if sys.platform == "darwin" else min(3, max(1, w.winfo_fpixels("1i") / 96))
        s.images = {
            n: tk.PhotoImage(file=os.path.join(PICTURES, n + ".png"))
            for n in ("dark13", "classic", "icon")
        }
        w.iconphoto(True, s.images["icon"])
        half = 2 if s.zoom < 1.5 else 1
        for n in NAMES:
            s.images[n] = s.images[n].subsample(half)
        s.images["icon"] = s.images["icon"].subsample(max(1, round(512 / s.px(44))))
        f = s.font = font.nametofont("TkDefaultFont").actual()["family"]
        z = 13 if sys.platform == "darwin" else 10
        s.fonts = {
            "text": (f, z),
            "bold": (f, z, "bold"),
            "big": (f, z + 9, "bold"),
            "small": (f, z - 1),
        }
        s.style(ttk.Style(w))
        w.protocol("WM_DELETE_WINDOW", s.close)
        s.variant, s.keys, s.mouse = tk.StringVar(w), tk.BooleanVar(w), tk.BooleanVar(w)
        s.main()
        w.update_idletasks()
        x, y = (
            (w.winfo_screenwidth() - w.winfo_reqwidth()) // 2,
            (w.winfo_screenheight() - w.winfo_reqheight()) // 3,
        )
        w.geometry(f"+{max(0, x)}+{max(0, y)}")
        w.deiconify()
        w.lift()
        w.focus_force()
        # opened from REAPER it would stand behind it
        w.attributes("-topmost", True)
        w.after(1500, lambda: w.attributes("-topmost", False))
        if ready:
            w.after(200, s.tell)
        s.poll()

    def px(s, n):
        return round(n * s.zoom)

    def tell(s):
        with contextlib.suppress(OSError), open(s.ready, "w") as f:
            f.write("ready")

    def style(s, t):
        t.theme_use("clam")
        p = s.px
        t.configure(
            ".",
            background=BG,
            foreground=TEXT,
            font=s.fonts["text"],
            bordercolor=LINE,
            focuscolor=BLUE,
        )
        for n, o in {
            "TLabel": {},
            "Soft.TLabel": {"foreground": SOFT},
            "Red.TLabel": {"foreground": RED},
            "Small.TLabel": {"foreground": SOFT, "font": s.fonts["small"]},
            "Big.TLabel": {"font": s.fonts["big"]},
            "Bold.TLabel": {"font": s.fonts["bold"]},
        }.items():
            t.configure(n, **o)
        for n, b, h in (("TButton", LINE, "#4a4a52"), ("Go.TButton", BLUE, "#5b92f0")):
            t.configure(
                n,
                background=b,
                foreground="#ffffff",
                borderwidth=0,
                relief="flat",
                padding=(p(16), p(8)),
                lightcolor=b,
                darkcolor=b,
                bordercolor=b,
            )
            t.map(
                n,
                background=[("disabled", CARD), ("active", h)],
                foreground=[("disabled", "#6c6c74")],
                lightcolor=[("focus", "#ffffff")],
                darkcolor=[("focus", "#ffffff")],
                bordercolor=[("focus", "#ffffff")],
            )
        for n in ("TRadiobutton", "TCheckbutton"):
            t.configure(
                n,
                background=BG,
                foreground=TEXT,
                indicatorbackground=CARD,
                indicatorforeground="#ffffff",
                indicatorsize=p(14),
                padding=p(3),
            )
            t.map(
                n,
                background=[("active", BG)],
                foreground=[("disabled", "#6c6c74")],
                indicatorbackground=[("selected", BLUE)],
            )
        t.configure(
            "TScrollbar",
            background=LINE,
            troughcolor=CARD,
            bordercolor=CARD,
            arrowcolor=TEXT,
            lightcolor=LINE,
            darkcolor=LINE,
        )
        t.map("TScrollbar", background=[("active", "#4a4a52")])
        t.configure(
            "TProgressbar",
            background=BLUE,
            troughcolor=CARD,
            bordercolor=CARD,
            lightcolor=BLUE,
            darkcolor=BLUE,
        )

    def show(s):
        """an empty page"""
        if s.page:
            s.page.destroy()
        s.page = s.ttk.Frame(s.w, padding=s.px(24))
        s.page.pack(fill="both", expand=True)
        s.w.unbind("<Return>")
        return s.page

    def label(s, on, text, style="TLabel", width=700, **k):
        l = s.ttk.Label(on, text=text, style=style, wraplength=s.px(width), justify="left")
        l.pack(anchor="w", **k)
        return l

    def button(s, on, text, do, style="TButton", **k):
        b = s.ttk.Button(on, text=text, command=do, style=style, takefocus=True)
        b.pack(**{"side": "right", "padx": (s.px(10), 0), **k})
        b.bind("<Return>", lambda e: (b.invoke(), "break")[1])
        return b

    # ---- the first page
    def main(s):
        p, ttk, tk = s.show(), s.ttk, s.tk
        m, o, problem = state(s.resource)
        s.found = m
        s.variant.set(o["variant"] if m else "dark13")
        s.keys.set(o["keys"])
        s.mouse.set(o["mouse"])
        h = ttk.Frame(p)
        h.pack(fill="x")
        ttk.Label(h, image=s.images["icon"]).pack(side="left", padx=(0, s.px(14)))
        q = ttk.Frame(h)
        q.pack(side="left")
        s.label(q, "ReaPertino" + (" " + version() if version() else ""), "Big.TLabel")
        s.label(
            q,
            "Makes REAPER look and work in the style of Logic Pro. You can remove it again at any time.",
            "Soft.TLabel",
        )
        c = ttk.Frame(p)
        c.pack(fill="x", pady=(s.px(20), s.px(12)))
        s.cards = {}
        for i, (n, (name, what)) in enumerate(NAMES.items()):
            f = tk.Frame(c, bg=CARD, highlightthickness=s.px(2))
            f.grid(row=0, column=i, padx=(0, s.px(16)) if not i else 0)
            s.cards[n] = f
            l = tk.Label(f, image=s.images[n], bg=CARD, bd=0)
            l.pack()
            l.bind("<Button-1>", lambda e, n=n: s.variant.set(n))
            r = ttk.Radiobutton(
                f, text=f"{name}:  {what}", variable=s.variant, value=n, style="TRadiobutton"
            )
            r.pack(anchor="w", fill="x")
        for t in s.variant.trace_info():
            s.variant.trace_remove(*t)
        s.variant.trace_add("write", lambda *_: s.mark())
        s.mark()
        ttk.Checkbutton(
            p,
            text="Key commands of Logic. Your own keys come back when you remove ReaPertino",
            variable=s.keys,
        ).pack(anchor="w")
        ttk.Checkbutton(p, text="Mouse actions of Logic", variable=s.mouse).pack(anchor="w")
        r = ttk.Frame(p)
        r.pack(fill="x", pady=(s.px(12), 0))
        s.label(r, f"REAPER settings:  {s.short(s.resource)}", "Small.TLabel", 560, side="left")
        b = ttk.Button(r, text="Change...", command=s.folder, padding=(s.px(8), s.px(3)))
        b.pack(side="right")
        if problem:
            s.label(p, problem, "Red.TLabel", pady=(s.px(12), 0))
        elif m:
            s.label(
                p,
                f"{NAMES.get(m['variant'], (m['variant'],))[0]} is installed, since {m['time'][:16]}.",
                "Soft.TLabel",
                pady=(s.px(12), 0),
            )
        if not problem and (t := I.advice(s.resource)):
            s.label(p, t, "Soft.TLabel", pady=(s.px(12), 0))
        l = ttk.Frame(p)
        l.pack(fill="x", pady=(s.px(20), 0))
        lost = '"Remove without the backup"' in problem
        go = s.button(l, "Install again or change" if m else "Install", s.install, "Go.TButton")
        s.button(l, "Close", s.close)
        if m:
            s.button(l, "Remove ReaPertino", s.remove, side="left", padx=0)
        if lost:
            s.button(l, "Remove without the backup", lambda: s.remove(True), side="left", padx=0)
        if problem:
            go.state(["disabled"])
        else:
            go.focus_set()

    def short(s, d):
        h = os.path.expanduser("~")
        return "~" + d[len(h) :] if d.startswith(h + os.sep) else d

    def mark(s):
        for n, f in s.cards.items():
            if f.winfo_exists():
                c = BLUE if n == s.variant.get() else CARD
                f.configure(highlightbackground=c, highlightcolor=c)

    def folder(s):
        from tkinter import filedialog

        d = filedialog.askdirectory(
            parent=s.w,
            initialdir=s.resource if os.path.isdir(s.resource) else os.path.expanduser("~"),
            title="REAPER's settings folder (in REAPER: Options, Show REAPER resource path)",
            mustexist=True,
        )
        if d:
            s.resource = os.path.abspath(d)
            s.main()

    # ---- the work, in a thread of its own
    def install(s):
        a = ["install", "--variant", s.variant.get()]
        for n, v in (("keys", s.keys), ("mouse", s.mouse)):
            a.append(("--" if v.get() else "--no-") + n)
        s.work(a, "Installing ...")

    def remove(s, lost=False):
        from tkinter import messagebox

        if messagebox.askokcancel(
            "Remove ReaPertino",
            "Your keys, menus and settings from before ReaPertino can NOT come back, because their backup is missing or damaged. Remove it anyway?"
            if lost
            else "Remove ReaPertino and bring your old REAPER back?",
            parent=s.w,
            icon="warning" if lost else "question",
        ):
            s.work(["uninstall"] + ["--without-backup"] * lost, "Removing ...")

    def work(s, a, title):
        p = s.show()
        s.stop.clear()
        s.busy = True
        s.head = s.label(p, title, "Big.TLabel")
        s.text = s.label(p, "This takes a few seconds.", "Soft.TLabel", pady=(s.px(8), s.px(20)))
        b = s.ttk.Progressbar(p, mode="indeterminate", length=s.px(700))
        b.pack()
        b.start(15)
        l = s.ttk.Frame(p)
        l.pack(fill="x", pady=(s.px(24), 0))
        s.cancel = s.button(l, "Cancel", s.back)
        s.title = title
        a = [*a, "--resource", s.resource]
        threading.Thread(target=s.run, args=(a,), daemon=True).start()

    def run(s, a):
        """waits until REAPER is closed, then calls install.py. Between the two REAPER can be started again: then once more"""
        try:
            while True:
                told = False
                while I.users(a[-1]):
                    if not told:
                        s.events.put(("wait",))
                        told = True
                    if s.stop.wait(1):
                        s.events.put(("back",))
                        return
                if s.stop.is_set():
                    s.events.put(("back",))
                    return
                s.events.put(("go",))
                c, t = call(*a)
                if (
                    c == 2
                    and "REAPER is running with this folder" in t
                    and not "stopped in the middle" in t
                ):
                    continue
                s.events.put(("done", a, c, t))
                return
        except Exception:
            s.events.put(
                (
                    "done",
                    a,
                    2,
                    "A mistake in the setup window, please report it:\n" + traceback.format_exc(),
                )
            )

    def poll(s):
        with contextlib.suppress(queue.Empty):
            while True:
                e = s.events.get_nowait()
                if e[0] == "wait":
                    s.head.configure(text="Please close REAPER")
                    s.text.configure(
                        text="REAPER is still open, and it would overwrite the new settings. Save your project and close it. Then it goes on here by itself."
                    )
                elif e[0] == "go":
                    s.head.configure(text=s.title)
                    s.text.configure(text="This takes a few seconds.")
                    s.cancel.state(["disabled"])
                elif e[0] == "back":
                    s.busy = False
                    s.main()
                else:
                    s.busy = False
                    s.result(*e[1:])
        s.w.after(100, s.poll)

    def back(s):
        s.stop.set()
        s.cancel.state(["disabled"])

    def close(s):
        """not in the middle of the work"""
        if s.busy and s.cancel.instate(["disabled"]):
            return
        s.stop.set()
        s.w.destroy()

    # ---- the last page
    def result(s, a, code, said):
        p = s.show()
        inst = a[0] == "install"
        l = notes(said)
        good = code == 0
        s.label(
            p,
            ("ReaPertino is ready" if inst else "ReaPertino is removed")
            if good
            else "That did not work",
            "Big.TLabel",
        )
        if good:
            s.label(
                p,
                "Start REAPER and press Shift+/ for the list of all keys. To change or remove ReaPertino, open this window again."
                if inst and "--keys" in a
                else "Start REAPER. To change or remove ReaPertino, open this window again."
                if inst
                else "REAPER looks and works as before.",
                "Soft.TLabel",
                pady=(s.px(8), 0),
            )
        else:
            s.label(p, plain(said), "Red.TLabel", pady=(s.px(8), 0))
        if good and inst and "The SWS extension is missing" in said:
            r = s.ttk.Frame(p)
            r.pack(fill="x", pady=(s.px(16), 0))
            s.label(
                r,
                "One thing is missing: a few keys need the free SWS extension for REAPER.",
                "TLabel",
                500,
                side="left",
            )
            s.button(r, "Get SWS", lambda: webbrowser.open("https://www.sws-extension.org"))
        if good and l:
            s.label(p, "Good to know", "Bold.TLabel", pady=(s.px(16), s.px(6)))
            f = s.ttk.Frame(p)
            f.pack(fill="both")
            t = s.tk.Text(
                f,
                height=min(9, 2 * len(l)),
                width=1,
                wrap="word",
                bg=CARD,
                fg=TEXT,
                font=s.fonts["small"],
                bd=0,
                highlightthickness=0,
                padx=s.px(12),
                pady=s.px(8),
                spacing3=s.px(4),
            )
            b = s.ttk.Scrollbar(f, command=t.yview)
            t.configure(yscrollcommand=b.set)
            t.pack(side="left", fill="both", expand=True)
            t.insert("1.0", "\n".join(plain(x) for x in l))
            t.configure(state="disabled")
        s.tk.Frame(p, bg=BG, width=s.px(700), height=1).pack()
        if good and l:
            s.w.update_idletasks()
            if t.yview() != (0.0, 1.0):
                b.pack(side="right", fill="y", before=t)
        r = s.ttk.Frame(p)
        r.pack(fill="x", pady=(s.px(24), 0))
        exe = find_reaper(s.reaper)
        if good and exe:
            b = s.button(r, "Start REAPER", lambda: s.launch(exe), "Go.TButton")
        elif not good:
            b = s.button(r, "Back", s.main, "Go.TButton")
            s.button(
                r,
                "Report a problem",
                lambda: webbrowser.open(SITE + "/issues"),
                side="left",
                padx=0,
            )
        else:
            b = None
        c = s.button(r, "Close", s.close)
        (b or c).focus_set()

    def launch(s, exe):
        try:
            start_reaper(exe, s.resource)
        except OSError as e:
            from tkinter import messagebox

            messagebox.showerror("REAPER", f"REAPER does not start: {e}", parent=s.w)
            return
        s.close()


def check(out):
    """does everything come along in the packed program?"""
    o = []
    try:
        with tempfile.TemporaryDirectory() as t:
            t = os.path.join(t, "REAPER ü")
            os.mkdir(t)
            b = b"[REAPER]\nundomaxmem=0\n"
            open(t + "/reaper.ini", "wb").write(b)
            for a in (
                ["install", "--variant", "dark13"],
                ["install", "--variant", "classic", "--no-keys"],
                ["uninstall"],
            ):
                c, x = call(*a, "--resource", t)
                if c or "skipped" in x:
                    raise RuntimeError(f"{a}: {x}")
                if a[0] == "install" and not os.listdir(t + "/ColorThemes"):
                    raise RuntimeError("no theme was installed")
                o.append(" ".join(a) + " ok")
            if open(t + "/reaper.ini", "rb").read() != b:
                raise RuntimeError("reaper.ini is not as before")
            I.users(t)
            w = Window(t)
            w.w.update()
            o.append(
                f"window {w.w.winfo_width()} x {w.w.winfo_height()}, version {version() or 'none'}"
            )
            if w.w.winfo_width() < 500:
                raise RuntimeError("the window is empty")
            w.w.destroy()
        o.append("OK")
    except Exception:
        o.append(traceback.format_exc())
    with open(out, "w", encoding="utf-8") as f:
        f.write("\n".join(o) + "\n")
    return o[-1] != "OK"


def main():
    p = argparse.ArgumentParser(
        description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter
    )
    for n, d in (("resource", I.usual()), ("reaper", ""), ("ready", ""), ("check", "")):
        p.add_argument("--" + n, default=d)
    a, _ = p.parse_known_args()
    own_environment()
    if a.check:
        return check(a.check)
    try:
        w = Window(os.path.abspath(os.path.expanduser(a.resource)), a.reaper, a.ready)
    except ImportError:
        sys.exit(
            "The window needs Tk (sudo apt install python3-tk). Without it: python3 install.py install --variant dark13"
        )
    w.w.mainloop()


if __name__ == "__main__":
    sys.exit(main())
