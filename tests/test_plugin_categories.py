#!/usr/bin/env python3
"""The categories of the plug-in menu: test_plugin_categories.py rules (made-up plug-ins and files of REAPER, damaged ones too, and how long it takes
with 1000) | names (makers and channels in the names) | browse (plug-ins are dragged into another category and hidden in REAPER's window Browse FX, with the mouse) | library (the same in the Library and
in front of an instrument)

What REAPER writes and when stands in docs/development/plugin-categories.md."""

from common import *
from common import panel_double as double

FROM_USER, FROM_PLUGIN = "reaper-fxfolders.ini", "reaper-fxtags.ini"

# FIND: "Delay > Name" -> the function of this entry of the menu
MENU = """local r=reaper P=P or dofile("%s/scripts/reapertino_plugins.lua") FIND={} local out={}
local function go(list,path) for _,e in ipairs(list) do if e.sub then go(e.sub,path..e[1].." > ") elseif e[1]~="-" then
  if not path:find("^All") then out[#out+1]=path..e[1] end FIND[path..e[1]]=e[2] end end end
go(P.menu(false,function(p) PICKED=p.name end),"") return table.concat(out,"\\n")"""
MENU %= ROOT

# plug-ins that do not exist, in front of nothing: only these
MADE_UP = """LIST=ENTRIES reaper.EnumInstalledFX=function(i) local p=LIST[i+1] if p then return true,p[1],p[2] end return false end P=nil """


def put(r, user=None, plugin=None):
    """the [category] lines of both files. None: no such file"""
    for name, lines in ((FROM_USER, user), (FROM_PLUGIN, plugin)):
        path = r.dir + "/" + name
        if lines is None:
            if os.path.exists(path):
                os.remove(path)
        elif isinstance(lines, bytes):
            r.put(name, lines)
        else:
            r.put(name, "\n".join(["[category]", *lines, ""]).encode())


