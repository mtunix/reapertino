#!/usr/bin/env python3
"""ReaPack: how people get ReaPertino from inside REAPER and hear about new versions.

  python3 ci/reapack.py themes                       -> package/reapack-look-...
      the look alone for each system, goes into the release
  python3 ci/reapack.py index RELEASES.json OUT.xml
      the list that ReaPack reads: https://mtunix.github.io/reapertino/index.xml

The index is made from the releases at GitHub alone (gh api --paginate --slurp
repos/mtunix/reapertino/releases), nobody edits it by hand. Its format:
https://github.com/cfillion/reapack/wiki/Index-Format
"""

import json
import os
import re
import sys
import xml.etree.ElementTree as ElementTree

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
REPO = "https://github.com/mtunix/reapertino"
SOURCE = "https://raw.githubusercontent.com/mtunix/reapertino"
SITE = "https://mtunix.github.io/reapertino/"
# These are folder names on the user's disk, so they stay
INDEX = "mtunix"
CATEGORY = "ReaPertino"
# (system as ReaPack calls it, file of the release, its name on the user's disk). The names on the
# disk stand in setup/reapertino_setup.lua too
SETUP = [
    ("windows", "ReaPertino-Setup-Windows.exe", "ReaPertino Setup.exe"),
    ("darwin-arm64", "ReaPertino-Setup-Mac-AppleSilicon.zip", "ReaPertino Setup.zip"),
    ("darwin64", "ReaPertino-Setup-Mac-Intel.zip", "ReaPertino Setup.zip"),
    ("linux64", "ReaPertino-Setup-Linux-x86_64", "ReaPertino Setup"),
]
# system as ReaPack calls it -> as Python calls it
SYSTEMS = {"windows": "win32", "darwin": "darwin", "linux": "linux"}
# look -> the name of its theme file on the user's disk
LOOKS = {
    "Dark13": "ReaPertino Look Dark 13.ReaperThemeZip",
    "Classic": "ReaPertino Look Classic.ReaperThemeZip",
}
# (name, type, title, text about it)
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

After installing choose it in Options > Themes. The place of the control bar and the order of the mixer are settings of REAPER, so they stay as you have them. The control bar has only the buttons that REAPER can do itself: Library, Inspector, Smart Controls and the other panels need scripts.

Would you like to have them and keep your own keys? Install the other package, run ReaPertino Setup and choose "Look and panels". Then you do not need this one.""",
    ),
]


def theme(look, system):
    """a theme file of the release"""
    return f"reapack-look-{look}-{system}.ReaperThemeZip"


def themes():
    """install.py knows what is different on each system"""
    sys.path.insert(0, ROOT)
    import install

    this_system = sys.platform
    os.makedirs(ROOT + "/package", exist_ok=True)
    try:
        for system, name_in_python in SYSTEMS.items():
            sys.platform = name_in_python
            for look in LOOKS:
                file = f"dist/ColorThemes/ReaPertino{look}.ReaperThemeZip"
                content = install.source(file, alone=True)
                with open(f"{ROOT}/package/{theme(look, system)}", "wb") as f:
                    f.write(content)
    finally:
        sys.platform = this_system
    print(len(SYSTEMS) * len(LOOKS), "theme files in package/")


# ---------------- The index ----------------


def rtf(text):
    """ReaPack shows descriptions in this format"""
    escaped = re.sub(r"([\\{}])", r"\\\1", text).replace("\n", "\\line\n")
    return r"{\rtf1\ansi\deff0{\fonttbl{\f0 \fswiss Helvetica;}}\f0 " + escaped + "}"


def words(notes):
    """the text of a release (Markdown) as plain text"""
    text = notes.replace("\r", "")
    text = re.sub(r"!\[[^\]]*\]\([^)]*\)", "", text)  # pictures
    text = re.sub(r"\[([^\]]*)\]\([^)]*\)", r"\1", text)  # links
    text = re.sub(r"(?m)^#+ |\*\*|`", "", text)
    return re.sub(r"\n{3,}", "\n\n", text).strip()


def usable(releases):
    """[(number, release, {name: file})] of those that hold everything, oldest first"""
    needed = [file for _, file, _ in SETUP]
    needed += [theme(look, system) for system in SYSTEMS for look in LOOKS]
    result = []
    for release in releases:
        tag = release["tag_name"]
        if release["draft"] or not re.fullmatch(r"v\d+(\.\d+)*", tag):
            continue
        files = {file["name"]: file for file in release["assets"]}
        missing = [name for name in needed if name not in files]
        if missing:
            print(f"{tag} is left out, it has no {missing[0]}", file=sys.stderr)
            continue
        number = tuple(map(int, tag[1:].split(".")))
        result.append((number, release, files))
    return sorted(result, key=lambda entry: entry[0])


def add(parent, tag, text=None, **attributes):
    element = ElementTree.SubElement(parent, tag, **attributes)
    element.text = text
    return element


def add_package(category, package, releases):
    name, kind, title, about = package
    element = add(category, "reapack", name=name, type=kind, desc=title)
    metadata = add(element, "metadata")
    add(metadata, "description", rtf(about))
    add(metadata, "link", "Website", rel="website", href=SITE)
    add(metadata, "link", "GitHub", rel="website", href=REPO)
    add(metadata, "link", "Screenshot", rel="screenshot", href=SITE + "img/hero.webp")
    add(metadata, "link", "Ko-fi", rel="donation", href="https://ko-fi.com/mtunix")
    for number, release, files in releases:
        add_version(element, kind, number, release, files)


def add_version(package, kind, number, release, files):
    version = add(
        package,
        "version",
        name=".".join(map(str, number)),
        author="mtunix",
        time=release["published_at"],
    )
    add(version, "changelog", words(release["body"] or ""))

    # No hash: ReaPack 1.2.6 cannot check one with OpenSSL 3 and then installs nothing on Linux
    if kind == "script":
        script = f"{SOURCE}/{release['tag_name']}/setup/reapertino_setup.lua"
        add(version, "source", script, main="main")
        for system, asset, name in SETUP:
            address = files[asset]["browser_download_url"]
            add(version, "source", address, platform=system, file=name)
    else:
        for system in SYSTEMS:
            for look, name in LOOKS.items():
                address = files[theme(look, system)]["browser_download_url"]
                add(version, "source", address, platform=system, file=name)


def index(releases):
    """(the root element, the number of versions). releases: as GitHub lists them"""
    root = ElementTree.Element("index", version="1", name=INDEX)
    category = add(root, "category", name=CATEGORY)
    complete = usable(releases)
    if complete:
        for package in PACKAGES:
            add_package(category, package, complete)
    metadata = add(root, "metadata")
    add(metadata, "description", rtf("Packages for REAPER by mtunix."))
    add(metadata, "link", "ReaPertino", rel="website", href=SITE)
    ElementTree.indent(root, " ")
    return root, len(complete)


def write_index(releases_file, out):
    with open(releases_file, encoding="utf-8") as f:
        releases = json.load(f)
    # --slurp: a list of pages
    if releases and isinstance(releases[0], list):
        releases = [release for page in releases for release in page]
    root, count = index(releases)
    ElementTree.ElementTree(root).write(out, encoding="utf-8", xml_declaration=True)
    print(out, "with", count, "versions")


def main(arguments):
    if arguments == ["themes"]:
        themes()
    elif len(arguments) == 3 and arguments[0] == "index":
        write_index(arguments[1], arguments[2])
    else:
        sys.exit(__doc__)


if __name__ == "__main__":
    main(sys.argv[1:])
