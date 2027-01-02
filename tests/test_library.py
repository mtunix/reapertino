#!/usr/bin/env python3
"""The library: test_library.py files (finding, sorting, searching, with small made-up files), lab (the panel with mouse and keyboard, only REAPER's own instruments),
save (a channel strip setting: its file, and that none is replaced without a yes), settings (choosing channel strip settings, and the hint when automation
is lost), look [classic] (places, colours and centred text after Logic's
browser, its buttons, columns, filters), plugins (loads sounds into the real Surge XT, Dexed, DecentSampler, sfizz, Vital; each is skipped when it is not in ~/.vst3)

The plug-ins get a private HOME with made-up or copied sounds, nothing of yours is opened for writing. The panel is docked at the right of a window of 1920x1080."""

from common import *
from common import panel_double as double
import base64, json, math, re, shutil, struct, wave

MOD = ROOT + "/scripts/reapertino_sounds.lua"
REAL = os.path.expanduser("~")


def write(p, s):
    os.makedirs(os.path.dirname(p), exist_ok=True)
    open(p, "wb").write(s if isinstance(s, bytes) else s.encode())


def fxp(name):
    x = f'<?xml version="1.0" encoding="UTF-8" ?><patch revision="22"><meta name="{name}" category="X" comment="" author="me" /></patch>'.encode()
    b = b"sub3" + struct.pack("<8I", len(x), *[0] * 7) + x
    return (
        b"CcnK"
        + struct.pack(">I", len(b) + 52)
        + b"FPCh"
        + struct.pack(">I", 1)
        + b"cjs3"
        + struct.pack(">II", 1, 0)
        + b"\0" * 28
        + struct.pack(">I", len(b))
        + b
    )


def syx(names):
    b = b"".join(b"\0" * 118 + n.encode("latin1").ljust(10)[:10] for n in names)
    return b"\xf0\x43\0\x09\x20\0" + b + bytes([-sum(b) & 127]) + b"\xf7"


SCAN = "SND.scan() while SND.step(.05) do end return SND.fault or #SND.list"


def test_files(T):
    r = lab(ini={"undomaxmem": 100})
    h = r.dir + "/home"
    sg = h + "/.local/share/surge-xt/"
    odd = [
        "Quote \" and ' <b>&.fxp",
        "semi;colon|pipe#7.fxp",
        "]]..os.exit()--.fxp",
        "ümläut 音.fxp",
        "%s %d%%.fxp",
        "x" * 200 + ".fxp",
    ]
    for p in (
        "patches_factory/Basses/Acid One",
        "patches_factory/Pads/Warm",
        "patches_factory/Keys/Clav 2",
        "patches_factory/Percussion/Kick It",
        "patches_3rdparty/Some Author/Leads/Screamer",
        "patches_3rdparty/Some Author/Sequences/Bass Runner",
    ):
        write(sg + p + ".fxp", fxp(p.split("/")[-1]))
    for n in odd:
        write(sg + "patches_3rdparty/Odd/FX/" + n, fxp("x"))
    open(os.fsencode(sg + "patches_3rdparty/Odd/FX/") + b"bad \xff\xfe utf.fxp", "wb").write(
        fxp("x")
    )
    write(sg + "patches_3rdparty/Odd/FX/two\nlines.fxp", fxp("x"))
    write(sg + "patches_3rdparty/Odd/FX/.hidden.fxp", fxp("x"))
    write(sg + "patches_3rdparty/Odd/FX/readme.txt", "no sound")
    os.symlink(sg + "patches_3rdparty/Odd", sg + "patches_3rdparty/Odd/again")
    write(
        h + "/Samples/Orchestra/1st-violin-SEC-pizzicato.dspreset",
        "<DecentSampler><groups/></DecentSampler>",
    )
    write(
        h + "/Samples/Orchestra/violin-KS.dspreset",
        '<DecentSampler><midi><note note="1"/></midi></DecentSampler>',
    )
    write(h + "/Samples/Grand/Grand Piano.sfz", "<region> sample=a.wav")
    write(h + "/Samples/Grand/data/part.sfz", "<region>")
    write(
        h + "/.local/share/DigitalSuburban/Dexed/Cartridges/One.syx",
        syx(["E.PIANO 1", "BRASS   1", "a\\~\x7f"] + ["INIT VOICE"] * 29),
    )
    write(h + "/.local/share/DigitalSuburban/Dexed/Cartridges/broken.syx", b"\xf0\x43" + b"1" * 50)
    write(
        h + "/.vital/User/Presets/Deep Bass.vital",
        json.dumps({"preset_style": "Bass", "settings": {}}),
    )
    with r:
        L = lambda c, t=25: r.lua("local r=reaper " + c, timeout=t)
        L(
            '''local real=r.EnumInstalledFX local own={"Surge XT","DecentSampler","sfizz","Dexed","Vital"} FAKE=true
          r.EnumInstalledFX=function(i) if not FAKE then return real(i) end local n=own[i+1] if n then return true,"VST3i: "..n.." (Somebody)","/x/"..n..".vst3<"..i end return false end SND=dofile("'''
            + MOD
            + """")"""
        )
        n = L(SCAN)
        names = lambda: L(
            'local o={} for _,e in ipairs(SND.list) do if e.kind~="plugin" then o[#o+1]=e.kind..":"..e.cat..":"..e.name..":"..(e.by or "") end end return table.concat(o,"\\n")'
        ).split("\n")
        l = names()
        one = lambda s: [x for x in l if ":" + s + ":" in x]
        for name, want in (
            ("Acid One", "surge:syn_bass:Acid One:Factory"),
            ("Warm", "surge:syn_pad:Warm:Factory"),
            ("Clav 2", "surge:keys:Clav 2:Factory"),
            ("Kick It", "surge:drums:Kick It:Factory"),
            ("Screamer", "surge:syn_lead:Screamer:Some Author"),
            ("Bass Runner", "surge:syn_seq:Bass Runner:Some Author"),
            ("1st Violin Section Pizzicato", "ds:strings:1st Violin Section Pizzicato:Orchestra"),
            ("Grand Piano", "sfz:piano:Grand Piano:Grand"),
            ("E.PIANO 1", "dexed:keys:E.PIANO 1:One"),
        ):
            T.check(name, one(name) == [want], one(name) or l[:5])
        T.check(
            "voices as Dexed shows them", one("aY><") != [], [x for x in l if x.startswith("dexed")]
        )
        T.check("empty voices are left out", sum(x.startswith("dexed") for x in l) == 3)
        T.check("key switches are left out", not [x for x in l if "KS" in x])
        T.check("parts of an instrument are left out", not one("part"))
        T.check("hidden files too", not one("hidden"))
        T.check(
            "odd names",
            all([x for x in l if n[:-4].replace("  ", " ") in x] for n in odd),
            [n[:20] for n in odd if not [x for x in l if n[:-4] in x]],
        )
        T.check(
            "a loop of links ends", sum(":Kick It:" in x for x in l) == 1 and len(l) < 130, len(l)
        )
        T.check(
            "bad UTF-8 is replaced",
            any(":bad ?? utf:" in x for x in l),
            [x for x in l if "bad" in x],
        )
        T.check("no name over two lines", not any("two" in x for x in l))
        T.check(
            "Vital by its style",
            any(x.startswith("vital:syn_bass:Deep Bass") for x in l),
            [x for x in l if "vital" in x],
        )
        f = lambda q: L(
            f'local o={{}} for _,e in ipairs(SND.search(SND.list,{json.dumps(q)})) do if e.kind~="plugin" then o[#o+1]=e.name end end return table.concat(o,"|")'
        )
        T.check(
            "words in any order",
            f("author lead") == f("LEAD  some author") == "Screamer",
            f("author lead"),
        )
        T.check("all words are needed", f("screamer violin") == "")
        T.check("signs are signs", f("%s") == "%s %d%%" and f(".*") == "", (f("%s"), f(".*")))
        T.check("names first", f("bass").startswith("Bass Runner"), f("bass"))
        T.check("by instrument", f("dexed brass") == "BRASS 1", f("dexed brass"))
        T.check(
            "a kind contains its parts",
            L(
                'local e for _,q in ipairs(SND.list) do if q.name=="Warm" then e=q end end return tostring(SND.inside("syn",e))..tostring(SND.inside("syn_pad",e))..tostring(SND.inside("piano",e))'
            )
            == "truetruefalse",
        )
        T.check(
            "kinds for tracks",
            L(
                'return SND.for_symbol("bass")[1]..SND.for_symbol("violin")[1]..SND.for_symbol("synth")[1]..#SND.for_symbol("mic")'
            )
            == "bassstringssyn0",
        )
        L(
            'for _,e in ipairs(SND.list) do if e.name=="Warm" or e.path:find("os.exit",1,true) then SND.set_favorite(e.id,true) end end'
        )
        L('SND=dofile("' + MOD + '")')
        T.check(
            "favorites are kept",
            L("local n=0 for _ in pairs(SND.favorites()) do n=n+1 end return n") == "2",
        )
        fv = r.dir + "/Data/ReaPertino/favorites.txt"
        a = open(fv).read()
        os.chmod(fv, 0)
        q = L('SND=dofile("' + MOD + '") return tostring(SND.set_favorite("x|new",true))')
        os.chmod(fv, 0o644)
        T.check(
            "favorites that cannot be read are not written over",
            q == "false" and open(fv).read() == a,
            q,
        )
        L('SND=dofile("' + MOD + '")')
        q = L(
            'local o=SND.tell_apart{{id="a",name="Bass 1",kind="surge",by="Ann",path="/x/One/Bass 1.fxp"},{id="b",name="Bass 1",kind="surge",by="Bob",path="/x/Two/Bass 1.fxp"},{id="c",name="Solo",kind="surge",by="Ann",path="/x/One/Solo.fxp"},{id="d",name="Pad",kind="surge",by="Ann",path="/x/One/Pad.fxp"},{id="e",name="Pad",kind="surge",by="Ann",path="/x/Two/Pad.fxp"},{id="f",name="Key",kind="surge",by="Ann",path="/x/One/Key.fxp"},{id="g",name="Key",kind="dexed",by="Ann",path="/x/One/Key.syx"}} return table.concat({tostring(o.a),tostring(o.b),tostring(o.c),tostring(o.d),tostring(o.e),tostring(o.f)},"|")'
        )
        T.check("what tells sounds of the same name apart", q == "Ann|Bob|nil|One|Two|nil", q)
        L("SND.scan(true) while SND.version==0 do SND.step(.01) end")
        T.check("the kept list is the same", names() == l, (len(names()), len(l)))
        L("while SND.step(.05) do end")
        v = L("return SND.version")
        T.check("nothing new: no new list", v == "1", v)
        write(h + "/own folder/Glass Bell.fxp", fxp("Glass Bell"))
        write(h + "/own folder/no patch.fxp", b"CcnK" + b"0" * 80)
        L(f'SND.set_folders{{"{h}/own folder","{h}/missing"}}')
        L(SCAN)
        l = names()
        T.check(
            "own folder",
            one("Glass Bell") == ["surge:mallet:Glass Bell:own folder"] and not one("no patch"),
            one("Glass Bell"),
        )
        shutil.rmtree(h + "/own folder")
        L(SCAN)
        l = names()
        T.check("gone after the next search", not one("Glass Bell"))
        L("FAKE=false r.InsertTrackAtIndex(0,true)")
        q = L(
            'local e for _,x in ipairs(SND.list) do if x.name=="Warm" then e=x end end SND=dofile("'
            + MOD
            + '") local ok,why=SND.load(r.GetTrack(0,0),e) return tostring(ok).." "..why.." "..r.TrackFX_GetCount(r.GetTrack(0,0))'
        )
        T.check(
            "message without the plug-in", q == "false Surge XT is not installed (as VST3). 0", q
        )
        q = L(SCAN)
        T.check("no plug-in, no sounds", names() == [""], names()[:3])
        T.check(
            "nothing was written beside the sounds",
            sorted(os.listdir(sg)) == ["patches_3rdparty", "patches_factory"],
        )
        open(r.dir + "/Data/ReaPertino/sounds.txt", "wb").write(
            b"ReaPertinoSounds 1\nsurge\tpiano\tbad \xff\xfe\tme \xff\t\t\t/x.fxp\n\xff\nsurge\t\n"
        )
        q = L(
            'FAKE=true SND=dofile("'
            + MOD
            + '") SND.scan(true) while SND.version==0 do SND.step(0) end local n=0 for _,e in ipairs(SND.list) do if e.kind=="surge" then n=n+1 if not utf8.len(e.name..e.by) then n=99 end end end return n'
        )
        T.check("a damaged list of the last time", q == "1", q)
        with open(h + "/huge.fxp", "wb") as f:
            f.write(fxp("x"))
            f.truncate(1 << 30)
        write(h + "/noise.fxp", fxp("x")[:64] + bytes(range(256)) * 9)
        q = L(
            f'local o={{}} for _,n in ipairs{{"huge","noise"}} do o[#o+1]=tostring((SND.KINDS.surge.read{{path="{h}/"..n..".fxp"}})) end return table.concat(o," ")'
        )
        T.check("huge and damaged patches are refused", q == "nil nil", q)


