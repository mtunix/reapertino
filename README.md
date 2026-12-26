# ReaPertino

**A REAPER theme in the style of Logic Pro**  
[See it in motion on the website](https://mtunix.github.io/reapertino/)

[![Tests](https://github.com/mtunix/reapertino/actions/workflows/tests.yml/badge.svg?branch=main)](https://github.com/mtunix/reapertino/actions/workflows/tests.yml)

Coming from Logic Pro, or simply fond of how it looks? ReaPertino turns [REAPER](https://www.reaper.fm) into something very familiar: the look, about 365 key commands, and the panels you know.

![REAPER with the Dark 13 look: tracks, inspector and mixer](docs/dark13.png)

It is more than a colour theme, and it can be undone: one command brings your old REAPER back.

## What you get

- **The look:** control bar with display, track headers, regions, mixer, piano roll and dark menus
- **The keys:** `R` records, `P` opens the piano roll, `X` the mixer, `Ctrl+T` splits. [All keys](KEYS.md)
- **Track icons that choose themselves:** name a track "Kick" or "Lead Vox" and it gets a fitting picture, in English and German
- **Real panels**, with normal REAPER projects underneath:

| Panel | Key | What it does |
|---|---|---|
| Inspector | `I` | region settings and channel strips |
| Browser / Library | `B` | finds the sounds of your synths, one click loads them |
| Loop Browser | | plays your loops in the tempo of the project, drag them into the tracks |
| Smart Controls | `Y` | the most important knobs of a track, without opening the plug-in |
| Step Sequencer | `Ctrl+3` | patterns for drums, bass and melodies |
| List Editors | `D` | notes, markers and tempo as exact numbers |
| New Tracks | `Ctrl+Alt+N` | several tracks at once, with instrument and input |

These are the keys of the Dark 13 version. `Ctrl` is Logic's Command key, `Alt` is Option, `Super` is Control.

## Pictures

| Step Sequencer | Smart Controls |
|---|---|
| ![Step Sequencer](docs/step-sequencer.png) | ![Smart Controls](docs/smart-controls.png) |
| **Piano roll and Browser** | **Loop Browser** |
| ![Piano roll and Browser](docs/dark13-piano-roll.png) | ![Loop Browser](docs/loops.png) |
| **List Editors** | **New Tracks** |
| ![List Editors](docs/list-editors.png) | ![New Tracks](docs/new-tracks.png) |

There are two versions: **Dark 13** with the colours and keys of Logic 13 (all pictures above), and **Classic** after Logic 11 and 12:

![The Classic version](docs/classic.png)

## Install

You need:

- [REAPER](https://www.reaper.fm/download.php) 7 on Linux. macOS and Windows work too, but are [new and hardly tried](#macos-and-windows). It was made and tested with 7.86. Start REAPER once before you install.
- Python 3.11 or newer. Most Linux systems have it, for macOS and Windows get it from [python.org](https://www.python.org/downloads/)
- the [SWS extension](https://www.sws-extension.org), a few keys need it

**1. Download** the file `reapertino-v….zip` from the [latest release](https://github.com/mtunix/reapertino/releases/latest) and unpack it.

**2. Close REAPER and install.** Open a terminal in the unpacked folder. Your old settings are saved first.

```
python3 install.py install --variant dark13
```

For the other version write `classic` instead of `dark13`. Add `--dry-run` to see what would happen without changing anything.

**3. Start REAPER.** Press `Shift+/` for the list of all keys.

Keep the folder: you need it to change the version or to go back.

### Only the look, please

Add `--no-keys` to keep your own keys, and `--no-mouse` to keep your mouse settings.

### Back to how it was

Close REAPER, then:

```
python3 install.py uninstall
```

REAPER looks and works as before. Changes that you made in the meantime stay.

### Build it yourself

The newest state between two releases, or your own changes. This also needs Pillow: `sudo apt install python3-pil`, on macOS and Windows `python3 -m pip install pillow`. It takes about 2 minutes, then install as above.

```
git clone https://github.com/mtunix/reapertino.git
cd reapertino
python3 build.py
```

## macOS and Windows

This was made on Linux. For macOS and Windows a [short automatic test](ci/smoke.py) installs it into a real REAPER, opens every panel, presses a few keys and takes [pictures](https://github.com/mtunix/reapertino/tree/pictures). Nobody has worked with it there yet, so please [tell us](https://github.com/mtunix/reapertino/issues) how it goes.

- The same command installs it. On Windows write `python` or `py` where it says `python3`.
- **On a Mac** read Command for `Ctrl`, Option for `Alt` and Control for `Super` in the [list of keys](KEYS.md). Then they are the keys of Logic itself.
- **On Windows** `Super` is the Windows key. Windows keeps some of these combinations for itself, for example Windows key + L.
- Menus and system windows look like the rest of your computer: REAPER lets a theme colour them on Linux only.

## Good to know

- **It changes more than colours:** keys, mouse actions, menus, toolbars and some settings. The [manual](MANUAL.md#what-it-changes) lists all of it.
- **Not everything from Logic exists here.** There are no Live Loops, Flex or Session Players. [All differences](MANUAL.md#not-like-logic)
- **Window managers such as i3** use the Super key themselves. Press Super+Alt instead.

## Read more

- [Manual](MANUAL.md): every panel in detail
- [Keys](KEYS.md): the list to print
- [For changes](MANUAL.md#for-changes): how the project is built and tested
- [Sources and names](NOTICE.md)

Something does not work? [Open an issue](https://github.com/mtunix/reapertino/issues) and say which system and which version of REAPER you use.

## Licence

Copyright (C) 2026 mtunix. Free software under the [GNU General Public License, version 3](LICENSE): you may use, change and share it. Versions that you pass on have to stay under the same licence, with their source code. There is no warranty. A few files come from elsewhere, see [Sources and names](NOTICE.md).

## Please note

ReaPertino is a private project. It is not made by, or connected with, Apple or Cockos. Logic Pro is a trademark of Apple Inc. All pictures in it are drawn by its own code.
