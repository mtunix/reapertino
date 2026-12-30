#!/usr/bin/env python3
"""How far the searches of the library are, and ending them: test_search.py loops, windows (the search without "find"), sounds, panel, classic
What a search has found before it was ended stays, what it did not reach stays as it was, and the next search reads only what is missing."""

from common import *
import wave

LOOPS = ROOT + "/scripts/reapertino_loop_browser.lua"
SOUNDS = ROOT + "/scripts/reapertino_sounds.lua"


def loop(p):
    os.makedirs(os.path.dirname(p), exist_ok=True)
    with wave.open(p, "wb") as w:
        w.setparams((1, 2, 8000, 0, "NONE", ""))
        w.writeframes(bytes(2 * 16000))


def pack(d, n, first=0):
    [loop(f"{d}/Beat {i:03} 120bpm.wav") for i in range(first, first + n)]


# a "find" that needs its time: the first lines at once, the rest when the file GO is there
FIND = """#!/bin/sh
case "$*" in *mmin*) exit 0;; esac
[ -e "$RP_OUT/slow" ] || exec /usr/bin/find "$@"
/usr/bin/find "$@" | head -z -n 7
while [ ! -e "$RP_OUT/go" ]; do sleep .1; done
/usr/bin/find "$@" | tail -z -n +8
"""


def finds(r):
    """the running "find" of this lab"""
    o = []
    for p in os.listdir("/proc"):
        try:
            if p.isdigit() and r.dir + "/bin/find" in open(f"/proc/{p}/cmdline").read().split("\0"):
                o.append(p)
        except OSError:
            pass
    return o


NAMES = 'local o={} for _,e in ipairs(LB.list) do o[#o+1]=e.name:match("%d+") end table.sort(o) return table.concat(o," ")'


def number(a, b):
    return " ".join(f"{i:03}" for i in range(a, b))


