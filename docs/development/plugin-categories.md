# REAPER's categories for plug-ins

How REAPER keeps its categories, and why the menu of plug-ins uses them the way it does (#22). The code is in
`scripts/reapertino_plugin_categories.lua` and `scripts/reapertino_plugins.lua`, the tests in `tests/test_plugin_categories.py`.

**Tried on 2026-12-30** with REAPER 7.86 for Linux and 1356 plug-ins: REAPER's own, its JSFX, and the packages of Ubuntu with free plug-ins as VST,
VST3, CLAP and LV2. Dragging and reading the files also with 7.18 and 7.42. **Not tried:** Windows, macOS and AU. What stands here about them comes
from files that REAPER users have put online.

## How users change categories

In the window Browse FX (*View > FX Browser*):

- **Drag a plug-in** from the list to a name under *Categories*. From *All Plugins* that adds a category. From inside of a category it moves the
  plug-in: the old one is taken away.
- **Remove from category** is in the right-click menu of a plug-in while a category is open.
- **Add, rename and remove a category** are in the right-click menu of the tree. Any name is allowed.

## Two files, not one

The issue names `reaper-fxtags.ini`. The choice of the user is not there. It is in `reaper-fxfolders.ini`, and that makes the difference:

| | `reaper-fxfolders.ini` | `reaper-fxtags.ini` |
|---|---|---|
| Section `[category]` holds | what the user has added | what the plug-ins say about themselves |
| Written | at once, with each change | when REAPER looks for plug-ins, and at once when the user takes such a category away or renames it |
| "Clear cache and re-scan" | changes nothing | brings back what the plug-ins say. REAPER warns of it in the menu |
| Normal restart | stays | stays, with the changes |

So a category that the user chose **can be told apart** from one that the plug-in brought. The only exception is a renamed category of the plug-ins: the
new name stands in `reaper-fxtags.ini`.

`reaper-fxfolders.ini` also has `[categories]` (empty ones that the user made) and `[deleted_categories]`. REAPER applies the latter itself when it
writes `reaper-fxtags.ini`. We need neither.

```
[category]
reacomp.vst.so=Converter|Delay
lsp_plugins.vst3<405336302=Delay
```

Several categories are divided by `|`. In the file of the user they are in alphabetical order, so the order does not say which one he likes best. In
that of the plug-ins it is the order of the plug-in, with the most important one first.

## Hidden plug-ins

Since 7.83 the right-click menu of a plug-in has *Hide FX from non-folder views*. The list stands in the section `[HiddenFX]` of `reaper-fxfolders.ini`,
written at once, also for the 57 old JSFX and the ReaSynDr that REAPER hides itself:

```
[HiddenFX]
Item0=utility/volume
Item1=reasyndr.vst.so
Item2=/usr/lib/vst3/lsp-plugins.vst3<2110255346
Nb=3
Type0=2
```

`Item` is what `EnumInstalledFX` calls the ident, tried with JSFX, VST, VST3 (also with several plug-ins in a file), CLAP, LV2, Container and Video
processor. What REAPER hides itself has only the file name of a VST. `Type` tells the format, we do not need it.

`EnumInstalledFX` leaves hidden ones out since 7.86, but one that was hidden a moment ago can still be there until REAPER starts again. So we look at the
section ourselves. 7.83 to 7.85 were not tried.

## How the lines belong to the plug-ins

| Format | The name in both files | From `EnumInstalledFX` | Tried |
|---|---|---|---|
| VST, VST3 | the file name. Each byte that is not a letter, a digit, `_` or a dot becomes `_`: `Zäm.so` is `Z__m.so` | the path | yes, 378 of 378 lines found their plug-in, except one that REAPER does not list |
| VST, VST3 with several plug-ins in a file | the same, then `<` and the number | the path, `<`, the number | yes, with VST3. Lines like `WaveShell1_VST_10.0.vst<1463038803` are also in the files from Macs |
| CLAP | its id, `com.example.Delay` | the same | yes, 125 of 125 |
| LV2 | its URI | the same | yes, but only for choices of the user: what an LV2 says about itself shows REAPER in its window and does not write into the file |
| JSFX | the file name without the folder, nothing replaced. Two JSFX with the same file name share it | the path below `Effects` | yes, only for choices of the user: JSFX have no category of their own |
| Container, Video processor | this name | the same | yes |
| AU | probably `Maker: Name`, as in the section `[developer]` of files from Macs. There was no AU with a category in them | not known | **no** |

`fx_ident` of a plug-in on a track is the same, except that a VST always has its number behind `<`, also when it is alone in its file.

## How good are the categories of the plug-ins?

Compared by hand with the words in the names, for our 1356 plug-ins and for the 373 effects in two files that users have put online, with plug-ins of
Waves, FabFilter, iZotope, MeldaProduction, Brainworx, SPL and others.

- **A clear name is nearly always right**, and better than the words. When this was compared, the words put all of FabFilter under Filter, "SPAN" under
  Imaging, and everything of Waves that has "Stereo" in its name too. For FabFilter and "Stereo" see "The words" below.
- **Some names say nothing.** "Tools" and "Utility" hold analyzers, gains and noise generators. The old VST has no name for a delay, so those are under
  "Room", and nearly everything of one maker is "Mastering". "Tuner" is a meter for some and corrects the pitch for others (ReaTune).
- **Many have none**: about a quarter of the VST and CLAP effects here, and more than half in the files of users.

## The rule

1. **Where the user has put it.** With several categories it stands in each that we have. If we have none of them, the next lines count.
2. **What the plug-in says about itself**, when that is a clear name. The first one that we have counts.
3. **The words in its name.**
4. **What the plug-in says**, when it is vague: `VAGUE` in the script.
5. **Other.**

That is the order of the issue, with one change: vague names go behind the words. More decisions:

- Of a plug-in in several formats the menu shows one. If the user has put one of them into a category, it is this one: he looks for it there.
- A name with "MIDI" goes before 2, because the menu of the MIDI effects shows only this category. The user can still move it, and can put other
  plug-ins there. Such a plug-in is then added in front of the instrument, and one that is a MIDI effect by its name always is.
- Instruments stay in the menu of instruments.
- Both files are read again each time the menu opens, which takes a tenth of a millisecond. So a change is there at once, without a restart. The Library
  reads them when it opens.
- Nothing of ours writes these files.

## The words

Not everything in a name tells what a plug-in does. Left out before the words are looked for:

- **The maker**, when he stands in the name as well: "FabFilter Pro-Q 3 (FabFilter)" is no filter.
- **The channels at the end**: "Stereo", "Mono", "Mono/Stereo", "LeftRight", "MidSide", "x8". They stay in "Matrix: MS to Stereo", "Pseudo-Stereo" and
  "MDA Stereo", which are about the stereo image.

REAPER writes "(Mono)", "(MIDI)" or "(2 in)" behind the maker of an LV2. That is no maker, and neither is "(Stereo)" or "(100 Steps)".

Tried on 2026-12-31 with 999 effects of the packages of Ubuntu, mostly LV2 and CLAP, which often say nothing about themselves. The words put 94 of
them in another place than before. For 88 it is the right one now, for 6 it was wrong (Imaging) and is Other:

| Plug-in | Before | Now |
|---|---|---|
| Multiband Compressor, Expander, Gate, Dynamics Processor x8, also with Sidechain (64) | EQ | Dynamics |
| Mixer x4, x8, x16, Matrix Mixer 8x8, A/B Tester | EQ, Imaging | Utility |
| Autogain Stereo | Imaging | Utility |
| Beat Breather Stereo | Imaging | Multi Effects |
| Crossover distortion | EQ | Distortion |
| Trigger Stereo, Onset Trigger, Gx Studio Preamp Stereo, GxEcho-Stereo, GxZita_rev1-Stereo | Imaging | Other |

Of the 115 names in the lists below the words alone had none right. Now it is 8, and those of FabFilter and those with "Stereo" at the end are under Other
instead of a wrong category.

## What changes its place

The lists are from before the change to the words.

Compared to the words alone, with "Other" from #17. Only effects. Under "Other" stand 99 instead of 112 of our plug-ins, 43 instead of 69 and 32 instead of 63 of those in the
two files from users.

**The packages of Ubuntu** (955 effects in the menu, 25 change)

| Plug-in | Before | Now |
|---|---|---|
| 3 Band Splitter | Utility | EQ |
| Amplitude Imposer | Other | Utility |
| Filter Mono | Filter | EQ |
| Filter Stereo | Filter | EQ |
| Multiband Compressor LeftRight x8 | EQ | Dynamics |
| Multiband Compressor MidSide x8 | EQ | Dynamics |
| Multiband Compressor Mono x8 | EQ | Dynamics |
| Multiband Compressor Stereo x8 | EQ | Dynamics |
| ReaVoice | Other | Utility |
| Sidechain Multiband Compressor LeftRight x8 | EQ | Dynamics |
| Sidechain Multiband Compressor MidSide x8 | EQ | Dynamics |
| Sidechain Multiband Compressor Mono x8 | EQ | Dynamics |
| Sidechain Multiband Compressor Stereo x8 | EQ | Dynamics |
| Soul Force | Other | Distortion |
| Trigger Mono | Other | Utility |
| ZaMaximX2 | Other | Dynamics |
| ZamComp | Other | Dynamics |
| ZamCompX2 | Other | Dynamics |
| ZamDynamicEQ | Dynamics | EQ |
| ZamEQ2 | Other | EQ |
| ZamGEQ31 | Other | EQ |
| ZamGrains | Other | Multi Effects |
| ZamPhono | Other | Utility |
| ZaMultiComp | Other | Dynamics |
| ZaMultiCompX2 | Other | Dynamics |

**First file of a user** (180 effects, 45 change)

| Plug-in | Before | Now |
|---|---|---|
| Abbey Road Chambers Mono | Other | Reverb |
| Abbey Road Chambers Mono/Stereo | Imaging | Reverb |
| Abbey Road Chambers Stereo | Imaging | Reverb |
| DC1A2 | Utility | Dynamics |
| iZotope Ozone 7 Dynamic EQ | EQ | Dynamics |
| iZotope Ozone 7 Vintage Tape | Delay | Distortion |
| L2 Mono | Other | Dynamics |
| L2 Stereo | Imaging | Dynamics |
| MAGC | Other | Dynamics |
| MannyM Tone Shaper Mono | Other | Dynamics |
| MannyM Tone Shaper Stereo | Imaging | Dynamics |
| MBitFun | Other | Distortion |
| MChannelMatrix | Other | Utility |
| MComb | Other | Filter |
| MFreeformPhase | Other | Utility |
| MFreqShifter | Other | Modulation |
| MNoiseGenerator | Other | Utility |
| MNotepad | Other | Utility |
| MRatio | Other | Utility |
| MRecorder | Other | Utility |
| MV2 Mono | Other | Dynamics |
| MV2 Stereo | Imaging | Dynamics |
| MWaveFolder | Other | Distortion |
| NLS Buss Mono | Other | Distortion |
| NLS Buss Stereo | Imaging | Distortion |
| NLS Channel Mono | Other | Distortion |
| NLS Channel Stereo | Imaging | Distortion |
| PRS Archon Mono | Other | Amps and Pedals |
| PRS Archon Mono/Stereo | Imaging | Amps and Pedals |
| PRS Dallas Mono | Other | Amps and Pedals |
| PRS Dallas Mono/Stereo | Imaging | Amps and Pedals |
| PRS V9 Mono | Other | Amps and Pedals |
| PRS V9 Mono/Stereo | Imaging | Amps and Pedals |
| ReaVoice | Other | Utility |
| Scheps 73 Mono | Other | EQ |
| Scheps 73 Stereo | Imaging | EQ |
| Scheps Omni Channel Mono | Other | Multi Effects |
| Scheps Omni Channel Stereo | Imaging | Multi Effects |
| Sibilance Mono | Other | Dynamics |
| Sibilance Stereo | Imaging | Dynamics |
| Sibilance-Live Mono | Other | Dynamics |
| Sibilance-Live Stereo | Imaging | Dynamics |
| SPAN | Imaging | Metering |
| VComp Mono | Other | Dynamics |
| VComp Stereo | Imaging | Dynamics |

**Second file of a user** (193 effects, 45 change)

| Plug-in | Before | Now |
|---|---|---|
| bx_boom | Other | EQ |
| bx_cleansweep V2 | Other | EQ |
| bx_control V2 | Other | Metering |
| bx_digital V2 | Other | EQ |
| bx_digital V2 Mono | Other | EQ |
| bx_dynEQ V2 | Other | EQ |
| bx_dynEQ V2 Mono | Other | EQ |
| bx_hybrid V2 | Other | EQ |
| bx_hybrid V2 mix | Other | EQ |
| bx_refinement | Other | EQ |
| bx_rockrack | Other | Distortion |
| bx_shredspread | Other | EQ |
| bx_solo | Other | Metering |
| bx_XL V2 | Other | Dynamics |
| Dynamic Spectrum Mapper V2 | Metering | Dynamics |
| elysia alpha master | Other | Dynamics |
| elysia alpha mix | Other | Dynamics |
| elysia mpressor | Other | Dynamics |
| elysia museq master | Other | EQ |
| elysia museq mix | Other | EQ |
| elysia niveau filter | Filter | EQ |
| FabFilter Pro-C 2 | Filter | Dynamics |
| FabFilter Pro-DS | Filter | Dynamics |
| FabFilter Pro-G | Filter | Dynamics |
| FabFilter Pro-L 2 | Filter | Dynamics |
| FabFilter Pro-MB | Filter | Dynamics |
| FabFilter Pro-Q 2 | Filter | EQ |
| FabFilter Pro-R | Filter | Reverb |
| FabFilter Saturn | Filter | Distortion |
| FabFilter Timeless 2 | Filter | Delay |
| Noveltech Character | Other | EQ |
| Noveltech Vocal Enhancer | Pitch | EQ |
| ReaVoice | Other | Utility |
| SPL Attacker | Other | Dynamics |
| SPL Bass Ranger | Other | EQ |
| SPL De-Verb | Reverb | Dynamics |
| SPL DrumXchanger | Other | Dynamics |
| SPL Free Ranger | Other | EQ |
| SPL Full Ranger | Other | EQ |
| SPL Mo-Verb | Reverb | Dynamics |
| SPL Passeq | Other | EQ |
| SPL Passeq Single | Other | EQ |
| SPL Vitalizer MK2-T | Other | EQ |
| SPL Vox Ranger | Other | EQ |
| Vertigo VSC-2 | Other | Dynamics |
