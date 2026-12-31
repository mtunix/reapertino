# The test drive before a release

`ci/drive.py` uses REAPER the way a person does: with a real mouse and real keys, on Windows, macOS and Linux and with older versions of REAPER. It begins with the last release, makes a project there, updates to this version and goes on with it.

It has two halves. The machine checks what REAPER does. What looks wrong only shows on a picture, so a person or an agent looks at those.

## Start it

Push a branch whose name begins with `release-`. The workflow "Release test" then runs on all machines in its list. By hand: `gh workflow run release-test.yml --ref BRANCH`, as soon as the workflow is on `main`.

On your own Linux computer, with a REAPER of its own that never touches yours:

```
python3 build.py
python3 ci/get_reaper.py /some/folder 7.42
xvfb-run -a -s "-screen 0 1920x1080x24" python3 ci/drive.py /some/folder dark13 --before reapertino-v1.0.5.zip --name here
```

## What the machine checks

After each step it asks REAPER what has changed:

- the released version installs, the update keeps the project, removing leaves nothing behind
- track headers and mixer: Mute, Solo, Record Enable, volume, the arrow on track stacks
- control bar: the cycle button
- regions: click, drag, delete, each with one Undo, the menu, a double click for the piano roll
- keys: Space, C, Delete, Undo
- Live Loops, Flex and MIDI Transform: the key opens the panel and closes it, and the project stays the same
- track alternatives: a new one, back to the first, and the other one deleted
- the button + above the tracks, and the window Create New Track
- the search of the Library: no letter reaches the tracks behind it
- saved, closed and opened again: the project is the same
- no error of a script after any step

## Look at the pictures

```
gh run download RUN --pattern "drive-*" --dir pictures
```

Each folder has a file `NAME.md` that says for every picture what has to be seen on it. For an agent:

> Open every picture in this folder and compare it with its line in the `.md` file. The same step on `windows-2025-now` and `ubuntu-24.04-now` shows how it is meant to look. Report only what a user would notice: something missing, covered, cut off, unreadable, in the wrong place or in the wrong colour. Name the picture and the place on it. A menu, a title bar and the text in dialogs belong to the system and differ. When all is well, say so.

One agent for each machine is enough. A finding counts when it is there again on the picture of a second run, or when a person sees it too.

## What this cannot do

- The machines have no sound card and no MIDI keyboard. Recording and listening stay with a person: step 8 in [the test plan](test-plan.md).
- Their screens have 100 %, no Retina and no 150 %.
- No other plug-ins are installed.