STATE = """local t=r.GetSelectedTrack(0,0) if not t then return "none" end local o={} for i=0,r.TrackFX_GetCount(t)-1 do local _,n=r.TrackFX_GetFXName(t,i,"") o[#o+1]=n:match(": ([%w ]+)"):gsub(" $","") end local _,s=r.GetSetMediaTrackInfo_String(t,"P_EXT:reapertino_sound","",false) return table.concat(o,",").."|"..(s:match("^[^\\n]*\\n([^\\n]*)") or "")"""


def presets(r):
    d = struct.pack("<10f", *[0.3] * 10)

    def ini(names):
        return "[General]\r\nNbPresets=%d\r\n" % len(names) + "".join(
            "[Preset%d]\r\nData=%s\r\nLen=%d\r\nName=%s\r\n"
            % (i, (d + bytes([sum(d) & 255])).hex().upper(), len(d), n)
            for i, n in enumerate(names)
        )

    write(
        r.dir + "/presets/vst-reasynth.ini",
        ini(["Test Bass", "Test Lead", "Test Pad"] + [f"Pluck {i:02}" for i in range(60)]),
    )


def test_lab(T):
    r = installed(ini={"diskcheck": 0})  # no warning about a full disk when the test records
    # sounds without foreign plug-ins: presets that REAPER keeps for ReaSynth
    presets(r)
    r.start()
    r.close_about()
    r.scene()
    time.sleep(1)
    k = Keys(r.d, r)
    try:
        L = lambda c: r.lua("local r=reaper " + c)
        st = lambda: L(STATE)
        undo = lambda: L("return tostring(r.Undo_CanUndo2(0))")
        on = lambda: (
            int(L('return r.GetToggleCommandState(r.NamedCommandLookup("_RSREAPERTINO_LIBRARY"))'))
            == 1
        )

        def say(t):
            for c in t:
                k.press(c if c != " " else "space", 0.02, seen=False)
            k.seen()

        if not on():
            L('r.Main_OnCommand(r.NamedCommandLookup("_RSREAPERTINO_LIBRARY"),0)')
            wait(on)
            time.sleep(2)
        T.until("the panel opens", lambda: on())
        # the buttons of the two views, while the other one is shown
        SEARCH = (1800, 150)
        INST = (1713, 183)
        FX = (1826, 183)
        CLEAR = (1868, 150)
        ROW1 = 209
        L(
            'r.InsertTrackAtIndex(0,true) r.GetSetMediaTrackInfo_String(r.GetTrack(0,0),"P_NAME","Zed",true) r.SetOnlyTrackSelected(r.GetTrack(0,0))'
        )
        time.sleep(0.8)
        k.click(*SEARCH)
        say("test reasynth")
        time.sleep(0.4)
        k.press("down")
        time.sleep(0.9)
        T.until(
            "typed, arrow: first result",
            lambda: st() == "ReaSynth|Test Bass" and undo() == "ReaPertino: Sound Test Bass",
            lambda: (st(), undo()),
        )
        k.press("down")
        k.press("down")
        time.sleep(0.9)
        T.until(
            "quick arrows: only the last one", lambda: st() == "ReaSynth|Test Pad", lambda: st()
        )
        L("r.Undo_DoUndo2(0)")
        time.sleep(1.2)
        T.until("one undo step", lambda: st() == "ReaSynth|Test Bass", lambda: st())
        k.press("escape")
        time.sleep(0.5)
        k.click(*SEARCH)
        say("test reasynth")
        k.press("enter")
        time.sleep(0.8)
        T.until("Enter leaves the field", lambda: st() == "ReaSynth|Test Bass", lambda: st())
        L('r.TrackFX_AddByName(r.GetTrack(0,0),"ReaEQ",false,-1)')
        k.press("down")
        time.sleep(0.9)
        T.until(
            "arrow in the list, effects stay",
            lambda: st() == "ReaSynth,ReaEQ|Test Lead",
            lambda: st(),
        )
        k.press("space")
        time.sleep(0.4)
        T.until("Space plays", lambda: L("return r.GetPlayState()") == "1")
        k.press("space")
        time.sleep(0.3)
        T.until(
            "all MIDI",
            lambda: (
                L('return r.GetMediaTrackInfo_Value(r.GetTrack(0,0),"I_RECINPUT")//1')
                == str(4096 | 63 << 5) + ".0"
            ),
            lambda: L('return r.GetMediaTrackInfo_Value(r.GetTrack(0,0),"I_RECINPUT")'),
        )
        k.press("escape")
        time.sleep(0.3)
        k.click(*SEARCH)
        say("reasamplo")
        k.press("enter")
        time.sleep(1)
        T.until(
            "other instrument, same place",
            lambda: st() == "ReaSamplOmatic5000,ReaEQ|ReaSamplOmatic5000",
            lambda: st(),
        )
        k.press("cmd+z")
        time.sleep(1)
        T.until("Ctrl+Z reaches REAPER", lambda: st() == "ReaSynth,ReaEQ|Test Lead", lambda: st())
        k.press("escape")
        L("r.SetTrackSelected(r.GetTrack(0,0),false) r.SetTrackSelected(r.GetMasterTrack(0),true)")
        time.sleep(0.8)
        n = L("return r.TrackFX_GetCount(r.GetMasterTrack(0))")
        k.click(*SEARCH)
        say("test lead")
        k.press("enter")
        time.sleep(0.8)
        T.check("nothing on the output", L("return r.TrackFX_GetCount(r.GetMasterTrack(0))") == n)
        k.press("escape")
        k.press("escape")
        L("r.SetTrackSelected(r.GetMasterTrack(0),false) r.SetOnlyTrackSelected(r.GetTrack(0,0))")
        time.sleep(0.8)
        k.click(*FX)
        time.sleep(0.4)
        k.click(*SEARCH)
        say("reacomp")
        k.press("enter")
        time.sleep(1)
        T.until(
            "effect by Enter",
            lambda: (
                st().startswith("ReaSynth,ReaEQ,ReaComp|")
                and undo() == "ReaPertino: Insert ReaComp"
            ),
            lambda: (st(), undo()),
        )
        T.until(
            "its window opens",
            lambda: (
                L("return tostring(r.TrackFX_GetFloatingWindow(r.GetTrack(0,0),2)~=nil)") == "true"
            ),
        )
        L("r.TrackFX_Show(r.GetTrack(0,0),2,2)")
        time.sleep(0.3)
        # signs and Delete while a list has the keyboard: "." was sent as Delete and removed regions
        new = lambda items="": (
            L(
                "r.InsertTrackAtIndex(0,true) local t=r.GetTrack(0,0) r.SetOnlyTrackSelected(t) "
                + items
                + ' r.Undo_OnStateChangeEx2(0,"base",-1,-1)'
            ),
            time.sleep(0.7),
        )
        n = lambda: L(
            'local t=r.GetTrack(0,0) return r.CountTracks(0).." "..r.CountTrackMediaItems(t).." "..r.TrackFX_GetCount(t)'
        )
        hit = lambda f: (f(k, 1700, ROW1), time.sleep(0.3))  # the one result
        one = lambda k, x, y: k.click(x, y)
        k.press("escape")
        k.press("escape")
        k.click(*INST)
        time.sleep(0.4)
        new(
            "r.SelectAllMediaItems(0,false) for i=0,2 do r.SetMediaItemSelected(r.CreateNewMIDIItemInProj(t,i*9,i*9+4),true) end r.SetEditCurPos(8,false,false)"
        )
        k.click(*SEARCH)
        say("test pad")
        k.press("enter")
        time.sleep(0.9)
        pos = lambda: float(L("return r.GetCursorPosition()"))
        T.until(
            "sound beside regions",
            lambda: st() == "ReaSynth|Test Pad" and n().endswith(" 3 1"),
            lambda: (st(), n()),
        )
        a = n()
        k.press("period")
        time.sleep(0.4)
        T.until(
            '"." goes forward, nothing is deleted',
            lambda: n() == a and pos() > 8,
            lambda: (n(), pos()),
        )
        k.press("comma")
        time.sleep(0.4)
        T.until('"," goes back', lambda: pos() <= 8, lambda: pos())
        k.press("delete")
        k.press("backspace")
        time.sleep(0.4)
        T.check("Delete in the list deletes no regions", n() == a, n())
        L("r.SelectAllMediaItems(0,false)")
        k.press("delete")
        time.sleep(0.4)
        T.check("and no track", n() == a, n())
        k.press("minus")
        time.sleep(0.4)
        T.check('"-" opens no window', "Import" not in r.windows(), r.windows())
        # a double click does it once
        new()
        k.press("escape")
        k.click(*SEARCH)
        say("test pad")
        hit(double)
        time.sleep(1)
        T.until("double click loads", lambda: st() == "ReaSynth|Test Pad", lambda: st())
        L("r.Undo_DoUndo2(0)")
        time.sleep(0.4)
        T.until("double click on a sound: one undo step", lambda: undo() == "base", lambda: undo())
        k.click(*FX)
        time.sleep(0.4)
        k.click(*SEARCH)
        say("reacomp")
        double(k, 1700, ROW1)
        time.sleep(1)
        T.until("double click on an effect: one plug-in", lambda: n().endswith(" 0 1"), lambda: n())
        # REAPER crashed when the window that had the keyboard before was closed
        for i in range(6):
            k.click(1700, 700)
            L("local t=r.GetTrack(0,0) r.TrackFX_Show(t,0,2) r.TrackFX_Delete(t,0)")
            time.sleep(0.2)
            k.press("period")
            k.click(1700, 700)
            k.click(1700, ROW1)
            time.sleep(0.6)
        T.until("closed plug-in windows", lambda: n().endswith(" 0 1"), lambda: n())
        L("r.TrackFX_Show(r.GetTrack(0,0),0,2)")
        k.click(*INST)
        time.sleep(0.4)

        # tracks that cannot take a sound stay as they are
        def refused(what, word, items):
            new(items)
            k.click(*CLEAR)
            k.click(*SEARCH)
            say("test pad")
            a = n()
            hit(one)
            time.sleep(0.8)
            T.check("sound refused: " + what, n() == a, (a, n()))
            q = L(
                'local ok,why=SND.load(r.GetTrack(0,0),SND.find(ID)) return tostring(ok).." "..tostring(why)'
            )
            T.check("and says why: " + what, q.startswith("false") and word in q, q)

        L(
            'SND=dofile("'
            + MOD
            + '") '
            + SCAN.replace("return", "local _=")
            + ' for _,e in ipairs(SND.list) do if e.name=="Test Pad" then ID=e.id end end'
        )
        write(
            r.dir + "/a.wav",
            b"RIFF"
            + struct.pack("<I", 8036)
            + b"WAVEfmt "
            + struct.pack("<IHHIIHH", 16, 1, 1, 44100, 88200, 2, 16)
            + b"data"
            + struct.pack("<I", 8000)
            + b"\0" * 8000,
        )
        refused(
            "audio regions",
            "audio",
            'r.SetEditCurPos(0,false,false) r.InsertMedia(os.getenv("RP_OUT").."/a.wav",0)',
        )
        refused(
            "frozen",
            "frozen",
            'r.TrackFX_AddByName(t,"ReaSynth",false,-1) r.CreateNewMIDIItemInProj(t,0,1) r.Main_OnCommand(41223,0)',
        )
        refused(
            "instrument in a container",
            "container",
            'r.TrackFX_AddByName(t,"Container",false,-1) local s=r.TrackFX_AddByName(t,"ReaSynth",false,-1) r.TrackFX_CopyToTrack(t,s,t,0x2000000+(r.TrackFX_GetCount(t)+1)+1,true)',
        )
        L(
            'for i=0,r.CountTracks(0)-1 do r.SetMediaTrackInfo_Value(r.GetTrack(0,i),"I_RECARM",0) end r.Main_SaveProjectEx(0,os.getenv("RP_OUT").."/rec.rpp",0)'
        )
        new(
            'r.SetMediaTrackInfo_Value(t,"I_RECINPUT",0) r.SetMediaTrackInfo_Value(t,"I_RECARM",1) r.Main_OnCommand(1013,0)'
        )
        time.sleep(0.5)
        hit(one)
        time.sleep(0.8)
        q = L(
            'return r.GetPlayState().." "..(r.GetMediaTrackInfo_Value(r.GetTrack(0,0),"I_RECINPUT")//1)'
        )
        L('r.Main_OnCommand(40668,0) r.SetMediaTrackInfo_Value(r.GetTrack(0,0),"I_RECARM",0)')
        T.check("an audio recording goes on", q == "5 0.0", q)
        time.sleep(0.4)
        q = L(
            'r.InsertTrackAtIndex(0,true) local t=r.GetTrack(0,0) r.TrackFX_AddByName(t,"ReaSynth",false,-1) r.TrackFX_SetOffline(t,0,true) local ok=SND.load(t,SND.find(ID)) return tostring(ok).." "..r.TrackFX_GetCount(t).." "..tostring(r.TrackFX_GetOffline(t,0))'
        )
        T.check("an instrument that is offline is replaced", q == "true 1 false", q)
        T.check(
            "search without accents",
            L(
                'return tostring(SND.fold("\\xC3\\x9Cber CAFE\\xCC\\x81")=="uber cafe" and #SND.search({{name="\\xC3\\x9Cber",low=SND.fold("\\xC3\\x9Cber")}},"\\xC3\\xBCBER")==1)'
            )
            == "true",
        )
        L(
            'r.GetSetMediaTrackInfo_String(r.GetTrack(0,0),"P_NAME","Fl\\xF6te "..("w"):rep(99),true) r.SetOnlyTrackSelected(r.GetTrack(0,0)) dofile("'
            + ROOT
            + '/scripts/reapertino_plugins.lua").save(r.GetTrack(0,0),"Kept Setting")'
        )
        time.sleep(0.8)
        T.check("old names, a setting saved elsewhere", on() and "ReaScript" not in r.windows())
        k.click(*CLEAR)
        k.click(*SEARCH)
        say("kept setting")
        new()
        hit(one)
        time.sleep(0.9)
        T.until(
            "it can be loaded, with MIDI input",
            lambda: (
                n().endswith(" 0 1")
                and L('return r.GetMediaTrackInfo_Value(r.GetTrack(0,0),"I_RECINPUT")//1')
                == str(4096 | 63 << 5) + ".0"
            ),
            lambda: n(),
        )
        # its menu: load it, only its Audio FX, everything
        L(
            """local P=dofile("%s/scripts/reapertino_plugins.lua") r.InsertTrackAtIndex(0,true) local t=r.GetTrack(0,0)
            r.TrackFX_AddByName(t,"ReaDelay",false,-1) P.save(t,"Kept Setting") r.DeleteTrack(t)"""
            % ROOT
        )
        time.sleep(0.8)
        names = lambda: L(
            'local t,o=r.GetTrack(0,0),{} for i=0,r.TrackFX_GetCount(t)-1 do local _,n=r.TrackFX_GetFXName(t,i,"") o[#o+1]=n:match("Rea%a+") end return table.concat(o," ")'
        )
        for what, steps, want in (
            ("Load Setting", 1, "ReaSynth ReaDelay"),
            ("Load Audio FX Only", 2, "ReaSynth ReaDelay"),
            ("Replace Everything", 3, "ReaDelay"),
            ("Add to the Plug-ins of This Track", 4, "ReaSynth ReaEQ ReaDelay"),
        ):
            new('for _,n in ipairs{"ReaSynth","ReaEQ"} do r.TrackFX_AddByName(t,n,false,-1) end')
            L(
                'r.GetSetMediaTrackInfo_String(r.GetTrack(0,0),"P_EXT:reapertino_sound","some patch",true)'
            )
            k.move(1700, ROW1)
            time.sleep(0.3)
            k.button(3, 1)
            k.button(3, 0)
            time.sleep(0.4)
            [k.press("down") for _ in range(steps)]
            k.press("enter")
            T.until("menu of a setting, " + what, lambda: names() == want, names, 4)
            q = L(
                'return select(2,r.GetSetMediaTrackInfo_String(r.GetTrack(0,0),"P_EXT:reapertino_sound","",false))'
            )
            T.check(
                "... the patch is remembered as long as it is there",
                (q == "some patch") == ("ReaSynth" in want),
                q,
            )
        k.click(*SEARCH)
        say(' x"]]%')
        time.sleep(0.4)
        T.check("odd text in the search", on() and "ReaScript" not in r.windows())
        L("r.DeleteTrack(r.GetTrack(0,0))")
        time.sleep(0.5)
        L("r.Main_OnCommand(40859,0)")
        time.sleep(0.8)
        L("r.Main_OnCommand(40861,0)")
        time.sleep(0.5)
        T.check(
            "track deleted, other project tab", on() and "ReaScript" not in r.windows(), r.windows()
        )
        # a new track of our own command: armed by its selection, all MIDI inputs
        L('r.Main_OnCommand(r.NamedCommandLookup("_RSREAPERTINO_NEW_INST"),0)')
        time.sleep(1.5)
        SEARCH = (1800, 166)
        k.click(1713, 199)
        k.press("escape")
        k.press("escape")
        k.click(*SEARCH)
        say("test pad")
        k.press("enter")
        time.sleep(1)
        q = lambda: L(
            'local t=r.GetSelectedTrack(0,0) return r.GetMediaTrackInfo_Value(t,"I_RECARM").." "..r.GetMediaTrackInfo_Value(t,"B_AUTO_RECARM").." "..r.GetMediaTrackInfo_Value(t,"I_RECINPUT").." "..r.GetMediaTrackInfo_Value(t,"I_RECMON")'
        )
        T.until(
            "a sound on a new instrument track, it stays armed",
            lambda: st() == "ReaSynth|Test Pad" and q().replace(".0", "") == "1 1 6112 1",
            lambda: (st(), q()),
        )
        # no insert on a frozen track
        L(
            "local t=r.GetSelectedTrack(0,0) r.CreateNewMIDIItemInProj(t,0,1) r.Main_OnCommand(41223,0)"
        )
        time.sleep(1)
        a = undo()
        k.click(1826, 199)
        time.sleep(0.4)
        k.click(*SEARCH)
        say("reacomp")
        k.press("enter")
        time.sleep(0.8)
        q = L("return r.TrackFX_GetCount(r.GetSelectedTrack(0,0))")
        T.check("frozen: no effect either", q == "0" and undo() == a, (q, a, undo()))
        L('r.Main_OnCommand(r.NamedCommandLookup("_RSREAPERTINO_LIBRARY"),0)')
        time.sleep(0.8)
        T.until("the panel closes", lambda: not on())
    finally:
        r.stop()


