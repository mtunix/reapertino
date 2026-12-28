#!/usr/bin/env python3
"""Makes the pictures and the data of the website out of the raw pictures:  python3 lab/pictures.py RAW && python3 site/make.py RAW
Needs magick and ffmpeg. site/data.js comes from KEYS.md and from the real table of track names, so the page cannot promise a key that does not exist."""

import json, os, re, subprocess, sys

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(HERE)
IMG = HERE + "/img/"
LOW = "3369x745+471+1344"  # the panel at the bottom
RIGHT = "599x1950+3241+170"  # the panel at the right
# name: raw picture, part of it, widths
PICTURES = {
    "hero": ("hero", None, (2560, 1280)),
    "stock": ("stock", None, (2560, 1280)),
    "dark": ("hero", None, (2560, 1280)),
    "classic": ("classic", None, (2560, 1280)),
    "steps": ("steps", LOW, (2400, 1200)),
    "flex": ("flex", LOW, (2400, 1200)),
    "smart": ("smart", LOW, (2400, 1200)),
    "piano": ("piano", LOW, (2400, 1200)),
    "mixer": ("hero", "2330x590+471+1532", (2330, 1165)),
    "library": ("library", RIGHT, (599,)),
    "loops": ("loops", RIGHT, (599,)),
    "lists": ("lists", RIGHT, (599,)),
    "inspector": ("smart", "466x1950+0+170", (466,)),
    "newtracks": ("newtracks", "1276x746+1282+673", (1284,)),
}


def run(*a):
    subprocess.run(a, check=True)


def pictures(raw):
    for n, (f, crop, sizes) in PICTURES.items():
        # the same file as hero
        if n == "dark":
            continue
        for w in sizes:
            run(
                "magick",
                f"{raw}/{f}.png",
                *(["-crop", crop, "+repage"] if crop else []),
                "-resize",
                f"{w}x",
                "-quality",
                "84",
                "-define",
                "webp:method=6",
                "-define",
                "webp:use-sharp-yuv=1",
                f"{IMG}{n}{'' if w == sizes[0] else '-s'}.webp",
            )


def films(raw):
    for n, crop in (("hero", "scale=1920:-2"), ("steps", "crop=3368:744:471:1344,scale=1680:-2")):
        q = [
            "ffmpeg",
            "-y",
            "-loglevel",
            "error",
            "-i",
            f"{raw}/{n}.mkv",
            "-an",
            "-vf",
            crop + ":flags=lanczos,fps=30",
        ]
        run(
            *q,
            "-c:v",
            "libsvtav1",
            "-crf",
            "34",
            "-preset",
            "4",
            "-pix_fmt",
            "yuv420p10le",
            "-g",
            "300",
            f"{IMG}{n}.webm",
        )
        run(
            *q,
            "-c:v",
            "libx264",
            "-crf",
            "24",
            "-preset",
            "veryslow",
            "-pix_fmt",
            "yuv420p",
            "-movflags",
            "+faststart",
            f"{IMG}{n}.mp4",
        )


def icons(names):
    d = ROOT + "/dist/track_icons/ReaPertino/"
    run(
        "magick",
        "montage",
        *[d + n + ".png" for n in names],
        "-background",
        "none",
        "-tile",
        "8x",
        "-geometry",
        "96x96+0+0",
        "-quality",
        "90",
        IMG + "icons.webp",
    )


def words():
    """the table of reapertino_track_names.lua, for the field where one can type a name"""
    t = open(ROOT + "/scripts/reapertino_track_names.lua", encoding="utf-8").read()
    o = {}
    for v in ("EFFECTS", "WORDS", "WEAK"):
        o[v] = re.findall(
            r'^\s*\{\s*"(\w+)",\s*"([^"]*)",?\s*\}', t.split(f"local {v} = {{")[1].split("\n}")[0], re.M
        ) + (
            re.findall(r'\{\s*"(\w+)",\s*"([^"]*)",?\s*\}', t.split(f"local {v} = {{")[1].split("\n}")[0])
            if v == "WEAK"
            else []
        )
    s = re.findall(r'\{\s*"(\w+)",\s*"([^"]*)",?\s*\}', t.split("M.SYMBOLS = {")[1].split("\n}")[0])
    g = lambda n: [x.strip() for x in re.search(rf'local {n} = "([^"]*)"', t)[1].split(",")]
    return (
        s,
        [[list(x) for x in dict.fromkeys(o[v])] for v in ("EFFECTS", "WORDS", "WEAK")],
        g("GLUE"),
        g("ENDINGS"),
    )


def keys():
    """one key of Dark 13 each: plain, with Command, with Shift; what the main window does"""
    t = open(ROOT + "/KEYS.md", encoding="utf-8").read()
    t = t.split("## Play and record")[1].split("## Piano roll")[0]
    o = {"": {}, "Ctrl": {}, "Shift": {}}
    for k, f in re.findall(r"^\| (.+?) \| (.+?) \|", t, re.M):
        m = re.fullmatch(r"(?:(Ctrl|Shift)\+)?([A-Z,.;/\'0-9]|Space|Enter)", k)
        # pitch is not in it
        if m and "*(Classic)*" not in f:
            o[m[1] or ""].setdefault(
                m[2], re.sub(r"\s*\*\(.*?\)\*", "", f).replace("Flex Pitch/Time", "Flex")
            )
    return o


def data():
    s, w, glue, ends = words()
    icons([k for k, _ in s])
    open(HERE + "/data.js", "w", encoding="utf-8").write(
        "// Written by site/make.py, do not edit.\nconst SYMBOLS="
        + json.dumps(s, ensure_ascii=False)
        + ",\nRULES="
        + json.dumps(w, ensure_ascii=False)
        + ",\nGLUE="
        + json.dumps(glue, ensure_ascii=False)
        + ",\nENDINGS="
        + json.dumps(ends, ensure_ascii=False)
        + ",\nKEYS="
        + json.dumps(keys(), ensure_ascii=False, separators=(",", ":")).replace("},", "},\n")
        + "\n"
    )


if __name__ == "__main__":
    os.makedirs(IMG, exist_ok=True)
    data()
    if len(sys.argv) > 1:
        pictures(sys.argv[1])
        films(sys.argv[1])
