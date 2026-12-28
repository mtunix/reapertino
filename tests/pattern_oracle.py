"""The notes of a pattern once more, calculated in a different way than in scripts/reapertino_pattern.lua: slowly, step by step from the very beginning, with exact fractions.
Written from the description of the rules, so that a mistake in one of the two shows up."""

from fractions import Fraction as F
import math, random

M = (1 << 64) - 1


def mix(x):
    x = (x + 0x9E3779B97F4A7C15) & M
    x = ((x ^ x >> 30) * 0xBF58476D1CE4E5B9) & M
    x = ((x ^ x >> 27) * 0x94D049BB133111EB) & M
    return x ^ x >> 31


def dice(*v):
    h = mix(v[0] & M)
    for x in v[1:]:
        h = mix(h ^ (x & M))
    return h >> 1


FIELDS = dict(
    vel=("v", 100, 1, 127),
    gate=("g", 100, 1, 100),
    note=("n", 0, -127, 127),
    oct=("o", 0, -4, 4),
    rep=("r", 1, 1, 16),
    chance=("c", 100, 0, 100),
    off=("f", 0, -50, 50),
    val=("w", 64, 0, 127),
    it=("i", 1, 1, 16),
    cyc=("y", 2, 1, 16),
    ramp=("a", 0, -100, 100),
    curve=("u", 0, -100, 100),
    dist=("d", 0, -100, 100),
)
RATES = [
    15360,
    7680,
    3840,
    1920,
    960,
    480,
    240,
    120,
    60,
    2560,
    1280,
    640,
    320,
    160,
    80,
    5760,
    2880,
    1440,
    720,
    360,
    180,
    90,
]
MODES = ["fwd", "rev", "ping", "pend", "wander", "shuffle", "random"]


def text(P):
    """as the engine stores it"""
    f = lambda d, keys: ";".join(
        f"{k}={'yes' if d[k] is True else d[k]}"
        for k in keys
        if d.get(k) is not None and d.get(k) is not False
    )
    o = ["1", f(P, ("len", "rate", "mode", "swing", "div", "legato", "ch", "slide", "seed", "ids"))]
    for r in P["rows"]:
        st = []
        for i, s in sorted(r["steps"].items()):
            t = (
                f"{i}"
                + ("x" if s.get("on") else "")
                + ("t" if s.get("tie") else "")
                + ("k" if s.get("skip") else "")
                + (f"R{s['rate']}" if s.get("rate") else "")
                + (f"C{s['cond']}." if s.get("cond") else "")
            )
            st.append(
                t + "".join(l + str(s[k]) for k, (l, n, _, _) in FIELDS.items() if s.get(k, n) != n)
            )
        o.append(
            f(r, ("id", "kind", "num", "mute", "solo", "rate", "mode", "a", "b", "ch", "slide"))
            + ":"
            + ",".join(st)
        )
    return "|".join(o)


def val(s, k):
    return s.get(k, FIELDS[k][1])


def rnd(x):
    return math.floor(x + F(1, 2))


def blocks(P, r):
    """the steps of the loop, tied ones together, without the skipped ones: [(first step, length)]"""
    a = r.get("a") or 1
    b = max(a, min(P["len"], r.get("b") or P["len"]))
    o = []
    group = []
    for i in range(a, b + 1):
        group.append(i)
        if i == b or not r["steps"].get(i, {}).get("tie"):
            l = [j for j in group if not r["steps"].get(j, {}).get("skip")]
            if l:
                o.append(
                    (
                        l[0],
                        sum(
                            r["steps"].get(j, {}).get("rate") or r.get("rate") or P["rate"]
                            for j in l
                        ),
                    )
                )
            group = []
    return o


