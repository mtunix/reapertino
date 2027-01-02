#!/usr/bin/env python3
"""The mixer for people who have only the theme, from ReaPack or as a file, with REAPER's own settings: the tests with an installation cannot
see what is missing without it. At 100, 125, 150 and 200 %: the peak field stands beside the volume field, its number is there and lies in it,
and the scale of the meter begins below it.
python3 tests/test_theme_only.py [classic|dark13] [another theme file]"""

from common import *
import math, tempfile
from PIL import Image

sys.path.insert(0, ROOT + "/theme")
sys.path.insert(0, ROOT)
import install
import kit
from parts import mcp

VAR = (sys.argv + ["dark13"])[1]
NAME = {"classic": "ReaPertinoClassic", "dark13": "ReaPertinoDark13"}[VAR]
LOOK = mcp.look(kit.Ctx(VAR))
HEIGHTS = (190, 215, 300, 520)


def near(a, b, t=3):
    return max(abs(p - q) for p, q in zip(a, b)) <= t


def runs(rows, gap=0):
    """[(first, end)] of neighbours in a list of numbers. gap: so many may be missing between them"""
    out = []
    for y in rows:
        if out and y - out[-1][1] <= gap:
            out[-1][1] = y + 1
        else:
            out.append([y, y + 1])
    return [tuple(r) for r in out]


class Strip:
    """what can be seen on one strip of the picture. left: its left edge, fields: the left edges of its peak fields, seen from there"""

    def __init__(self, im, left, width, scale, master):
        self.im = im
        self.scale = scale
        self.left = left
        self.meter = m = mcp.Meter(LOOK, width, scale, master, alone=True)
        first = left + m.x + m.gap
        self.fields = [first, first + m.field_width + m.gap] if master else [first]
        middle = left + m.x + m.rms + m.channel
        block = middle - m.bar - 2 * int(scale.factor)
        # the numbers of the scale, without the dashes beside the dark block
        self.numbers = range(max(first, block - scale(14)), block - scale(3))
        # in a low mixer REAPER takes a little of the master's meter for the line with the RMS value
        self.slack = math.ceil(scale.factor) if master else 0

    def rows(self, columns, wanted, at_least=1):
        """the rows with so many pixels of a kind"""
        return [
            y
            for y in range(self.im.height)
            if sum(wanted(self.im.getpixel((x, y))) for x in columns) >= at_least
        ]

    def field(self, left):
        """(first row, end) of a peak field: its left part, where only the light numbers of the scale stand below it"""
        columns = range(left + self.scale(2), left + self.scale(11))
        well = runs(self.rows(columns, lambda c: near(c, LOOK["well"]), self.scale(2)))
        return max(well, key=lambda r: r[1] - r[0], default=(0, 0))

    def volume_field(self):
        x = self.left + self.scale(LOOK["left"])
        columns = range(x, x + self.meter.field_width)
        well = runs(self.rows(columns, lambda c: near(c, LOOK["well"]), len(columns) / 4))
        return max(well, key=lambda r: r[1] - r[0], default=(0, 0))

    def volume(self, field):
        x = self.left + self.scale(LOOK["left"])
        rows = self.rows(range(x, x + self.meter.field_width), lambda c: min(c) > 200)
        return [y for y in rows if field[0] <= y < field[1]]

    def peak(self, left, near_row):
        """rows of the green number. The ring of the pan knob further up is green, too"""
        green = lambda c: c[1] > 150 and c[0] < 120 and c[2] < 130
        rows = self.rows(range(left, left + self.meter.field_width), green)
        return [y for y in rows if y >= near_row - self.scale(14)]

    def scale_numbers(self, below):
        """(first row, end) of 0, 6, 12 ..."""
        light = lambda c: max(c) - min(c) < 12 and min(c) > LOOK["strip"][0] + 60
        return runs((y for y in self.rows(self.numbers, light) if y >= below), gap=1)