def test_rules(T):
    plugins = [
        ("VST3: Zyx One (Maker)", "/v/Zyx-One (x64).vst3"),
        ("VST: Shell Mono (Maker)", "C:\\\\VST\\\\Shell-9.dll<11"),
        ("VST: Shell Stereo (Maker)", "C:\\\\VST\\\\Shell-9.dll<12"),
        ("CLAP: Clap Thing (Maker)", "org.maker.Thing"),
        ("LV2: Lv Thing (Maker)", "http://maker.org/plugins/Thing"),
        ("AU: Au Thing (Maker)", "unknown"),
        ("JS: Odd Name", "maker/Odd (Name) v1.0"),
        ("VST3: Good Compressor (Maker)", "/v/Good.vst3"),
        ("VST3: Nice Delay (Maker)", "/v/Nice.vst3"),
        ("VST3: MIDI Trigger (Maker)", "/v/Trigger.vst3"),
        ("VST3i: Some Synth (Maker)", "/v/Synth.vst3"),
        ("CLAP: Both (Maker)", "org.maker.Both"),
        ("VST3: Both (Maker)", "/v/Both.vst3"),
        ("Container", "Container"),
    ]
    with lab() as r:
        entries = "{" + ",".join('{"%s","%s"}' % p for p in plugins) + "}"
        r.lua(MADE_UP.replace("ENTRIES", entries))
        menu = lambda: r.lua(MENU).split("\n")

        def places(name):
            return [x.split(" > ")[0] for x in menu() if x.endswith("> " + name)]

        put(r)
        plain = menu()
        T.check(
            "without the files: the words in the names, as before",
            {
                "Dynamics > Good Compressor",
                "Delay > Nice Delay",
                "MIDI > MIDI Trigger",
                "Multi Effects > Container",
                "Other > Zyx One",
                "Other > Both",
            }
            <= set(plain),
            plain,
        )

        # ---- the user ----
        put(
            r,
            user=(
                "Zyx_One__x64_.vst3=Delay",
                "Shell_9.dll<12=Reverb",
                "org.maker.Thing=EQ",
                "http://maker.org/plugins/Thing=Filter",
                "Maker: Au Thing=Pitch Shift",
                "Odd (Name) v1.0=Surround",
                "Container=Utility",
                "Synth.vst3=Delay",
            ),
        )
        for name, want in (
            ("Zyx One", "Delay"),
            ("Shell Stereo", "Reverb"),
            ("Shell Mono", "Other"),
            ("Clap Thing", "EQ"),
            ("Lv Thing", "Filter"),
            ("Au Thing", "Pitch"),
            ("Odd Name", "Imaging"),
            ("Container", "Utility"),
        ):
            T.check(f"put by the user: {name} is in {want}", places(name) == [want], places(name))
        T.check("an instrument stays with the instruments", places("Some Synth") == [])
        put(r, user=("Good.vst3=Delay|Mono|EQ|Equalizers",))
        x = places("Good Compressor")
        T.check("several: it stands in each that we have", x == ["Delay", "EQ"], x)
        put(r, user=("Good.vst3=A=B|EQ|x=Delay=", "org.maker.Thing=Loud = good|Reverb"))
        x = places("Good Compressor") + places("Clap Thing")
        T.check('beside one with "=" in its name', x == ["EQ", "Reverb"], x)
        put(r, user=("http://maker.org/plugins/Thing?a=b=EQ|Delay",))
        entry = '{{"LV2: Lv Thing (Maker)","http://maker.org/plugins/Thing?a=b"}}'
        r.lua(MADE_UP.replace("ENTRIES", entry))
        T.check('"=" in the ident', places("Lv Thing") == ["Delay", "EQ"], menu())
        r.lua(MADE_UP.replace("ENTRIES", entries))
        put(r, user=("Good.vst3=Zebra|Mono",))
        x = places("Good Compressor")
        T.check("none that we have: as if there was none", x == ["Dynamics"], x)
        put(r, user=("Good.vst3=amps and pedals", "Nice.vst3=Other"))
        x = places("Good Compressor") + places("Nice Delay")
        T.check("our own names, made in REAPER", x == ["Amps and Pedals", "Other"], x)
        put(r, user=("Both.vst3=Delay",))
        x = places("Both"), r.lua('FIND["Delay > Both"]() return PICKED')
        T.check(
            "of two formats the one that the user has put somewhere",
            x == (["Delay"], "VST3: Both (Maker)"),
            x,
        )
        put(r, user=("Good.vst3=Delay",), plugin=("Good.vst3=EQ",))
        T.check("the user goes before the plug-in", places("Good Compressor") == ["Delay"])

        # ---- the plug-in ----
        for tags, name, want in (
            ("Good.vst3=Distortion|Dynamics", "Good Compressor", "Distortion"),
            ("Good.vst3=Stereo|EQ", "Good Compressor", "EQ"),
            ("Good.vst3=Tools|EQ", "Good Compressor", "EQ"),
            ("Good.vst3=Tools", "Good Compressor", "Dynamics"),
            ("Good.vst3=Mastering", "Good Compressor", "Dynamics"),
            ("Nice.vst3=Room", "Nice Delay", "Delay"),
            ("Trigger.vst3=Dynamics", "MIDI Trigger", "MIDI"),
            ("Zyx_One__x64_.vst3=Tools", "Zyx One", "Utility"),
            ("Zyx_One__x64_.vst3=Mastering|Mono", "Zyx One", "Other"),
        ):
            put(r, plugin=(tags,))
            T.check(f"by the plug-in: {tags}, {name} is in {want}", places(name) == [want], tags)

        # ---- hidden in REAPER, as it writes them ----
        def hide(*idents):
            items = [f"Item{i}={ident}" for i, ident in enumerate(idents)]
            text = ["[category]", "Nice.vst3=EQ", "[HiddenFX]", *items, f"Nb={len(items)}"]
            r.put(
                FROM_USER, "\n".join([*text, "[Folder0]", "Item0=/v/Zyx-One (x64).vst3"]).encode()
            )

        for name, ident in (
            ("Good Compressor", "/v/Good.vst3"),
            ("Good Compressor", "good.vst3"),
            ("Shell Mono", "C:\\VST\\Shell-9.dll<11"),
            ("Clap Thing", "org.maker.Thing"),
            ("Lv Thing", "http://maker.org/plugins/Thing"),
            ("Odd Name", "maker/Odd (Name) v1.0"),
            ("Container", "Container"),
        ):
            hide(ident)
            shown = [x.split(" > ")[-1] for x in menu()]
            T.check(f"hidden, {ident}: {name} is gone", name not in shown, shown)
            T.check("... and nothing else", len(shown) == len(plain) - 1, shown)
            T.check("... the categories still count", places("Nice Delay") == ["EQ"])
        hide("/v/Both.vst3")
        T.check("one of two formats is hidden: the other one is there", places("Both") == ["Other"])
        T.check(
            "... and is inserted",
            r.lua('FIND["Other > Both"]() return PICKED') == "CLAP: Both (Maker)",
        )
        put(r)
        T.check("not hidden any more", menu() == plain)

        r.lua("table.insert(LIST, {'VST3: New Reverb (Maker)', '/v/New.vst3'})")
        T.check("a new plug-in is there with the next menu", places("New Reverb") == ["Reverb"])
        r.lua("table.remove(LIST)")
        T.check("... and gone when it is taken away", menu() == plain)

        # ---- odd files ----
        put(r, plugin=b"[developer]\nGood.vst3=EQ\n[category]\nNice.vst3=EQ\n[other]\nGood.vst3=EQ")
        x = places("Good Compressor") + places("Nice Delay")
        T.check("only the section [category] counts", x == ["Dynamics", "EQ"], x)
        put(r, user=b"[category]\r\nGood.vst3=Delay\r\n")
        T.check("lines from Windows", places("Good Compressor") == ["Delay"])
        for what, text in (
            ("empty", b""),
            ("noise", bytes(range(256)) * 200),
            ("no names", b"[category]\n=\n=EQ\nGood.vst3\nGood.vst3=\nGood.vst3=|||\n[\n[]\n"),
            ("cut off", b"[category]\nGood.vst"),
            ("no section", b"Good.vst3=Delay\n"),
            ("one long line", b"[category]\n" + b"x=|" * 100000),
        ):
            put(r, user=text, plugin=text)
            T.check(f"damaged, {what}: the menu is as without files", menu() == plain)
        put(r)
        for name in (FROM_USER, FROM_PLUGIN):
            os.mkdir(r.dir + "/" + name)
        T.check("folders with these names", menu() == plain)

    # 1000 plug-ins with an entry in both files
    with lab() as r:
        r.lua(
            """local kinds={"VST3: %s (Maker %d)","VST: %s (Maker %d)","CLAP: %s (Maker %d)"} local list={}
            for i=1,1000 do list[i]={kinds[i%3+1]:format("Thing "..i,i%50),i%3==2 and "org.maker.thing"..i or "/x/Thing-"..i..".vst3"} end
            reaper.EnumInstalledFX=function(i) local p=list[i+1] if p then return true,p[1],p[2] end return false end P=nil"""
        )
        key = lambda i: f"org.maker.thing{i}" if i % 3 == 2 else f"Thing_{i}.vst3"
        names = ("EQ|Stereo", "Dynamics|Mono", "Tools", "Reverb|Delay")
        put(
            r,
            user=[f"{key(i)}=Filter|Zebra" for i in range(1, 1001) if i % 2],
            plugin=[f"{key(i)}={names[i % 4]}" for i in range(1, 1001)],
        )
        first, later, changed = (
            float(
                r.lua(
                    f"{code} local t=reaper.time_precise() {open_menu} return (reaper.time_precise()-t)*1000"
                )
            )
            for open_menu in [
                "P=P or dofile('%s/scripts/reapertino_plugins.lua') P.menu(false,function() end)"
                % ROOT
            ]
            for code in (
                "P=nil",
                "",
                "io.open(reaper.GetResourcePath()..'/reaper-fxfolders.ini','a'):close()",
            )
        )
        T.check("1000 plug-ins: the first menu in under half a second", first < 500, first)
        T.check("... and later ones in under 50 ms", later < 50, (later, changed))
        x = r.lua(MENU).split("\n")
        # behind the maker when the menu is long
        found = sum(1 for row in x if row.startswith("Filter > "))
        T.check("... and all are where they belong", found == 500, found)


