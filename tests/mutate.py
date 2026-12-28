#!/usr/bin/env python3
"""Would a test notice a mistake? Puts one small mistake at a time into a copy of a Lua file and runs the test parts that ran this line.

  python3 tests/mutate.py [--count 60] [--seed 1] [--files reapertino_core.lua] [--functions changing|name ...] [--parts scripts behaviour] [--skip "behaviour logic" ...]
                          [-j 2] [--display 160] [--minutes 60] [--first results] [--json FILE]
  python3 tests/mutate.py --list                                    only shows the mistakes it would make
  python3 tests/mutate.py --from FILE.json --with "test_new.py x"   the mistakes that nobody noticed in an earlier run once more, with a new test file

Mistakes: < and <=, > and >=, == and ~=, true and false, and and or, + and -, a number one too high or too low, another action number, a statement left out, a guard
("if ... then return end") left out. Only in lines that ran according to tests/coverage.py (run that first), never in comments or texts, and the file still compiles.
--functions changing: the functions that change the project, whose code calls edit( ) or edit_regions( ). The mistakes are spread evenly over the functions; the same --seed gives the same ones.

Before a part is used for the first time it runs with the unchanged copy: one that fails there is not used. One part runs with a file that is broken from its first line on, and must
fail. For each mistake the fastest part comes first (--first results: those parts before the others), the first failure ends it. A failed comparison of a value in the "scripts" parts counts at once. Everything else (keys, mouse, time limits) must fail twice, because it can be the busy machine. A part that takes
three times as long as normal counts as failed: an endless loop. A mistake that changes nothing in effect goes into tests/tools/equivalent.tsv with the reason.

The project itself is never changed; each worker has its own copy in --data."""

import argparse, concurrent.futures as F, hashlib, json, os, queue, random, re, subprocess, sys, threading, time

sys.dont_write_bytecode = True
import coverage as V
from luaparse import Parsed
from run_all import PARTS

SAME = V.HERE + "/tools/equivalent.tsv"
FLIP = {
    "<": "<=",
    "<=": "<",
    ">": ">=",
    ">=": ">",
    "==": "~=",
    "~=": "==",
    "true": "false",
    "false": "true",
    "and": "or",
    "or": "and",
    "+": "-",
    "-": "+",
}
KIND = {
    "<": "comparison",
    "<=": "comparison",
    ">": "comparison",
    ">=": "comparison",
    "==": "comparison",
    "~=": "comparison",
    "true": "true/false",
    "false": "true/false",
    "and": "and/or",
    "or": "and/or",
    "+": "+ and -",
    "-": "+ and -",
}
EDITS = ("edit", "edit_regions")
NOT_A_PROJECT = {
    "SetToggleCommandState",
    "RefreshToolbar2",
    "CSurf_OnScroll",
    "kbd_enumerateActions",
    "GetActionShortcutDesc",
    "CountActionShortcuts",
    "GetSetRepeat",
    "defer",
    "GetTrackName",
}


def project(p, i):
    """the 0 of r.CountTracks(0), r.GetTrack(0, n) ...: the open project. REAPER takes any other small number for the same, so no mistake to find there"""
    t = p.toks
    return (
        t[i].text == "0"
        and t[i - 1].text == "("
        and t[i - 3].text == "."
        and t[i - 4].text in ("r", "reaper")
        and t[i - 2].text not in NOT_A_PROJECT
    )


def caller(p, i):
    """the name of the call whose arguments hold token i: main, on, Main_OnCommand ... or ''"""
    d = 0
    while i > 0:
        i -= 1
        t = p.toks[i]
        if t.kind != "op":
            continue
        if t.text in ")}]":
            d += 1
        elif t.text in "({[":
            if d:
                d -= 1
            else:
                return p.toks[i - 1].text if t.text == "(" and p.toks[i - 1].kind == "name" else ""
    return ""


def functions(text):
    """{line: the outer functions on it}"""
    p = Parsed(text)
    o = {}
    for f in p.funcs:
        for t in p.toks[f.i : f.j]:
            o.setdefault(t.line, set()).add(f.top)
    return o