def test_save(T):
    """Save beside the name of the track: a channel strip setting is a file of the user. It is written whole, and never replaced without a yes"""
    import subprocess

    TITLE = "Save Channel Strip Setting"
    SAVE = (1904, 1016)
    ASKS_NAME, ASKS_REPLACE = "asks for a name", "asks whether to replace"
    r = installed(ini={"diskcheck": 0})
    r.start()
    r.close_about()
    r.scene()
    k = Keys(r.d, r)
    L = lambda c: r.lua("local r=reaper " + c)
    folder = r.dir + "/FXChains/"
    undo = lambda: L("return tostring(r.Undo_CanUndo2(0))")
    STEP = "ReaPertino: Save channel strip setting"

    def step(name):
        """a step in the history. REAPER only takes it when something has changed, so it makes a marker"""
        L(
            f'r.Undo_BeginBlock2(0) r.AddProjectMarker2(0,false,99,0,"{name}",-1,0) r.Undo_EndBlock2(0,"{name}",-1)'
        )
        wait(lambda: undo() == name, 3)

    def files():
        """{name: content} of all settings"""
        names = os.listdir(folder) if os.path.isdir(folder) else ()
        return {n: open(folder + n, "rb").read() for n in names}

    def window():
        """which of the two windows is open. Both have the same title, the one with the field is wide"""
        out = subprocess.run(
            ["xwininfo", "-root", "-tree"], env=r.env, capture_output=True, text=True
        ).stdout
        m = re.search(TITLE + r'".*?\)\s+(\d+)x\d+', out)
        return m and (ASKS_NAME if int(m[1]) > 350 else ASKS_REPLACE)

    def expect(what, state):
        ok = wait(lambda: window() == state, 5)
        T.check(f"{what}: {state or 'the window is closed'}", ok, (window(), r.windows()))
        time.sleep(0.3)

    def answer(*keys):
        r.xkey("focus:" + TITLE, *keys)

    def name(text):
        """types another name and presses Return"""
        answer("ctrl+a", *text, "Return")

    # what a setting has inside: loaded into a new track by the code that the library uses
    def inside(file):
        return L(
            f'local n=r.CountTracks(0) r.InsertTrackAtIndex(n,false) local t=r.GetTrack(0,n) local ok=dofile("{ROOT}/scripts/reapertino_plugins.lua").load(t,"{file}") '
            'local o={tostring(ok)} for i=0,r.TrackFX_GetCount(t)-1 do o[#o+1]=select(2,r.TrackFX_GetFXName(t,i,"")):match(": ([%w]+)")..("=%.2f"):format(r.TrackFX_GetParamNormalized(t,i,0)) end r.DeleteTrack(t) return table.concat(o," ")'
        )

    try:
        write(folder + "Other.RfxChain", "not to be touched")
        L(
            'r.InsertTrackAtIndex(0,true) local t=r.GetTrack(0,0) r.SetOnlyTrackSelected(t) r.TrackFX_AddByName(t,"ReaSynth",false,-1) r.TrackFX_SetParamNormalized(t,0,0,.25)'
        )
        if (
            L('return r.GetToggleCommandState(r.NamedCommandLookup("_RSREAPERTINO_LIBRARY"))')
            != "1"
        ):
            L('r.Main_OnCommand(r.NamedCommandLookup("_RSREAPERTINO_LIBRARY"),0)')
        time.sleep(2)
        other = files()
        step("base")

        k.click(*SAVE)
        expect("Save", ASKS_NAME)
        answer("Escape")
        expect("Cancel", None)
        T.check("Cancel: no file, no undo step", files() == other and undo() == "base", undo())

        k.click(*SAVE)
        expect("Save again", ASKS_NAME)
        answer("Return")
        expect("Return", None)
        ok = wait(lambda: undo() == STEP, 3)
        T.check(
            "the name of the instrument is suggested",
            "ReaSynth.RfxChain" in files(),
            sorted(files()),
        )
        T.check("an undo step", ok, undo())
        first = files()
        x = inside("ReaSynth.RfxChain")
        T.check("the setting has the plug-in as it was", x == "true ReaSynth=0.25", x)

        # the strip is another one now, but the name stays
        L(
            'local t=r.GetTrack(0,0) r.TrackFX_SetParamNormalized(t,0,0,.75) r.TrackFX_AddByName(t,"ReaDelay",false,-1) r.SetOnlyTrackSelected(t) r.Undo_OnStateChangeEx2(0,"changed",-1,-1)'
        )
        time.sleep(0.8)
        k.click(*SAVE)
        expect("a name that exists", ASKS_NAME)
        answer("Return")
        expect("a name that exists, Return", ASKS_REPLACE)
        T.check("nothing is written before the answer", files() == first)
        answer("Tab", "Return")
        expect("No", ASKS_NAME)
        T.check("No: the old setting is as it was", files() == first)
        answer("Return")
        expect("the same name once more", ASKS_REPLACE)
        answer("Tab", "Return")
        expect("No again", ASKS_NAME)
        name("two")
        expect("another name", None)
        wait(lambda: undo() == STEP, 3)
        second = files()
        T.check(
            "another name: a second file, the first is as it was",
            sorted(second) == ["Other.RfxChain", "ReaSynth.RfxChain", "two.RfxChain"]
            and all(second[n] == first[n] for n in first),
            sorted(second),
        )
        x = inside("two.RfxChain")
        T.check("the second has both plug-ins", x.startswith("true ReaSynth=0.75 ReaDelay="), x)

        step("before the third")
        k.click(*SAVE)
        expect("Save after that", ASKS_NAME)
        name(["shift+r", "e", "a", "shift+s", "y", "n", "t", "h"])
        expect("the first name", ASKS_REPLACE)
        answer("Return")
        expect("Yes", None)
        ok = wait(lambda: undo() == STEP, 3)
        third = files()
        T.check(
            "Yes: only this file is replaced",
            ok
            and third["ReaSynth.RfxChain"] == second["two.RfxChain"]
            and {n for n in third if third[n] != second.get(n)} == {"ReaSynth.RfxChain"}
            and len(third) == len(second),
            (undo(), sorted(third)),
        )

        step("before the last")
        k.click(*SAVE)
        expect("Save once more", ASKS_NAME)
        name(["slash", "period", "slash"])
        expect("a name without a letter", None)
        time.sleep(0.5)
        T.check("... writes nothing", files() == third and undo() == "before the last", undo())
        T.check("no fault", "ReaScript" not in str(r.windows()), r.windows())
    finally:
        r.stop()


