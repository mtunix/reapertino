#!/usr/bin/env python3
"""The setup window of ReaPertino: installs, changes and removes the theme without a terminal.

  python3 setup/window.py

All the work is done by install.py. ci/setup_app.py makes a program out of this that needs no
Python.

  --resource DIR   REAPER's resource folder
  --reaper PATH    REAPER, or the folder it is in, for the button "Start REAPER"
  --ready FILE     is written as soon as the window can be seen: setup/reapertino_setup.lua waits for
                   it before it closes REAPER
  --check FILE     for the tests: installs into an empty folder and out again, opens the window for a
                   moment, writes the result to FILE
"""

import argparse
import contextlib
import glob
import io
import os
import queue
import re
import subprocess
import sys
import tempfile
import threading
import traceback
import webbrowser

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
import install as I  # noqa: E402

PICTURES = os.path.join(I.HERE, "setup")
SITE = "https://github.com/mtunix/reapertino"
SWS_SITE = "https://www.sws-extension.org"

LOOKS = {
    "dark13": ("Dark 13", "Colours and keys of Logic 13"),
    "classic": ("Classic", "After Logic 11 and 12"),
}

# Colours
BACKGROUND = "#1b1b1e"
CARD = "#26262a"
LINE = "#3a3a40"
TEXT = "#f2f2f4"
SOFT_TEXT = "#a0a0a8"
DISABLED_TEXT = "#6c6c74"
WHITE = "#ffffff"
BLUE = "#3e7ce8"
RED = "#ff8a80"
BUTTON_UNDER_MOUSE = "#4a4a52"
BLUE_BUTTON_UNDER_MOUSE = "#5b92f0"

# Sizes in points. Window.px() makes pixels of them
PAGE_WIDTH = 700
ICON_SIZE = 44
ICON_FILE_SIZE = 512

# How long the window stands in front of all others after it opened, and how often it looks for news
# from the thread that installs; milliseconds
IN_FRONT_MS = 1500
POLL_MS = 100

# What install.py says for the terminal -> what it means in this window
IN_PLAIN_WORDS = (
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
)


# ---------------- install.py ----------------


def call(*arguments):
    """runs install.py with these words: (0 when all is well, what it said)"""
    output = io.StringIO()
    with contextlib.redirect_stdout(output), contextlib.redirect_stderr(output):
        code = I.main(list(arguments))
    return code, output.getvalue().strip()


def plain(message):
    """the messages of install.py speak of commands, here there are buttons"""
    for command, button in IN_PLAIN_WORDS:
        message = message.replace(command, button)
    return message


def notes(output):
    """the lines under "Please note:" """
    _, title, rest = output.partition("Please note:\n")
    if not title:
        return []
    return re.findall(r"(?m)^  - (.+)$", rest.split("\nDone.")[0])


def state(root):
    """what is installed there: (manifest or None, its options, a problem or '')"""
    if not os.path.isfile(os.path.join(root, "reaper.ini")):
        problem = (
            "There are no REAPER settings in this folder. Start REAPER once, then open this window "
            "again. Or choose another folder."
        )
        return None, I.options(None), problem
    try:
        manifests, _ = I.installation(root)
    except I.Stop as e:
        return None, I.options(None), plain(str(e))
    manifest = manifests[0] if manifests else None
    return manifest, I.options(manifest), ""


# ---------------- The system ----------------


def version():
    """the version of the packed program, '' when it runs from the source"""
    try:
        with open(os.path.join(PICTURES, "version.txt"), encoding="utf-8") as f:
            return f.read().strip()
    except OSError:
        return ""


def own_environment():
    """the packed program brings its own libraries, and REAPER or the browser must not get them"""
    if not getattr(sys, "frozen", False):
        return
    for name in ("LD_LIBRARY_PATH", "DYLD_LIBRARY_PATH"):
        original = os.environ.pop(name + "_ORIG", None)
        os.environ.pop(name, None)
        if original:
            os.environ[name] = original
    if sys.platform == "win32":
        import ctypes

        ctypes.windll.kernel32.SetDllDirectoryW(None)


