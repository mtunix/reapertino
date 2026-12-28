#!/usr/bin/env python3
"""Menus, dialogs, lists and docker tabs have the measured colours of Logic, everything is readable and nothing of REAPER's light colours is left.
python3 tests/test_windows.py [classic|dark13] [folder for the pictures]"""

from common import *
import importlib.util, re, subprocess
from PIL import Image

VAR = (sys.argv + ["dark13"])[1]
s = importlib.util.spec_from_file_location("swell_build", ROOT + "/swell/build.py")
B = importlib.util.module_from_spec(s)
s.loader.exec_module(B)
C = {k: tuple(int(round(c)) for c in x) for k, x in B.table(VAR) if x}
# action, name, part of the window that is dark face, field, list or button. The rest are texts, icons and pictures
WINDOWS = (
    ("Preferences", 40016, 0.8),
    ("Project Settings", 40021, 0.8),
    ("Actions", 40605, 0.75),
    ("Track Manager", 40906, 0.7),
    ("Media Item Properties", 40009, 0.8),
    ("Render", 40015, 0.8),
    ("Snap/Grid", 40071, 0.8),
    ("Metronome", 40363, 0.8),
    ("Screensets", 40422, 0.8),
    ("Customize", 1528, 0.75),
    ("Insert tracks", 41067, 0.75),
    ("Undo", 40072, 0.7),
)


def near(a, b, t=3):
    return max(abs(p - q) for p, q in zip(a[:3], b)) <= t


def tree(r):
    o = {}
    for l in subprocess.run(
        ["xwininfo", "-root", "-tree"], env=r.env, capture_output=True, text=True
    ).stdout.split("\n"):
        m = re.match(
            r'\s{5}(0x\w+) (".*?"|\(has no name\)):.*?(\d+)x(\d+)\+-?\d+\+-?\d+\s+\+(-?\d+)\+(-?\d+)',
            l,
        )
        if m:
            o[m[1]] = (m[2].strip('"'), *map(int, m.groups()[2:]))
    return o


def fire(r, code):
    """runs code that may open a modal window, so it does not wait for the answer"""
    f = r.dir + "/res.txt"
    os.path.exists(f) and os.remove(f)
    open(r.dir + "/cmd.tmp", "w").write(code)
    os.rename(r.dir + "/cmd.tmp", r.dir + "/cmd.lua")