def test_settings(T):
    """a click and the arrow keys load channel strip settings. Automation of the plug-ins that they replace is lost: the panel says so, and only then"""
    r = installed(ini={"diskcheck": 0})
    r.start()
    r.close_about()
    tell_messages(r)
    k = Keys(r.d, r)

    def L(c):
        return r.lua(
            f'local r=reaper P=P or dofile("{ROOT}/scripts/reapertino_plugins.lua") local t=r.GetTrack(0,0) '
            + c
        )

    def message():
        return L('return r.GetExtState("MessagesTest","last")')

    def undo():
        return L("return tostring(r.Undo_CanUndo2(0))")

    def points():
        return L(
            "local n=0 for i=0,r.CountTrackEnvelopes(t)-1 do n=n+r.CountEnvelopePoints(r.GetTrackEnvelope(t,i)) end return n"
        )

    def step(name):
        return f"ReaPertino: Channel strip setting {name}"

    AUTOMATE = 'local e=r.GetFXEnvelope(t,0,0,true) for i=1,3 do r.InsertEnvelopePoint(e,i,i*.2,0,0,false,true) end r.Envelope_SortPoints(e) r.Undo_OnStateChangeEx2(0,"automated",-1,-1)'
    try:
        L("r.InsertTrackAtIndex(0,false) r.SetOnlyTrackSelected(r.GetTrack(0,0))")
        for name, plugin in (("One", "ReaEQ"), ("Two", "ReaDelay"), ("Three", "ReaComp")):
            L(f'r.TrackFX_AddByName(t,"{plugin}",false,-1) assert(P.save(t,"{name}"))')
            L("r.TrackFX_Delete(t,0)")
        L(f'P.load(t,"One.RfxChain") {AUTOMATE}')
        L('r.Main_OnCommand(r.NamedCommandLookup("_RSREAPERTINO_LIBRARY"),0)')
        time.sleep(2)
        k.click(1800, 150)
        for c in "strip":
            k.press(c, 0.02, seen=False)
        time.sleep(0.5)
        T.check("before: four points, nothing is said", (points(), message()) == ("4", ""))
        # One, Three, Two
        k.press("down")
        T.until("the first one", lambda: undo() == step("One"), undo)
        T.until("... says that automation is lost", lambda: "automation" in message(), message)
        T.check("... it is", points() == "0", points())
        k.press("down")
        T.until("the next one at once", lambda: undo() == step("Three"), undo)
        T.check("... the hint can still be read", "automation" in message(), message())
        T.until("... and goes after some seconds", lambda: message() == "", message, 8)
        k.press("down")
        T.until("a setting on a track without automation", lambda: undo() == step("Two"), undo)
        r.rounds(20)
        T.check("... says nothing", message() == "", message())
        L("for i=1,3 do r.Undo_DoUndo2(0) end")
        T.until("Undo brings the automation back", lambda: points() == "4", points)
        # with the mouse, on the third row
        time.sleep(1.2)
        k.click(1750, 209 + 2 * 19)
        T.until("a click", lambda: undo() == step("Two"), undo)
        T.until("... says it too", lambda: "automation" in message(), message)
        L("r.Undo_DoUndo2(0)")
        T.until("... one Undo brings it back", lambda: points() == "4", points)
    finally:
        r.stop()


