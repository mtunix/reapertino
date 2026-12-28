"""Which REAPER is running with which resource folder? An installation must not work under a running
REAPER, because REAPER overwrites its files when it quits."""

import os
import re
import subprocess
import sys

LIST_ON_MAC = ["ps", "-axww", "-o", "pid=,command="]
LIST_ON_WINDOWS = [
    "powershell",
    "-NoProfile",
    "-Command",
    "[Console]::OutputEncoding=[Text.Encoding]::UTF8; "
    "Get-CimInstance Win32_Process -Filter \"Name='reaper.exe'\" | "
    'ForEach-Object { "$($_.ProcessId) $($_.CommandLine)" }',
]


def usual():
    """REAPER's resource folder when nobody names another one"""
    if sys.platform == "darwin":
        return "~/Library/Application Support/REAPER"
    if sys.platform == "win32":
        return os.path.join(os.environ.get("APPDATA") or "~", "REAPER")
    return "~/.config/REAPER"


def users(root, procs=None):
    """the process numbers of the REAPERs that use this resource folder. procs: for the tests, what
    processes() returns"""
    if procs is None and sys.platform != "linux":
        return elsewhere(root)
    root = os.path.realpath(root)
    found = []
    for pid, words, cwd, program_folder, home, config_home in (
        processes() if procs is None else procs
    ):
        config = words[words.index("-cfgfile") + 1] if "-cfgfile" in words[:-1] else ""
        if "/" in config:
            folders = [os.path.dirname(os.path.join(cwd, config))]
        else:
            # no -cfgfile, or a bare file name: the usual folder, or the one of a portable REAPER
            folders = [os.path.join(home, ".config/REAPER"), program_folder]
            if config_home:
                folders.append(os.path.join(config_home, "REAPER"))
        if root in map(os.path.realpath, folders):
            found.append(pid)
    return found


# ---------------- Linux ----------------


def split_zeros(content):
    """the texts in a file of /proc, where a zero byte ends each of them"""
    return content.split(b"\0")[:-1]


def decode(text):
    return text.decode("utf-8", "surrogateescape")


def processes():
    """(process number, words of the command line, its folder, folder of the program, HOME,
    XDG_CONFIG_HOME) of each REAPER"""
    for pid in os.listdir("/proc"):
        if not pid.isdigit():
            continue
        try:
            with open(f"/proc/{pid}/cmdline", "rb") as f:
                words = [decode(word) for word in split_zeros(f.read())]
            if not words:
                continue
            program = os.readlink(f"/proc/{pid}/exe")
            # the mark is there when an update replaced the program while it was running
            name = os.path.basename(program.removesuffix(" (deleted)"))
            if name != "reaper" and os.path.basename(words[0]) != "reaper":
                continue
            with open(f"/proc/{pid}/environ", "rb") as f:
                environment = dict(x.split(b"=", 1) for x in f.read().split(b"\0") if b"=" in x)
            yield (
                int(pid),
                words,
                os.readlink(f"/proc/{pid}/cwd"),
                os.path.dirname(program),
                decode(environment.get(b"HOME", b"")),
                decode(environment.get(b"XDG_CONFIG_HOME", b"")),
            )
        except OSError:
            # it has just ended, or it belongs to somebody else
            continue


# ---------------- macOS and Windows ----------------


def listed():
    """(process number, command line) of each REAPER. The command line comes as one text there"""
    try:
        output = subprocess.run(
            LIST_ON_MAC if sys.platform == "darwin" else LIST_ON_WINDOWS,
            capture_output=True,
            timeout=60,
            # no black window over setup/window.py
            creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0),
        ).stdout
    except (OSError, subprocess.TimeoutExpired):
        return
    for line in output.decode("utf-8", "replace").splitlines():
        match = re.match(r"\s*(\d+) (.*)", line)
        if not match:
            continue
        # ps lists every program, PowerShell was only asked for REAPER
        if sys.platform != "darwin" or re.search(r"/Contents/MacOS/REAPER( |$)", match[2]):
            yield int(match[1]), match[2]


def elsewhere(root, procs=None):
    """users() for macOS and Windows"""
    root = os.path.normcase(os.path.realpath(root))
    found = []
    for pid, command_line in listed() if procs is None else procs:
        # the file name may stand in quotation marks
        match = re.search(r'-cfgfile\s+(?:"([^"]+)"|(.+?\.ini)(?=\s|$))', command_line)
        config = (match[1] or match[2]) if match else ""
        folder = os.path.expanduser(usual())
        if re.search(r"[/\\]", config):
            folder = os.path.dirname(config)
        if os.path.normcase(os.path.realpath(folder)) == root:
            found.append(pid)
    return found
