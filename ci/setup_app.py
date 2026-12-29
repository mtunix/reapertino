#!/usr/bin/env python3
"""The setup window as a program that needs no Python, for the system it runs on.

  python3 ci/setup_app.py VERSION      -> package/ReaPertino-Setup-...

Needs dist/ (build.py), Pillow and PyInstaller. At the end the program installs the theme into an
empty folder and out again, and shows its window.
"""

import os
import platform
import re
import shutil
import subprocess
import sys
import tempfile
import time

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
APP = "ReaPertino Setup"
MAC_IDENTIFIER = "io.github.mtunix.reapertino.setup"
MAC = sys.platform == "darwin"
WINDOWS = sys.platform == "win32"

# What the program brings along: (in this project, the folder in the program). PyInstaller finds the
# Python files by itself: setup/*.py, install.py and installer/
DATA = [
    ("dist", "dist"),
    ("scripts", "scripts"),
    ("effects", "effects"),
    ("menus/reapertino_control_bar_state.lua", "menus"),
    ("setup/icon.png", "setup"),
    *(
        (f"setup/{look}-{kind}{size}.png", "setup")
        for look in ("dark13", "classic")
        for kind in ("all", "panels", "look")
        for size in ("", "@75", "@150", "@200")
    ),
    ("LICENSE", "."),
    ("NOTICE.md", "."),
]

WINDOW_OPENS_WITHIN = 60  # seconds


def package_name():
    if WINDOWS:
        return "ReaPertino-Setup-Windows.exe"
    if MAC:
        processor = "AppleSilicon" if platform.machine() == "arm64" else "Intel"
        return f"ReaPertino-Setup-Mac-{processor}.zip"
    return f"ReaPertino-Setup-Linux-{platform.machine()}"


# ---------------- Building it ----------------


def pack(folder, number):
    """makes the program with PyInstaller; returns its path without .exe or .app"""
    version_file = folder + "/version.txt"
    with open(version_file, "w") as f:
        f.write(number)
    command = [sys.executable, "-m", "PyInstaller", "--noconfirm", "--clean", "--windowed"]
    command += ["--log-level", "WARN"]
    command += ["--name", APP]
    command += ["--icon", ROOT + "/setup/icon.png"]
    command += ["--paths", ROOT]
    command += ["--distpath", folder + "/out"]
    command += ["--workpath", folder + "/work"]
    command += ["--specpath", folder]
    command += ["--exclude-module", "PIL"]
    # a real app, a single file would unpack itself at each start
    if MAC:
        command += ["--osx-bundle-identifier", MAC_IDENTIFIER]
    else:
        command += ["--onefile"]
    for path, target in DATA:
        command += ["--add-data", f"{ROOT}/{path}{os.pathsep}{target}"]
    command += ["--add-data", f"{version_file}{os.pathsep}setup"]
    subprocess.run([*command, ROOT + "/setup/window.py"], check=True)
    return f"{folder}/out/{APP}"


def finish_on_mac(app, number, out, folder):
    """writes the version into the app, signs it and puts it into a zip file. Returns the program as
    the user gets it: out of that file again"""
    settings = app + "/Contents/Info.plist"
    digits = re.match(r"[\d.]*", number)[0] or "0"
    for key in ("CFBundleShortVersionString", "CFBundleVersion"):
        subprocess.run(["plutil", "-replace", key, "-string", digits, settings], check=True)
    subprocess.run(["codesign", "--force", "--deep", "--sign", "-", app], check=True)
    subprocess.run(["codesign", "--verify", "--deep", "--strict", app], check=True)
    subprocess.run(["ditto", "-c", "-k", "--keepParent", app, out], check=True)
    subprocess.run(["ditto", "-x", "-k", out, folder + "/again"], check=True)
    return f"{folder}/again/{APP}.app/Contents/MacOS/{APP}"


# ---------------- Trying it out ----------------


def try_installing(program, folder, number, out):
    """setup/window.py --check does the work"""
    result_file = folder + "/check.txt"
    process = subprocess.run([os.path.abspath(program), "--check", result_file], timeout=300)
    said = "it wrote nothing"
    if os.path.exists(result_file):
        with open(result_file, encoding="utf-8") as f:
            said = f.read()
    print(said)
    if process.returncode or not said.endswith("OK\n") or f"version {number}" not in said:
        sys.exit(f"{out} does not work ({process.returncode})")


def try_opening(program, folder):
    """opens it as setup/reapertino_setup.lua does, waits for the sign that the window is there, and
    takes a picture of the screen: shots/setup-..."""
    from PIL import ImageGrab

    resource = folder + "/REAPER settings"
    os.mkdir(resource)
    with open(resource + "/reaper.ini", "w") as f:
        f.write("[REAPER]\nundomaxmem=0\n")
    ready = resource + "/ready.txt"
    process = start(program, ["--resource", resource, "--ready", ready])
    try:
        end = time.time() + WINDOW_OPENS_WITHIN
        while not os.path.exists(ready):
            if time.time() > end:
                sys.exit("the window does not open")
            time.sleep(0.2)
        time.sleep(1.5)
        os.makedirs("shots", exist_ok=True)
        ImageGrab.grab().save(f"shots/setup-{sys.platform}-{platform.machine()}.png")
        print("the window opens")
    finally:
        stop(process, resource)


def start(program, arguments):
    """returns the process, None on a Mac"""
    if MAC:
        app = program.split(".app/")[0] + ".app"
        subprocess.run(["/usr/bin/open", "-n", app, "--args", *arguments], check=True)
        return None
    return subprocess.Popen([os.path.abspath(program), *arguments])


def stop(process, resource):
    """resource: a word of its command line, to find it on a Mac"""
    if WINDOWS:
        # the packed program is two processes, one waits for the other
        command = ["taskkill", "/F", "/T", "/PID", str(process.pid)]
        subprocess.run(command, stdout=subprocess.DEVNULL)
    elif process:
        process.terminate()
        process.wait(20)
    else:
        subprocess.run(["pkill", "-f", resource])
    time.sleep(1)


def main(version):
    os.chdir(ROOT)
    if not os.path.isdir("dist/ColorThemes"):
        sys.exit("run build.py first")
    number = version.removeprefix("v")
    os.makedirs("package", exist_ok=True)
    out = "package/" + package_name()
    with tempfile.TemporaryDirectory() as folder:
        program = pack(folder, number)
        if MAC:
            program = finish_on_mac(program + ".app", number, out, folder)
        else:
            shutil.copy(program + (".exe" if WINDOWS else ""), out)
            program = out
        try_installing(program, folder, number, out)
        try_opening(program, folder)
    print(out, os.path.getsize(out) // 1024, "KB")


if __name__ == "__main__":
    main(sys.argv[1])
