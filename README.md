# ReaPertino

**A REAPER theme in the style of Logic Pro**  
[See it in motion on the website](https://mtunix.github.io/reapertino/) · [Join the Discord](https://discord.gg/jvrbS7kXPc)

[![Tests](https://github.com/mtunix/reapertino/actions/workflows/tests.yml/badge.svg?branch=main)](https://github.com/mtunix/reapertino/actions/workflows/tests.yml)

Coming from Logic Pro, or simply fond of how it looks? ReaPertino turns [REAPER](https://www.reaper.fm) into something very familiar: the look, about 365 key commands, and the panels you know.

![REAPER with the Dark 13 look: tracks, inspector and mixer](docs/dark13.png)

It is more than a colour theme, and it can be undone: one click brings your old REAPER back.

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
| Live Loops | `Alt+L` | a grid of loops: start and stop them in time, one by one or a whole scene |
| Step Sequencer | `Ctrl+3` | patterns for drums, bass and melodies |
| MIDI effects | | Arpeggiator, Chord Trigger, Transposer and Velocity Processor, in the MIDI FX slot of the Inspector |
| Flex | `F` | shows how early or late each hit is, and moves drums, guitars and keys into time. Its Pitch side shows the notes of a voice and tunes them |
| List Editors | `D` | notes, markers and tempo as exact numbers |
| MIDI Transform | `Ctrl+9` | changes many notes at once by a rule: humanize, crescendo, half speed and more |
| New Tracks | `Ctrl+Alt+N` | several tracks at once, with instrument and input |
| Bounce Regions in Place | `Super+B` | turns regions into an audio file, with their effects, at the same place |
| Convert to New Sampler Track | `Super+E` | makes audio regions or their hits playable as notes |
| Replace or Double Drum Track | `Super+D` | writes a note for each hit of a drum track, for another sound |

These are the keys of the Dark 13 version. `Ctrl` is Logic's Command key, `Alt` is Option, `Super` is Control.

### Cheat sheets

The everyday keys on two pages, more on six others. Take the one for your keys and your computer:

| | Mac | Windows | Linux |
|---|---|---|---|
| **Dark 13** (keys of Logic 13) | [PDF](https://mtunix.github.io/reapertino/cheat-sheets/ReaPertino-Cheat-Sheet-Dark13-Mac.pdf) | [PDF](https://mtunix.github.io/reapertino/cheat-sheets/ReaPertino-Cheat-Sheet-Dark13-Windows.pdf) | [PDF](https://mtunix.github.io/reapertino/cheat-sheets/ReaPertino-Cheat-Sheet-Dark13-Linux.pdf) |
| **Classic** (keys of Logic 12.3) | [PDF](https://mtunix.github.io/reapertino/cheat-sheets/ReaPertino-Cheat-Sheet-Classic12-Mac.pdf) | [PDF](https://mtunix.github.io/reapertino/cheat-sheets/ReaPertino-Cheat-Sheet-Classic12-Windows.pdf) | [PDF](https://mtunix.github.io/reapertino/cheat-sheets/ReaPertino-Cheat-Sheet-Classic12-Linux.pdf) |
| **Classic** (keys of Logic 11.2) | [PDF](https://mtunix.github.io/reapertino/cheat-sheets/ReaPertino-Cheat-Sheet-Classic-Mac.pdf) | [PDF](https://mtunix.github.io/reapertino/cheat-sheets/ReaPertino-Cheat-Sheet-Classic-Windows.pdf) | [PDF](https://mtunix.github.io/reapertino/cheat-sheets/ReaPertino-Cheat-Sheet-Classic-Linux.pdf) |

The sheets are for version 1.0. Of the keys that are new in 1.1 they only have those of Flex, and `Super+Alt+A` now shows the track alternatives. [KEYS.md](KEYS.md) has all keys.

The two for Classic differ in six keys: Undo History and the zoom of single tracks. You choose them in the setup window, beside *Key commands*.

## Pictures

| Step Sequencer | Smart Controls |
|---|---|
| ![Step Sequencer](docs/step-sequencer.png) | ![Smart Controls](docs/smart-controls.png) |
| **Piano roll and Browser** | **Loop Browser** |
| ![Piano roll and Browser](docs/dark13-piano-roll.png) | ![Loop Browser](docs/loops.png) |
| **List Editors** | **New Tracks** |
| ![List Editors](docs/list-editors.png) | ![New Tracks](docs/new-tracks.png) |
| **MIDI Transform** | |
| ![MIDI Transform](docs/midi-transform.png) | |

**Live Loops:** the second scene plays, the third one waits for the next bar.

![Live Loops](docs/live-loops.png)

**Flex:** four drum microphones, moved to the grid together. The numbers are milliseconds, `+5` is late, `-4` is early.

![Flex with four drum microphones](docs/flex.png)

**Flex Pitch:** a sung line, moved to the notes of F minor. The shadows are where it was sung, vibrato and glides stay.

![Flex Pitch with a sung line](docs/flex-pitch.png)

There are two versions: **Dark 13** with the colours and keys of Logic 13 (all pictures above), and **Classic** after Logic 11 and 12, with the keys of Logic 11.2 or 12.3 as you choose:

![The Classic version](docs/classic.png)

## Install

You need [REAPER](https://www.reaper.fm/download.php) 7, started at least once. Best is version 7.78 or newer. Everything important also works with 7.61 or newer, and most things with older versions of REAPER 7: [what is different there](MANUAL.md#older-versions-of-reaper). There are two ways, both end in the same window. Your old settings are saved first.

![The setup window: choose a look and what comes along, press Install](docs/setup.png)

### With the setup program

1. **Download** the one for your computer:

   | | |
   |---|---|
   | Windows | [ReaPertino-Setup-Windows.exe](https://github.com/mtunix/reapertino/releases/latest/download/ReaPertino-Setup-Windows.exe) |
   | Mac with Apple chip (M1 and newer) | [ReaPertino-Setup-Mac-AppleSilicon.zip](https://github.com/mtunix/reapertino/releases/latest/download/ReaPertino-Setup-Mac-AppleSilicon.zip) |
   | Mac with Intel chip | [ReaPertino-Setup-Mac-Intel.zip](https://github.com/mtunix/reapertino/releases/latest/download/ReaPertino-Setup-Mac-Intel.zip) |
   | Linux | [ReaPertino-Setup-Linux-x86_64](https://github.com/mtunix/reapertino/releases/latest/download/ReaPertino-Setup-Linux-x86_64) |

2. **Open it.** The first time your computer may warn you, because the program is not signed (a certificate costs money every year):
   - **Windows** says "Windows protected your PC": click *More info*, then *Run anyway*.
   - **Mac** says that it cannot check the app: close the message, open *System Settings > Privacy & Security*, scroll down and click *Open Anyway*.
   - **Linux:** right-click the file, *Properties*, allow *Executable as Program*. Then open it.
3. **Choose a look and what comes along, then press Install.** The picture shows what you get. Then start REAPER and press `Shift+/` for the list of all keys.

### With ReaPack, from inside REAPER

Usually without any warning, and ReaPack tells you about new versions. You need [ReaPack](https://reapack.com), which many REAPER users have already.

1. In REAPER open *Extensions > ReaPack > Import repositories*, paste this address and press OK:

   ```
   https://mtunix.github.io/reapertino/index.xml
   ```
2. Open *Extensions > ReaPack > Browse packages*, search for **ReaPertino**, right-click "ReaPertino: look, keys and panels" and choose *Install*. Press *OK*.
3. Open *Actions > Show action list*, search for **ReaPertino Setup** and press *Run*. REAPER closes and the setup window opens.

After an update in ReaPack, run *ReaPertino Setup* once more. It remembers what you chose.

### Good to have

A few keys need the free [SWS extension](https://www.sws-extension.org). The setup window tells you when it is missing.

### Only the look, please

The setup window has three starting points, and you can switch every part on or off:

- **Like Logic:** everything, also the keys, mouse actions, menus and settings.
- **Look and panels:** all buttons and panels work, your own keys, mouse actions, menus and settings stay.
- **Only the look:** just the theme, without scripts. The buttons that need scripts are left out.

The package **ReaPertino Look** in ReaPack is the theme file alone: it looks almost the same, but all settings of REAPER stay as you have them. The names of regions, for example, stand above them, where *Only the look* writes them into the region.

### Your own version

Other colours, other sizes, your own pictures: [Making ReaPertino your own](CUSTOMIZING.md) shows how. A handful of colours in a small text file is enough for a theme of your own.

### Back to how it was

Open the setup window again (the program, or *ReaPertino Setup* in the action list) and press **Remove ReaPertino**. REAPER looks and works as before. Changes that you made in the meantime stay.

With ReaPack, do this before you uninstall the package there: the package is only the setup.

### In a terminal

For those who prefer it, or have an ARM computer with Linux: download `reapertino-v….zip` from the [latest release](https://github.com/mtunix/reapertino/releases/latest), unpack it and close REAPER. It needs Python 3.11 or newer.

```
python3 install.py install --variant dark13
python3 install.py uninstall
```

`classic` is the other look, with `--logic 12.3` it gets the keys of Logic 12.3 instead of 11.2. `--no-keys`, `--no-mouse`, `--no-menus`, `--no-prefs`, `--no-level` and `--no-panels` leave parts out, `--dry-run` only shows what would happen. [All options](MANUAL.md#install)

### Build it yourself

The newest state between two releases, or your own changes. This also needs Pillow: `sudo apt install python3-pil`, on macOS and Windows `python3 -m pip install pillow`. It takes about 2 minutes, then install as above.

```
git clone https://github.com/mtunix/reapertino.git
cd reapertino
python3 build.py
```

## macOS and Windows

This was made on Linux. For macOS and Windows a [short automatic test](ci/smoke.py) installs it into a real REAPER, opens every panel, presses a few keys and takes [pictures](https://github.com/mtunix/reapertino/tree/pictures). Nobody has worked with it there yet, so please [tell us](https://github.com/mtunix/reapertino/issues) how it goes.

- In a terminal on Windows write `python` or `py` where it says `python3`.
- **On a Mac** read Command for `Ctrl`, Option for `Alt` and Control for `Super` in the [list of keys](KEYS.md). Then they are the keys of Logic itself.
- **On Windows** `Super` is the Windows key. Windows keeps some of these combinations for itself, for example Windows key + L.
- Menus and system windows look like the rest of your computer: REAPER lets a theme colour them on Linux only.

## Good to know

- **It changes more than colours:** keys, mouse actions, menus, toolbars and some settings. The [manual](MANUAL.md#what-it-changes) lists all of it.
- **Not everything from Logic exists here.** There are no Session Players, for example. [All differences](MANUAL.md#not-like-logic)
- **Window managers such as i3** use the Super key themselves. Press Super+Alt instead.

## Made with AI

Most of the code and the texts of ReaPertino were written by an AI, [Claude](https://claude.com) by Anthropic. The code that draws the pictures is part of that. The ideas and decisions come from mtunix.

Automatic tests check a lot of it, but there can be mistakes that nobody has noticed yet. If you find one, please [open an issue](https://github.com/mtunix/reapertino/issues).

## Read more

- [Manual](MANUAL.md): every panel in detail
- [Keys](KEYS.md): the full list. There are [cheat sheets](#cheat-sheets) for printing, too
- [Making ReaPertino your own](CUSTOMIZING.md): colours, sizes, pictures
- [Working on ReaPertino](CONTRIBUTING.md): where everything is, how it is built and tested
- [Sources and names](NOTICE.md)

Something does not work? [Open an issue](https://github.com/mtunix/reapertino/issues) and say which system and which version of REAPER you use. For questions and everything else there is the [Discord](https://discord.gg/jvrbS7kXPc).

## Licence

Copyright (C) 2026 mtunix. Free software under the [GNU General Public License, version 3](LICENSE): you may use, change and share it. Versions that you pass on have to stay under the same licence, with their source code. There is no warranty. A few files come from elsewhere, see [Sources and names](NOTICE.md).

## Please note

ReaPertino is a private project. It is not made by, or connected with, Apple or Cockos. Logic Pro is a trademark of Apple Inc. All pictures in it are drawn by its own code.