def places(name, text, rng):
    """all mistakes that are possible in this file: {file, function, line, kind, before, after, what}. Each one stays within its line"""
    p = Parsed(text)
    src = text.split("\n")
    starts = [0]
    for l in src:
        starts.append(starts[-1] + len(l) + 1)
    owner = {}
    for f in p.funcs:
        for i in range(f.i, f.j):
            owner[i] = f.top
    changing = {
        f.top
        for f in p.funcs
        for i in range(f.i + 1, f.j - 1)
        if p.toks[i].text in EDITS
        and p.toks[i].kind == "name"
        and p.toks[i + 1].text in ("(",)
        and p.toks[i - 1].text not in ("function", ".")
    }
    ACT = (
        "main",
        "on",
        "Main_OnCommand",
        "Main_OnCommandEx",
        "MIDIEditor_OnCommand",
        "GetToggleCommandState",
        "GetToggleCommandStateEx",
    )
    nums = {}
    for i, t in enumerate(p.toks):
        if t.kind == "num" and t.text.isdigit() and int(t.text) >= 1000:
            c = caller(p, i)
            if c in ACT:
                nums.setdefault(
                    "midi" if c in ("MIDIEditor_OnCommand", "GetToggleCommandStateEx") else "main",
                    {},
                )[i] = t.text
    out = []

    def add(i, line, a, b, new, kind, what):
        x, y = a - starts[line - 1], b - starts[line - 1]
        l = src[line - 1]
        if y <= len(l):
            out.append(
                {
                    "file": name,
                    "function": owner.get(i, "(file)"),
                    "changing": owner.get(i) in changing,
                    "line": line,
                    "kind": kind,
                    "what": what,
                    "before": l,
                    "after": l[:x] + new + l[y:],
                    "at": x,
                }
            )

    for i, t in enumerate(p.toks):
        if t.text in KIND and t.kind in ("op", "key") and (t.kind == "key" or i in p.binary):
            add(i, t.line, t.a, t.b, FLIP[t.text], KIND[t.text], f"{t.text} becomes {FLIP[t.text]}")
        elif t.kind == "num" and not project(p, i):
            k = next((k for k in nums if i in nums[k]), None)
            if k:
                other = sorted(set(nums[k].values()) - {t.text})
                if other:
                    n = rng.choice(other)
                    add(i, t.line, t.a, t.b, n, "action number", f"action {t.text} becomes {n}")
            else:
                v = (
                    float(t.text)
                    if re.search(r"[.eE]", t.text) and not t.text.lower().startswith("0x")
                    else int(t.text, 0)
                )
                n = v + rng.choice((1, -1)) if v >= 1 else v + 1
                n = format(n, ".12g")
                add(
                    i,
                    t.line,
                    t.a,
                    t.b,
                    f"({n})" if n.startswith("-") else n,
                    "number",
                    f"{t.text} becomes {n}",
                )
    for s in p.stats:
        a, b = p.toks[s.i], p.toks[s.j - 1]
        one = a.line == b.line
        if one and s.kind in ("call", "set"):
            add(s.i, a.line, a.a, b.b, "", "left out", "left out: " + text[a.a : b.b][:90])
        elif (
            one
            and s.kind == "if"
            and re.search(r"then return\b[^;]*?end$", text[a.a : b.b])
            and text[a.a : b.b].count(" then ") == 1
        ):
            add(s.i, a.line, a.a, b.b, "", "left out", "guard left out: " + text[a.a : b.b][:90])
    return out


def choose(all_, count, rng):
    """evenly over the functions, and in a function first over the kinds of mistakes"""
    by = {}
    for m in all_:
        by.setdefault((m["file"], m["function"]), {}).setdefault(m["kind"], []).append(m)
    names = sorted(by)
    rng.shuffle(names)
    o = []
    while names and len(o) < count:
        for n in list(names):
            k = rng.choice(sorted(by[n]))
            l = by[n][k]
            o.append(l.pop(rng.randrange(len(l))))
            if not l:
                del by[n][k]
            if not by[n]:
                names.remove(n)
            if len(o) == count:
                break
    return o