def test_look(T):
    from PIL import Image

    dark = len(sys.argv) < 3 or sys.argv[2] != "classic"
    r = installed(variant="dark13" if dark else "classic", ini={"diskcheck": 0})
    presets(r)
    r.start()
    r.close_about()
    r.scene()
    k = Keys(r.d, r)
    L = lambda c: r.lua("local r=reaper " + c)
    near = lambda a, b, t=3: max(abs(p - q) for p, q in zip(a, b)) <= t

    def pic():
        k.move(1500, 300)
        time.sleep(0.5)
        r.shot(r.dir + "/p.png")
        return Image.open(r.dir + "/p.png").convert("RGB")

    # parts of a row in one colour, small gaps (letters, icons) are filled
    def runs(im, c, y, x0=1600, x1=1920, t=3, least=5):
        o = []
        for x in range(x0, x1):
            if near(im.getpixel((x, y)), c, t):
                if o and x - o[-1][1] <= 1:
                    o[-1][1] = x
                else:
                    o.append([x, x])
        return [(a, b) for a, b in o if b - a + 1 >= least]

    # the part of a column in one colour around y
    def tall(im, c, x, y, t=3):
        a = b = y
        while near(im.getpixel((x, a - 1)), c, t):
            a -= 1
        while near(im.getpixel((x, b + 1)), c, t):
            b += 1
        return a, b

    def ink(im, x0, x1, y0, y1, back, least=60):  # first and last row with letters
        o = [
            y
            for y in range(y0, y1 + 1)
            if any(max(im.getpixel((x, y))) - max(back) > least for x in range(x0, x1 + 1))
        ]
        return (o[0], o[-1]) if o else (0, 0)

    def middle(what, im, x0, x1, y0, y1, back, t=1):
        a, b = ink(im, x0, x1, y0, y1, back)
        T.check(
            what + ": letters in the middle",
            abs((a + b) / 2 - (y0 + y1) / 2) <= t,
            ((a, b), (y0, y1)),
        )

    def say(s):
        for c in s:
            k.press(c if c != " " else "space", 0.02, seen=False)
        k.seen()

    # a list longer than the panel: no letters in the bar below the columns
    def under(im, top, bottom):
        top, bottom = top + LOW, bottom + LOW
        b = max(max(im.getpixel((x, y))) for y in range(top, bottom) for x in range(1770, 1890))
        T.check(
            "long list: no letters over the bar below",
            b < 140
            and max(im.getpixel((x, y))[0] for y in range(top - 60, top) for x in range(1770, 1890))
            > 150,
            b,
        )

    # before 7.83 REAPER lists ReaSynDr: then Drums is the kind that is open at first, not Synthesizer
    has_drums = VERSION < 7083
    state = lambda: L(STATE)
    tracks = lambda: int(float(L("return r.CountTracks(0)")))
    try:
        L(
            'r.InsertTrackAtIndex(0,true) r.GetSetMediaTrackInfo_String(r.GetTrack(0,0),"P_NAME","Zed",true) r.SetOnlyTrackSelected(r.GetTrack(0,0)) r.Undo_OnStateChangeEx2(0,"base",-1,-1)'
        )
        time.sleep(0.5)
        if (
            L('return r.GetToggleCommandState(r.NamedCommandLookup("_RSREAPERTINO_LIBRARY"))')
            != "1"
        ):
            L('r.Main_OnCommand(r.NamedCommandLookup("_RSREAPERTINO_LIBRARY"),0)')
            time.sleep(2)
        k.move(1500, 300)
        time.sleep(0.8)
        im = pic()
        if not dark:
            HEAD, LIST, FOOT, BTN, WAY = (
                (49, 49, 49),
                (61, 61, 61),
                (71, 71, 71),
                (89, 89, 89),
                (44, 92, 150),
            )
            T.check(
                "colours of Logic 11: head, list, foot",
                near(im.getpixel((1640, 115)), HEAD)
                and near(im.getpixel((1800, 700)), LIST)
                and near(im.getpixel((1760, 1070)), FOOT),
                [im.getpixel(p) for p in ((1640, 115), (1800, 700), (1760, 1070))],
            )
            y = 1057
            b = runs(im, BTN, 1051 + LOW, least=20)
            T.check(
                "options and Save at the ends, 8 from the edges",
                len(b) >= 1 and b[0][0] - 1627 <= 11 and b[0][1] - b[0][0] + 1 >= 29,
                b,
            )
            s = [y for y in range(150, 700) if near(im.getpixel((1720, y)), WAY)]
            T.check("a chosen kind: 20 high", s and s[-1] - s[0] == 19, s[:1] + s[-1:])
            if has_drums:
                k.click(1700, 328)
            k.click(1800, 347)
            under(pic(), 1011, 1019)
            k.click(1660, 266)
            say("test")
            im = pic()
            T.check(
                "search: one list",
                near(im.getpixel((1900, 700)), (56, 56, 56), 6),
                im.getpixel((1900, 700)),
            )
            k.press("escape")
            k.press("escape")
            T.check("no fault", "ReaScript" not in r.windows(), r.windows())
            return
        BLUE, BTN, BACK, FIELD, LIST, CHOSEN, FOOT = (
            (0, 98, 173),
            (55, 55, 55),
            (38, 38, 38),
            (24, 24, 24),
            (28, 28, 28),
            (10, 59, 97),
            (34, 34, 34),
        )
        b = runs(im, BLUE, 110)
        T.check(
            "Link to Selection and Replace Mode: 27 wide, 6 between, 8 from the edge",
            len(b) == 2
            and b[1][1] in (1911, 1910)
            and all(abs(q[1] - q[0] - 26) <= 2 for q in b)
            and b[1][0] - b[0][1] - 1 in (6, 7, 8),
            b,
        )
        a = tall(im, BLUE, b[0][0] + 4, 117)
        T.check("19 high", a[1] - a[0] == 18, a)
        left = 1627
        W = 1920 - left
        x = left + W // 2
        middle("title", im, x - 20, x + 20, a[0], a[1], BACK)
        f = runs(im, FIELD, 143, least=100)
        g = runs(im, BTN, 143, t=2)
        T.check(
            "search field ends 6 before the filter button",
            len(f) == 1
            and len(g) == 1
            and 6 <= g[0][0] - f[0][1] <= 10
            and abs(f[0][0] - left - 10) <= 3,
            (f, g),
        )
        fy = tall(im, FIELD, 1830, 150)
        T.check("field: 20 high with its edge", fy[1] - fy[0] == 17, fy)
        middle("search field", im, 1648, 1690, *fy, FIELD)
        n = [q for q in runs(im, BTN, 176, t=2) + runs(im, BLUE, 176) if q[1] - q[0] > 15]
        n.sort()
        T.check(
            "views: five buttons, 6 between them",
            len(n) == 5 and all(5 <= q[0] - p[1] <= 9 for p, q in zip(n, n[1:])),
            n,
        )
        T.check("the chosen one has its name", n[2][1] - n[2][0] > 80, n[2])
        middle("name of the view", im, n[2][0] + 27, n[2][1] - 6, 174, 192, BLUE)
        T.check(
            "list on its darker ground, the foot",
            near(im.getpixel((1700, 800)), LIST) and near(im.getpixel((1800, 1046)), FOOT),
            (im.getpixel((1700, 800)), im.getpixel((1800, 1046))),
        )
        s = [y for y in range(199, 900) if near(im.getpixel((1745, y)), CHOSEN)]
        T.check(
            "a chosen kind: 19 high, square",
            s and s[-1] - s[0] == 18 and near(im.getpixel((1632, s[0])), CHOSEN),
            s[:1] + s[-1:],
        )
        if s:
            middle("kind", im, 1638, 1642, s[0], s[-1], CHOSEN)
        if has_drums:
            k.click(1700, 247)
        k.click(1800, 266)
        under(pic(), 963, 972)
        k.click(1665, 984)
        # one list
        y0 = 199
        find = lambda im, c=CHOSEN, x=1632: [
            q for q in range(y0, 900) if near(im.getpixel((x, q)), c)
        ]
        k.click(1800, 150)
        say("test")
        im = pic()
        rows = [im.getpixel((1905, y)) for y in (203, 222, 241, 260)]
        T.check(
            "one list: stripes of 19",
            near(rows[0], (25, 25, 25))
            and near(rows[1], (20, 20, 20))
            and near(rows[2], (25, 25, 25)),
            rows,
        )
        t0 = tall(im, (50, 50, 50), 1636, 209, 4)
        T.check(
            "signs before the names, in the middle of the row",
            abs((t0[0] + t0[1]) / 2 - 208) <= 1,
            t0,
        )
        k.click(1898, 150)
        im = pic()
        T.check(
            "window of the filters",
            near(im.getpixel((1700, 168)), (48, 48, 49), 3),
            im.getpixel((1700, 168)),
        )
        g = [
            (x, y)
            for y in range(170, 500)
            for x in (1650,)
            if near(im.getpixel((x, y)), (37, 37, 38), 2)
        ]
        k.click(1750, 560)
        time.sleep(0.5)
        im = pic()
        T.check(
            "a click beside it closes only this window",
            not near(im.getpixel((1700, 168)), (48, 48, 49), 3)
            and L('return r.GetToggleCommandState(r.NamedCommandLookup("_RSREAPERTINO_LIBRARY"))')
            == "1",
            L('return r.GetToggleCommandState(r.NamedCommandLookup("_RSREAPERTINO_LIBRARY"))'),
        )
        k.click(1898, 150)
        k.press("escape")
        im = pic()
        T.check(
            "Escape closes it, the text stays",
            not near(im.getpixel((1700, 168)), (48, 48, 49), 3)
            and near(im.getpixel((1905, 203)), (25, 25, 25)),
            im.getpixel((1700, 168)),
        )
        # Replace Mode
        n0 = tracks()
        k.press("escape")
        k.press("escape")
        k.click(1898, 117)
        im = pic()
        T.check("Replace Mode off: grey", len(runs(im, BLUE, 110)) == 1, runs(im, BLUE, 110))
        k.click(1800, 150)
        say("test pad")
        k.click(1700, 209)
        time.sleep(0.8)
        T.check("a click loads nothing then", state() == "|", state())
        double(k, 1700, 209)
        time.sleep(1.2)
        T.check(
            "a double click makes a new track",
            tracks() == n0 + 1 and state() == "ReaSynth|Test Pad",
            (n0, tracks(), state()),
        )
        k.press("cmd+z")
        time.sleep(0.8)
        T.until(
            "one undo step",
            lambda: tracks() == n0,
            lambda: (tracks(), L("return tostring(r.Undo_CanUndo2(0))")),
        )
        L("r.SetOnlyTrackSelected(r.GetTrack(0,0))")
        time.sleep(0.7)
        k.click(1898, 117)
        im = pic()
        T.check("on again", len(runs(im, BLUE, 110)) == 2)
        k.click(1700, 209)
        time.sleep(1)
        T.check("and a click loads", state() == "ReaSynth|Test Pad", state())
        # a favourite by its heart, and as a filter
        k.click(1884, 209)
        time.sleep(0.5)
        fv = r.dir + "/Data/ReaPertino/favorites.txt"
        T.check("the heart makes a favourite", os.path.exists(fv) and "Test Pad" in open(fv).read())
        k.press("escape")
        k.press("escape")
        k.click(1898, 150)
        time.sleep(0.4)
        k.click(1670, 209)
        k.press("escape")
        im = pic()
        c = runs(im, (76, 92, 214), 208)
        T.check(
            "filter: a sign above the list",
            len(c) >= 1 and near(im.getpixel((1905, 235)), (25, 25, 25)),
            (c, im.getpixel((1905, 235))),
        )
        k.click(1903, 215)
        im = pic()
        T.check(
            "the cross takes all filters away",
            near(im.getpixel((1700, 900)), LIST),
            im.getpixel((1700, 900)),
        )
        # Revert and Save beside the name of the track
        preset = lambda: L('local _,p=r.TrackFX_GetPreset(r.GetTrack(0,0),0,"") return p')
        L('r.TrackFX_SetPreset(r.GetTrack(0,0),0,"Test Lead")')
        time.sleep(0.6)
        a = preset()
        k.click(1871, 1016)
        time.sleep(1.2)
        b = preset()
        T.check("Revert loads the sound again", (a, b) == ("Test Lead", "Test Pad"), (a, b))
        k.click(1904, 1016)
        for _ in range(20):
            time.sleep(0.3)
            w = "Save Channel Strip Setting" in r.windows()
            if w:
                break
        T.check("Save asks for a name", w, r.windows())
        k.press("escape")
        time.sleep(0.5)
        # columns: the sound that was loaded is shown, the way to it is grey, a click on the path goes back
        im = pic()
        T.check(
            "the way is grey, the sound blue",
            len(find(im, (57, 57, 57))) == 19 and len(find(im, CHOSEN, 1890)) == 19,
            (len(find(im, (57, 57, 57))), len(find(im, CHOSEN, 1890))),
        )
        # the arrow keys walk through the columns
        q = find(im, CHOSEN, 1890)
        k.click(1800, q[9] if q else 209)
        time.sleep(0.6)
        k.press("left")
        im = pic()
        T.check("arrow to the left: the kind has the keyboard", len(find(im)) == 19, len(find(im)))
        k.press("right")
        k.press("down")
        time.sleep(1)
        T.check("to the right and down: a sound", state().startswith("ReaSynth|"), state())
        # Link to Selection: an audio track shows the effects
        write(
            r.dir + "/a.wav",
            b"RIFF"
            + struct.pack("<I", 8036)
            + b"WAVEfmt "
            + struct.pack("<IHHIIHH", 16, 1, 1, 44100, 88200, 2, 16)
            + b"data"
            + struct.pack("<I", 8000)
            + b"\0" * 8000,
        )
        lit = lambda: [q for q in runs(pic(), BLUE, 176) if q[1] - q[0] > 40]
        a = lit()
        L(
            'r.InsertTrackAtIndex(0,true) r.SetOnlyTrackSelected(r.GetTrack(0,0)) r.SetEditCurPos(0,false,false) r.InsertMedia(os.getenv("RP_OUT").."/a.wav",0) r.SetOnlyTrackSelected(r.GetTrack(0,1))'
        )
        time.sleep(0.8)
        L("r.SetOnlyTrackSelected(r.GetTrack(0,0))")
        time.sleep(0.8)
        b = lit()
        T.check("audio track: Effects", a and b and b[0][0] > a[0][0], (a, b))
        L("r.SetOnlyTrackSelected(r.GetTrack(0,1))")
        time.sleep(0.8)
        T.check("instrument track: Instruments", lit() == a, (a, lit()))
        k.click(1865, 117)
        L("r.SetOnlyTrackSelected(r.GetTrack(0,0))")
        time.sleep(0.8)
        T.check("Link off: stays", lit() == a, (a, lit()))
        k.click(1865, 117)
        T.check("no fault", "ReaScript" not in r.windows(), r.windows())
    finally:
        r.stop()