def test_loops(T, windows=False):
    r = lab()
    h = r.dir + "/home"
    A, B = h + "/one", h + "/two"
    C = T.check
    os.makedirs(r.dir + "/bin")
    open(r.dir + "/bin/find", "w").write(FIND)
    os.chmod(r.dir + "/bin/find", 0o755)
    path = os.environ["PATH"]
    os.environ["PATH"] = r.dir + "/bin:" + path
    if windows:
        os.environ["REAPERTINO_OS"] = "win"
    pack(A, 40)
    pack(B, 20, 100)
    try:
        with r:
            L = lambda c: r.lua("local r=reaper " + c)
            D = r.dir + "/Data/ReaPertino"
            rest = lambda: sorted(f for f in os.listdir(D) if f.startswith("find-"))

            def new(places):
                L(
                    f'LB=dofile("{LOOPS}") PLACES={places} LB.places=function() return PLACES end READ=0 local e=LB.examine LB.examine=function(...) READ=READ+1 return e(...) end'
                )

            step = lambda n=1, s=0: L(
                f"for i=1,{n} do if not LB.step({s}) then break end end return tostring(LB.scanning())"
            )
            run = lambda: T.until(
                "the search ends",
                lambda: step(200, 0.01) == "nil",
                lambda: L("return tostring(LB.scanning())"),
                20,
            )
            state = lambda: L('return tostring(LB.fault).." "..READ.." "..LB.version')
            both = f'{{"{A}","{B}"}}'
            slow = lambda on: (
                open(r.dir + "/slow", "w").close() if on else os.remove(r.dir + "/slow")
            )
            C(
                "no search, no progress",
                L(f'LB=dofile("{LOOPS}") LB.halt() return tostring(LB.progress())') == "nil",
            )
            # how far
            new(both)
            if not windows:
                slow(True)
                L("LB.scan(true)")
                T.until(
                    'files are counted while "find" still runs',
                    lambda: step(3) == "7",
                    lambda: step(),
                    8,
                )
                C(
                    "... without a sum",
                    L('local a,b=LB.progress() return a.." "..tostring(b)') == "7 nil",
                    L('local a,b=LB.progress() return a.." "..tostring(b)'),
                )
                # ended there
                L("LB.halt()")
                run()
                C(
                    "ended while it looks for files: an empty list, no fault",
                    state() == "nil 0 1" and L("return #LB.list") == "0",
                    state(),
                )
                T.until(
                    '... "find" ends too, nothing is left',
                    lambda: rest() == [] and not finds(r),
                    lambda: (rest(), finds(r)),
                    6,
                )
                slow(False)
                new(both)
            L("LB.scan(true)")
            wait(
                lambda: (
                    L(
                        "while LB.step(0) do if READ==10 then break end if not LB.progress() then break end local _,all=LB.progress() if not all then break end end return READ"
                    )
                    == "10"
                ),
                20,
                0.02,
            )
            q = L('local a,b=LB.progress() return a.." "..tostring(b)')
            C(
                "then: how many of all have been read",
                q.split()[1] == "60" and 10 <= int(q.split()[0]) <= 11,
                q,
            )
            L("LB.halt()")
            run()
            n = L(NAMES).split()
            C(
                "ended there: what was read is in the list",
                state() == "nil 10 " + L("return LB.version") and len(n) == 10,
                (state(), n),
            )
            t = open(D + "/loops.txt").read()
            C("... and saved", t.count("\tlam\t") + t.count("\tlas\t") == 10, t[:300])
            new(both)
            L("LB.scan(true)")
            run()
            C(
                "the next search reads only what is missing",
                state().split()[1] == "50" and L(NAMES) == number(0, 40) + " " + number(100, 120),
                (state(), L(NAMES)),
            )
            # a list is there, a new folder: the old entries stay
            N = h + "/three"
            pack(N, 30, 200)
            all_ = number(0, 40) + " " + number(100, 120)
            new(f'{{"{A}","{B}","{N}"}}')
            L("LB.scan(true)")
            wait(
                lambda: (
                    L(
                        "while LB.step(0) do if READ==5 then break end local _,all=LB.progress() if not all then break end end return READ"
                    )
                    == "5"
                ),
                20,
                0.02,
            )
            L("LB.halt()")
            run()
            n = L(NAMES)
            C(
                "ended with a list from before: nothing of it is lost",
                n.startswith(all_) and len(n.split()) == 65,
                n,
            )
            run_ = state()
            C("... no fault", run_.startswith("nil 5"), run_)
            os.remove(A + "/Beat 000 120bpm.wav")
            new(f'{{"{B}","{N}"}}')
            if not windows:
                slow(True)
            L("LB.scan(true) LB.halt()")
            run()
            n = L(NAMES)
            C(
                "ended at once: only the loops of a folder that was taken out are gone",
                n.split()[:20] == number(100, 120).split() and len(n.split()) == 25,
                n,
            )
            if not windows:
                slow(False)
            new(both)
            L("LB.scan(true)")
            run()
            C(
                "a whole search afterwards: all as it is",
                L(NAMES) == number(1, 40) + " " + number(100, 120),
                L(NAMES),
            )
            C("nothing is left behind", rest() == [], rest())
            # the script ends while files are read, first without a list from before, then with one
            NEW = f'{{"{N}","{A}","{B}"}}'
            saved = lambda: open(D + "/loops.txt").read()
            for what, places, old, count in (
                ("without a list", both, [], 59),
                ("with a list", NEW, both, 30),
            ):
                folders = [N] if old else [A, B]
                if not old:
                    os.remove(D + "/loops.txt")
                before = set(re.findall(r"\t(/.*)", saved())) if old else set()
                new(places)
                L("LB.save_every=0 LB.scan(true)")
                read = lambda: sum(saved().count("\t" + f + "/") for f in folders)
                T.until(
                    what + ": the list is saved while files are read",
                    lambda: step() != "nil" and os.path.exists(D + "/loops.txt") and read() >= 5,
                    lambda: step(),
                    20,
                )
                q = L('local a,b=LB.progress() return a.." "..tostring(b)').split()
                C(
                    what + ": only files that must be read are counted",
                    q[1] == str(count) and int(q[0]) < count,
                    q,
                )
                # ended again, now in the middle of saving
                T.until(
                    what + ": a new list is being written",
                    lambda: step() == "nil" or any(f.endswith(".list") for f in rest()),
                    rest,
                    20,
                )
                n, t = read(), saved()
                C(
                    what + ": the file is whole, nothing from before is missing",
                    5 <= n < count
                    and t.startswith("ReaPertinoLoops 2\n")
                    and t.endswith(".wav\n")
                    and before <= set(re.findall(r"\t(/.*)", t)),
                    (n, t[-200:]),
                )
                new(places)
                L("LB.scan(true) while LB.version==0 do LB.step(0) end")
                C(
                    what + ": the half list is shown in order",
                    L(
                        "for i=2,#LB.list do if LB.list[i-1].sort>LB.list[i].sort then return i end end return #LB.list"
                    )
                    == str(n + len(before)),
                )
                run()
                C(
                    what + ": what was saved is not read again",
                    state().split()[1] == str(count - n)
                    and len(L(NAMES).split()) == count + len(before),
                    (n, state(), L(NAMES)),
                )
                if windows:
                    C(what + ": the half file is gone", rest() == [], rest())
                [os.remove(D + "/" + f) for f in rest()]
            new(both)
            # one search after another, the first is dropped
            L("LB.scan(true) LB.step(0) LB.halt() LB.scan(true)")
            run()
            C(
                "a new search is not ended by the old word",
                L(NAMES) == number(1, 40) + " " + number(100, 120),
                L(NAMES),
            )
    finally:
        os.environ["PATH"] = path
        os.environ.pop("REAPERTINO_OS", None)


