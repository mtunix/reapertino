#!/usr/bin/env python3
"""Fetches REAPER, SWS and (on Linux) ReaPack from their makers for the automatic tests.

  python3 ci/get_reaper.py FOLDER          the present REAPER
  python3 ci/get_reaper.py FOLDER 7.42     that older one (those in OLD)

Writes FOLDER/reaper/... and FOLDER/<SWS file>, and prints the path of the program. Files that are
in FOLDER/cache already are not fetched again. Every file must have the checksum below.
"""

import glob
import hashlib
import os
import platform
import shutil
import subprocess
import sys
import time
import urllib.request

REAPER_FILES = "https://www.reaper.fm/files/7.x/"
SWS_FILES = "https://github.com/reaper-oss/sws/releases/download/v2.14.0.7/"
# For each system: (address, SHA-256), REAPER first. None: not checked
FILES = {
    "linux": [
        (REAPER_FILES + "reaper786_linux_x86_64.tar.xz", None),
        (
            SWS_FILES + "reaper_sws-x86_64.so",
            "4cf0629aeeff346c1ed9a355ce826febfacf9775bd6f49f09b1b4f9f053b8644",
        ),
        (
            "https://github.com/cfillion/reapack/releases/download/v1.2.6/reaper_reapack-x86_64.so",
            "35d80f63d8174c964af589c7d87c4728aa18f06899dce873e33f8d552d1bc7e0",
        ),
    ],
    "darwin": [
        (REAPER_FILES + "reaper786_universal.dmg", None),
        (
            SWS_FILES + "reaper_sws-arm64.dylib",
            "8e6ba86f4aac958871884d9285f4f063844900a04b25251bf95044334b103dba",
        ),
    ],
    "win32": [
        (
            REAPER_FILES + "reaper786_x64-install.exe",
            "02af50cc5c5417b92efde1e8fbdb4f37564e8545c3da409782ecbe7c0e90df76",
        ),
        (
            SWS_FILES + "reaper_sws-x64.dll",
            "b52156735b21e523a755535b1e6f19887c8701cbe8fa96fbf90b6e7b4749d5f8",
        ),
    ],
}
if platform.machine() == "x86_64":
    # a Mac with an Intel chip
    FILES["darwin"][1] = (
        SWS_FILES + "reaper_sws-x86_64.dylib",
        "7347a74485c537e74c0ddc53437845bf46a599317475fad21c82cd8a0269d89b",
    )
# The end of the file name of REAPER on each system
REAPER_FILE = {
    "linux": "_linux_x86_64.tar.xz",
    "darwin": "_universal.dmg",
    "win32": "_x64-install.exe",
}
# Older versions: SHA-256
OLD = {
    "linux": {
        "7.18": "91d76a20a8134c899b0c816d3ea57fe98b277cd62c0cf2e171e9492010b847cb",
        "7.42": "5f155ccb7b3780e9e1eae86ff6bd32245c01302c61ae74ffb30694638b750a96",
        "7.61": "362a1716250d3b64f3267d3186840a1166fc383ec70fc3beb0701fe1e9e8a718",
        "7.73": "b57c9f95ac71d34482aa3a3bc5914e8a033001cd22fe2dc96a4c2be81b9ab1b4",
    },
    "darwin": {
        "7.18": "113bd6abeef51b8bf6e45fe25233fb3562744243cc2a7eda91f04e03b10acca8",
        "7.42": "dcad9c80ec014709bf4b831173298a0b146150c91c7ee5b35a7d46da6dc36dfe",
    },
    "win32": {
        "7.18": "66d98baccf204383ee64d744e01305be78428acb6218042f8bdea6bcda82a8b6",
        "7.42": "46110fd85cb0d4830a13e8be748bdcd6ca7dbcc7b1717e70f4d2530d9afbf05d",
    },
}

# The servers do not always answer
TRIES = 4


def fetch(url, checksum, folder):
    """returns the path of the file in the folder"""
    path = os.path.join(folder, url.rsplit("/", 1)[1])
    for attempt in range(1, TRIES + 1):
        try:
            if not os.path.exists(path):
                download(url, path)
            break
        except OSError as e:
            if attempt == TRIES:
                raise
            print(f"{url}: {e}, once more", flush=True)
            time.sleep(5 * attempt)
    with open(path, "rb") as f:
        found = hashlib.sha256(f.read()).hexdigest()
    print(os.path.basename(path), os.path.getsize(path), found, flush=True)
    if checksum and found != checksum:
        os.remove(path)
        sys.exit(f"{path} has another checksum than expected: {checksum}")
    return path


def download(url, path):
    request = urllib.request.Request(url, headers={"User-Agent": "Mozilla/5.0 (automatic test)"})
    unfinished = path + ".part"
    with urllib.request.urlopen(request, timeout=60) as answer, open(unfinished, "wb") as f:
        shutil.copyfileobj(answer, f)
    os.replace(unfinished, path)


# ---------------- Unpacking REAPER, without installing it ----------------


def unpack_on_linux(archive, out, target):
    subprocess.run(["tar", "-xf", archive, "-C", out], check=True)
    os.rename(glob.glob(out + "/reaper_linux_*/REAPER")[0], target)


def unpack_on_mac(archive, out, target):
    volume = out + "/dmg"
    subprocess.run(
        ["hdiutil", "attach", "-nobrowse", "-readonly", "-mountpoint", volume, archive],
        # it shows the licence and asks
        input=b"Y\n" * 3,
        stdout=subprocess.DEVNULL,
        check=True,
    )
    os.makedirs(target)
    print(os.listdir(volume))
    app = glob.glob(volume + "/REAPER*.app")[0]
    subprocess.run(["cp", "-R", app, target + "/REAPER.app"], check=True)
    subprocess.run(["hdiutil", "detach", volume], check=False)


def unpack_on_windows(archive, out, target):
    """installing it would ask for an administrator"""
    subprocess.run(["7z", "x", "-y", "-o" + target, archive], stdout=subprocess.DEVNULL, check=True)
    print(sorted(os.listdir(target))[:40])


# For each system: how to unpack it, and the program in the folder
SYSTEMS = {
    "linux": (unpack_on_linux, "/reaper"),
    "darwin": (unpack_on_mac, "/REAPER.app/Contents/MacOS/REAPER"),
    "win32": (unpack_on_windows, "/reaper.exe"),
}


def main(out, old=None):
    files = FILES[sys.platform]
    if old:
        address = f"{REAPER_FILES}reaper{old.replace('.', '')}{REAPER_FILE[sys.platform]}"
        files = [(address, OLD[sys.platform][old]), *files[1:]]
    out = os.path.abspath(out)
    cache = out + "/cache"
    os.makedirs(cache, exist_ok=True)
    reaper, *plugins = [fetch(url, checksum, cache) for url, checksum in files]
    target = out + "/reaper"
    unpack, program = SYSTEMS[sys.platform]
    if not os.path.isdir(target):
        unpack(reaper, out, target)
    for plugin in plugins:
        shutil.copy(plugin, out)
    print(target + program)


if __name__ == "__main__":
    main(*sys.argv[1:3])