def test_names(T):
    """which words in a name count, and who has made it. All names are of real plug-ins"""
    plugins = {
        "VST3: FabFilter Pro-Q 3 (FabFilter)": "Other",
        "VST3: FabFilter Volcano 3 Filter (FabFilter)": "Filter",
        "VST3: Multiband Compressor Stereo x8 (LSP VST3)": "Dynamics",
        "VST3: Graphic Equalizer x16 Stereo (LSP VST3)": "EQ",
        "VST3: Mixer x8 Stereo (LSP VST3)": "Utility",
        "VST3: Trigger Stereo (LSP VST3)": "Other",
        "VST: Abbey Road Chambers Mono/Stereo (Waves)": "Other",
        "VST: Stereo Tool (Thimeo)": "Imaging",
        "LV2: Matrix: MS to Stereo (Steve Harris)": "Imaging",
        "LV2: MDA Stereo": "Imaging",
        "JS: MDA Pseudo-Stereo": "Imaging",
        "LV2: Crossover distortion (Steve Harris) (Mono)": "Distortion",
        "LV2: SC1 (Steve Harris) (Mono)": "Other",
        "LV2: BBC Meter (Mono)": "Metering",
        "LV2: BBC Meter (Stereo)": "Metering",
        "LV2: Quantiser (100 Steps) (1->2ch)": "Other",
        "LV2: MIDI Strum (Robin Gareus) (MIDI)": "MIDI",
        "LV2: Bassdrum Detection (Robin Gareus) (2 in)": "Other",
    }
    # the name in our menu: what stands before the maker
    short = {name: re.sub(r"^\w+: ", "", name) for name in plugins}
    for name in short:
        for end in ("(FabFilter)", "(LSP VST3)", "(Waves)", "(Thimeo)", "(Steve Harris)"):
            short[name] = short[name].split(" " + end)[0]
        short[name] = re.sub(r" (\(Robin Gareus\)|\(1->2ch\)|\(Mono\)).*", "", short[name])
    with lab() as r:
        entries = ",".join(f'{{"{name}","ident {i}"}}' for i, name in enumerate(plugins))
        r.lua(MADE_UP.replace("ENTRIES", "{" + entries + "}"))
        menu = r.lua(MENU).split("\n")
        for name, want in plugins.items():
            x = [row.split(" > ")[0] for row in menu if row.endswith("> " + short[name])]
            T.check(f"{name} is in {want}", x == [want], x)
        makers = r.lua(
            """local menu=P.menu(false,function() end) local o={} for _,e in ipairs(menu[#menu].sub) do o[#o+1]=e[1] end return table.concat(o,"|")"""
        ).split("|")
        want = ["FabFilter", "JSFX", "LSP VST3", "Robin Gareus", "Steve Harris", "Thimeo", "Waves"]
        x = r.lua('return (P.parse("LV2: SC1 (Steve Harris) (Mono)",true))')
        T.check("the name for saved settings stays as it was", x == "SC1 (Steve Harris)", x)
        T.check("All Plug-ins: only real makers", makers == [*want, "Unknown Maker"], makers)