JUCE = ".ABCDEFGHIJKLMNOPQRSTUVWXYZabcdefghijklmnopqrstuvwxyz0123456789+"


def juce_bytes(text):
    """bytes as JUCE writes them into XML: their number, a dot, six bits in each letter"""
    size, letters = text.split(".", 1)
    bits = sum(JUCE.index(c) << 6 * i for i, c in enumerate(letters))
    assert len(letters) == (int(size) * 8 + 5) // 6, (size, len(letters))
    return bits.to_bytes(int(size) + 1, "little")[: int(size)]


def test_dexed(T):
    """the state of each version of Dexed takes a cartridge or says why not. Without Dexed: its states are written here as the versions write them"""
    # voice 5: each operator with other values, all of them known
    packed, plain = b"", b""
    for op in range(6):
        knobs = [10 * op + i for i in range(11)]  # envelope, break point, depths
        left, right, rate, sense, touch, level = op % 4, 3 - op % 4, op + 1, op % 4, 7 - op, 90 + op
        mode, coarse, fine, detune = op % 2, 20 + op, 50 + op, 14 - op
        packed += bytes(
            knobs
            + [left | right << 2, rate | detune << 3, sense | touch << 2, level]
            + [mode | coarse << 1, fine]
        )
        plain += bytes(knobs + [left, right, rate, sense, touch, level, mode, coarse, fine, detune])
    pitch = [91, 92, 93, 94, 51, 52, 53, 54]
    packed += (
        bytes(pitch + [21, 6 | 1 << 3, 35, 36, 37, 38, 1 | 4 << 1 | 3 << 4, 24])
        + b"FIVE \\ &<>"[:10]
    )
    plain += bytes(pitch + [21, 6, 1, 35, 36, 37, 38, 1, 4, 3, 24]) + b"FIVE \\ &<>"[:10] + bytes(6)
    assert (len(packed), len(plain)) == (128, 161)
    cart = bytearray(syx([f"V{i}" for i in range(32)]))
    cart[6 + 5 * 128 : 6 + 6 * 128] = packed
    cart[4102] = -sum(cart[6:4102]) & 127
    cart = bytes(cart)

    head = '<?xml version="1.0" encoding="UTF-8"?> '
    old = (
        head
        + '<dexedState cutoff="0.5" reso="0.0" gain="1.0" currentProgram="17" engineType="1" masterTune="0" opSwitch="101111" %swheelMod="0 0 0 0"%s><dexedBlob base64:sysex="3.abcd" base64:program="3.efgh"/><midiCC><mapping cc="7" target="Cutoff"/></midiCC></dexedState>'
    )
    new = (
        head
        + '<root version="1.1.0"><parameters><PARAM id="cutoff" value="1.0"/></parameters><tuning scl="" kbm=""/>%s</root>'
    )
    states = {
        "0.9.8": old % ("", ""),
        "1.0.1": old % ('monoMode="0" portamento="0" ', ' activeFileCartridge="/x/Old.syx"'),
        "1.1.0": new % "",
        "1.1.1": new % '<cartridge program="0" voiceName="x" sysex="abcd"/>',
    }
    TAIL = b"\0" * 9 + b"JUCEPrivateData\0\1\1Bypass\0"
    with lab() as r:
        write(r.dir + "/one.syx", cart)
        write(r.dir + "/short.syx", cart[:-2])
        for version, xml in states.items():
            state = b"VC2!" + struct.pack("<I", len(xml)) + xml.encode() + TAIL
            chunk = base64.b64encode(struct.pack("<II", len(state), 1) + state + bytes(8)).decode()
            for name in ("one", "short"):
                q = r.lua(
                    f"""local r=reaper local here="{ROOT}/scripts/" local real={{}}
                    local H,P=dofile(here.."reapertino_sounds_helpers.lua"),dofile(here.."reapertino_plugins.lua")
                    local S=loadfile(here.."reapertino_sounds_plugins.lua")(H,P)
                    local chunk,preset="{chunk}",-1
                    local fake={{TrackFX_GetNamedConfigParm=function() return true,chunk end,TrackFX_SetNamedConfigParm=function(_,_,_,c) chunk=c return true end,
                      TrackFX_SetPresetByIndex=function(_,_,n) preset=n return true end,TrackFX_GetPresetIndex=function() return preset,32 end}}
                    for k,f in pairs(fake) do real[k]=r[k] r[k]=f end
                    local sound={{n=5,path=os.getenv("RP_OUT").."/{name}.syx"}}
                    local fine,ok,why=pcall(function() local d=assert(S.KINDS.dexed.read(sound)) return S.KINDS.dexed.put(nil,0,d,sound) end)
                    for k,f in pairs(real) do r[k]=f end
                    return tostring(fine).."|"..tostring(ok).."|"..tostring(why).."|"..preset.."|"..chunk"""
                ).split("|")
                got = base64.b64decode(q[4])
                what = f"Dexed {version}, {name} cartridge"
                if version == "1.1.0":
                    T.check(
                        what + ": a reason, nothing is changed",
                        q[1:3]
                        == [
                            "false",
                            "Dexed 1.1.0 cannot load sounds from here. Update it to 1.1.1.",
                        ]
                        and q[4] == chunk,
                        q[:4],
                    )
                    continue
                size, text = struct.unpack("<I", got[:4])[0], got[16:]
                length = struct.unpack("<I", got[12:16])[0]
                text, rest = text[:length].decode(), text[length:]
                T.check(
                    what + ": taken, the frame is right",
                    q[:4] == ["true", "true", "nil", "5"]
                    and size == 8 + length + len(TAIL)
                    and rest == TAIL + bytes(8),
                    (q[:4], size, length, rest),
                )
                if version == "1.1.1":
                    sysex = base64.b64decode(re.search('<cartridge .*sysex="([^"]*)"/>', text)[1])
                    T.check(what + ": another voice is chosen before", 'program="6"' in text)
                else:
                    sysex, program = (
                        juce_bytes(re.search(f'base64:{k}="([^"]*)"', text)[1])
                        for k in ("sysex", "program")
                    )
                    T.check(what + ": the voice with all knobs", program == plain, program)
                    T.check(
                        what + ": its number, all operators on, the rest stays",
                        'currentProgram="5"' in text
                        and 'opSwitch="111111"' in text
                        and "activeFileCartridge" not in text
                        and 'cutoff="0.5"' in text
                        and '<mapping cc="7" target="Cutoff"/>' in text,
                        text[:400],
                    )
                T.check(
                    what + ": the cartridge", len(sysex) == 4104 and sysex[:4102] == cart[:4102]
                )


