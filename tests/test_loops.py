#!/usr/bin/env python3
"""The loops in the library: test_loops.py files (finding, reading, sorting, filters, 50,000 files), place (regions in the project, measured in a rendered file), tempo (tempo changes
and ramps inside a region), sound (listening), heard (what is heard beside the playing project is what is placed), saved (regions as loops sound like the regions), panel (the view
with mouse and keyboard), hands (Return, clicks and drops while it plays, the keyboard afterwards, a covered panel, names), drag (out of the panel into the arrange window), look [classic].

All loops are made here: clicks on every beat with a known tempo, so that a rendered file shows whether they land on the beats of the project. Nothing of yours is read."""

from common import *
from common import panel_double as double
import array, ctypes, json, math, re, shutil, struct, subprocess, wave

MOD = ROOT + "/scripts/reapertino_loop_browser.lua"
SR = 44100


def pointer(display):
    """the mouse pointer as the screen shows it now: width, height, x and y of its tip, pixels"""

    class I(ctypes.Structure):
        _fields_ = (
            [(n, ctypes.c_short) for n in "xy"]
            + [(n, ctypes.c_ushort) for n in ("w", "h", "hx", "hy")]
            + [
                ("serial", ctypes.c_ulong),
                ("px", ctypes.POINTER(ctypes.c_ulong)),
                ("atom", ctypes.c_ulong),
                ("name", ctypes.c_char_p),
            ]
        )

    X = ctypes.CDLL("libX11.so.6")
    F = ctypes.CDLL("libXfixes.so.3")
    X.XOpenDisplay.restype = ctypes.c_void_p
    X.XCloseDisplay.argtypes = [ctypes.c_void_p]
    d = X.XOpenDisplay(display.encode())
    a, b = ctypes.c_int(), ctypes.c_int()
    F.XFixesQueryExtension.argtypes = [ctypes.c_void_p] * 3
    F.XFixesQueryExtension(d, ctypes.byref(a), ctypes.byref(b))
    F.XFixesGetCursorImage.restype = ctypes.POINTER(I)
    F.XFixesGetCursorImage.argtypes = [ctypes.c_void_p]
    c = F.XFixesGetCursorImage(d)[0]
    o = c.w, c.h, c.hx, c.hy, [c.px[i] & 0xFFFFFFFF for i in range(c.w * c.h)]
    X.XCloseDisplay(d)
    return o


def put(p, s):
    os.makedirs(os.path.dirname(p), exist_ok=True)
    open(p, "wb").write(s if isinstance(s, bytes) else s.encode())


# loops: a click on each beat, the first of four louder
# ----------------------------------------------------------------------------------------------
def clicks(beats, bpm, sr=SR, ch=1, tail=0.0, f=1000.0, sub=1):
    a = array.array("h", bytes(2 * round((beats * 60 / bpm + tail) * sr) * ch))
    n = len(a) // ch
    for b in range(beats * sub):
        at = round(b / sub * 60 / bpm * sr)
        g = 0.8 if b % (4 * sub) == 0 else 0.45
        for i in range(int(0.012 * sr)):
            if at + i < n:
                v = int(
                    32000 * g * math.sin(2 * math.pi * f * i / sr) * math.exp(-i / (0.004 * sr))
                )
                for c in range(ch):
                    a[(at + i) * ch + c] = v
    return a


def chunk(n, c):
    return n + struct.pack("<I", len(c)) + c + b"\0" * (len(c) & 1)


def wav(a, sr=SR, ch=1, *more):
    d = (
        chunk(b"fmt ", struct.pack("<HHIIHH", 1, ch, sr, sr * 2 * ch, 2 * ch, 16))
        + chunk(b"data", a.tobytes())
        + b"".join(more)
    )
    return b"RIFF" + struct.pack("<I", len(d) + 4) + b"WAVE" + d


def acid(beats, bpm, root=None, once=False, num=4):
    return chunk(
        b"acid",
        struct.pack(
            "<IHHfIHHf",
            once | (2 if root is not None else 0) | 4,
            60 if root is None else root,
            0x8000,
            0.0,
            beats,
            4,
            num,
            bpm,
        ),
    )


def smpl(note):
    return chunk(b"smpl", struct.pack("<9I", 0, 0, 22675, note, 0, 0, 0, 0, 0))


def id3(**k):
    t = b"".join(
        n.encode() + struct.pack(">IH", len(v) + 1, 0) + b"\0" + v.encode() for n, v in k.items()
    )
    return (
        b"ID3\3\0\0"
        + bytes([len(t) >> 21 & 127, len(t) >> 14 & 127, len(t) >> 7 & 127, len(t) & 127])
        + t
    )


def aiff(a, sr=SR, basc=None):
    s = a[:]
    s.byteswap()
    e = 16383 + 15
    m = sr << 48
    C = lambda n, c: n + struct.pack(">I", len(c)) + c + b"\0" * (len(c) & 1)
    d = (
        C(b"COMM", struct.pack(">hIhHQ", 1, len(a), 16, e, m))
        + (C(b"basc", struct.pack(">IIHHHHH", 1, *basc) + bytes(66)) if basc else b"")
        + C(b"SSND", bytes(8) + s.tobytes())
    )
    return b"FORM" + struct.pack(">I", len(d) + 4) + b"AIFF" + d


def flac(n, sr=SR, **tags):
    v = struct.pack("<I", 4) + b"test" + struct.pack("<I", len(tags))
    v += b"".join(
        struct.pack("<I", len(q)) + q for q in ((k + "=" + x).encode() for k, x in tags.items())
    )
    return (
        b"fLaC"
        + struct.pack(">I", 34)
        + struct.pack(">HH", 4096, 4096)
        + bytes(6)
        + struct.pack(">Q", sr << 44 | 15 << 36 | n)
        + bytes(16)
        + struct.pack(">I", 1 << 31 | 4 << 24 | len(v))
        + v
    )


def mid(notes, bpm=110, bars=2, key=None, ch=0, tpq=480):
    def vl(n):
        o = [n & 127]
        n >>= 7
        while n:
            o.append(n & 127 | 128)
            n >>= 7
        return bytes(o[::-1])

    ev = [
        (0, 0, b"\xff\x51\x03" + round(6e7 / bpm).to_bytes(3, "big")),
        (0, 0, b"\xff\x58\x04\x04\x02\x18\x08"),
    ] + ([(0, 0, b"\xff\x59\x02" + struct.pack("bB", *key))] if key else [])
    for a, l, p in notes:
        ev += [
            (round(a * tpq), 2, bytes([0x90 | ch, p, 90])),
            (round((a + l) * tpq), 1, bytes([0x80 | ch, p, 0])),
        ]
    t = b""
    at = 0
    for q, _, e in sorted(ev):
        t += vl(q - at) + e
        at = q
    t += vl(max(0, round(bars * 4 * tpq) - at)) + b"\xff\x2f\0"
    return b"MThd" + struct.pack(">IHHH", 6, 0, 1, tpq) + b"MTrk" + struct.pack(">I", len(t)) + t


RIFF = [(i / 2, 0.4, 48 + i % 5 * 3) for i in range(16)]


def library(d):
    """a small collection, the same in all parts"""
    put(d + "/Drums/Beat One.wav", wav(clicks(8, 100), SR, 1, acid(8, 100)))
    put(d + "/Drums/House 124bpm.wav", wav(clicks(16, 124)))
    put(d + "/Drums/One Shots/Kick 01.wav", wav(clicks(1, 240)))
    put(d + "/Bass/Deep Bass 90 Am.wav", wav(clicks(8, 90, ch=2), SR, 2))
    put(d + "/Bass/Acid Line.aif", aiff(clicks(8, 130), SR, (8, 53, 1, 4, 4, 0)))
    put(d + "/Synth/Chord Riff.mid", mid(RIFF, 110, 2, (-3, 1)))
    put(d + "/Vocals/Oh Yeah 128bpm Fmaj.wav", wav(clicks(5, 128, tail=0.2)))
    put(d + "/Strings/Slow Strings loop.wav", wav(clicks(8, 75.5)))


def tree(d):
    return sorted(os.path.join(p, f)[len(d) :] for p, _, fs in os.walk(d) for f in fs)


SCAN = "LB.scan() while LB.scanning() do if not LB.step(.05) then break end end return LB.fault or #LB.list"


def scan(r):
    """a whole search; "find" is a process of its own, so REAPER goes round in between"""
    r.lua("LB.fault=nil LB.scan()")
    wait(
        lambda: (
            r.lua(
                "for i=1,40 do if not LB.step(.02) then break end end return tostring(LB.scanning())"
            )
            == "nil"
        ),
        60,
        0.02,
    )
    f = r.lua("return tostring(LB.fault)")
    if f != "nil":
        raise RuntimeError(f)


ONE = """local function one(n) for _,e in ipairs(LB.list) do if e.name==n then return e end end return nil end local function num(v) return v and ("%.4g"):format(v) or "-" end """
SHOW = (
    ONE
    + """local o={} for _,e in ipairs(LB.list) do o[#o+1]=table.concat({e.name,LB.type_of(e),e.kind or "-",(e.guess and "~" or "")..num(e.tempo),num(e.beats),e.key and LB.key_name(e.key)..(e.key>23 and "?" or "") or "-",e.len and ("%.3f"):format(e.len) or "-",e.by},"|") end return table.concat(o,"\\n")"""
)