# ---- REAPER's window Browse FX, as it opens the first time, with only REAPER's own plug-ins ----
SHOW_BROWSER = 40271
ALL_PLUGINS, FIRST_ROW = (45, 63), (240, 64)
HIDE = (400, 237)  # "Hide FX from non-folder views" in the right-click menu of the first row
IN_TREE = {"Delay": 182, "EQ": 212, "Reverb": 287}


def test_browse(T):
    r = lab()
    r.start()
    try:
        r.close_about()
        k = Keys(r.d, r)
        read = lambda: (
            open(r.dir + "/" + FROM_USER).read() if os.path.exists(r.dir + "/" + FROM_USER) else ""
        )
        places = lambda name: [
            x.split(" > ")[0] for x in r.lua(MENU).split("\n") if x.endswith("> " + name)
        ]

        def look_for(text):
            k.click(*ALL_PLUGINS)
            k.click(300, 37)
            k.press("cmd+a")
            for letter in text:
                k.press(letter)
            time.sleep(0.6)

        def right_click_first(entry):
            k.click(*FIRST_ROW)
            k.button(3, 1)
            time.sleep(0.1)
            k.button(3, 0)
            time.sleep(0.6)
            k.click(*entry)
            time.sleep(0.6)

        def put_into(category):
            k.drag(*FIRST_ROW, 55, IN_TREE[category])
            time.sleep(0.6)

        T.check("before: ReaComp is in Dynamics", places("ReaComp") == ["Dynamics"])
        r.lua(f"reaper.Main_OnCommand({SHOW_BROWSER},0)")
        wait(lambda: "Browse FX" in str(r.windows()))
        time.sleep(1)
        look_for("reacomp")
        put_into("Delay")
        T.until(
            "dragged to Delay: REAPER writes it at once",
            lambda: "reacomp.vst.so=Delay" in read(),
            read,
        )
        T.check(
            "... and the next menu has it there", places("ReaComp") == ["Delay"], places("ReaComp")
        )
        put_into("Reverb")
        x = places("ReaComp")
        T.check("a second category: it stands in both", x == ["Delay", "Reverb"], (x, read()))
        look_for("choke")
        put_into("EQ")
        x = places("MIDI Choke")
        T.check("a JSFX", x == ["EQ"], (x, read()))
        # hidden there: gone from the open menu too, and back again
        look_for("reaverbate")
        T.check("before: ReaVerbate is in the menu", places("ReaVerbate") == ["Reverb"])
        what = "hidden in REAPER: not in our menu, without a restart"
        if VERSION < 7083:
            T.skip(what, "before 7.83: in the window Browse FX no plug-in can be hidden")
        else:
            right_click_first(HIDE)
            T.until(what, lambda: places("ReaVerbate") == [], lambda: places("ReaVerbate"))
        before = read(), open(r.dir + "/" + FROM_PLUGIN).read()
        restart(r)
        x = places("ReaComp") + places("MIDI Choke")
        T.check("the same after a restart", x == ["Delay", "Reverb", "EQ"], x)
        after = read(), open(r.dir + "/" + FROM_PLUGIN).read()
        T.check("nothing of ours writes into the files of REAPER", before == after)
    finally:
        r.stop()


