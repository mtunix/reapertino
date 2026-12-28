#!/usr/bin/env python3
"""The built themes against REAPER's own Default 7 theme, which is only read here:  python3 tests/test_theme.py
Nothing may be a copy, and nothing that REAPER asks for may be missing or have another size. Without REAPER on this computer only the first part runs."""

import hashlib, io, os, sys, zipfile
from PIL import Image

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path[:0] = [ROOT + "/theme", ROOT + "/tests"]
from common import Report
import kit
from parts.rest import UNUSED, build

R = Report("theme files")
T = R.check
REAPER = os.path.expanduser(os.environ.get("REAPER_DIR") or "~/.local/opt/REAPER")
D7 = REAPER + "/InstallData/ColorThemes/Default_7.0.ReaperThemeZip"


def pixels(b):
    im = Image.open(io.BytesIO(b)).convert("RGBA")
    return im.size, hashlib.sha256(im.tobytes()).digest()


def ini(z):
    return dict(
        l.split("=", 1)
        for l in z.read(next(n for n in z.namelist() if n.endswith(".ReaperTheme")))
        .decode("utf-8", "replace")
        .replace("\r", "")
        .split("\n")
        if "=" in l
    )


def images(z):
    return {n.split("/", 1)[1]: pixels(z.read(n)) for n in z.namelist() if n.endswith(".png")}


def empty(b):
    return Image.open(io.BytesIO(b)).convert("RGBA").getextrema()[3][1] == 0


kit.SCALES = (1,)
c = kit.Ctx("dark13")
build(c)
REST = {k[:-4] for k in c.files}
own = {
    v: zipfile.ZipFile(f"{ROOT}/dist/ColorThemes/{v}.ReaperThemeZip")
    for v in ("ReaPertinoClassic", "ReaPertinoDark13")
}
for v, z in own.items():
    t = z.read(v + ".ReaperTheme").decode()
    T(
        v + ": sections and name",
        t.startswith("[color theme]\n") and "\n[REAPER]\n" in t and f"ui_img={v}\n" in t,
    )
    T(v + ": the folder has a layout", v + "/rtconfig.txt" in z.namelist())
if os.path.exists(D7):
    b = zipfile.ZipFile(D7)
    d = images(b)
    blank = {n.split("/", 1)[1] for n in b.namelist() if n.endswith(".png") and empty(b.read(n))}
    # nothing to see and one colour only: such a picture is the same whoever makes it
    plain = {
        k
        for n in b.namelist()
        if n.endswith(".png")
        for k in [n.split("/", 1)[1]]
        if len(Image.open(io.BytesIO(b.read(n))).convert("RGBA").getcolors(1 << 20)) < 3
    }
    shapes = {h for k, (s, h) in d.items() if k not in plain | blank}
    for v, z in own.items():
        o = images(z)
        bad = sorted(k for k, (s, h) in o.items() if h in shapes)
        T(v + ": no picture of the Default 7 theme", not bad, bad[:20])
        # meter_strip_v would win over the meters of the mixer, see mcp.py
        miss = sorted(
            {os.path.basename(k)[:-4] for k in d}
            - {os.path.basename(k)[:-4] for k in o}
            - set(UNUSED)
            - {"meter_strip_v", "meter_strip_v_rms"}
        )
        T(v + ": every picture that REAPER asks for", not miss, miss[:20])
        size = [
            (k, o[k][0], d[k][0])
            for k in o
            if k in d
            and os.path.basename(k)[:-4] in REST
            and max(abs(a - b) for a, b in zip(o[k][0], d[k][0])) > 2
        ]
        T(v + ": the rarely seen pictures have the size REAPER expects", not size, size[:10])
        i, j = ini(b), ini(z)
        T(
            v + ": the empty places of the main window are filled by the theme, not by the system",
            int(j["col_main_bg"]) < 0,
            j["col_main_bg"],
        ) if isinstance(j, dict) else T(v + ": ini() is a table", False)
        T(v + ": has every colour and font", not set(i) - set(j), sorted(set(i) - set(j)))
else:
    print("  REAPER is not here, the comparison is left out")
sys.exit(R.end())