def known():
    o = {}
    if os.path.exists(SAME):
        for l in open(SAME, encoding="utf-8"):
            if l.strip() and not l.startswith("#"):
                f, fn, b, a, why = l.rstrip("\n").split("\t")
                o[f, fn, b.strip(), a.strip()] = why
    return o


def compiles(ms, texts, display):
    os.environ["REAPERTINO_TEST_DISPLAY"] = str(display)
    from common import lab

    with lab() as r:
        for m in ms:
            r.put("try.lua", changed(texts[m["file"]], m).encode())
            e = r.lua('local f,e=loadfile(os.getenv("RP_OUT").."/try.lua") return f and "" or e')
            if e:
                m["error"] = e
    return [m for m in ms if "error" not in m]


def changed(text, m):
    l = text.split("\n")
    assert l[m["line"] - 1] == m["before"]
    l[m["line"] - 1] = m["after"]
    return "\n".join(l)


def show(m, w=78):
    """the changed place with some of its line around it"""
    f = lambda s: (
        ("..." if m["at"] > w else "")
        + s[max(0, m["at"] - w) : m["at"] + w].strip()
        + ("..." if len(s) > m["at"] + w else "")
    )
    return f"{m['function']}, {m['file']}:{m['line']}, {m['kind']}: {m['what']}\n      before  {f(m['before'])}\n      after   {f(m['after'])}"


def fingerprint():
    """of everything a part can depend on: our own files, without what git leaves out"""
    h = hashlib.sha256()
    for n in subprocess.run(
        [
            "git",
            "ls-files",
            "-z",
            "scripts",
            "menus",
            "panels",
            "keymap",
            "lab",
            "tests",
            "install.py",
            "installer",
        ],
        cwd=V.ROOT,
        capture_output=True,
        text=True,
    ).stdout.split("\0"):
        if (
            n
            and os.path.isfile(V.ROOT + "/" + n)
            and not n.startswith(("tests/mutate.py", "tests/coverage.py", "tests/tools/"))
        ):
            h.update(n.encode() + b"\0" + open(V.ROOT + "/" + n, "rb").read())
    return h.hexdigest()