# ---- the Library at the right of the screen, with REAPER's own plug-ins ----
EFFECTS, FIRST_EFFECT, SECOND_EFFECT = (1826, 183), (1800, 209), (1800, 228)
IN_LIBRARY = {"Delay": 209, "MIDI": 342, "Reverb": 418}


def test_library(T):
    r = installed()
    put(r, user=("reacomp.vst.so=Delay|Reverb", "reaverbate.vst.so=MIDI", "midi_choke=Utility"))
    r.start()
    try:
        r.close_about()
        x = r.lua(
            """local r=reaper local P=dofile("%s/scripts/reapertino_plugins.lua") r.InsertTrackAtIndex(0,true) local t=r.GetTrack(0,0)
            for _,n in ipairs{"JS:midi/midi_choke","ReaVerbate","ReaComp","ReaSynth"} do r.TrackFX_AddByName(t,n,false,-1) end
            return P.behind_midi_effects(t,0)"""
            % ROOT
        )
        T.check("in front of the instrument: by name, and what the user calls MIDI", x == "2", x)
        x = r.lua(
            """local r=reaper local P=dofile("%s/scripts/reapertino_plugins.lua") local t=r.GetTrack(0,0)
            local function clear() while r.TrackFX_GetCount(t)>0 do r.TrackFX_Delete(t,0) end end
            clear() r.TrackFX_AddByName(t,"JS:ReaPertino/reapertino_transposer.jsfx",false,-1) r.TrackFX_SetNamedConfigParm(t,0,"renamed_name","Magic")
            P.save(t,"Renamed") clear() r.TrackFX_AddByName(t,"ReaSynth",false,-1) r.TrackFX_AddByName(t,"ReaComp",false,-1) P.load(t,"Renamed.RfxChain")
            local o={} for i=0,r.TrackFX_GetCount(t)-1 do o[#o+1]=select(2,r.TrackFX_GetFXName(t,i,"")) end
            clear() for _,n in ipairs{"JS:midi/midi_choke","ReaVerbate","ReaComp","ReaSynth"} do r.TrackFX_AddByName(t,n,false,-1) end
            return table.concat(o," / ")"""
            % ROOT
        )
        T.check(
            "a setting with a MIDI effect that the user has renamed: it goes in front of the instrument",
            x == "Magic / VSTi: ReaSynth (Cockos)",
            x,
        )
        # the Library, its page Effects: what the user has put there is inserted
        r.lua(
            """local r=reaper local t=r.GetTrack(0,0) for i=2,0,-1 do r.TrackFX_Delete(t,i) end r.SetOnlyTrackSelected(t)
            r.Main_OnCommand(r.NamedCommandLookup("_RSREAPERTINO_LIBRARY"),0)"""
        )
        time.sleep(2)
        k = Keys(r.d, r)
        plugins = lambda: r.lua(
            """local r=reaper local t=r.GetTrack(0,0) local o={} for i=0,r.TrackFX_GetCount(t)-1 do o[#o+1]=select(2,r.TrackFX_GetFXName(t,i,"")):match(": (%w+)") end
            return table.concat(o," ")"""
        )
        k.click(*EFFECTS)
        time.sleep(0.8)
        for category, row, want in (
            ("Delay", FIRST_EFFECT, "ReaSynth ReaComp"),
            ("MIDI", SECOND_EFFECT, "ReaVerbate ReaSynth ReaComp"),
            ("Reverb", FIRST_EFFECT, "ReaVerbate ReaSynth ReaComp ReaComp"),
        ):
            k.click(1680, IN_LIBRARY[category])
            time.sleep(0.8)
            double(k, *row)
            T.until(f"Library: a plug-in of {category}", lambda: plugins() == want, plugins)
            time.sleep(0.5)
    finally:
        r.stop()


if __name__ == "__main__":
    n = sys.argv[1]
    T = Report("plug-in categories " + n)
    globals()["test_" + n](T)
    sys.exit(T.end())