def test_windows(T):
    test_loops(T, True)


FAKE = """local real=r.EnumInstalledFX r.EnumInstalledFX=function(i) if i==0 then return true,"VST3i: sfizz (Somebody)","/x/sfizz.vst3<1" end return false end """


def test_sounds(T):
    r = lab()
    h = r.dir + "/home"
    C = T.check

    def sfz(d, a, b):
        os.makedirs(d, exist_ok=True)
        for i in range(a, b):
            open(f"{d}/Tone {i:03}.sfz", "w").write("<region> sample=a.wav")

    sfz(h + "/one", 0, 40)
    sfz(h + "/two", 100, 120)
    with r:
        L = lambda c: r.lua("local r=reaper " + c)
        L(FAKE)
        NAMES = 'local o={} for _,e in ipairs(SND.list) do if e.kind=="sfz" then o[#o+1]=e.name:match("%d+") end end table.sort(o) return table.concat(o," ")'
        new = lambda *d: L(
            f'SND=dofile("{SOUNDS}") SND.set_folders{{{",".join(chr(34) + x + chr(34) for x in d)}}}'
        )
        run = lambda: L(
            'while SND.step(.05) do end return tostring(SND.fault).." "..tostring(SND.scanning())'
        )
        until = lambda n: L(
            f"while SND.scanning() and SND.scanning()<{n} do SND.step(0) end return tostring(SND.scanning())"
        )
        new(h + "/one", h + "/two")
        L("SND.scan(true)")
        C("the files are counted", until(10) == "10", L("return tostring(SND.scanning())"))
        L("SND.halt()")
        q = run()
        n = L(NAMES).split()
        C("ended: what was found is in the list", q == "nil nil" and 8 <= len(n) <= 11, (q, n))
        C(
            "... and saved",
            open(r.dir + "/Data/ReaPertino/sounds.txt").read().count("\nsfz\t") == len(n),
        )
        L("SND.scan()")
        run()
        whole = number(0, 40) + " " + number(100, 120)
        C("a whole search afterwards", L(NAMES) == whole, L(NAMES))
        sfz(h + "/three", 200, 230)
        new(h + "/one", h + "/two", h + "/three")
        L("SND.scan(true)")
        until(5)
        L("SND.halt()")
        run()
        C("ended with a list from before: nothing of it is lost", L(NAMES) == whole, L(NAMES))
        new(h + "/two", h + "/three")
        L("SND.scan(true) SND.halt()")
        run()
        C(
            "ended at once: only the sounds of a folder that was taken out are gone",
            L(NAMES) == number(100, 120),
            L(NAMES),
        )
        L("SND.scan()")
        run()
        C("all of them again", L(NAMES) == number(100, 120) + " " + number(200, 230), L(NAMES))
        # the list of the last time on Windows: its paths begin with a letter
        p = r.dir + "/Data/ReaPertino/sounds.txt"
        open(p, "w").write(
            "ReaPertinoSounds 1\nsfz\tpiano\tGrand\tme\t\t\tC:/My Sounds/Grand.sfz\nsfz\tpiano\tBad\tme\t\t\tnowhere/Bad.sfz\n"
        )
        for system, want in (("win", "Grand"), ("linux", "")):
            q = L(
                f'local g=os.getenv os.getenv=function(n) if n=="REAPERTINO_OS" then return "{system}" end return g(n) end SND=dofile("{SOUNDS}") os.getenv=g SND.scan(true) while SND.version==0 do SND.step(0) end local o={{}} for _,e in ipairs(SND.list) do if e.kind=="sfz" then o[#o+1]=e.name end end return table.concat(o," ")'
            )
            C(f"the list of the last time: {system}", q == want, q)