def main():
    out = sys.argv[2] if len(sys.argv) > 2 else None
    T = Report("windows " + VAR)
    with installed(0, variant=VAR, ini={"dockheight": 398}, size=(1920, 1080)) as r:
        out = out or r.dir
        os.makedirs(out, exist_ok=True)
        r.close_about()
        r.scene()
        k = Keys(r.d)

        def shot(n, box=None):
            f = f"{out}/{n}.png"
            r.shot(f)
            im = Image.open(f).convert("RGB")
            if box:
                im = im.crop(box)
                im.save(f)
            return im

        def new(base, big=60):
            return {i: g for i, g in tree(r).items() if i not in base and g[1] > big}

        # ---- a menu of the menu bar: File, with its submenu Project templates
        base = tree(r)
        k.click(15, 8)
        g = wait(lambda: new(base, 100), 5)
        T.check("File menu opens", bool(g))
        if g:
            _, w, h, x, y = sorted(g.values(), key=lambda t: -t[2])[0]
            time.sleep(0.3)
            im = shot("menu_file", (x, y, x + w, y + h))
            col = [im.getpixel((5, q)) for q in range(h)]
            T.check("menu: colour", sum(near(c, C["menu_bg"]) for c in col) > h * 0.85, col[:4])
            T.check(
                "menu: frame",
                near(im.getpixel((0, h // 2)), C["menu_hilight"]),
                im.getpixel((0, h // 2)),
            )
            sep = [
                q
                for q in range(2, h - 2)
                if near(im.getpixel((w // 2, q)), C["menu_hilight"], 2)
                and near(im.getpixel((w // 4, q)), C["menu_hilight"], 2)
                and near(im.getpixel((w - 20, q)), C["menu_hilight"], 2)
            ]
            T.check(
                "menu: separators are one line",
                len(sep) >= 5 and all(b - a > 10 for a, b in zip(sep, sep[1:])),
                sep,
            )
            T.check(
                "menu: rows of 19 px (the line itself is up to 1 px off in REAPER)",
                all((b - a - 8 + 1) % 19 <= 2 for a, b in zip(sep, sep[1:])),
                sep,
            )
            bare = lambda q: all(near(im.getpixel((a, q)), C["menu_bg"]) for a in range(20, w - 20))
            T.check(
                "menu: no empty space at the end", not all(bare(q) for q in range(h - 20, h - 2)), h
            )
            edge = [
                max(im.getpixel((a, q)))
                for a in range(w - 14, w - 2)
                for q in range(4, h - 4)
                if im.getpixel((a, q))[:3] != C["menu_bg"]
            ]
            T.check(
                "menu: texts end before the edge",
                sum(c > 200 for c in edge) <= 2 * 30,
                sum(c > 200 for c in edge),
            )
            k.move(x + 60, y + sep[0] + 4 + 19 + 10 if sep else y + 173)
            sub = wait(lambda: len(new(base, 100)) > 1, 4)
            time.sleep(0.3)
            im = shot("menu_sub", (x, y, x + w, y + h))
            sel = [q for q in range(2, h - 2) if near(im.getpixel((5, q)), C["menu_bg_sel"])]
            T.check(
                "menu: selection", 18 <= len(sel) <= 20 and sel[-1] - sel[0] == len(sel) - 1, sel
            )
            T.check("menu: submenu opens", bool(sub))
            if sel:
                arrow = [im.getpixel((a, q)) for a in range(w - 14, w - 2) for q in sel]
                T.check(
                    "menu: arrow of a selected submenu is white",
                    sum(min(c) > 240 for c in arrow) >= 8,
                    sum(min(c) > 240 for c in arrow),
                )
            for _ in range(3):
                k.press("escape")
        k.move(1500, 2)
        T.check("menus are closed", bool(wait(lambda: not new(base, 100), 4)))
        # ---- windows
        greys = [
            C[n]
            for n in (
                "_3dface",
                "button_bg",
                "edit_bg",
                "edit_bg_disabled",
                "listview_bg",
                "listview_hdr_bg",
                "listview_bg_sel",
                "listview_bg_sel_inactive",
                "treeview_bg_sel",
                "combo_bg",
                "scrollbar",
                "_3dhilight",
                "listview_grid",
                "button_hilight",
                "checkbox_bg",
                "menu_bg",
            )
        ]
        for n, a, need in WINDOWS:
            base = tree(r)
            fire(r, f"reaper.Main_OnCommand({a},0) return 1")
            g = wait(lambda: new(base), 6, 0.15)
            if not T.check(n + " opens", bool(g)):
                k.press("escape")
                continue
            time.sleep(0.8)
            name, w, h, x, y = sorted(new(base).values(), key=lambda t: -t[1] * t[2])[0]
            x0, y0 = max(0, x), max(0, y)
            im = shot(re.sub(r"\W", "_", n), (x0, y0, min(1920, x + w), min(1080, y + h)))
            cs = im.getcolors(1 << 24)
            tot = sum(c for c, _ in cs)
            T.check(
                n + ": face, fields and lists have the colours of the look",
                sum(c for c, p in cs if any(near(p, q, 4) for q in greys)) / tot >= need,
                round(sum(c for c, p in cs if any(near(p, q, 4) for q in greys)) / tot, 2),
            )
            T.check(
                n + ": no light areas",
                sum(c for c, p in cs if min(p) > 150) / tot < 0.1,
                round(sum(c for c, p in cs if min(p) > 150) / tot, 3),
            )
            T.check(
                n + ": light texts",
                sum(c for c, p in cs if min(p) > 200) / tot > 0.002,
                round(sum(c for c, p in cs if min(p) > 200) / tot, 4),
            )
            for t in range(5):
                left = new(base)
                if not left:
                    break
                if t == 2 and os.path.exists(r.dir + "/res.txt"):
                    fire(r, f"reaper.Main_OnCommand({a},0) return 1")
                else:
                    for q in left.values():
                        r.xkey("focus:" + q[0][:30])
                        k.press("escape")
                wait(lambda: not new(base), 1.5)
            T.check(n + " closes", not new(base))
            r.xkey("focus:REAPER v7")
            k.move(1500, 2)
        # ---- docker tabs: two windows at the bottom, the chosen tab is lighter and has no blue
        # line of its own colour above the docker
        r.lua("reaper.Main_OnCommand(40251,0) return 1")
        time.sleep(1.2)
        im = shot("docker")
        e = edges(r)[0]
        row = [im.getpixel((x, 1072)) for x in range(e, e + 560)]
        c = [
            (int(q) for q in v.split())
            for v in r.lua(
                'local o={} for _,n in ipairs{"docker_selface","docker_unselface","docker_bg","docker_text","genlist_bg","genlist_fg","genlist_selbg","docker_text_sel"} do local a,b,c=reaper.ColorFromNative(reaper.GetThemeColor(n,0)) o[#o+1]=("%d %d %d"):format(a,b,c) end return table.concat(o,";")'
            ).split(";")
        ]
        c = [tuple(q) for q in c]
        T.check(
            "docker: chosen tab",
            sum(near(p, c[0]) for p in row) > 30,
            (c[0], sum(near(p, c[0]) for p in row)),
        )
        T.check(
            "docker: other tab",
            sum(near(p, c[1]) for p in row) > 20,
            (c[1], sum(near(p, c[1]) for p in row)),
        )
        T.check(
            "docker: tabs are readable",
            B.contrast(c[7], c[0]) >= 4.5 and B.contrast(c[3], c[1]) >= 4.5,
            c[:4],
        )
        T.check(
            "lists of the theme are readable",
            B.contrast(c[5], c[4]) >= 4.5 and B.contrast(c[5], c[6]) >= 4.5,
            c[4:7],
        )
        T.check(
            "lists look the same in REAPER and in its dialogs",
            near(c[4], C["listview_bg"], 4) and near(c[6], C["listview_bg_sel"], 4),
            (c[4], C["listview_bg"], c[6], C["listview_bg_sel"]),
        )
    return T.end()


if __name__ == "__main__":
    sys.exit(main())