def main():
    p = argparse.ArgumentParser(
        description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter
    )
    p.add_argument("--count", type=int, default=60)
    p.add_argument("--seed", type=int, default=1)
    p.add_argument("--files", nargs="+", default=["reapertino_core.lua"])
    p.add_argument("--functions", nargs="+", help="changing, or parts of names")
    p.add_argument(
        "--parts",
        nargs="+",
        default=["scripts", "behaviour"],
        help="parts of names from run_all.py",
    )
    p.add_argument("--skip", nargs="*", default=[])
    p.add_argument("-j", type=int, default=2)
    p.add_argument("--display", type=int, default=160)
    p.add_argument("--minutes", type=float, default=0, help="no new mistake after this time")
    p.add_argument("--data", default=V.default())
    p.add_argument("--json")
    p.add_argument("--list", action="store_true")
    p.add_argument("--from", dest="old")
    p.add_argument(
        "--with",
        dest="extra",
        action="append",
        default=[],
        metavar='"test_x.py part"',
        help="a test that is not in run_all.py or not measured yet: runs for every mistake",
    )
    p.add_argument(
        "--first",
        default="",
        help="parts with this in their name run before the others, for example results; within each group the fastest first",
    )
    p.add_argument(
        "--passed",
        nargs="*",
        default=[],
        metavar="FILE.json",
        help="earlier results on exactly this state of the project: their parts need not run on the unchanged copy again",
    )
    a = p.parse_args()
    rng = random.Random(a.seed)
    t0 = time.time()
    _, who, measured = V.load(a.data)
    src = V.sources()
    same = known()
    cmds = {
        n: c for n, c in PARTS if any(x in n for x in a.parts) and not any(x in n for x in a.skip)
    }
    cmds.update({c: c for c in a.extra})
    texts = {n: open(src[n], encoding="utf-8").read() for n in src if any(f in n for f in a.files)}
    parts_of = lambda m: [
        x for x in cmds if x in a.extra or x in who.get(m["file"], {}).get(m["line"], ())
    ]
    if a.old:
        ms = [
            m
            for m in json.load(open(a.old))["mistakes"]
            if m["result"] == "not noticed"
            and (m["file"], m["function"], m["before"].strip(), m["after"].strip()) not in same
        ]
        texts = {n: open(src[n], encoding="utf-8").read() for n in {m["file"] for m in ms}}
        found = []
        inside = {n: functions(t) for n, t in texts.items()}
        # the lines may have moved since; the same line in another function does not count
        for m in ms:
            at = [
                i + 1
                for i, l in enumerate(texts[m["file"]].split("\n"))
                if l == m["before"] and m["function"] in inside[m["file"]].get(i + 1, ("(file)",))
            ]
            if at:
                m["line"] = min(at, key=lambda i: abs(i - m["line"]))
                found.append(m)
            else:
                print("this line has changed, left out: " + show(m))
        ms = found
    else:
        ms = [m for n in sorted(texts) for m in places(n, texts[n], rng)]
        if a.functions:
            ms = [
                m
                for m in ms
                if any(
                    m["changing"] if f == "changing" else f in m["function"] for f in a.functions
                )
            ]
        ms = [m for m in ms if parts_of(m)]
        equal = [
            m
            for m in ms
            if (m["file"], m["function"], m["before"].strip(), m["after"].strip()) in same
        ]
        ms = [m for m in ms if m not in equal]
        print(
            f"{len(ms)} mistakes possible in {len({m['function'] for m in ms})} functions"
            + (f", {len(equal)} without effect left out" if equal else "")
        )
        ms = choose(ms, a.count, rng)
    n = len(ms)
    ms = compiles(ms, texts, a.display)
    V.guard()
    if len(ms) < n:
        print(f"{n - len(ms)} do not compile, left out")
    if a.list:
        for m in ms:
            print("   " + show(m) + f"\n      parts   {', '.join(parts_of(m))}")
        return 0
    os.makedirs(a.data, exist_ok=True)
    print("copies of the project ...", flush=True)
    copies = [V.copy_project(f"{os.path.abspath(a.data)}/worker-{i}") for i in range(a.j)]
    slots = queue.Queue()
    [slots.put(i) for i in range(a.j)]
    lock = threading.Lock()
    state = fingerprint()
    normal = {}
    bad = set()
    once = {x: threading.Lock() for x in cmds}
    for f in a.passed:
        d = json.load(open(f))
        if d.get("state") == state:
            normal.update({x: t for x, t in d["parts"].items() if x in cmds})
        else:
            print(
                f"{f}: from another state of the project, its parts run on the unchanged copy again"
            )

    def base(x, s):
        """does part x pass on the unchanged copy s? Tried when a mistake needs it for the first time"""
        with once[x]:
            if x in normal:
                return True
            if x in bad:
                return False
            for _ in range(2):  # a busy machine: once more
                ok, out, sec = V.run_part(copies[s], cmds[x], a.display + 10 * s, 900)
                if ok:
                    normal[x] = sec
                    break
            else:
                bad.add(x)
            print(
                f"  the unchanged copy {'passes' if ok else 'FAILS, not used:'}  {x:22} {sec:4.0f} s  {V.last_line(out)}",
                flush=True,
            )
            return bool(ok)

    order = lambda x: (
        not a.first or a.first not in x,
        normal.get(x) or measured.get(x, {}).get("seconds", 999),
    )

    # the other way round: a file that only ends in an error must be noticed, else the parts do not
    # run our copy
    def control(name):
        x = next(
            (
                x
                for x in sorted(
                    {x for m in ms if m["file"] == name for x in parts_of(m)}, key=order
                )
                if base(x, 0)
            ),
            None,
        )
        if not x:
            return
        f = copies[0] + src[name][len(V.ROOT) :]
        open(f, "w", encoding="utf-8").write('error("control mistake") ' + texts[name])
        try:
            ok, out, _ = V.run_part(
                copies[0],
                cmds[x],
                a.display,
                normal[x] * 3 + 30,
                stop=lambda l: l.lstrip().startswith("FAIL "),
            )
        finally:
            open(f, "w", encoding="utf-8").write(texts[name])
        if ok:
            raise SystemExit(
                f"{x} does not notice that {name} is broken from its first line on: it does not run the copy, so nothing here would count"
            )
        print(f"  control: {x} notices a broken {name}", flush=True)

    for n in sorted({m["file"] for m in ms}):
        control(n)
    done = []

    def save():
        json.dump(
            {
                "state": state,
                "seed": a.seed,
                "files": a.files,
                "functions": a.functions,
                "parts": normal,
                "mistakes": sorted(done, key=lambda m: (m["file"], m["line"])),
            },
            open(a.json or a.data + "/mutate.json", "w"),
            indent=1,
            ensure_ascii=False,
        )

    def one(m):
        if a.minutes and time.time() - t0 > a.minutes * 60:
            return
        s = slots.get()
        c = copies[s]
        t = time.time()
        f = c + src[m["file"]][len(V.ROOT) :]
        m.update(result="not noticed", by=None, ran=[], doubt=[])
        try:
            for x in sorted(parts_of(m), key=order):
                open(f, "w", encoding="utf-8").write(texts[m["file"]])
                if not base(x, s):
                    continue
                open(f, "w", encoding="utf-8").write(changed(texts[m["file"]], m))
                limit = normal[x] * 3 + 30
                m["ran"].append(x)
                why = []
                for _ in range(2):
                    ok, out, _ = V.run_part(
                        c,
                        cmds[x],
                        a.display + 10 * s,
                        limit,
                        stop=lambda l: l.lstrip().startswith("FAIL "),
                    )
                    if ok:
                        break
                    fail = [l.strip() for l in out.split("\n") if l.lstrip().startswith("FAIL ")]
                    last = (out.strip().split("\n") or [""])[-1]
                    why.append(
                        "takes too long: an endless loop?"
                        if ok is None
                        else fail[0]
                        if fail
                        else last
                    )
                    if (
                        fail
                        and x.startswith("scripts ")
                        and "no answer" not in out
                        and "TimeoutError" not in out
                    ):
                        ok = False
                        why.append(why[0])
                        break
                if len(why) == 2:
                    m.update(result="noticed", by=x, failure=why[0][:400])
                    break
                if why:
                    m["doubt"].append([x, why[0][:400]])
            if not m["ran"]:
                m["result"] = "not tried"
        finally:
            open(f, "w", encoding="utf-8").write(texts[m["file"]])
            slots.put(s)
        m["seconds"] = round(time.time() - t)
        with lock:
            done.append(m)
            save()
            print(
                f"{len(done):3}/{len(ms)} {m['result']:11} {m['seconds']:4} s  {show(m)}\n      "
                + (
                    f"by {m['by']}: {m['failure'][:160]}"
                    if m["by"]
                    else f"ran: {', '.join(m['ran'])}"
                    + (f"; failed only once: {m['doubt']}" if m["doubt"] else "")
                ),
                flush=True,
            )

    print("the mistakes:", flush=True)
    with F.ThreadPoolExecutor(a.j) as ex:
        list(ex.map(one, ms))
    tried = [m for m in done if m["result"] != "not tried"]
    seen = [m for m in tried if m["result"] == "noticed"]
    save()
    print(
        f"\n{len(seen)} of {len(tried)} mistakes noticed"
        + (f", {100 * len(seen) / len(tried):.0f} %" if tried else "")
        + (f". {len(ms) - len(tried)} not tried (time or no part)" if len(ms) > len(tried) else "")
        + f". {(time.time() - t0) / 60:.0f} minutes"
    )
    for m in sorted(tried, key=lambda m: (m["file"], m["line"])):
        if m["result"] != "noticed":
            print("NOT NOTICED  " + show(m))
    print("all of it: " + (a.json or a.data + "/mutate.json"))
    return 0


if __name__ == "__main__":
    sys.exit(main())