def test_panel(T, variant="dark13"):
    r = installed(variant=variant, ini={"diskcheck": 0})
    h = r.dir + "/home"
    C = T.check
    for i in range(100):
        loop(f"{h}/big/Pack {i // 50}/Beat {i:03} 120bpm.wav")
    for i in range(400):
        open(f"{h}/big/Pack {i % 2}/note {i}.txt", "w").close()
    loop(h + "/Samples/Old One 100bpm.wav")

    # a slow disk: the search goes on file by file, and stands still at the 300th until the file "go" is there. "Add Location" gets this folder without its dialog. And the panel says what it shows
    def patch(n, *q):
        p = r.dir + "/" + SCR_DIR + "/" + n
        s = open(p).read()
        for a, b in q:
            assert s.count(a) == 1, a
            s = s.replace(a, b)
        open(p, "w").write(s)

    patch(
        "reapertino_sounds_finder.lua",
        (
            "search.file_count = search.file_count + 1",
            'search.file_count = search.file_count + 1; if path:find("/big",1,true) then pause() if search.file_count<300 then local e=r.time_precise()+.008 while r.time_precise()<e do end end while search.file_count>=300 and not search.is_stopped and not r.file_exists(os.getenv("RP_OUT").."/go") do pause() end end',
        ),
    )
    patch(
        "reapertino_panel_library.lua",
        (
            "local r = reaper\n",
            f'local r = reaper r.JS_Dialog_BrowseForFolder=nil r.GetUserFileNameForRead=function() return true,"{h}/big/x.wav" end\n',
        ),
        (
            "step = step,\n})",
            """step = function(u) if not SAY then SAY=Library.ui.say Library.ui.say=function(t,...) SAID=t return SAY(t,...) end end step(u) local q,U=Library.state,Library.ui local go=r.GetExtState("SeekTest","do"); if go~="" then r.DeleteExtState("SeekTest","do",false)
        if go=="loc" then Library.show_view("loc",Library.Sounds.folders()[1]) elseif go=="stop_counting" then Library.Loops.scan(true) Library.stop_searches() elseif go=="stop_reading" then local L,e=Library.Loops,r.time_precise()+8 L.scan(true) while not select(2,L.progress()) and r.time_precise()<e do L.step(0) end L.step(0) q.progress=nil Library.stop_searches() elseif go=="add" then Library.add_folder() elseif go=="menu" then local menu,o=U.menu,{} U.menu=function(m) for _,q in ipairs(m) do o[#o+1]=q[1] end end Library.open_more_menu(0,0) U.menu=menu r.SetExtState("SeekTest","menu",table.concat(o,"|"),false) else Library.show_view(go) end end
        r.SetExtState("SeekTest","s",table.concat({q.page,q.progress or "-",tostring(Library.is_looking_for_files()),#q.items,U.said() and SAID or "-",math.floor(SEEK_X or 0),math.floor(SEEK_Y or 0)},"|"),false) end})""",
        ),
    )
    patch(
        "reapertino_panel_library_progress.lua",
        (
            "  ui.text(state.progress, x",
            "  SEEK_X, SEEK_Y = gfx.clienttoscreen(button_x + button_width // 2, y + h // 2); ui.text(state.progress, x",
        ),
    )
    with r:
        r.close_about()
        L = lambda c: r.lua("local r=reaper " + c)
        k = Keys(r.d, r)
        see = lambda: dict(
            zip(
                ("page", "told", "busy", "rows", "said", "x", "y"),
                L('return r.GetExtState("SeekTest","s")').split("|"),
            )
        )
        do = lambda n: (
            L(f'r.SetExtState("SeekTest","do","{n}",false)'),
            wait(lambda: L('return r.GetExtState("SeekTest","do")') == "", 5),
            r.rounds(3),
        )

        def menu():
            do("menu")
            return L('return r.GetExtState("SeekTest","menu")').split("|")

        L('r.Main_OnCommand(r.NamedCommandLookup("_RSREAPERTINO_LOOPS"),0)')
        T.until(
            "the first search is over",
            lambda: see().get("busy") == "false" and see()["rows"] == "1",
            see,
            15,
        )
        C("a short search says nothing", see()["told"] == "-", see())
        C(
            "the menu offers a search",
            "Search for Loops Again" in menu() and "Stop the Search" not in menu(),
            menu(),
        )
        # a large folder comes in: how far it is, in each view
        do("add")
        do("sounds")
        T.until(
            "a long search says how far it is",
            lambda: see()["told"].startswith("Looking for sounds: "),
            see,
            8,
        )
        a = see()["told"]
        T.until("... and goes on counting", lambda: see()["told"] not in (a, "-"), see, 4)
        C(
            "the menu offers to stop it",
            "Stop the Search" in menu() and "Search for Sounds Again" not in menu(),
            menu(),
        )
        do("loc")
        wait(lambda: see()["said"] == "-", 8)
        q = see()
        C("also in the view of the folder", q["page"] == "loc" and q["told"] != "-", q)
        r.shot(os.environ.get("REAPERTINO_SHOTS", r.dir) + f"/search-{variant}.png")
        # Stop. The loops are found already, the sounds are not
        q = see()
        k.click(int(q["x"]), int(q["y"]))
        T.until(
            "Stop ends it at once",
            lambda: see()["busy"] == "false" and see()["told"] == "-",
            see,
            2,
        )
        C(
            "... and says so",
            see()["said"] == "The search is stopped. What it has found stays in the list.",
            see(),
        )
        do("loops")
        C("the loops from before are still there", int(see()["rows"]) >= 1, see())
        C("the menu offers a new search", "Search for Loops Again" in menu(), menu())
        # the loops: ended before a file was read, and while files are read
        do("stop_counting")
        C(
            "Stop while files are counted: nothing was read",
            see()["said"]
            == "The search is stopped before it has read any loops. The list stays as it was.",
            see(),
        )
        T.until("... and it ends", lambda: see()["busy"] == "false", see, 5)
        for i in range(300):
            loop(f"{h}/big/More/Late {i:03} 120bpm.wav")
        do("stop_reading")
        C(
            "Stop while files are read: the next search reads the rest",
            see()["said"]
            == "The search is stopped. What it has read stays in the list, the next one reads the rest.",
            see(),
        )
        r.shot(os.environ.get("REAPERTINO_SHOTS", r.dir) + f"/stopped-{variant}.png")


def test_classic(T):
    test_panel(T, "classic")


PARTS = {
    "loops": test_loops,
    "windows": test_windows,
    "sounds": test_sounds,
    "panel": test_panel,
    "classic": test_classic,
}
if __name__ == "__main__":
    T = Report("search " + " ".join(sys.argv[1:]))
    PARTS[sys.argv[1]](T, *sys.argv[2:])
    sys.exit(T.end())