def test_files(T):
    r = lab(sws=True)
    h = r.dir + "/home"
    d = h + "/Samples/Pack"
    C = T.check
    library(d)
    # each reader and each rule of the names: {file: (contents, "type|kind|tempo|beats|key")}
    w = lambda beats, bpm, *m, **k: wav(clicks(beats, bpm, **k), SR, 1, *m)
    want = {
        "Drums/Beat One": "Audio Loop|drums|100|8|-",
        "Drums/House 124bpm": "Audio Loop|drums|124|16|-",
        "Drums/One Shots/Kick 01": "One-Shot|drums|-|-|-",
        "Bass/Deep Bass 90 Am": "Audio Loop|bass|90|8|Am",
        "Bass/Acid Line": "Audio Loop|bass|130|8|Fm",
        "Synth/Chord Riff": "MIDI Loop|synth|110|8|Cm",
        "Vocals/Oh Yeah 128bpm Fmaj": "Audio Loop|voice|128|6|F",
        "Strings/Slow Strings loop": "Audio Loop|strings|~151|16|-",
    }
    more = {
        "x/tail loop 120bpm.wav": (w(8, 120, tail=0.7), "Audio Loop|drums|120|8|-"),
        "x/BPM 87.5 Synth F#min.wav": (w(8, 87.5), "Audio Loop|synth|87.5|8|F#m"),
        "x/Guitar_128_C#m_2.wav": (w(8, 128), "Audio Loop|guitar|128|8|C#m"),
        "x/Take A.wav": (w(3, 140, tail=0.31), "One-Shot|-|-|-|-"),
        "x/Pad 100 A.wav": (w(16, 100), "Audio Loop|synth|100|16|A?"),
        "x/Piano 60 seconds.wav": (w(3, 133, tail=0.1), "One-Shot|piano|-|-|-"),
        "x/exact.wav": (w(16, 126), "Audio Loop|-|~126|16|-"),
        "x/Bass one-shot 120bpm.wav": (w(2, 120), "One-Shot|bass|-|-|-"),
        "x/Bass once.wav": (w(4, 120, acid(0, 0, once=True)), "One-Shot|bass|-|-|-"),
        "x/Bass root.wav": (w(8, 110, acid(8, 110, 45)), "Audio Loop|bass|110|8|A?"),
        "x/Bass wrong.wav": (w(3, 97, acid(64, 120), tail=0.2), "One-Shot|bass|-|-|-"),
        "x/Bass waltz.wav": (w(12, 96, acid(12, 96, num=3)), "Audio Loop|bass|96|12|-"),
        "x/Flute tag.wav": (
            w(8, 111, chunk(b"id3 ", id3(TBPM="111", TKEY="Dbm"))),
            "Audio Loop|winds|111|8|C#m",
        ),
        "x/Trumpet tag.flac": (
            flac(round(16 * 60 / 93 * SR), BPM="93", KEY="Eb"),
            "Audio Loop|brass|93|16|Eb?",
        ),
        "x/Sax note.wav": (w(1, 60, smpl(57)), "One-Shot|winds|-|-|A?"),
        "x/Drum Midi.mid": (mid([(0, 0.5, 36)], 98, 1, ch=9), "MIDI Loop|drums|98|4|-"),
        "x/Short.mid": (mid([(0, 0.5, 60), (4.5, 1, 60)], 98, 0), "MIDI Loop|-|98|8|-"),
        "x/oneshot.aif": (aiff(clicks(4, 120), SR, (4, 60, 2, 4, 4, 1)), "One-Shot|-|-|-|C"),
        "x/Piano Minor A minor.wav": (w(4, 100, acid(4, 100)), "Audio Loop|piano|100|4|Am"),
    }
    for n, (b, v) in more.items():
        put(d + "/" + n, b)
        want[os.path.splitext(n)[0]] = v
    # broken files, foreign files, odd names, links, folders without rights
    for n, b in {
        "empty.wav": b"",
        "bad.wav": b"RIFF\xff\xff\xff\xffWAVEfmt \xff\xff\xff\x7f",
        "bad2.wav": b"RIFF1234WAVE" + b"acid\x18\0\0\0" + b"\xff" * 24,
        "bad.aif": b"FORM\0\0\0\0AIFFCOMM\xff\xff\xff\xff",
        "bad.flac": b"fLaC\xff\xff\xff\xff",
        "bad.mid": b"MThd\0\0\0\6\0\1\xff\xff\0\1MTrk\xff\xff\xff\xff\x90\x40",
        "bad2.mid": mid(RIFF)[:60],
        "bad.ogg": b"OggS" + b"\1vorbis" * 9,
        "bad.mp3": b"ID3\3\0\0\x7f\x7f\x7f\x7fTBPM\xff\xff\xff\xff",
        "bad.caf": b"caff" + b"\xff" * 99,
        "notes.txt": b"x",
        "song.rx2": b"CAT x",
        ".hidden.wav": w(8, 120),
        "sub/.git/no.wav": w(8, 120),
        "two\nlines.wav": w(8, 120),
    }.items():
        put(d + "/broken/" + n, b)
    odd = [
        "Quote \" and ' <b>&",
        "semi;colon|pipe#7",
        "$(touch x) `id`",
        "%s %d%%",
        "ümläut 音",
        "-n --help",
        "x" * 200,
    ]
    for n in odd:
        put(d + "/odd/" + n + ".wav", w(4, 120, acid(4, 120)))
    open(os.fsencode(d + "/odd/") + b"bad \xff\xfe utf.wav", "wb").write(w(4, 120, acid(4, 120)))
    os.symlink(d, d + "/odd/again")
    os.symlink("/nowhere", d + "/odd/dead.wav")
    os.makedirs(d + "/locked")
    put(d + "/locked/no.wav", w(4, 120))
    os.chmod(d + "/locked", 0)
    put(d + "/unreadable.wav", w(4, 120))
    os.chmod(d + "/unreadable.wav", 0)
    put(h + "/Samples/Piano Library/Grand.sfz", "<region>")
    put(h + "/Samples/Piano Library/samples/C4.wav", w(1, 60))
    put(h + "/Samples/readme.sfz", "x")
    # folders of the Media Explorer, own folders, a folder inside another one
    put(h + "/exp one/Explorer Loop 100bpm.wav", w(8, 100))
    put(h + "/db/Database Loop 100bpm.wav", w(8, 100))
    put(h + "/it's mine/Own Loop 100bpm.wav", w(8, 100))
    put(
        r.dir + "/MediaDB/00.ReaperFileList",
        f'PATH "{h}/db"\nFILE "{h}/db/Database Loop 100bpm.wav" 1 0 0 0\n',
    )
    before = tree(h)
    with r:
        L = lambda c, t=30: r.lua("local r=reaper " + c, timeout=t)
        r.close_about()
        open(r.dir + "/reaper.ini", "a").write(
            f"\n[reaper_sexplorer]\nNbShortcuts=3\nShortcut0={h}/exp one\nShortcutT0=x\nShortcut1=00.ReaperFileList\nShortcut2={h}/missing\n"
        )
        L(f'LB=dofile("{MOD}")')
        C(
            "places: samples, own loops, those of the Media Explorer",
            L('return table.concat(LB.places(),"|")').split("|")[:9]
            == sorted(
                [
                    h + "/Samples",
                    h + "/Loops",
                    h + "/Documents/My Loops",
                    h + "/exp one",
                    h + "/db",
                    h + "/missing",
                ],
                key=len,
            )
            or set(L('return table.concat(LB.places(),"|")').split("|"))
            == {
                h + "/Samples",
                h + "/Loops",
                h + "/Documents/My Loops",
                h + "/exp one",
                h + "/db",
                h + "/missing",
            },
            L('return table.concat(LB.places(),"|")'),
        )
        scan(r)
        got = {}
        for l in L(SHOW).split("\n"):
            q = l.split("|") if l.count("|") == 7 else l.rsplit("|", 7)
            got[q[0]] = "|".join(q[1:6])
        for n, v in want.items():
            k = n.split("/")[-1]
            C(f"{k}: type, kind, tempo, beats, key", got.get(k) == v, (got.get(k), v))
        C(
            "no broken file, nothing hidden",
            not [
                x
                for x in got
                if x in ("bad", "empty")
                or x in ("empty", ".hidden", "no", "notes", "song", "unreadable")
                or "lines" in x
            ],
            [(x, got[x]) for x in got if "bad" in x],
        )
        C(
            "odd names",
            all(n in got for n in odd) and "bad ?? utf" in got,
            [n[:20] for n in odd if n not in got],
        )
        C(
            "nothing in a name was run",
            not os.path.exists(r.dir + "/x") and not os.path.exists(h + "/x"),
        )
        C(
            "links in circles end, each file once",
            L(
                'local n=0 for _,e in ipairs(LB.list) do if e.name=="Beat One" then n=n+1 end end return n'
            )
            == "1",
        )
        C("samples of an instrument are no one-shots", "C4" not in got)
        C(
            "those of the Media Explorer",
            all(x in got for x in ("Explorer Loop 100bpm", "Database Loop 100bpm")),
        )
        C("nothing was written beside the sounds", tree(h) == before, set(tree(h)) ^ set(before))
        C(
            "no left-over files",
            not [f for f in os.listdir(r.dir + "/Data/ReaPertino") if "find" in f],
            os.listdir(r.dir + "/Data/ReaPertino"),
        )
        # the kept list
        v = L(SHOW)
        n = L("return #LB.list")
        L(
            f'LB=dofile("{MOD}") local e=LB.examine READS=0 WHO="" LB.examine=function(...) READS=READS+1 WHO=WHO..(...) return e(...) end'
        )
        r.lua("LB.scan(true) while LB.version==0 do LB.step(0) end")
        u = L(SHOW)
        C("the kept list is the same at once", u == v, set(u.split("\n")) ^ set(v.split("\n")))
        wait(
            lambda: L("while LB.step(.02) do break end return tostring(LB.scanning())") == "nil", 30
        )
        C(
            "nothing new: no new list, no file is read again",
            L('return LB.version.." "..READS') == "1 0",
            L('return LB.version.." "..READS.." "..WHO'),
        )
        put(d + "/Drums/Beat One.wav", wav(clicks(8, 105), SR, 1, acid(8, 105)))
        os.remove(d + "/x/exact.wav")
        L(f'S2=dofile("{ROOT}/scripts/reapertino_sounds.lua") S2.set_folders{{"{h}/it\'s mine"}}')
        scan(r)
        C(
            "a changed, a new and a missing file",
            L(
                ONE
                + 'return num(one("Beat One").tempo).." "..tostring(one("exact")).." "..num(one("Own Loop 100bpm").tempo).." "..READS'
            )
            == "105 nil 100 2",
            L(ONE + 'return num(one("Beat One").tempo).." "..tostring(one("exact")).." "..READS'),
        )
        f = r.dir + "/Data/ReaPertino/loops.txt"
        b = open(f, "rb").read()
        open(f, "wb").write(
            b[: len(b) // 2] + b"\nrubbish\t\xff\n1 1\tlas\tzzz\t9e9\t\t\t99\t\tx\ty\t/z.wav\n"
        )
        L(f'LB=dofile("{MOD}") LB.scan(true) while LB.version==0 do LB.step(0) end')
        C(
            "a damaged list is no fault",
            int(L("return #LB.list")) > 5 and L("return tostring(LB.fault)") == "nil",
        )
        scan(r)
        C("... and is made whole", L("return #LB.list") == n, (L("return #LB.list"), n))
        # filters, search, order
        S = lambda t, F, *a: L(
            f'local l,found=LB.select({json.dumps(t)},{F}{"".join("," + x for x in a)}) local o={{}} for _,e in ipairs(l) do o[#o+1]=e.name end FOUND=found return table.concat(o,"\\n")'
        ).split("\n")
        C(
            "search: words in any order",
            S("deep am", "{}") == ["Deep Bass 90 Am"]
            and S("BASS deep", "{}") == ["Deep Bass 90 Am"],
            S("deep am", "{}"),
        )
        C("search: signs are signs", S("%s", "{}") == ["%s %d%%"])
        C("search: kind", set(S("voice", "{}")) == {"Oh Yeah 128bpm Fmaj"}, S("voice", "{}"))
        C(
            "loops and one-shots",
            L('return #LB.select("",{what="loops"})+#LB.select("",{what="one-shots"})')
            == L("return #LB.list")
            and "Kick 01" in S("", '{what="one-shots"}')
            and "Kick 01" not in S("", '{what="loops"}'),
        )
        C(
            "kind and type",
            set(S("", '{kind="synth",type="MIDI Loop"}')) == {"Chord Riff"},
            S("", '{kind="synth",type="MIDI Loop"}'),
        )
        C(
            "found: only what the other filters leave",
            L(
                'local k={} for x in pairs(FOUND) do k[#k+1]=x end table.sort(k) return table.concat(k,"|")'
            )
            == "Audio Loop|MIDI Loop|drums|synth",
            L(
                'local k={} for x in pairs(FOUND) do k[#k+1]=x end table.sort(k) return table.concat(k,"|")'
            ),
        )
        C(
            "key: A minor",
            set(S("", "{key=21}"))
            == {"Deep Bass 90 Am", "Piano Minor A minor", "Bass root", "Sax note", "Pad 100 A"},
            S("", "{key=21}"),
        )
        q = set(S("", "{key=21,near=true}"))
        C(
            "related keys: C, E minor, D minor, F, G",
            {"oneshot", "Oh Yeah 128bpm Fmaj", "Deep Bass 90 Am"} <= q
            and not q & {"Chord Riff", "BPM 87.5 Synth F#min"},
            q,
        )
        C(
            "tempo from 86 to 91",
            set(S("", "{low=86,high=91}")) == {"BPM 87.5 Synth F#min", "Deep Bass 90 Am"},
            S("", "{low=86,high=91}"),
        )
        C("one folder", set(S("", f'{{dir="{d}/Bass"}}')) == {"Deep Bass 90 Am", "Acid Line"})
        t = [
            float(x)
            for x in L(
                'local o={} for _,e in ipairs(LB.select("",{what="loops"},"tempo")) do o[#o+1]=e.tempo end return table.concat(o," ")'
            ).split()
        ]
        u = [
            float(x)
            for x in L(
                'local o={} for _,e in ipairs(LB.select("",{what="loops"},"tempo",true)) do o[#o+1]=e.tempo end return table.concat(o," ")'
            ).split()
        ]
        C("by tempo, up and down", t == sorted(t) and u == t[::-1] and len(t) > 20)
        a = S("", "{}", '"key"')
        k = [x for x in a if got.get(x, "-|-").split("|")[-1] != "-"]
        C("by key: those without a key last", a[: len(k)] == k and a != S("", "{}"), a[:4])
        a = S("", "{}", '"name"')
        C(
            "by name, numbers as numbers",
            a == S("", "{}") and a[::-1] == S("", "{}", '"name"', "true"),
        )
        L("S2=nil LB.S=nil")
        L(
            f'local s=dofile("{ROOT}/scripts/reapertino_sounds.lua") s.set_favorite("{d}/Bass/Acid Line.aif",true) LB=loadfile("{MOD}")(s)'
        )
        scan(r)
        C(
            "favorites",
            S("", "{fav=true}") == ["Acid Line"] and S("", "{}", '"fav"')[0] == "Acid Line",
        )
        C(
            "related keys of C: C F G, Dm Em Am",
            L(
                'local o={} for k=0,23 do if LB.fits(k,0,true) then o[#o+1]=k end end return table.concat(o," ")'
            )
            == "0 5 7 14 16 21",
            L(
                'local o={} for k=0,23 do if LB.fits(k,0,true) then o[#o+1]=k end end return table.concat(o," ")'
            ),
        )
        C(
            "keys: the shorter way",
            L(
                'return table.concat({LB.shift(21,0),LB.shift(12,0),LB.shift(5,0),LB.shift(0,7),LB.shift(33,0),LB.shift(nil,3) or "-"}," ")'
            )
            == "0 -3 -5 -5 3 0",
            L(
                'return table.concat({LB.shift(21,0),LB.shift(12,0),LB.shift(5,0),LB.shift(0,7),LB.shift(33,0),LB.shift(nil,3) or "-"}," ")'
            ),
        )
        os.chmod(d + "/locked", 0o755)


def test_many(T):
    """50,000 files: REAPER never stands still, the second start is quick"""
    r = lab(sws=True)
    h = r.dir + "/home"
    C = T.check
    b = wav(array.array("h", [0] * 200), SR, 1)
    b = b[:40] + struct.pack("<I", SR * 4) + b[44:]
    for i in range(250):
        p = f"{h}/Samples/Pack {i % 50}/{('Drums', 'Bass', 'Synth', 'Vocals', 'FX')[i % 5]} {i}"
        os.makedirs(p)
        for j in range(200):
            open(f"{p}/Loop {i * 200 + j} {80 + j % 60}bpm {'CDEFGA'[j % 6]}m.wav", "wb").write(b)
    with r:
        L = lambda c, t=60: r.lua("local r=reaper " + c, timeout=t)
        r.close_about()
        RUN = (
            """LB=nil collectgarbage() LB=dofile("%s") LONG=0 T0=r.time_precise() FIRST=nil DONE=nil LB.scan(true) local function f() local t,c=r.time_precise(),os.clock() local go=LB.step(.008) LONG=math.max(LONG,math.min(r.time_precise()-t,os.clock()-c)) if LB.version>0 and not FIRST then FIRST=t-T0 end if go then r.defer(f) else DONE=r.time_precise()-T0 end end f()"""
            % MOD
        )
        L(RUN)
        T.until(
            "50,000 files are found and read",
            lambda: L("return tostring(DONE)") != "nil",
            lambda: L("return tostring(LB.scanning())"),
            240,
        )
        q = L(
            'return ("%d files, %.1f s, longest step %.0f ms, %.0f MB"):format(#LB.list,DONE,LONG*1000,collectgarbage("count")/1024)'
        )
        print("  ", q)
        C("all of them", L("return #LB.list") == "50000", q)
        C("no step longer than 250 ms", float(L("return LONG")) < 0.25, q)
        L(RUN)
        T.until("second start", lambda: L("return tostring(DONE)") != "nil", timeout=120)
        q = L(
            'return ("list after %.1f s, all looked at after %.1f s, longest step %.0f ms"):format(FIRST,DONE,LONG*1000)'
        )
        print("  ", q)
        C(
            "the list is there within 6 s, REAPER never stands still",
            float(L("return FIRST")) < 6
            and float(L("return LONG")) < 0.25
            and L("return LB.version") == "1",
            q,
        )
        q = float(
            L(
                'local t=r.time_precise() for i=1,5 do LB.select("loop "..i,{what="loops",low=90,high=120},"tempo") end return (r.time_precise()-t)/5*1000'
            )
        )
        print(f"   a search {q:.0f} ms")
        C("a search takes less than 150 ms", q < 150, q)


def onsets(p, low=0.12):
    """where the clicks begin in a rendered file, in seconds"""
    b = open(p, "rb").read()
    at = 12
    F = None
    while at + 8 <= len(b):
        i, n = b[at : at + 4], struct.unpack("<I", b[at + 4 : at + 8])[0]
        if i == b"fmt ":
            F = struct.unpack("<HHIIHH", b[at + 8 : at + 24])
        if i == b"data":
            d = b[at + 8 : at + 8 + n]
        at += 8 + n + (n & 1)
    ch, sr, w = F[1], F[2], F[5] // 8
    v = [
        abs(int.from_bytes(d[k : k + w], "little", signed=True)) / (1 << (8 * w - 1))
        for k in range(0, len(d) - w + 1, ch * w)
    ]
    o = []
    last = -9
    for k, x in enumerate(v):
        if x > low and k / sr - last > 0.06:
            o.append(k / sr)
        if x > low:
            last = k / sr
    return o, len(v) / sr


def render(r, a, b, name="out"):
    f = f"{r.dir}/render/{name}.wav"
    os.makedirs(os.path.dirname(f), exist_ok=True)
    if os.path.exists(f):
        os.remove(f)
    r.lua(
        f'''local r=reaper r.GetSetProjectInfo_String(0,"RENDER_FILE","{r.dir}/render",true) r.GetSetProjectInfo_String(0,"RENDER_PATTERN","{name}",true) r.GetSetProjectInfo_String(0,"RENDER_FORMAT","ZXZhdxgAAA==",true)
      r.GetSetProjectInfo(0,"RENDER_SETTINGS",0,true) r.GetSetProjectInfo(0,"RENDER_BOUNDSFLAG",0,true) r.GetSetProjectInfo(0,"RENDER_STARTPOS",{a},true) r.GetSetProjectInfo(0,"RENDER_ENDPOS",{b},true) r.GetSetProjectInfo(0,"RENDER_SRATE",44100,true) r.GetSetProjectInfo(0,"RENDER_CHANNELS",1,true) r.Main_OnCommand(42230,0)''',
        timeout=60,
    )
    wait(lambda: os.path.exists(f) and os.path.getsize(f) > 1000, 20)
    time.sleep(0.3)
    return onsets(f)


STATE = """local o={} for i=0,r.CountTracks(0)-1 do local t=r.GetTrack(0,i) local _,n=r.GetTrackName(t) local l={} for j=0,r.CountTrackMediaItems(t)-1 do local it=r.GetTrackMediaItem(t,j) local k=r.GetActiveTake(it) local v=function(x) return r.GetMediaItemInfo_Value(it,x) end
  l[#l+1]=("%s@%.4f+%.4f x%.5f p%d%s"):format(k and r.GetTakeName(k) or "-",v"D_POSITION",v"D_LENGTH",k and r.GetMediaItemTakeInfo_Value(k,"D_PLAYRATE") or 0,k and r.GetMediaItemTakeInfo_Value(k,"D_PITCH") or 0,r.IsMediaItemSelected(it) and "*" or "") end o[#o+1]=n..(r.IsTrackSelected(t) and "*" or "")..": "..table.concat(l,", ") end return table.concat(o,"\\n")"""


def test_place(T):
    r = lab(sws=True)
    h = r.dir + "/home"
    d = h + "/Samples/Pack"
    C = T.check
    library(d)
    put(d + "/Drums/Rounded 93bpm.wav", wav(clicks(16, 92.8)))
    put(d + "/Drums/Tail 110bpm loop.wav", wav(clicks(8, 110, tail=0.8)))
    put(d + "/Drums/Waltz 90bpm.wav", wav(clicks(12, 90), SR, 1, acid(12, 90, num=3)))
    before = tree(d)
    with r:
        L = lambda c, t=30: r.lua("local r=reaper " + c, timeout=t)
        r.close_about()
        L(f'LB=dofile("{MOD}")')
        scan(r)
        L(
            "GET=function(n) for _,e in ipairs(LB.list) do if e.name==n then return e end end end PUT=function(n,t,p,...) return LB.place(GET(n),t,p,...) end"
        )
        state = lambda: L(STATE)
        clear = lambda: L(
            "for i=r.CountTracks(0)-1,0,-1 do r.DeleteTrack(r.GetTrack(0,i)) end LB.opt.tempo=true LB.opt.key=false r.SetEditCurPos(0,false,false)"
        )

        def lands(what, name, beats, bpm, at, tol=0.012):
            clear()
            q = L(
                f'r.SetCurrentBPM(0,{bpm},false) local it,t=PUT("{name}",nil,{at}) if not it then return t end return r.GetMediaItemInfo_Value(it,"D_LENGTH")'
            )
            want = [at + b * 60 / bpm for b in range(beats)]
            o, _ = render(r, 0, at + beats * 60 / bpm + 1.5)
            C(
                what + ": exact length",
                q.replace(".", "", 1).isdigit() and abs(float(q) - beats * 60 / bpm) < 1e-6,
                q,
            )
            w = max([abs(a - b) for a, b in zip(o, want)] or [9])
            C(
                what + f": every click on its beat (at most {w * 1000:.1f} ms beside it)",
                len(o) == len(want) and w < tol,
                (o, want),
            )

        lands("100 at 100", "Beat One", 8, 100, 2.4, 0.0005)
        lands("100 at 120", "Beat One", 8, 120, 2.0)
        lands("100 at 80", "Beat One", 8, 80, 3.0)
        lands("124 at 97.3", "House 124bpm", 16, 97.3, 0)
        lands("a tempo rounded in the name", "Rounded 93bpm", 16, 120, 2.0)
        lands("a tail is cut", "Tail 110bpm loop", 8, 120, 2.0)
        lands("three beats in a bar", "Waltz 90bpm", 12, 120, 1.5)
        # what else is true of the region
        clear()
        L('r.SetCurrentBPM(0,120,false) IT,TR=PUT("Beat One",nil,2)')
        v = L(
            'local tk=r.GetActiveTake(IT) local v=function(x) return r.GetMediaItemInfo_Value(IT,x) end return table.concat({v"D_FADEINLEN",v"D_FADEOUTLEN",v"B_LOOPSRC",v"C_BEATATTACHMODE",r.GetMediaItemTakeInfo_Value(tk,"B_PPITCH"),r.GetTakeName(tk),select(2,r.GetTrackName(TR))}," ")'
        )
        C(
            "no fades, no repeat, follows the tempo, keeps its pitch, has the name",
            v == "0.0 0.0 0.0 1.0 1.0 Beat One Beat One",
            v,
        )
        C(
            "the file stays where it is",
            L("return r.GetMediaSourceFileName(r.GetMediaItemTake_Source(r.GetActiveTake(IT)))")
            == d + "/Drums/Beat One.wav",
        )
        L("r.SetCurrentBPM(0,90,true)")
        o, _ = render(r, 0, 9)
        want = [4 * 60 / 90 + b * 60 / 90 for b in range(8)]
        C(
            "another tempo later: still on the beats",
            len(o) == 8 and max(abs(a - b) for a, b in zip(o, want)) < 0.015,
            (o, want),
        )
        L("r.SetCurrentBPM(0,120,false) r.SetTempoTimeSigMarker(0,-1,4,-1,-1,60,0,0,false)")
        clear()
        L('IT=PUT("House 124bpm",nil,2)')
        C(
            "over a change of tempo: ends on its bar",
            abs(float(L('return r.GetMediaItemInfo_Value(IT,"D_LENGTH")')) - (2 + 12)) < 1e-4,
            state(),
        )
        L(
            "for i=r.CountTempoTimeSigMarkers(0)-1,0,-1 do r.DeleteTempoTimeSigMarker(0,i) end r.SetCurrentBPM(0,120,false)"
        )
        # own tempo, one-shot, key
        clear()
        L('LB.opt.tempo=false PUT("Beat One",nil,1) LB.opt.tempo=true PUT("Kick 01",nil,1)')
        v = L(
            'local o={} for i=0,1 do o[i+1]=r.GetMediaItemInfo_Value(r.GetMediaItem(0,i),"C_BEATATTACHMODE") end return table.concat(o," ")'
        )
        C("... only its place follows the tempo, not its length", v == "2.0 2.0", v)
        C(
            "its own tempo; a one-shot keeps its length",
            state()
            == "Beat One: Beat One@1.0000+4.8000 x1.00000 p0\nKick 01*: Kick 01@1.0000+0.2500 x1.00000 p0*",
            state(),
        )
        clear()
        L(
            'r.SetProjExtState(0,"ReaPertino","key","2") LB.opt.key=true PUT("Deep Bass 90 Am",nil,0) PUT("Beat One",nil,0) PUT("Oh Yeah 128bpm Fmaj",nil,0)'
        )
        q = state()
        C(
            "project in D: A minor goes up 2, F down 3, drums stay",
            "p2" in q.split("\n")[0] and "p0" in q.split("\n")[1] and "p-3" in q.split("\n")[2],
            q,
        )
        L('r.SetProjExtState(0,"ReaPertino","key","")')
        # MIDI: notes in the project, not a link to the user's file
        clear()
        v = L(
            'IT,TR=PUT("Chord Riff",nil,2) local tk=r.GetActiveTake(IT) local _,n=r.MIDI_CountEvts(tk) local o={r.TakeIsMIDI(tk),n,r.GetMediaItemInfo_Value(IT,"D_LENGTH")} for i=0,2 do local _,_,_,a,b,_,p=r.MIDI_GetNote(tk,i) o[#o+1]=("%.3f/%.3f/%d"):format(r.MIDI_GetProjTimeFromPPQPos(tk,a),r.MIDI_GetProjTimeFromPPQPos(tk,b),p) end for i=1,#o do o[i]=tostring(o[i]) end return table.concat(o," ")'
        )
        C(
            "MIDI: all notes at the tempo of the project",
            v == "true 16 4.0 2.000/2.200/48 2.250/2.450/51 2.500/2.700/54",
            v,
        )
        C(
            "... without a link to the file",
            ".mid"
            not in L('local _,s=r.GetTrackStateChunk(TR,"",false) return s:match("<SOURCE.*")'),
        )
        # places: which track, why not
        W = lambda t, n: L(f'return LB.why_not(r.GetTrack(0,{t}),GET("{n}")) or "-"')
        clear()
        L("""for i=0,5 do r.InsertTrackAtIndex(i,true) end local T=function(i) return r.GetTrack(0,i) end for i,n in ipairs{"Audio","Synth","Stack","Child","Locked","Frozen"} do r.GetSetMediaTrackInfo_String(T(i-1),"P_NAME",n,true) end
          r.TrackFX_AddByName(T(1),"ReaSynth",false,-1) r.SetMediaTrackInfo_Value(T(2),"I_FOLDERDEPTH",1) r.SetMediaTrackInfo_Value(T(3),"I_FOLDERDEPTH",-1) r.SetOnlyTrackSelected(T(4)) r.Main_OnCommand(41314,0)""")
        C("fit: audio track", W(0, "Beat One") == "-" and W(0, "Kick 01") == "-")
        C("no audio on an instrument", "audio track" in W(1, "Beat One"), W(1, "Beat One"))
        C(
            "MIDI only on an instrument",
            W(1, "Chord Riff") == "-" and "instrument" in W(0, "Chord Riff"),
            W(0, "Chord Riff"),
        )
        C("a locked track says no", "locked" in W(4, "Beat One"), W(4, "Beat One"))
        n = L(
            'r.SetOnlyTrackSelected(r.GetTrack(0,5)) PUT("Kick 01",r.GetTrack(0,5),0) r.Main_OnCommand(41223,0) return r.GetMediaTrackInfo_Value(r.GetTrack(0,5),"I_FREEZECOUNT")'
        )
        T.until(
            "a frozen track says no",
            lambda: "frozen" in W(5, "Beat One"),
            lambda: (n, W(5, "Beat One")),
            10,
        )
        q = state()
        v = L('local a,b=PUT("Beat One",r.GetTrack(0,4),0) return tostring(a).." "..tostring(b)')
        C("nothing happens there", v.startswith("nil") and state() == q, v)
        C(
            "selected track: fit, not fit, head of a stack",
            L(
                'local o={} for i=0,5 do r.SetOnlyTrackSelected(r.GetTrack(0,i)) o[#o+1]=(LB.track_for(GET("Beat One")) and "a" or "-")..(LB.track_for(GET("Chord Riff")) and "m" or "-")..LB.behind() end return table.concat(o," ")'
            )
            == "a-1 -m2 --3 a-4 --5 --6",
            L(
                'local o={} for i=0,5 do r.SetOnlyTrackSelected(r.GetTrack(0,i)) o[#o+1]=(LB.track_for(GET("Beat One")) and "a" or "-")..(LB.track_for(GET("Chord Riff")) and "m" or "-")..LB.behind() end return table.concat(o," ")'
            ),
        )
        # room, lanes, damaged and missing files
        clear()
        L(
            'r.InsertTrackAtIndex(0,true) if r.GetToggleCommandState(41117)==0 then r.Main_OnCommand(41117,0) end PUT("House 124bpm",r.GetTrack(0,0),0) PUT("Kick 01",r.GetTrack(0,0),2)'
        )
        q = state()
        C(
            '"trim content behind": room is made, the rest stays',
            q.count("@") == 3
            and "@0.0000+2.0000" in q
            and "@2.0000+0.2500" in q
            and "@2.2500+5.7500" in q,
            q,
        )
        L('r.Main_OnCommand(41117,0) PUT("Kick 01",r.GetTrack(0,0),0)')
        C(
            "without it nothing is cut",
            state().count("@") == 4 and "@0.0000+2.0000" in state(),
            state(),
        )
        clear()
        v = L(
            'r.InsertTrackAtIndex(0,true) local t=r.GetTrack(0,0) r.SetMediaTrackInfo_Value(t,"I_FREEMODE",2) r.UpdateTimeline() for i=1,2 do local it=r.AddMediaItemToTrack(t) r.SetMediaItemInfo_Value(it,"D_LENGTH",1) r.SetMediaItemInfo_Value(it,"I_FIXEDLANE",i-1) end r.UpdateTimeline() r.SetMediaTrackInfo_Value(t,"C_LANEPLAYS:1",1) r.UpdateTimeline() local it=PUT("Kick 01",t,2) r.UpdateTimeline() return r.GetMediaTrackInfo_Value(t,"C_LANEPLAYS:1").." "..r.GetMediaItemInfo_Value(it,"I_FIXEDLANE")'
        )
        C("a track with lanes: into the lane that plays", v.split()[1] == "1.0" and v[0] != "0", v)
        os.rename(d + "/Drums/Beat One.wav", d + "/x")
        q = state()
        v = L('local a,b=PUT("Beat One",nil,0) return tostring(a).." "..tostring(b)')
        C("a file that is gone: a word, no empty track", "gone" in v and state() == q, v)
        os.rename(d + "/x", d + "/Drums/Beat One.wav")
        # REAPER's own setting: copy into the project, only when it has a folder
        os.makedirs(h + "/song")
        open(h + "/song/song.rpp", "w").write('<REAPER_PROJECT 0.1 "7.0" 1\n>\n')
        L(
            f'r.Main_openProject("noprompt:{h}/song/song.rpp") if r.GetToggleCommandState(40263)==0 then r.Main_OnCommand(40263,0) end'
        )
        src = "return r.GetMediaSourceFileName(r.GetMediaItemTake_Source(r.GetActiveTake(IT)))"
        L('IT=PUT("Beat One",nil,0) IT=PUT("Beat One",nil,8)')
        q = L(src)
        C(
            'with "copy imported media": once in the folder of the project',
            q.startswith(h + "/song/")
            and q.endswith("/Beat One.wav")
            and open(q, "rb").read() == open(d + "/Drums/Beat One.wav", "rb").read()
            and sum("Beat One" in x and x.endswith(".wav") for x in tree(h + "/song")) == 1,
            (q, tree(h + "/song")),
        )
        L('r.Main_OnCommand(40263,0) IT=PUT("House 124bpm",nil,0)')
        C("without it: where it is", L(src) == d + "/Drums/House 124bpm.wav", L(src))
        T.until(
            "its waveform is made",
            lambda: L("LB.finish_peaks(.05) return tostring(LB.peaks)") == "nil",
        )
        C(
            "the sounds are as before",
            [x for x in tree(d) if not x.endswith(".reapeaks")] == before
            and all(open(d + x, "rb").read(4) in (b"RIFF", b"FORM", b"MThd") for x in before),
            set(tree(d)) ^ set(before),
        )


def test_sound(T):
    """preview, the picture of the sound, and regions that become loops"""
    r = lab(sws=True)
    h = r.dir + "/home"
    d = h + "/Samples/Pack"
    C = T.check
    library(d)
    put(d + "/broken.wav", wav(clicks(4, 120)))
    before = tree(d)
    with r:
        L = lambda c, t=30: r.lua("local r=reaper " + c, timeout=t)
        r.close_about()
        L(f'LB=dofile("{MOD}")')
        scan(r)
        L(
            "GET=function(n) for _,e in ipairs(LB.list) do if e.name==n then return e end end end PUT=function(n,t,p,...) return LB.place(GET(n),t,p,...) end RUN=true function WATCH() LB.watch() if RUN then r.defer(WATCH) end end WATCH()"
        )
        play = lambda n, f="nil": L(
            f'local ok,why=LB.play(GET("{n}"),{f}) return tostring(ok).." "..tostring(why)'
        )
        now = lambda: L('return LB.playing() and LB.playing().name or "-"')
        pos = lambda: float(L("return LB.position()"))
        L("r.SetCurrentBPM(0,120,false)")
        undo = L("return tostring(r.Undo_CanUndo2(0))..r.IsProjectDirty(0)")
        a = play("Beat One")
        t = time.time()
        C("a loop plays", a == "true nil" and now() == "Beat One", a)
        T.until("it moves on", lambda: pos() > 0.1, pos)
        p = []
        t0 = time.time()
        while time.time() - t0 < 4.6:
            p.append((time.time() - t0, pos()))
            time.sleep(0.05)
        v = [(b[1] - a[1]) % 1 for a, b in zip(p, p[1:])]
        C(
            "... again and again, 4 s for its two bars at 120",
            now() == "Beat One" and abs(sum(v) - p[-1][0] / 4) < 0.06,
            (sum(v), p[-1][0] / 4),
        )
        a = pos()
        L("r.SetCurrentBPM(0,60,false)")
        time.sleep(0.3)
        t0 = time.time()
        a = pos()
        time.sleep(1)
        b = (pos() - a) % 1 / (time.time() - t0)
        C("follows the tempo at once", abs(b * 8 - 1) < 0.12, b * 8)
        L("r.SetCurrentBPM(0,120,false)")
        L("LB.stop()")
        C("stops", now() == "-" and pos() == 0)
        play("Kick 01")
        T.until("a one-shot ends by itself", lambda: now() == "-", now, 5)
        play("Beat One", "0.5")
        C("from the middle", 0.49 < pos() < 0.62, pos())
        L("LB.set_volume(.3)")
        C("volume", L("return LB.opt.volume") == "0.3")
        L("LB.set_volume(1)")
        # with the project: on its bar, and again when it starts
        L("LB.stop() r.SetEditCurPos(0,false,false) r.Main_OnCommand(1007,0)")
        T.until(
            "the project plays", lambda: float(L("return r.GetPlayPosition()")) > 0.6, timeout=8
        )
        C(
            "listening changes nothing in the project",
            L("return tostring(r.Undo_CanUndo2(0))..r.IsProjectDirty(0)") == undo
            or L("return r.CountTracks(0)..r.CountMediaItems(0)") == "00"
            and "Loop" not in L("return tostring(r.Undo_CanUndo2(0))"),
        )
        play("Beat One")
        T.until("the loop begins", lambda: pos() > 0.02, pos, 5)
        g = L('local a,b=LB.position()*4,r.GetPlayPosition() return ("%.4f %.4f"):format(a,b)')
        a, b = map(float, g.split())
        C("in time with the bar of the project", min((b - a) % 2, 2 - (b - a) % 2) < 0.09, (a, b))
        L("r.Main_OnCommand(1016,0)")
        time.sleep(0.2)
        C("goes on when the project stops", now() == "Beat One", now())
        L(
            'r.InsertTrackAtIndex(0,true) r.SetMediaTrackInfo_Value(r.GetTrack(0,0),"I_RECARM",1) r.GetSetProjectInfo_String(0,"RECORD_PATH","%s/rec",true) r.Main_OnCommand(1013,0)'
            % r.dir
        )
        T.until("recording ends it", lambda: now() == "-", now, 8)
        C("... and nothing begins meanwhile", "recording" in play("Beat One"), play("Beat One"))
        L("r.Main_OnCommand(40668,0)")
        T.until("recording is over", lambda: L("return r.GetPlayState()&4") == "0", timeout=8)
        L("for i=r.CountTracks(0)-1,0,-1 do r.DeleteTrack(r.GetTrack(0,i)) end")
        C(
            "MIDI without an instrument: a word",
            "instrument track" in play("Chord Riff"),
            play("Chord Riff"),
        )
        L(
            'r.InsertTrackAtIndex(0,true) local t=r.GetTrack(0,0) r.TrackFX_AddByName(t,"ReaSynth",false,-1) r.SetOnlyTrackSelected(t)'
        )
        C("MIDI through the selected instrument", play("Chord Riff") == "true nil")
        T.until(
            "... is heard",
            lambda: float(L("return r.Track_GetPeakInfo(r.GetTrack(0,0),0)")) > 0.01,
            timeout=4,
        )
        a = pos()
        t0 = time.time()
        time.sleep(1)
        b = (pos() - a) % 1 / (time.time() - t0)
        C("... in the tempo of the project", abs(b * 4 - 1) < 0.12, b * 4)
        L("r.DeleteTrack(r.GetTrack(0,0))")
        T.until("its track goes: it ends", lambda: now() == "-", now, 4)
        play("Beat One")
        L("r.Main_OnCommand(40859,0)")
        T.until("another project: it ends", lambda: now() == "-", now, 4)
        L("r.Main_OnCommand(40860,0)")
        os.rename(d + "/broken.wav", d + "/y")
        C("a file that is gone: a word", "gone" in play("broken"), play("broken"))
        open(d + "/broken.wav", "w").write("nothing")
        C("a broken file: a word", "cannot play" in play("broken"), play("broken"))
        os.remove(d + "/broken.wav")
        os.rename(d + "/y", d + "/broken.wav")
        L("LB.can_play=false")
        C("without SWS: a word", "SWS" in play("Beat One"))
        L("LB.can_play=true")
        # picture
        L('W=nil LB.wave(GET("Beat One"))')
        T.until(
            "the picture of a loop",
            lambda: L('LB.build(.02) W=LB.wave(GET("Beat One")) return tostring(W~=nil)') == "true",
        )
        v = [float(x) for x in L('return table.concat(W.hi," ")').split()]
        C(
            "... has its eight clicks",
            len(v) == 400
            and [i for i in range(400) if v[i] > 0.3 and (i == 0 or v[i - 1] <= 0.3)]
            == [i * 50 for i in range(8)],
            [i for i in range(400) if v[i] > 0.3],
        )
        C("... the notes of a MIDI loop", L('return #LB.wave(GET("Chord Riff")).notes') == "16")
        L('LB.wave(GET("Deep Bass 90 Am")) LB.build(0) LB.drop_wave()')
        C(
            "nothing is left beside the sounds or in our folder",
            tree(d) == before and not [x for x in tree(r.dir + "/Data/ReaPertino") if "wave/" in x],
            [x for x in tree(r.dir + "/Data/ReaPertino")],
        )

        # regions become loops
        def out(name, kind, key):
            L(
                f'local d,why=LB.describe(IT) if not d then error(why) end LB.export(d,"{name}",{kind},{key})'
            )
            T.until(
                f"{name} is written",
                lambda: (
                    L('return LB.export_step(.05) and "x" or tostring(LB.exported~=nil)')
                    in ("x", "true")
                ),
                timeout=20,
            )
            return L("return LB.exported.path or LB.exported.why")

        L('IT=PUT("Beat One",nil,2) r.SetMediaItemInfo_Value(IT,"D_FADEOUTLEN",.01)')
        q = L(
            'local d=LB.describe(IT) return table.concat({d.name,d.beats,("%.3f"):format(d.tempo),tostring(d.loop),d.kind},"|")'
        )
        C("what a region is", q == "Beat One|8|120.000|true|drums", q)
        p = out("My Beat", '"drums"', 14)
        C("in the folder of its kind", p == h + "/Documents/My Loops/Drums/My Beat.wav", p)
        o, n = onsets(p)
        C(
            "its clicks at the new tempo",
            len(o) == 8
            and max(abs(a - i * 0.5) for i, a in enumerate(o)) < 0.012
            and abs(n - 4) < 1e-4,
            (o, n),
        )

        def peak(p, t):  # the loudest value within 60 ms from t
            w = wave.open(p)
            w.setpos(int(t * w.getframerate()))
            b = w.readframes(int(0.06 * w.getframerate()))
            w.close()
            return max(
                abs(int.from_bytes(b[i : i + 3], "little", signed=True))
                for i in range(0, len(b) - 2, 3)
            )

        L('r.SetMediaItemInfo_Value(IT,"D_VOL",.5) r.SetMediaItemInfo_Value(IT,"D_FADEINLEN",1)')
        u = out("Quiet", "nil", "nil")
        a = [peak(u, t) / peak(p, t) for t in (0.5, 2.0)]
        C(
            "its volume and its fade are in the loop",
            abs(a[0] - 0.375) < 0.02 and abs(a[1] - 0.5) < 0.01,
            a,
        )
        L('r.SetMediaItemInfo_Value(IT,"D_VOL",1) r.SetMediaItemInfo_Value(IT,"D_FADEINLEN",0)')
        v = L(
            f'local e=LB.examine("{p}",{os.path.getsize(p)},"{h}/Documents/My Loops") return table.concat({{LB.type_of(e),e.tempo,e.beats,LB.key_name(e.key),e.kind,tostring(e.guess)}},"|")'
        )
        C("read again: tempo, beats, key", v == "Audio Loop|120.0|8|Dm|drums|nil", v)
        C(
            "REAPER reads its tempo too",
            L(
                f'local s=r.PCM_Source_CreateFromFileEx("{p}",true) local _,v=r.GetMediaFileMetadata(s,"Generic:BPM") r.PCM_Source_Destroy(s) return v'
            ).startswith("120"),
        )
        C(
            "the same name once more gets a number",
            out("My Beat", '"drums"', "nil").endswith("/My Beat 2.wav"),
        )
        L('IT=PUT("Chord Riff",nil,2)')
        p = out("My Riff", "nil", 12)
        v = L(
            f'local e=LB.examine("{p}",{os.path.getsize(p)},"{h}") local w=LB.wave(e) local n=w.notes[3] return table.concat({{e.tempo,e.beats,LB.key_name(e.key),#w.notes,("%.3f"):format(n[1]),("%.3f"):format(n[2]),n[3]}},"|")'
        )
        C("MIDI: tempo, bars, key and notes", v == "120.0|8|Cm|16|1.000|0.400|54", v)
        L('r.SetMediaItemInfo_Value(IT,"D_LENGTH",1)')
        p = out("Half", "nil", "nil")
        C(
            "only what the region shows",
            L(f'local e=LB.examine("{p}",{os.path.getsize(p)},"{h}") return #LB.wave(e).notes')
            == "4",
        )
        L("IT=r.AddMediaItemToTrack(r.GetTrack(0,0))")
        C(
            "an empty region: a word",
            L("local d,why=LB.describe(IT) return tostring(why)") == "This region is empty.",
        )
        scan(r)
        C(
            "they are in the list",
            L('return GET("My Riff") and GET("My Beat 2") and "yes" or "no"') == "yes",
        )
        L("RUN=false LB.stop()")


def engine(r):
    """the engine alone in a started lab, with a few words for the project"""
    L = lambda c, t=30: r.lua("local r=reaper " + c, timeout=t)
    r.close_about()
    L(f'LB=dofile("{MOD}")')
    scan(r)
    L(
        """GET=function(n) for _,e in ipairs(LB.list) do if e.name==n then return e end end error("no loop "..n) end PUT=function(n,t,p,...) return LB.place(GET(n),t,p,...) end
      EMPTY=function() for i=r.CountTracks(0)-1,0,-1 do r.DeleteTrack(r.GetTrack(0,i)) end for i=r.CountTempoTimeSigMarkers(0)-1,0,-1 do r.DeleteTempoTimeSigMarker(0,i) end r.SetCurrentBPM(0,120,false) r.SetEditCurPos(0,false,false) LB.opt.tempo=true LB.opt.key=false end
      AT=function(t,bpm,line,num,den) r.SetTempoTimeSigMarker(0,-1,t,-1,-1,bpm,num or 0,den or 0,line or false) end ALL=function() r.SelectAllMediaItems(0,true) end Q=function(q) return r.TimeMap2_QNToTime(0,q) end
      RULE=function(id,v) if (r.GetToggleCommandState(id)==1)~=v then r.Main_OnCommand(id,0) end end""".replace(
            "\n", " "
        )
    )
    return L


def samples(p):
    """a WAV file as whole numbers: values one after the other, largest possible value, channels, rate"""
    b = open(p, "rb").read()
    at = 12
    while at + 8 <= len(b):
        i, n = b[at : at + 4], struct.unpack("<I", b[at + 4 : at + 8])[0]
        if i == b"fmt ":
            F = struct.unpack("<HHIIHH", b[at + 8 : at + 24])
        if i == b"data":
            d = b[at + 8 : at + 8 + n]
        at += 8 + n + (n & 1)
    w = F[5] // 8
    return (
        [int.from_bytes(d[k : k + w], "little", signed=True) for k in range(0, len(d) - w + 1, w)],
        1 << (8 * w - 1),
        F[1],
        F[2],
    )


def test_tempo(T):
    """a loop follows the tempo of the project inside the region as well: every click of a rendered file against the beats of the project"""
    r = lab(sws=True, ini={"undomaxmem": 50})
    h = r.dir + "/home"
    d = h + "/Samples/Pack"
    C = T.check
    library(d)
    put(d + "/Drums/Seven 120bpm.wav", wav(clicks(7, 120), SR, 1, acid(7, 120, num=7)))
    put(d + "/Drums/Waltz 90bpm.wav", wav(clicks(12, 90), SR, 1, acid(12, 90, num=3)))
    with r:
        L = engine(r)
        P = "EMPTY() r.InsertTrackAtIndex(0,true) TR=r.GetTrack(0,0) "
        H = 'IT=PUT("House 124bpm",TR,Q(4)) r.UpdateTimeline() '
        JUMP = "AT(4,60) "
        RAMP = "AT(0,120,true) AT(8,80) "
        MANY = "AT(4,124) AT(6,100) AT(7.7,140) "
        items = lambda: L(
            'local o={} for i=0,r.CountMediaItems(0)-1 do local it=r.GetMediaItem(0,i) o[#o+1]=("%.4f+%.4f"):format(r.GetMediaItemInfo_Value(it,"D_POSITION"),r.GetMediaItemInfo_Value(it,"D_LENGTH")) end return table.concat(o," ")'
        )

        def beats(what, starts=(4,), n=16, tol=0.004, low=0.12):
            g = sorted(
                float(x)
                for q in starts
                for x in L(
                    f'local o={{}} for b=0,{n - 1} do o[#o+1]=Q({q}+b) end return table.concat(o," ")'
                ).split()
            )
            render(r, 0, g[-1] + 0.6)
            o, _ = onsets(r.dir + "/render/out.wav", low)
            w = max([abs(a - b) for a, b in zip(o, g)] or [9])
            C(
                f"{what}: every click on its beat ({w * 1000:.0f} ms)",
                len(o) == len(g) and w < tol,
                [round((a - b) * 1000) for a, b in zip(o, g)],
            )

        for what, m in (("one change inside", JUMP), ("several changes", MANY), ("a ramp", RAMP)):
            L(P + m + H)
            beats(what, tol=0.018 if m == RAMP else 0.004)
            q = items()
            a = float(L("return Q(20)-Q(4)"))
            C("... ends on its bar", abs(float(q.split("+")[1]) - a) < 1e-3, (q, a))
        L(P + H + 'r.Undo_OnStateChange("before")')
        n = items()
        L("r.Undo_BeginBlock2(0) " + JUMP + 'r.UpdateTimeline() r.Undo_EndBlock2(0,"tempo",-1)')
        beats("a change that comes later")
        L("r.Undo_DoUndo2(0)")
        C("undone: the region as before", items() == n, (n, items()))
        beats("... and its clicks")
        L("r.Undo_DoRedo2(0)")
        beats("done again")
        L("r.SetTempoTimeSigMarker(0,0,4,-1,-1,90,0,0,false) r.UpdateTimeline()")
        beats("the change is changed")
        L("r.DeleteTempoTimeSigMarker(0,0) r.UpdateTimeline()")
        beats("... and taken away")
        L("r.SetCurrentBPM(0,97,true)")
        beats("another tempo for all")
        L(P + JUMP + H + "ALL() r.SetEditCurPos(Q(13),false,false) r.Main_OnCommand(40012,0)")
        C("split: two regions", len(items().split()) == 2, items())
        beats("split at a beat", low=0.05)
        L(
            P
            + JUMP
            + H
            + "ALL() r.SetEditCurPos(Q(20),false,false) r.SetOnlyTrackSelected(TR) r.SetCursorContext(1,nil) r.Main_OnCommand(40698,0) r.Main_OnCommand(42398,0)"
        )
        beats("copied behind the change", (4, 20))
        L(P + JUMP + H + "ALL() r.Main_OnCommand(41295,0)")
        beats("duplicated", (4, 20))
        L(
            P
            + H
            + 'r.SetMediaItemInfo_Value(IT,"B_LOOPSRC",1) r.SetMediaItemInfo_Value(IT,"D_LENGTH",16) '
            + JUMP
            + "r.UpdateTimeline()"
        )
        beats("repeated, then a change", (4, 20))
        L(
            P
            + JUMP
            + H
            + 'I2=PUT("House 124bpm",nil,2) ALL() r.Main_OnCommand(40032,0) r.SelectAllMediaItems(0,false) r.SetMediaItemSelected(IT,true) r.Main_OnCommand(40034,0) r.ApplyNudge(0,0,0,16,4,false,0) r.UpdateTimeline()'
        )
        q = items().split()
        C(
            "in a group: moved together",
            len(q) == 2 and q[0] == q[1] and not q[0].startswith("2.0000"),
            q,
        )
        # other bars
        L(P + 'AT(0,120,false,3,4) IT=PUT("Waltz 90bpm",TR,1.5)')
        beats("3/4", (3,), 12)
        C(
            "... four bars",
            L(
                'local _,m=r.TimeMap2_timeToBeats(0,r.GetMediaItemInfo_Value(IT,"D_POSITION")+r.GetMediaItemInfo_Value(IT,"D_LENGTH")+1e-6) return m'
            )
            == "5",
            items(),
        )
        L(P + 'AT(0,120,false,7,8) IT=PUT("Seven 120bpm",TR,1.75) r.UpdateTimeline()')
        beats("7/8: from the second bar", (3.5,), 7)
        C(
            "... two bars",
            abs(
                float(
                    L(
                        'local _,m=r.TimeMap2_timeToBeats(0,r.GetMediaItemInfo_Value(IT,"D_POSITION")+r.GetMediaItemInfo_Value(IT,"D_LENGTH")+1e-6) return m'
                    )
                )
                - 3
            )
            < 0.01,
            items(),
        )
        # not touched by it
        L(
            P
            + JUMP
            + 'LB.opt.tempo=false IT=PUT("House 124bpm",TR,2) LB.opt.tempo=true r.UpdateTimeline()'
        )
        o, _ = render(r, 0, 11)
        C(
            "in its own tempo: as it is",
            len(o) == 16 and max(abs(x - 2 - i * 60 / 124) for i, x in enumerate(o)) < 0.004,
            o,
        )
        L(
            P
            + JUMP
            + 'IT=PUT("Oh Yeah 128bpm Fmaj",TR,3) LB.place({name="k",path=GET("House 124bpm").path,len=GET("House 124bpm").len,kind="drums"},TR,3) r.UpdateTimeline()'
        )
        q = items().split()
        C("a one-shot keeps its length", q[-1].endswith("+7.7419"), q)
        L(P + RAMP + 'IT=PUT("Chord Riff",nil,Q(4)) r.UpdateTimeline()')
        q = L(
            'local tk,w=r.GetActiveTake(IT),0 for i=0,15 do local _,_,_,a=r.MIDI_GetNote(tk,i) w=math.max(w,math.abs(r.MIDI_GetProjTimeFromPPQPos(tk,a)-Q(4+i/2))) end return ("%.6f %.6f"):format(w,r.GetMediaItemInfo_Value(IT,"D_LENGTH")-(Q(12)-Q(4)))'
        )
        C(
            "MIDI over a ramp: notes on their beats, its end on the bar",
            all(abs(float(x)) < 0.0005 for x in q.split()),
            q,
        )
        # a new track: by the rule of L.add_track
        S = 'local o={} for i=0,r.CountTracks(0)-1 do local t=r.GetTrack(0,i) local _,n=r.GetTrackName(t) o[#o+1]=n..":"..math.floor(r.GetMediaTrackInfo_Value(t,"I_FOLDERDEPTH")) end return table.concat(o," ")'
        STACK = lambda closed: L(
            'EMPTY() for i,n in ipairs{"One","Stack","Child","Last","End"} do r.InsertTrackAtIndex(i-1,true) r.GetSetMediaTrackInfo_String(r.GetTrack(0,i-1),"P_NAME",n,true) end r.SetMediaTrackInfo_Value(r.GetTrack(0,1),"I_FOLDERDEPTH",1) r.SetMediaTrackInfo_Value(r.GetTrack(0,3),"I_FOLDERDEPTH",-1) r.SetMediaTrackInfo_Value(r.GetTrack(0,1),"I_FOLDERCOMPACT",%d)'
            % (2 * closed)
        )
        L(f'CORE=dofile("{ROOT}/scripts/reapertino_core.lua") CORE.begin()')
        for closed in (0, 1):
            for i, n in enumerate(("One", "Stack", "Child", "Last", "End")):
                got = []
                for make in (
                    'PUT("Beat One",nil,0,LB.behind())',
                    'r.GetSetMediaTrackInfo_String(CORE.add_track("audio",r.GetTrack(0,%d)),"P_NAME","Beat One",true)'
                    % i,
                ):
                    STACK(closed)
                    L(f"r.SetOnlyTrackSelected(r.GetTrack(0,{i})) " + make)
                    got.append(L(S))
                C(
                    f"a new track with {n} selected{', the stack is closed' if closed else ''}: where the other new tracks go",
                    got[0] == got[1],
                    got,
                )
        STACK(0)
        L('PUT("Beat One",nil,0)')
        C(
            "dropped below all tracks: at the end",
            L(S) == "One:0 Stack:1 Child:0 Last:-1 End:0 Beat One:0",
            L(S),
        )


def test_heard(T):
    """what is heard is what will be placed: the preview is recorded in time with the project and compared with the beats, over several rounds"""
    r = lab(sws=True)
    h = r.dir + "/home"
    d = h + "/Samples/Pack"
    C = T.check
    library(d)
    put(d + "/Drums/Tail 110bpm loop.wav", wav(clicks(4, 110, tail=0.8)))
    put(d + "/Drums/Short 120bpm.wav", wav(clicks(4, 120)[: round(SR * 1.8)], SR, 1, acid(4, 120)))
    put(d + "/Drums/Four 100bpm.wav", wav(clicks(4, 100), SR, 1, acid(4, 100)))
    put(d + "/Drums/Two 120bpm.wav", wav(clicks(2, 120), SR, 1, acid(2, 120)))
    put(d + "/Synth/Late.mid", mid([(b * 2, 0.5, 60) for b in range(3)], 110, 2))
    put(d + "/Synth/Legato 110bpm.mid", mid([(b * 2, 2, 60) for b in range(2)], 110, 1))
    put(d + "/Synth/Quarters 110bpm.mid", mid([(b, 0.25, 60) for b in range(4)], 110, 1))
    tone = array.array(
        "h", [int(12000 * math.sin(2 * math.pi * 220 * i / SR)) for i in range(SR * 2)]
    )
    put(d + "/Synth/Tone 120bpm.wav", wav(tone, SR, 1, acid(4, 120)))
    D = r.dir + "/Data/ReaPertino/"
    put(D + "listen-1-1.mid", b"old")
    put(D + "listen-notes.txt", b"mine")
    with r:
        L = engine(r)
        state = []
        L(f'''r.GetSetProjectInfo_String(0,"RECORD_PATH","{r.dir}/rec",true) STATE_,PLAY_=r.GetPlayState,r.CF_Preview_Play reaper.GetPlayState=function() return STATE_()&~4 end
          reaper.CF_Preview_Play=function(pv) if not HEAR then reaper.CF_Preview_SetOutputTrack(pv,0,TR) end return PLAY_(pv) end function WATCH() LB.watch() r.defer(WATCH) end WATCH()''')  # the preview goes to a track that records what it plays

        def heard(name, sec, bpm, rate=1, synth=False, more=""):
            """seconds of the clicks after the first one"""
            L(
                f'EMPTY() r.SetCurrentBPM(0,{bpm},false) r.CSurf_OnPlayRateChange({rate}) r.InsertTrackAtIndex(0,true) TR=r.GetTrack(0,0) r.SetMediaTrackInfo_Value(TR,"I_RECMODE",1) r.SetMediaTrackInfo_Value(TR,"I_RECMON",0) r.SetMediaTrackInfo_Value(TR,"I_RECARM",1) r.SetOnlyTrackSelected(TR) '
                + (' r.TrackFX_AddByName(TR,"ReaSynth",false,-1) ' if synth else "")
                + more
            )
            L("r.Main_OnCommand(1013,0)")
            wait(lambda: float(L("return r.GetPlayPosition()")) > 0.05)
            v = L(f'local ok,why=LB.play(GET("{name}")) return tostring(ok).." "..tostring(why)')
            time.sleep(sec)
            L("LB.stop() r.Main_OnCommand(40667,0)")
            wait(lambda: L("return STATE_()") == "0")
            time.sleep(0.3)
            f = L(
                'local it=r.GetMediaItem(0,0) return it and r.GetMediaSourceFileName(r.GetMediaItemTake_Source(r.GetActiveTake(it))) or ""'
            )
            C(f"{name} plays", v == "true nil" and os.path.exists(f), (v, f))
            return f

        def rounds(what, name, beats, bpm, sec, tol=0.001, more="", bar=4, synth=False):
            """every click on a beat of the project, none missing, the first one of the loop on a bar; own tempo of the loop: bpm is that one"""
            o, _ = onsets(heard(name, sec, bpm, 1, synth, more), 0.12 if not synth else 0.02)
            b = 60 / bpm
            k = [round(x / b) for x in o]
            off = [round((x - i * b) * 1000, 1) for x, i in zip(o, k)]
            C(
                f"{what}: {len(o) / beats:.1f} rounds, each click on its beat (at most {max(map(abs, off or [99])):.1f} ms beside it)",
                len(o) >= 2.2 * beats
                and max(map(abs, off)) <= tol * 1000
                and k == list(range(k[0], k[0] + len(k)))
                and k[0] % bar == 0,
                (off, k),
            )
            return o

        rounds("with a tail, at another tempo", "Tail 110bpm loop", 4, 132, 8)
        rounds("with a tail, in its own tempo", "Tail 110bpm loop", 4, 110, 9)
        rounds("a file that is too short", "Short 120bpm", 4, 120, 8)
        rounds("a tempo far away", "Four 100bpm", 4, 73, 12)
        rounds("MIDI at another tempo", "Quarters 110bpm", 4, 132, 8, synth=True)
        o, _ = onsets(heard("Four 100bpm", 11, 120, more="LB.opt.tempo=false "))
        w = [round((x - o[0] - i * 0.6) * 1000, 1) for i, x in enumerate(o)]
        C(
            "its own tempo in a project at 120: without a gap",
            len(o) >= 14 and max(map(abs, w)) <= 3 and abs((o[0] + 0.01) % 2 - 0.01) < 0.001,
            (o[0], w),
        )
        # rounds that end in the middle of a bar: REAPER's stretching itself is up to 3 ms beside it
        # at a start behind a pause
        rounds("two beats in 4/4", "Two 120bpm", 2, 128, 9, 0.003)
        rounds("eight beats in 3/4", "Four 100bpm", 4, 132, 11, 0.003, "AT(0,132,false,3,4) ", 3)
        rounds("MIDI in 3/4", "Quarters 110bpm", 4, 132, 11, 0.003, "AT(0,132,false,3,4) ", 3, True)

        # the seam of a tone: no hole and no jump that the placed region does not have
        def holes(f):
            v, m, ch, sr = samples(f)
            v = [abs(x) / m for x in v[::ch]]
            k = [max(v[i : i + 220]) for i in range(0, len(v) - 220, 220)]
            on = [i for i, x in enumerate(k) if x > 0.05]
            return min(k[on[0] + 40 : on[-1] - 4]), max(k[on[0] + 40 : on[-1] - 4])

        q = holes(heard("Tone 120bpm", 9, 135))
        L('EMPTY() r.SetCurrentBPM(0,135,false) for i=0,3 do PUT("Tone 120bpm",nil,Q(i*4)) end')
        render(r, 0, 6)
        u = holes(r.dir + "/render/out.wav")
        C(
            "a tone goes through the seam as evenly as in placed regions",
            q[0] >= u[0] * 0.85 and q[1] <= u[1] * 1.1,
            (q, u),
        )
        # MIDI: the pause at its end belongs to it
        v, m, ch, sr = samples(heard("Late", 11, 120, 1, True))
        k = [
            max(abs(x) for x in v[i : i + ch * 441]) / m
            for i in range(0, len(v) - ch * 441, ch * 441)
        ]
        on = [i for i in range(1, len(k)) if k[i] > 0.02 and max(k[max(0, i - 8) : i]) <= 0.02]
        w = [(x - on[0]) / 100 for x in on]
        want = [4 * (i // 3) + (i % 3) for i in range(len(w))]
        C(
            "MIDI: its bars, not its last note",
            len(w) >= 7 and max(abs(a - b) for a, b in zip(w, want)) < 0.04,
            w,
        )
        f = heard("Legato 110bpm", 9, 132, 1, True)
        v, m, ch, sr = samples(f)
        k = [
            max(abs(x) for x in v[i : i + ch * 441]) / m
            for i in range(0, len(v) - ch * 441, ch * 441)
        ]
        on = next(i for i, x in enumerate(k) if x > 0.02)
        g = [i - on for i in range(on, len(k) - 12) if max(k[i : i + 4]) < 0.02]
        C("MIDI: held notes sound to their ends in every round", not g, g[:9])
        # a one-shot and the pitch
        # MIDI goes through a track, REAPER slows it down by itself
        L("HEAR=true")
        L(
            'EMPTY() r.CSurf_OnPlayRateChange(.5) r.InsertTrackAtIndex(0,true) TR=r.GetTrack(0,0) r.TrackFX_AddByName(TR,"ReaSynth",false,-1) r.SetOnlyTrackSelected(TR) r.SetMediaTrackInfo_Value(TR,"I_RECMON",0) r.OnPlayButton()'
        )
        for n, b in (("Beat One", 8), ("Chord Riff", 8)):
            L(f'LB.play(GET("{n}"))')
            wait(lambda: float(L("return LB.position()")) > 0.02, 5)
            g = lambda: list(
                map(float, L('return LB.position().." "..r.GetPlayPosition()').split())
            )
            a = g()
            time.sleep(1.6)
            e = g()
            C(
                f"the project at half speed: {n} keeps step with it",
                abs(((e[0] - a[0]) % 1) * b / 2 / (e[1] - a[1]) - 1) < 0.06,
                (a, e),
            )
            L("LB.stop()")
        L("r.OnStopButton()")
        P = lambda e: L(
            f'local e={e} local p,s=nil,reaper.CF_Preview_SetValue reaper.CF_Preview_SetValue=function(v,k,x) if k=="D_PITCH" then p=x elseif k=="D_PLAYRATE" then R=x elseif k=="B_PPITCH" then KEEP=x end return s(v,k,x) end LB.play(e) reaper.CF_Preview_SetValue=s LB.stop() return ("%.4f %.2f %s"):format(R,p or 0,tostring(KEEP))'
        )
        L("EMPTY() RULE(40671,false) r.CSurf_OnPlayRateChange(.5)")
        q = P('GET("Kick 01")')
        C(
            "half speed: a one-shot plays slower and lower as the region does",
            q in ("0.5000 0.00 0", "0.5000 -12.00 1"),
            q,
        )
        q = P('GET("Beat One")')
        C("... a loop an octave lower", q.startswith("0.60") and q.endswith(" -12.00 1"), q)
        L("RULE(40671,true)")
        q = P('GET("Beat One")')
        C(
            "REAPER keeps the pitch: so does the preview",
            q.startswith("0.60") and q.endswith(" 0.00 1"),
            q,
        )
        L("RULE(40671,false) r.CSurf_OnPlayRateChange(1)")
        q = L(
            'LB.play(GET("Tail 110bpm loop"),.4) local a=LB.position() LB.stop() LB.play(GET("Tail 110bpm loop"),.99) local b=LB.position() LB.stop() return ("%.2f %.2f"):format(a,b)'
        )
        C(
            "a click into the picture: from there; into the tail: from the beginning",
            abs(float(q.split()[0]) - 0.4) < 0.04 and float(q.split()[1]) < 0.05,
            q,
        )
        # its own files go: when it stops, and those of a REAPER that ended in the middle of a loop
        own = lambda: sorted(x for x in os.listdir(D) if x.startswith("listen"))
        C(
            "what an earlier REAPER left behind is gone, nothing else",
            own() == ["listen-notes.txt"],
            own(),
        )
        v = L(
            'EMPTY() r.InsertTrackAtIndex(0,true) TR=r.GetTrack(0,0) r.TrackFX_AddByName(TR,"ReaSynth",false,-1) r.SetOnlyTrackSelected(TR) return tostring(LB.play(GET("Chord Riff")))'
        )
        C("a MIDI loop plays from a file of our own", v == "true" and len(own()) == 2, (v, own()))
        L("LB.stop()")
        C("... which is gone when it stops", own() == ["listen-notes.txt"], own())


def test_saved(T):
    """a region that becomes a loop: the file against a rendered file of the project, sample by sample; repeated MIDI; names"""
    r = lab(sws=True)
    h = r.dir + "/home"
    d = h + "/Samples/Pack"
    C = T.check
    library(d)
    tone = array.array(
        "h",
        [
            int(
                14000
                * math.sin(2 * math.pi * (330 if c else 220) * i / SR)
                * (0.4 + 0.6 * (i // 11025 % 2))
            )
            for i in range(SR * 4)
            for c in (0, 1)
        ],
    )
    put(d + "/Synth/Wide 120bpm.wav", wav(tone, SR, 2, acid(8, 120)))
    put(d + "/Synth/Mono 120bpm.wav", wav(tone[::2], SR, 1, acid(8, 120)))
    with r:
        L = engine(r)

        def out(name, kind="nil", key="nil"):
            q = L(
                f'local d,why=LB.describe(IT) if not d then return why end LB.export(d,{json.dumps(name, ensure_ascii=False)},{kind},{key}) return "yes"'
            )
            if q != "yes":
                return q
            wait(
                lambda: (
                    L('return LB.export_step(.05) and "x" or tostring(LB.exported~=nil)')
                    in ("x", "true")
                ),
                20,
            )
            return L("return LB.exported.path or LB.exported.why")

        def same(what, make, name="Wide 120bpm", tol=0.0006, others=""):
            """the saved file and a render of the same seconds"""
            L(
                f'EMPTY() IT,TR=PUT("{name}",nil,2) TK=r.GetActiveTake(IT) {make} {others} r.UpdateTimeline()'
            )
            time.sleep(0.5)
            n = L('return r.IsProjectDirty(0).." "..r.GetProjectStateChangeCount(0)')
            p = out("Test")
            if not p.endswith(".wav"):
                C(what, False, p)
                return
            C(
                what + ": the project is not touched",
                L('return r.IsProjectDirty(0).." "..r.GetProjectStateChangeCount(0)') == n,
            )
            a, b = map(
                float,
                L(
                    'local a=r.GetMediaItemInfo_Value(IT,"D_POSITION") return a.." "..a+r.GetMediaItemInfo_Value(IT,"D_LENGTH")'
                ).split(),
            )
            L(
                'for i=0,r.CountMediaItems(0)-1 do local it=r.GetMediaItem(0,i) if it~=IT then r.SetMediaItemInfo_Value(it,"B_MUTE",1) end end'
            )
            os.path.exists(r.dir + "/render/s.wav") and os.remove(r.dir + "/render/s.wav")
            L(
                f'r.GetSetProjectInfo_String(0,"RENDER_FILE","{r.dir}/render",true) r.GetSetProjectInfo_String(0,"RENDER_PATTERN","s",true) r.GetSetProjectInfo_String(0,"RENDER_FORMAT","ZXZhdxgAAA==",true) r.GetSetProjectInfo(0,"RENDER_SETTINGS",0,true) r.GetSetProjectInfo(0,"RENDER_BOUNDSFLAG",0,true) r.GetSetProjectInfo(0,"RENDER_STARTPOS",{a},true) r.GetSetProjectInfo(0,"RENDER_ENDPOS",{b},true) r.GetSetProjectInfo(0,"RENDER_SRATE",44100,true) r.GetSetProjectInfo(0,"RENDER_CHANNELS",2,true) r.Main_OnCommand(42230,0)',
                60,
            )
            wait(lambda: os.path.exists(r.dir + "/render/s.wav"), 20)
            time.sleep(0.3)
            x, m, c1, _ = samples(p)
            y, k, c2, _ = samples(r.dir + "/render/s.wav")
            if c1 == 1:
                x = [v for v in x for _ in (0, 1)]
            w = max((abs(a / m - b / k) for a, b in zip(x, y)), default=9)
            i = max(range(min(len(x), len(y))), key=lambda i: abs(x[i] / m - y[i] / k), default=0)
            loud = max(map(abs, y)) / k
            C(
                f"{what}: the saved loop sounds like the region (beside it by at most {w:.5f})",
                abs(len(x) - len(y)) <= 4 and w < tol and loud > 0.05,
                (len(x), len(y), round(w, 4), "at", round(i / 2 / SR, 3)),
            )
            os.remove(p)

        I = lambda k, v: f'r.SetMediaItemInfo_Value(IT,"{k}",{v}) '
        K = lambda k, v: f'r.SetMediaItemTakeInfo_Value(TK,"{k}",{v}) '
        E = lambda id, name, *pts: (
            f'r.SelectAllMediaItems(0,false) r.SetMediaItemSelected(IT,true) r.Main_OnCommand({id},0) do local e=r.GetTakeEnvelopeByName(TK,"{name}") local m=r.GetEnvelopeScalingMode(e) r.DeleteEnvelopePointRange(e,-1,99) '
            + "".join(
                f"r.InsertEnvelopePoint(e,{t},r.ScaleToEnvelopeMode(m,{v}),0,0,false,true) "
                for t, v in pts
            )
            + "r.Envelope_SortPoints(e) end "
        )
        same("as it is", "")
        same("automatic fades", I("D_FADEINLEN_AUTO", 1) + I("D_FADEOUTLEN_AUTO", 1.5))
        same(
            "fades with shapes",
            I("D_FADEINLEN", 1.2)
            + I("C_FADEINSHAPE", 5)
            + I("D_FADEOUTLEN", 2)
            + I("C_FADEOUTSHAPE", 2)
            + I("D_FADEOUTDIR", 0.6),
        )
        same(
            "volume and mute curve of the region",
            E(40693, "Volume", (0, 1), (2, 0.1), (4, 0.8))
            + E(40695, "Mute", (0, 1), (2.5, 0), (3, 1)),
        )
        same("pan curve", E(40694, "Pan", (0, -1), (4, 1)))
        same("pan of a mono file", K("D_PAN", 0.5), "Mono 120bpm")
        same("pan curve of a mono file", E(40694, "Pan", (0, -1), (4, 1)), "Mono 120bpm")
        same(
            "pitch curve, slower", E(41612, "Pitch", (0, 0), (2, 3), (4, -2)) + K("D_PLAYRATE", 0.8)
        )
        same("volume below zero (polarity)", K("D_VOL", -0.5) + I("D_VOL", 0.7))
        same(
            "a plug-in of the region",
            'r.TakeFX_AddByName(TK,"JS: utility/volume",1) r.TakeFX_SetParam(TK,0,0,-6) ',
        )
        same(
            "crossfade: without its neighbour",
            I("D_FADEOUTLEN_AUTO", 1),
            others='I2=PUT("Mono 120bpm",TR,5) r.SetMediaItemInfo_Value(I2,"D_FADEINLEN_AUTO",1)',
        )
        same("without the fader of its track", "", others='r.SetMediaTrackInfo_Value(TR,"D_VOL",1)')
        L('EMPTY() IT,TR=PUT("Beat One",nil,2) r.SetMediaItemInfo_Value(IT,"B_MUTE",1)')
        q = out("Silent")
        C(
            "a muted region: a word, no silent file",
            "muted" in q and not os.path.exists(h + "/Documents/My Loops/Silent.wav"),
            q,
        )
        q = L(
            'r.SetMediaItemInfo_Value(IT,"B_MUTE",0) r.SetMediaTrackInfo_Value(TR,"I_FREEMODE",2) r.UpdateTimeline() I2=PUT("Beat One",TR,2) r.SetMediaItemInfo_Value(I2,"I_FIXEDLANE",1) r.UpdateTimeline() r.SetMediaTrackInfo_Value(TR,"C_LANEPLAYS:1",1) r.UpdateTimeline() local d,why=LB.describe(IT) local e=LB.describe(I2) return tostring(why).."|"..tostring(e and e.name)'
        )
        C(
            "a region in a lane that is not heard: a word; the other one goes",
            "lane" in q.split("|")[0] and q.endswith("|Beat One"),
            q,
        )

        # repeated MIDI
        def notes(p):
            return L(
                f'local e=LB.examine({json.dumps(p, ensure_ascii=False)},{os.path.getsize(p)},"{h}") local o={{e.beats}} for _,n in ipairs(LB.wave(e).notes) do o[#o+1]=("%.2f/%.2f/%d"):format(n[1],n[2],n[3]) end return table.concat(o," ")'
            )

        N = 'EMPTY() r.InsertTrackAtIndex(0,true) TR=r.GetTrack(0,0) IT=r.CreateNewMIDIItemInProj(TR,2,4,false) TK=r.GetActiveTake(IT) for i=0,3 do r.MIDI_InsertNote(TK,false,false,i*960,i*960+(i==3 and 960 or 480),0,60+i,90,true) end r.MIDI_Sort(TK) r.SetMediaItemInfo_Value(IT,"B_LOOPSRC",1) '
        tone = lambda b, k=0: f"{b:.2f}/{1.0 if k == 3 else 0.5:.2f}/{60 + k}"
        L(N + 'r.SetMediaItemInfo_Value(IT,"D_LENGTH",8)')
        q = notes(out("Four"))
        C(
            "a repeated MIDI region: all its rounds",
            q == "16 " + " ".join(tone(b, b % 4) for b in range(16)),
            q,
        )
        L(
            N
            + 'r.SetMediaItemInfo_Value(IT,"D_LENGTH",4.5) r.SetMediaItemTakeInfo_Value(TK,"D_STARTOFFS",.5) r.UpdateItemInProject(IT)'
        )
        q = notes(out("Turned"))
        C(
            "... that begins inside and ends inside",
            q == "12 " + " ".join(tone(b, (b + 1) % 4) for b in range(9)),
            q,
        )
        L(
            N
            + 'r.SetMediaItemInfo_Value(IT,"B_LOOPSRC",0) r.SetMediaItemInfo_Value(IT,"D_LENGTH",4)'
        )
        q = notes(out("Once"))
        C("... not repeated: once", q == "8 " + " ".join(tone(b, b) for b in range(4)), q)
        L(
            N
            + 'r.SetMediaItemInfo_Value(IT,"D_LENGTH",4) r.SetMediaItemTakeInfo_Value(TK,"D_PLAYRATE",2) r.UpdateItemInProject(IT)'
        )
        q = notes(out("Twice"))
        C("... at double speed", q.startswith("8 ") and len(q.split()) == 17, q)
        # names
        L('EMPTY() IT=PUT("Beat One",nil,2)')
        for n in (
            "It's here",
            'a "b" c',
            "one, two",
            "AC/DC",
            "'quoted'",
            "Grün & Übung – 7",
            "x" * 300,
            "Ü" * 300,
            "%s 100% \\\\n",
        ):
            n = n.replace("\\\\", "\\")
            p = out(n)
            w = os.path.basename(p)[:-4]
            C(
                f"name {n[:18]!r}: a file",
                p.endswith(".wav")
                and os.path.exists(p)
                and len(w.encode()) <= 240
                and (len(n) > 200 or w == re.sub(r'[/\\:*?"<>|]', " ", n).strip()),
                p[-90:],
            )
        n = L(
            'r.GetSetMediaItemTakeInfo_String(r.GetActiveTake(IT),"P_NAME",("Ü"):rep(300),true) return LB.describe(IT).name'
        )
        C(
            "a long name is cut between two letters",
            n == n.encode("utf-8", "ignore").decode("utf-8", "ignore")
            and set(n) == {"Ü"}
            and len(n.encode()) <= 200,
            n[-9:],
        )


def probe(r):
    """the installed panel also says what it shows: page | loops, one-shots or both | what plays | what is chosen | rows | text searched for | what is carried"""
    p = r.dir + "/" + SCR_DIR + "/reapertino_panel_library.lua"
    s = open(p).read()
    a = "step = step,\n})"
    assert s.count(a) == 1
    s = s.replace(
        a,
        """step = function(u) step(u) local B,U,q=Library.Loops,Library.ui,Library.state local items,carried=q.items,q.carried local e=B.playing() local k=Library.views[q.page].chosen or "-" r.SetExtState("LoopTest","s",table.concat({q.page,q.loop_type,e and e.name or "-",k:match("([^/]+)%.%w+$") or k,#items,q.query,carried and carried.loop.name or "-",B.version,items[1] and items[1].name or "-",r.GetExtState("ReaPertino","library_page"),q.loop_sort..(q.loop_sort_down and "-" or "+"),tostring(q.loop_table),tostring(B.opt.tempo),tostring(B.opt.key),("%.2f"):format(q.loudness),U.said() and "said" or "-",q.sort..(q.sort_down and "-" or "+"),U.pop and "pop" or "-"},"|"),false) local dock=r.GetExtState("LoopTest","dock") if dock~="" then r.DeleteExtState("LoopTest","dock",false) gfx.dock(tonumber(dock)) end r.SetExtState("LoopTest","state",tostring(gfx.dock(-1)),false) r.SetExtState("LoopTest","covered",tostring(U.covered or false),false) r.SetExtState("LoopTest","where",Library.place_text(nil,8):match("bar (%-?%d+)"),false) end})""",
    )
    s = (
        'setmetatable(_G,{__index=function(_,k) if k~="reapertino_started" then error("unknown name "..tostring(k),2) end end})\n'
        + s
    )
    open(p, "w").write(s)
    # a fault inside the panel is caught there and tried again: here it is written down
    p = r.dir + "/" + SCR_DIR + "/reapertino_ui.lua"
    s = open(p).read()
    a = "faults = faults + 1\n"
    assert s.count(a) == 1
    open(p, "w").write(s.replace(a, a + ' r.SetExtState("LoopTest","fault",tostring(res),false)\n'))


def ready(r):
    r.close_about()
    L = lambda c, t=30: r.lua("local r=reaper " + c, timeout=t)
    L(
        'function run(n) r.Main_OnCommand(r.NamedCommandLookup("_RSREAPERTINO_"..n),0) end function lamp(n) return r.GetToggleCommandState(r.NamedCommandLookup("_RSREAPERTINO_"..n)) end'
    )
    see = lambda: dict(
        zip(
            (
                "page",
                "what",
                "now",
                "key",
                "rows",
                "text",
                "carried",
                "version",
                "first",
                "saved",
                "sort",
                "table",
                "tempo",
                "inkey",
                "volume",
                "said",
                "sorted",
                "pop",
            ),
            L('return r.GetExtState("LoopTest","s")').split("|"),
        )
    )
    return L, see, Keys(r.d, r)


ROW = lambda i: 242 + 19 * i


def faults(T, L):
    T.check(
        "no fault inside the panel",
        L('return r.GetExtState("LoopTest","fault")') == "",
        L('return r.GetExtState("LoopTest","fault")'),
    )


def test_panel(T):
    r = installed(ini={"diskcheck": 0})
    h = r.dir + "/home"
    d = h + "/Samples/Pack"
    library(d)
    probe(r)
    C = T.check
    before = tree(d)
    with r:
        L, see, k = ready(r)
        lamps = lambda: L('return lamp("LIBRARY").." "..lamp("LOOPS")')
        BACK = (1300, 900)
        # opening and closing: the key, the button, the other way round
        undo = lambda: L(
            'return tostring(r.Undo_CanUndo2(0)).." "..r.IsProjectDirty(0).." "..r.CountTracks(0).." "..r.CountMediaItems(0)'
        )
        u0 = undo()
        L('run"LOOPS"')
        T.until(
            "Show loops: the library opens with the loops",
            lambda: see().get("page") == "loops" and see()["rows"] == "8",
            see,
            10,
        )
        C("both lamps", lamps() == "1 1", lamps())
        L('run"LOOPS"')
        T.until("again: closed", lambda: lamps() == "0 0", lamps, 6)
        time.sleep(1.1)
        L('run"LIBRARY"')
        T.until(
            "the key of the library opens the sounds",
            lambda: lamps() == "1 0" and see()["page"] == "sounds",
            lambda: (lamps(), see()),
            8,
        )
        L('run"LOOPS"')
        T.until(
            "Show loops while it is open: the view changes",
            lambda: lamps() == "1 1" and see()["page"] == "loops",
            lambda: (lamps(), see()),
            6,
        )
        C("... the panel stays", see()["saved"] != "loops", see())
        k.click(1761, 183)
        T.until(
            "the button Instruments leaves the loops",
            lambda: lamps() == "1 0" and see()["page"] == "sounds",
            see,
            5,
        )
        k.click(1680, 183)
        T.until("the button Loops", lambda: lamps() == "1 1" and see()["page"] == "loops", see, 5)
        C("all this changed nothing in the project", undo() == u0, undo())
        # list, listening
        C("the list by name", see()["first"] == "Acid Line", see())
        k.click(1720, ROW(1))
        T.until(
            "a click plays",
            lambda: see()["now"] == "Beat One" and see()["key"] == "Beat One",
            see,
            4,
        )
        k.click(1720, ROW(1))
        T.until(
            "a second one stops", lambda: see()["now"] == "-" and see()["key"] == "Beat One", see, 4
        )
        k.press("down")
        T.until("arrow down plays the next one", lambda: see()["key"] == "Chord Riff", see, 4)
        T.until("... MIDI without an instrument is silent", lambda: see()["now"] == "-")
        k.press("down")
        T.until("... and the next", lambda: see()["now"] == "Deep Bass 90 Am", see, 4)
        k.press("escape")
        T.until("Escape stops", lambda: see()["now"] == "-", see, 4)
        k.press("right")
        T.until("arrow right plays again", lambda: see()["now"] == "Deep Bass 90 Am", see, 4)
        k.press("up")
        k.press("up")
        k.press("up")
        T.until("quickly up", lambda: see()["now"] == "Acid Line", see, 4)
        k.press("end")
        T.until(
            "End",
            lambda: see()["key"] == "Slow Strings loop" and see()["now"] == "Slow Strings loop",
            see,
            4,
        )
        k.click(1646, 1009)
        T.until("the button of the player stops", lambda: see()["now"] == "-", see, 4)
        k.click(1646, 1009)
        T.until("... and plays", lambda: see()["now"] == "Slow Strings loop", see, 4)
        k.click(1720, ROW(1))
        wait(lambda: see()["now"] == "Beat One")
        k.click(1790, 1009)
        T.until(
            "a click into the picture goes on from there", lambda: see()["now"] == "Beat One", see
        )
        k.press("space")
        T.until(
            "the space bar belongs to the project",
            lambda: L("return r.GetPlayState()") == "1",
            timeout=4,
        )
        C("... the loop goes on in time", see()["now"] == "Beat One")
        k.press("space")
        T.until("... and stops it", lambda: L("return r.GetPlayState()") == "0", timeout=4)
        k.click(1720, ROW(1))
        wait(lambda: see()["now"] == "-")
        # loops or one-shots, search, filters, order
        k.click(1796, 215)
        T.until("One-Shots", lambda: (see()["what"], see()["rows"]) == ("one-shots", "1"), see, 4)
        k.click(1735, 215)
        T.until("Loops", lambda: (see()["what"], see()["rows"]) == ("loops", "7"), see, 4)
        k.click(1735, 215)
        T.until("both again", lambda: (see()["what"], see()["rows"]) == ("", "8"), see, 4)
        k.click(1755, 150)
        k.press("b", seen=False)
        k.press("a")
        T.until(
            "the search finds while typing",
            lambda: see()["rows"] == "2" and see()["text"] == "ba",
            see,
            5,
        )
        k.press("down")
        T.until(
            "... the arrows play the results",
            lambda: see()["now"] in ("Acid Line", "Deep Bass 90 Am"),
            see,
            4,
        )
        k.press("enter")
        time.sleep(0.4)
        C("Return in the search puts nothing into the project", L("return r.CountTracks(0)") == "0")
        k.press("escape")
        k.press("escape")
        T.until(
            "Escape stops, then clears the search",
            lambda: see()["rows"] == "8" and see()["now"] == "-",
            see,
            5,
        )
        k.click(1898, 150)
        time.sleep(0.4)
        k.press("escape")
        T.until(
            "Escape closes the window of the filters, nothing else",
            lambda: see()["rows"] == "8" and see()["page"] == "loops",
            see,
        )
        k.click(1898, 150)
        time.sleep(0.4)
        k.click(1665, 332)
        T.until(
            "filter Bass", lambda: see()["rows"] == "2" and see()["first"] == "Acid Line", see, 4
        )
        k.click(1720, 900)
        k.press("escape")
        T.until("Escape takes the filter away", lambda: see()["rows"] == "8", see, 4)
        C(
            "listening leaves nothing beside the sounds",
            tree(d) == before,
            set(tree(d)) ^ set(before),
        )
        # the project: Return, double click, undo
        L("r.SetEditCurPos(4,false,false)")
        k.click(1720, ROW(1))
        wait(lambda: see()["now"] == "Beat One")
        k.press("enter")
        src = 'local o={} for i=0,r.CountTracks(0)-1 do local t=r.GetTrack(0,i) local _,n=r.GetTrackName(t) o[#o+1]=n for j=0,r.CountTrackMediaItems(t)-1 do local it=r.GetTrackMediaItem(t,j) o[#o+1]=("%s@%.3f+%.3f"):format(r.GetTakeName(r.GetActiveTake(it)),r.GetMediaItemInfo_Value(it,"D_POSITION"),r.GetMediaItemInfo_Value(it,"D_LENGTH")) end end return table.concat(o,"|").."||"..tostring(r.Undo_CanUndo2(0)).."||"..tostring(r.Undo_CanRedo2(0))'
        T.until(
            "Return: a new track at the playhead, one undo step",
            lambda: L(src) == "Beat One|Beat One@4.000+4.000||ReaPertino: Add loop Beat One||nil",
            lambda: L(src),
            6,
        )
        C("... and the preview ends", see()["now"] == "-", see())
        L("r.SetEditCurPos(8,false,false)")
        double(k, 1720, ROW(4))
        T.until(
            "a double click: onto the selected audio track",
            lambda: (
                L(src)
                == "Beat One|Beat One@4.000+4.000|House 124bpm@8.000+8.000||ReaPertino: Add loop House 124bpm||nil"
            ),
            lambda: L(src),
            6,
        )
        C("... and is silent", see()["now"] == "-", see())
        L("r.Undo_DoUndo2(0)")
        C(
            "Undo takes it back",
            L(src)
            == "Beat One|Beat One@4.000+4.000||ReaPertino: Add loop Beat One||ReaPertino: Add loop House 124bpm",
            L(src),
        )
        L("r.Undo_DoUndo2(0)")
        C(
            "... and the track with the other",
            L('return r.CountTracks(0).." "..r.CountMediaItems(0)') == "0 0",
        )
        L("r.Undo_DoRedo2(0) r.Undo_DoRedo2(0)")
        C("Redo", L('return r.CountTracks(0).." "..r.CountMediaItems(0)') == "1 2")
        L("r.SetEditCurPos(0,false,false)")
        k.click(1720, ROW(2))
        k.press("enter")
        T.until(
            "a MIDI loop: a new track, the audio track does not fit",
            lambda: (
                L("return r.CountTracks(0)").startswith("2") and "Chord Riff@0.000+4.000" in L(src)
            ),
            lambda: L(src),
            6,
        )
        # a locked track: a word, nothing happens
        L("r.SetOnlyTrackSelected(r.GetTrack(0,0)) r.Main_OnCommand(41314,0)")
        n = L(src)
        k.click(1720, ROW(1))
        k.press("enter")
        time.sleep(0.5)
        C(
            "a locked track is not used",
            L("return r.CountTracks(0)") == "3"
            and n.split("||")[0].split("|")[:3] == L(src).split("||")[0].split("|")[:3],
            (n, L(src)),
        )
        faults(T, L)
        # closing ends the sound; recording too
        k.click(1720, ROW(4))
        wait(lambda: see()["now"] == "House 124bpm")
        L('run"LOOPS"')
        T.until("closed", lambda: lamps() == "0 0", lamps, 6)
        C(
            "no files left",
            not [x for x in tree(r.dir + "/Data/ReaPertino") if "wave/" in x or "find-" in x],
            tree(r.dir + "/Data/ReaPertino"),
        )
        own = [x for x in tree(d) if not x.endswith(".reapeaks")]
        C("the sounds are as they were", own == before, set(own) ^ set(before))


def test_drag(T):
    r = installed(ini={"diskcheck": 0})
    h = r.dir + "/home"
    d = h + "/Samples/Pack"
    library(d)
    probe(r)
    C = T.check
    with r:
        L, see, k = ready(r)
        L("""r.Main_OnCommand(40296,0) for i=0,3 do r.InsertTrackAtIndex(i,true) end local T=function(i) return r.GetTrack(0,i) end for i,n in ipairs{"One","Two","Synth","Locked"} do r.GetSetMediaTrackInfo_String(T(i-1),"P_NAME",n,true) end r.TrackFX_AddByName(T(2),"ReaSynth",false,-1)
          r.SetOnlyTrackSelected(T(3)) r.Main_OnCommand(41314,0) r.SetOnlyTrackSelected(T(0)) r.adjustZoom(50,1,true,-1) r.GetSet_ArrangeView2(0,true,0,0,0,20) if r.GetToggleCommandState(1157)==0 then r.Main_OnCommand(1157,0) end r.GetSetProjectGrid(0,true,.25,0,0) r.Main_OnCommand(r.NamedCommandLookup("_RSREAPERTINO_LOOPS"),0) r.Undo_OnStateChange("start")""")
        T.until("the loops are there", lambda: see().get("rows") == "8", see, 12)
        _, x0, y0 = edges(r)
        time.sleep(0.5)
        v = [
            float(x)
            for x in L(
                'local a,b=r.GetSet_ArrangeView2(0,false,0,0,0,0) return a.." "..r.GetHZoomLevel()'
            ).split()
        ]
        X = lambda t: round(x0 + (t - v[0]) * v[1])
        ty = lambda i: (
            round(
                float(
                    L(
                        f'local t=r.GetTrack(0,{i}) return r.GetMediaTrackInfo_Value(t,"I_TCPY")+r.GetMediaTrackInfo_Value(t,"I_TCPH")/2'
                    )
                )
            )
            + y0
        )
        src = 'local o={} for i=0,r.CountTracks(0)-1 do local t=r.GetTrack(0,i) local _,n=r.GetTrackName(t) o[#o+1]=n for j=0,r.CountTrackMediaItems(t)-1 do local it=r.GetTrackMediaItem(t,j) o[#o+1]=("%s@%.3f+%.3f"):format(r.GetTakeName(r.GetActiveTake(it)),r.GetMediaItemInfo_Value(it,"D_POSITION"),r.GetMediaItemInfo_Value(it,"D_LENGTH")) end end return table.concat(o,"|")'
        undo = lambda: L("return tostring(r.Undo_CanUndo2(0))")
        AT = (1720, ROW(1))
        k.drag(*AT, X(2.1), ty(1))
        T.until(
            "dropped on the second track, at the next quarter",
            lambda: L(src) == "One|Two|Beat One@2.000+4.000|Synth|Locked",
            lambda: (L(src), X(2.1), ty(1)),
            6,
        )
        C("one undo step", undo() == "ReaPertino: Add loop Beat One", undo())
        C(
            "silent, nothing is carried any more",
            (see()["now"], see()["carried"]) == ("-", "-"),
            see(),
        )
        k.drag(*AT, X(5.8), ty(0))
        T.until(
            "... it snaps forwards too",
            lambda: "One|Beat One@6.000+4.000" in L(src),
            lambda: L(src),
            6,
        )
        n = L(src)
        u = undo()
        for what, x, y, word in (
            ("on an instrument track", X(3), ty(2), "audio track"),
            ("on a locked track", X(3), ty(3), "locked"),
        ):
            k.drag(*AT, x, y)
            time.sleep(0.4)
            C("dropped " + what + ": nothing happens", L(src) == n and undo() == u, L(src))
        k.drag(*AT, 1760, 600)
        time.sleep(0.3)
        C("dropped in the panel: nothing", L(src) == n and undo() == u)
        k.drag(*AT, X(3), 90)
        time.sleep(0.3)
        C("... above the tracks: nothing", L(src) == n and undo() == u, L(src))
        q = X(5), ty(3) + 110
        L("r.defer(function() r.Main_OnCommand(40605,0) end)")
        T.until(
            "another window over the arrange window",
            lambda: "Actions" in str(r.windows()),
            r.windows,
        )
        W = 'r.BR_Win32_FindWindowEx("0","0","","Actions",false,true)'
        L(f'r.BR_Win32_SetWindowPos({W},"",{q[0] - 200},{q[1] - 50},450,300,0)')
        time.sleep(0.6)
        # out of the way. The lab has no window manager that gives REAPER the keyboard back at a
        # click, and before 7.81 REAPER does not take it itself
        k.drag(*AT, *q)
        time.sleep(0.5)
        C("... dropped on it: nothing", L(src) == n and undo() == u, L(src))
        L(f'r.BR_Win32_SetWindowPos({W},"",0,850,200,150,0)')
        time.sleep(0.4)
        r.keys()
        time.sleep(0.2)
        k.move(*AT)
        time.sleep(0.2)
        k.button(1, 1)
        time.sleep(0.2)
        for i in range(8):
            k.move(AT[0] - (AT[0] - X(4)) * (i + 1) / 8, AT[1] + (ty(1) - AT[1]) * (i + 1) / 8)
            time.sleep(0.05)
        T.until("carried", lambda: see()["carried"] == "Beat One", see, 4)
        p = pointer(r.d)
        C("the pointer shows the region", p[0] > 100 and len(set(p[4])) > 8, p[:4])
        k.press("escape")
        T.until("Escape puts it back", lambda: see()["carried"] == "-", see, 4)
        k.button(1, 0)
        time.sleep(0.4)
        C("... nothing happened", L(src) == n and undo() == u)
        C("... and the pointer is as before", pointer(r.d)[0] < 60, pointer(r.d)[:4])
        k.drag(*AT, X(8), ty(3) + 90)
        T.until(
            "dropped below the tracks: a new one at the end",
            lambda: L(src) == n + "|Beat One|Beat One@8.000+4.000",
            lambda: L(src),
            6,
        )
        L("r.SetEditCurPos(12,false,false)")
        k.drag(1720, ROW(4), x0 - 250, ty(1))
        T.until(
            "on the head of a track: at the playhead",
            lambda: "House 124bpm@12.000+8.000|Synth" in L(src),
            lambda: L(src),
            6,
        )
        L("r.Main_OnCommand(1157,0)")
        k.drag(1720, ROW(5), X(13.37), ty(0))
        T.until(
            "without snap: where it was dropped",
            lambda: any(
                abs(float(x) - 13.37) < 0.05 for x in re.findall(r"Kick 01@([\d.]+)", L(src))
            ),
            lambda: L(src),
            6,
        )
        L(
            'for i=1,40 do if not tostring(r.Undo_CanUndo2(0)):find("^ReaPertino: Add") then break end r.Undo_DoUndo2(0) end'
        )
        C("all undone", L(src) == "One|Two|Synth|Locked", L(src))
        C(
            "no pointers left",
            not os.path.exists(r.dir + "/Cursors") or not os.listdir(r.dir + "/Cursors"),
            os.path.exists(r.dir + "/Cursors") and os.listdir(r.dir + "/Cursors"),
        )
        faults(T, L)


def test_hands(T):
    """Return, clicks and drops while the project plays; the keyboard afterwards; the panel behind another one; regions with any name become loops"""
    r = installed(ini={"diskcheck": 0})
    h = r.dir + "/home"
    d = h + "/Samples/Pack"
    library(d)
    probe(r)
    C = T.check
    before = tree(d)
    mine = h + "/Documents/My Loops"
    with r:
        L, see, k = ready(r)
        lamps = lambda: L('return lamp("LIBRARY").." "..lamp("LOOPS")')
        src = lambda: L(
            'local o={} for i=0,r.CountTracks(0)-1 do local t=r.GetTrack(0,i) for j=0,r.CountTrackMediaItems(t)-1 do local it=r.GetTrackMediaItem(t,j) o[#o+1]=("%s@%.4f%s"):format(r.GetTakeName(r.GetActiveTake(it)),r.GetMediaItemInfo_Value(it,"D_POSITION"),r.IsMediaItemSelected(it) and "*" or "") end end return table.concat(o,"|")'
        )
        places = lambda: [float(x) for x in re.findall(r"@([\d.]+)", src())]
        new = lambda: L(
            'r.Main_OnCommand(1016,0) for i=r.CountTracks(0)-1,0,-1 do r.DeleteTrack(r.GetTrack(0,i)) end for i,n in ipairs{"One","Two"} do r.InsertTrackAtIndex(i-1,true) r.GetSetMediaTrackInfo_String(r.GetTrack(0,i-1),"P_NAME",n,true) end r.SetOnlyTrackSelected(r.GetTrack(0,0)) r.SetEditCurPos(0,false,false) r.GetSetRepeat(0) r.Undo_OnStateChange("start")'
        )
        snap = lambda v: L(
            f"if (r.GetToggleCommandState(1157)==1)~={'true' if v else 'false'} then r.Main_OnCommand(1157,0) end"
        )
        play = lambda at: (
            L(f"r.SetEditCurPos({at},false,false) r.Main_OnCommand(1007,0)"),
            wait(lambda: float(L("return r.GetPlayPosition()")) > at + 0.15),
        )
        L(
            "r.SetCurrentBPM(0,120,false) r.GetSetProjectGrid(0,true,.25,0,0) r.Main_OnCommand(40296,0) r.adjustZoom(50,1,true,-1) r.GetSet_ArrangeView2(0,true,0,0,0,20)"
        )
        new()
        L('run"LOOPS"')
        T.until("the loops are there", lambda: see().get("rows") == "8", see, 12)
        _, x1, y0 = edges(r)
        X = lambda t: round(x1 + t * float(L("return r.GetHZoomLevel()")))
        ty = lambda i: (
            round(
                float(
                    L(
                        f'local t=r.GetTrack(0,{i}) return r.GetMediaTrackInfo_Value(t,"I_TCPY")+r.GetMediaTrackInfo_Value(t,"I_TCPH")/2'
                    )
                )
            )
            + y0
        )
        AT = (1720, ROW(1))
        # Snap while the project plays
        grid = lambda p: abs(p * 2 - round(p * 2)) < 1e-3
        for on in (1, 0):
            w = "Snap on" if on else "Snap off"
            for what, do in (
                ("Return", lambda: k.press("enter")),
                ("double click", lambda: double(k, 1720, ROW(4))),
                ("dropped on a track head", lambda: k.drag(*AT, x1 - 250, ty(1))),
            ):
                new()
                snap(on)
                k.click(*AT)
                play(2)
                got = []
                for i in range(3):
                    do()
                    T_ = wait(lambda: len(places()) > i, 5)
                    time.sleep(0.93)
                q = places()
                C(
                    f"{what} while the project plays, {w}: "
                    + ("on the grid" if on else "at the playhead"),
                    len(q) == 3
                    and (all(map(grid, q)) if on else not all(map(grid, q)))
                    and all(2 < x < 12 for x in q),
                    q,
                )
        new()
        snap(1)
        L("r.SetEditCurPos(3.37,false,false)")
        k.click(*AT)
        k.press("enter")
        T.until(
            "the project stands still: exactly at the playhead", lambda: places() == [3.37], src, 4
        )
        # one Return, one loop
        new()
        k.click(*AT)
        L("r.SetEditCurPos(4,false,false)")
        k.press("enter", 1.3)
        time.sleep(0.5)
        C("Return held for more than a second: one loop", places() == [4.0], src())
        L("r.SetEditCurPos(8,false,false)")
        k.press("enter")
        T.until(
            "the playhead moved, Return at once: the second one",
            lambda: places() == [4.0, 8.0],
            src,
            4,
        )
        L("r.SetEditCurPos(12,false,false)")
        k.press("enter")
        T.until("... and the third", lambda: places() == [4.0, 8.0, 12.0], src, 4)
        k.press("down")
        k.press("enter")
        time.sleep(0.6)
        k.press("up")
        k.press("enter")
        T.until(
            "another loop at the same place is another loop", lambda: len(places()) >= 4, src, 4
        )
        n = len(places())
        time.sleep(1.2)
        k.press("enter")
        time.sleep(0.5)
        C(
            "the same loop at the same place once more, later: it is there already, a word",
            len(places()) == n and see()["said"] == "said",
            (n, src()),
        )
        L("r.Undo_DoUndo2(0)")
        time.sleep(0.2)
        new()
        play(2)
        k.click(*AT)
        k.press("enter", 1.3)
        time.sleep(0.5)
        C("Return held while the project plays: one loop", len(places()) == 1, src())
        time.sleep(1)
        k.press("enter")
        T.until("... and later one more", lambda: len(places()) == 2, src, 4)
        new()
        k.move(1720, ROW(4))
        time.sleep(0.3)
        for _ in range(6):
            k.button(1, 1)
            time.sleep(0.05)
            k.button(1, 0)
            time.sleep(0.06)
        time.sleep(1)
        C("six fast clicks: one loop", places() == [0.0], src())
        L("r.SetEditCurPos(8,false,false)")
        double(k, 1720, ROW(4))
        T.until("a double click after the playhead moved", lambda: places() == [0.0, 8.0], src, 4)
        # the keyboard after a drop
        new()
        u = L("return tostring(r.Undo_CanUndo2(0))")
        k.drag(*AT, X(4), ty(0))
        T.until("dropped: it is selected", lambda: src() == "Beat One@4.0000*", src, 4)
        k.press("delete")
        T.until("Delete removes it", lambda: src() == "", src, 4)
        C("... the track stays", L("return r.CountTracks(0)") == "2", L("return r.CountTracks(0)"))
        L("r.Undo_DoUndo2(0)")
        C("one step back: the region", src().startswith("Beat One@4.0000"), src())
        k.drag(*AT, x1 - 250, ty(1))
        T.until("dropped on a track head", lambda: len(places()) == 2, src, 4)
        k.press("delete")
        T.until(
            "... Delete removes the new one only",
            lambda: src().startswith("Beat One@4.0000") and len(places()) == 1,
            src,
            4,
        )
        C("... not the track", L("return r.CountTracks(0)") == "2")
        k.drag(*AT, X(4), ty(1) + 300)
        T.until(
            "dropped below the tracks: a new track",
            lambda: L("return r.CountTracks(0)") == "3",
            src,
            4,
        )
        k.press("delete")
        T.until("... Delete removes the region", lambda: len(places()) == 1, src, 4)
        C("... not the track", L("return r.CountTracks(0)") == "3")
        new()
        k.click(*AT)
        k.press("enter")
        T.until("after Return the keyboard stays in the list", lambda: places() == [0.0], src, 4)
        k.press("down")
        k.press("down")
        T.until(
            "... the arrows go on",
            lambda: see()["key"] == "Deep Bass 90 Am" and see()["now"] == "Deep Bass 90 Am",
            see,
            4,
        )
        L("r.SetEditCurPos(4,false,false)")
        k.press("enter")
        T.until("... walk and place", lambda: len(places()) == 2, src, 4)
        k.press("escape")
        # behind another panel
        COVER = lambda: L('return r.GetExtState("LoopTest","covered")')
        new()
        L('run"LISTS"')
        T.until("another panel lies over the loops", lambda: COVER() == "true", COVER, 8)
        C("... the button of the loops is not lit", lamps().endswith(" 0"), lamps())
        L('run"LOOPS"')
        T.until(
            "Show loops: in front with one press",
            lambda: COVER() == "false" and see()["page"] == "loops" and lamps() == "1 1",
            lambda: (COVER(), see(), lamps()),
            6,
        )
        k.click(1755, 150)
        [k.press(c, 0.03, seen=False) for c in "ba"]
        wait(lambda: see()["text"] == "ba")
        k.press("down")
        T.until("a loop plays", lambda: see()["now"] != "-", see, 4)
        L('run"LISTS"')
        T.until(
            "covered: silent",
            lambda: COVER() == "true" and see()["now"] == "-",
            lambda: (COVER(), see()),
            6,
        )
        L('run"LOOPS"')
        T.until(
            "in front again, the search is kept",
            lambda: COVER() == "false" and see()["text"] == "ba" and see()["page"] == "loops",
            see,
            6,
        )
        time.sleep(0.3)
        L('run"LOOPS"')
        T.until("once more: closed", lambda: lamps() == "0 0", lamps, 6)
        time.sleep(1.1)
        L('run"LOOPS"')
        T.until("from closed", lambda: lamps() == "1 1" and see()["page"] == "loops", see, 10)
        k.press("escape")
        k.press("escape")
        if see()["page"] == "loops":
            k.click(1761, 183)
        T.until("the sounds are shown", lambda: see()["page"] == "sounds", see, 5)
        L('run"LISTS"')
        T.until("... covered", lambda: COVER() == "true", COVER, 6)
        L('run"LOOPS"')
        T.until(
            "from there too: one press",
            lambda: COVER() == "false" and see()["page"] == "loops",
            lambda: (COVER(), see()),
            6,
        )
        L('run"LISTS"')
        time.sleep(0.5)
        L('run"LISTS"')
        wait(lambda: COVER() == "false")
        k.press("escape")
        wait(lambda: see()["rows"] == "8")
        # as a window of its own
        state = lambda: int(float(L('return r.GetExtState("LoopTest","state")')))
        at = state()
        L('r.SetExtState("LoopTest","dock","0",false)')
        T.until("the panel floats", lambda: state() & 1 == 0, state, 5)
        if see()["page"] != "loops":
            L('run"LOOPS"')
        T.until(
            "... with the loops: lit",
            lambda: see()["page"] == "loops" and lamps() == "1 1",
            lambda: (see(), lamps()),
            5,
        )
        L('run"LOOPS"')
        T.until("... closed by its button", lambda: lamps() == "0 0", lamps, 5)
        time.sleep(1.1)
        L('run"LOOPS"')
        T.until(
            "... one press: there again",
            lambda: see()["page"] == "loops" and lamps() == "1 1",
            lambda: (see(), lamps()),
            8,
        )
        L('r.SetExtState("LoopTest","dock","%d",false)' % at)
        T.until("in its place again", lambda: state() & 1 == 1, state, 5)
        wait(lambda: see()["rows"] == "8")
        # regions become loops
        dialog = lambda: "Add Region" in str(r.windows()) or "Add 2" in str(r.windows())

        def add():
            k.click(1898, 1057)
            time.sleep(0.5)
            [k.press("down", 0.03, seen=False) for _ in range(6)]
            k.press("enter", seen=False)
            return wait(dialog, 5)

        new()
        L(
            'IT=r.AddMediaItemToTrack(r.GetTrack(0,0)) TK=r.AddTakeToMediaItem(IT) r.SetMediaItemTake_Source(TK,r.PCM_Source_CreateFromFile("%s/Drums/Beat One.wav")) r.SetMediaItemInfo_Value(IT,"D_LENGTH",4.8) r.SetMediaItemSelected(IT,true) r.GetSetMediaTrackInfo_String(r.GetTrack(0,0),"P_NAME","Drums",true)'
            % d
        )
        for n, f in (
            ("It's here", "It's here"),
            ('One, two "three"', "One, two three"),
            ("AC/DC: x", "AC DC x"),
            ("'quoted'", "'quoted'"),
            ("Grün & Übung", "Grün & Übung"),
            ("y" * 300, "y" * 200),
        ):
            L(
                'r.GetSetMediaItemTakeInfo_String(TK,"P_NAME",%s,true) r.UpdateArrange()'
                % json.dumps(n, ensure_ascii=False)
            )
            ok = add()
            time.sleep(0.2)
            k.press("enter", seen=False)
            T.until(
                f"a region with the name {n[:20]}: a loop",
                lambda: ok and os.path.exists(f"{mine}/Drums/{f}.wav"),
                lambda: (r.windows(), tree(mine) if os.path.exists(mine) else "-"),
                8,
            )
            if dialog():
                [k.press("escape", seen=False) for _ in range(2)]
                time.sleep(0.3)
        L(
            'r.SetMediaItemInfo_Value(IT,"B_MUTE",1) r.GetSetMediaItemTakeInfo_String(TK,"P_NAME","Silent",true)'
        )
        k.click(1898, 1057)
        time.sleep(0.5)
        [k.press("down", 0.03, seen=False) for _ in range(6)]
        k.press("enter", seen=False)
        time.sleep(0.6)
        C(
            "a muted region: a word, no window",
            not dialog() and see()["said"] == "said",
            (r.windows(), see()),
        )
        L(
            'for i=1,2 do local it=r.AddMediaItemToTrack(r.GetTrack(0,1)) local tk=r.AddTakeToMediaItem(it) r.SetMediaItemTake_Source(tk,r.PCM_Source_CreateFromFile("%s/Drums/Beat One.wav")) r.SetMediaItemInfo_Value(it,"D_LENGTH",4.8) r.SetMediaItemInfo_Value(it,"D_POSITION",i*8) r.GetSetMediaItemTakeInfo_String(tk,"P_NAME","Several "..i,true) end r.SelectAllMediaItems(0,true)'
            % d
        )
        ok = add()
        time.sleep(0.2)
        k.press("enter", seen=False)
        T.until(
            "three regions, one of them muted: the two others are saved",
            lambda: ok and sum("Several" in x for x in tree(mine)) == 2,
            lambda: (r.windows(), tree(mine)),
            10,
        )
        C(
            "... and it says so",
            see()["said"] == "said" and "Silent" not in str(tree(mine)),
            tree(mine),
        )
        # the bar of the label, when the project does not begin with bar 1
        for off in (0, 4, -3):
            q = L(
                f'r.SNM_SetIntConfigVar("projmeasoffs",{off}) r.UpdateTimeline() return r.format_timestr_pos(8,"",1)'
            )
            T.until(
                f"the project begins with bar {1 + off}: the text names the bar of the ruler",
                lambda: L('return r.GetExtState("LoopTest","where")') == q.split(".")[0],
                lambda: (L('return r.GetExtState("LoopTest","where")'), q),
                3,
            )
        L('r.SNM_SetIntConfigVar("projmeasoffs",0)')
        own = lambda: [x for x in tree(d) if not x.endswith(".reapeaks")]
        C("the sounds are as they were", own() == before, set(own()) ^ set(before))
        faults(T, L)


def test_look(T):
    """places, colours and centred text after Apple's pictures, the table, the menus, all views; dark13, or classic with the word behind it"""
    dark = "classic" not in sys.argv
    r = installed(variant="dark13" if dark else "classic", ini={"diskcheck": 0})
    h = r.dir + "/home"
    d = h + "/Samples/Pack"
    library(d)
    probe(r)
    C = T.check
    from PIL import Image

    near = lambda a, b, t=6: max(abs(x - y) for x, y in zip(a, b)) <= t
    with r:
        L, see, k = ready(r)
        k.press("o") if not dark else L('run"LOOPS"')
        T.until(
            "the loops open" + ("" if dark else " with the key O"),
            lambda: see().get("rows") == "8",
            see,
            12,
        )
        from test_bars import params

        T.until(
            "the button in the control bar is lit",
            lambda: params(r).get("lgLoops") == "1",
            lambda: params(r).get("lgLoops", "the theme does not know it: python3 theme/build.py"),
            6,
        )

        def pic():
            k.move(1300, 2)
            time.sleep(0.5)
            r.shot(r.dir + "/p.png")
            return Image.open(r.dir + "/p.png").convert("RGB")

        def ink(im, x0, x1, y0, y1, back, least=60):
            p = [
                (x, y)
                for y in range(y0, y1)
                for x in range(x0, x1)
                if max(abs(a - b) for a, b in zip(im.getpixel((x, y)), back)) > least
            ]
            return (
                (
                    min(x for x, _ in p),
                    max(x for x, _ in p),
                    min(y for _, y in p),
                    max(y for _, y in p),
                )
                if p
                else (0, 0, 0, 0)
            )

        def middle(what, im, x0, x1, y0, y1, back, t=1.0):
            a = ink(im, x0, x1, y0, y1, back)
            C(
                what + ": in the middle",
                abs((a[0] + a[1] + 1) / 2 - (x0 + x1) / 2) <= t
                and abs((a[2] + a[3] + 1) / 2 - (y0 + y1) / 2) <= t,
                (a, (x0, x1, y0, y1)),
            )

        seg = (46, 46, 46) if dark else (61, 61, 61)
        blue = (0, 98, 173) if dark else None
        sy = 215 if dark else 174
        im = pic()
        # the two words
        row = [x for x in range(1640, 1910) if near(im.getpixel((x, sy - 8)), seg, 2)]
        C(
            '"Loops | One-Shots" in the middle of the panel',
            abs((row[0] + row[-1]) / 2 - 1772) <= 3 and 108 <= row[-1] - row[0] + 1 <= 124,
            (row[0], row[-1]),
        )
        a = row[0]
        w = row[-1] - row[0] + 1
        col = [y for y in range(sy - 14, sy + 15) if near(im.getpixel((a + 6, y)), seg, 2)]
        C("19 high as in Logic", col[-1] - col[0] + 1 == 19, col)
        k.click(a + 18, sy)
        T.until("a click", lambda: see()["what"] == "loops", see)
        im = pic()
        on = im.getpixel((a + 4, sy))
        C("chosen: blue", on[2] > on[0] + 90 and (not dark or near(on, blue)), on)
        b = [x for x in range(a, a + w) if near(im.getpixel((x, sy - 8)), on, 3)]
        middle("Loops", im, b[0] + 2, b[-1] - 1, col[0] + 1, col[-1], on, 1.5)
        k.click(a + 18, sy)
        # rows: tiles, stripes; the table
        top = 233 if dark else 211
        rh = 19 if dark else 20
        if dark:
            im = pic()
            C(
                "stripes as in Logic",
                near(im.getpixel((1900, top + 6)), (25, 25, 25), 1)
                and near(im.getpixel((1900, top + rh + 6)), (20, 20, 20), 1),
                (im.getpixel((1900, top + 6)), im.getpixel((1900, top + rh + 6))),
            )
        else:
            im = pic()
            C("the table stands there at once", see()["table"] == "true", see())
        tile = lambda i: im.getpixel((1635, top + i * rh + (rh - 13) // 2 + 2))
        C(
            "tiles: blue for audio, green for MIDI",
            near(tile(0), (42, 98, 173), 4) and near(tile(2), (73, 162, 50), 4),
            (tile(0), tile(2)),
        )
        more = (1898, 1057) if dark else (1650, 1057)

        def menu(n):
            k.click(*more)
            time.sleep(0.5)
            [k.press("down", 0.03, seen=False) for _ in range(n)]
            k.press("enter", seen=False)
            time.sleep(0.5)

        if dark:
            menu(1)
            T.until("Show Attributes", lambda: see()["table"] == "true", see)
            top += 22
        k.click(1700, top - 11)
        T.until(
            "the head: by name",
            lambda: see()["sort"] == "name+" and see()["first"] == "Acid Line",
            see,
        )
        k.click(1700, top - 11)
        T.until(
            "... the other way round",
            lambda: see()["sort"] == "name-" and see()["first"] == "Slow Strings loop",
            see,
        )
        k.click(1700, top - 11)
        T.until(
            "... and back",
            lambda: see()["sort"] == "relevance+" and see()["first"] == "Acid Line",
            see,
        )
        k.click(1882, top - 11)
        T.until(
            "by tempo",
            lambda: see()["sort"] == "tempo+" and see()["first"] == "Deep Bass 90 Am",
            see,
        )
        k.click(1840, top - 11)
        T.until(
            "by bars",
            lambda: see()["sort"] == "bars+" and see()["first"] in ("Oh Yeah 128bpm Fmaj",),
            see,
        )
        k.click(1795, top - 11)
        T.until("by key", lambda: see()["sort"] == "key+" and see()["first"] == "Chord Riff", see)
        k.click(1795, top - 11)
        k.click(1795, top - 11)
        wait(lambda: see()["sort"] == "relevance+")
        im = pic()
        tx = [x for x in range(1862, 1900) if im.getpixel((x, top + rh // 2 + 1))[0] > 110]
        C("numbers in the column of the tempo", bool(tx), tx)
        # player
        k.click(1720, top + rh // 2)
        T.until("plays", lambda: see()["now"] != "-", see)
        py = 1009
        k.move(1300, 2)
        time.sleep(0.9)
        r.shot(r.dir + "/p.png")
        im = Image.open(r.dir + "/p.png").convert("RGB")
        box = [x for x in range(1660, 1920) if near(im.getpixel((x, py - 8)), (48, 108, 190), 4)]
        C(
            "the picture of the sound begins and ends as in Logic",
            (box[0], box[-1]) == (1669, 1910) or abs(box[0] - 1669) < 3 and abs(box[-1] - 1910) < 3,
            (box[0], box[-1]),
        )
        C(
            "... with sound in it, bright and dimmed",
            any(near(im.getpixel((x, py)), (206, 226, 255), 12) for x in range(1667, 1912))
            and any(near(im.getpixel((x, py)), (127, 167, 222), 12) for x in range(1667, 1912)),
        )
        bk = im.getpixel((1636, py))
        st = ink(im, 1634, 1660, 1000, 1019, bk)
        C(
            "the sign to stop: a square in the middle of its button",
            st[1] - st[0] == st[3] - st[2]
            and abs((st[0] + st[1]) / 2 - 1646) <= 1
            and abs((st[2] + st[3]) / 2 - 1009) <= 1,
            st,
        )
        k.press("escape")
        # volume
        if dark:
            k.click(1864, 1057)
            time.sleep(0.4)
            k.drag(1852, 1025, 1790, 1025)
            k.press("escape")
        else:
            k.drag(1874, 1057, 1840, 1057)
        T.until("the volume of the preview", lambda: float(see()["volume"]) < 0.7, see)
        v = see()["volume"]
        menu(4)
        T.until("Use Project Tempo: off", lambda: see()["tempo"] == "false", see)
        menu(5)
        T.until("Use Project Key: on", lambda: see()["inkey"] == "true", see)
        # a region becomes a loop: the window asks for name, instrument and key
        L(
            'r.InsertTrackAtIndex(0,true) local t=r.GetTrack(0,0) r.GetSetMediaTrackInfo_String(t,"P_NAME","Bass",true) local it=r.CreateNewMIDIItemInProj(t,0,4,false) r.MIDI_InsertNote(r.GetActiveTake(it),false,false,0,960,0,40,90,false) r.GetSetMediaItemTakeInfo_String(r.GetActiveTake(it),"P_NAME","Own Line",true) r.SelectAllMediaItems(0,false) r.SetMediaItemSelected(it,true) r.UpdateArrange()'
        )
        menu(6)
        T.until("Add Region to Loops asks", lambda: "Add Region" in str(r.windows()), r.windows, 5)
        k.press("enter", seen=False)
        T.until(
            "... and writes it into the folder of its kind",
            lambda: os.path.exists(h + "/Documents/My Loops/Bass/Own Line.mid"),
            lambda: tree(h + "/Documents"),
            8,
        )
        T.until(
            "it is in the list and chosen",
            lambda: see()["rows"] == "9" and see()["key"] == "Own Line",
            see,
            10,
        )
        # everything in one list
        if dark:
            k.click(1646, 183)
            T.until(
                "the view All holds the loops as well",
                lambda: see()["page"] == "all" and int(see()["rows"]) > 100,
                see,
            )
            k.click(1755, 150)
            [k.press(c, 0.03, seen=False) for c in "deep"]
            T.until(
                "... found",
                lambda: see()["rows"] in ("1", "2") and see()["first"] == "Deep Bass 90 Am",
                see,
                6,
            )
            k.press("enter")
            T.until("... and heard", lambda: see()["now"] == "Deep Bass 90 Am", see, 5)
        C(
            "nothing but my own track in the project",
            L('return r.CountTracks(0).." "..r.CountMediaItems(0)') == "1 1",
        )
        L('run"LIBRARY"')
        T.until(
            "closed", lambda: L('return lamp("LIBRARY").." "..lamp("LOOPS")') == "0 0", timeout=6
        )
        time.sleep(1.1)
        L('run"LOOPS"')
        T.until(
            "opened again: the settings are kept",
            lambda: (
                (see()["tempo"], see()["inkey"], see()["table"], see()["volume"])
                == ("false", "true", "true", v)
            ),
            see,
            10,
        )
        faults(T, L)


def test_edges(T):
    """everything that comes between: windows over the panel, other projects, recording, frozen tracks, files that are gone, favourites, menus"""
    r = installed(ini={"diskcheck": 0})
    h = r.dir + "/home"
    d = h + "/Samples/Pack"
    library(d)
    probe(r)
    C = T.check
    from PIL import Image

    with r:
        L, see, k = ready(r)
        L('run"LOOPS"')
        T.until("the loops are there", lambda: see().get("rows") == "8", see, 12)
        undo = lambda: L(
            'return tostring(r.Undo_CanUndo2(0)).." "..r.CountTracks(0).." "..r.CountMediaItems(0)'
        )
        play = lambda i, n: (
            k.click(1720, ROW(i)),
            T.until("plays " + n, lambda: see()["now"] == n, see, 5),
        )
        shot = lambda: (r.shot(r.dir + "/p.png"), Image.open(r.dir + "/p.png").convert("RGB"))[1]
        # the moving line paints only its picture: the rest stays as it is
        play(1, "Beat One")
        k.move(1300, 2)
        time.sleep(0.6)
        a = shot()
        time.sleep(1.7)
        b = shot()
        diff = [
            (x, y)
            for y in range(100, 1080)
            for x in range(1626, 1920)
            if a.getpixel((x, y)) != b.getpixel((x, y))
        ]
        C(
            "only the picture of the sound changes while it plays, its round corners stay",
            diff
            and all(1668 <= x <= 1911 and 1000 + LOW <= y <= 1018 + LOW for x, y in diff)
            and not {
                (x, y)
                for x in (1668, 1669, 1910, 1911)
                for y in (1000 + LOW, 1001 + LOW, 1017 + LOW, 1018 + LOW)
            }
            & set(diff),
            diff and (min(diff), max(diff), len(diff)),
        )
        k.click(1864, 1057)
        T.until("the window of the volume", lambda: see()["pop"] == "pop", see, 4)
        k.press("escape")
        T.until(
            "Escape closes it, the sound goes on",
            lambda: see()["pop"] == "-" and see()["now"] == "Beat One",
            see,
            4,
        )
        k.press("escape")
        T.until("the next one stops the sound", lambda: see()["now"] == "-", see, 4)
        # favourites
        u = undo()
        k.move(1720, ROW(4))
        time.sleep(0.3)
        k.click(1892, ROW(4))
        fav = lambda: (
            "House 124bpm" in open(r.dir + "/Data/ReaPertino/favorites.txt").read()
            if os.path.exists(r.dir + "/Data/ReaPertino/favorites.txt")
            else False
        )
        T.until(
            "the heart makes a favourite and does not play",
            lambda: fav() and see()["now"] == "-",
            lambda: (tree(r.dir + "/Data/ReaPertino"), see()),
            4,
        )
        k.click(1892, ROW(4))
        T.until("... and takes it back", lambda: not fav(), timeout=4)
        # the menu of a loop
        k.move(1720, ROW(1))
        time.sleep(0.2)
        k.button(3, 1)
        time.sleep(0.1)
        k.button(3, 0)
        time.sleep(0.5)
        k.press("down", 0.05, seen=False)
        k.press("enter", seen=False)
        T.until(
            "right click: New Track with Loop",
            lambda: undo() == "ReaPertino: Add loop Beat One 1 1",
            undo,
            6,
        )
        L("r.Undo_DoUndo2(0)")
        C("taken back", L("return r.CountTracks(0)") == "0")
        # preview only when asked for
        L('r.SetExtState("ReaPertinoLive","x","",false)')
        k.click(1898, 1057)
        time.sleep(0.5)
        [k.press("down", 0.05, seen=False) for _ in range(2)]
        k.press("enter", seen=False)
        time.sleep(0.4)
        k.click(1720, ROW(3))
        T.until(
            "Play Preview on Selection off: a click only chooses",
            lambda: see()["key"] == "Deep Bass 90 Am" and see()["now"] == "-",
            see,
            4,
        )
        k.click(1646, 1009)
        T.until("... the button plays", lambda: see()["now"] == "Deep Bass 90 Am", see, 4)
        k.press("escape")
        k.click(1898, 1057)
        time.sleep(0.5)
        [k.press("down", 0.05, seen=False) for _ in range(2)]
        k.press("enter", seen=False)
        time.sleep(0.4)
        # another project
        # the bar with the projects moves the panel down
        play(1, "Beat One")
        L("r.Main_OnCommand(40859,0)")
        T.until("another project: silent", lambda: see()["now"] == "-", see, 4)
        time.sleep(0.5)
        k.click(1720, ROW(5))
        wait(lambda: see()["now"] != "-")
        k.press("enter")
        T.until(
            "... a loop goes into the one that is open",
            lambda: undo().startswith("ReaPertino: Add loop") and undo().endswith(" 1 1"),
            undo,
            6,
        )
        L(f'r.Main_SaveProjectEx(0,"{r.dir}/other.rpp",8) r.Main_OnCommand(40860,0) return 1')
        wait(lambda: L("return tostring(r.EnumProjects(1))") == "nil")
        time.sleep(0.5)
        T.until("the first one is untouched", lambda: L("return r.CountTracks(0)") == "0", undo, 4)
        # recording: silent, nothing new
        L(
            'r.InsertTrackAtIndex(0,true) local t=r.GetTrack(0,0) r.SetMediaTrackInfo_Value(t,"I_RECMODE",2) r.SetMediaTrackInfo_Value(t,"I_RECARM",1) r.SetOnlyTrackSelected(t)'
        )
        play(1, "Beat One")
        L("r.Main_OnCommand(1013,0)")
        T.until("recording starts", lambda: int(L("return r.GetPlayState()")) & 4, timeout=5)
        T.until("... silent", lambda: see()["now"] == "-", see, 4)
        L("r.Main_OnCommand(40667,0)")
        wait(lambda: L("return r.GetPlayState()") == "0")
        L("r.Main_OnCommand(1007,0)")
        play(1, "Beat One")
        L("r.Main_OnCommand(1013,0)")
        T.until(
            "recording from the middle of playing: silent too",
            lambda: int(L("return r.GetPlayState()")) & 4 and see()["now"] == "-",
            see,
            5,
        )
        n = undo()
        k.click(1720, ROW(4))
        time.sleep(0.5)
        C(
            "no preview while recording, a word",
            see()["now"] == "-" and see()["said"] == "said",
            see(),
        )
        k.press("enter")
        time.sleep(0.5)
        C("... and no new region", undo().split()[-2:] == n.split()[-2:], (n, undo()))
        L("r.Main_OnCommand(40667,0)")
        wait(lambda: L("return r.GetPlayState()") == "0")
        k.press("escape")
        k.press("escape")
        # frozen
        L(
            'local t=r.GetTrack(0,0) r.SetMediaTrackInfo_Value(t,"I_RECARM",0) r.SetOnlyTrackSelected(t) r.SetEditCurPos(0,false,false)'
        )
        k.click(1720, ROW(1))
        wait(lambda: see()["now"] != "-")
        k.press("enter")
        T.until("on the audio track", lambda: undo().endswith(" 1 1"), undo, 6)
        L("r.Main_OnCommand(41223,0)")
        T.until(
            "frozen",
            lambda: L(
                'return r.GetMediaTrackInfo_Value(r.GetTrack(0,0),"I_FREEZECOUNT")'
            ).startswith("1"),
            timeout=15,
        )
        n = L("return r.CountTrackMediaItems(r.GetTrack(0,0))")
        k.click(1720, ROW(4))
        wait(lambda: see()["now"] != "-")
        k.press("enter")
        T.until(
            "a frozen track is left alone: a new one",
            lambda: (
                L("return r.CountTracks(0)") == "2"
                and L("return r.CountTrackMediaItems(r.GetTrack(0,0))") == n
            ),
            undo,
            6,
        )
        # a MIDI loop through a track that goes away
        L(
            'r.InsertTrackAtIndex(2,true) local t=r.GetTrack(0,2) r.TrackFX_AddByName(t,"ReaSynth",false,-1) r.SetOnlyTrackSelected(t)'
        )
        play(2, "Chord Riff")
        L('r.DeleteTrack(r.GetTrack(0,2)) r.Undo_OnStateChange("gone")')
        T.until("its track is deleted: silent", lambda: see()["now"] == "-", see, 4)
        # gone files, new files
        n = undo()
        os.rename(d + "/Drums/House 124bpm.wav", d + "/House 124bpm.off")
        k.click(1720, ROW(4))
        time.sleep(0.6)
        C(
            "a file that is gone: a word, no sound",
            see()["now"] == "-" and see()["said"] == "said",
            see(),
        )
        k.press("enter")
        time.sleep(0.5)
        C("... nothing in the project", undo() == n, (n, undo()))
        put(d + "/Drums/A New One 110bpm.wav", wav(clicks(8, 110)))
        k.click(1898, 1057)
        time.sleep(0.5)
        [k.press("up", 0.05, seen=False) for _ in range(4)]
        k.press("enter", seen=False)
        T.until(
            "Search for Loops Again: the new one is there, the old one gone",
            lambda: see()["rows"] == "8" and see()["first"] == "A New One 110bpm",
            see,
            12,
        )
        faults(T, L)


PARTS = {
    "files": test_files,
    "many": test_many,
    "place": test_place,
    "sound": test_sound,
    "tempo": test_tempo,
    "heard": test_heard,
    "saved": test_saved,
    "panel": test_panel,
    "drag": test_drag,
    "hands": test_hands,
    "look": test_look,
    "edges": test_edges,
}
if __name__ == "__main__":
    bad = 0
    for n in [x for x in sys.argv[1:] if x != "classic"] or PARTS:
        T = Report("loops " + " ".join([n] + [x for x in sys.argv[1:] if x == "classic"]))
        PARTS[n](T)
        bad |= T.end()
    sys.exit(bad)