def look_at(T, name, strip):
    # before 7.70 REAPER has other sizes of letters on Linux: the number of the volume is smaller and
    # the one of the peak larger
    other_sizes = VERSION < 7070
    higher = math.ceil(1.5 * strip.scale.factor) if other_sizes else 0
    volume_field = strip.volume_field()
    volume = strip.volume(volume_field)
    for i, left in enumerate(strip.fields):
        what = f"{name}{', right' if i else ''}: "
        field = strip.field(left)
        T.check(
            what + "peak field and volume field side by side",
            all(abs(a - b) <= max(1, strip.slack) for a, b in zip(field, volume_field)),
            (field, volume_field),
        )
        peak = strip.peak(left, volume_field[0])
        T.check(what + "the peak number is shown", len(peak) >= strip.scale(6), peak)
        inside = peak and field[0] <= min(peak) and max(peak) < field[1] + other_sizes
        T.check(what + "... in its field", inside, (peak, field))
        same_line = peak and volume and abs(max(peak) - max(volume)) <= min(1, strip.slack) + higher
        T.check(what + "... on one line with the volume", same_line, (peak, volume))
    # the numbers are as light as the peak field is dark, so they are looked for from the volume field on
    numbers = strip.scale_numbers(volume_field[0])
    T.check(
        name + ": the scale begins below the fields",
        numbers[0][0] >= volume_field[1] - strip.slack,
        numbers,
    )
    zero, six = (end - first for first, end in numbers[:2])
    T.check(name + ": the 0 of the scale is not cut off", abs(zero - six) <= 1, numbers[:2])


def main():
    T = Report("theme only " + VAR)
    with tempfile.TemporaryDirectory(prefix="reapertinoonly-") as d:
        theme = f"{d}/{NAME}.ReaperThemeZip"
        if len(sys.argv) > 2:
            shutil.copy(sys.argv[2], theme)
        else:
            write_file(theme, install.source(f"dist/ColorThemes/{NAME}.ReaperThemeZip", alone=True))
        for number, factor in enumerate((1, 1.25, 1.5, 2)):
            scale = kit.Scale(factor)
            size = (scale(1200), scale(800))
            ini = {"mixwnd_vis": 1, "mixwnd_dock": 1, "dockheight": scale(285)}
            zoom = None if factor == 1 else factor
            keep = os.environ.get("REAPERTINO_TEST_PICTURES")
            with lab(number, size=size, ini=ini, scale=zoom, sws=True) as r:
                r.close_about()
                r.install_theme(theme)
                r.scene()
                range_ = r.lua('local _,v=reaper.get_config_var_string("vumaxvol") return v')
                T.check(f"{scale} %: REAPER's own range of the meters", range_ == "6", range_)
                r.lua("reaper.Main_OnCommand(40083,0)")  # the mixer gets a window of its own
                for h in HEIGHTS:
                    r.lua(
                        "local h=reaper.BR_Win32_GetMixerHwnd() "
                        f'reaper.BR_Win32_SetWindowPos(h,"HWND_TOP",0,0,{size[0]},{scale(h)},0)'
                    )
                    time.sleep(0.5)
                    file = f"{r.dir}/mixer.png"
                    r.shot(file, crop=f"{size[0]}x{scale(h)}+0+0")
                    if keep:
                        shutil.copy(file, f"{keep}/only-{VAR}-{scale}-{h}.png")
                    im = Image.open(file).convert("RGB")
                    master = scale(mcp.MASTER_WIDTH)
                    width = LOOK["widths"][0]
                    for strip, name in (
                        (Strip(im, 0, width, scale, True), "master"),
                        (Strip(im, master, width, scale, False), "track"),
                    ):
                        look_at(T, f"{scale} %, {h} px, {name}", strip)
    return T.end()


def write_file(path, content):
    with open(path, "wb") as f:
        f.write(content)


if __name__ == "__main__":
    sys.exit(main())
