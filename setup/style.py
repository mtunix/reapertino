"""How the setup window looks: its colours, and the normal controls of Tk with our own drawings.

Only the drawings are ours: keys, focus and screen readers work as in every other window.
"""

from drawings import box, stroke

# Colours
BACKGROUND = "#1b1b1e"
CARD = "#26262a"
CARD_EDGE = "#34343a"
LINE = "#3a3a40"
TEXT = "#f2f2f4"
SOFT_TEXT = "#a0a0a8"
HEAD_TEXT = "#c8c8d0"
DISABLED = "#6c6c74"
WHITE = "#ffffff"
BLUE = "#3e7ce8"
BLUE_UNDER_MOUSE = "#5b92f0"
RED = "#ff8a80"
AMBER = "#e9b04a"
EMPTY_BOX = "#1f1f23"
EMPTY_BOX_EDGE = "#64646e"
EMPTY_BOX_EDGE_UNDER_MOUSE = "#9a9aa4"
BUTTON = "#2f2f35"
BUTTON_EDGE = "#45454d"
BUTTON_UNDER_MOUSE = "#3b3b43"
BUTTON_EDGE_UNDER_MOUSE = "#5a5a64"
SCROLLBAR_UNDER_MOUSE = "#4a4a52"

# Sizes in points
MARK_SIZE = 22
PLATE_SIZE = 32

FOCUS_RING = 0.45  # its opacity


# ---------------- The drawings: lists of layers, see drawings.py ----------------


def mark(is_round, on, state=""):
    """a check box or a round radio button, with room around it for the ring of the focus"""

    def shape(inset):
        radius = 9 - inset if is_round else 5 - inset * 0.8
        return box(2 + inset, 2 + inset, 20 - inset, 20 - inset, radius)

    layers = []
    if state == "focus":
        ring = box(0, 0, MARK_SIZE, MARK_SIZE, 11 if is_round else 6.6)
        layers.append((ring, BLUE, FOCUS_RING))
    if not on:
        edge = {"active": EMPTY_BOX_EDGE_UNDER_MOUSE, "disabled": LINE}.get(state, EMPTY_BOX_EDGE)
        inside = CARD if state == "disabled" else EMPTY_BOX
        return [*layers, (shape(0), edge, 1), (shape(1.3), inside, 1)]
    fill = {"active": BLUE_UNDER_MOUSE, "disabled": LINE}.get(state, BLUE)
    dot = box(7.4, 7.4, 14.6, 14.6, 3.6)
    tick = stroke([(6.7, 11.4), (9.7, 14.4), (15.4, 8)], 2)
    ink = DISABLED if state == "disabled" else WHITE
    return [*layers, (shape(0), fill, 1), (dot if is_round else tick, ink, 1)]


def plate(fill, edge, ring=None):
    """a button or a card: only its middle is stretched. ring: the colour around it"""
    layers = []
    if ring:
        layers.append((box(0, 0, PLATE_SIZE, PLATE_SIZE, 9), ring, FOCUS_RING))
    return [*layers, (box(2, 2, 30, 30, 7), edge, 1), (box(3, 3, 29, 29, 6), fill, 1)]


def warning_sign():
    """an exclamation mark"""
    return [
        (box(2, 2, 20, 20, 9), AMBER, 1),
        (stroke([(11, 7.2), (11, 11.8)], 2), BACKGROUND, 1),
        (box(9.8, 13.8, 12.2, 16.2, 1.2), BACKGROUND, 1),
    ]


def info_sign():
    """the letter i"""
    return [
        (box(2, 2, 20, 20, 9), BLUE, 1),
        (stroke([(11, 10.4), (11, 15)], 2), WHITE, 1),
        (box(9.8, 6, 12.2, 8.4, 1.2), WHITE, 1),
    ]


# ---------------- The controls ----------------


