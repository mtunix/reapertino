#!/usr/bin/env python3
"""The tools coverage.py and mutate.py themselves, without a REAPER: python3 tests/test_tools.py"""

import os, random, sys, tempfile

sys.dont_write_bytecode = True
import coverage as V, mutate as M
from common import Report
from luaparse import Parsed

T = Report("tools")
LUA = """-- a < b and true, not to be touched
local s, n = "x < y and 1 -- no comment", 3 --[[ 1 + 1
2 == 2 ]] local long = [==[ true ]] and ]==]
local function edit(name, fn) fn() end
function L.move(a, b)
  if not a then return end; r.CountTracks(0); r.SetToggleCommandState(0, a)
  if a <= b and n > 0 then main(a and 40012 or 40013); r.Main_OnCommand(41000, 0) end
  local neg = -1; for i = 1, #a - 1 do t[i] = {k = i, [2] = function(x) return x // 2 end; "z"} end
  edit("Move", function() if a.z then return false end r.Set{a}; obj:call"x" (a or b)(1); t.x, t.y = 1, 2 end)
end
function L.look(a) local x <const> = a.b[1]:c(); goto done; ::done:: return x == 0x1F, 1e-3, ... end
L.table = {go = function() repeat n = n + 1 until n >= 5; while true do break end end}
"""
try:
    p = Parsed(LUA)
except SyntaxError as e:
    p = None
    T.check("the file is read", False, e)
if p:
    T.check(
        "functions and the one that holds them",
        [(f.name, f.top) for f in p.funcs]
        == [
            ("edit", "edit"),
            ("L.move", "L.move"),
            ("t[i]", "L.move"),
            ("(function)", "L.move"),
            ("L.look", "L.look"),
            ("go", "go"),
        ],
        [(f.name, f.top) for f in p.funcs],
    )
    ms = M.places("x.lua", LUA, random.Random(1))
    what = [(m["line"], m["what"]) for m in ms]
    lines = LUA.split("\n")
    T.check(
        "nothing in comments and texts",
        not any(m["line"] in (1, 3) for m in ms)
        and not any("x < y" not in m["after"] for m in ms if m["line"] == 2),
        what,
    )
    T.check(
        "each line belongs to its own function, a line that is there twice is not mixed up",
        (at := M.functions(LUA)).get(9) == {"L.move"} and at.get(11) == {"L.look"} and 13 not in at,
        at,
    )
    T.check(
        "a sign in front of a number is no minus",
        sum(l == 8 and w == "- becomes +" for l, w in what) == 1,
        what,
    )
    T.check(
        "all kinds are there",
        {m["kind"] for m in ms}
        == {"comparison", "true/false", "and/or", "+ and -", "number", "action number", "left out"},
        {m["kind"] for m in ms},
    )
    T.check(
        "a command number becomes another one of the same file",
        all(
            m["what"].split()[-1] in ("40012", "40013", "41000")
            and m["what"].split()[1] != m["what"].split()[-1]
            for m in ms
            if m["kind"] == "action number"
        )
        and sum(m["kind"] == "action number" for m in ms) == 3,
    )
    T.check(
        "the 0 that means the open project stays, another 0 does not",
        sum(m["line"] == 6 and m["kind"] == "number" for m in ms) == 1,
        [w for l, w in what if l == 6],
    )
    T.check(
        '"return false" in edit( ) is a place too: an undo step for nothing takes Redo away',
        any(l == 9 and w == "false becomes true" for l, w in what),
    )
    T.check(
        "a guard is left out, a longer if is not",
        [w for l, w in what if "guard" in w]
        == [
            "guard left out: if not a then return end",
            "guard left out: if a.z then return false end",
        ],
        [w for l, w in what if "guard" in w],
    )
    T.check(
        "only the function with edit( ) changes the project",
        {m["function"] for m in ms if m["changing"]} == {"L.move"},
        {m["function"] for m in ms if m["changing"]},
    )
    bad = []
    for m in ms:
        t = M.changed(LUA, m)
        try:
            Parsed(t)
        except SyntaxError as e:
            bad.append((m["what"], str(e)))
        if (
            t == LUA
            or t.count("\n") != LUA.count("\n")
            or sum(a != b for a, b in zip(t.split("\n"), lines)) != 1
        ):
            bad.append((m["what"], "not one changed line"))
    T.check(
        f"each of the {len(ms)} mistakes changes one line and the rest is still Lua",
        not bad,
        bad[:3],
    )
    a, b = [
        M.choose(M.places("x.lua", LUA, random.Random(7)), 9, random.Random(7)) for _ in range(2)
    ]
    T.check("the same start number, the same mistakes", a == b)
    T.check(
        "spread over the functions",
        len({m["function"] for m in a}) >= 4,
        [m["function"] for m in a],
    )
for t in ("if a then", "x = = 1", "f(", "return 1 2", "local 5"):
    try:
        Parsed(t)
        T.check(f"no Lua: {t}", False)
    except (SyntaxError, IndexError):
        T.check(f"no Lua: {t}", True)
src = V.sources()
n = 0
for f, q in src.items():
    try:
        Parsed(open(q, encoding="utf-8").read())
        n += 1
    except SyntaxError as e:
        T.check(f"{f} can be read", False, e)
T.check(
    "a line that has moved keeps what was measured, a changed one does not",
    V.same_lines("a\nb\nc", "new\na\nB\nc") == {1: 2, 3: 4},
    V.same_lines("a\nb\nc", "new\na\nB\nc"),
)
T.check("all our files can be read", n == len(src) > 200, (n, len(src)))
with tempfile.TemporaryDirectory() as d:
    before = {
        q: V.sha(q) for q in [*src.values(), V.ROOT + "/lab/lab.py", V.ROOT + "/keymap/build.py"]
    }
    c = V.recorded(d + "/copy")
    new = V.sources(c)
    T.check(
        "the recorder goes into the copy, the project stays",
        all(V.sha(q) == s for q, s in before.items())
        and sum("reapertino_cov.lua" in open(q, encoding="utf-8").read() for q in new.values())
        > 240
        and "reapertino_cov.lua" in open(c + "/lab/lab.py").read(),
    )
    T.check(
        "the numbers of the lines stay",
        all(
            open(q, encoding="utf-8").read().count("\n")
            == open(new[f], encoding="utf-8").read().count("\n")
            for f, q in src.items()
        ),
    )
    import subprocess

    p = subprocess.run(
        [sys.executable, "-B", c + "/tests/check_mapping.py"], capture_output=True, text=True
    )
    T.check(
        "the copy passes the check of the key map",
        p.returncode == 0,
        p.stdout[-300:] + p.stderr[-300:],
    )
sys.exit(T.end())