def usual_programs():
    """(name of REAPER's program, the folders where it usually is)"""
    if sys.platform == "darwin":
        return "REAPER*.app", ["/Applications", "~/Applications"]
    if sys.platform == "win32":
        folders = []
        for variable in ("ProgramW6432", "ProgramFiles"):
            programs = os.environ.get(variable) or "C:\\"
            for name in ("REAPER (x64)", "REAPER (arm64ec)", "REAPER"):
                folders.append(os.path.join(programs, name))
        return "reaper.exe", folders
    return "reaper", [
        "/opt/REAPER",
        "~/opt/REAPER",
        "~/.local/opt/REAPER",
        "/usr/lib/REAPER",
        "/usr/local/bin",
        "~/.local/bin",
        "/usr/bin",
    ]


def find_reaper(hint=""):
    """REAPER's program, or on a Mac the app. None when it is not found.
    hint: the program or the folder it is in"""
    name, folders = usual_programs()
    if ".app/" in hint + "/":
        return (hint + "/").split(".app/")[0] + ".app"
    if os.path.isfile(hint):
        return hint
    if hint:
        folders = [hint, *folders]
    for folder in folders:
        found = glob.glob(os.path.join(glob.escape(os.path.expanduser(folder)), name))
        if found:
            return sorted(found)[0]
    return None


def start_reaper(program, root):
    """root: the resource folder that REAPER has to use"""
    own_folders = (os.path.expanduser(I.usual()), os.path.dirname(program))
    arguments = []
    if os.path.realpath(root) not in map(os.path.realpath, own_folders):
        arguments = ["-cfgfile", os.path.join(root, "reaper.ini")]
    if sys.platform == "darwin":
        command = ["open", "-a", program]
        if arguments:
            command += ["--args", *arguments]
    else:
        command = [program, *arguments]
    # it must live on when this window closes
    if sys.platform == "win32":
        # DETACHED_PROCESS and CREATE_NEW_PROCESS_GROUP
        detached = {"creationflags": 0x208}
    else:
        detached = {"start_new_session": True}
    subprocess.Popen(
        command,
        cwd=os.path.expanduser("~"),
        stdin=subprocess.DEVNULL,
        stdout=subprocess.DEVNULL,
        stderr=subprocess.DEVNULL,
        **detached,
    )


# ---------------- The window ----------------


def set_style(style, fonts, px):
    """how the widgets look. style: a ttk.Style"""
    style.theme_use("clam")
    style.configure(
        ".",
        background=BACKGROUND,
        foreground=TEXT,
        font=fonts["text"],
        bordercolor=LINE,
        focuscolor=BLUE,
    )
    style.configure("Soft.TLabel", foreground=SOFT_TEXT)
    style.configure("Red.TLabel", foreground=RED)
    style.configure("Small.TLabel", foreground=SOFT_TEXT, font=fonts["small"])
    style.configure("Big.TLabel", font=fonts["big"])
    style.configure("Bold.TLabel", font=fonts["bold"])

    for name, colour, under_mouse in (
        ("TButton", LINE, BUTTON_UNDER_MOUSE),
        ("Go.TButton", BLUE, BLUE_BUTTON_UNDER_MOUSE),
    ):
        style.configure(
            name,
            background=colour,
            foreground=WHITE,
            borderwidth=0,
            relief="flat",
            padding=(px(16), px(8)),
            lightcolor=colour,
            darkcolor=colour,
            bordercolor=colour,
        )
        style.map(
            name,
            background=[("disabled", CARD), ("active", under_mouse)],
            foreground=[("disabled", DISABLED_TEXT)],
            lightcolor=[("focus", WHITE)],
            darkcolor=[("focus", WHITE)],
            bordercolor=[("focus", WHITE)],
        )
    for name in ("TRadiobutton", "TCheckbutton"):
        style.configure(
            name,
            background=BACKGROUND,
            foreground=TEXT,
            indicatorbackground=CARD,
            indicatorforeground=WHITE,
            indicatorsize=px(14),
            padding=px(3),
        )
        style.map(
            name,
            background=[("active", BACKGROUND)],
            foreground=[("disabled", DISABLED_TEXT)],
            indicatorbackground=[("selected", BLUE)],
        )
    style.configure(
        "TScrollbar",
        background=LINE,
        troughcolor=CARD,
        bordercolor=CARD,
        arrowcolor=TEXT,
        lightcolor=LINE,
        darkcolor=LINE,
    )
    style.map("TScrollbar", background=[("active", BUTTON_UNDER_MOUSE)])
    style.configure(
        "TProgressbar",
        background=BLUE,
        troughcolor=CARD,
        bordercolor=CARD,
        lightcolor=BLUE,
        darkcolor=BLUE,
    )


