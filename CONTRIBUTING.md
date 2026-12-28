# Working on ReaPertino

Thank you for helping. This page says how the code is written and how to check a change. What each folder holds is in the
[manual](MANUAL.md#for-changes). Pull requests go to the branch `dev`.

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
- the names under which settings are kept (`ExtState` and `P_EXT` keys),
- the theme parameters that begin with `lg`,
- the texts of undo steps.
