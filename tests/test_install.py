#!/usr/bin/env python3
"""The installer on fake resource folders (test_install.py files, trouble, upgrade) and on a real REAPER in the lab (test_install.py lab, startup)."""

from common import *
import contextlib, io, json, random, re, subprocess, tempfile, zipfile

sys.path.insert(0, ROOT)
import install as I

# hundreds of installations: no waiting for the disk
I.os.fsync = lambda f: None
REAL = os.path.realpath(os.path.expanduser("~/.config/REAPER"))


def run(d, *a):
    assert os.path.realpath(d) != REAL and not os.path.realpath(d).startswith(REAL)
    o = io.StringIO()
    with contextlib.redirect_stdout(o), contextlib.redirect_stderr(o):
        c = I.main([*a, "--resource", d])
    return c, o.getvalue()


def tree(d):
    o = {}
    for p, ds, fs in os.walk(d):
        for x in (I.BACKUPS, I.Before.BACKUPS):
            if x in ds:
                ds.remove(x)
        for x in ds:
            o[os.path.relpath(os.path.join(p, x), d) + "/"] = ""
        for f in fs:
            q = os.path.join(p, f)
            o[os.path.relpath(q, d)] = (
                open(q, "rb").read(),
                os.stat(q).st_mode & 0o777,
                os.path.islink(q),
            )
    return o


# names of this project, today's and those before 2026-12-26
OURS = re.compile("(?i)reapertino|logic")
INI = "[REAPER]\nfoo=1\nvstpath=/home/x/ä;b\ncustommenu=33\ntransflags=4\nlabelitems2=7\nLastThemeFN5=/old/My.ReaperTheme\n\n[verchk]\nlastt=5\nvst path=x=y\n"
KB = 'KEY 1 188 40044 0\nKEY 9 77 _MYSCRIPT 0\t\t # Main : Ctrl+M : mine\nKEY 1 81 40001 32060\nKEY 25 123 41000 0\nACT 0 0 "abc" "Custom: x y" 40044 40001\nSCR 4 0 RSabc "Custom: my.lua" "my.lua"\n'
MENU = "[Main item context]\nitem_0=1 a\n\n[Main toolbar]\nitem_0=40044 mine\ntitle=Mine\n\n[Floating toolbar 9]\nitem_0=3 c\n"
START = '-- mine\nlocal x=1\nreaper.ShowConsoleMsg("hi")'
BASE = {
    "reaper.ini": INI.encode("latin-1", "replace"),
    "reaper-kb.ini": KB.encode(),
    "reaper-menu.ini": MENU.encode(),
    "Scripts/__startup.lua": START.encode(),
    "libSwell-user.colortheme": b"; mine\nfg #fff\n",
    "reaper-mouse.ini": b"[MM_CTX_ITEM]\nmm_4=2 m\nmm_9=5 m\n",
    "Data/toolbar_icons/mine.png": b"png",
}
crlf = {k: v if k.endswith(".png") else v.replace(b"\n", b"\r\n") for k, v in BASE.items()}
WORLDS = {
    "nearly empty": {"reaper.ini": b"[reaper]\n"},
    "typical": BASE,
    "CRLF": crlf,
    "no line end at the end": {k: v.rstrip(b"\n") for k, v in BASE.items()},
    "startup ends with return": {
        "reaper.ini": b"",
        "Scripts/__startup.lua": b"local a=1\nreturn a\n",
    },
    "only [verchk]": {"reaper.ini": b"[verchk]\na=1"},
    "strange bytes": {
        "reaper.ini": bytes(range(1, 256)).replace(b"[", b"") + b"\n[reaper]\nx=\xff\xfe\n",
        "reaper-kb.ini": b"\xef\xbb\xbfKEY 1 66 40044 0\nKEY\nKEY x y z\n\n\n",
    },
    "empty files": {
        "reaper.ini": b"",
        "reaper-kb.ini": b"",
        "reaper-menu.ini": b"",
        "Scripts/__startup.lua": b"",
    },
}


@contextlib.contextmanager
def world(files):
    with tempfile.TemporaryDirectory(prefix="reapertinoinstall-") as d:
        for k, v in files.items():
            os.makedirs(os.path.dirname(os.path.join(d, k)), exist_ok=True)
            open(os.path.join(d, k), "wb").write(v)
        yield d


rd = lambda d, p: open(os.path.join(d, p), "rb").read()


def edit(d, p, f):
    t = f(rd(d, p))
    open(os.path.join(d, p), "wb").write(t)


def test_files():
    rep = Report("installer files")
    T = rep.check
    for n, w in WORLDS.items():
        with world(w) as d:
            a = tree(d)
            c, o = run(d, "install", "--dry-run")
            T(n + ": dry run changes nothing", c == 0 and tree(d) == a, o)
            c, o = run(d, "install")
            b = tree(d)
            T(n + ": install", c == 0 and b != a, o)
            for p in ("reaper.ini", "reaper-kb.ini", "reaper-menu.ini", "Scripts/__startup.lua"):
                l = I.lines(rd(d, p))
                T(
                    f"{n}: {p} has one kind of line end",
                    n == "strange bytes"
                    or len({x[len(x.rstrip(chr(13) + chr(10))) :] for x in l if x.endswith("\n")})
                    == 1,
                )
            i = I.Ini(rd(d, "reaper.ini"))
            T(
                n + ": settings",
                all(i.get(*I.place(k)) == str(v) for k, v, h, _ in I.PREFS if h == "set")
                and i.get("reaper", "lastthemefn5").endswith("ReaPertinoClassic.ReaperThemeZip"),
            )
            c, o = run(d, "status")
            T(n + ": status", c == 0 and "All parts are in place" in o, o)
            c, o = run(d, "install")
            T(n + ": install twice changes nothing", c == 0 and tree(d) == b, o)
            c, o = run(d, "uninstall")
            T(
                n + ": uninstall gives every byte back",
                c == 0 and tree(d) == a,
                [k for k in set(a) | set(tree(d)) if a.get(k) != tree(d).get(k)],
            )
            c, o = run(d, "uninstall")
            T(n + ": uninstall twice", c == 0 and "Nothing is installed" in o and tree(d) == a, o)
    with world(BASE) as d:
        a = tree(d)
        c, o = run(d, "install")
        kb = rd(d, "reaper-kb.ini").decode()
        i = I.Ini(rd(d, "reaper.ini"))
        T("replaced keys are reported", "_MYSCRIPT" in o and "40044" in o, o)
        T("and gone", "_MYSCRIPT" not in kb and "KEY 1 188" not in kb)
        T(
            "other keys and actions stay",
            "KEY 25 123 41000 0" in kb and 'ACT 0 0 "abc"' in kb and "RSabc" in kb,
        )
        T(
            "bits are added",
            i.get("reaper", "custommenu") == "33" and i.get("reaper", "transflags") == "7",
            (i.get("reaper", "custommenu"), i.get("reaper", "transflags")),
        )
        m = rd(d, "reaper-menu.ini").decode()
        T(
            "menus are merged by section",
            "[Main item context]" in m
            and "[Floating toolbar 9]" in m
            and "mine" not in m
            and m.count("[Main toolbar]") == 1,
        )
        s = rd(d, "Scripts/__startup.lua").decode()
        T(
            "startup: own lines untouched",
            s.endswith(I.END + "\n" + START)
            and s.startswith(I.BEGIN)
            and s.count("BEGIN ReaPertino") == 1,
        )
        T("foreign icons stay", rd(d, "Data/toolbar_icons/mine.png") == b"png")
        own = set(os.listdir(ROOT + "/dist/track_icons/ReaPertino"))
        T(
            "track icons for REAPER's own window",
            len(own) > 40
            and set(os.listdir(d + "/Data/track_icons/ReaPertino")) == own
            and all(
                x in os.listdir(d + "/Scripts/ReaPertino")
                for x in ("reapertino_track_icons.lua", "reapertino_track_names.lua")
            ),
        )
        with world(BASE) as e:
            c, o2 = run(e, "install", "--dry-run")
            T(
                "... the dry run names them",
                f"Data/track_icons/ReaPertino/  {len(own)} files" in o2,
                o2,
            )
        # variant switch keeps the first backup as the base
        c, o = run(d, "install", "--variant", "dark13")
        T(
            "switch the variant",
            c == 0
            and "RSREAPERTINO" in rd(d, "reaper-kb.ini").decode()
            and os.path.exists(d + "/KeyMaps/ReaPertinoDark13.ReaperKeyMap")
            and not os.path.exists(d + "/KeyMaps/ReaPertinoClassic.ReaperKeyMap"),
            o,
        )
        T("one block only", rd(d, "Scripts/__startup.lua").count(b"BEGIN ReaPertino") == 1)
        run(d, "uninstall")
        T("uninstall after the switch", tree(d) == a)
    # a picture that the user put beside ours, and one of the user's with a name like ours
    for lost in (False, True):
        with world({**BASE, "Data/track_icons/kick.png": b"mine"}) as d:
            run(d, "install")
            open(d + "/Data/track_icons/ReaPertino/my.png", "wb").write(b"x")
            if lost:
                shutil.rmtree(d + "/" + I.BACKUPS)
            c, o = run(d, "uninstall", *(["--without-backup"] if lost else []))
            T(
                f"your own track icons stay{', also without the backup' if lost else ''}",
                c == 0
                and os.listdir(d + "/Data/track_icons/ReaPertino") == ["my.png"]
                and rd(d, "Data/track_icons/kick.png") == b"mine",
                (o, os.listdir(d + "/Data/track_icons/ReaPertino")),
            )
    with world(BASE) as d:  # changes after the installation
        run(d, "install")
        edit(
            d,
            "reaper.ini",
            lambda b: (
                b.replace(b"leftpanewid=408", b"leftpanewid=500")
                .replace(b"custommenu=33", b"custommenu=43")
                .replace(b"foo=1", b"foo=2")
                .replace(b"[verchk]", b"newkey=1\n[verchk]")
            ),
        )

        def kb(b):
            l = [re.sub(r"\s+#.*", "", x) for x in b.decode().split("\n") if x]
            random.Random(1).shuffle(l)
            l = [x.replace("KEY 1 81 _RSREAPERTINO_QUANTIZE 0", "KEY 1 81 40555 0") for x in l] + [
                "KEY 1 68 40666 32063"
            ]
            return "\r\n".join(l).encode()

        edit(d, "reaper-kb.ini", kb)
        edit(
            d,
            "reaper-menu.ini",
            lambda b: b.replace(
                b"[Floating toolbar 9]",
                b"[Floating toolbar 10]\nitem_0=9 z\n\n[Floating toolbar 9]",
            ),
        )
        edit(d, "Scripts/__startup.lua", lambda b: b + b"-- later\n")
        edit(d, "libSwell-user.colortheme", lambda b: b + b"; changed\n")
        edit(d, "Scripts/ReaPertino/reapertino_stop.lua", lambda b: b + b"-- changed\n")
        c, o = run(d, "status")
        T(
            "status names the changes",
            all(x in o for x in ("leftpanewid=500", "reapertino_stop.lua", "1 entries")),
            o,
        )
        c, o = run(d, "uninstall")
        i = I.Ini(rd(d, "reaper.ini"))
        g = lambda k: i.get("reaper", k)
        T(
            "own settings go, changed ones stay",
            (
                g("leftpanewid"),
                g("foo"),
                g("newkey"),
                g("toppane"),
                g("labelitems2"),
                g("transflags"),
                g("lastthemefn5"),
            )
            == ("500", "2", "1", None, "7", "4", "/old/My.ReaperTheme"),
            rd(d, "reaper.ini"),
        )
        T("later bits stay, our toolbar is hidden again", g("custommenu") == "35", g("custommenu"))
        k = rd(d, "reaper-kb.ini").decode()
        T(
            "own keys go, changed and new ones stay",
            "_RSREAPERTINO" not in k and "KEY 1 81 40555 0" in k and "KEY 1 68 40666 32063" in k,
            k[:300],
        )
        T(
            "replaced keys come back",
            "_MYSCRIPT" in k and "KEY 1 188 40044 0" in k and k.count("KEY") == 6,
            k,
        )
        m = rd(d, "reaper-menu.ini").decode()
        T(
            "menus: own sections go, old and new ones are there",
            "title=Mine" in m and "toolbar 10" in m and "reapertino_" not in m,
            m,
        )
        s = rd(d, "Scripts/__startup.lua").decode()
        T("startup: only the block goes", s == START + "-- later\n", s)
        T(
            "changed files stay and are named",
            b"; changed" in rd(d, "libSwell-user.colortheme")
            and "libSwell-user.colortheme was changed" in o
            and "reapertino_stop.lua" in o,
            o,
        )
    with world(BASE) as d:  # the words of status for each kind of file
        run(d, "install")

        def changes():
            return re.findall(r"(?m)^  - (.*)", run(d, "status")[1])

        menus, start = rd(d, "reaper-menu.ini"), rd(d, "Scripts/__startup.lua")
        own = b"\n[Floating toolbar 10]\nitem_0=9 z\n"
        edit(d, "reaper-menu.ini", lambda b: b.replace(b"\n\n", b"\n") + own)
        edit(d, "Scripts/__startup.lua", lambda b: b + b"\n-- later\n")
        T("status: our part is there, the rest is the user's", changes() == [], changes())
        edit(
            d,
            "Scripts/__startup.lua",
            lambda b: b.replace(I.BEGIN.encode(), I.OLD_BEGIN.encode()),
        )
        T("status: a start block under the old name is one too", changes() == [], changes())
        edit(d, "Scripts/__startup.lua", lambda b: START.encode())
        T(
            "status: a missing start block",
            changes() == ["Scripts/__startup.lua: the start block is gone"],
            changes(),
        )
        open(d + "/Scripts/__startup.lua", "wb").write(start)
        one, other = [name for name, _ in I.Menus.split(menus) if name][-2:]
        gone = "".join("".join(menu) for name, menu in I.Menus.split(menus) if name == one)
        edit(
            d,
            "reaper-menu.ini",
            lambda b: menus.replace(gone.encode("latin-1"), b"").replace(
                f"[{other}]\n".encode(), f"[{other.upper()}]\nitem_99=40044 mine\n".encode()
            ),
        )
        T(
            "status: a menu that is gone and a changed one",
            changes() == [f"reaper-menu.ini: changed: {one}, {other}"],
            changes(),
        )
        open(d + "/reaper-menu.ini", "wb").write(menus)
        edit(
            d,
            "reaper.ini",
            lambda b: b.replace(b"leftpanewid=408", b"leftpanewid=500").replace(
                b"toppane=50\n", b""
            ),
        )
        edit(
            d,
            "reaper-kb.ini",
            lambda b: re.sub(rb"(?m)^(KEY 1 81 _RSREAPERTINO_QUANTIZE|SCR .*_STOP ).*\n", b"", b),
        )
        T(
            "status: changed settings and keys",
            changes()
            == [
                "reaper-kb.ini: 2 entries were changed or removed",
                "reaper.ini: leftpanewid=500 (installed: 408), toppane=None (installed: 50)",
            ],
            changes(),
        )
        os.remove(d + "/reaper-menu.ini")
        T("status: a missing file", "reaper-menu.ini is missing" in changes(), changes())
    with world(BASE) as d:  # interrupted at every possible place
        base = tree(d)
        write = I.write_file

        class Cut(BaseException):
            pass

        def cut(n, *a):
            k = [0]

            def w(p, b, mode=None):
                k[0] += 1
                if k[0] > n:
                    if k[0] == n + 1 and n % 2:
                        os.makedirs(os.path.dirname(os.path.realpath(p)), exist_ok=True)
                        open(os.path.realpath(p) + ".reapertino-tmp", "wb").write(b[:10])
                    raise Cut
                write(p, b, mode)

            I.write_file = w
            try:
                run(d, *a)
                return False
            except Cut:
                return True
            finally:
                I.write_file = write

        # the backups of the runs before: reading all of them again takes longer each time
        fresh = lambda: shutil.rmtree(d + "/" + I.BACKUPS)

        def places(step, *a):
            """runs it once and counts what it writes (new files, backup copies, records): every place at both ends, some in the middle, where one icon is like the other"""
            k = [0]

            def w(*x):
                k[0] += 1
                write(*x)

            I.write_file = w
            try:
                run(d, *a)
            finally:
                I.write_file = write
            return sorted(
                {*range(min(9, k[0])), *range(9, k[0] - 12, step), *range(max(0, k[0] - 12), k[0])}
            )

        run(d, "install")
        full = tree(d)
        run(d, "uninstall")
        run(d, "install", "--variant", "dark13")
        dark = tree(d)
        run(d, "uninstall")
        bad = []
        l = places(29, "install")
        run(d, "uninstall")
        for n in l:
            fresh()
            if not cut(n, "install"):
                bad.append(("was not cut", n))
            if n % 2 or n < 15:
                run(d, "uninstall")
                bad += [("install", n)] * (tree(d) != base)
            else:
                run(d, "install")
                bad += [("install again", n)] * (tree(d) != full)
                run(d, "uninstall")
                bad += [("and out", n)] * (tree(d) != base)
        T(f"interrupted install ({len(l)} places)", len(l) > 30 and not bad, bad[:5])
        bad = []
        run(d, "install")
        l = places(29, "install", "--variant", "dark13")
        run(d, "uninstall")
        for n in l:
            fresh()
            run(d, "install")
            if not cut(n, "install", "--variant", "dark13"):
                bad.append(("switch was not cut", n))
            if n % 2:
                run(d, "uninstall")
                bad += [("switch", n)] * (tree(d) != base)
            else:
                run(d, "install", "--variant", "dark13")
                bad += [("switch again", n)] * (tree(d) != dark)
                run(d, "uninstall")
                bad += [("switch out", n)] * (tree(d) != base)
        run(d, "uninstall")
        DIFF = lambda: [k for k in set(base) | set(tree(d)) if base.get(k) != tree(d).get(k)][:5]
        T(
            f"interrupted switch of the variant ({len(l)} places)",
            len(l) > 20 and not bad and tree(d) == base,
            bad[:5],
        )
        bad = []
        run(d, "install")
        l = places(29, "uninstall")
        for n in l:
            fresh()
            run(d, "install")
            if not cut(n, "uninstall"):
                bad.append(("uninstall was not cut", n))
            run(d, "uninstall")
            bad += [("uninstall", n)] * (tree(d) != base)
        T(
            f"interrupted uninstall ({len(l)} places)",
            len(l) > 3 and not bad and tree(d) == base,
            bad[:5],
        )
    with world(BASE) as d, world({}) as e:  # links and access rights
        os.rename(d + "/reaper.ini", e + "/real.ini")
        os.symlink(e + "/real.ini", d + "/reaper.ini")
        os.chmod(d + "/reaper-kb.ini", 0o600)
        a = tree(d)
        run(d, "install")
        T(
            "a linked file stays a link",
            os.path.islink(d + "/reaper.ini") and b"ReaPertino" in rd(e, "real.ini"),
        )
        T("access rights stay", os.stat(d + "/reaper-kb.ini").st_mode & 0o777 == 0o600)
        run(d, "uninstall")
        T("links after uninstall", tree(d) == a)
    # options, damaged backup, missing folder
    with world(BASE) as d:
        a = tree(d)
        run(d, "install", "--no-mouse", "--no-startup", "--no-keys")
        b = tree(d)
        T("options", all(a[k] == b[k] for k in ("reaper-mouse.ini", "Scripts/__startup.lua")))
        k = rd(d, "reaper-kb.ini")
        T(
            "--no-keys: every key stays, only the names of the scripts in toolbars come",
            k.startswith(a["reaper-kb.ini"][0])
            and sorted(
                x.split()[3] for x in k[len(a["reaper-kb.ini"][0]) :].decode().split("\n") if x
            )
            == sorted(x.decode() for x in ICONS3),
            k,
        )
        c, o = run(d, "status")
        T("--no-keys: status", "All parts are in place" in o, o)
        run(d, "uninstall")
        run(d, "install", "--no-startup", "--no-keys")
        k = rd(d, "reaper-kb.ini").decode()
        T(
            "--no-keys with the mouse: the scripts of the clicks are there",
            all(
                "SCR 4 0 " + x + " " in k
                for x in (
                    "RSREAPERTINO_RULER_CLICK",
                    "RSREAPERTINO_MARKER_CLICK",
                    "RSREAPERTINO_POINT_HERE",
                )
            ),
            k[-600:],
        )
        run(d, "uninstall")
        run(d, "install")
        m = I.active(d)
        open(m["dir"] + "/before/reaper-menu.ini", "ab").write(b"x")
        b = tree(d)
        c, o = run(d, "uninstall")
        T("a damaged backup stops it", c == 2 and "damaged" in o and tree(d) == b, o)
        c, o = run(d + "/nothing", "install")
        T("missing resource folder", c == 2 and "does not exist" in o, o)
    with world(BASE) as d, world({}) as p:  # parts that were not built
        shutil.copytree(ROOT + "/scripts", p + "/scripts")
        os.makedirs(p + "/dist/KeyMaps")
        shutil.copy(ROOT + "/dist/KeyMaps/ReaPertinoClassic.ReaperKeyMap", p + "/dist/KeyMaps/")
        a = tree(d)
        here = I.HERE
        I.HERE = p
        try:
            os.rename(p + "/dist", p + "/later")
            for more in ((), ("--dry-run",)):
                c, o = run(d, "install", *more)
                T(
                    "nothing was built yet: it says how and changes nothing " + " ".join(more),
                    c == 2 and "python3 build.py" in o and tree(d) == a,
                    o,
                )
        finally:
            os.rename(p + "/later", p + "/dist")
        try:
            c, o = run(d, "install")
            T(
                "missing parts are skipped and named",
                c == 0
                and all(
                    x in o
                    for x in (
                        "ReaperThemeZip does not exist",
                        "colortheme does not exist",
                        "toolbar_icons does not exist",
                        "reaper-menu.ini does not exist",
                        "reapertino_voice.jsfx does not exist",
                        "reapertino_midi_colours.jsfx-inc does not exist",
                    )
                )
                and I.Ini(rd(d, "reaper.ini")).get("reaper", "lastthemefn5")
                == "/old/My.ReaperTheme",
                o,
            )
        finally:
            I.HERE = here
        run(d, "uninstall")
        T("... and it comes out clean", tree(d) == a)
    P = lambda *a, cwd="/", exe="/opt/REAPER", home="/home/u", xdg="": (
        1,
        ["reaper", *a],
        cwd,
        exe,
        home,
        xdg,
    )
    U = lambda root, p: bool(I.users(root, [p]))
    h = "/home/u/.config/REAPER"
    T("running: plain", U(h, P()))
    T("running: -newinst", U(h, P("-newinst")))
    T("running: -renderproject", U(h, P("-renderproject", "a.rpp")))
    T("running: other cfgfile", not U(h, P("-newinst", "-cfgfile", "/tmp/x/reaper.ini")))
    T("running: relative cfgfile", U("/tmp/x", P("-cfgfile", "x/reaper.ini", cwd="/tmp")))
    T("running: portable", U("/opt/REAPER", P()))
    T("running: XDG folder", U("/cfg/REAPER", P(xdg="/cfg")))
    return rep.end()


