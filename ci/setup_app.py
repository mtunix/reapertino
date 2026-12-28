#!/usr/bin/env python3
"""The setup window as a program that needs no Python:  python3 ci/setup_app.py VERSION      -> package/ReaPertino-Setup-...
For the system it runs on. Needs dist/ (build.py), Pillow and PyInstaller. At the end the program installs the theme into an empty folder and out again."""

import os, platform, re, shutil, subprocess, sys, tempfile, time

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
os.chdir(ROOT)
APP = "ReaPertino Setup"


def name():
    if sys.platform == "win32":
        return "ReaPertino-Setup-Windows.exe"
    if sys.platform == "darwin":
        return f"ReaPertino-Setup-Mac-{'AppleSilicon' if platform.machine() == 'arm64' else 'Intel'}.zip"
    return f"ReaPertino-Setup-Linux-{platform.machine()}"


def opened(exe, t):
    """opens it as setup/reapertino_setup.lua does, waits for the sign that the window is there, and takes a picture of the screen: shots/setup-..."""
    from PIL import ImageGrab

    res = t + "/REAPER settings"
    os.mkdir(res)
    open(res + "/reaper.ini", "w").write("[REAPER]\nundomaxmem=0\n")
    ready = res + "/ready.txt"
    a = ["--resource", res, "--ready", ready]
    if sys.platform == "darwin":
        p = None
        subprocess.run(
            ["/usr/bin/open", "-n", exe.split(".app/")[0] + ".app", "--args", *a], check=True
        )
    else:
        p = subprocess.Popen([os.path.abspath(exe), *a])
    try:
        end = time.time() + 60
        while not os.path.exists(ready):
            if time.time() > end:
                sys.exit("the window does not open")
            time.sleep(0.2)
        time.sleep(1.5)
        os.makedirs("shots", exist_ok=True)
        ImageGrab.grab().save(f"shots/setup-{sys.platform}-{platform.machine()}.png")
        print("the window opens")
    finally:
        # the packed program is two processes, one waits for the other
        if sys.platform == "win32":
            subprocess.run(["taskkill", "/F", "/T", "/PID", str(p.pid)], stdout=subprocess.DEVNULL)
        elif p:
            p.terminate()
            p.wait(20)
        else:
            subprocess.run(["pkill", "-f", res])
        time.sleep(1)


def main(version):
    if not os.path.isdir("dist/ColorThemes"):
        sys.exit("run build.py first")
    number = version.removeprefix("v")
    os.makedirs("package", exist_ok=True)
    out = "package/" + name()
    with tempfile.TemporaryDirectory() as t:
        with open(t + "/version.txt", "w") as f:
            f.write(number)
        data = (
            [(f"{ROOT}/{d}", d) for d in ("dist", "scripts")]
            + [(f"{ROOT}/menus/reapertino_control_bar_state.lua", "menus")]
            + [(f"{ROOT}/setup/{f}.png", "setup") for f in ("dark13", "classic", "icon")]
            + [(t + "/version.txt", "setup"), (ROOT + "/LICENSE", "."), (ROOT + "/NOTICE.md", ".")]
        )
        c = [
            sys.executable,
            "-m",
            "PyInstaller",
            "--noconfirm",
            "--clean",
            "--log-level",
            "WARN",
            "--windowed",
            "--name",
            APP,
            "--icon",
            ROOT + "/setup/icon.png",
            "--paths",
            ROOT,
            "--distpath",
            t + "/out",
            "--workpath",
            t + "/work",
            "--specpath",
            t,
            "--exclude-module",
            "PIL",
        ]
        # a real app, a single file would unpack itself at each start
        if sys.platform == "darwin":
            c += ["--osx-bundle-identifier", "io.github.mtunix.reapertino.setup"]
        else:
            c += ["--onefile"]
        for a, b in data:
            c += ["--add-data", f"{a}{os.pathsep}{b}"]
        subprocess.run(c + [ROOT + "/setup/window.py"], check=True)
        exe = f"{t}/out/{APP}"
        if sys.platform == "darwin":
            app = exe + ".app"
            p = app + "/Contents/Info.plist"
            for k in ("CFBundleShortVersionString", "CFBundleVersion"):
                subprocess.run(
                    ["plutil", "-replace", k, "-string", re.match(r"[\d.]*", number)[0] or "0", p],
                    check=True,
                )
            subprocess.run(["codesign", "--force", "--deep", "--sign", "-", app], check=True)
            subprocess.run(["codesign", "--verify", "--deep", "--strict", app], check=True)
            subprocess.run(["ditto", "-c", "-k", "--keepParent", app, out], check=True)
            # what the user unpacks
            subprocess.run(["ditto", "-x", "-k", out, t + "/again"], check=True)
            exe = f"{t}/again/{APP}.app/Contents/MacOS/{APP}"
        else:
            shutil.copy(exe + (".exe" if sys.platform == "win32" else ""), out)
            exe = out
        p = subprocess.run([os.path.abspath(exe), "--check", t + "/check.txt"], timeout=300)
        said = (
            open(t + "/check.txt", encoding="utf-8").read()
            if os.path.exists(t + "/check.txt")
            else "it wrote nothing"
        )
        print(said)
        if p.returncode or not said.endswith("OK\n") or f"version {number}" not in said:
            sys.exit(f"{out} does not work ({p.returncode})")
        opened(exe, t)
    print(out, os.path.getsize(out) // 1024, "KB")


if __name__ == "__main__":
    main(sys.argv[1])