class Style:
    """sets the styles of all controls. The names of ttk: "Card.TLabel" is a TLabel on a card"""

    def __init__(self, style, fonts, px, new_picture):
        """style: a ttk.Style. px: points -> pixels. new_picture: layers, width, height ->
        a picture of Tk that somebody keeps"""
        self.style = style
        self.fonts = fonts
        self.px = px
        self.new_picture = new_picture
        style.theme_use("clam")
        style.configure(
            ".",
            background=BACKGROUND,
            foreground=TEXT,
            font=fonts["text"],
            bordercolor=LINE,
            focuscolor=BLUE,
        )
        # clam's own is nearly white, it would show in the round corners under the mouse
        style.map(".", background=[("disabled", BACKGROUND), ("active", BACKGROUND)])
        self.set_labels()
        self.set_marks("TCheckbutton", is_round=False)
        self.set_marks("TRadiobutton", is_round=True)
        style.configure("Card.TRadiobutton", font=fonts["bold"])
        for name in ("TCheckbutton", "TRadiobutton"):
            style.configure("Row.Card." + name, font=fonts["text"])
        self.set_button("TButton", BUTTON, BUTTON_EDGE, BUTTON_UNDER_MOUSE, BUTTON_EDGE_UNDER_MOUSE)
        self.set_button("Go.TButton", BLUE, BLUE, BLUE_UNDER_MOUSE, BLUE_UNDER_MOUSE, WHITE)
        style.configure("Slim.TButton", padding=(px(12), px(5)), font=fonts["small"])
        self.set_cards()
        self.set_bars()

    def set_labels(self):
        style, fonts = self.style, self.fonts
        style.configure("Soft.TLabel", foreground=SOFT_TEXT)
        style.configure("Red.TLabel", foreground=RED)
        style.configure("Small.TLabel", foreground=SOFT_TEXT, font=fonts["small"])
        style.configure("Big.TLabel", font=fonts["big"])
        style.configure("Bold.TLabel", font=fonts["bold"])
        style.configure("Head.TLabel", font=fonts["bold"], foreground=HEAD_TEXT)
        for name in ("TLabel", "Small.TLabel", "Bold.TLabel"):
            style.configure("Card." + name, background=CARD)

    def new_element(self, name, size, pictures, **options):
        """a part of a control that is a picture. pictures: [(states of ttk, layers)], the first
        one is for all other states"""
        images = [
            (*states.split(), self.new_picture(layers, size, size)) for states, layers in pictures
        ]
        self.style.element_create(name, "image", images[0][0], *images[1:], **options)

    def set_marks(self, name, is_round):
        """check boxes or radio buttons"""
        sign = name + ".sign"
        self.new_element(
            sign,
            MARK_SIZE,
            [
                ("", mark(is_round, False)),
                ("disabled selected", mark(is_round, True, "disabled")),
                ("disabled", mark(is_round, False, "disabled")),
                ("active selected", mark(is_round, True, "active")),
                ("focus selected", mark(is_round, True, "focus")),
                ("selected", mark(is_round, True)),
                ("active", mark(is_round, False, "active")),
                ("focus", mark(is_round, False, "focus")),
            ],
            width=self.px(30),
            sticky="w",
        )
        parts = [
            (sign, {"side": "left"}),
            ("Checkbutton.label", {"side": "left", "sticky": "w"}),
        ]
        padding = ("Checkbutton.padding", {"sticky": "nswe", "children": parts})
        self.style.layout(name, [padding])
        for style_name, ground in ((name, BACKGROUND), ("Card." + name, CARD)):
            self.style.configure(
                style_name, background=ground, foreground=TEXT, padding=(0, self.px(1))
            )
            self.style.map(
                style_name,
                background=[("active", ground)],
                foreground=[("disabled", DISABLED)],
            )

    def new_plate(self, name, pictures):
        self.new_element(
            name, PLATE_SIZE, pictures, border=self.px(11), padding=self.px(2), sticky="nswe"
        )

    def set_button(self, name, fill, edge, under_mouse, edge_under_mouse, edge_in_focus=None):
        self.new_plate(
            name + ".plate",
            [
                ("", plate(fill, edge)),
                ("disabled", plate(CARD, LINE)),
                ("pressed", plate(edge, edge)),
                ("active focus", plate(under_mouse, under_mouse, BLUE)),
                ("active", plate(under_mouse, edge_under_mouse)),
                ("focus", plate(fill, edge_in_focus or edge, BLUE)),
            ],
        )
        label = ("Button.label", {"sticky": "nswe"})
        padding = ("Button.padding", {"sticky": "nswe", "children": [label]})
        self.style.layout(name, [(name + ".plate", {"sticky": "nswe", "children": [padding]})])
        self.style.configure(
            name,
            background=BACKGROUND,
            foreground=WHITE,
            borderwidth=0,
            padding=(self.px(18), self.px(9)),
            anchor="center",
        )
        self.style.map(
            name,
            background=[("disabled", BACKGROUND), ("active", BACKGROUND)],
            foreground=[("disabled", DISABLED)],
        )

    def set_cards(self):
        self.new_plate(
            "Card.plate",
            [
                ("", plate(CARD, CARD_EDGE)),
                ("selected", plate(CARD, BLUE, BLUE)),
                ("active", plate(CARD, EMPTY_BOX_EDGE)),
            ],
        )
        self.style.layout("Card.TFrame", [("Card.plate", {"sticky": "nswe"})])
        self.style.configure("Card.TFrame", background=BACKGROUND)
        self.style.configure("In.TFrame", background=CARD)
        self.style.configure("Line.TFrame", background=CARD_EDGE)

    def set_bars(self):
        """the scroll bar and the moving bar"""
        self.style.configure(
            "TScrollbar",
            background=LINE,
            troughcolor=CARD,
            bordercolor=CARD,
            arrowcolor=TEXT,
            lightcolor=LINE,
            darkcolor=LINE,
        )
        self.style.map("TScrollbar", background=[("active", SCROLLBAR_UNDER_MOUSE)])
        for name, colour in (("Slim.trough", CARD), ("Slim.pbar", BLUE)):
            self.style.element_create(
                name,
                "image",
                self.new_picture([(box(0, 0, 24, 6, 3), colour, 1)], 24, 6),
                border=(self.px(4), 0),
                padding=0,
                sticky="we",
            )
        bar = ("Slim.pbar", {"side": "left", "sticky": "we"})
        self.style.layout(
            "Horizontal.TProgressbar", [("Slim.trough", {"sticky": "we", "children": [bar]})]
        )
        self.style.configure("Horizontal.TProgressbar", background=BACKGROUND)
