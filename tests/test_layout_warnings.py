#!/usr/bin/env python3
"""What REAPER says about the layout of the theme:  python3 tests/test_layout_warnings.py classic|dark13

REAPER writes its warnings (switched on by "warnings all" in theme/rtconfig/1-settings.txt) into a window, but only when the
theme is unpacked. So nobody sees them who only builds and installs the theme. The numbers in a warning are lines of the
joined rtconfig.txt: first the layout, then each macro on the way to the mistake."""

from common import *
import io, subprocess, zipfile

sys.path.insert(0, ROOT)
import install

CONSOLE = "ReaScript console output"
NAMES = {"classic": "ReaPertinoClassic", "dark13": "ReaPertinoDark13"}


def unpack(reaper, name, alone=False):
    """returns the path of the .ReaperTheme file. alone: the theme for people without the installer"""
    folder = reaper.lua("return reaper.GetResourcePath()") + "/ColorThemes"
    os.makedirs(folder, exist_ok=True)
    theme = install.source(f"dist/ColorThemes/{name}.ReaperThemeZip", alone=alone)
    with zipfile.ZipFile(io.BytesIO(theme)) as z:
        z.extractall(folder)
    return f"{folder}/{name}.ReaperTheme"


def console_text(reaper):
    """the lines in REAPER's console window, None when it is not open"""
    if CONSOLE not in reaper.windows():
        return None
    reaper.xkey("focus:" + CONSOLE, "click:200,100", "ctrl+a", "ctrl+c")
    time.sleep(0.5)
    command = ["xclip", "-selection", "clipboard", "-o"]
    copied = subprocess.run(command, env=reaper.env, capture_output=True, text=True, timeout=10)
    return copied.stdout.splitlines()


def main(look):
    report = Report("layout warnings " + look)
    with lab() as reaper:
        reaper.close_about()
        for alone in (True, False):
            theme = unpack(reaper, NAMES[look], alone)
            open_theme = f"reaper.OpenColorThemeFile([[{theme}]])"
            reaper.lua(open_theme)
            time.sleep(2)
            warnings = console_text(reaper)
            what = "REAPER has no warning" + (" about the theme alone" if alone else "")
            report.check(what, warnings is None, "\n".join(warnings or [])[:6000])

        # Without this nobody would notice when REAPER stops to show warnings here
        layout = os.path.splitext(theme)[0] + "/rtconfig.txt"
        with open(layout, "a") as f:
            f.write("\nfront tcp.no_such_element\n")
        reaper.lua(open_theme)
        report.until("a mistake gives a warning", lambda: CONSOLE in reaper.windows())
    return report.end()


if __name__ == "__main__":
    sys.exit(main(sys.argv[1]))
