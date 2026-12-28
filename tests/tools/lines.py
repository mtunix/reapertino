"""Which lines of a Lua file can run at all: read out of what REAPER's own compiler makes of it (string.dump, Lua 5.4)."""

import struct


class Reader:
    def __init__(s, b):
        s.b = b
        s.i = 0

    def byte(s):
        s.i += 1
        return s.b[s.i - 1]

    def var(s):
        x = 0
        while True:
            c = s.byte()
            x = x << 7 | c & 127
            if c & 128:
                return x

    def text(s):
        n = s.var()
        if n:
            s.i += n - 1


def func(r, out):
    r.text()
    first = r.var()
    last = r.var()
    vararg = (r.byte(), r.byte(), r.byte())[1]
    # code
    n = r.var()
    r.i += 4 * n
    for _ in range(r.var()):  # constants
        t = r.byte()
        if t in (3, 19):
            r.i += 8
        elif t in (4, 20):
            r.text()
    # upvalues
    n = r.var()
    r.i += 3 * n
    for _ in range(r.var()):
        func(r, out)
    steps = [struct.unpack("b", bytes([r.byte()]))[0] for _ in range(r.var())]
    fixed = {}
    for _ in range(r.var()):
        p = r.var()
        fixed[p] = r.var()
    # names of locals
    for _ in range(r.var()):
        r.text()
        r.var()
        r.var()
    # names of upvalues
    for _ in range(r.var()):
        r.text()
    line = first
    lines = set()
    for pc, d in enumerate(steps):
        line = fixed[pc] if d == -128 else line + d
        # the first step of a file belongs to no line
        if not (vararg and pc == 0):
            lines.add(line)
    out.append((first, last, lines))


def parse(b):
    """[(first line, last line, {lines that can run})] for each function, the file itself has 0 as its first line"""
    if b[:5] != b"\x1bLua\x54":
        raise ValueError("not Lua 5.4")
    r = Reader(b)
    r.i = 4 + 1 + 1 + 6 + 3 + 8 + 8 + 1
    o = []
    func(r, o)
    if r.i != len(b):
        raise ValueError(f"read {r.i} of {len(b)} bytes")
    return o
