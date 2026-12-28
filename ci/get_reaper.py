#!/usr/bin/env python3
"""Fetches REAPER, SWS and (on Linux) ReaPack from their makers for the automatic tests:  python3 ci/get_reaper.py FOLDER [7.42]
With a number: that older REAPER (Linux only, those in OLD). Writes FOLDER/reaper/... and FOLDER/<SWS file>, prints the program's path. Files that are in FOLDER/cache already are not fetched again. Every file must have the checksum below."""

import glob, hashlib, os, shutil, subprocess, sys, time, urllib.request

RV = "https://www.reaper.fm/files/7.x/"
SV = "https://github.com/reaper-oss/sws/releases/download/v2.14.0.7/"
FILES = {
    "linux": [
        (RV + "reaper786_linux_x86_64.tar.xz", None),
        (
            SV + "reaper_sws-x86_64.so",
            "4cf0629aeeff346c1ed9a355ce826febfacf9775bd6f49f09b1b4f9f053b8644",
        ),
        (
            "https://github.com/cfillion/reapack/releases/download/v1.2.6/reaper_reapack-x86_64.so",
            "35d80f63d8174c964af589c7d87c4728aa18f06899dce873e33f8d552d1bc7e0",
        ),
    ],
    "darwin": [
        (RV + "reaper786_universal.dmg", None),
        (
            SV + "reaper_sws-arm64.dylib",
            "8e6ba86f4aac958871884d9285f4f063844900a04b25251bf95044334b103dba",
        ),
    ],
    "win32": [
        (
            RV + "reaper786_x64-install.exe",
            "02af50cc5c5417b92efde1e8fbdb4f37564e8545c3da409782ecbe7c0e90df76",
        ),
        (
            SV + "reaper_sws-x64.dll",
            "b52156735b21e523a755535b1e6f19887c8701cbe8fa96fbf90b6e7b4749d5f8",
        ),
    ],
}
OLD = {
    "7.18": "91d76a20a8134c899b0c816d3ea57fe98b277cd62c0cf2e171e9492010b847cb",
    "7.42": "5f155ccb7b3780e9e1eae86ff6bd32245c01302c61ae74ffb30694638b750a96",
    "7.61": "362a1716250d3b64f3267d3186840a1166fc383ec70fc3beb0701fe1e9e8a718",
    "7.73": "b57c9f95ac71d34482aa3a3bc5914e8a033001cd22fe2dc96a4c2be81b9ab1b4",
}


def fetch(url, want, d):
    p = os.path.join(d, url.rsplit("/", 1)[1])
    for n in range(4):
        try:
            if not os.path.exists(p):
                q = urllib.request.Request(
                    url, headers={"User-Agent": "Mozilla/5.0 (automatic test)"}
                )
                with urllib.request.urlopen(q, timeout=60) as r, open(p + ".part", "wb") as f:
                    shutil.copyfileobj(r, f)
                os.replace(p + ".part", p)
            break
        except OSError as e:
            if n == 3:
                raise
            print(f"{url}: {e}, once more", flush=True)
            time.sleep(5 * (n + 1))
    h = hashlib.sha256(open(p, "rb").read()).hexdigest()
    print(os.path.basename(p), os.path.getsize(p), h, flush=True)
    if want and h != want:
        os.remove(p)
        sys.exit(f"{p} has another checksum than expected: {want}")
    return p


def main(out, old=None):
    if old:
        FILES["linux"][0] = (f"{RV}reaper{old.replace('.', '')}_linux_x86_64.tar.xz", OLD[old])
    out = os.path.abspath(out)
    cache = out + "/cache"
    os.makedirs(cache, exist_ok=True)
    a, *more = (fetch(u, h, cache) for u, h in FILES[sys.platform])
    to = out + "/reaper"
    if not os.path.isdir(to):
        if sys.platform == "linux":
            subprocess.run(["tar", "-xf", a, "-C", out], check=True)
            os.rename(glob.glob(out + "/reaper_linux_*/REAPER")[0], to)
        elif sys.platform == "darwin":
            m = out + "/dmg"
            subprocess.run(
                ["hdiutil", "attach", "-nobrowse", "-readonly", "-mountpoint", m, a],
                input=b"Y\n" * 3,
                stdout=subprocess.DEVNULL,
                check=True,
            )
            os.makedirs(to)
            print(os.listdir(m))
            subprocess.run(
                ["cp", "-R", glob.glob(m + "/REAPER*.app")[0], to + "/REAPER.app"], check=True
            )
            subprocess.run(["hdiutil", "detach", m], check=False)
        # installing it would ask for an administrator
        else:
            subprocess.run(["7z", "x", "-y", "-o" + to, a], stdout=subprocess.DEVNULL, check=True)
            print(sorted(os.listdir(to))[:40])
    for x in more:
        shutil.copy(x, out)
    print(
        {
            "linux": to + "/reaper",
            "darwin": to + "/REAPER.app/Contents/MacOS/REAPER",
            "win32": to + "/reaper.exe",
        }[sys.platform]
    )


if __name__ == "__main__":
    main(*sys.argv[1:3])
