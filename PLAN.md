# Implementation plan

**Status 2026-12-24:** all four packages are built, reviewed by three independent reviewers and fixed. Not installed on the live REAPER.
How to install: [MANUAL.md](MANUAL.md). One rule changed during the work: the installer does add one marked block to `__startup.lua`.

Goal: REAPER 7.86 on Linux looks and responds as close to Logic Pro as REAPER allows. Background and proofs: [RESEARCH.md](RESEARCH.md).

## Result

| File | What |
|---|---|
| `dist/ColorThemes/LogicClassic.ReaperThemeZip` | Logic 11/12 look |
| `dist/ColorThemes/LogicDark13.ReaperThemeZip` | Logic 13 colours |
| `dist/KeyMaps/LogicClassic.ReaperKeyMap`, `LogicDark13.ReaperKeyMap` | keys of Logic 11 and 13 |
| `scripts/*.lua` | the few Logic commands REAPER lacks |
| `dist/reaper-menu.ini`, `dist/reaper-menu-nokeys.ini` | toolbars and menus, the second one for `--no-keys` |
| `dist/toolbar_icons/`, `dist/toolbar_icons-dark13/` | own toolbar icons, one set per look |
| `dist/track_icons/Logic/` | track icons |
| `dist/libSwell-*.colortheme` | dark menus and dialogs on Linux |
| `install.py` | install, check, undo. Never run on the live setup by the build |
| `README.md`, `MANUAL.md`, `KEYS.md` | overview, how to use it, printable key list |

## Rules for everybody

1. Never read-write `~/.config/REAPER`, never start REAPER outside `lab/lab.py`, never install anything. Reading the SWS file is fine.
2. Own display numbers only: A 130-139, B 140-149, C 150-159, D 160-169, reviews 170-189, integration 190-199. At most 2 labs at a time per person.
3. Edit only the files you own. Need a change in `kit.py`, `build.py`, `lab.py` or a palette? Small additive fixes are allowed if nothing
   existing changes meaning; re-read the file just before editing, and say so in the report. New palette keys go into both palette files.
4. All images are drawn by our code. No Apple pictures, icons or fonts, nothing copied from ReaPersona or I Logic. Font: Inter.
5. No scale assumptions: images through `c.img/states/vstack`, WALTER numbers through `k(...)`, so 150% and 200% come for free.
6. Prove it by looking: screenshot, compare with the reference, fix, repeat. "It should work" is not a result. No warnings from
   `warnings all` may be left.
7. Commands finish within a minute. Kill only processes you started. Temporary files go to your scratch folder.
8. Report honestly: what works (with proof), what differs from Logic, what is not solved.

Build while developing: `python3 theme/build.py classic --fast`. To avoid overwriting each other, use a private output:
`from build import build; build('classic', only=['mcp'], out='/your/scratch')`.

## Work packages

### A. Tracks and arrange: `theme/parts/arrange.py`, `tcp.py`, `envcp.py`

- `arrange.py`: header lines (`tinttcp 298`, heights, borders), fonts 1-16, every colour outside mixer/transport: arrange, lanes, grid, ruler, markers,
  regions, items, selection, loop, play cursor, envelopes, piano roll, lists, docker, scrollbars; images `item_bg*`, `scrollbar*`, track backgrounds.
- `tcp.py`: normal and master track header. Default height 44, also right at 24-30 (name + buttons only) and above 60.
  Order from the left: number strip in the track colour, folder arrow and indent for track stacks, icon area, name on top, `M S R I` below, pill
  with meter and round thumb, pan knob. Selected header is lighter. Muted = blue, solo = yellow, record = red, input = orange.
  FX button and envelope button stay reachable at larger widths or heights.
- `envcp.py`: automation lane header in the same style.
- Accept: at 1920x1080 next to `img_11_main.png` a Logic user recognises it at once; long names are cut cleanly; folders, mute, solo,
  record arm, selection and 24/30/44/60/100 px heights all look right; region labels readable.

### B. Mixer: `theme/parts/mcp.py`

- Channel strip and master strip. Order from the top: input/FX slots (blue when active, grey when bypassed), sends (blue + small knob),
  automation mode (green "Read", yellow "Touch", orange "Latch"), icon area, pan knob, volume and peak boxes, fader with scale and meter, `R I`,
  `M S`, name on the track colour. Selected strip is lighter. Folder tracks marked.
- Works docked at 330 px height (small: fader, pan, buttons, name) and full height (all sections); standard width and a narrow layout.
- Accept: next to `mixer-interface_1.png` and `channel-strip-controls_*.png` the same reading order and colours; no overlaps at 220, 330, 500, 800 px.

### C. Control bar, toolbars, menus: `theme/parts/transport.py`, `toolbar.py`, `menus/`, `swell/`

- Control bar docked at the top: transport buttons with Logic's colours, LCD in the middle (position, tempo, signature), metronome and count-in,
  usable from 900 to 1920 px width, `trans.status` never cut.
- Toolbar: icons drawn by code (Logic-like functions: library/browser, inspector-like track info, mixer, editors, automation, snap, cycle, tools, split, join, colours...),
  toolbar layout file, docked under the control bar, hidden at first. Only actions that exist. The row with menus, tools, snap and drag is part of the control bar (custom elements of
  the transport): only there it follows the width of the window and shows values.
- `swell/`: `libSwell-user.colortheme` per variant: dark menus, dialogs, lists, readable disabled text.
- Accept: the top area looks like Logic's; Preferences, Actions and FX browser windows are readable in dark.

### D. Keys, scripts, installer: `keymap/`, `scripts/`, `install.py`, `KEYS.md`, `tests/`

- `keymap/mapping.tsv` from `evidence/draft-mapping.tsv` with a variant column, `keymap/build.py` writes both key maps. Factory keys that would do
  something else than Logic expects are removed; harmless factory keys stay. MIDI editor section included.
- Scripts: cycle from selection incl. switching the loop on, new track with same settings, toggle autopunch, clear/recall solo, go to marker and set
  locators, repeat with dialog-free count, apply Logic preferences (region label, item buttons off, mouse modifiers) with undo.
- `install.py`: `--dry-run`, `install`, `status`, `uninstall`. Refuses while REAPER runs. Backs up every file it touches, appends to
  `reaper-kb.ini` and never overwrites own keys silently, leaves `__startup.lua` alone, restores byte for byte.
- `tests/`: mapping check (IDs, duplicates, Logic keys), press test for every key, each script run in the lab with a before/after check,
  installer round trip on a fake resource folder.
- Accept: all tests pass; uninstall gives back identical files.

## Order

1. Foundation (done): lab, build kit, palettes, mapping data.
2. A, B, C, D in parallel.
3. Integration: full build of both variants, one look, real-size screenshots, 150% and 200%.
4. Two independent reviews: look (against Apple's pictures) and function (keys, scripts, installer). Reviewers do not fix.
5. Fixes, all tests again, README.

## Risks

| Risk | Answer |
|---|---|
| WALTER surprises | small steps with screenshots; Default 7's `rtconfig.txt` as the reference for syntax |
| Region corners | plain square corners if the image trick leaves notches |
| i3 takes Super keys | extra keys, see RESEARCH.md 6.3 |
| Live setup damaged | nothing installed by the build; installer with backup and undo |