def test_plugins(T):
    """REAPERTINO_VST3: another folder with plug-ins, for older versions of them"""
    want = ["Surge XT", "Dexed", "DecentSampler", "sfizz", "Vital"]
    folder = os.environ.get("REAPERTINO_VST3", REAL + "/.vst3")
    have = [p for p in want if os.path.isdir(f"{folder}/{p}.vst3")]
    if len(have) < len(want):
        print("  not installed, skipped:", ", ".join(p for p in want if p not in have))
    if not have:
        return
    r = lab(ini={"undomaxmem": 100})
    h = r.dir + "/home"
    os.makedirs(h + "/.vst3")
    for p in have:
        os.symlink(f"{folder}/{p}.vst3", f"{h}/.vst3/{p}.vst3")
    t = open(r.dir + "/reaper.ini").read()
    open(r.dir + "/reaper.ini", "w").write(
        "\n".join(
            "vstpath64=" + h + "/.vst3" if l.startswith("vstpath64=") else l for l in t.split("\n")
        )
    )
    for n, hz in (("Tone Low", 220), ("Tone High", 880)):
        os.makedirs(h + "/Samples/Tones", exist_ok=True)
        with wave.open(f"{h}/Samples/Tones/{n}.wav", "wb") as w:
            w.setparams((1, 2, 44100, 0, "NONE", ""))
            w.writeframes(
                b"".join(
                    struct.pack("<h", int(16000 * math.sin(i * hz * math.tau / 44100)))
                    for i in range(44100)
                )
            )
        write(f"{h}/Samples/Tones/{n}.sfz", f"<region> sample={n}.wav key=60\n")
        write(
            f"{h}/Samples/Tones/DS {n}.dspreset",
            f'<?xml version="1.0" encoding="UTF-8"?>\n<DecentSampler><groups><group><sample path="{n}.wav" rootNote="60" loNote="0" hiNote="127"/></group></groups></DecentSampler>',
        )
    v = bytes(118)
    write(
        h + "/.local/share/DigitalSuburban/Dexed/Cartridges/Two.syx",
        syx(["FIRST", "SECOND"] + ["INIT VOICE"] * 30),
    )
    with r:
        L = lambda c, t=40: r.lua("local r=reaper " + c, timeout=t)
        L("r.InsertTrackAtIndex(0,true)")

        def state(p):
            return base64.b64decode(
                L(
                    f'local t=r.GetTrack(0,0) while r.TrackFX_GetCount(t)>0 do r.TrackFX_Delete(t,0) end r.TrackFX_AddByName(t,"VST3i: {p}",false,-1) local _,s=r.TrackFX_GetNamedConfigParm(t,0,"vst_chunk") return s'
                )
            )

        if "Surge XT" in have:  # a patch file made of its own first state
            s = state("Surge XT")
            c = s[8 : 8 + struct.unpack("<I", s[:4])[0]]
            for n in ('One "1"', "Two & 2"):
                m = re.sub(
                    rb'(<meta name=")[^"]*',
                    lambda q: q[1] + n.replace("&", "&amp;").replace('"', "&quot;").encode(),
                    c,
                    count=1,
                )
                size = struct.unpack("<I", c[4:8])[0] + len(m) - len(c)
                m = m[:4] + struct.pack("<I", size) + m[8:]
                write(
                    f"{h}/Documents/Surge XT/Patches/Pads/{n}.fxp",
                    b"CcnK"
                    + struct.pack(">I", len(m) + 52)
                    + b"FPCh"
                    + struct.pack(">I", 1)
                    + b"cjs3"
                    + struct.pack(">II", 1, 1)
                    + b"\0" * 28
                    + struct.pack(">I", len(m))
                    + m,
                )
        if "Vital" in have:
            s = state("Vital")
            c = s[8 : 8 + struct.unpack("<I", s[:4])[0]]
            j = json.loads(c[c.index(b"{") : c.rindex(b"}") + 1])
            for n, cut in (("Dark", 30.0), ("Bright", 110.0)):
                j["settings"]["filter_1_on"] = 1.0
                j["settings"]["filter_1_cutoff"] = cut
                write(f"{h}/.vital/{n}.vital", json.dumps(j))
        L(
            'local t=r.GetTrack(0,0) while r.TrackFX_GetCount(t)>0 do r.TrackFX_Delete(t,0) end r.TrackFX_AddByName(t,"ReaEQ",false,-1) r.SetMediaTrackInfo_Value(t,"D_VOL",.5) SND=dofile("'
            + MOD
            + '")'
        )
        L(SCAN)
        ids = [
            i
            for i in L(
                'local o={} for _,e in ipairs(SND.list) do if e.kind~="plugin" then o[#o+1]=e.id end end return table.concat(o,"\\n")'
            ).split("\n")
            if i
        ]
        kinds = {
            "Surge XT": "surge",
            "Dexed": "dexed",
            "DecentSampler": "ds",
            "sfizz": "sfz",
            "Vital": "vital",
        }
        now = 'local t=r.GetTrack(0,0) local id,n=SND.current(t) local _,k=pcall(SND.playing,t) return tostring(id).."\\n"..r.TrackFX_GetCount(t).."\\n"..r.GetMediaTrackInfo_Value(t,"D_VOL").."\\n"..({r.TrackFX_GetFXName(t,1,"")})[2]'
        done = []
        for p in have:
            l = [i for i in ids if i.startswith(kinds[p] + "|")]
            T.check(p + ": two sounds found", len(l) == 2, l)
            for i in l:
                q = L(
                    f'local e=SND.find([==[{i}]==]) r.Undo_BeginBlock2(0) local ok,why=SND.load(r.GetTrack(0,0),e) r.Undo_EndBlock2(0,"Sound",-1) return tostring(ok).." "..tostring(why)'
                )
                a = L(now).split("\n")
                T.check(
                    f"{p}: {i.split('/')[-1]}",
                    q == "true nil"
                    and a[0] == i
                    and a[1] == "2"
                    and a[2] == "0.5"
                    and "ReaEQ" in a[3],
                    (q, a),
                )
                done.append(i)
        for i in done[-2::-1]:
            L("r.Undo_DoUndo2(0)")
            time.sleep(0.5)
            a = L(now).split("\n")[0]
            T.check("undo brings back " + i.split("/")[-1], a == i, a)
        L(
            "local t=r.GetTrack(0,0) r.SetTrackAutomationMode(t,3) r.CreateNewMIDIItemInProj(t,0,9) r.OnPlayButton()"
        )
        time.sleep(0.6)
        for i in done[::2]:
            q = L(
                f'local t=r.GetTrack(0,0) local ok=SND.load(t,SND.find([==[{i}]==])) return tostring(ok).." "..r.GetTrackAutomationMode(t)'
            )
            time.sleep(0.3)
            T.check("while automation is written: " + i.split("/")[-1], q == "true 3", q)
        L("r.OnStopButton()")
        time.sleep(0.3)
        q = L(
            "local t=r.GetTrack(0,0) local n=r.CountTrackEnvelopes(t) r.SetTrackAutomationMode(t,0) r.DeleteTrackMediaItem(t,r.GetTrackMediaItem(t,0)) return n"
        )
        T.check("no Bypass curve is written into the song", q == "0", q)
        L(
            f'local t=r.GetTrack(0,0) r.Undo_BeginBlock2(0) SND.load(t,SND.find([==[{done[-1]}]==])) r.Undo_EndBlock2(0,"Sound",-1)'
        )
        time.sleep(0.3)
        q = L(
            f'local t=r.GetTrack(0,0) local k=SND.KINDS["{done[-1].split("|")[0]}"] local w=k.want k.want=function() return "?" end r.TrackFX_SetEnabled(t,0,false) local ok=SND.load(t,SND.find([==[{done[-2]}]==])) k.want=w r.TrackFX_SetEnabled(t,0,not r.TrackFX_GetEnabled(t,0)) local id=SND.current(t) return tostring(ok).." "..tostring(r.TrackFX_GetEnabled(t,0)).." "..tostring(id)'
        )
        T.check("refused: sound and bypass as before", q == "false true " + done[-1], q)


