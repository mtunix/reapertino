#!/usr/bin/env python3
"""Builds everything that install.py needs into dist/:  python3 build.py [--fast]     (about 2 minutes; --fast: the theme for 100 % screens only)
Needs Python 3.11 and Pillow, but not REAPER."""

import os, subprocess, sys, time

HERE = os.path.dirname(os.path.abspath(__file__))


def main():
    if sys.version_info < (3, 11):
        sys.exit("Python 3.11 or newer is needed.")
    try:
        import PIL
    except ImportError:
        sys.exit("Pillow is missing: sudo apt install python3-pil, or pip install pillow")
    t = time.time()
    # built before the project had its name: these files would be installed too
    for d, _, fs in os.walk(HERE + "/dist", topdown=False):
        for f in fs:
            if f.startswith(("logic_", "Logic")) or os.path.basename(d) == "Logic":
                os.remove(os.path.join(d, f))
        if os.path.basename(d) == "Logic":
            os.rmdir(d)
    # those in one row do not need each other
    for steps in (
        (("keymap",),),
        (("menus",), ("panels",), ("swell",), ("trackicons",)),
        (("theme", "classic", *sys.argv[1:]), ("theme", "dark13", *sys.argv[1:])),
    ):
        jobs = [
            (
                s,
                subprocess.Popen(
                    [sys.executable, f"{HERE}/{s[0]}/build.py", *s[1:]],
                    stdout=subprocess.PIPE,
                    stderr=subprocess.STDOUT,
                    text=True,
                ),
            )
            for s in steps
        ]
        for s, p in jobs:
            out = p.communicate()[0].strip()
            if p.returncode:
                [q.kill() for _, q in jobs if q.poll() is None]
                sys.exit(f"{s[0]}/build.py failed:\n{out}")
            print(f"{' '.join(s[:2]):16} done", flush=True)
    print(
        f"Ready after {time.time() - t:.0f} s. Now close REAPER and run: python3 install.py install --variant dark13"
    )


if __name__ == "__main__":
    main()
