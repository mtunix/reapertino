#!/usr/bin/env python3
"""Builds everything that install.py needs into dist/:

  python3 build.py             about 2 minutes
  python3 build.py --fast      the theme for 100 % screens only

Needs Python 3.11 and Pillow, but not REAPER.
"""

import importlib.util
import os
import subprocess
import sys
import time

ROOT = os.path.dirname(os.path.abspath(__file__))

# One row after the other. The builders in one row do not need each other and run at the same time.
# Each entry is a folder whose build.py is started, and what it is told
ROWS = [
    [["keymap"]],
    [["menus"], ["panels"], ["swell"], ["trackicons"]],
    [["theme", "classic"], ["theme", "dark13"]],
]


def remove_old_names():
    """Files built before the project had its name: they would be installed too"""
    for folder, _, files in os.walk(ROOT + "/dist", topdown=False):
        is_old_folder = os.path.basename(folder) == "Logic"
        for name in files:
            if is_old_folder or name.startswith(("logic_", "Logic")):
                os.remove(os.path.join(folder, name))
        if is_old_folder:
            os.rmdir(folder)


def start(builder, *arguments):
    return subprocess.Popen(
        [sys.executable, f"{ROOT}/{builder}/build.py", *arguments],
        stdout=subprocess.PIPE,
        stderr=subprocess.STDOUT,
        text=True,
    )


def run_row(row):
    """Starts all builders of a row and waits for them. The first that fails ends everything"""
    jobs = [(entry, start(*entry)) for entry in row]
    for entry, process in jobs:
        output = process.communicate()[0].strip()
        if process.returncode:
            for _, other in jobs:
                if other.poll() is None:
                    other.kill()
            sys.exit(f"{entry[0]}/build.py failed:\n{output}")
        print(f"{' '.join(entry[:2]):16} done", flush=True)


def main():
    if sys.version_info < (3, 11):
        sys.exit("Python 3.11 or newer is needed.")
    if not importlib.util.find_spec("PIL"):
        sys.exit("Pillow is missing: sudo apt install python3-pil, or pip install pillow")
    began = time.time()
    remove_old_names()
    options = sys.argv[1:]  # for the theme only
    for row in ROWS:
        run_row([entry + options if entry[0] == "theme" else entry for entry in row])
    print(
        f"Ready after {time.time() - began:.0f} s. "
        "Now close REAPER and run: python3 install.py install --variant dark13"
    )


if __name__ == "__main__":
    main()
