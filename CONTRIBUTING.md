# Working on ReaPertino

Thank you for helping. This page shows where everything is, how to try a change, and how the code is written. For colours, sizes and
pictures of your own you do not need it: see [CUSTOMIZING.md](CUSTOMIZING.md).

Pull requests go to the branch `dev`.

## Where is what

Everything is built from the sources below into `dist/`, and `install.py` copies that into REAPER.

| I want to change | Look here |
|---|---|
| a colour | `theme/palettes/dark13.toml` or `classic.toml` |
| where something stands on tracks, in the mixer or in the control bar | `theme/rtconfig/`, one file for each part |
| a button in the control bar or in the row below it | `theme/rtconfig/8b-with-scripts.txt`. `8b-without-scripts.txt` is for people who install only the look. A script that is new there has to be known without our keys too: `WITHOUT_KEYS` in `installer/names.py` |
| the level in the track headers | its bars and the parameters: `theme/rtconfig/8b-with-scripts.txt`, who writes them: `scripts/reapertino_header_level.lua`, the thumb and REAPER's own meter: `theme/parts/tcp.py`. `tests/check_layout.py` compares the numbers they share |
| how a button, fader or icon looks | `theme/parts/`, one file for each part |
| a key | `keymap/mapping.tsv`, one line for each command. Its column `variant` says which looks and versions of Logic it is for (`KEY_MAPS_OF` in `keymap/build.py`). If other keys than now differ between Logic 11.2 and 12.3, the sentences about them in `install.py`, `setup/choices.py` and `MANUAL.md` change too. Afterwards make the cheat sheets again: `python3 site/cheat_sheets.py`, what stands on them is in `site/cheat_sheets.toml` |
| what a command does | `scripts/`, see below |
| a panel (inspector, library, Smart Controls, ...) | `scripts/reapertino_panel_*.lua` |
| a menu or a toolbar | `menus/context_menus.py`, `menus/toolbars.py`, one line for each entry |
| a REAPER setting that the installation changes | `installer/preferences.py`, one line for each. A setting that is not part of the look also needs its name in `GROUPS` there |
| what else the installation does | `install.py` and `installer/`, its window is `setup/window.py` |

All folders:

| Folder | What it holds | Build it alone with |
|---|---|---|
| `theme/` | the look: colours, pictures, layout | `python3 theme/build.py` |
| `keymap/` | the keys. Also writes `KEYS.md` and the small scripts for the action list | `python3 keymap/build.py` |
| `scripts/` | the commands from Logic that REAPER lacks, and the panels, in Lua | |
| `menus/`, `swell/` | toolbars and menus; menu colours on Linux | `python3 menus/build.py`, `python3 swell/build.py` |
| `panels/` | the pictures inside the panels | `python3 panels/build.py` |
| `trackicons/` | the drawings of the track icons | `python3 trackicons/build.py`, then the theme |
| `installer/` | the parts of `install.py` | |
| `setup/` | the setup window (`window.py`; what can be chosen and the texts: `choices.py`), its preview pictures, and the script that opens it from REAPER | `python3 ci/setup_app.py v1.0.1` makes a program of it, `python3 lab/pictures.py OUT preview-dark13-all` the pictures |
| `effects/` | our effects for REAPER: the voice of Flex Pitch, the player of Live Loops, the MIDI effects and the Analyzer of the Smart Controls. Projects refer to their paths and the numbers of their sliders, so both must stay | |
| `lab/`, `tests/` | a separate REAPER on a hidden screen, and the tests that use it | |
| `ci/`, `.github/` | what GitHub runs after each push, and the releases | |
| `site/` | the [website](https://mtunix.github.io/reapertino/) | `python3 site/make.py`. The cheat sheets: `python3 site/cheat_sheets.py`, it needs Google Chrome or Chromium |
| `docs/` | pictures for the README; in `development/` background, measurements in Logic, the plan for the tests | |

### The folder `scripts/`

It looks crowded, because REAPER needs one file for each command. Only a few names matter:

- **Most files are three lines long** and written by `keymap/build.py` (their first line says so). They only call a function in the core.
- **`reapertino_core_<part>.lua`** are the commands themselves: `transport`, `markers`, `tracks`, `region_edit`, `views`, `notes` and so on.
  `reapertino_core.lua` loads them all, and `reapertino_core_base.lua` holds what they share.
- **`reapertino_panel_<name>.lua`** opens a panel. The header of that file lists its parts. What a panel *knows* and what it *shows* are kept
  apart, so that the first can be tested without a window:

| Panel | Window | What is behind it |
|---|---|---|
| Inspector | `panel_inspector`, `inspector_*` | `plugins`, `plugin_categories` (explained in [plugin-categories.md](docs/development/plugin-categories.md)) |
| Browser / Library | `panel_library`, `panel_library_*` | `sounds`, `sounds_*` |
| Loop Browser | the same window | `loop_browser`, `loop_*` |
| Smart Controls | `panel_smart`, `smart_panel_*` | `smart_engine`, `smart_engine_*`, `smart_sets`; for the spectrum `analyzer`, `analyzer_ear` |
| Step Sequencer | `panel_steps`, `panel_steps_*` | `pattern`, `pattern_*` |
| Live Loops | `panel_live`, `panel_live_*` | `live_engine`, `live_*`, explained in [live-loops.md](docs/development/live-loops.md) |
| Flex Time | `panel_flex`, `flex_panel_*` | `flex_engine`, `flex_ear`, `flex_*`, explained in [flex.md](docs/development/flex.md) |
| Flex Pitch | the same window, `panel_pitch`, `pitch_panel_*` | `pitch_engine`, `pitch_ear`, `pitch_region`, `pitch_*`, explained in [pitch.md](docs/development/pitch.md) |
| List Editors | `panel_lists`, `list_panel_*` | `list_data`, `list_data_*` |
| MIDI Transform | `panel_transform` | `transform_engine`, `transform_sets`, explained in [midi-transform.md](docs/development/midi-transform.md) |
| New Tracks | `panel_newtracks` | `newtracks` |
| Bounce Regions in Place | `panel_bounce` | `bounce`, `bounce_*` |
| Convert to New Sampler Track | `panel_sampler`, `dialog` | `sampler`, `region_hits` |
| Replace or Double Drum Track | `panel_drums`, `dialog` | `drums`, `region_hits` |

Track alternatives have no panel: `core_alternatives` holds the commands, `alternatives` what is behind them, explained in
[track-alternatives.md](docs/development/track-alternatives.md). Which regions are there and which
are heard says `hidden_regions`, no other script reads `C_LANEPLAYS` of a region.

- **`reapertino_track_stacks.lua`** opens and closes track stacks in the mixer together with the track list. `menus/reapertino_control_bar_state.lua`,
  which runs in the background, calls it.
- **`reapertino_theme_parameters.lua`** finds the parameters of the theme (`lg...`) and writes them. All scripts that tell the theme something use it.
- **`reapertino_header_level.lua`** tells the theme the levels in the track headers, so that they run behind the thumb of the volume.
  The same helper calls it. The setup can leave it out, then the theme shows REAPER's own meters.
- **Skip Cycle** is `reapertino_core_skip.lua`; what REAPER can do there, with numbers: [skip-cycle.md](docs/development/skip-cycle.md).
- **`reapertino_event_text.lua`** takes apart and writes what `MIDI_GetAllEvts` gives. Whoever works with all events of a MIDI region uses it.
- **`reapertino_ear_reader.lua`** opens an audio source for the ears of Flex Time and Flex Pitch and hands out its samples. What REAPER demands for that
  stands only there.
- **`reapertino_ui.lua`** is the toolkit that all panels draw with: window, mouse, keys, menus, buttons.
- **`reapertino_compat.lua`** adds what older versions of REAPER 7 lack.
- **`reapertino_files.lua`** writes the files of the user (favourites, patterns, settings), each one whole or not at all.

## Try a change

You need Python 3.11 or newer and `python3 -m pip install pillow==12.1.1`.

1. `python3 build.py` builds everything into `dist/`, in about a minute.
2. Close REAPER and run `python3 install.py install --variant dark13` (or `classic`). It saves your settings first, and `python3 install.py uninstall` brings them back.
3. Run the tests that belong to your change:

   ```
   python3 tests/run_all.py headers mixer      # parts whose name contains one of these words
   ```

The tests start their own REAPER on a hidden screen (Linux only), so yours is not touched. All parts together take almost two hours
with four REAPERs (`-j 4`). Useful parts:

| Part | What it tests |
|---|---|
| `mapping`, `layout`, `menus files`, `tools` | the source files, without REAPER, in seconds |
| `event text` | how the events of a MIDI region are read and written, in seconds |
| `theme parameters` | what the scripts tell the theme, also when its parameters move, in half a minute |
| `headers`, `mixer`, `bars`, `windows` | the look: tracks, mixer, control bar, other windows |
| `results` | the exact result of each command |
| `sweep` | every command in ten situations, 15 minutes |
| `right-click` | every entry of the right-click menus, with the mouse |
| `sessions` | whole working sessions, 6 minutes |
| `inspector`, `library`, `loops`, `smart`, `analyzer`, `steps`, `flex`, `pitch`, `bounce`, `lists`, `transform`, `new tracks`, `convert` | one panel each |
| `installer`, `setup` | installing, updating and removing |

With `REAPER_DIR=/path/to/an/old/REAPER` the same parts run with an older version, 7.18 or newer. What that one cannot do is left
out with `skip()` of `tests/common.py`: the line "skipped" says what and why, in words that have to stand in `MANUAL.md`.

A test that has to hear the project renders it with `tests/rendering.py`, which also reads the samples of audio files.
`tests/test_sessions.py random --seed 1` works at random,
`tests/coverage.py` shows the lines that no test runs, and `tests/mutate.py` puts small mistakes into a copy and shows which ones no
test notices. For the look, `python3 ci/same.py OLD_DIST dist` compares two builds picture by picture.

## How the code is written

The reader comes first: somebody who knows REAPER, but has never seen this project, should understand a function without
reading the rest of the file.

- **Names say what a thing is.** `track`, `region_start`, `draw_ruler`. Short names are for tiny scopes and for what everybody
  knows: `i`, `x`, `y`, `w`, `h`, and `r` for the table `reaper` in Lua.
- **One statement per line, one job per function.** When a function needs headings inside, it wants to be several functions.
- **Say why, not what.** A comment gives the reason, a measured fact or a trap in REAPER. It stands above the code it is about.
- **Numbers with a meaning get a name.** That goes for sizes, limits and above all REAPER's action numbers:
  `local ACTION_SPLIT_ITEMS = 40012`.
- **Each file begins with what it is for**, which files it works with, and what it does not do.
- **No cleverness to save lines.** No conditions packed into expressions when an `if` is easier to read, no list built only
  for its side effects.
- **Sections in long files** are marked in the same way everywhere. When a file has parts that do not need each other, split it.

Python and Lua are formatted by tools, so nobody has to think about spaces: `ruff format` (settings in `pyproject.toml`) and
`stylua` (settings in `stylua.toml`). Files that begin with "do not edit" are written by a script that they name. Change the
script instead.

## What must stay as it is

Installed copies and the projects of users depend on these names:

- file names in `scripts/` and the action names in `keymap/scripts.tsv` (REAPER remembers keys and toolbars by them),
- file names in `effects/`,
- the names under which settings are kept (`ExtState` and `P_EXT` keys),
- the theme parameters that begin with `lg`,
- the texts of undo steps.

## Branches and releases

`main` is the version to install. New work goes to `dev`, and from there to `main` when all tests at GitHub are green. The branch
`pictures` is written by the tests: the last screenshots from macOS and Windows.

Before a release, push its branch under a name that begins with `release-`. Then GitHub updates from the last release and uses REAPER
with a real mouse and real keys, on Windows, macOS and Linux and with older versions. Somebody has to look at the pictures:
[the test drive](docs/development/release-test.md).

A tag such as `v1.0.1` on `main` builds the ZIP file, the four setup programs and the themes for ReaPack, tries them out and puts them
into a draft at GitHub. Then:

1. Write the text of the release. ReaPack shows it as the list of changes.
2. Publish it. That starts the website again, which writes `index.xml` for ReaPack from all published releases.
3. When the menus or toolbars have changed since the last release, copy `dist/reaper-menu.ini` and `dist/reaper-menu-nokeys.ini` to
   `tests/old` with the number of the version in the name, so that the next versions still know them.