def test_name(T):
    """Logic 13 calls it Browser, Logic 11 and 12 Library: menus, tooltip, window and hints"""
    import zipfile

    for look, name, theme in (
        ("dark13", "Browser", "ReaPertinoDark13"),
        ("classic", "Library", "ReaPertinoClassic"),
    ):
        # the menus without our keys are REAPER's own
        with installed(variant=look, more=["--no-keys"]) as r:

            def check(what, good, info="", look=look):
                T.check(f"{look}: {what}", good, info)

            with open(r.dir + "/reaper-menu.ini", encoding="utf-8") as f:
                entries = re.findall(r"=_RSREAPERTINO_LIBRARY (.*)", f.read())
            check("the View menu of REAPER", entries == [name], entries)
            with zipfile.ZipFile(f"{r.dir}/ColorThemes/{theme}.ReaperThemeZip") as z:
                layout = z.read(theme + "/rtconfig.txt").decode()
            tooltip = re.search(r"_RSREAPERTINO_LIBRARY '(\w+): sounds", layout)
            check("the tooltip of its button", tooltip and tooltip[1] == name, tooltip)

            r.close_about()
            code = f"""
            local r = reaper
            local L = dofile(r.GetResourcePath() .. "/{SCR_DIR}/reapertino_core.lua")
            local showmenu, tooltip = gfx.showmenu, r.TrackCtl_SetToolTip
            local menu, hint = "", ""
            gfx.showmenu = function(text) menu = text return 0 end
            r.TrackCtl_SetToolTip = function(text) if text ~= "" then hint = text end end
            L.toolbar_menu("menu_view")
            r.InsertTrackAtIndex(0, false)
            r.SetOnlyTrackSelected(r.GetTrack(0, 0))
            L.step_setting(1)
            gfx.showmenu, r.TrackCtl_SetToolTip = showmenu, tooltip
            return menu:match("Inspector[^|]*|[!#]?([^|\\t]*)") .. "/" .. hint"""
            menu, hint = r.lua(code).split("/", 1)
            check("the View menu of our own", menu == name, menu)
            check("the hint about channel strip settings", f"The {name} saves" in hint, hint)
            r.lua('reaper.Main_OnCommand(reaper.NamedCommandLookup("_RSREAPERTINO_LIBRARY"), 0)')
            is_open = FIND_WINDOW.replace("NAME", name)
            check("its window", wait(lambda: r.lua(is_open) == "true"))


# a docked window is no child of the screen
FIND_WINDOW = """
local r = reaper
local function is_there(window)
  while window do
    if select(2, r.BR_Win32_GetWindowText(window)) == "NAME" then return true end
    local child = r.BR_Win32_GetWindow(window, 5)
    if child and is_there(child) then return true end
    window = r.BR_Win32_GetWindow(window, 2)
  end
  return false
end
return tostring(is_there(r.BR_Win32_GetWindow(r.GetMainHwnd(), 0)))"""


if __name__ == "__main__":
    n = sys.argv[1]
    T = Report("library " + " ".join(sys.argv[1:]))
    globals()["test_" + n](T)
    sys.exit(T.end())
