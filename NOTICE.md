# Sources and names

The code and pictures of this project are under the [GNU General Public License, version 3](LICENSE). What comes from elsewhere:

- All pictures in this repository are drawn by its own code. Nothing from Apple or from other themes is included: no icons, no pictures, no fonts. Sizes and colours were measured in the pictures of Apple's public user guide.
- The built theme in `dist/` contains no picture and no file of REAPER's own theme either. `tests/test_theme.py` checks that.
- `menus/reaper-7.86-*.ini` and `keymap/reaper-7.86-actions.tsv` were exported from REAPER 7.86, so that the menus and keys can name REAPER's own commands. These names and menus belong to Cockos, the licence of this project does not cover them.
- `keymap/logic-keys.tsv` lists key commands as facts. The part for Logic 13 comes from [shortcut-mapper](https://github.com/federico-pepe/shortcut-mapper) by Federico Pepe (MIT licence, see below), the parts for 11.2 and 12.3 from Apple's user guides.
- `scripts/reapertino_ui_mac_keys.lua` says what Option makes of each key in the keyboard layouts of macOS. It is made from the keyboards of the [Unicode CLDR](https://github.com/unicode-org/cldr/tree/release-42/keyboards/osx), version 42 (Unicode licence, see below).
- The fonts in `fonts/` are needed to draw the pictures: [Inter](https://github.com/rsms/inter), copyright 2016 The Inter Project Authors, and [Noto Mono](https://github.com/notofonts/noto-fonts), copyright 2007 Google Inc. Both are under the SIL Open Font License ([Inter](fonts/OFL.txt), [Noto Mono](fonts/OFL-NotoMono.txt)). Noto is a trademark of Google Inc. The website uses Inter too, as a web font (`site/inter.woff2`), and so do the cheat sheets.

Logic Pro is a trademark of Apple Inc., REAPER belongs to Cockos Incorporated. ReaPertino is a private project that is not connected with either of them.

## Licence of shortcut-mapper

MIT License

Copyright (c) 2026 federico-pepe

Permission is hereby granted, free of charge, to any person obtaining a copy of this software and associated documentation files (the "Software"), to deal in the Software without restriction, including without limitation the rights to use, copy, modify, merge, publish, distribute, sublicense, and/or sell copies of the Software, and to permit persons to whom the Software is furnished to do so, subject to the following conditions:

The above copyright notice and this permission notice shall be included in all copies or substantial portions of the Software.

THE SOFTWARE IS PROVIDED "AS IS", WITHOUT WARRANTY OF ANY KIND, EXPRESS OR IMPLIED, INCLUDING BUT NOT LIMITED TO THE WARRANTIES OF MERCHANTABILITY, FITNESS FOR A PARTICULAR PURPOSE AND NONINFRINGEMENT. IN NO EVENT SHALL THE AUTHORS OR COPYRIGHT HOLDERS BE LIABLE FOR ANY CLAIM, DAMAGES OR OTHER LIABILITY, WHETHER IN AN ACTION OF CONTRACT, TORT OR OTHERWISE, ARISING FROM, OUT OF OR IN CONNECTION WITH THE SOFTWARE OR THE USE OR OTHER DEALINGS IN THE SOFTWARE.

## Licence of the Unicode data

Copyright © 1991-2022 Unicode, Inc. All rights reserved. Distributed under the Terms of Use in https://www.unicode.org/copyright.html.

Permission is hereby granted, free of charge, to any person obtaining a copy of the Unicode data files and any associated documentation (the "Data Files") or Unicode software and any associated documentation (the "Software") to deal in the Data Files or Software without restriction, including without limitation the rights to use, copy, modify, merge, publish, distribute, and/or sell copies of the Data Files or Software, and to permit persons to whom the Data Files or Software are furnished to do so, provided that either (a) this copyright and permission notice appear with all copies of the Data Files or Software, or (b) this copyright and permission notice appear in associated Documentation.

THE DATA FILES AND SOFTWARE ARE PROVIDED "AS IS", WITHOUT WARRANTY OF ANY KIND, EXPRESS OR IMPLIED, INCLUDING BUT NOT LIMITED TO THE WARRANTIES OF MERCHANTABILITY, FITNESS FOR A PARTICULAR PURPOSE AND NONINFRINGEMENT OF THIRD PARTY RIGHTS. IN NO EVENT SHALL THE COPYRIGHT HOLDER OR HOLDERS INCLUDED IN THIS NOTICE BE LIABLE FOR ANY CLAIM, OR ANY SPECIAL INDIRECT OR CONSEQUENTIAL DAMAGES, OR ANY DAMAGES WHATSOEVER RESULTING FROM LOSS OF USE, DATA OR PROFITS, WHETHER IN AN ACTION OF CONTRACT, NEGLIGENCE OR OTHER TORTIOUS ACTION, ARISING OUT OF OR IN CONNECTION WITH THE USE OR PERFORMANCE OF THE DATA FILES OR SOFTWARE.

Except as contained in this notice, the name of a copyright holder shall not be used in advertising or otherwise to promote the sale, use or other dealings in these Data Files or Software without prior written authorization of the copyright holder.
