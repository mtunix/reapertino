# Making ReaPertino your own

You can change a lot without touching a file, and the rest is in a few text files with comments. Your REAPER and your projects
are safe: a theme only changes how things look.

| I want to | Go to |
|---|---|
| hide or show things, other keys, other toolbars | [Without files](#without-files) |
| other colours | [Your own colours](#your-own-colours) |
| other sizes, other places, buttons somewhere else | [Sizes and places](#sizes-and-places) |
| other pictures | [Pictures](#pictures) |
| give my changes to others | [Sharing](#sharing) |

## Without files

- **The other look:** *Options > Themes* switches between ReaPertino Dark 13 and Classic.
- **Colours for this theme only on your computer:** open the action list (`Alt+K` with the keys of ReaPertino, else `?`) and run *Options: Show theme color controls*.
  There you make everything warmer, darker or less colourful.
- **Single colours of the arrange view, the piano roll and the lists:** the action
  *Theme development: Show theme tweak/configuration window*. It cannot change the colours inside pictures, such as buttons.
- **Plug-in names, sends and parameters** on tracks and in the mixer: *Options > Preferences > Appearance > Track Control Panels*
  and right click into the mixer.
- **Keys, menus, toolbars:** these are normal REAPER settings: *Actions > Show action list* and
  *Options > Customize menus/toolbars*. Installing ReaPertino again keeps what you have changed.

## Your own colours

You need the [project](https://github.com/mtunix/reapertino/archive/refs/heads/main.zip) (unpack it), Python 3.11 or newer, and
its picture library: `python3 -m pip install pillow`.

1. Copy `theme/my-theme.example.toml` to `my-theme.toml` in the main folder and open it in a text editor. It looks like this:

   ```toml
   name = "My ReaPertino"      # the name in REAPER's list of themes
   look = "dark13"             # the look to begin with: "dark13" or "classic"

   [colors]
   accent = "#E8752A"
   ```

2. Write down the colours that shall be different, and nothing else. All names, and what they are for, are in
   [`theme/palettes/dark13.toml`](theme/palettes/dark13.toml) and [`classic.toml`](theme/palettes/classic.toml).
3. Build it: `python3 theme/build.py my-theme.toml`. While you try things out, add `--fast`: that leaves out the pictures for
   screens at 125, 150 and 200 %.
4. Copy `dist/ColorThemes/My ReaPertino.ReaperThemeZip` to the folder `ColorThemes` in REAPER's resource folder
   (*Options > Show REAPER resource path in explorer/finder*), and choose it in *Options > Themes*.

Your theme stands beside the two others, so an update of ReaPertino does not overwrite it. Build it again after an update to get
what is new.

The panels (inspector, library, Smart Controls, ...), the icons in the toolbars and, on Linux, the colours of the menus are not part
of the theme and stay as they are. Their colours are in `panels/colours.py`, `theme/parts/toolbar.py` and `swell/build.py`. After a change there run
`python3 build.py` and `python3 install.py install`, with REAPER closed.

## Sizes and places

REAPER reads where everything stands from one text file in the theme, `rtconfig.txt`. It is written in REAPER's own language for
this, [WALTER](https://www.reaper.fm/sdk/walter/walter.php). The file explains itself at the top, and part 2 lists the sizes that are
easy to change: the width of the number column, how long the volume is, the widths of the channel strips, from which height a row is shown.

To find an element, search the file for its name in REAPER, for example `tcp.mute`. The line either places it, or names the macro that does.

**To try something out, without Python:**

1. Copy the theme's `.ReaperThemeZip` in the folder `ColorThemes`, name the copy `.zip` and unpack it there. Now there is a
   `.ReaperTheme` file and a folder with pictures and `rtconfig.txt`.
2. Rename the `.ReaperTheme` file, for example to `Mine.ReaperTheme`, so that you can tell the two apart, and choose it in *Options > Themes*.
3. Change `rtconfig.txt`, save it, and choose the theme again. REAPER shows the change at once. If it does not understand something,
   a window opens with the numbers of the lines. (REAPER does that only for unpacked themes.)

**To keep it:** change the same text in [`theme/rtconfig/`](theme/rtconfig), where it is split into one file for each part, and build
the theme. Four traps of WALTER cost us the most time. REAPER does not warn about them, `python3 tests/check_layout.py` finds the first two:

- The name of a `def` must not be the beginning of another name, and capitals make no difference: `def TRACK` also changes
  `track_selected`.
- No comment behind a `def`. It becomes a part of the value and hides the rest of every line that uses it. Write it above.
- A macro replaces its parameters everywhere in its text, also in the names of elements.
- A value of several words needs quotes, and again in each macro that passes it on: `stripPlace 'left' 'width'`.

The same check also makes sure that every element can be found by its name: write `show tcp.mute` or give a macro the whole name
(`muteAndSolo tcp.mute tcp.solo`), and do not put names together (`panel##.mute`).

Some pictures have a size that belongs to the layout, for example the fader and the meter. Those places say so in a comment.

## Pictures

All pictures are drawn by the Python files in [`theme/parts/`](theme/parts), one file for each part of the window. To use a picture of
your own, unpack the theme as above and replace the PNG file in its folder. REAPER needs the same name, and three sizes: in the
folder itself, in `150` and in `200`. Track headers, mixer, control bar and toolbars need a fourth one in `125`. The [list of all pictures](https://www.reaper.fm/sdk/walter/images.php) is at REAPER's site.

## Sharing

ReaPertino is free software under the [GPL](LICENSE). You may change it and pass it on, also as a theme of your own, under the same
licence. Please give it another name and say that it is based on ReaPertino.