def test_systems():
    """macOS and Windows: which folder is meant, and which REAPER uses it. The lines are what ps and PowerShell print there"""
    T = Report("installer systems")
    C = T.check
    was = sys.platform
    env = dict(os.environ)
    h = tempfile.mkdtemp() + "/home"
    lib = h + "/Library/Application Support/REAPER"
    own = h + "/My Folder/reaper own"
    os.makedirs(lib)
    os.makedirs(own)
    try:
        os.environ["HOME"] = h
        os.environ.pop("APPDATA", None)
        C("Linux: the usual folder", I.usual() == "~/.config/REAPER")
        sys.platform = "darwin"
        C("macOS: the usual folder", os.path.expanduser(I.usual()) == lib)
        exe = "/Applications/REAPER.app/Contents/MacOS/REAPER"
        for n, line, lib_, own_ in (
            ("plain start", exe, 1, 0),
            ("with a project", exe + " /x/My Song.rpp", 1, 0),
            ("own folder with spaces", f"{exe} -newinst -cfgfile {own}/reaper.ini -nosplash", 0, 1),
            ("own folder, last word", f"{exe} -cfgfile {own}/reaper.ini", 0, 1),
            ("own folder and a project", f"{exe} -cfgfile {own}/reaper.ini /x/a.ini b.rpp", 0, 1),
            ("only a file name", exe + " -cfgfile other.ini", 1, 0),
            ("the usual folder written out", f"{exe} -cfgfile {lib}/reaper.ini", 1, 0),
            ("a third folder", f"{exe} -cfgfile {h}/reaper.ini", 0, 0),
        ):
            C(
                "macOS: " + n,
                [bool(I.elsewhere(d, [(7, line)])) for d in (lib, own)] == [bool(lib_), bool(own_)],
                [I.elsewhere(d, [(7, line)]) for d in (lib, own)],
            )
        C("nothing runs", I.elsewhere(lib, []) == [])
        C(
            "all of them are named",
            I.elsewhere(lib, [(7, exe), (8, exe), (9, f"{exe} -cfgfile {own}/reaper.ini")])
            == [7, 8],
        )
        import zipfile

        b = open(ROOT + "/dist/ColorThemes/ReaPertinoDark13.ReaperThemeZip", "rb").read()
        for sys.platform, face in (
            ("darwin", "Menlo"),
            ("win32", "Lucida Console"),
            ("linux", "Noto Mono"),
        ):
            n = I.fitted("a.ReaperThemeZip", b)
            x, y = zipfile.ZipFile(io.BytesIO(b)), zipfile.ZipFile(io.BytesIO(n))
            l = [k for k in x.namelist() if x.read(k) != y.read(k)]
            f = bytes.fromhex(
                re.search(
                    r"(?m)^trans_font=(\w+)", y.read("ReaPertinoDark13.ReaperTheme").decode()
                )[1]
            )
            C(
                sys.platform
                + ": the display has a font of the system, nothing else differs, every time the same bytes",
                f[28:60].rstrip(b"\0").decode() == face
                and f[-1] == sum(f[:-1]) & 255
                and len(f) == 61
                and x.namelist() == y.namelist()
                and sorted(l)
                == (
                    []
                    if face == "Noto Mono"
                    else ["ReaPertinoDark13.ReaperTheme"]
                    + ["ReaPertinoDark13/rtconfig.txt"] * (sys.platform == "win32")
                )
                and bool(
                    re.search(
                        rb"(?m)^define_parameter lgTallDigits '[^']*' 1 ",
                        y.read("ReaPertinoDark13/rtconfig.txt"),
                    )
                )
                == (sys.platform == "win32")
                and n == I.fitted("a.ReaperThemeZip", b),
                (f, l),
            )
            q = "dist/KeyMaps/ReaPertinoDark13.ReaperKeyMap"
            a, k = open(ROOT + "/" + q).read().split("\n"), I.source(q).decode().split("\n")
            d = [(u.split()[:4], v.split()[:4]) for u, v in zip(a, k) if u != v]
            C(
                sys.platform + ": signs with more keys beside them",
                len(a) == len(k)
                and len(d) == (15 if sys.platform == "win32" else 0)
                and all(
                    int(u[1]) | 5 == int(v[1])
                    and u[3] == v[3]
                    and chr(int(v[2])) == {"!": "1", "@": "2", "#": "3"}[chr(int(u[2]))]
                    for u, v in d
                )
                and len({tuple(x.split()[:3]) + (x.split()[4],) for x in k if x.startswith("KEY")})
                == sum(x.startswith("KEY") for x in k),
                d,
            )
        sys.platform = "darwin"
        # the list itself: a stand-in for ps
        out = f"""  101 /sbin/launchd\n  205 {exe} /x/My Song.rpp\n  206 {exe}\n  300 /bin/zsh -c open -a REAPER\n  301 /Applications/REAPER.app/Contents/MacOS/reaper_host_arm64 1\n  302 vim /x/REAPER.txt\n""".encode()
        real = I.subprocess.run

        def fake(c, **k):
            fake.c = c
            return subprocess.CompletedProcess(c, 0, out, b"")

        I.subprocess.run = fake
        try:
            C(
                "macOS: only REAPER itself counts",
                [p for p, _ in I.listed()] == [205, 206] and fake.c[0] == "ps",
                list(I.listed()),
            )
            C("macOS: users() asks this list", I.users(lib) == [205, 206])
            sys.platform = "win32"
            os.environ["APPDATA"] = h + "/AppData/Roaming"
            win = h + "/AppData/Roaming/REAPER"
            os.makedirs(win)
            C("Windows: the usual folder", I.usual() == win)
            out = f"""44 "C:\\Program Files\\REAPER (x64)\\reaper.exe" \r\n45 "C:\\REAPER\\reaper.exe" -newinst -cfgfile "{own}/reaper.ini" -nosplash\r\n46 C:\\REAPER\\reaper.exe -cfgfile {own}/reaper.ini\r\n""".encode()
            C("Windows: plain start uses the usual folder", I.users(win) == [44], I.users(win))
            C(
                "Windows: own folder, with and without quotation marks",
                I.users(own) == [45, 46],
                I.users(own),
            )
            C("Windows: PowerShell is asked", "powershell" in fake.c[0])
        finally:
            I.subprocess.run = real
    finally:
        sys.platform = was
        os.environ.clear()
        os.environ.update(env)
        shutil.rmtree(os.path.dirname(h))
    return T.end()


def texts(o):
    return [x for x in o.split("\n") if x.startswith("  - ")]


def backups(d):
    return sorted(os.path.join(d, I.BACKUPS, n) for n in os.listdir(os.path.join(d, I.BACKUPS)))


def setkey(b, line):
    """what REAPER does when the user gives a key another action"""
    n = I.kb_parse(line)[1]
    return (
        b"".join(x.encode("latin-1") for x in I.lines(b) if I.kb_parse(x)[:2] != ("KEY", n))
        + line.encode()
        + b"\n"
    )


