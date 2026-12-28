#!/usr/bin/env python3
"""ReaPack: how people get ReaPertino from inside REAPER and hear about new versions.

  python3 ci/reapack.py themes                       -> package/reapack-look-...      the look alone for each system, goes into the release
  python3 ci/reapack.py index RELEASES.json OUT.xml   the list that ReaPack reads: https://mtunix.github.io/reapertino/index.xml

The index is made from the releases at GitHub alone (gh api --paginate --slurp repos/mtunix/reapertino/releases), nobody edits it by hand.
Format: https://github.com/cfillion/reapack/wiki/Index-Format. The name of the index and of the category are folder names on the user's disk, so they stay."""

import json, os, re, sys
import xml.etree.ElementTree as E

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
REPO = "https://github.com/mtunix/reapertino"
SITE = "https://mtunix.github.io/reapertino/"
INDEX, CATEGORY = "mtunix", "ReaPertino"
SETUP = [
    ("windows", "ReaPertino-Setup-Windows.exe", "ReaPertino Setup.exe"),
    ("darwin-arm64", "ReaPertino-Setup-Mac-AppleSilicon.zip", "ReaPertino Setup.zip"),
    ("darwin64", "ReaPertino-Setup-Mac-Intel.zip", "ReaPertino Setup.zip"),
    ("linux64", "ReaPertino-Setup-Linux-x86_64", "ReaPertino Setup"),
]
SYSTEMS = {"windows": "win32", "darwin": "darwin", "linux": "linux"}
LOOKS = {
    "Dark13": "ReaPertino Look Dark 13.ReaperThemeZip",
    "Classic": "ReaPertino Look Classic.ReaperThemeZip",
}
theme = lambda look, system: f"reapack-look-{look}-{system}.ReaperThemeZip"
PACKAGES = [
    (
        "ReaPertino Setup.lua",
        "script",
        "ReaPertino: look, keys and panels in the style of Logic Pro",
        """ReaPertino makes REAPER look and work in the style of Logic Pro: the look, about 365 key commands and seven panels.

After this package is installed, open Actions > Show action list, search for "ReaPertino Setup" and run it. A window opens where you choose the look. REAPER is closed for the installation.

After an update of this package, run "ReaPertino Setup" again to bring the new version into REAPER.

To remove ReaPertino, run "ReaPertino Setup" and press "Remove ReaPertino" BEFORE you uninstall this package. The package is only the setup.""",
    ),
    (
        "ReaPertino Look",
        "theme",
        "ReaPertino Look: only the colours and graphics, no keys and no panels",
        """Only the theme files, for people who want to keep their keys, menus and settings.

After installing choose it in Options > Themes. Colours of regions, the place of the control bar and the order of the mixer are settings of REAPER, so they stay as you have them. You do not need this package if you use ReaPertino Setup.""",
    ),
]


def themes():
    sys.path.insert(0, ROOT)
    import install as I

    was = sys.platform
    os.makedirs(ROOT + "/package", exist_ok=True)
    try:
        for system, sys.platform in SYSTEMS.items():
            for look in LOOKS:
                with open(f"{ROOT}/package/{theme(look, system)}", "wb") as f:
                    f.write(I.source(f"dist/ColorThemes/ReaPertino{look}.ReaperThemeZip"))
    finally:
        sys.platform = was
    print(len(SYSTEMS) * len(LOOKS), "theme files in package/")


def rtf(t):
    return (
        "{\\rtf1\\ansi\\deff0{\\fonttbl{\\f0 \\fswiss Helvetica;}}\\f0 "
        + re.sub(r"([\\{}])", r"\\\1", t).replace("\n", "\\line\n")
        + "}"
    )


def words(notes):
    """the text of a release as plain text"""
    t = re.sub(r"!\[[^\]]*\]\([^)]*\)", "", notes.replace("\r", ""))
    t = re.sub(r"\[([^\]]*)\]\([^)]*\)", r"\1", t)
    return re.sub(r"\n{3,}", "\n\n", re.sub(r"(?m)^#+ |\*\*|`", "", t)).strip()


def index(releases):
    root = E.Element("index", version="1", name=INDEX)
    cat = E.SubElement(root, "category", name=CATEGORY)
    l = []
    for r in releases:
        files = {a["name"]: a for a in r["assets"]}
        need = [f for _, f, _ in SETUP] + [theme(k, s) for s in SYSTEMS for k in LOOKS]
        if r["draft"] or not re.fullmatch(r"v\d+(\.\d+)*", r["tag_name"]):
            continue
        if miss := [f for f in need if f not in files]:
            print(f"{r['tag_name']} is left out, it has no {miss[0]}", file=sys.stderr)
            continue
        l.append((tuple(map(int, r["tag_name"][1:].split("."))), r, files))
    for name, kind, desc, about in PACKAGES:
        if not l:
            break
        p = E.SubElement(cat, "reapack", name=name, type=kind, desc=desc)
        m = E.SubElement(p, "metadata")
        E.SubElement(m, "description").text = rtf(about)
        for rel, href, t in (
            ("website", SITE, "Website"),
            ("website", REPO, "GitHub"),
            ("screenshot", SITE + "img/hero.webp", "Screenshot"),
            ("donation", "https://ko-fi.com/mtunix", "Ko-fi"),
        ):
            E.SubElement(m, "link", rel=rel, href=href).text = t
        for number, r, files in sorted(l, key=lambda x: x[0]):
            v = E.SubElement(
                p,
                "version",
                name=".".join(map(str, number)),
                author="mtunix",
                time=r["published_at"],
            )
            E.SubElement(v, "changelog").text = words(r["body"] or "")

            # no hash: ReaPack 1.2.6 cannot check one with OpenSSL 3 and then installs nothing on
            # Linux
            def source(asset, **k):
                E.SubElement(v, "source", **k).text = files[asset]["browser_download_url"]

            if kind == "script":
                E.SubElement(
                    v, "source", main="main"
                ).text = f"https://raw.githubusercontent.com/mtunix/reapertino/{r['tag_name']}/setup/reapertino_setup.lua"
                for system, asset, file in SETUP:
                    source(asset, platform=system, file=file)
            else:
                for system in SYSTEMS:
                    for look, file in LOOKS.items():
                        source(theme(look, system), platform=system, file=file)
    m = E.SubElement(root, "metadata")
    E.SubElement(m, "description").text = rtf("Packages for REAPER by mtunix.")
    E.SubElement(m, "link", rel="website", href=SITE).text = "ReaPertino"
    E.indent(root, " ")
    return root, len(l)


def main(a):
    if a == ["themes"]:
        return themes()
    if len(a) != 3 or a[0] != "index":
        sys.exit(__doc__)
    with open(a[1], encoding="utf-8") as f:
        r = json.load(f)
    # --slurp: a list of pages
    if r and isinstance(r[0], list):
        r = [x for p in r for x in p]
    root, n = index(r)
    E.ElementTree(root).write(a[2], encoding="utf-8", xml_declaration=True)
    print(a[2], "with", n, "versions")


if __name__ == "__main__":
    main(sys.argv[1:])
