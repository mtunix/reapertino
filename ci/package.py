#!/usr/bin/env python3
"""The finished package for people who do not want to build:  python3 ci/package.py VERSION      -> package/reapertino-VERSION.zip
What git knows (the source, as the licence asks), without the tests, plus dist/. Then a trial: the installer from the package, without Pillow, into an empty folder and out again."""

import os, re, subprocess, sys, tempfile, zipfile

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
os.chdir(ROOT)


def main(version):
    if not re.fullmatch(r"[\w.-]+", version):
        sys.exit("a version like v1.0")
    if not os.path.isdir("dist/ColorThemes"):
        sys.exit("run build.py first")
    name = f"reapertino-{version}"
    files = subprocess.run(
        ["git", "ls-files", "-z"], capture_output=True, text=True, check=True
    ).stdout.split("\0")[:-1]
    files = [f for f in files if not f.startswith(("tests/", "lab/", "ci/", ".github/"))] + sorted(
        os.path.join(d, f).replace(os.sep, "/") for d, _, fs in os.walk("dist") for f in fs
    )
    os.makedirs("package", exist_ok=True)
    out = f"package/{name}.zip"
    with zipfile.ZipFile(out, "w", zipfile.ZIP_DEFLATED, compresslevel=9) as z:
        for f in files:
            z.write(f, f"{name}/{f}")
    with tempfile.TemporaryDirectory() as t:
        zipfile.ZipFile(out).extractall(t)
        res = t + "/REAPER"
        os.mkdir(res)
        open(res + "/reaper.ini", "w").write("[REAPER]\nundomaxmem=0\n")
        open(t + "/PIL.py", "w").write('raise ImportError("the installer must not need Pillow")')
        for c in (
            ["install", "--variant", "dark13"],
            ["install", "--variant", "classic"],
            ["uninstall"],
        ):
            p = subprocess.run(
                [sys.executable, "-B", f"{t}/{name}/install.py", *c, "--resource", res],
                capture_output=True,
                text=True,
                env=dict(os.environ, PYTHONPATH=t),
            )
            if p.returncode or "skipped" in p.stdout:
                sys.exit(p.stdout + p.stderr)
            if c[0] == "install" and not os.listdir(res + "/ColorThemes"):
                sys.exit("no theme was installed")
    print(out, os.path.getsize(out) // 1024, "KB,", len(files), "files, installs and uninstalls")


if __name__ == "__main__":
    main(sys.argv[1])