def test_trouble():
    """everything that the first independent review found"""
    rep = Report("installer trouble")
    T = rep.check
    B0 = I.BEGIN.encode()
    # 1 the block goes to the top, whatever the file ends with
    for n, b in {
        "indented return": b"local a=1\ndo end\n  return 1\n",
        "return on the same line": b"local x=1; return x",
        "first line for the shell": b"#!/usr/bin/lua\nreturn 1",
        "only a shell line": b"#!/usr/bin/lua",
        "byte order mark": b"\xef\xbb\xbflocal a=1\r\nreturn a\r\n",
        "byte order mark only": b"\xef\xbb\xbf",
    }.items():
        with world({**BASE, I.STARTUP: b}) as d:
            a = tree(d)
            run(d, "install")
            s = rd(d, I.STARTUP)
            head = b[:3] if b[:1] == b"\xef" else b"#!/usr/bin/lua\n" if b[:1] == b"#" else b""
            T(
                "startup, " + n + ": block on top",
                s.startswith(head + B0) and s.count(b"BEGIN") == 1 and s.endswith(b[len(head) :]),
                s,
            )
            edit(d, I.STARTUP, lambda s: s + b"\n--x")
            run(d, "uninstall")
            T(
                "startup, " + n + ": changed file loses only the block",
                rd(d, I.STARTUP).replace(b"\n", b"").replace(b"\r", b"")
                == (b + b"--x").replace(b"\n", b"").replace(b"\r", b""),
                rd(d, I.STARTUP),
            )
    # 7 lines of the user in the block, damaged marks
    for n, f, want, word in (
        (
            "line inside",
            lambda b: b.replace(b"-- END ReaPertino", b"mine()\n-- END ReaPertino"),
            b"mine()\n" + START.encode(),
            "inside the start block",
        ),
        ("END gone", lambda b: b.replace(I.END.encode() + b"\n", b""), START.encode(), "END line"),
        ("BEGIN gone", lambda b: b.replace(B0 + b"\n", b""), START.encode(), "BEGIN line"),
        (
            "own code on our line",
            lambda b: b.replace(I.CALL.encode(), I.CALL.encode() + b" mine()"),
            b" mine()\n" + START.encode(),
            "inside the start block",
        ),
        (
            "our line switched off",
            lambda b: b.replace(I.CALL.encode(), b"-- " + I.CALL.encode()),
            START.encode(),
            None,
        ),
    ):
        with world(BASE) as d:
            a = tree(d)
            run(d, "install")
            edit(d, I.STARTUP, f)
            c, o = run(d, "uninstall")
            T(
                f"start block, {n}: the lines of the user stay",
                c == 0 and rd(d, I.STARTUP) == want,
                rd(d, I.STARTUP),
            )
            T(f"start block, {n}: said", word is None or word in o, o)
            run(d, "install")
            edit(d, I.STARTUP, f)
            run(d, "install")
            T(
                f"start block, {n}: one block after installing again",
                rd(d, I.STARTUP).count(I.CALL.encode()) == 1,
            )
    # 3 no backup folder, no manifest, damaged manifest, no old files
    own = lambda d: [
        k for k, v in tree(d).items() if OURS.search(k) or v and OURS.search(v[0].decode("latin-1"))
    ]

    def trouble(n, f, word):
        with world(BASE) as d:
            a = tree(d)
            run(d, "install")
            f(d)
            b = tree(d)
            bk = sorted(os.walk(d + "/" + I.BACKUPS))
            for cmd in ("install", "uninstall"):
                c, o = run(d, cmd)
                T(
                    f"{n}: {cmd} refuses and explains",
                    c == 2
                    and word in o
                    and "--without-backup" in o
                    and "Nothing was changed" in o
                    and tree(d) == b
                    and sorted(os.walk(d + "/" + I.BACKUPS)) == bk,
                    o,
                )
            c, o = run(d, "status")
            T(f"{n}: status", c == 0 and (n == "no old files" or word in o), o)
            c, o = run(d, "uninstall", "--without-backup", "--dry-run")
            T(f"{n}: dry run", c == 0 and tree(d) == b, o)
            c, o = run(d, "uninstall", "--without-backup")
            t = tree(d)
            i = I.Ini(rd(d, "reaper.ini"))
            T(
                f"{n}: --without-backup leaves nothing of ours",
                c == 0
                and not own(d)
                and not any(i.get(*I.place(k)) == str(v) for k, v, h, _ in I.PREFS if h == "set"),
                (own(d), o),
            )
            T(
                f"{n}: and nothing of the user is touched",
                i.get("reaper", "foo") == "1"
                and i.get("reaper", "custommenu") == "33"
                and i.get("reaper", "transflags") == "4"
                and i.get("verchk", "lastt") == "5"
                and t["Scripts/__startup.lua"] == a["Scripts/__startup.lua"]
                and b"KEY 25 123 41000 0" in rd(d, "reaper-kb.ini")
                and b"RSabc" in rd(d, "reaper-kb.ini")
                and b"Floating toolbar 9" in rd(d, "reaper-menu.ini")
                and rd(d, "reaper-mouse.ini").count(b"mm_9=5 m") == 1
                and "Data/toolbar_icons/mine.png" in t,
                o,
            )
            c, o = run(d, "uninstall")
            T(f"{n}: then nothing is installed", c == 0 and "Nothing is installed" in o, o)
            c, o = run(d, "install")
            T(f"{n}: and it can be installed again", c == 0, o)
            run(d, "uninstall")
            T(f"{n}: and out again", tree(d) == t)

    M = lambda d: backups(d)[0] + "/manifest.json"
    trouble("no backup folder", lambda d: shutil.rmtree(d + "/" + I.BACKUPS), "no record")
    trouble("no manifest", lambda d: os.remove(M(d)), "no record")
    trouble("empty manifest", lambda d: open(M(d), "w").close(), "damaged")
    trouble("half a manifest", lambda d: os.truncate(M(d), os.path.getsize(M(d)) // 2), "damaged")
    trouble("wrong manifest", lambda d: open(M(d), "w").write("{}"), "damaged")
    trouble("no old files", lambda d: shutil.rmtree(os.path.dirname(M(d)) + "/before"), "missing")
    with world(BASE) as d:
        a = tree(d)
        c, o = run(d, "uninstall", "--without-backup")
        T(
            "--without-backup on a clean folder",
            c == 0 and "Nothing of this project" in o and tree(d) == a,
            o,
        )
        edit(
            d,
            "reaper.ini",
            lambda b: b.replace(b"/old/My.ReaperTheme", b"/x/ReaPertinoClassic.ReaperThemeZip"),
        )
        a = tree(d)
        c, o = run(d, "install")
        T("a theme chosen by hand is no installation", c == 0, o)
        run(d, "uninstall")
        T("... and comes back", tree(d) == a)
        run(d, "install")
        write = I.write_file
        k = [0]
        # --without-backup interrupted, then repeated
        for n in range(0, 12, 3):
            shutil.rmtree(d + "/" + I.BACKUPS)
            k[0] = 0

            def w(p, b, mode=None):
                if I.BACKUPS not in p:
                    k[0] += 1
                if k[0] > n:
                    raise KeyboardInterrupt
                write(p, b, mode)

            I.write_file = w
            try:
                c, o = run(d, "uninstall", "--without-backup")
            finally:
                I.write_file = write
            c2, o2 = run(d, "uninstall", "--without-backup")
            T(
                f"--without-backup interrupted at {n}, repeated",
                (c == 2 and "run the same command again" in o or n > 4) and not own(d),
                (o, o2, own(d)),
            )
            run(d, "install")
    # 6 a damaged manifest that does not matter any more
    with world(BASE) as d:
        a = tree(d)
        run(d, "install")
        run(d, "uninstall")
        open(M(d), "w").close()
        c, o = run(d, "install")
        T(
            "an old damaged manifest does not block",
            c == 0 and "not needed any more" in o and M(d) in o,
            o,
        )
        c, o = run(d, "uninstall")
        T("... nor the way out", c == 0 and tree(d) == a, o)
    # 4 another program writes between our reading and writing
    KEY = b"[REAPER]\nwritten_by_reaper=1\n"
    for cmd in ("install", "uninstall"):
        for at in (1, 2, 3):
            with world(BASE) as d:
                a = tree(d)
                if cmd == "uninstall":
                    run(d, "install")
                orig = I.check_closed
                k = [0]

                def cc(root):
                    k[0] += 1
                    if k[0] == at:
                        edit(d, "reaper.ini", lambda b: b.replace(b"[REAPER]\n", KEY, 1))
                    orig(root)

                I.check_closed = cc
                try:
                    c, o = run(d, cmd)
                finally:
                    I.check_closed = orig
                T(
                    f"{cmd}: a change before look {at} survives",
                    c == 0
                    and rd(d, "reaper.ini").count(KEY) == 1
                    and (at == 1 or "starting over" in o),
                    o,
                )
                if cmd == "install":
                    c, o = run(d, "status")
                    T("... and all is installed", "All parts are in place" in o, o)
                    run(d, "uninstall")
                T(
                    f"{cmd}, look {at}: the rest is as before",
                    rd(d, "reaper.ini").replace(KEY, b"[REAPER]\n") == BASE["reaper.ini"]
                    and {k: v for k, v in tree(d).items() if k != "reaper.ini"}
                    == {k: v for k, v in a.items() if k != "reaper.ini"},
                    o,
                )
    for at, word in ((2, "Nothing was changed"), (3, "stopped in the middle")):
        with world(BASE) as d:
            a = tree(d)
            orig = I.users
            k = [0]

            def us(root, procs=None):
                k[0] += 1
                return [4711] if k[0] >= at else []

            I.users = us
            try:
                c, o = run(d, "install")
            finally:
                I.users = orig
            T(
                f"REAPER starts before look {at}",
                c == 2 and word in o and (at == 3 or tree(d) == a and not backups(d)),
                o,
            )
            T("... settings are untouched", all(rd(d, p) == BASE[p] for p in I.SHARED if p in BASE))
            run(d, "uninstall")
            T("... and out", tree(d) == a)
    with world(BASE) as d:
        orig = I.users
        k = [0]

        def us(root, procs=None):
            k[0] += 1
            return [4711] if k[0] >= 4 else []

        I.users = us
        try:
            c, o = run(d, "install")
        finally:
            I.users = orig
        T("REAPER starts during the last writing: warning", "REAPER was started meanwhile" in o, o)
        k[0] = 0
        I.QUIET = 0.5

        def us(root, procs=None):
            k[0] += 1
            return [4711] if k[0] in (1, 2, 4) else []

        I.users = us
        try:
            t = time.time()
            c, o = run(d, "uninstall", "--wait")
            t = time.time() - t
        finally:
            I.users = orig
            I.QUIET = 3
        T(
            "--wait waits for a quiet time",
            c == 0 and "Waiting until" in o and t > 1 and k[0] > 6,
            (o, t, k),
        )
    # 5 interrupted change of the variant, then a REAPER session, then uninstall
    bad = []
    n = 0
    while True:
        with world(BASE) as d:
            run(d, "install")
            write = I.write_file
            rem = os.remove
            k = [0]

            def w(p, b, mode=None):
                if I.BACKUPS not in p:
                    k[0] += 1
                    if k[0] > n:
                        raise KeyboardInterrupt
                write(p, b, mode)

            def rm(p):
                if I.BACKUPS not in p and not p.endswith(I.TMP):
                    k[0] += 1
                    if k[0] > n:
                        raise KeyboardInterrupt
                rem(p)

            I.write_file = w
            os.remove = rm
            try:
                c, o = run(d, "install", "--variant", "dark13")
            finally:
                I.write_file = write
                os.remove = rem
            if c == 0:
                break
            edit(d, "reaper.ini", lambda b: b.replace(b"foo=1", b"foo=2"))
            edit(d, "reaper-kb.ini", lambda b: b + b"KEY 9 201 40555 0\n")
            edit(d, "reaper-menu.ini", lambda b: b + b"\n[Floating toolbar 12]\nitem_0=1 q\n")
            edit(d, "reaper-mouse.ini", lambda b: b + b"[zz]\na=1\n")
            back = n % 2
            if back:
                run(d, "install")
            c, o = run(d, "uninstall")
            k = rd(d, "reaper-kb.ini")
            if (
                c
                or own(d)
                or texts(o)
                or rd(d, "reaper.ini") != BASE["reaper.ini"].replace(b"foo=1", b"foo=2")
                or sorted(x for x in k.split(b"\n") if x)
                != sorted([*BASE["reaper-kb.ini"].split(b"\n")[:-1], b"KEY 9 201 40555 0"])
                or rd(d, I.STARTUP) != BASE[I.STARTUP]
                or b"title=Mine" not in rd(d, "reaper-menu.ini")
            ):
                bad.append((n, own(d), o[-600:]))
        n += 1
    T(f"interrupted change of the variant + session ({n} places)", n > 5 and not bad, bad[:1])

    # 6 file errors
    def fails(n, f, g, words, cmds=("install",), same=True):
        with world(BASE) as d:
            a = tree(d)
            if "uninstall" in cmds:
                run(d, "install")
            b0 = tree(d)
            f(d)
            for cmd in cmds:
                c, o = run(d, cmd)
                T(
                    f"{n}: {cmd} explains",
                    c == 2
                    and all(w in o for w in (words + ("Nothing was changed",) if same else words)),
                    o,
                )
            g(d)
            same and T(f"{n}: nothing was changed", tree(d) == b0)
            c, o = run(d, "install")
            T(f"{n}: works afterwards", c == 0, o)
            run(d, "uninstall")
            T(f"{n}: and out", tree(d) == a)

    ch = lambda p, m: lambda d: os.chmod(os.path.join(d, p), m)
    fails("write-protected folder", ch("", 0o555), ch("", 0o755), ("write-protected",))
    fails(
        "write-protected Scripts",
        ch("Scripts", 0o555),
        ch("Scripts", 0o775),
        ("write-protected", "/Scripts"),
    )
    fails(
        "write-protected Scripts, installed",
        ch("Scripts", 0o555),
        ch("Scripts", 0o775),
        ("write-protected", "/Scripts"),
        ("uninstall",),
    )
    fails(
        "unreadable reaper.ini",
        ch("reaper.ini", 0),
        ch("reaper.ini", 0o666 & ~I.UMASK),
        ("reaper.ini", "access rights"),
    )

    def mk(d):
        os.rename(d + "/Scripts", d + "/S")
        open(d + "/Scripts", "w").close()

    def rm(d):
        os.remove(d + "/Scripts")
        os.rename(d + "/S", d + "/Scripts")

    fails("Scripts is a file", mk, rm, ("/Scripts is a file",))
    fails(
        "backup folder is a file",
        lambda d: open(d + "/" + I.BACKUPS, "w").close(),
        lambda d: os.remove(d + "/" + I.BACKUPS),
        (I.BACKUPS + " is a file",),
    )
    fails(
        "a folder in place of a file",
        lambda d: (
            os.mkdir(d + "/KeyMaps") or os.mkdir(d + "/KeyMaps/ReaPertinoClassic.ReaperKeyMap")
        ),
        lambda d: shutil.rmtree(d + "/KeyMaps"),
        ("is a folder",),
    )
    fails(
        "link to nowhere",
        lambda d: os.symlink("/nowhere/x", d + "/ColorThemes"),
        lambda d: os.remove(d + "/ColorThemes"),
        ("ColorThemes",),
    )
    for cmd in ("install", "uninstall"):
        for n in (0, 3, 60):
            with world(BASE) as d:
                a = tree(d)
                if cmd == "uninstall":
                    run(d, "install")
                k = [0]
                real = open

                class Full:
                    def __init__(s, f):
                        s.f = f

                    def __enter__(s):
                        return s

                    def __exit__(s, *x):
                        s.f.close()

                    def write(s, b):
                        s.f.write(b[: len(b) // 2])
                        raise OSError(28, "No space left on device")

                def op(p, m="r", *x, **kw):
                    f = real(p, m, *x, **kw)
                    if m == "wb":
                        k[0] += 1
                    return Full(f) if m == "wb" and k[0] > n else f

                I.open = op
                try:
                    c, o = run(d, cmd)
                finally:
                    del I.open
                left = [f for p, _, fs in os.walk(d) for f in fs if f.endswith(I.TMP)]
                T(
                    f"disk full at {n}: {cmd} explains",
                    c == 0
                    and cmd == "uninstall"
                    and n == 60
                    or c == 2
                    and d in o
                    and "No space left" in o
                    and "Traceback" not in o
                    and not left,
                    (c, o, left),
                )
                c, o = run(d, "uninstall")
                T(f"disk full at {n}: {cmd}, then out", c == 0 and tree(d) == a, o)
    # 7 what is only in the backup is named
    with world(
        {
            **BASE,
            "reaper.ini": BASE["reaper.ini"].replace(
                b"foo=1", b"foo=1\ntoppane=77\nleftpanewid=300"
            ),
        }
    ) as d:
        run(d, "install")
        edit(
            d,
            "reaper.ini",
            lambda b: b.replace(b"toppane=50\n", b"").replace(
                b"leftpanewid=408", b"leftpanewid=500"
            ),
        )
        edit(d, "reaper-menu.ini", lambda b: b[: b.index(b"[Main toolbar]")] + b"\n".join([]))
        os.remove(d + "/libSwell-user.colortheme")
        edit(
            d,
            "reaper-kb.ini",
            lambda b: setkey(b, "KEY 1 188 40999 0") + b"KEY 9 200 _RSREAPERTINO_STOP 0\n",
        )
        bk = backups(d)[0]
        c, o = run(d, "uninstall")
        i = I.Ini(rd(d, "reaper.ini"))
        T(
            "a missing preference: your old one is back",
            i.get("reaper", "toppane") == "77" and "toppane was missing" in o,
            o,
        )
        T(
            "a changed preference: the old value is named",
            i.get("reaper", "leftpanewid") == "500" and "yours before it: 300" in o,
            o,
        )
        T(
            "a missing toolbar: your old one is back",
            b"title=Mine" in rd(d, "reaper-menu.ini") and "was missing, your old one is back" in o,
            o,
        )
        T(
            "a missing file is back",
            rd(d, "libSwell-user.colortheme") == BASE["libSwell-user.colortheme"],
        )
        T(
            "a key to one of our scripts goes and is named",
            b"RSREAPERTINO" not in rd(d, "reaper-kb.ini") and "its script goes" in o,
            o,
        )
        T(
            "a changed key: the old one is only in the backup",
            b"KEY 1 188 40999 0" in rd(d, "reaper-kb.ini")
            and "older version is only in the backup" in o,
            o,
        )
        T(
            "no advice to delete the backup",
            "you can delete" not in o and "Keep the backup" in o and bk in o,
            o,
        )
        c, o = run(d, "uninstall")
        T("afterwards nothing is installed", c == 0 and "Nothing is installed" in o, o)
    # 8 one line for each entry when it is installed again; older versions stay known
    with world(BASE) as d:
        run(d, "install")
        first = backups(d)[0]
        EDIT = lambda b: b.replace(b"[Main toolbar]\n", b"[Main toolbar]\nitem_99=40044 edited\n")
        edit(d, "reaper-menu.ini", EDIT)
        edit(d, "reaper.ini", lambda b: b.replace(b"leftpanewid=408", b"leftpanewid=500"))
        edit(
            d,
            "reaper-kb.ini",
            lambda b: setkey(b, "KEY 1 188 40999 0") + b"KEY 9 200 _RSREAPERTINO_STOP 0\n",
        )
        c, o = run(d, "install")
        l = texts(o)
        one = lambda w: [x for x in l if w in x]
        T(
            "installed again: one line for each entry",
            len(one("Main toolbar")) == len(one("40999")) == len(one("leftpanewid")) == 1
            and "stays" not in o,
            o,
        )
        T(
            "... with what happens in the end",
            "is replaced" in one("Main toolbar")[0]
            and "is replaced" in one("40999")[0]
            and "uninstall brings it back" in one("leftpanewid")[0]
            and first in one("Main toolbar")[0],
            l,
        )
        T(
            "your own shortcut to one of our scripts stays",
            rd(d, "reaper-kb.ini").count(b"KEY 9 200 _RSREAPERTINO_STOP 0") == 1
            and not one("RSREAPERTINO_STOP"),
            l,
        )
        c, o = run(d, "install")
        T(
            "nothing to say when all is up to date",
            c == 0
            and "up to date" in o
            and not texts(o)
            and rd(d, "reaper-kb.ini").count(b"KEY 9 200 _RSREAPERTINO_STOP 0") == 1,
            o,
        )
        run(d, "install", "--variant", "dark13")
        T(
            "... also in the other variant",
            rd(d, "reaper-kb.ini").count(b"KEY 9 200 _RSREAPERTINO_STOP 0") == 1,
        )
        c, o = run(d, "uninstall")
        T(
            "uninstall brings the changes back",
            b"edited" in rd(d, "reaper-menu.ini")
            and b"leftpanewid=500" in rd(d, "reaper.ini")
            and b"KEY 1 188 40999 0" in rd(d, "reaper-kb.ini")
            and b"RSREAPERTINO" not in rd(d, "reaper-kb.ini"),
            o,
        )
        T(
            "and names the older versions",
            "Main toolbar" in o
            and "Keep the backup" in o
            and first in o
            and "you can delete" not in o,
            o,
        )
    with world(BASE) as d:
        run(d, "install")
        edit(d, "reaper-kb.ini", lambda b: setkey(b, "KEY 1 188 _RSREAPERTINO_STOP 0"))
        c, o = run(d, "install")
        l = [x for x in texts(o) if "_RSREAPERTINO_STOP" in x]
        T(
            "one of our keys put on another script of ours: replaced",
            len(l) == 1 and l[0].endswith("is replaced"),
            o,
        )
    # 9 the backup is private
    with world(BASE) as d:
        os.chmod(d + "/reaper.ini", 0o600)
        os.chmod(d + "/reaper-kb.ini", 0o640)
        run(d, "install")
        b = backups(d)[0]
        m = lambda p: os.stat(p).st_mode & 0o777
        T(
            "backup folders are private",
            m(os.path.dirname(b)) == m(b) == 0o700 and m(b + "/manifest.json") == 0o600,
        )
        T(
            "copies keep their access rights",
            m(b + "/before/reaper.ini") == 0o600 and m(b + "/before/reaper-kb.ini") == 0o640,
        )
        T(
            "installed files are readable",
            m(d + "/Scripts/ReaPertino/reapertino_core.lua") == 0o666 & ~I.UMASK,
        )
        os.remove(d + "/reaper-kb.ini")
        run(d, "uninstall")
        T("a file that comes back has its access rights", m(d + "/reaper-kb.ini") == 0o640)
    # 10
    with world(BASE) as d, world({}) as e:
        os.remove(d + "/reaper-mouse.ini")
        os.symlink(e + "/later.ini", d + "/reaper-mouse.ini")
        c, o = run(d, "install")
        T(
            "a link whose file does not exist yet",
            c == 0 and os.path.exists(e + "/later.ini") and os.path.islink(d + "/reaper-mouse.ini"),
            o,
        )
        run(d, "uninstall")
        T(
            "... is there again as before",
            os.path.islink(d + "/reaper-mouse.ini") and not os.listdir(e),
        )
        os.remove(d + "/reaper-mouse.ini")
        os.symlink(e + "/no/later.ini", d + "/reaper-mouse.ini")
        c, o = run(d, "install")
        T(
            "a link into a missing folder is refused",
            c == 2 and "is a link to" in o and not os.listdir(e),
            o,
        )
    with world({"x.txt": b"x"}) as d:
        c, o = run(d, "install")
        T(
            "not a REAPER folder",
            c == 2 and "no reaper.ini" in o and "--resource" in o and os.listdir(d) == ["x.txt"],
            o,
        )
        c, o = run(d, "status")
        T("... status says so", "no reaper.ini" in o, o)
    with world(BASE) as d:
        orig = I.users
        I.users = lambda *a: [4711]
        try:
            a = tree(d)
            c, o = run(d, "install", "--dry-run")
            T(
                "dry run names the backup folder and the running REAPER",
                c == 0
                and d + "/" + I.BACKUPS in o
                and "4711" in o
                and "would stop" in o
                and not os.path.exists(d + "/" + I.BACKUPS),
                o,
            )
            c, o = run(d, "install", "--dry-run", "--wait")
            T("... and that --wait would wait", "would wait" in o, o)
        finally:
            I.users = orig
        run(d, "install")
        open(d + "/reaper-kb.ini" + I.TMP, "w").close()
        open(backups(d)[0] + "/before/x" + I.TMP, "w").close()
        os.mkdir(d + "/" + I.BACKUPS + "/2020-01-01_000000")
        run(d, "uninstall")
        T(
            "leftovers of interrupted runs go",
            tree(d) == a
            and len(backups(d)) == 1
            and not os.path.exists(backups(d)[0] + "/before/x" + I.TMP),
        )
    U = lambda root, *a: bool(
        I.users(root, [(1, ["reaper", *a], "/tmp", "/opt/REAPER", "/home/u", "")])
    )
    T(
        "running: -cfgfile with a bare name",
        U("/home/u/.config/REAPER", "-cfgfile", "foo.ini") and not U("/tmp", "-cfgfile", "foo.ini"),
    )
    return rep.end()


def test_startup():
    """real REAPER: the start file of the user survives an error in our helper and may end with any return"""
    rep = Report("installer startup")
    T = rep.check
    r = lab(sws=True)
    d = r.dir
    run(d, "install")
    with r:
        st = lambda: r.lua('return reaper.GetExtState("ReaPertinoLive","ControlBarState")')
        a = wait(st)
        r.close_about()
        for i in range(4):
            r.lua(
                f'reaper.Main_OnCommand(reaper.AddRemoveReaScript(true,0,reaper.GetResourcePath().."/Scripts/ReaPertino/{I.HELPER}",true),0)'
            )
            time.sleep(0.5)
            b = st()
            T(
                f"the helper started again by hand, {i + 1}. time: no question, new copy runs",
                "ReaScript" not in r.windows() and b != a,
                (r.windows(), a, b),
            )
            a = b
        P = 'local n for i=0,499 do local x,_,v=reaper.ThemeLayout_GetParameter(i) if x=="lgMixer" then n=v end end return tostring(n)'
        x = r.lua(P)
        r.lua("reaper.Main_OnCommand(40078,0)")
        T("... and still works", wait(lambda: r.lua(P) != x), x)
    # the captions of the position follow the width of the bar number
    r = lab(1, sws=True)
    d = r.dir
    run(d, "install", "--variant", "dark13")
    with r:
        r.close_about()
        st = lambda: r.lua(
            'return reaper.IsProjectDirty(0).." "..reaper.GetProjectStateChangeCount(0).." "..tostring(reaper.Undo_CanUndo2(0))'
        )
        a = st()
        for bar, w in ((1, 1), (7, 1), (23, 2), (105, 3), (9, 1), (1234, 4)):
            r.lua(f"reaper.SetEditCurPos(reaper.TimeMap2_beatsToTime(0,0,{bar - 1}),false,false)")
            T(
                f"bar {bar}: {w} digits",
                wait(lambda: r.lua(P.replace("lgMixer", "lgBarDigits")) == str(w)),
                r.lua(P.replace("lgMixer", "lgBarDigits")),
            )
        T(
            "the helper leaves the project alone: no change, no undo step",
            st() == a == "0 1 nil",
            (a, st()),
        )
        # "Automation": menu entry, button and key A run the same script, and the helper keeps its state
        A = 'local id=reaper.NamedCommandLookup("_RSREAPERTINO_AUTOMATION_VIEW") '
        on = lambda: r.lua(A + "return tostring(reaper.GetToggleCommandState(id))")
        see = lambda: r.lua(
            'local n=0 for i=0,reaper.CountTrackEnvelopes(reaper.GetTrack(0,0))-1 do local _,v=reaper.GetSetEnvelopeInfo_String(reaper.GetTrackEnvelope(reaper.GetTrack(0,0),i),"VISIBLE","",false) n=n+tonumber(v) end return tostring(n)'
        )
        r.lua(
            "reaper.InsertTrackAtIndex(0,true) reaper.SetOnlyTrackSelected(reaper.GetTrack(0,0)) reaper.TrackList_AdjustWindows(false)"
        )
        T("automation: off at first", wait(lambda: on() == "0"), on())
        for want in "101":
            r.lua(A + "reaper.Main_OnCommand(id,0)")
            T(
                f"automation: lanes and check mark {want}",
                wait(lambda: on() == want) and see() == want,
                (on(), see()),
            )
        r.lua("reaper.Main_OnCommand(41150,0)")
        T(
            "automation: hidden by another command, the mark follows",
            wait(lambda: on() == "0") and see() == "0",
            (on(), see()),
        )
        r.lua(A + "reaper.Main_OnCommand(id,0)")
        wait(lambda: on() == "1")
        r.lua("reaper.Main_OnCommand(40859,0)")
        T("automation: a new project tab has its own state", wait(lambda: on() == "0"), on())
    for n, late in (("error in the helper after the start", True), ("error at once", False)):
        r = lab(sws=True)
        d = r.dir
        edit(d, I.STARTUP, lambda b: b.rstrip(b"\n") + b"\ndo end\n  return 1")
        c, o = run(d, "install")
        T("install", c == 0, o)
        H = f"Scripts/ReaPertino/{I.HELPER}"
        edit(
            d,
            H,
            lambda b: (
                b.replace(
                    b"  local now = r.time_precise()\n",
                    b'  N = (N or 0) + 1; r.SetExtState("ReaPertinoTest", "N", N, false); if N == 40 or N >= 60 then error("test") end\n  local now = r.time_precise()\n',
                    1,
                )
                if late
                else b'error("test")'
            ),
        )
        T("the helper is prepared", b'"test"' in rd(d, H))
        with r:
            if late:
                N = lambda: int(r.lua('return reaper.GetExtState("ReaPertinoTest","N")') or 0)
                T(n + ": one error, the helper goes on", bool(wait(lambda: N() >= 60, 15)), N())
                wait(lambda: N() >= 79, 15)
                time.sleep(1)
                T(n + ": an error every time, it stops after 20", N() == 79, N())
            T(n + ": the other scripts of the start file go on", r.lua('return "alive"') == "alive")
            T(n + ": no message window", "rror" not in str(r.windows()), r.windows())
    return rep.end()


SETS = {
    "everything": "",
    "look and panels": "--panels --no-keys --no-mouse --no-menus --no-prefs",
    "only the look": "--no-panels --no-prefs",
    "look and behaviour": "--no-panels --prefs",
    "keys": "--keys --no-mouse --no-menus --no-prefs",
    "mouse": "--no-keys --mouse --no-menus --no-prefs",
    "menus": "--no-keys --no-mouse --menus --no-prefs",
    "no keys": "--no-keys --mouse --menus --prefs",
}
FULL = "--panels --keys --mouse --menus --prefs --startup"


def thumb_of(d):
    """which thumb the installed theme shows: "behind" or "across" (see THUMB in install.py), or "mixed" when not all scales have the same"""
    folder = os.path.join(d, "ColorThemes")
    themes = [name for name in os.listdir(folder) if name.endswith("ThemeZip")]
    found = set()
    with zipfile.ZipFile(os.path.join(folder, themes[0])) as theme:
        for name in theme.namelist():
            if name.endswith(I.THUMB):
                across = theme.read(name.replace(I.THUMB, I.THUMB_ACROSS))
                found.add("across" if theme.read(name) == across else "behind")
    return found.pop() if len(found) == 1 else "mixed"


def check_level(T):
    """--level and --no-level: the script that tells the levels, and the thumb that fits"""

    def check(d, what, level, script, thumb):
        chosen = I.options(I.active(d))["level"]
        there = os.path.exists(os.path.join(d, I.SCRIPTS, I.LEVEL_SCRIPT))
        found = (chosen, there, thumb_of(d))
        T(f"level: {what}", found == (level, script, thumb), found)

    with world(BASE) as d:
        run(d, "install")
        check(d, "behind the thumb at first", True, True, "behind")
        run(d, "install", "--no-level")
        check(d, "--no-level takes REAPER's meters", False, False, "across")
        run(d, "install")
        check(d, "... also after installing again", False, False, "across")
        run(d, "install", "--level")
        check(d, "--level draws it behind the thumb", True, True, "behind")
        run(d, "install", "--no-startup")
        check(d, "without the helper REAPER's meters show", True, True, "across")
        run(d, "install", "--startup")
        check(d, "... and with it ours", True, True, "behind")
        run(d, "install", "--no-panels")
        check(d, "without the scripts REAPER's meters show", False, False, "across")
        run(d, "install", "--level")
        check(d, "--level brings the scripts along", True, True, "behind")
        q = I.options(I.active(d))
        T("level: ... and the helper", q["panels"] and q["startup"] and not q["keys"], q)
    # the records of 1.0.7 and older do not have it
    older = {"variant": "dark13", "files": [], "options": {"panels": True}}
    T("level: an update draws it behind the thumb", I.options(older)["level"])
    older["options"]["panels"] = False
    T("level: ... but not without the scripts", not I.options(older)["level"])


def test_parts(share="1/1"):
    """the parts can be chosen, and every way from one choice to another ends as if it had been the first"""
    i, n = map(int, share.split("/"))
    rep = Report("installer parts " + share)
    T = rep.check
    say = lambda s: (SETS[s] or FULL).split()
    fresh = {}

    def at(d):
        return {
            k: (
                (v[0].replace(os.path.realpath(d).encode(), b"@"), *v[1:])
                if isinstance(v, tuple)
                else v
            )
            for k, v in tree(d).items()
        }

    for s in SETS:
        with world(BASE) as d:
            a = tree(d)
            c, o = run(d, "install", "--variant", "dark13", *say(s))
            T(f"{s}: installs", c == 0 and "skipped" not in o, o)
            fresh[s] = at(d)
            if i > 1:
                continue
            t = fresh[s]
            on = lambda x: I.options(I.active(d))[x]
            sc = any(k.startswith("Scripts/ReaPertino/") for k in t)
            kb = rd(d, "reaper-kb.ini").decode()
            T(
                f"{s}: scripts only with panels",
                sc == on("panels") == (s not in ("only the look", "look and behaviour"))
                and (I.BEGIN in rd(d, "Scripts/__startup.lua").decode()) == sc,
                (sc, on("panels")),
            )
            mixerflag = I.Ini(rd(d, "reaper.ini")).get("reaper", "mixerflag")
            T(
                f"{s}: empty slots in the mixer only with the scripts that show names there",
                mixerflag == ("66" if sc else "2"),
                mixerflag,
            )
            T(
                f"{s}: keys",
                ("_MYSCRIPT" in kb) != on("keys") and (on("keys") or "KEY 1 188 40044 0" in kb),
            )
            T(f"{s}: menus", (rd(d, "reaper-menu.ini") == BASE["reaper-menu.ini"]) != on("menus"))
            T(f"{s}: mouse", (rd(d, "reaper-mouse.ini") == BASE["reaper-mouse.ini"]) != on("mouse"))
            if not on("panels"):
                T(
                    f"{s}: nothing names our scripts",
                    not any(
                        b"_RSREAPERTINO" in rd(d, k)
                        for k in (
                            "reaper-kb.ini",
                            "reaper-menu.ini",
                            "reaper-mouse.ini",
                            "Scripts/__startup.lua",
                        )
                    ),
                )
            z = zipfile.ZipFile(d + "/ColorThemes/ReaPertinoDark13.ReaperThemeZip")
            T(
                f"{s}: the right theme",
                (b"_RSREAPERTINO" in z.read("ReaPertinoDark13/rtconfig.txt")) == on("panels"),
            )
            x = I.Ini(rd(d, "reaper.ini"))
            T(
                f"{s}: preferences",
                (x.get("reaper", "undomask") == "0") == on("prefs")
                and x.get("reaper", "tinttcp") == "1832"
                and (x.get("reaper", "dockermode1") == "1") == on("panels"),
            )
            c, o = run(d, "install")
            T(
                f"{s}: again without a word keeps the choice",
                c == 0 and "up to date" in o and at(d) == t,
                o,
            )
            c, o = run(d, "status")
            T(f"{s}: status", c == 0 and "All parts are in place" in o, o)
            c, o = run(d, "uninstall")
            T(f"{s}: uninstall gives every byte back", tree(d) == a, o)
    ways = [(x, y) for x in SETS for y in SETS if x != y][i - 1 :: n]
    for x, y in ways:
        with world(BASE) as d:
            a = tree(d)
            run(d, "install", "--variant", "dark13", *say(x))
            c, o = run(d, "install", *say(y))
            b = at(d)
            T(
                f"{x} -> {y}: as if it had been the first",
                c == 0 and b == fresh[y],
                [k for k in b.keys() | fresh[y].keys() if b.get(k) != fresh[y].get(k)][:6] or o,
            )
            c, o = run(d, "uninstall")
            T(
                f"{x} -> {y}: and back",
                c == 0 and tree(d) == a,
                [k for k in a.keys() | tree(d).keys() if a.get(k) != tree(d).get(k)][:6],
            )
    if i == 1:
        with world(BASE) as d:
            run(d, "install", *say("only the look"))
            c, o = run(d, "install", "--keys")
            q = I.options(I.active(d))
            T(
                "--keys alone brings the scripts along",
                q["panels"] and q["keys"] and q["startup"] and not q["mouse"] and not q["menus"],
                q,
            )
            run(d, "install", "--no-panels")
            q = I.options(I.active(d))
            T(
                "--no-panels takes everything along that needs them",
                not any(q[k] for k in ("panels", *I.SCRIPTED)),
                q,
            )
            c, o = run(d, "install", "--no-panels", "--keys")
            T("both at once: it says why not", c == 2 and "needs the scripts" in o, o)
        check_level(T)
        keys = [k for k, *_ in I.PREFS]
        T(
            "every group names real preferences, none twice",
            all(k in keys for l in I.GROUPS.values() for k in l)
            and len(sum(I.GROUPS.values(), [])) == len(set(sum(I.GROUPS.values(), []))),
        )
    return rep.end()


def test_logic():
    """the keys of Logic 11.2 or 12.3 for the classic variant"""
    rep = Report("installer Logic versions")
    T = rep.check
    fresh = {}
    own = b"KEY 57 8 40044 0\nKEY 29 8 40001 0\n"  # keys of the user: one that only 11.2 takes, one that only 12.3 takes
    W = {**BASE, "reaper-kb.ini": BASE["reaper-kb.ini"] + own}
    KEYS = (
        "KEY 25 90 ",
        "KEY 57 90 ",
        "KEY 25 32808 ",
        "KEY 57 32808 ",
        "KEY 25 8 ",
        "KEY 29 8 ",
        "KEY 57 8 ",
    )

    def at(d):
        return {
            k: (
                (v[0].replace(os.path.realpath(d).encode(), b"@"), *v[1:])
                if isinstance(v, tuple)
                else v
            )
            for k, v in tree(d).items()
        }

    def keys(d):
        return {
            k.strip(): x.split()[3]
            for x in rd(d, "reaper-kb.ini").decode().split("\n")
            for k in KEYS
            if x.startswith(k) and x.split()[4] == "0"
        }

    Z, R, A = (
        "_RSREAPERTINO_TRACK_ZOOM_TOGGLE",
        "_RSREAPERTINO_TRACK_ZOOM_RESET",
        "_RSREAPERTINO_TRACK_ZOOM_RESET_ALL",
    )
    WANT = {
        "11.2": {
            "KEY 25 90": "40072",
            "KEY 57 90": Z,
            "KEY 57 32808": "41325",
            "KEY 57 8": R,
            "KEY 29 8": "40001",
        },
        "12.3": {
            "KEY 25 90": Z,
            "KEY 57 90": "40072",
            "KEY 25 32808": "41325",
            "KEY 25 8": R,
            "KEY 29 8": A,
            "KEY 57 8": "40044",
        },
    }
    S = {
        "11.2": "--variant classic --keys --logic 11.2",
        "12.3": "--variant classic --keys --logic 12.3",
        "no keys": "--variant classic --no-keys",
        "dark13": "--variant dark13 --keys",
    }
    for s, o_ in S.items():
        with world(W) as d:
            a = tree(d)
            c, o = run(d, "install", *o_.split())
            fresh[s] = at(d)
            T(f"{s}: installs", c == 0 and "skipped" not in o, o)
            T(f"{s}: it says whose keys come", (f"keys of Logic {s}" in o) == (s in WANT), o)
            if s in WANT:
                T(f"{s}: the keys that differ", keys(d) == WANT[s], keys(d))
            T(
                f"{s}: one key map, under the name of the look",
                os.listdir(d + "/KeyMaps")
                == (
                    []
                    if s == "no keys"
                    else [
                        ("ReaPertinoDark13" if s == "dark13" else "ReaPertinoClassic")
                        + ".ReaperKeyMap"
                    ]
                )
                if os.path.isdir(d + "/KeyMaps")
                else s == "no keys",
            )
            c, o = run(d, "install")
            T(
                f"{s}: again without a word keeps the choice",
                c == 0 and "up to date" in o and at(d) == fresh[s],
                o,
            )
            c, o = run(d, "status")
            T(
                f"{s}: status",
                c == 0
                and "All parts are in place" in o
                and (f"keys of Logic {s}" in o) == (s in WANT),
                o,
            )
            c, o = run(d, "uninstall")
            T(f"{s}: every byte back", tree(d) == a, o)
    for x in S:
        for y in S:
            if x == y:
                continue
            with world(W) as d:
                a = tree(d)
                run(d, "install", *S[x].split())
                c, o = run(d, "install", *S[y].split())
                b = at(d)
                T(
                    f"{x} -> {y}: as if it had been the first",
                    c == 0 and b == fresh[y],
                    [k for k in b.keys() | fresh[y].keys() if b.get(k) != fresh[y].get(k)][:6] or o,
                )
                c, o = run(d, "uninstall")
                T(f"{x} -> {y}: and back", c == 0 and tree(d) == a, o)
    with world(W) as d:
        a = tree(d)
        run(d, "install")
        T(
            "the first time without a word: 11.2",
            at(d) == fresh["11.2"] and I.options(I.active(d))["logic"] == "11.2",
        )
        c, o = run(d, "install", "--logic", "12.3")
        T("--logic alone is enough", c == 0 and at(d) == fresh["12.3"], o)
        run(d, "install", "--variant", "dark13")
        run(d, "install", "--variant", "classic")
        T("it is remembered while the other look is there", at(d) == fresh["12.3"])
        run(d, "install", "--no-keys")
        run(d, "install", "--keys")
        T("... and while the keys are left out", at(d) == fresh["12.3"])
        t = tree(d)
        for x, w in (
            (("--variant", "dark13", "--logic", "12.3"), "belongs to the classic variant"),
            (("--no-keys", "--logic", "11.2"), "Add --keys"),
        ):
            c, o = run(d, "install", *x)
            T(
                " ".join(x) + ": it says why not",
                c == 2 and w in o and "Nothing was changed" in o and tree(d) == t,
                o,
            )
        m = I.active(d)
        m["options"].pop("logic")
        I.save(m)
        T(
            "a record without it, from an older version, means 11.2",
            I.options(I.active(d))["logic"] == "11.2",
        )
        m["options"]["logic"] = "9.9"
        I.save(m)
        T("... and so does one that nobody knows", I.options(I.active(d))["logic"] == "11.2")
        run(d, "uninstall")
        T("and out", tree(d) == a)
    for s in WANT:
        for there in (True, False):
            with world(W) as d:
                run(d, "install", *S[s].split())
                shutil.rmtree(d + "/" + I.BACKUPS)
                if not there:
                    os.remove(d + "/KeyMaps/ReaPertinoClassic.ReaperKeyMap")
                c, o = run(d, "uninstall", "--without-backup")
                k = rd(d, "reaper-kb.ini").decode()
                T(
                    f"{s}: --without-backup finds its keys"
                    + ("" if there else ", also without the file of the key map"),
                    c == 0
                    and "RSREAPERTINO" not in k
                    and not [x for x in keys(d).values() if x in ("40072", "41325")]
                    and "DISABLED" not in k
                    and "_MYSCRIPT" not in k,
                    (o, k[-400:]),
                )
    return rep.end()


@contextlib.contextmanager
def old_version():
    """gives a function like run() for the first version of this project: one set of icons, one toolbar file, three preferences less. It is put
    together from the files of today and tests/old; with REAPERTINO_OLD_VERSION=<folder> that folder's own install.py and files are used"""
    real = os.environ.get("REAPERTINO_OLD_VERSION")
    if real:
        import importlib.util

        s = importlib.util.spec_from_file_location("old_install", real + "/install.py")
        O = importlib.util.module_from_spec(s)
        s.loader.exec_module(O)

        def go(d, *a):
            assert os.path.realpath(d).startswith(tempfile.gettempdir() + "/")
            o = io.StringIO()
            with contextlib.redirect_stdout(o), contextlib.redirect_stderr(o):
                c = O.main([*a, "--resource", d])
            return c, o.getvalue()

        yield go
        return
    with world({}) as p:
        os.makedirs(p + "/dist")
        for x in ("scripts", "menus", "dist/ColorThemes", "dist/KeyMaps"):
            os.symlink(f"{ROOT}/{x}", f"{p}/{x}")
        for v in I.VARIANTS:
            open(f"{p}/dist/libSwell-{v}.colortheme", "wb").write(
                rd(ROOT, f"dist/libSwell-{v}.colortheme").replace(
                    b"face Inter\ndefault_font_size 12",
                    b"face Liberation Sans\ndefault_font_size 13",
                )
            )
        shutil.copytree(
            ROOT + "/dist/toolbar_icons",
            p + "/dist/toolbar_icons",
            ignore=shutil.ignore_patterns("reapertino_indent*"),
        )
        shutil.copy(ROOT + "/tests/old/reaper-menu-1.ini", p + "/dist/reaper-menu.ini")
        was = I.HERE, I.PREFS, I.ICONS, I.MENUS

        def go(d, *a):
            I.HERE, I.PREFS, I.ICONS, I.MENUS = (
                p,
                [x for x in was[1] if x[0] not in ("help", "rulerlayout", "midivu")],
                dict.fromkeys(was[2], "dist/toolbar_icons"),
                dict.fromkeys(was[3], "dist/reaper-menu.ini"),
            )
            try:
                return run(d, *a)
            finally:
                I.HERE, I.PREFS, I.ICONS, I.MENUS = was

        yield go


# the scripts that are there without keys too
ICONS3 = {
    b"RSREAPERTINO_" + x
    for x in b"""ALTERNATIVES_CLICK ALTERNATIVES_MENU ALTERNATIVE_DELETE ALTERNATIVE_DELETE_INACTIVE ALTERNATIVE_DUPLICATE ALTERNATIVE_NEW ALTERNATIVE_NEXT ALTERNATIVE_PREV ALTERNATIVE_RENAME ALTERNATIVE_RENAME_BY_REGION ALTERNATIVE_SHOW AUTOMATION_VIEW FREEZE_CLICK FREEZE_OFF FREEZE_ON FOLLOW_STACKS ICONS_BY_NAME ICONS_CHOOSE ICONS_SELECTED INSPECTOR FORWARD LCD_DIVISIONS LCD_KEY LIBRARY LISTS LISTS_TEMPO LISTS_MARKER LOOPS LIVE_LOOPS NEW_TRACKS BOUNCE_REGIONS TRANSFORM SAMPLER_TRACK DRUM_REPLACE SMART STEPS FLEX SLOT_INSTRUMENT SLOT_MIDI MARKER_LIST MENU_DRAG MENU_EDIT MENU_FUNCTIONS MENU_LCD MENU_SNAP MENU_TEMPO MENU_VIEW PLAY_ONLY PROJECT_BAY RECORD REPLACE REWIND STOP TIMEBASE_BEATS TIMEBASE_TIME TOOL_POINTER TUNER WAVEFORM_ZOOM""".split()
}


def test_upgrade():
    """an installation of the first version is there, then this version is installed over it"""
    rep = Report("installer upgrade")
    T = rep.check
    V = list(I.VARIANTS)
    own = dict(BASE)
    own["reaper.ini"] = own["reaper.ini"].replace(b"foo=1\n", b"foo=1\nhelp=2\nrulerlayout=5\n")
    get = lambda d, k: I.Ini(rd(d, "reaper.ini")).get("reaper", k)
    icons = lambda d, v: [
        f
        for f in (
            os.path.relpath(os.path.join(p, x), ROOT + "/" + I.ICONS[v])
            for p, _, fs in os.walk(ROOT + "/" + I.ICONS[v])
            for x in fs
        )
        if not os.path.exists(f"{d}/Data/toolbar_icons/{f}")
        or rd(d, "Data/toolbar_icons/" + f) != rd(ROOT, f"{I.ICONS[v]}/{f}")
    ]
    with old_version() as old:
        for name, w in (
            ("own values", own),
            ("no values", BASE),
            ("CRLF", WORLDS["CRLF"]),
            ("nearly empty", WORLDS["nearly empty"]),
        ):
            for a in V:
                for b in V:
                    if w is not own and (a, b) != ("dark13", "dark13"):
                        continue
                    n = f"{name}, {a} -> {b}"
                    with world(w) as d, world(w) as e:
                        base = tree(d)
                        c, o = old(d, "install", "--variant", a)
                        T(
                            n + ": the old version is in",
                            c == 0
                            and get(d, "help") == I.Ini(w["reaper.ini"]).get("reaper", "help")
                            and not os.path.exists(
                                d + "/Data/toolbar_icons/reapertino_indent_main.png"
                            )
                            and b"_RSREAPERTINO" not in rd(d, "reaper-menu.ini"),
                            o,
                        )
                        was = tree(d)
                        c, o = run(d, "install", "--variant", b, "--dry-run")
                        T(
                            n + ": dry run changes nothing",
                            c == 0
                            and tree(d) == was
                            and "reaper-menu.ini" in o
                            and "reaper.ini" in o,
                            o,
                        )
                        c, o = run(d, "install", "--variant", b)
                        T(n + ": install over it", c == 0 and "Skipped" not in o, o)
                        T(
                            n + ": the new preferences",
                            get(d, "help") == "65536"
                            and get(d, "rulerlayout")
                            == ("133413" if name == "own values" else "133408")
                            and get(d, "midivu") == "3",
                            (get(d, "help"), get(d, "rulerlayout")),
                        )
                        T(n + ": the icons of this look", not icons(d, b), icons(d, b)[:3])
                        T(
                            n + ": the new menus",
                            b"_RSREAPERTINO_CUT Cut" in rd(d, "reaper-menu.ini")
                            and rd(d, "reaper-menu.ini").count(b"[Main toolbar]") == 1,
                        )
                        run(e, "install", "--variant", b)
                        x, y = tree(d), tree(e)
                        x["reaper.ini"] = x["reaper.ini"][0].replace(d.encode(), b"")
                        y["reaper.ini"] = y["reaper.ini"][0].replace(e.encode(), b"")
                        T(
                            n + ": the same as a fresh installation",
                            x == y,
                            [k for k in {*x, *y} if x.get(k) != y.get(k)][:5],
                        )
                        c, o = run(d, "status")
                        T(n + ": status", c == 0 and "All parts are in place" in o, o)
                        c, o = run(d, "install", "--variant", b)
                        T(n + ": again changes nothing", c == 0 and "up to date" in o, o)
                        c, o = run(d, "uninstall")
                        T(
                            n + ": uninstall gives every byte back",
                            c == 0 and tree(d) == base,
                            [k for k in {*base, *tree(d)} if base.get(k) != tree(d).get(k)],
                        )
        # no keys: menus without our scripts, and back
        with world(own) as d:
            base = tree(d)
            old(d, "install", "--no-keys", "--variant", "dark13")
            run(d, "install", "--no-keys", "--variant", "dark13")
            m = rd(d, "reaper-menu.ini")
            T(
                "without keys: only scripts that are there in a menu",
                {b"RSREAPERTINO_ICONS_CHOOSE", b"RSREAPERTINO_INSPECTOR"}
                <= set(re.findall(rb"RSREAPERTINO_\w+", m))
                <= ICONS3
                and b" Cut\n" in m
                and set(re.findall(rb"RSREAPERTINO_\w+", rd(d, "reaper-kb.ini")))
                == ICONS3 | {v[1:].encode() for *_, v, _ in I.mouse() if v[0] == "_"}
                and b"Main edit" not in m,
            )
            run(d, "install", "--keys")
            T(
                "... with keys: the scripts",
                b"RSREAPERTINO_CUT" in rd(d, "reaper-menu.ini")
                and b"RSREAPERTINO_CUT" in rd(d, "reaper-kb.ini"),
            )
            run(d, "install", "--no-keys", "--variant", "dark13")
            T("... and without again", rd(d, "reaper-menu.ini") == m)
            run(d, "uninstall")
            T("... and out", tree(d) == base)
        # changes between the two versions and after them
        with world(own) as d:
            old(d, "install", "--variant", "dark13")
            edit(
                d,
                "reaper.ini",
                lambda b: (
                    b.replace(b"help=2", b"help=1")
                    .replace(b"rulerlayout=5", b"rulerlayout=4")
                    .replace(b"leftpanewid=408", b"leftpanewid=500")
                ),
            )
            c, o = run(d, "install", "--variant", "dark13")
            T("a change between the versions is named", "leftpanewid=500" in o, o)
            edit(d, "reaper.ini", lambda b: b.replace(b"rulerlayout=133412", b"rulerlayout=133414"))
            c, o = run(d, "uninstall")
            T(
                "changes between and after the versions stay",
                (get(d, "help"), get(d, "rulerlayout"), get(d, "foo")) == ("1", "6", "1"),
                (get(d, "help"), get(d, "rulerlayout"), o),
            )
        with world(own) as d:
            run(d, "install")
            edit(d, "reaper.ini", lambda b: b.replace(b"help=65536", b"help=3"))
            c, o = run(d, "uninstall")
            T(
                "the status text, switched on again by hand, stays",
                get(d, "help") == "3" and "yours before it: 2" in o,
                o,
            )
        # the record is lost, and the toolbars are those of the old version
        for v in V:
            with world(BASE) as d:
                old(d, "install", "--variant", v)
                shutil.rmtree(d + "/" + I.BACKUPS)
                c, o = run(d, "uninstall", "--without-backup")
                t = tree(d)
                l = [
                    k
                    for k, x in t.items()
                    if OURS.search(k)
                    or x
                    and (OURS.search(x[0].decode("latin-1")) or b"Heal splits" in x[0])
                ]
                T(
                    f"{v}: --without-backup takes out the old version too",
                    c == 0 and not l and b"Floating toolbar 9" in rd(d, "reaper-menu.ini"),
                    (l, o),
                )
        with world(BASE) as d:
            run(d, "install")
            shutil.rmtree(d + "/" + I.BACKUPS)
            edit(
                d,
                "reaper-menu.ini",
                lambda b: b.replace(b"[Main toolbar]\n", b"[Main toolbar]\nitem_99=40044 mine\n"),
            )
            c, o = run(d, "uninstall", "--without-backup")
            m = rd(d, "reaper-menu.ini")
            T(
                "... a toolbar of yours stays and is named",
                b"40044 mine" in m and m.count(b"[") == 3 and 'toolbar "Main toolbar"' in o,
                (m, o),
            )
        with world(own) as d, world(own) as e:  # interrupted at many places
            base = tree(d)
            write = I.write_file
            run(e, "install", "--variant", "dark13")
            bad = []
            n = 0
            places = 0

            class Cut(BaseException):
                pass

            while True:
                old(d, "install", "--variant", "dark13")
                k = [0]

                def w(p, b, mode=None):
                    k[0] += 1
                    if k[0] > n:
                        raise Cut
                    write(p, b, mode)

                I.write_file = w
                try:
                    run(d, "install", "--variant", "dark13")
                    break
                except Cut:
                    pass
                finally:
                    I.write_file = write
                places += 1
                if n % 2:
                    c, o = run(d, "install", "--variant", "dark13")
                    x, y = tree(d), tree(e)
                    bad += [("again", n, o)] * (
                        c
                        or {k: v for k, v in x.items() if k != "reaper.ini"}
                        != {k: v for k, v in y.items() if k != "reaper.ini"}
                    )
                c, o = run(d, "uninstall")
                bad += [("out", n, o)] * (c or tree(d) != base)
                n += 1 if n < 20 else 9
            run(d, "uninstall")
            T(
                f"interrupted at {places} places",
                places > 15 and not bad and tree(d) == base,
                bad[:2],
            )
    return rep.end()


@contextlib.contextmanager
def before_the_name():
    """gives a function like run() for the version before the project had its name: its own installer (tests/old/install-logic.py), and the files of today
    with the names of that time. With REAPERTINO_BEFORE=<folder> all files come from that folder"""
    import importlib.util

    def back(t):
        for a, b in (
            ("RSREAPERTINO", "RSLOGIC"),
            ("reapertino_", "logic_"),
            ('"ReaPertino/', '"Logic Pro/'),
            ("Scripts/ReaPertino", "Scripts/Logic Pro"),
            ("Data/ReaPertino", "Data/LogicLibrary"),
            ("ReaPertino: ", "Logic: "),
            ("ReaPertino for REAPER", "Logic look for REAPER"),
            ("track_icons/ReaPertino", "track_icons/Logic"),
            ("ReaPertinoClassic", "LogicClassic"),
            ("ReaPertinoDark13", "LogicDark13"),
            ("ReaPertinoLive", "LogicTheme"),
            ('"ReaPertino"', '"LogicKeys"'),
        ):
            t = t.replace(a, b)
        return t

    with world({}) as p:
        real = os.environ.get("REAPERTINO_BEFORE")
        if real:
            p = real
        else:
            for top in ("scripts", "menus", "dist"):
                for q, _, fs in os.walk(f"{ROOT}/{top}"):
                    for f in fs:
                        if "__pycache__" in q or f.endswith(".py"):
                            continue
                        rel = back(os.path.relpath(os.path.join(q, f), ROOT))
                        b = rd(q, f)
                        os.makedirs(os.path.dirname(f"{p}/{rel}"), exist_ok=True)
                        open(f"{p}/{rel}", "wb").write(
                            b if f.endswith((".png", "Zip", ".zip")) else back(b.decode()).encode()
                        )
            shutil.copy(ROOT + "/tests/old/install-logic.py", p + "/install.py")
            # its installer reads the mouse settings from this file, one line for each
            core = p + "/scripts/logic_core.lua"
            lines = [f'  {{"{c}", {key[3:]}, "{v}"}},' for c, key, v, _ in I.mouse()]
            table = "\n".join(["local MOUSE = {", *lines, "}", ""]).encode()
            code = rd(p, "scripts/logic_core.lua")
            open(core, "wb").write(table + code)
            # the menus of that time, those of today have more in them
            for f in ("reaper-menu", "reaper-menu-nokeys"):
                open(f"{p}/dist/{f}.ini", "wb").write(
                    back(rd(ROOT, f"tests/old/{f}-1.0.ini").decode()).encode()
                )
        s = importlib.util.spec_from_file_location("install_logic", p + "/install.py")
        O = importlib.util.module_from_spec(s)
        s.loader.exec_module(O)

        def go(d, *a):
            assert os.path.realpath(d).startswith(os.path.realpath(tempfile.gettempdir()) + "/")
            o = io.StringIO()
            with contextlib.redirect_stdout(o), contextlib.redirect_stderr(o):
                c = O.main([*a, "--resource", d])
            return c, o.getvalue()

        yield go


def test_named():
    """the version before the project had its name is there, and ReaPertino is installed over it"""
    rep = Report("installer new name")
    T = rep.check
    V = list(I.VARIANTS)
    OLD = re.compile(
        r"RSLOGIC|\blogic_|LogicKeys|Logic(?:Classic|Dark13|Library)|Logic Pro/|Logic look|track_icons/Logic"
    )
    old_names = lambda d: [
        k
        for k, x in tree(d).items()
        if OLD.search(k)
        or x
        and not k.endswith((".png", "Zip"))
        and not k.startswith("Scripts/ReaPertino/")
        and OLD.search(x[0].decode("latin-1"))
    ]

    def same(d, e):
        x, y = tree(d), tree(e)
        x["reaper.ini"] = x["reaper.ini"][0].replace(d.encode(), b"")
        y["reaper.ini"] = y["reaper.ini"][0].replace(e.encode(), b"")
        return [k for k in {*x, *y} if x.get(k) != y.get(k)][:5]

    with before_the_name() as old:
        for name, w in (
            ("own values", BASE),
            ("CRLF", WORLDS["CRLF"]),
            ("nearly empty", WORLDS["nearly empty"]),
        ):
            for a, b in (("dark13", "dark13"), ("classic", "dark13"), ("dark13", "classic")):
                n = f"{name}, {a} -> {b}"
                with world(w) as d, world(w) as e:
                    base = tree(d)
                    c, o = old(d, "install", "--variant", a)
                    T(
                        n + ": the old version is in",
                        c == 0
                        and "Skipped" not in o
                        and os.path.exists(d + "/Scripts/Logic Pro/logic_core.lua")
                        and b"RSLOGIC_STOP" in rd(d, "reaper-kb.ini")
                        and len(old_names(d)) > 300,
                        o,
                    )
                    c, o = run(d, "status")
                    T(
                        n + ": status knows it",
                        "Installed: " + a in o and "All parts are in place" in o,
                        o,
                    )
                    was = tree(d)
                    c, o = run(d, "install", "--variant", b, "--dry-run")
                    T(n + ": dry run changes nothing", c == 0 and tree(d) == was, o)
                    c, o = run(d, "install", "--variant", b)
                    T(
                        n + ": install over it, nothing to complain about",
                        c == 0
                        and "Skipped" not in o
                        and not [x for x in texts(o) if "stay" in x or "no longer" in x],
                        o,
                    )
                    T(n + ": no old name is left", not old_names(d), old_names(d)[:5])
                    run(e, "install", "--variant", b)
                    T(n + ": the same as a fresh installation", not same(d, e), same(d, e))
                    T(n + ": one start block", rd(d, I.STARTUP).count(b"BEGIN") == 1)
                    c, o = run(d, "status")
                    T(n + ": status", c == 0 and "All parts are in place" in o, o)
                    c, o = run(d, "install")
                    T(n + ": again changes nothing", c == 0 and "up to date" in o, o)
                    c, o = run(d, "uninstall")
                    T(
                        n + ": uninstall gives every byte back",
                        c == 0 and tree(d) == base,
                        [k for k in {*base, *tree(d)} if base.get(k) != tree(d).get(k)][:5],
                    )
        with world(BASE) as d:
            base = tree(d)
            old(d, "install", "--variant", "dark13")
            c, o = run(d, "uninstall")
            T(
                "uninstall takes the old version out too, every byte is back",
                c == 0 and tree(d) == base,
                o,
            )
        for v in V:
            with world(BASE) as d:
                old(d, "install", "--variant", v)
                shutil.rmtree(d + "/" + I.Before.BACKUPS)
                c, o = run(d, "install")
                T(
                    v + ": the record is lost: it says so and stops",
                    c == 2 and "ReaPertino is installed here" in o,
                    o,
                )
                c, o = run(d, "uninstall", "--without-backup")
                l = [
                    k
                    for k, x in tree(d).items()
                    if OURS.search(k) or x and OURS.search(x[0].decode("latin-1"))
                ]
                T(
                    v + ": --without-backup takes the old version out",
                    c == 0 and not l and b"Floating toolbar 9" in rd(d, "reaper-menu.ini"),
                    (l, o),
                )
        # what the user made with it goes on
        with world({**BASE, "reaper-menu.ini": b"[Floating toolbar 9]\nitem_0=3 c\n"}) as d:
            old(d, "install", "--variant", "dark13")
            edit(
                d,
                "reaper-kb.ini",
                lambda b: (
                    b
                    + b'KEY 9 200 _RSLOGIC_STOP 0\nACT 0 0 "def" "Custom: both" _RSLOGIC_STOP 40044\n'
                ),
            )
            edit(
                d,
                "reaper-menu.ini",
                lambda b: b.replace(
                    b"item_0=3 c",
                    b"item_0=3 c\nitem_1=_RSLOGIC_CUT Cut\nicon_1=logic_split_l_n.png",
                ).replace(b"item_2=40072 Undo History", b"item_2=40072 My history"),
            )
            edit(
                d,
                "reaper.ini",
                lambda b: b.replace(
                    b"[verchk]",
                    b"[REAPERdockpref]\nlogic_inspector.lua=0.66858929 1\nmixer=0.5 0\n\n[verchk]",
                ).replace(b"foo=1", b"foo=1\ndockersel2=logic_lists.lua"),
            )
            open(d + "/reaper-extstate.ini", "wb").write(
                b"[LogicKeys]\npanel_inspector=1\nplace_inspector=257 230 900 200 120\n\n[other]\nx=logic\n"
            )
            os.makedirs(d + "/Data/LogicLibrary")
            os.makedirs(d + "/Data/LogicSmartControls")
            open(d + "/Data/LogicSmartControls/Vital.txt", "w").write("page")
            os.makedirs(d + "/Data/ReaPertino")
            for f, t in (
                ("LogicLibrary/favorites.txt", "mine"),
                ("LogicLibrary/folders.txt", "old"),
                ("ReaPertino/folders.txt", "new"),
            ):
                open(f"{d}/Data/{f}", "w").write(t)
            c, o = run(d, "install")
            kb, menu, ini = (
                rd(d, f).decode("latin-1")
                for f in ("reaper-kb.ini", "reaper-menu.ini", "reaper.ini")
            )
            T("with things of the user: installed", c == 0, o)
            T(
                "an own shortcut to a script of ours goes on",
                kb.count("KEY 9 200 _RSREAPERTINO_STOP 0") == 1 and "RSLOGIC" not in kb,
                kb[-300:],
            )
            T(
                "a custom action too",
                kb.count('"Custom: both" _RSREAPERTINO_STOP 40044') == 1
                and "Custom: both" not in "".join(texts(o)),
                o,
            )
            T(
                "an own toolbar too, with its icon",
                "item_1=_RSREAPERTINO_CUT Cut\nicon_1=reapertino_split_l_n.png" in menu
                and os.path.exists(d + "/Data/toolbar_icons/reapertino_split_l_n.png")
                and "RSLOGIC" not in menu
                and "logic_" not in menu,
                menu[-300:],
            )
            T(
                "a menu of ours that the user changed stays, once",
                "My history" in menu and menu.count("[Main edit]") == 1,
                o,
            )
            T(
                "windows keep their places",
                "reapertino_inspector.lua=0.66858929 1\nmixer=0.5 0" in ini
                and "dockersel2=reapertino_lists.lua" in ini,
                ini[-600:],
            )
            T(
                "the panels remember their state",
                rd(d, "reaper-extstate.ini")
                == b"[ReaPertino]\npanel_inspector=1\nplace_inspector=257 230 900 200 120\n\n[other]\nx=logic\n",
                rd(d, "reaper-extstate.ini"),
            )
            T(
                "favourites move, nothing is written over",
                rd(d, "Data/ReaPertino/favorites.txt") == b"mine"
                and rd(d, "Data/ReaPertino/folders.txt") == b"new"
                and rd(d, "Data/LogicLibrary/folders.txt") == b"old"
                and not os.path.exists(d + "/Data/LogicLibrary/favorites.txt")
                and rd(d, "Data/ReaPertinoSmartControls/Vital.txt") == b"page"
                and not os.path.exists(d + "/Data/LogicSmartControls"),
            )
            t = tree(d)
            c, o = run(d, "install")
            T("... again changes nothing", "up to date" in o and tree(d) == t, o)
            c, o = run(d, "uninstall")
            menu = rd(d, "reaper-menu.ini").decode()
            T(
                "... and out: own things stay and are named",
                c == 0
                and "My history" in menu
                and "item_0=3 c" in menu
                and 'toolbar "Floating toolbar 9" stays and has' in o
                and b"Custom: both" in rd(d, "reaper-kb.ini")
                and rd(d, "Data/ReaPertino/favorites.txt") == b"mine",
                o,
            )
        with world(BASE) as d, world(BASE) as e:  # interrupted at many places
            base = tree(d)
            write = I.write_file
            run(e, "install", "--variant", "dark13")
            bad = []
            n = places = 0

            class Cut(BaseException):
                pass

            while True:
                old(d, "install", "--variant", "dark13")
                k = [0]

                def w(p, b, mode=None):
                    k[0] += 1
                    if k[0] > n:
                        raise Cut
                    write(p, b, mode)

                I.write_file = w
                try:
                    run(d, "install", "--variant", "dark13")
                    break
                except Cut:
                    pass
                finally:
                    I.write_file = write
                places += 1
                if places % 2:
                    c, o = run(d, "install", "--variant", "dark13")
                    bad += [("again", n, o, same(d, e))] * bool(c or same(d, e))
                c, o = run(d, "uninstall")
                bad += [("out", n, o)] * (c or tree(d) != base)
                n += 1 if n < 6 else 61
            run(d, "uninstall")
            T(
                f"interrupted at {places} places",
                places > 12 and not bad and tree(d) == base,
                bad[:2],
            )
    return rep.end()


def test_menubar():
    """the Edit and Item menus of the menu bar, and the tick "Include default menu as submenu" (bit 1 of custommenu) that goes with them"""
    rep = Report("installer menu bar")
    T = rep.check
    get = lambda d: I.Ini(rd(d, "reaper.ini")).get("reaper", "custommenu")
    BAR = (b"[Main edit]", b"[Main item]")
    ini = lambda x: b"[reaper]\nfoo=1\n" + x
    own = b"[Main edit]\nitem_0=40029 Mine\n\n[Main toolbar]\nitem_0=1 a\n"
    for n, w, bar, value in (
        ("no menus", {"reaper.ini": ini(b"")}, True, "4"),
        ("factory value", {"reaper.ini": ini(b"custommenu=5\n")}, True, "4"),
        ("tick is off", {"reaper.ini": ini(b"custommenu=4\n")}, True, "4"),
        ("toolbar was shown", {"reaper.ini": ini(b"custommenu=13\n")}, True, "4"),
        ("other bits", {"reaper.ini": ini(b"custommenu=37\n")}, True, "36"),
        (
            "toolbars only",
            {"reaper.ini": ini(b""), "reaper-menu.ini": b"[Main toolbar]\nitem_0=1 a\n"},
            True,
            "4",
        ),
        ("an own Edit menu", {"reaper.ini": ini(b""), "reaper-menu.ini": own}, False, "5"),
        (
            "an own context menu",
            {
                "reaper.ini": ini(b"custommenu=5\n"),
                "reaper-menu.ini": b"[Media item context]\r\nitem_0=1 a\r\n",
            },
            False,
            "5",
        ),
        ("translated", {"reaper.ini": ini(b"langpack=German.ReaperLangPack\n")}, False, "5"),
        (
            "CRLF",
            {
                "reaper.ini": b"[reaper]\r\ncustommenu=5\r\n",
                "reaper-menu.ini": b"[Main toolbar]\r\nitem_0=1 a\r\n",
            },
            True,
            "4",
        ),
    ):
        with world(w) as d:
            a = tree(d)
            c, o = run(d, "install")
            m = rd(d, "reaper-menu.ini")
            T(
                f"{n}: installed",
                c == 0
                and [x in m for x in BAR]
                == [bar or b"Main edit" in x and b"Mine" in m for x in BAR]
                and get(d) == value,
                (get(d), m[-300:]),
            )
            T(
                n + ": your own menus stay",
                all(
                    x in m
                    for x in w.get("reaper-menu.ini", b"")
                    .replace(b"item_0=1 a", b"")
                    .replace(b"[Main toolbar]", b"")
                    .split()
                ),
            )
            b = tree(d)
            c, o = run(d, "status")
            T(n + ": status", "All parts are in place" in o, o)
            c, o = run(d, "install")
            T(n + ": again changes nothing", tree(d) == b, o)
            run(d, "install", "--no-keys")
            T(
                n
                + ": without keys REAPER's own Edit and Item menus are back, the right-click menus stay",
                b"[Main item]" not in rd(d, "reaper-menu.ini")
                and (b"[Media item context]" in rd(d, "reaper-menu.ini"))
                == (bar or n == "an own context menu")
                and get(d) == value,
                get(d),
            )
            run(d, "install", "--keys", "--variant", "dark13")
            T(
                n + ": and with keys again",
                rd(d, "reaper-menu.ini") == I.menus_of_look(m, "dark13") and get(d) == value,
            )
            c, o = run(d, "uninstall")
            T(n + ": every byte back", tree(d) == a, o)
            run(d, "install")
            edit(
                d,
                "reaper.ini",
                lambda b: b.replace(
                    b"custommenu=" + value.encode(), b"custommenu=" + str(int(value) | 64).encode()
                ),
            )
            run(d, "uninstall")
            T(
                n + ": a later bit stays, the tick is back",
                get(d) == str(int(I.Ini(w["reaper.ini"]).get("reaper", "custommenu") or 5) | 64),
                get(d),
            )
            edit(d, "reaper.ini", lambda b: w["reaper.ini"])
            run(d, "install")
            shutil.rmtree(d + "/" + I.BACKUPS)
            c, o = run(d, "uninstall", "--without-backup")
            m = rd(d, "reaper-menu.ini") if os.path.exists(d + "/reaper-menu.ini") else b""
            T(
                n + ": --without-backup",
                c == 0
                and b"RSREAPERTINO" not in m
                and b"[Main item]" not in m
                and (b"Mine" in m) == (n == "an own Edit menu")
                and get(d) == {"other bits": "37"}.get(n),
                (get(d), m[:300]),
            )
    names = lambda d: [n for n, _ in I.Menus.split(rd(d, "reaper-menu.ini")) if n]
    note = lambda o, w: [x for x in texts(o) if w in x]
    HISTORY = lambda b: (
        b[: b.index(b"[Main edit]")]
        + b[b.index(b"[Main edit]") :].replace(
            b"item_2=40072 Undo History", b"item_2=40072 My history"
        )
    )
    with world(
        {"reaper.ini": ini(b""), "reaper-mouse.ini": b"[MM_CTX_MIDI_NOTE_CLK]\nmm_4=2 m\n"}
    ) as d:
        c, o = run(d, "install")
        T("what REAPER wrote at its first start is no action of the user", not note(o, "mouse"), o)
    # an older version showed the main toolbar (bit 8). Its record says 12, and that is no change of the user
    with world(
        {"reaper.ini": ini(b""), "reaper-mouse.ini": b"[MM_CTX_MIDI_NOTE_CLK]\nmm_4=5 m\n"}
    ) as d:
        a = tree(d)
        c, o = run(d, "install")
        T(
            "one replaced mouse action is named",
            "1 of your mouse actions is replaced (kept in the backup): [MM_CTX_MIDI_NOTE_CLK] mm_4=5 m -> 1 m"
            in o,
            o,
        )
        f = backups(d)[0] + "/manifest.json"
        m = json.load(open(f))
        for x in m["files"]:
            for q in x.get("record") or []:
                if q[1] == "custommenu":
                    q[2] = "12"
        json.dump(m, open(f, "w"))
        edit(d, "reaper.ini", lambda b: b.replace(b"custommenu=4", b"custommenu=12"))
        c, o = run(d, "install", "--variant", "classic")
        T(
            "toolbar of an older version: hidden, no message about a change of yours",
            get(d) == "4" and "custommenu" not in o,
            (get(d), o),
        )
        run(d, "uninstall")
        T("... and every byte back", tree(d) == a, get(d))
    # a menu of ours that the user changed stays, the others still come; and the user learns what is left at the end
    with world({"reaper.ini": ini(b"")}) as d:
        a = tree(d)
        run(d, "install")
        all_ = set(names(d))
        edit(d, "reaper-menu.ini", HISTORY)
        # also later, when it belongs to the user for the installer
        for i in range(3):
            c, o = run(d, "install", "--variant", ("dark13", "classic")[i % 2])
            m = rd(d, "reaper-menu.ini")
            T(
                f"your change to our Edit menu stays, the others come ({i + 1})",
                m.count(b"[Main edit]") == 1
                and b"My history" in m
                and set(names(d)) == all_
                and get(d) == "4"
                and len(note(o, '"Main edit"')) == 1
                and "left out" not in o,
                (o, names(d)),
            )
        c, o = run(d, "uninstall")
        T(
            "... after the uninstallation it is there and its dead entries are named",
            names(d) == ["Main edit"]
            and b"My history" in rd(d, "reaper-menu.ini")
            and get(d) is None
            and len(note(o, '"Main edit"')) == 1
            and "no longer work" in note(o, '"Main edit"')[0],
            o,
        )
    with world({"reaper.ini": ini(b""), "reaper-menu.ini": own}) as d:
        c, o = run(d, "install")
        T(
            "menus that are left out are named",
            len(note(o, "left out")) == 1 and "Main edit" in note(o, "left out")[0],
            o,
        )
    MORE = lambda b: b.replace(
        b"[Floating toolbar 1]", b"[Floating toolbar 1]\nitem_99=40044 my play"
    )
    LESS = lambda b: re.sub(rb"(\[Main toolbar\](?:\r?\n(?!\[).*)*?)\r?\nitem_1=.*", rb"\1", b)
    for name, w in (
        ("no toolbars before", {"reaper.ini": ini(b"")}),
        (
            "own toolbars before",
            {
                "reaper.ini": ini(b""),
                "reaper-menu.ini": b"[Main toolbar]\nitem_0=1 a\n\n[Floating toolbar 1]\nitem_0=2 b\n",
            },
        ),
    ):
        for times in (0, 1, 2):
            for n, f, stays in (("own button", MORE, True), ("a button less", LESS, False)):
                with world(w) as d:
                    a = tree(d)
                    run(d, "install")
                    m = rd(d, "reaper-menu.ini")
                    edit(d, "reaper-menu.ini", f)
                    k = f"{name}, {n}, installed again {times} times"
                    T(k + ": prepared", rd(d, "reaper-menu.ini") != m)
                    for i in range(times):
                        run(d, "install", "--variant", ("dark13", "classic")[i % 2])
                    c, o = run(d, "uninstall")
                    m = rd(d, "reaper-menu.ini") if os.path.exists(d + "/reaper-menu.ini") else b""
                    if stays:
                        T(
                            k + ": stays, with one line that names the dead entries",
                            b"my play" in m
                            and m.count(b"[Floating toolbar 1]") == 1
                            and len(note(o, '"Floating toolbar 1"')) >= 1
                            and "no longer work" in note(o, '"Floating toolbar 1"')[0]
                            and ("Keep the backup" in o) == ("own" in name),
                            (o, m),
                        )
                    else:
                        T(
                            k + ": goes, your older one is back",
                            b"reapertino_" not in m
                            and b"RSREAPERTINO" not in m
                            and I.Menus.things(I.lines(m))
                            == I.Menus.things(I.lines(w.get("reaper-menu.ini", b"")))
                            and len(note(o, '"Main toolbar"')) == 1
                            and "Keep the backup" not in o
                            and (bool(m) or tree(d) == a),
                            (o, m),
                        )
    with world(
        {"reaper.ini": ini(b""), "reaper-menu.ini": b"[Floating toolbar 9]\nitem_0=1 a\n"}
    ) as d:
        run(d, "install")
        edit(
            d,
            "reaper-menu.ini",
            lambda b: b.replace(
                b"item_0=1 a",
                b"item_0=1 a\nitem_1=_RSREAPERTINO_CUT Cut\nicon_1=reapertino_mine.png",
            ),
        )
        open(d + "/Data/toolbar_icons/reapertino_mine.png", "w").close()
        c, o = run(d, "uninstall")
        T(
            "our command in a toolbar of yours: it stays and is named",
            b"RSREAPERTINO_CUT" in rd(d, "reaper-menu.ini")
            and 'your toolbar "Floating toolbar 9" stays and has 1 entries' in o,
            o,
        )
    return rep.end()


def test_toolbars():
    """which toolbar REAPER shows where. Ours only fit in their own places, elsewhere the entries of our menus stand as text"""
    rep = Report("installer toolbars")
    T = rep.check
    SHOWN = {"header": "0", "main": "12", "midi_pianoroll": "13", "midi_evtlist": "14"}
    get = lambda d, s, k: I.Ini(rd(d, "reaper.ini")).get(s, k)
    shown = lambda d: {k: get(d, "reaper", "toolbar:" + k) for k in SHOWN}
    window = lambda n, more="": f"[toolbar:{n}]\ndock=1\nwnd_vis=1\n{more}\n"
    switched = "[reaper]\nfoo=1\ntoolbar:main=1\ntoolbar:midi_pianoroll=8\ntoolbar:midi_evtlist=9\ntoolbar:header=2\n\n"
    # window 1 was switched to toolbar 3, window 3 to toolbar 9. Toolbar 9 has window 17, MIDI toolbar 5 window 25
    windows = "[reaper]\ntoolbar:1=2\ntoolbar:3=15\n\n" + "".join(
        map(window, (1, 2, 3, 7, 9, 17, 25))
    )
    closed = ["1", "2", "9", "25"]
    for end in ("\n", "\r\n"):
        crlf = lambda text: text.replace("\n", end).encode()
        n = "CRLF: " if end != "\n" else ""
        with world({**BASE, "reaper.ini": crlf(switched)}) as d:
            a = tree(d)
            c, o = run(d, "install", "--no-menus")
            T(
                n + "--no-menus: REAPER shows what it did",
                get(d, "reaper", "toolbar:main") == "1",
                o,
            )
            # as the versions before this one left it
            all_prefs = I.PREFS
            I.PREFS = [
                p
                for p in all_prefs
                if p[0] not in ("toolbar:main", "toolbar:midi_pianoroll", "toolbar:midi_evtlist")
            ]
            try:
                run(d, "install", "--menus")
            finally:
                I.PREFS = all_prefs
            T(n + "older version: the toolbars were wrong", get(d, "reaper", "toolbar:main") == "1")
            c, o = run(d, "install")
            T(
                n + "each toolbar is in its place after an update",
                c == 0 and shown(d) == SHOWN,
                shown(d),
            )
            T(n + "... and it is said", "toolbar:main=1 -> 12" in o, o)
            b = tree(d)
            run(d, "install")
            T(n + "again changes nothing", tree(d) == b)
            run(d, "uninstall")
            T(n + "every byte back", tree(d) == a)
            # REAPER takes the line out when somebody switches to another toolbar and back
            run(d, "install")
            edit(d, "reaper.ini", lambda x: x.replace(crlf("toolbar:main=12\n"), b""))
            run(d, "uninstall")
            T(n + "switched and back: the old one is back", get(d, "reaper", "toolbar:main") == "1")
        with world({**BASE, "reaper.ini": crlf(windows)}) as d:
            a = tree(d)
            c, o = run(d, "install")
            visible = {k: get(d, f"toolbar:{k}", "wnd_vis") for k in "1 2 3 7 9 17 25".split()}
            T(
                n + "windows with a menu of ours are closed, those with other toolbars stay",
                visible == {k: "0" if k in closed else "1" for k in visible},
                visible,
            )
            T(n + "no window is added", b"[toolbar:4]" not in rd(d, "reaper.ini"))
            b = tree(d)
            run(d, "install")
            T(n + "again they stay closed", tree(d) == b)
            run(d, "install", "--no-menus")
            T(n + "--no-menus: they are open again", get(d, "toolbar:2", "wnd_vis") == "1")
            run(d, "install", "--menus")
            run(d, "uninstall")
            T(n + "windows: every byte back", tree(d) == a)

    from PIL import Image, ImageChops

    # the same in a real REAPER: it has to look like one that was never switched
    pictures = []
    for ini, more in (({}, ""), ({"toolbar:main": 1, "toolbar:midi_pianoroll": 8}, window(2))):
        # with a toolbar of the user, the state from which the text buttons came
        own = b"[Floating toolbar 2]\r\nitem_0=40044 mine\r\ntitle=Mine\r\n"
        r = lab(ini=ini, files={"reaper-menu.ini": own}, size=(1400, 800))
        edit(r.dir, "reaper.ini", lambda b: b + b"\n" + more.encode())
        c, o = run(r.dir, "install", "--variant", "dark13", "--no-startup")
        T("real REAPER: install", c == 0, o)
        with r:
            r.close_about()
            r.lua(
                "local r=reaper r.InsertTrackAtIndex(0,true) local i=r.CreateNewMIDIItemInProj(r.GetTrack(0,0),0,4)"
                " r.SetMediaItemSelected(i,true) r.Main_OnCommand(40153,0)"
            )
            time.sleep(1.5)
            picture = Image.open(r.shot(r.dir + "/toolbars.png")).convert("RGB")
            picture.load()
            pictures.append(picture)
            T("... no toolbar in a window", "'Edit" not in r.windows(), r.windows())
    if os.environ.get("REAPERTINO_TEST_SHOT"):
        pictures[1].save(os.environ["REAPERTINO_TEST_SHOT"])
    difference = ImageChops.difference(*pictures).getbbox()
    T(
        "... it looks like a REAPER whose toolbars were never switched",
        difference is None,
        difference,
    )
    return rep.end()


def test_older():
    """an older REAPER gets only the commands it knows; after its update the rest comes"""
    rep = Report("installer older")
    T = rep.check
    REV = "reaper-install-rev.txt"
    files_ = ("reaper-menu.ini", "reaper-kb.ini", "KeyMaps/ReaPertinoClassic.ReaperKeyMap")
    ini = {"reaper.ini": b"[reaper]\nfoo=1\n"}
    look = lambda d: {f: rd(d, f) for f in files_}
    key = lambda d, k: re.search(rf"(?m)^KEY {k} (\S+) 0\b", rd(d, "reaper-kb.ini").decode())[1]
    ALT_C, G = "17 67", "1 71"
    new = [c for c, x in I.NEW.items() if x[0] > (7, 42)]

    def rev(d, v):
        open(os.path.join(d, REV), "wb").write(v)

    with world(ini) as d:
        run(d, "install")
        full = look(d)
        T("the present REAPER: its own commands", (key(d, ALT_C), key(d, G)) == ("40709", "42323"))
    for n, v in (
        ("empty", b""),
        ("odd", b"\xffx\n"),
        ("present", b"7.86\n"),
        ("newer", b"7.90\n"),
        ("a new main version", b"8.0\n"),
        ("one of the developers", b"7.86+dev1113/linux64\n"),
    ):
        with world({**ini, REV: v}) as d:
            c, o = run(d, "install")
            T(
                f"version {n}: everything comes, nothing is said",
                c == 0 and look(d) == full and "recommended" not in o,
                o,
            )
    # every choice of parts on an older REAPER: only what was chosen comes, nothing in it calls a script that REAPER does not know there
    for v in (b"7.61", b"7.18"):
        for s in SETS:
            n = f"{v.decode()}, {s}"
            with world({**BASE, REV: v}) as d:
                a = tree(d)
                c, o = run(d, "install", "--variant", "dark13", *(SETS[s] or FULL).split())
                t = tree(d)
                q = I.options(I.active(d))
                T(n + ": installs", c == 0 and "skipped" not in o, o)
                same = lambda f: rd(d, f) == BASE[f]
                T(
                    n + ": only what was chosen",
                    (
                        same("reaper-menu.ini"),
                        same("reaper-mouse.ini"),
                        b"_MYSCRIPT" in rd(d, "reaper-kb.ini"),
                    )
                    == (not q["menus"], not q["mouse"], not q["keys"]),
                    q,
                )
                kb, m = rd(d, "reaper-kb.ini"), rd(d, "reaper-menu.ini")
                lost = {
                    x
                    for x in re.findall(
                        rb"(?m)^(?:item_\d+=|KEY \d+ \d+ )_(RSREAPERTINO\w+)", m + kb
                    )
                    if not re.search(rb"(?m)^SCR \d+ \d+ " + x + rb" ", kb)
                }
                T(n + ": all scripts in menus and keys are known to REAPER", not lost, lost)
                newer = [
                    x.decode()
                    for x in (re.findall(rb"(?m)^item_\d+=(\d+) ", m) if q["menus"] else [])
                    + (re.findall(rb"(?m)^KEY \d+ \d+ (\d+) 0\b", kb) if q["keys"] else [])
                    if x.decode() in I.NEW and I.NEW[x.decode()][0] > tuple(map(int, v.split(b".")))
                ]
                T(n + ": no newer command", not newer, newer)
                c, o = run(d, "install")
                T(n + ": again changes nothing", tree(d) == t and "up to date" in o, o)
                c, o = run(d, "uninstall")
                T(n + ": every byte back", c == 0 and tree(d) == a, o)
    for v, alt_c, g in (
        (b"7.80", None, "42323"),
        (b"7.77", None, "42323"),
        (b"7.61", None, "43489"),
        (b"7.42\r\n", None, "43489"),
        (b"7.18", None, "0"),
        (b"7.02\nx", None, "0"),
    ):
        for w in (ini, {**BASE, "reaper-menu.ini": b"[Main toolbar]\nitem_0=1 a\n"}):
            n = f"{v[:4].decode()}{', own keys and toolbars' if w is not ini else ''}"
            with world({**w, REV: v}) as d:
                a = tree(d)
                c, o = run(d, "install", "--dry-run")
                T(n + ": the dry run changes nothing", c == 0 and tree(d) == a, o)
                c, o = run(d, "install")
                old = look(d)
                T(
                    n + ": it installs, and speaks of the update only before 7.78",
                    c == 0 and ("Help > Check for new versions" in o) == (v[:4] < b"7.78"),
                    o,
                )
                T(
                    n + ": Colors and Global Tracks",
                    (key(d, ALT_C), key(d, G)) == ("_RSREAPERTINO_COLOR", g),
                    (key(d, ALT_C), key(d, G)),
                )
                T(
                    n + ": the key map for the action list is the same one",
                    set(re.findall(rb"(?m)^KEY .*", old[files_[2]]))
                    <= {x.rstrip(b"\r") for x in re.findall(rb"(?m)^KEY .*", old[files_[1]])},
                )
                T(
                    n + ": no menu names a newer command",
                    old != full
                    and not re.search(rb"(?m)^item_\d+=(43356|43818|43819|43820) ", old[files_[0]])
                    and b" Set items to custom color..." in old[files_[0]],
                )
                c, o = run(d, "status")
                T(
                    n + ": status",
                    "All parts are in place" in o and ("recommended" in o) == (v[:4] < b"7.78"),
                    o,
                )
                b = tree(d)
                c, o = run(d, "install")
                T(n + ": again changes nothing", tree(d) == b and "up to date" in o, o)
                rev(d, b"7.86\n")
                c, o = run(d, "install")
                now = look(d)
                T(
                    n + ": REAPER is updated: everything comes, no word about changes of yours",
                    c == 0
                    and (w is not ini or now == full)
                    and I.Menus.split(now[files_[0]])[-3:] == I.Menus.split(full[files_[0]])[-3:]
                    and key(d, ALT_C) == "40709"
                    and "changed" not in o
                    and "recommended" not in o,
                    o,
                )
                rev(d, v)
                run(d, "install", "--variant", "dark13")
                run(d, "install", "--variant", "classic")
                T(n + ": and back to the older one", look(d) == old)
                c, o = run(d, "uninstall")
                T(n + ": every byte back", c == 0 and tree(d) == a, o)
                run(d, "install")
                shutil.rmtree(d + "/" + I.BACKUPS)
                c, o = run(d, "uninstall", "--without-backup")
                m = rd(d, "reaper-menu.ini") if os.path.exists(d + "/reaper-menu.ini") else b""
                k = rd(d, "reaper-kb.ini") if os.path.exists(d + "/reaper-kb.ini") else b""
                T(
                    n + ": --without-backup finds all of it",
                    c == 0
                    and b"RSREAPERTINO" not in m + k
                    and b"context]" not in m
                    and not re.search(rb"(?m)^\[Main (edit|item)\]", m)
                    and "stays" not in o,
                    (o, m[:300]),
                )
    # a menu that the user changed under the old REAPER stays after the update, the others are complete again
    with world({**ini, REV: b"7.42"}) as d:
        a = tree(d)
        run(d, "install")
        edit(d, "reaper-menu.ini", lambda b: b.replace(b"New Tracks...", b"My Tracks...", 1))
        rev(d, b"7.86")
        c, o = run(d, "install")
        s, f = (
            {n: l for n, l in I.Menus.split(x)}
            for x in (rd(d, "reaper-menu.ini"), full["reaper-menu.ini"])
        )
        mine = [n for n in f if n and s.get(n) != f[n]]
        T(
            "your changed menu stays, all others are the new ones",
            mine == ["Track control panel context"]
            and any("My Tracks" in x for x in s[mine[0]])
            and len(s) == len(f)
            and "was changed by you and stays" in o,
            (mine, o),
        )
        rev(d, b"7.42")
        c, o = run(d, "uninstall")
        T(
            "... and it is the only thing left at the end",
            [n for n, _ in I.Menus.split(rd(d, "reaper-menu.ini")) if n] == mine,
            o,
        )
    return rep.end()


# a toolbar of the version before the last one, as it was installed: "uninstall --without-backup" has to know it
VIEW4 = """[Floating toolbar 4]
item_0=40036 Catch Playhead
item_1=40145 Grid
item_2=40651 Region Names
item_3=-1
item_4=_RSLOGIC_AUTOMATION_VIEW Automation
item_5=41046 Tempo Track
item_6=40075 Master Track
item_7=-1
item_8=40326 Markers and Regions
item_9=41157 Project Files
item_10=40268 Navigator
item_11=40346 Full Screen
item_12=-1
item_13=_RSLOGIC_ZOOM_TOGGLE Zoom to Selection, Again: Back
item_14=40295 Zoom to Whole Project
item_15=-1
item_16=42073 Spectral View
item_17=40155 Waveform Zoom In
item_18=40156 Waveform Zoom Out
item_19=-1
item_20=_RSLOGIC_ICONS_BY_NAME Track Icons by Name
title=View"""


def test_again():
    """what the second independent review found: installing again, and what is said about it"""
    rep = Report("installer again")
    T = rep.check
    has = lambda d: (
        b"RSREAPERTINO_CUT" in rd(d, "reaper-kb.ini"),
        rd(d, "reaper-mouse.ini") != BASE["reaper-mouse.ini"],
        rd(d, I.STARTUP) != BASE[I.STARTUP],
    )
    get = lambda d, k, s="reaper": I.Ini(rd(d, "reaper.ini")).get(s, k)
    note = lambda o, w: [x for x in texts(o) if w in x]
    OLD = (
        "keys",
        "mouse",
        "startup",
    )  # the options before 1.0.3. The parts that came later count as installed
    # 1 the variant and the options stay
    with old_version() as old:
        for off in (["keys", "mouse", "startup"], ["keys"], ["mouse"], ["startup"], []):
            with world(BASE) as d:
                a = tree(d)
                old(d, "install", "--variant", "dark13", *("--no-" + x for x in off))
                want = tuple(x not in off for x in OLD)
                n = "without " + (" and ".join(off) or "nothing")
                T(
                    f"{n}: the record of an older version tells it",
                    I.options(I.active(d))
                    == {
                        "variant": "dark13",
                        "logic": "11.2",
                        "panels": True,
                        "menus": True,
                        "prefs": True,
                        "level": True,
                        **dict(zip(OLD, want)),
                    },
                    I.options(I.active(d)),
                )
                for i in (1, 2):
                    c, o = run(d, "install")
                    T(
                        f"{n}: installed again {i}: variant and parts stay and are named",
                        c == 0
                        and I.active(d)["variant"] == "dark13"
                        and "the dark13 variant" in o.replace(": dark13", " the dark13")
                        and has(d) == want
                        and all(f"--{x} adds" in o for x in off)
                        and ("Left out" in o) == bool(off),
                        (o, has(d)),
                    )
                c, o = run(d, "status")
                T(
                    f"{n}: status names them",
                    ("without" in o) == bool(off) and "All parts are in place" in o,
                    o,
                )
                for x in off:
                    run(d, "install", "--" + x)
                    want = tuple(w or k == x for k, w in zip(OLD, want))
                    T(f"{n}: --{x} adds only that", has(d) == want, has(d))
                run(d, "install", "--variant", "classic")
                T(
                    f"{n}: the other variant when it is asked for",
                    I.active(d)["variant"] == "classic" and has(d) == (True,) * 3,
                )
                run(d, "uninstall")
                T(f"{n}: every byte back", tree(d) == a)
                c, o = run(d, "install", "--dry-run")
                T(
                    "a first installation: classic with everything",
                    "the classic variant" in o and "Left out" not in o,
                    o,
                )
    with world(BASE) as d:
        run(d, "install")
        b = rd(d, "reaper-mouse.ini")
        with world({**BASE, "reaper-mouse.ini": b}) as e:
            run(e, "install")
            run(e, "install", "--no-mouse")
            open(e + "/reaper-mouse.ini", "wb").write(BASE["reaper-mouse.ini"])
            run(e, "install")
            T(
                "an option that changes no file is remembered too",
                rd(e, "reaper-mouse.ini") == BASE["reaper-mouse.ini"],
            )
    # 4 replaced preferences: one line; dockers in use: a line of their own
    with world(
        {
            **BASE,
            "reaper.ini": b"[reaper]\nleftpanewid=300\ntoppane=50\ndefvzoom=9\ndockermode2=3\n[REAPERdockpref]\nmixer=0.5 1\nexplorer=0.5 2\ntoolbar:1=0.2 0\n",
        }
    ) as d:
        a = tree(d)
        c, o = run(d, "install", "--dry-run")
        l = note(o, "of your settings")
        T(
            "replaced preferences are one line",
            len(l) == 1
            and "2 of your settings" in l[0]
            and "leftpanewid=300 -> 408" in l[0]
            and "defvzoom=9" in l[0]
            and "toppane" not in o
            and len(note(o, "mouse actions")) == 1,
            o,
        )
        l = note(o, "docker ")
        T(
            "a docker of yours that moves is named with its windows",
            len(l) == 1
            and "docker 1 moves to the left for the inspector" in l[0]
            and "mixer" in l[0]
            and "explorer" not in l[0],
            o,
        )
        run(d, "install")
        edit(
            d,
            "reaper.ini",
            lambda b: b.replace(b"mixer=0.5 1", b"mixer=0.5 1\nreapertino_inspector.lua=0.6 1"),
        )
        c, o = run(d, "install", "--variant", "dark13")
        T("... only when it moves", not note(o, "docker "), o)
        run(d, "uninstall")
        T(
            "... and it goes back",
            get(d, "dockermode1") is None
            and get(d, "dockermode2") == "3"
            and get(d, "defvzoom") == "9",
        )
    # 5
    with world({**BASE, "reaper-menu.ini": MENU.encode() + b"\n" + VIEW4.encode()}) as d:
        edit(d, I.STARTUP, lambda b: (I.BEGIN + "\n" + I.CALL + "\n" + I.END + "\n").encode() + b)
        c, o = run(d, "uninstall", "--without-backup")
        T(
            "--without-backup knows the View toolbar of the version before",
            rd(d, "reaper-menu.ini").strip() == MENU.encode().strip()
            and "Floating toolbar 4" not in o,
            o,
        )
        # the View menu has another word in each look
        for look, name in (("dark13", b"Browser"), ("classic", b"Library")):
            for keys in ((), ("--no-keys",)):
                case = " ".join((look, *keys))
                run(d, "install", "--variant", look, *keys)
                entry = b"_RSREAPERTINO_LIBRARY " + name
                T(f"{case}: View > {name.decode()}", entry + b"\n" in rd(d, "reaper-menu.ini"))
                shutil.rmtree(f"{d}/{I.BACKUPS}")
                c, o = run(d, "uninstall", "--without-backup")
                left = [
                    section for section, _ in I.Menus.split(rd(d, "reaper-menu.ini")) if section
                ]
                T(
                    f"{case}: --without-backup knows this menu",
                    c == 0 and set(left) <= {"Main item context", "Floating toolbar 9"},
                    left,
                )
        now = {
            I.Menus.mark(l) for f in I.MENUS.values() for n, l in I.Menus.split(rd(ROOT, f)) if n
        } | set(I.OLD_MENUS)
        l = [
            (f, n, I.Menus.mark(x))
            for f in sorted(os.listdir(ROOT + "/tests/old"))
            if re.fullmatch(r"reaper-menu.*-\d+\.\d+.*\.ini", f)
            for n, x in I.Menus.split(rd(ROOT, "tests/old/" + f))
            if n and I.Menus.mark(x) not in now
        ]
        T(
            "... and the toolbars and menus of each released version (tests/old). What is missing belongs into OLD_MENUS of install.py",
            not l,
            l,
        )
        T(
            "... and the marks of all its toolbars, also when they are changed again",
            {
                "50a47ca3c297dea3",
                "f1c723c86ea8e066",
                "7b04f9a6620e9203",
                "db3bed231a73d04f",
                "1ac887320a0bf788",
                "7a51442dfc89163e",
                "bd2a79691baa764c",
                "0b6f8fdf9e4a69d3",
                "ac2e0c3377ca761f",
                "9d2758039c890305",
                "2466ecbe61e25bb8",
                "bdf3da2ddbe8e793",
                "a59301fd9210c542",
                "3f2b00138afbdf3e",
                "af277fd1051324ab",
                "3edb2c3faee241b0",
                "d586892284643af7",
            }
            <= set(I.OLD_MENUS),
        )
    # 6 the path in reaper.ini is the path on the disk, byte for byte
    for n in ("Müll er/Ré aper", "Łódź 音楽/REAPER"):
        with world({f"{n}/{k}": v for k, v in BASE.items()}) as p:
            d = f"{p}/{n}"
            a = tree(d)
            c, o = run(d, "install")
            x = get(d, "lastthemefn5").encode("latin-1")
            T(
                n + ": installed, REAPER can find the theme",
                c == 0
                and x == os.fsencode(d + "/ColorThemes/ReaPertinoClassic.ReaperThemeZip")
                and os.path.isfile(x),
                (o, x),
            )
            c, o = run(d, "status")
            T(n + ": status", "All parts are in place" in o, o)
            run(d, "uninstall")
            T(n + ": and out", tree(d) == a)
    with world(BASE) as d:
        a = tree(d)
        was = I.wanted
        I.wanted = lambda *x: {}["boom"]
        try:
            c, o = run(d, "install")
        finally:
            I.wanted = was
        T(
            "a mistake in install.py is a message, not a traceback",
            c == 2
            and "boom" in o
            and "Traceback" not in o
            and "Nothing was changed" in o
            and tree(d) == a,
            o,
        )
    # 7 and 8: what is said about changes between two installations is true
    with world(BASE) as d:
        run(d, "install")
        edit(
            d,
            "reaper.ini",
            lambda b: (
                b.replace(b"dockheight_l=235", b"dockheight_l=333")
                .replace(b"midivu=3", b"midivu=0")
                .replace(b"midieditor=197121", b"midieditor=198273")
            ),
        )
        c, o = run(d, "install", "--variant", "dark13")
        T(
            "a width that stays is not called replaced",
            get(d, "dockheight_l") == "333" and "dockheight_l" not in o,
            o,
        )
        T(
            "bits that are set back are named",
            (get(d, "midivu"), get(d, "midieditor")) == ("3", "197121")
            and all(
                len(note(o, x)) == 1 and "set back to" in note(o, x)[0]
                for x in ("midivu=0", "midieditor=198273")
            ),
            o,
        )
        edit(d, "reaper.ini", lambda b: b.replace(b"midieditor=197121", b"midieditor=197129"))
        c, o = run(d, "install", "--variant", "classic")
        T(
            "another bit of yours: nothing to say",
            get(d, "midieditor") == "197129" and "midieditor" not in o,
            o,
        )
        edit(d, "reaper.ini", lambda b: b.replace(b"midivu=3", b"midivu=0"))
        c, o = run(d, "uninstall")
        T(
            "uninstall has nothing to say about bits",
            get(d, "midivu") == "0"
            and get(d, "midieditor") == "198281"
            and "midivu" not in o
            and "midieditor" not in o
            and get(d, "dockheight_l") == "333",
            o,
        )
    # the arrow on track stacks in the mixer (bit 2 of mixerflag) also comes with an update, and only this bit is ours
    all_prefs = I.PREFS
    # and the empty slots in the lists of plug-ins (bit 64), which come with the panels
    for before, installed, changed, removed in (
        (None, "66", "70", "4"),
        (None, "66", "66", None),
        ("1", "67", "67", "1"),
        ("3", "67", "71", "7"),
        ("64", "66", "66", "64"),
        ("64", "66", "2", "0"),
        ("67", "67", "71", "71"),
    ):
        ini = "[reaper]\nfoo=1\n" + (f"mixerflag={before}\n" if before else "")
        with world({**BASE, "reaper.ini": ini.encode()}) as d:
            I.PREFS = [p for p in all_prefs if p[0] != "mixerflag"]
            try:
                run(d, "install", "--no-prefs")
            finally:
                I.PREFS = all_prefs
            old = get(d, "mixerflag")
            run(d, "install", "--no-prefs")
            new = get(d, "mixerflag")
            edit(
                d,
                "reaper.ini",
                lambda b: b.replace(
                    f"mixerflag={new}\n".encode(), f"mixerflag={changed}\n".encode()
                ),
            )
            run(d, "uninstall")
            T(
                f"arrow on stacks and empty slots, mixerflag={before}: update and removal",
                (old, new, get(d, "mixerflag")) == (before, installed, removed),
                (old, new, get(d, "mixerflag")),
            )
    # an update from a version that turned on the arrow only
    for before, removed in ((None, None), ("1", "1"), ("64", "64")):
        ini = "[reaper]\nfoo=1\n" + (f"mixerflag={before}\n" if before else "")
        with world({**BASE, "reaper.ini": ini.encode()}) as d:
            I.PREFS = [
                (k, 2, *rest) if k == "mixerflag" else (k, v, *rest) for k, v, *rest in all_prefs
            ]
            try:
                run(d, "install")
            finally:
                I.PREFS = all_prefs
            old = int(get(d, "mixerflag"))
            run(d, "install")
            new = int(get(d, "mixerflag"))
            run(d, "uninstall")
            T(
                f"empty slots come with an update, mixerflag={before}",
                (old, new, get(d, "mixerflag"))
                == (int(before or 0) | 2, int(before or 0) | 66, removed),
                (old, new, get(d, "mixerflag")),
            )
    # 9 a value that is no number
    for x in ("abc", "", " 5 "):
        with world({**BASE, "reaper.ini": f"[reaper]\nmidieditor={x}\nmidivu={x}\n".encode()}) as d:
            a = tree(d)
            run(d, "install")
            edit(
                d,
                "reaper.ini",
                lambda b: b.replace(b"midivu=", b"midivu=1").replace(
                    b"midieditor=", b"midieditor=1"
                ),
            )
            c, o = run(d, "install", "--variant", "dark13")
            c2, o2 = run(d, "uninstall")
            T(f'an older value "{x}" blocks nothing', c == c2 == 0, (o, o2))
    # 10 one at a time
    cli = lambda d, *a: subprocess.Popen(
        [sys.executable, "-B", ROOT + "/install.py", *a, "--resource", d],
        stdout=subprocess.PIPE,
        stderr=subprocess.STDOUT,
        text=True,
    )
    with world(BASE) as d:
        a = tree(d)
        p = subprocess.Popen(
            [
                sys.executable,
                "-c",
                "import fcntl,os,sys,time;f=os.open(sys.argv[1],os.O_RDONLY);fcntl.flock(f,fcntl.LOCK_EX);print(1,flush=True);time.sleep(99)",
                d,
            ],
            stdout=subprocess.PIPE,
        )
        try:
            p.stdout.readline()
            for x in ("install", "uninstall"):
                c, o = run(d, x)
                T(
                    f"{x} while another one works: refused, nothing is created",
                    c == 2
                    and "Another install.py" in o
                    and "Nothing was changed" in o
                    and tree(d) == a
                    and not os.path.exists(d + "/" + I.BACKUPS),
                    o,
                )
            c, o = run(d, "install", "--dry-run")
            T(
                "... the dry run and status still answer",
                c == 0 and run(d, "status")[0] == 0 and not os.path.exists(d + "/" + I.BACKUPS),
                o,
            )
        finally:
            p.kill()
            p.wait()
            p.stdout.close()
        c, o = run(d, "install")
        T("the other one was killed: nothing blocks", c == 0, o)
        run(d, "uninstall")
        bad = []
        for i in range(4):
            l = [cli(d, "install", "--variant", v) for v in I.VARIANTS]
            o = [p.communicate()[0] for p in l]
            s = run(d, "status")[1]
            if (
                {p.returncode for p in l} - {0, 2}
                or "All parts are in place" not in s
                or any("Traceback" in x for x in o)
            ):
                bad.append((o, s))
            run(d, "uninstall")
            bad += [("out", o)] * (tree(d) != a)
        T("two at the same moment", not bad, bad[:1])
    # 11 leftovers
    with world(BASE) as d:
        run(d, "install")
        write = I.write_file
        k = [0]

        def w(p, b, mode=None):
            k[0] += 1
            # as if killed there: new_backup must not tidy up
            if k[0] == 4:
                open(p + I.TMP, "w").close()
                raise SystemExit
            write(p, b, mode)

        rm = I.shutil.rmtree
        I.write_file = w
        I.shutil.rmtree = lambda *a, **k: None
        try:
            run(d, "install", "--variant", "dark13")
        except SystemExit:
            pass
        finally:
            I.write_file = write
            I.shutil.rmtree = rm
        T("a half backup is there", len(backups(d)) == 2)
        c, o = run(d, "install", "--dry-run")
        T("... the dry run leaves it", len(backups(d)) == 2)
        c, o = run(d, "install")
        T(
            "... it goes also when all is up to date",
            "up to date" in o and len(backups(d)) == 1,
            (o, backups(d)),
        )
    with world({**BASE, "reaper.ini": b"[.swell]\nui_scale=2.0\n[reaper]\nfoo=1\n"}) as d:
        run(d, "install")
        T(
            "the sizes of the dockers follow the scale of the screen",
            (get(d, "dockheight_l"), get(d, "dockheight")) == ("470", "570"),
        )
        T("... also that of lane names", get(d, "lanenamewid") == "80", get(d, "lanenamewid"))
        edit(d, "reaper.ini", lambda b: b.replace(b"midieditor=197121", b"midieditor=197129"))
        shutil.rmtree(d + "/" + I.BACKUPS)
        run(d, "uninstall", "--without-backup")
        with world({"reaper.ini": b"[reaper]\nfoo=1\n"}) as e:
            run(e, "install")
            shutil.rmtree(e + "/" + I.BACKUPS)
            run(e, "uninstall", "--without-backup")
            T(
                "--without-backup: no preference is left at all",
                rd(e, "reaper.ini").split() == [b"[reaper]", b"foo=1"],
                rd(e, "reaper.ini"),
            )
        T(
            "--without-backup: no size is left, and the piano roll is as in REAPER",
            {get(d, k) for k in ("dockheight", "dockheight_l", "dockheight_r", "lanenamewid")}
            == {None}
            and get(d, "midieditor") == "198281",
            rd(d, "reaper.ini"),
        )
    return rep.end()


def test_rewritten():
    """REAPER writes two of our values in a form of its own: the mouse action 0 as "0 m" when one beside it is changed, and the closed lane of the
    piano roll with the height 9 when the piano roll was open. That is no change by the user"""
    rep = Report("installer rewritten")
    T = rep.check
    import installer.merge

    get = lambda d, p, s, k: I.Ini(rd(d, p)).get(s, k) if os.path.exists(d + "/" + p) else None
    lane = lambda d: get(d, "reaper.ini", "midiedit", "lane0")
    drag = lambda d: get(d, "reaper-mouse.ini", "MM_CTX_AREASEL", "mm_2")

    def session(d, height=b"9"):
        """what REAPER does to them"""
        edit(d, "reaper-mouse.ini", lambda b: re.sub(rb"(?m)^(mm_\d+=0)(\r?)$", rb"\1 m\2", b))
        edit(d, "reaper.ini", lambda b: b.replace(b"lane0=0 -1 0", b"lane0=" + height + b" -1 0"))

    @contextlib.contextmanager
    def up_to_1_0_7():
        """compares as these versions did"""
        now = installer.merge.same_setting
        installer.merge.same_setting = lambda key, a, b: a == b
        try:
            yield
        finally:
            installer.merge.same_setting = now

    mine = {**BASE, "reaper.ini": INI.encode() + b"\n[midiedit]\nlane0=53 -1 0\nnumlanes=1\n"}
    for name, w in (("typical", BASE), ("own lane", mine), *list(WORLDS.items())[:3:2]):
        with world(w) as d:
            a = tree(d)
            run(d, "install", "--variant", "dark13")
            session(d)
            T(
                f"{name}: REAPER wrote them",
                (lane(d), drag(d)) == ("9 -1 0", "0 m"),
                (lane(d), drag(d)),
            )
            c, o = run(d, "status")
            T(f"{name}: status sees no change", c == 0 and "lane0" not in o and "mm_" not in o, o)
            c, o = run(d, "install")
            T(
                f"{name}: an update says nothing about them",
                "9 -1 0" not in o and "=0 m" not in o,
                o,
            )
            session(d)
            c, o = run(d, "uninstall")
            T(f"{name}: uninstall gives every byte back", tree(d) == a and "and stays" not in o, o)
            # two updates by versions that took them for the user's
            with up_to_1_0_7():
                run(d, "install", "--variant", "dark13")
                for variant in ("classic", "dark13"):
                    session(d)
                    run(d, "install", "--variant", variant)
                session(d)
                with tempfile.TemporaryDirectory(prefix="reapertinoinstall-") as e:
                    shutil.copytree(d, e, dirs_exist_ok=True)
                    c, o = run(e, "uninstall")
                    T(
                        f"{name}: older versions left them",
                        (lane(e), drag(e)) == ("9 -1 0", "0 m"),
                        o,
                    )
            c, o = run(d, "uninstall")
            T(
                f"{name}: ... which comes right now",
                tree(d) == a and "lane0" not in o,
                (o, lane(d), drag(d)),
            )
    with world(BASE) as d:
        run(d, "install")
        session(d, b"100")
        c, o = run(d, "uninstall")
        T("an open lane is the user's choice", lane(d) == "100 -1 0" and "lane0=100 -1 0" in o, o)
    # what somebody chose without ReaPertino is his own
    with world(BASE) as d:
        run(d, "install")
        run(d, "uninstall")
        edit(d, "reaper-mouse.ini", lambda b: b + b"[MM_CTX_AREASEL]\nmm_2=0 m\n")
        a = tree(d)
        c, o = run(d, "install")
        T("... no message about a value that means the same", "mm_2" not in o, o)
        run(d, "uninstall")
        T("an action of the user himself stays", tree(d) == a)
    with world(BASE) as d:
        run(d, "install")
        session(d)
        shutil.rmtree(d + "/" + I.BACKUPS)
        run(d, "uninstall", "--without-backup")
        T(
            "--without-backup takes them out too",
            (lane(d), drag(d)) == (None, None),
            (lane(d), drag(d)),
        )
    return rep.end()


def height_of_window(r, title):
    """of a window in one of the dockers, 0 when it is not there"""
    return int(
        r.lua(f"""
            local child, next_one = 5, 2
            local docker = reaper.BR_Win32_GetWindow(reaper.GetMainHwnd(), child)
            while docker do
              local window = reaper.BR_Win32_GetWindow(docker, child)
              while window do
                local _, text = reaper.BR_Win32_GetWindowText(window)
                if text == "{title}" then
                  local _, _, top, _, bottom = reaper.BR_Win32_GetWindowRect(window)
                  return math.abs(bottom - top)
                end
                window = reaper.BR_Win32_GetWindow(window, next_one)
              end
              docker = reaper.BR_Win32_GetWindow(docker, next_one)
            end
            return 0
        """)
    )


def test_lab():
    rep = Report("installer lab")
    T = rep.check
    r = lab(sws=True)
    d = r.dir
    r.put("reaper-kb.ini", KB.encode())
    r.put("Scripts/my.lua", b"x=1")
    edit(d, "Scripts/__startup.lua", lambda b: b.rstrip(b"\n"))
    before = {p: rd(d, p) for p in ("reaper.ini", "reaper-kb.ini", "Scripts/__startup.lua")}
    c, o = run(d, "install")
    T("install", c == 0, o)
    with r:
        T(
            "theme is loaded",
            r.lua("return reaper.GetLastColorThemeFile()").endswith(
                "ColorThemes/ReaPertinoClassic.ReaperThemeZip"
            ),
            r.lua("return reaper.GetLastColorThemeFile()"),
        )
        v = wait(lambda: r.lua('return reaper.GetExtState("ReaPertinoLive","ControlBarState")'))
        T("the control bar helper runs", bool(v))
        val = lambda k: r.lua(
            f'local ok,v=reaper.get_config_var_string("{k}") return ok and v or "?"'
        )
        bad = [
            (k, val(k), x)
            for k, x, h, _ in I.PREFS
            if h == "set" and k[0] != "[" and val(k) not in (str(x), "?")
        ]
        T("preferences are read by REAPER", not bad, bad)
        T(
            "bits",
            int(val("custommenu")) & 9 == 0
            and int(val("midivu")) & 3 == 3
            and int(val("transflags")) & 3 == 3
            and int(val("rulerlayout")) & 32 == 32
            and int(val("midieditor")) & 1152 == 0,
        )
        T("transport is shown", r.lua("return reaper.GetToggleCommandState(40259)") == "1")
        T(
            "the keys work",
            r.lua(
                'local c=reaper.NamedCommandLookup("_RSREAPERTINO_STOP") return c>0 and reaper.CountActionShortcuts(0,c)>0 and "1" or "0"'
            )
            == "1",
        )
        bad = [
            x
            for x in I.mouse()
            if r.lua(f'return reaper.GetMouseModifier("{x[0]}",{x[1][3:]})') != x[2]
        ]
        old = (reaper_version() or (99, 0)) < (7, 65)
        T(
            "the mouse"
            + (", all but the click on a marker, which REAPER has since 7.65" if old else ""),
            [x[0] for x in bad] == ["MM_CTX_REGION_MARKER_CLK"] * old,
            bad,
        )
        # Nobody has moved the edge of the mixer in this REAPER, as after the first start
        steps = 'reaper.Main_OnCommand(reaper.NamedCommandLookup("_RSREAPERTINO_STEPS"),0)'
        r.lua(steps)
        rep.until(
            "a panel at the bottom is high enough from the first day on",
            lambda: height_of_window(r, "Step Sequencer") > 200,
            lambda: height_of_window(r, "Step Sequencer"),
        )
        r.lua(steps)
        c, o = run(d, "install")
        T("refused while REAPER runs", c == 2 and "REAPER is running" in o, o)
        c, o = run(d, "uninstall")
        T("uninstall too", c == 2, o)
        r.scene(mixer=False)
        # makes REAPER rewrite reaper-kb.ini in its own style
        r.lua('reaper.AddRemoveReaScript(true,0,reaper.GetResourcePath().."/Scripts/my.lua",true)')
        r.shot(os.environ.get("REAPERTINO_TEST_SHOT", d + "/shot.png"))

        def between():
            nonlocal o
            kb = rd(d, "reaper-kb.ini")
            T("REAPER rewrote its key file", b"OVERRIDE" in kb)
            c, o = run(d, "status")
            T(
                "status after a session has no missing parts",
                c == 0 and "missing" not in o and "entries were" not in o,
                o,
            )
            if os.environ.get("V"):
                print(o)
            c, o = run(d, "uninstall")
            T("uninstall", c == 0, o)
            if os.environ.get("V"):
                print(o)
            k = rd(d, "reaper-kb.ini").decode()
            T(
                "no own key is left",
                "RSREAPERTINO" not in k and "DISABLED" not in k,
                [x for x in k.split("\n") if "RSREAPERTINO" in x or "DISABLED" in x][:5],
            )
            T(
                "your keys are back",
                "_MYSCRIPT" in k and "40044 0" in k and "RSabc" in k and "KEY 25 123 41000 0" in k,
                k[:800],
            )
            i = I.Ini(rd(d, "reaper.ini"))
            left = [
                k
                for k, *_ in I.PREFS
                if i.get(*I.place(k)) is not None and k not in ("transport_vis",)
            ]
            T(
                "no own setting is left",
                not left and "ReaPertino" not in str(i.get("reaper", "lastthemefn5")),
                (left, i.get("reaper", "lastthemefn5")),
            )
            T(
                "startup is as before",
                rd(d, "Scripts/__startup.lua") == before["Scripts/__startup.lua"],
            )
            l = [
                p + "/" + f
                for p, _, fs in os.walk(d)
                if I.BACKUPS not in p and not p.endswith("/OSC")
                for f in fs
                if "reapertino" in f.lower()
            ]
            T("all files are gone", not l, l[:5])

        restart(r, between)
        T(
            "REAPER starts again with its old look",
            "ReaPertino" not in r.lua("return reaper.GetLastColorThemeFile()")
            and r.lua('return reaper.NamedCommandLookup("_RSREAPERTINO_STOP")') == "0",
        )
    return rep.end()


if __name__ == "__main__":
    if sys.argv[1:2] == ["parts"]:
        sys.exit(test_parts(*sys.argv[2:]))
    a = sys.argv[1:] or [
        "logic",
        "files",
        "systems",
        "trouble",
        "upgrade",
        "named",
        "menubar",
        "toolbars",
        "older",
        "again",
        "rewritten",
        "lab",
        "startup",
    ]
    sys.exit(
        max(
            {
                "logic": test_logic,
                "files": test_files,
                "systems": test_systems,
                "trouble": test_trouble,
                "upgrade": test_upgrade,
                "named": test_named,
                "menubar": test_menubar,
                "toolbars": test_toolbars,
                "older": test_older,
                "again": test_again,
                "rewritten": test_rewritten,
                "lab": test_lab,
                "startup": test_startup,
            }[x]()
            for x in a
        )
    )
