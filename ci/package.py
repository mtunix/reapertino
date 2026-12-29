#!/usr/bin/env python3
"""The finished package for people who do not want to build.

  python3 ci/package.py VERSION      -> package/reapertino-VERSION.zip

It holds what git knows (the source, as the licence asks), without the tests, plus dist/. Then a
trial: the installer from the package, without Pillow, into an empty folder and out again.
"""

import os
import re
import subprocess
import sys
import tempfile
import zipfile

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
# nobody needs these for installing or building
LEFT_OUT = ("tests/", "lab/", "ci/", ".github/")


def files_of_package():
    listing = subprocess.run(["git", "ls-files", "-z"], capture_output=True, text=True, check=True)
    files = [name for name in listing.stdout.split("\0") if name and not name.startswith(LEFT_OUT)]
    built = []
    for folder, _, names in os.walk("dist"):
        built += [os.path.join(folder, name).replace(os.sep, "/") for name in names]
    return files + sorted(built)


def pack(files, name, path):
    """name: the folder in the zip file"""
    os.makedirs("package", exist_ok=True)
    with zipfile.ZipFile(path, "w", zipfile.ZIP_DEFLATED, compresslevel=9) as package:
        for file in files:
            package.write(file, f"{name}/{file}")


def try_out(path, name):
    with tempfile.TemporaryDirectory() as folder:
        with zipfile.ZipFile(path) as package:
            package.extractall(folder)
        resource = folder + "/REAPER"
        os.mkdir(resource)
        with open(resource + "/reaper.ini", "w") as f:
            f.write("[REAPER]\nundomaxmem=0\n")
        with open(folder + "/PIL.py", "w") as f:
            f.write('raise ImportError("the installer must not need Pillow")')
        for arguments in (
            ["install", "--variant", "dark13"],
            ["install", "--variant", "classic"],
            ["install", "--logic", "12.3"],
            ["uninstall"],
        ):
            installer = [sys.executable, "-B", f"{folder}/{name}/install.py"]
            result = subprocess.run(
                [*installer, *arguments, "--resource", resource],
                capture_output=True,
                text=True,
                env=dict(os.environ, PYTHONPATH=folder),
            )
            if result.returncode or "skipped" in result.stdout:
                sys.exit(result.stdout + result.stderr)
            if arguments[0] == "install" and not os.listdir(resource + "/ColorThemes"):
                sys.exit("no theme was installed")


def main(version):
    os.chdir(ROOT)
    if not re.fullmatch(r"[\w.-]+", version):
        sys.exit("a version like v1.0")
    if not os.path.isdir("dist/ColorThemes"):
        sys.exit("run build.py first")
    name = f"reapertino-{version}"
    path = f"package/{name}.zip"
    files = files_of_package()
    pack(files, name, path)
    try_out(path, name)
    size = os.path.getsize(path) // 1024
    print(path, size, "KB,", len(files), "files, installs and uninstalls")


if __name__ == "__main__":
    main(sys.argv[1])
