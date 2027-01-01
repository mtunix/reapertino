#!/usr/bin/env python3
"""The setup window of ReaPertino: installs, changes and removes the theme without a terminal.

  python3 setup/window.py

All the work is done by install.py. ci/setup_app.py makes a program out of this that needs no
Python. choices.py has what can be chosen and the texts about it, style.py the colours and the
controls, drawings.py draws them.

  --resource DIR   REAPER's resource folder
  --reaper PATH    REAPER, or the folder it is in, for the button "Start REAPER"
  --ready FILE     is written as soon as the window can be seen: setup/reapertino_setup.lua waits
                   for it before it closes REAPER
  --check FILE     for the tests: installs into an empty folder and out again, opens the window for
                   a moment, writes the result to FILE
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
from choices import (  # noqa: E402
    ACROSS,
    BEHIND,
    CHANGES,
    LEVELS,
    LOOKS,
    PARTS,
    SETS,
    about_keys,
    follow,
    meaning,
    picture_of,
    set_of,
    text_of_part,
)
from drawings import drawing, round_corners, volume_slider  # noqa: E402
from style import (  # noqa: E402
    AMBER,
    BACKGROUND,
    BLUE,
    CARD,
    MARK_SIZE,
    TEXT,
    Style,
    info_sign,
    warning_sign,
)

import install as I  # noqa: E402

PICTURES = os.path.join(I.HERE, "setup")
SITE = "https://github.com/mtunix/reapertino"
SWS_SITE = "https://www.sws-extension.org"

# Sizes in points. Window.px() makes pixels of them
PAGE_WIDTH = 700
ICON_SIZE = 44
ICON_FILE_SIZE = 512

# The first page needs this much room, and next to it the title bar and the taskbar need some. On a
# smaller screen everything gets smaller, so that the buttons at the bottom can be reached
FIRST_PAGE_WIDTH = 960
FIRST_PAGE_HEIGHT = 688
TASKBAR_HEIGHT = 80
MAC_BARS_HEIGHT = 120
SMALLEST_ZOOM = 0.7

# The previews exist in these sizes: (ending of the file name, from which zoom it may be used)
PREVIEW_SIZES = (("@200", 1.75), ("@150", 1.2), ("", 0), ("@75", 0))

# How long a frame shows what comes or goes in the preview; milliseconds
FRAME_MS = 1100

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


class Window:
    """Its pages: main() with the choices, level_page() with one more question, work() while
    install.py works, result() at the end"""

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
        self.shown = None  # (look, picture) in the preview
        self.later = None  # the timer that ends the frames in the preview
        self.preview_size = None  # the ending of the file names, see PREVIEW_SIZES
        self.busy = False  # install.py works, or waits for REAPER to close
        self.news = queue.Queue()  # from the thread that installs, see poll()
        self.stop = threading.Event()  # tells that thread not to begin

        self.sharp_on_windows()
        self.w = tkinter.Tk(className="ReaPertino Setup")
        self.w.withdraw()
        self.w.title("ReaPertino Setup")
        self.w.configure(bg=BACKGROUND)
        self.w.resizable(False, False)
        self.choose_zoom()
        self.load_icon()
        self.choose_fonts()
        self.drawn = []  # Tk forgets a picture that nobody keeps
        Style(ttk.Style(self.w), self.fonts, self.px, self.new_picture)
        self.signs = {
            True: self.new_picture(warning_sign(), MARK_SIZE, MARK_SIZE),
            False: self.new_picture(info_sign(), MARK_SIZE, MARK_SIZE),
        }
        self.w.protocol("WM_DELETE_WINDOW", self.close)
        self.variant = tkinter.StringVar(self.w)
        self.logic = tkinter.StringVar(self.w)
        self.set = tkinter.StringVar(self.w)
        self.level = tkinter.StringVar(self.w)  # see LEVELS
        self.parts = {part: tkinter.BooleanVar(self.w) for part, *_ in PARTS}
        self.keys, self.mouse = self.parts["keys"], self.parts["mouse"]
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

    def choose_zoom(self):
        """as large as the scale of the screen, but the whole first page must fit"""
        width, height = self.w.winfo_screenwidth(), self.w.winfo_screenheight()
        if sys.platform == "darwin":
            self.zoom = 1  # macOS scales windows itself
            self.room = (width, height - MAC_BARS_HEIGHT)
            return
        wanted = min(3, max(1, self.w.winfo_fpixels("1i") / 96))
        self.room = (width, height - round(TASKBAR_HEIGHT * wanted))
        fits = min(self.room[1] / FIRST_PAGE_HEIGHT, self.room[0] / FIRST_PAGE_WIDTH)
        self.zoom = max(SMALLEST_ZOOM, min(wanted, fits))
        if self.zoom < wanted:
            # the fonts too
            scaling = float(self.w.tk.call("tk", "scaling"))
            self.w.tk.call("tk", "scaling", scaling * self.zoom / wanted)

    def load_icon(self):
        icon = self.tk.PhotoImage(file=os.path.join(PICTURES, "icon.png"))
        self.w.iconphoto(True, icon)
        smaller = max(1, round(ICON_FILE_SIZE / self.px(ICON_SIZE)))
        self.images = {"icon": icon.subsample(smaller)}

    def new_picture(self, layers, width, height):
        """see drawings.py"""
        png = drawing(width, height, self.zoom, layers)
        self.drawn.append(self.tk.PhotoImage(master=self.w, data=png))
        return self.drawn[-1]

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
        self.page = self.ttk.Frame(self.w, padding=self.px(22))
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

    def card(self, on, inset, inset_above=None):
        """returns (the card, the room inside of it)"""
        card = self.ttk.Frame(on, style="Card.TFrame")
        inside = self.ttk.Frame(card, style="In.TFrame")
        above = inset if inset_above is None else inset_above
        inside.pack(fill="both", expand=True, padx=self.px(inset), pady=self.px(above))
        return card, inside

    def choice_cards(self, on, variable, choices, action):
        """cards side by side, one of them is chosen. choices: [(value, name)].
        Returns {value: card}"""
        row = self.row(on)
        cards = {}
        for column, (value, name) in enumerate(choices):
            row.columnconfigure(column, weight=1)
            card, inside = self.card(row, 10, 7)
            left = self.px(4) if column else 0
            right = self.px(4) if column < len(choices) - 1 else 0
            card.grid(row=0, column=column, sticky="nswe", padx=(left, right))
            cards[value] = card
            button = self.card_button(inside, variable, value, name, action)
            button.pack(side="left")
            self.click_anywhere(card, (card, inside), button)
        return cards

    def card_button(self, inside, variable, value, name, action):
        """the round button of a card that can be chosen"""
        return self.ttk.Radiobutton(
            inside,
            text=name,
            variable=variable,
            value=value,
            style="Card.TRadiobutton",
            command=action,
        )

    def click_anywhere(self, card, pieces, button):
        """a click on these pieces of the card is one on its button"""
        for piece in pieces:
            piece.bind("<Button-1>", lambda event: button.invoke())
        self.light_up(card, card)

    @staticmethod
    def mark_chosen(cards, variable):
        """cards: {value: card}"""
        for value, card in cards.items():
            card.state(["selected" if value == variable.get() else "!selected"])

    @staticmethod
    def light_up(widget, target):
        """target looks as under the mouse while the mouse is over widget"""
        widget.bind("<Enter>", lambda event: target.state(["active"]))
        widget.bind("<Leave>", lambda event: target.state(["!active"]))

    def part_rows(self, on):
        """a card with one line for each part: a check box, its name, what it does"""
        card, inside = self.card(on, 14, 5)
        inside.columnconfigure(0, weight=1)
        # {part: the label that says what it does}, show_choice() writes it
        self.part_texts = {}
        for number, (part, name, _) in enumerate(PARTS):
            # beside the keys stands the choice of the version of Logic
            columns = 1 if part == "keys" else 2
            if number:
                line = self.ttk.Frame(inside, style="Line.TFrame", height=1)
                line.grid(row=3 * number - 1, column=0, columnspan=2, sticky="we")
            check_box = self.ttk.Checkbutton(
                inside,
                text=name,
                variable=self.parts[part],
                style="Row.Card.TCheckbutton",
                command=lambda part=part: self.part_clicked(part),
            )
            check_box.grid(
                row=3 * number,
                column=0,
                columnspan=columns,
                sticky="we",
                pady=(self.px(5), 0),
            )
            text = self.ttk.Label(inside, style="Card.Small.TLabel")
            text.grid(
                row=3 * number + 1,
                column=0,
                columnspan=columns,
                sticky="we",
                padx=(self.px(30), 0),
                pady=(0, self.px(6)),
            )
            # the description belongs to the check box
            text.bind("<Button-1>", lambda event, check_box=check_box: check_box.invoke())
            self.light_up(text, check_box)
            self.part_texts[part] = text
            if part == "keys":
                self.logic_choice = self.new_logic_choice(inside)
                self.logic_choice.grid(row=3 * number, column=1, rowspan=2, sticky="e")
        return card

    def new_logic_choice(self, on):
        """the classic look can have the keys of two versions of Logic"""
        choice = self.ttk.Frame(on, style="In.TFrame")
        for version_of_logic in I.CLASSIC_KEY_MAPS:
            self.ttk.Radiobutton(
                choice,
                text="Logic " + version_of_logic,
                variable=self.logic,
                value=version_of_logic,
                style="Row.Card.TRadiobutton",
                command=self.logic_clicked,
            ).pack(side="left", padx=(self.px(10), 0))
        return choice

    # ---------------- The first page ----------------

    def main(self):
        """with the largest preview that fits on the screen"""
        endings = [ending for ending, zoom in PREVIEW_SIZES if self.zoom >= zoom]
        if self.preview_size in endings:
            # a larger one did not fit before
            endings = endings[endings.index(self.preview_size) :]
        for self.preview_size in endings:
            self.first_page()
            self.w.update_idletasks()
            width, height = self.w.winfo_reqwidth(), self.w.winfo_reqheight()
            if width <= self.room[0] and height <= self.room[1]:
                break

    def first_page(self):
        page = self.new_page()
        self.found, options, problem = state(self.resource)
        self.variant.set(options["variant"] if self.found else "dark13")
        self.logic.set(options["logic"])
        lost_backup = '"Remove without the backup"' in problem
        # to update an older REAPER
        advice = "" if problem else I.advice(self.resource)
        self.add_title(page, options, "" if lost_backup else problem, advice)
        if lost_backup:
            self.add_lost_backup(page, problem)
            return
        for part, variable in self.parts.items():
            variable.set(options[part])
        # without the scripts there was nothing to choose
        self.level.set(BEHIND if options["level"] or not options["panels"] else ACROSS)
        columns = self.row(page, pady=(self.px(6 if advice else 14), 0))
        left, right = self.ttk.Frame(columns), self.ttk.Frame(columns)
        left.pack(side="left", fill="both", expand=True)
        right.pack(side="right", fill="y", padx=(self.px(20), 0))
        self.add_choices(left)
        self.add_preview(right)
        self.show_choice()
        self.add_main_buttons(page, problem)

    def add_title(self, page, options, problem, advice):
        head = self.row(page)
        icon = self.ttk.Label(head, image=self.images["icon"])
        icon.pack(side="left", padx=(0, self.px(14)))
        texts = self.ttk.Frame(head)
        texts.pack(side="left")
        self.label(texts, f"ReaPertino {version()}".strip(), "Big.TLabel")
        # beside the icon there is room for two lines
        if problem:
            self.label(texts, problem, "Red.TLabel", 900)
            return
        text = (
            "Makes REAPER look and work in the style of Logic Pro. "
            "You can remove it again at any time."
        )
        if self.found:
            look = LOOKS.get(self.found["variant"], self.found["variant"])
            if options["variant"] == "classic" and options["keys"]:
                look += f" with the keys of Logic {options['logic']}"
            since = self.found["time"][:16]
            text = f"{look} is installed, since {since}. You can change or remove it here."
        if advice:
            self.label(texts, f"{text} {advice}", "Soft.TLabel", 900)
        else:
            self.label(texts, text, "Soft.TLabel", 700)

    def add_choices(self, column):
        self.label(column, "Look", "Head.TLabel", pady=(0, self.px(5)))
        looks = list(LOOKS.items())
        self.look_cards = self.choice_cards(column, self.variant, looks, self.show_choice)
        self.label(column, "What comes along", "Head.TLabel", pady=(self.px(14), self.px(5)))
        sets = [(value, name) for value, name, _ in SETS]
        self.set_cards = self.choice_cards(column, self.set, sets, self.set_clicked)
        self.ttk.Frame(column, height=self.px(8)).pack()
        self.part_rows(column).pack(fill="x")

    def add_preview(self, column):
        """the picture, and under it what the choice means"""
        self.shown = None
        self.later = None
        card, inside = self.card(column, 7)
        card.pack(fill="x")
        picture = self.preview("dark13", "look")
        self.canvas = self.tk.Canvas(
            inside,
            width=picture.width(),
            height=picture.height(),
            bg=CARD,
            highlightthickness=0,
            bd=0,
        )
        self.canvas.pack()

        card, inside = self.card(column, 14, 9)
        card.pack(fill="both", expand=True, pady=(self.px(8), 0))
        width = picture.width() / self.zoom - 60
        self.meaning_sign = self.ttk.Label(inside, style="Card.TLabel")
        self.meaning_sign.pack(side="left", anchor="n", padx=(0, self.px(10)))
        texts = self.ttk.Frame(inside, style="In.TFrame")
        texts.pack(side="left", fill="both", expand=True)
        self.meaning_title = self.label(texts, "", "Card.Bold.TLabel", width)
        self.meaning_text = self.label(texts, "", "Card.Small.TLabel", width, pady=(self.px(2), 0))
        height = self.longest_meaning() + self.meaning_title.winfo_reqheight() + self.px(3)
        self.ttk.Frame(inside, style="In.TFrame", width=1, height=height).pack(side="right")

    def longest_meaning(self):
        """the height of the longest text, so that the window does not jump when it changes"""
        heights = []
        for parts in (
            {"look"},
            {"panels", "keys", "mouse"},
            {"panels", "keys", "mouse", "menus", "prefs"},
        ):
            for look in LOOKS:
                self.meaning_text.configure(text=meaning(parts, look)[2])
                self.w.update_idletasks()
                heights.append(self.meaning_text.winfo_reqheight())
        return max(heights)

    def add_main_buttons(self, page, problem):
        row = self.row(page, pady=(self.px(14), 0))
        text = "Install again or change" if self.found else "Install"
        go = self.button(row, text, self.install, "Go.TButton")
        self.button(row, "Close", self.close)
        if self.found:
            self.button(row, "Remove ReaPertino", self.remove)
        folder = self.resource
        home = os.path.expanduser("~")
        if folder.startswith(home + os.sep):
            folder = "~" + folder[len(home) :]
        self.label(row, f"REAPER settings:  {folder}", "Small.TLabel", 330, side="left")
        change = self.ttk.Button(
            row, text="Change...", command=self.choose_folder, style="Slim.TButton"
        )
        change.pack(side="left", padx=(self.px(10), 0))
        if problem:
            go.state(["disabled"])
        else:
            go.focus_set()

    def add_lost_backup(self, page, problem):
        """what that means and the one thing to do, the exact words only on request"""
        card, inside = self.card(page, 16)
        card.pack(fill="x", pady=(self.px(20), 0))
        title = "The backup of your old settings is missing"
        self.label(inside, title, "Card.Bold.TLabel", 650)
        text = (
            "ReaPertino is installed, but the folder with your REAPER settings from before is gone "
            "or damaged.\n\nYou can still remove ReaPertino. Only your old keys, menus and "
            "settings do not come back. After that you can install it again."
        )
        self.label(inside, text, "Card.TLabel", 650, pady=(self.px(6), 0))
        row = self.row(page, pady=(self.px(20), 0))
        go = self.button(row, "Remove without the backup", self.remove_without_backup, "Go.TButton")
        self.button(row, "Close", self.close)
        go.focus_set()

        def show_details():
            details.destroy()
            self.label(inside, problem, "Card.Small.TLabel", 650, pady=(self.px(12), 0))

        details = self.left_button(row, "Details", show_details)

    # ---------------- The choice and its preview ----------------

    def chosen(self):
        return {part for part, variable in self.parts.items() if variable.get()}

    def choose(self, parts):
        for part, variable in self.parts.items():
            variable.set(part in parts)

    def set_clicked(self):
        """one of the three starting points"""
        self.choose(next(parts for name, _, parts in SETS if name == self.set.get()))
        self.show_choice()

    def part_clicked(self, part):
        parts, message = follow(part, self.chosen())
        self.choose(parts)
        self.show_choice(message)

    def logic_clicked(self):
        self.show_choice(about_keys(self.logic.get()))

    def show_choice(self, message=None):
        """message: in place of what the choice means, see meaning()"""
        parts = self.chosen()
        look = self.variant.get()
        self.set.set(set_of(parts))
        self.mark_chosen(self.look_cards, self.variant)
        self.mark_chosen(self.set_cards, self.set)
        self.show_logic_choice("keys" in parts)
        for part, label in self.part_texts.items():
            label.configure(text=text_of_part(part, look))
        warning, title, text = message or meaning(parts, look)
        self.meaning_sign.configure(image=self.signs[warning])
        self.meaning_title.configure(text=title, foreground=AMBER if warning else TEXT)
        self.meaning_text.configure(text=text)
        self.show_preview(look, picture_of(parts))

    def show_logic_choice(self, with_keys):
        """only classic has it"""
        if self.variant.get() == "classic":
            self.logic_choice.grid()
        else:
            self.logic_choice.grid_remove()
        for button in self.logic_choice.winfo_children():
            button.state(["!disabled" if with_keys else "disabled"])

    def preview(self, look, kind):
        """a picture. kind: all, panels or look, see picture_of()"""
        name = f"{look}-{kind}{self.preview_size}"
        if name not in self.images:
            file = os.path.join(PICTURES, name + ".png")
            self.images[name] = self.tk.PhotoImage(master=self.w, file=file)
            round_corners(self.images[name], self.px(5), CARD)
        return self.images[name]

    def show_preview(self, look, kind):
        """What comes gets a frame for a moment. What goes gets one before it is gone. So nobody has
        to search for the difference"""
        before, self.shown = self.shown, (look, kind)
        if self.later:
            self.w.after_cancel(self.later)
            self.later = None
        if not before or before[0] != look or before == self.shown:
            self.draw_preview()
            return
        with_scripts = "look" in (before[1], kind)
        areas = CHANGES[look]["panels" if with_scripts else "menus"]
        if kind == "look":
            self.canvas.delete("frame")
            self.draw_frames(areas, AMBER)
            self.later = self.w.after(FRAME_MS, self.draw_preview)
        else:
            self.draw_preview()
            self.draw_frames(areas, BLUE)
            self.later = self.w.after(FRAME_MS, lambda: self.canvas.delete("frame"))

    def draw_preview(self):
        self.canvas.delete("all")
        self.canvas.create_image(0, 0, image=self.preview(*self.shown), anchor="nw")

    def draw_frames(self, areas, colour):
        thousandth = self.preview(*self.shown).width() / 1000
        for area in areas:
            corners = [side * thousandth for side in area]
            width = max(2, self.px(2))
            self.canvas.create_rectangle(*corners, outline=colour, width=width, tags="frame")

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

    # ---------------- The second page: how to show the level ----------------

    def install(self):
        """our scripts can draw the level, so with them there is one more question"""
        if self.parts["panels"].get():
            self.level_page()
        else:
            self.start_installing()

    def level_page(self):
        page = self.new_page()
        self.label(page, "How should the track headers show the level?", "Big.TLabel")
        text = "You can change this later: open this window again."
        self.label(page, text, "Soft.TLabel", pady=(self.px(6), self.px(18)))
        row = self.row(page)
        self.level_cards = {}
        for column, (value, name, description) in enumerate(LEVELS):
            row.columnconfigure(column, weight=1, uniform="levels")
            card = self.level_card(row, value, name, description)
            card.grid(row=0, column=column, sticky="nswe", padx=(self.px(10) if column else 0, 0))
            self.level_cards[value] = card
        self.show_level_choice()
        buttons = self.row(page, pady=(self.px(20), 0))
        self.button(buttons, "Install now", self.start_installing, "Go.TButton").focus_set()
        self.button(buttons, "Back", self.back_to_choices)

    def level_card(self, on, value, name, description):
        """a picture, the button, and what it means"""
        card, inside = self.card(on, 16)
        picture = self.ttk.Label(inside, image=self.level_picture(value), style="Card.TLabel")
        picture.pack(pady=(self.px(4), self.px(16)))
        button = self.card_button(inside, self.level, value, name, self.show_level_choice)
        button.pack(anchor="w")
        text = self.label(inside, description, "Card.Small.TLabel", 290, pady=(self.px(4), 0))
        self.click_anywhere(card, (card, inside, picture, text), button)
        return card

    def level_picture(self, value):
        """drawn once: it is large, on a screen with a high resolution that takes a second"""
        name = f"level-{value}"
        if name not in self.images:
            self.images[name] = self.new_picture(*volume_slider(behind=value == BEHIND))
        return self.images[name]

    def show_level_choice(self):
        self.mark_chosen(self.level_cards, self.level)

    def back_to_choices(self):
        """the first page, as the user left it"""
        variables = [self.variant, self.logic, self.level, *self.parts.values()]
        values = [variable.get() for variable in variables]
        self.main()
        for variable, value in zip(variables, values):
            variable.set(value)
        self.show_choice()

    # ---------------- The work, in a thread of its own ----------------

    def start_installing(self):
        arguments = ["install", "--variant", self.variant.get()]
        for part, variable in self.parts.items():
            arguments.append(("--" if variable.get() else "--no-") + part)
        if self.parts["panels"].get():
            arguments.append("--level" if self.level.get() == BEHIND else "--no-level")
        if self.variant.get() == "classic" and self.keys.get():
            arguments += ["--logic", self.logic.get()]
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
        card, frame = self.card(page, 4)
        card.pack(fill="both")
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
            padx=self.px(10),
            pady=self.px(6),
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
        ["install", "--variant", "classic", "--logic", "12.3"],
        ["install", "--no-keys"],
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