class Window:
    """Three pages: main() with the choices, work() while install.py works, result() at the end"""

    def __init__(self, resource, reaper="", ready=""):
        # only here: without Tk the rest of this file should still work, see main()
        import tkinter
        from tkinter import ttk

        self.tk, self.ttk = tkinter, ttk
        self.resource = resource
        self.reaper = reaper
        self.ready = ready
        self.page = None
        self.found = None  # the manifest of what is installed
        self.busy = False  # install.py works, or waits for REAPER to close
        self.news = queue.Queue()  # from the thread that installs, see poll()
        self.stop = threading.Event()  # tells that thread not to begin

        self.sharp_on_windows()
        self.w = tkinter.Tk(className="ReaPertino Setup")
        self.w.withdraw()
        self.w.title("ReaPertino Setup")
        self.w.configure(bg=BACKGROUND)
        self.w.resizable(False, False)
        self.zoom = 1  # macOS scales windows itself
        if sys.platform != "darwin":
            self.zoom = min(3, max(1, self.w.winfo_fpixels("1i") / 96))
        self.load_images()
        self.choose_fonts()
        set_style(ttk.Style(self.w), self.fonts, self.px)
        self.w.protocol("WM_DELETE_WINDOW", self.close)
        self.variant = tkinter.StringVar(self.w)
        self.keys = tkinter.BooleanVar(self.w)
        self.mouse = tkinter.BooleanVar(self.w)
        self.main()
        self.open_in_front()
        self.poll()

    @staticmethod
    def sharp_on_windows():
        """without this Windows draws the window small and enlarges the picture of it"""
        if sys.platform != "win32":
            return
        import ctypes

        try:
            ctypes.windll.shcore.SetProcessDpiAwareness(1)
        except (AttributeError, OSError):
            pass

    def px(self, points):
        return round(points * self.zoom)

    def load_images(self):
        self.images = {
            name: self.tk.PhotoImage(file=os.path.join(PICTURES, name + ".png"))
            for name in ("dark13", "classic", "icon")
        }
        self.w.iconphoto(True, self.images["icon"])
        # the pictures are made for a zoom of 2
        smaller = 2 if self.zoom < 1.5 else 1
        for name in LOOKS:
            self.images[name] = self.images[name].subsample(smaller)
        smaller = max(1, round(ICON_FILE_SIZE / self.px(ICON_SIZE)))
        self.images["icon"] = self.images["icon"].subsample(smaller)

    def choose_fonts(self):
        from tkinter import font

        family = font.nametofont("TkDefaultFont").actual()["family"]
        size = 13 if sys.platform == "darwin" else 10
        self.fonts = {
            "text": (family, size),
            "bold": (family, size, "bold"),
            "big": (family, size + 9, "bold"),
            "small": (family, size - 1),
        }

    def open_in_front(self):
        w = self.w
        w.update_idletasks()
        x = (w.winfo_screenwidth() - w.winfo_reqwidth()) // 2
        y = (w.winfo_screenheight() - w.winfo_reqheight()) // 3
        w.geometry(f"+{max(0, x)}+{max(0, y)}")
        w.deiconify()
        w.lift()
        w.focus_force()
        # opened from REAPER it would stand behind it
        w.attributes("-topmost", True)
        w.after(IN_FRONT_MS, lambda: w.attributes("-topmost", False))
        if self.ready:
            w.after(200, self.tell_ready)

    def tell_ready(self):
        with contextlib.suppress(OSError), open(self.ready, "w") as f:
            f.write("ready")

    # ---------------- Pieces of a page ----------------

    def new_page(self):
        if self.page:
            self.page.destroy()
        self.page = self.ttk.Frame(self.w, padding=self.px(24))
        self.page.pack(fill="both", expand=True)
        self.w.unbind("<Return>")
        return self.page

    def row(self, on, **pack):
        frame = self.ttk.Frame(on)
        frame.pack(fill="x", **pack)
        return frame

    def label(self, on, text, style="TLabel", width=PAGE_WIDTH, **pack):
        label = self.ttk.Label(
            on, text=text, style=style, wraplength=self.px(width), justify="left"
        )
        label.pack(anchor="w", **pack)
        return label

    def button(self, on, text, action, style="TButton", **pack):
        """at the right end, more buttons follow to the left"""
        button = self.ttk.Button(on, text=text, command=action, style=style, takefocus=True)
        button.pack(**{"side": "right", "padx": (self.px(10), 0), **pack})

        def press(event):
            button.invoke()
            return "break"

        button.bind("<Return>", press)
        return button

    def left_button(self, on, text, action):
        return self.button(on, text, action, side="left", padx=0)

    # ---------------- The first page ----------------

    def main(self):
        page = self.new_page()
        self.found, options, problem = state(self.resource)
        self.variant.set(options["variant"] if self.found else "dark13")
        self.keys.set(options["keys"])
        self.mouse.set(options["mouse"])
        self.add_title(page)
        self.add_looks(page)
        for text, choice in (
            (
                "Key commands of Logic. Your own keys come back when you remove ReaPertino",
                self.keys,
            ),
            ("Mouse actions of Logic", self.mouse),
        ):
            self.ttk.Checkbutton(page, text=text, variable=choice).pack(anchor="w")
        self.add_folder(page)
        if problem:
            self.label(page, problem, "Red.TLabel", pady=(self.px(12), 0))
        elif self.found:
            look = LOOKS.get(self.found["variant"], (self.found["variant"],))[0]
            text = f"{look} is installed, since {self.found['time'][:16]}."
            self.label(page, text, "Soft.TLabel", pady=(self.px(12), 0))
        advice = "" if problem else I.advice(self.resource)
        if advice:
            self.label(page, advice, "Soft.TLabel", pady=(self.px(12), 0))
        self.add_main_buttons(page, problem)

    def add_title(self, page):
        head = self.row(page)
        icon = self.ttk.Label(head, image=self.images["icon"])
        icon.pack(side="left", padx=(0, self.px(14)))
        texts = self.ttk.Frame(head)
        texts.pack(side="left")
        self.label(texts, f"ReaPertino {version()}".strip(), "Big.TLabel")
        text = (
            "Makes REAPER look and work in the style of Logic Pro. "
            "You can remove it again at any time."
        )
        self.label(texts, text, "Soft.TLabel")

    def add_looks(self, page):
        """a picture and a radio button for each look"""
        row = self.row(page, pady=(self.px(20), self.px(12)))
        self.cards = {}
        for column, (look, (name, description)) in enumerate(LOOKS.items()):
            card = self.tk.Frame(row, bg=CARD, highlightthickness=self.px(2))
            card.grid(row=0, column=column, padx=0 if column else (0, self.px(16)))
            self.cards[look] = card
            picture = self.tk.Label(card, image=self.images[look], bg=CARD, bd=0)
            picture.pack()
            picture.bind("<Button-1>", lambda event, look=look: self.variant.set(look))
            self.ttk.Radiobutton(
                card,
                text=f"{name}:  {description}",
                variable=self.variant,
                value=look,
                style="TRadiobutton",
            ).pack(anchor="w", fill="x")
        # the page may be built again: only one trace
        for trace in self.variant.trace_info():
            self.variant.trace_remove(*trace)
        self.variant.trace_add("write", lambda *_: self.mark_look())
        self.mark_look()

    def mark_look(self):
        """a blue frame around the chosen one"""
        for look, card in self.cards.items():
            if card.winfo_exists():
                colour = BLUE if look == self.variant.get() else CARD
                card.configure(highlightbackground=colour, highlightcolor=colour)

    def add_folder(self, page):
        row = self.row(page, pady=(self.px(12), 0))
        folder = self.resource
        home = os.path.expanduser("~")
        if folder.startswith(home + os.sep):
            folder = "~" + folder[len(home) :]
        self.label(row, f"REAPER settings:  {folder}", "Small.TLabel", 560, side="left")
        padding = (self.px(8), self.px(3))
        change = self.ttk.Button(row, text="Change...", command=self.choose_folder, padding=padding)
        change.pack(side="right")

    def choose_folder(self):
        from tkinter import filedialog

        start = self.resource if os.path.isdir(self.resource) else os.path.expanduser("~")
        folder = filedialog.askdirectory(
            parent=self.w,
            initialdir=start,
            title="REAPER's settings folder (in REAPER: Options, Show REAPER resource path)",
            mustexist=True,
        )
        if folder:
            self.resource = os.path.abspath(folder)
            self.main()

    def add_main_buttons(self, page, problem):
        row = self.row(page, pady=(self.px(20), 0))
        text = "Install again or change" if self.found else "Install"
        go = self.button(row, text, self.install, "Go.TButton")
        self.button(row, "Close", self.close)
        if self.found:
            self.left_button(row, "Remove ReaPertino", self.remove)
        if '"Remove without the backup"' in problem:
            self.left_button(row, "Remove without the backup", self.remove_without_backup)
        if problem:
            go.state(["disabled"])
        else:
            go.focus_set()

    # ---------------- The work, in a thread of its own ----------------

    def install(self):
        arguments = ["install", "--variant", self.variant.get()]
        arguments.append("--keys" if self.keys.get() else "--no-keys")
        arguments.append("--mouse" if self.mouse.get() else "--no-mouse")
        self.work(arguments, "Installing ...")

    def remove(self):
        if self.ask("Remove ReaPertino and bring your old REAPER back?", "question"):
            self.work(["uninstall"], "Removing ...")

    def remove_without_backup(self):
        question = (
            "Your keys, menus and settings from before ReaPertino can NOT come back, because their "
            "backup is missing or damaged. Remove it anyway?"
        )
        if self.ask(question, "warning"):
            self.work(["uninstall", "--without-backup"], "Removing ...")

    def ask(self, question, icon):
        from tkinter import messagebox

        return messagebox.askokcancel("Remove ReaPertino", question, parent=self.w, icon=icon)

    def work(self, arguments, title):
        """the page with the moving bar. arguments: for install.py"""
        page = self.new_page()
        self.stop.clear()
        self.busy = True
        self.title = title
        self.head = self.label(page, title, "Big.TLabel")
        self.text = self.label(
            page, "This takes a few seconds.", "Soft.TLabel", pady=(self.px(8), self.px(20))
        )
        bar = self.ttk.Progressbar(page, mode="indeterminate", length=self.px(PAGE_WIDTH))
        bar.pack()
        bar.start(15)
        self.cancel = self.button(self.row(page, pady=(self.px(24), 0)), "Cancel", self.back)
        arguments = [*arguments, "--resource", self.resource]
        threading.Thread(target=self.run, args=(arguments,), daemon=True).start()

    # Only the first thread may touch the window. The other one puts its news into a queue:
    # ("wait",)   REAPER is open           ("go",)     install.py begins
    # ("back",)   the user cancelled       ("done", arguments, exit code, what install.py said)

    def run(self, arguments):
        """waits until REAPER is closed, then calls install.py"""
        try:
            while True:
                if not self.wait_for_reaper(arguments[-1]):
                    self.news.put(("back",))
                    return
                self.news.put(("go",))
                code, said = call(*arguments)
                started_again = (
                    code == 2
                    and "REAPER is running with this folder" in said
                    and "stopped in the middle" not in said
                )
                if not started_again:
                    self.news.put(("done", arguments, code, said))
                    return
        except Exception:
            said = "A mistake in the setup window, please report it:\n" + traceback.format_exc()
            self.news.put(("done", arguments, 2, said))

    def wait_for_reaper(self, resource):
        """returns False when the user cancelled"""
        told = False
        while I.users(resource):
            if not told:
                self.news.put(("wait",))
                told = True
            if self.stop.wait(1):
                return False
        return not self.stop.is_set()

    def poll(self):
        """shows the news of the other thread"""
        with contextlib.suppress(queue.Empty):
            while True:
                kind, *details = self.news.get_nowait()
                if kind == "wait":
                    self.head.configure(text="Please close REAPER")
                    self.text.configure(
                        text="REAPER is still open, and it would overwrite the new settings. Save "
                        "your project and close it. Then it goes on here by itself."
                    )
                elif kind == "go":
                    self.head.configure(text=self.title)
                    self.text.configure(text="This takes a few seconds.")
                    self.cancel.state(["disabled"])
                elif kind == "back":
                    self.busy = False
                    self.main()
                else:
                    self.busy = False
                    self.result(*details)
        self.w.after(POLL_MS, self.poll)

    def back(self):
        self.stop.set()
        self.cancel.state(["disabled"])

    def close(self):
        """not in the middle of the work"""
        if self.busy and self.cancel.instate(["disabled"]):
            return
        self.stop.set()
        self.w.destroy()

    # ---------------- The last page ----------------

    def result(self, arguments, code, said):
        page = self.new_page()
        good = code == 0
        messages = notes(said) if good else []
        if not good:
            self.label(page, "That did not work", "Big.TLabel")
            self.label(page, plain(said), "Red.TLabel", pady=(self.px(8), 0))
        elif arguments[0] == "install":
            self.label(page, "ReaPertino is ready", "Big.TLabel")
            what_next = "Start REAPER. To change or remove ReaPertino, open this window again."
            if "--keys" in arguments:
                what_next = (
                    "Start REAPER and press Shift+/ for the list of all keys. "
                    "To change or remove ReaPertino, open this window again."
                )
            self.label(page, what_next, "Soft.TLabel", pady=(self.px(8), 0))
            if "The SWS extension is missing" in said:
                self.add_sws(page)
        else:
            self.label(page, "ReaPertino is removed", "Big.TLabel")
            text = "REAPER looks and works as before."
            self.label(page, text, "Soft.TLabel", pady=(self.px(8), 0))
        if messages:
            box, bar = self.add_messages(page, messages)
        # keeps the page as wide as the others
        self.tk.Frame(page, bg=BACKGROUND, width=self.px(PAGE_WIDTH), height=1).pack()
        if messages:
            # only now it is known how many lines the messages need
            self.w.update_idletasks()
            if box.yview() != (0.0, 1.0):
                bar.pack(side="right", fill="y", before=box)
        self.add_last_buttons(page, good)

    def add_sws(self, page):
        row = self.row(page, pady=(self.px(16), 0))
        text = "One thing is missing: a few keys need the free SWS extension for REAPER."
        self.label(row, text, "TLabel", 500, side="left")
        self.button(row, "Get SWS", lambda: webbrowser.open(SWS_SITE))

    def add_messages(self, page, messages):
        """returns the box and its scroll bar, which is not shown yet"""
        self.label(page, "Good to know", "Bold.TLabel", pady=(self.px(16), self.px(6)))
        frame = self.ttk.Frame(page)
        frame.pack(fill="both")
        box = self.tk.Text(
            frame,
            height=min(9, 2 * len(messages)),
            width=1,
            wrap="word",
            bg=CARD,
            fg=TEXT,
            font=self.fonts["small"],
            bd=0,
            highlightthickness=0,
            padx=self.px(12),
            pady=self.px(8),
            spacing3=self.px(4),
        )
        bar = self.ttk.Scrollbar(frame, command=box.yview)
        box.configure(yscrollcommand=bar.set)
        box.pack(side="left", fill="both", expand=True)
        box.insert("1.0", "\n".join(map(plain, messages)))
        box.configure(state="disabled")
        return box, bar

    def add_last_buttons(self, page, good):
        row = self.row(page, pady=(self.px(24), 0))
        program = find_reaper(self.reaper)
        first = None
        if not good:
            first = self.button(row, "Back", self.main, "Go.TButton")
            self.left_button(row, "Report a problem", lambda: webbrowser.open(SITE + "/issues"))
        elif program:
            first = self.button(row, "Start REAPER", lambda: self.launch(program), "Go.TButton")
        close = self.button(row, "Close", self.close)
        (first or close).focus_set()

    def launch(self, program):
        try:
            start_reaper(program, self.resource)
        except OSError as e:
            from tkinter import messagebox

            messagebox.showerror("REAPER", f"REAPER does not start: {e}", parent=self.w)
            return
        self.close()