def sequence(P, r):
    """what is played, without end: (step, length, pass, number or None)"""
    B = blocks(P, r)
    n = len(B)
    mode = r.get("mode") or P["mode"]
    seed, rid = P["seed"], r["id"]
    k = 0
    p = 0
    if not n:
        return
    if mode == "wander":
        at = 0
        while True:
            yield (*B[at], k // n, k)
            k += 1
            if n > 1:
                at = (
                    1
                    if at == 0
                    else n - 2
                    if at == n - 1
                    else at + (1 if dice(seed, rid, 2, k, 0) % 2 else -1)
                )
    while mode == "random":
        yield (*B[dice(seed, rid, 4, k, 0) % n], k // n, k)
        k += 1
    while True:
        l = list(B)
        if mode == "shuffle":
            for i in range(n, 1, -1):
                j = dice(seed, rid, 3, p, i) % i
                l[i - 1], l[j] = l[j], l[i - 1]
        elif mode == "rev":
            l = l[::-1]
        elif mode == "ping" and p % 2:
            l = l[::-1]
        elif mode == "pend" and p % 2:
            l = l[::-1][1:-1]
        for b in l:
            yield (*b, p, None)
        p += 1


def notes(P, W):
    """W: phase, len, eff (a Fraction), stop, lead -> [(start, end, channel, pitch, velocity)], [(place, message, curve)]"""
    m = W["eff"] / 960
    phase, size = W["phase"], W["len"]
    solo = any(r.get("solo") for r in P["rows"])
    raw = []
    auto = []
    for ri, r in enumerate(P["rows"]):
        if r.get("mute") or solo and not r.get("solo"):
            continue
        ch = (r.get("ch") or P["ch"]) - 1
        rate = r.get("rate") or P["rate"]
        tri = rate in (2560, 1280, 640, 320, 160, 80)
        sw = F(P["swing"], 50)

        def warp(x):
            if P["swing"] == 50 or tri:
                return x
            g = P["div"]
            k = math.floor(x / (2 * g)) * 2 * g
            y = x - k
            return k + (y * sw if y < g else g * sw + (y - g) * (2 - sw))

        place = lambda x: rnd(warp(F(x)) * m) - phase
        played = []
        t = 0
        for i, d, p, k in sequence(P, r):
            if place(t) >= size and t >= W["stop"]:
                break
            played.append((t, i, d, p, k))
            t += d
        last = [p for t, i, d, p, k in played if t < W["stop"]][-1:] or [-1]
        slide = r.get("slide")
        slide = P["slide"] if slide is None else slide
        for t, i, d, p, k in played:
            s = r["steps"].get(i, {})
            if not s.get("on") or place(t) >= size:
                continue
            c = s.get("cond")
            if (
                c == "first"
                and p
                or c == "last"
                and p != last[0]
                or c == "cycle"
                and p % val(s, "cyc") + 1 != val(s, "it")
            ):
                continue
            if val(s, "chance") < 100 and dice(
                P["seed"], r["id"], 5, i if k is None else i + 256, p if k is None else k
            ) % 100 >= val(s, "chance"):
                continue
            begin = t + F(d * val(s, "off"), 100)
            inside = place(t) >= 0
            if r["kind"] != "note":
                x = place(begin)
                x = max(x, 0) if inside else place(t)
                if x < size:
                    auto.append((x, ri, r, val(s, "val"), slide, ch))
                continue
            n = val(s, "rep")
            cut = [
                F(j, n) + F(val(s, "dist"), 100) * F(3, 4) * F(j, n) * (1 - F(j, n))
                for j in range(n + 1)
            ]
            pitch = r["num"] + val(s, "note") + 12 * val(s, "oct")
            while pitch > 127:
                pitch -= 12
            while pitch < 0:
                pitch += 12
            for j in range(n):
                a = begin + d * cut[j]
                b = a + d * (cut[j + 1] - cut[j]) * F(val(s, "gate"), 100)
                a, b = place(a), place(b)
                if P["legato"] and val(s, "gate") == 100:
                    b += 1
                if inside:
                    b = max(b, 1)
                    a = max(a, 0)
                b = max(b, a + 1)
                if a < 0 < b and W["lead"]:
                    a = 0
                if not 0 <= a < size:
                    continue
                v = val(s, "vel")
                if n > 1 and val(s, "ramp"):
                    x = F(j, n - 1)
                    x = x - F(val(s, "curve"), 100) * x * (1 - x)
                    q = F(abs(val(s, "ramp")), 100)
                    v = max(1, min(127, rnd(v * (1 - q * (x if val(s, "ramp") < 0 else 1 - x)))))
                raw.append([a, min(b, size), ch, pitch, v])
    out = []
    for key in {(x[2], x[3]) for x in raw}:
        l = [x for x in raw if (x[2], x[3]) == key]
        starts = sorted({x[0] for x in l})
        for q, a in enumerate(starts):
            here = [x for x in l if x[0] == a]
            b = max(x[1] for x in here)
            if q + 1 < len(starts):
                b = min(b, starts[q + 1])
            out.append((a, b, *key, max(x[4] for x in here)))
    ev = []
    for lane in {(x[2]["kind"], x[5], x[2]["num"] if x[2]["kind"] == "cc" else 0) for x in auto}:
        l = [
            x
            for x in auto
            if (x[2]["kind"], x[5], x[2]["num"] if x[2]["kind"] == "cc" else 0) == lane
        ]
        at = {}
        # the lowest row counts
        for x in sorted(l, key=lambda x: x[1]):
            at[x[0]] = x
        early = [t for t in at if t < 0]
        if early and 0 not in at:
            at[0] = at[max(early)]
        times = sorted(t for t in at if t >= 0)
        for q, t in enumerate(times):
            _, _, r, v, slide, ch = at[t]
            kind = r["kind"]
            if kind == "cc":
                msg = bytes((0xB0 | ch, r["num"], v))
            elif kind == "press":
                msg = bytes((0xD0 | ch, v))
            else:
                b = max(0, min(16383, 8191 + 8192 if v == 127 else v * 128))
                msg = bytes((0xE0 | ch, b & 127, b >> 7))
            ev.append(
                (
                    t,
                    msg.hex(),
                    16
                    if slide
                    and q + 1 < len(times)
                    and not (kind == "cc" and (r["num"] == 0 or 32 <= r["num"] < 64))
                    else 0,
                )
            )
    return sorted(out, key=lambda x: (x[0], x[2], x[3])), sorted(ev)


def pattern(R, wild=True):
    """a random one"""
    P = dict(
        len=R.choice([1, 2, 3, 5, 7, 12, 14, 16, 16, 16, 24, 32, 48, 64]),
        rate=R.choice(RATES if R.random() < 0.4 else [240, 240, 480, 120, 160, 60]),
        mode=R.choice(MODES) if R.random() < 0.4 else "fwd",
        swing=R.choice([50, 50, 50, 51, 57, 62, 66, 75]),
        div=R.choice([240, 480]),
        legato=R.random() < 0.2,
        ch=R.choice([1, 1, 10, 16]),
        slide=R.random() < 0.3,
        seed=R.randrange(1, 1 << 31),
        ids=0,
        rows=[],
    )
    for n in range(R.choice([0, 1, 1, 2, 3, 4, 6])):
        P["ids"] += R.choice([1, 1, 2])
        r = dict(
            id=P["ids"],
            kind=R.choice(["note"] * 6 + ["cc", "bend", "press"]),
            num=R.choice([36, 36, 38, 42, 60, 0, 32, 127, R.randrange(128)]),
            mute=R.random() < 0.08,
            solo=R.random() < 0.06,
            steps={},
        )
        if r["kind"] == "cc":
            r["num"] = min(r["num"], 119)
        if R.random() < 0.25:
            r["rate"] = R.choice(RATES) if R.random() < 0.5 else R.choice([240, 320, 120])
        if R.random() < 0.35:
            r["mode"] = R.choice(MODES)
        if R.random() < 0.3:
            r["a"] = R.randrange(1, 65)
        if R.random() < 0.35:
            r["b"] = R.randrange(1, 65)
        if R.random() < 0.15:
            r["ch"] = R.randrange(1, 17)
        if R.random() < 0.2:
            r["slide"] = True
        dense = R.choice([0.2, 0.5, 0.9])
        for i in range(1, P["len"] + 1):
            if R.random() > dense:
                continue
            s = dict(
                on=R.random() < 0.85,
                tie=R.random() < R.choice([0, 0.15]),
                skip=R.random() < R.choice([0, 0.1]),
            )
            if R.random() < 0.06:
                s["rate"] = R.choice(RATES)
            if R.random() < 0.1:
                s["cond"] = R.choice(["cycle", "first", "last"])
            for k, (_, _, lo, hi) in FIELDS.items():
                if R.random() < (0.12 if wild else 0.03):
                    s[k] = R.randint(lo, hi)
            if s.get("note") and R.random() < 0.7:
                s["note"] = R.randint(-12, 12)
            r["steps"][i] = s
        P["rows"].append(r)
    return P


def window(R, P):
    eff = R.choice([F(960)] * 5 + [F(1440), F(480), F(1280), F(640), F(96), F(1056), F(720)])
    cyc = max(1, rnd(P["len"] * P["rate"] * eff / 960))
    size = max(1, cyc * R.choice([1, 1, 1, 2, 3, 5]))
    if size > 400000:
        size = R.randint(1, 20000)
    phase = R.choice([0, 0, 0, R.randrange(0, 3 * size + 1)])
    size = R.choice([size, size, R.randint(1, size)])
    return dict(
        phase=phase,
        len=size,
        eff=eff,
        stop=max(1, rnd((phase + R.choice([size, R.randint(1, size)])) * 960 / eff)),
        lead=R.random() < 0.5,
    )


RUNNER = """local E=dofile(SRC) local f=io.open(IN) local g=io.open(OUT,"w") local t0=os.clock()
for l in f:lines() do local s,p,n,e,st,ld=l:match("^([^\\t]*)\\t(%S+) (%S+) (%S+) (%S+) (%S+)$") local P=E.decode(s)
  if E.encode(P,true)~=E.encode(E.decode(E.encode(P,true)),true) then g:write("TEXT ") end
  local a,b=E.make(P,{phase=math.tointeger(tonumber(p)),len=math.tointeger(tonumber(n)),eff=tonumber(e),stop=math.tointeger(tonumber(st)),lead=ld=="1"}) local o={}
  for _,n in ipairs(a) do o[#o+1]=n.a..","..n.b..","..n.c..","..n.p..","..n.v end o[#o+1]=";"
  for _,e in ipairs(b) do o[#o+1]=e.t..","..(e.m:gsub(".",function(c) return ("%02x"):format(c:byte()) end))..","..e.f end
  g:write(table.concat(o," "),"\\n") end g:close() return ("%.2f"):format(os.clock()-t0)"""


def line(P, W):
    return f"{text(P)}\t{W['phase']} {W['len']} {float(W['eff'])!r} {W['stop']} {int(W['lead'])}"


def parse(l):
    a, b = l.rstrip("\n").split(";")
    return [tuple(map(int, x.split(","))) for x in a.split()], [
        (int(x.split(",")[0]), x.split(",")[1], int(x.split(",")[2])) for x in b.split()
    ]