# ---------------- The command line ----------------


def check(result_file):
    """does everything come along in the packed program? Returns whether something is wrong"""
    results = []
    try:
        with tempfile.TemporaryDirectory() as folder:
            resource = os.path.join(folder, "REAPER ü")
            os.mkdir(resource)
            try_installer(resource, results)
            I.users(resource)
            try_window(resource, results)
        results.append("OK")
    except Exception:
        results.append(traceback.format_exc())
    with open(result_file, "w", encoding="utf-8") as f:
        f.write("\n".join(results) + "\n")
    return results[-1] != "OK"


def try_installer(resource, results):
    settings = b"[REAPER]\nundomaxmem=0\n"
    with open(resource + "/reaper.ini", "wb") as f:
        f.write(settings)
    for arguments in (
        ["install", "--variant", "dark13"],
        ["install", "--variant", "classic", "--no-keys"],
        ["uninstall"],
    ):
        code, said = call(*arguments, "--resource", resource)
        if code or "skipped" in said:
            raise RuntimeError(f"{arguments}: {said}")
        if arguments[0] == "install" and not os.listdir(resource + "/ColorThemes"):
            raise RuntimeError("no theme was installed")
        results.append(" ".join(arguments) + " ok")
    with open(resource + "/reaper.ini", "rb") as f:
        if f.read() != settings:
            raise RuntimeError("reaper.ini is not as before")


def try_window(resource, results):
    window = Window(resource).w
    window.update()
    width, height = window.winfo_width(), window.winfo_height()
    results.append(f"window {width} x {height}, version {version() or 'none'}")
    if width < 500:
        raise RuntimeError("the window is empty")
    window.destroy()


def main():
    parser = argparse.ArgumentParser(
        description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter
    )
    parser.add_argument("--resource", default=I.usual())
    parser.add_argument("--reaper", default="")
    parser.add_argument("--ready", default="")
    parser.add_argument("--check", default="")
    # words that it does not know do not matter
    args, _ = parser.parse_known_args()
    own_environment()
    if args.check:
        return check(args.check)
    resource = os.path.abspath(os.path.expanduser(args.resource))
    try:
        window = Window(resource, args.reaper, args.ready)
    except ImportError:
        sys.exit(
            "The window needs Tk (sudo apt install python3-tk). "
            "Without it: python3 install.py install --variant dark13"
        )
    window.w.mainloop()


if __name__ == "__main__":
    sys.exit(main())
