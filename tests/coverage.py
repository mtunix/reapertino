#!/usr/bin/env python3
"""Which lines of our Lua files run during the tests, and which test part ran them.

  python3 tests/coverage.py run [part of a name ...] [-j 2] [--display 160]    runs parts of run_all.py (without a name: all) and keeps what ran
  python3 tests/coverage.py report [--missing] [--files core ...]              lines per file; --missing: also each line that never ran
  python3 tests/coverage.py report --join                                      also what was measured with an earlier version of a file, for the lines that are the same today
  python3 tests/coverage.py who reapertino_core.lua:157                             the parts that ran this line

The project itself is never changed: a recorder (tests/tools/reapertino_cov.lua) goes into a copy of it, in the folder --data (default $TMPDIR/reapertino-coverage).
A later run adds to the earlier ones, and a part that failed runs twice, both count; what was measured with another version of a file does not count any more.

Three limits: the recorder makes our panels slow, so a part that fails here is no failure of the product (run_all.py tells that), but its lines may be too few.
A line counts as run when its first half ran. And that a line ran does not say that a test would notice a mistake in it: tests/mutate.py tells that."""

import argparse, concurrent.futures as F, difflib, glob, hashlib, json, os, queue, re, shutil, signal, subprocess, sys, tempfile, threading, time

sys.dont_write_bytecode = True
HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(HERE)
sys.path[:0] = [HERE, HERE + "/tools"]
from run_all import PARTS

START = "reaper.get_action_context()"
BAR = "menus/reapertino_control_bar_state.lua"


def default():
    return os.path.join(tempfile.gettempdir(), "reapertino-coverage")


def sha(p):
    return hashlib.sha1(open(p, "rb").read()).hexdigest()


def sources(root=ROOT):
    """{name: path} of our Lua files"""
    return {
        os.path.basename(p): p
        for p in sorted(glob.glob(root + "/scripts/reapertino_*.lua")) + [root + "/" + BAR]
    }


def copy_project(dst):
    """a copy of the project to change things in"""
    if os.path.exists(dst):
        shutil.rmtree(dst)
    shutil.copytree(
        ROOT, dst, symlinks=True, ignore=lambda d, n: [x for x in n if x in (".git", "__pycache__")]
    )
    return dst


def swap(path, old, new):
    s = open(path, encoding="utf-8").read()
    if old not in s:
        raise SystemExit(
            f"coverage: {path} does not hold {old!r} any more, the recorder has no place"
        )
    open(path, "w", encoding="utf-8").write(s.replace(old, new, 1))


def recorded(dst):
    """the copy with the recorder: in the small files of the commands and what writes them, in the helper of the control bar, and in the lab, because some tests load our files themselves"""
    copy_project(dst)
    call = f'dofile("{dst}/tests/tools/reapertino_cov.lua")'
    n = 0
    for p in [dst + "/keymap/build.py", *glob.glob(dst + "/scripts/reapertino_*.lua")]:
        if START in open(p, encoding="utf-8").read():
            swap(p, START, START + " " + call)
            n += 1
    if n < 100:
        raise SystemExit(f"coverage: only {n} small command files found")
    # on the same line: the numbers stay
    p = dst + "/" + BAR
    s = open(p, encoding="utf-8").read()
    open(p, "w", encoding="utf-8").write(call + " " + s)
    swap(dst + "/lab/lab.py", 'BRIDGE = r"""\n', f'BRIDGE = r"""\npcall(function() {call} end)\n')
    return dst


def runnable(root, display):
    """{file: [[first, last, [lines]] per function]}"""
    os.environ["REAPERTINO_TEST_DISPLAY"] = str(display)
    from common import lab
    import lines

    with lab() as r:
        return {
            n: [
                (a, b, sorted(l))
                for a, b, l in lines.parse(
                    bytes.fromhex(
                        r.lua(
                            f'local s=string.dump(assert(loadfile("{p}"))) return (s:gsub(".",function(c) return string.format("%02x",c:byte()) end))',
                            timeout=60,
                        )
                    )
                )
            ]
            for n, p in sources(root).items()
        }


def tidy(tmp, display):
    """after a part that was stopped the hard way: ends the REAPERs that still run on a folder in tmp, removes tmp and the locks of displays whose Xvfb is gone"""
    for p in glob.glob("/proc/[0-9]*/cmdline"):
        try:
            if (tmp + "/").encode() in open(p, "rb").read():
                os.kill(int(p.split("/")[2]), signal.SIGKILL)
        except (OSError, ValueError):
            pass
    shutil.rmtree(tmp, ignore_errors=True)
    for n in range(display, display + 10):
        try:
            pid = int(open(f"/tmp/.X{n}-lock").read())
        except (OSError, ValueError):
            continue
        if not os.path.exists(f"/proc/{pid}"):
            [
                os.path.exists(q) and os.remove(q)
                for q in (f"/tmp/.X{n}-lock", f"/tmp/.X11-unix/X{n}")
            ]


# STOP: the threads must not start their next part while the stop waits for this one
RUNNING = {}
STOP = threading.Event()


def guard():
    """Ctrl+C or a stop from outside also ends the parts that run, with their REAPERs"""

    def stop(*_):
        STOP.set()
        now = list(RUNNING.items())
        [p.terminate() for p, _ in now]
        for p, (tmp, display) in now:
            try:
                p.wait(10)
            except subprocess.TimeoutExpired:
                pass
            try:
                os.killpg(p.pid, signal.SIGKILL)
            except ProcessLookupError:
                pass
            tidy(tmp, display)
        os._exit(130)

    signal.signal(signal.SIGINT, stop)
    signal.signal(signal.SIGTERM, stop)


def run_part(root, cmd, display, limit, env=(), stop=None):
    """runs one part in its own process group and its own folder for temporary files. Returns (passed, output, seconds); passed is None after the time limit.
    stop(line): True ends it at once"""
    while STOP.is_set():
        time.sleep(1)
    t = time.time()
    tmp = tempfile.mkdtemp(prefix="reapertinopart-")
    late = []
    p = subprocess.Popen(
        [sys.executable, "-B", "-u", *cmd.split()],
        cwd=root + "/tests",
        stdout=subprocess.PIPE,
        stderr=subprocess.STDOUT,
        text=True,
        errors="replace",
        start_new_session=True,
        env=dict(os.environ, TMPDIR=tmp, REAPERTINO_TEST_DISPLAY=str(display), **dict(env)),
    )
    RUNNING[p] = tmp, display

    def end(why):
        if why:
            late.append(why)
        p.terminate()  # common.py closes its REAPER then
        try:
            p.wait(10)
        except subprocess.TimeoutExpired:
            pass
        # and what it left, for example its Xvfb
        try:
            os.killpg(p.pid, signal.SIGKILL)
        except ProcessLookupError:
            pass

    w = threading.Timer(limit, end, ("time",))
    w.start()
    out = []
    ending = None
    try:
        for l in p.stdout:
            out.append(l)
            if stop and not ending and stop(l):
                ending = threading.Thread(target=end, args=(None,))
                ending.start()
        p.wait()
    finally:
        w.cancel()
        if p.poll() is None:
            end(None)
        if ending:
            ending.join()
        tidy(tmp, display)
        RUNNING.pop(p, None)
    return None if late else p.returncode == 0 and not ending, "".join(out), time.time() - t


def recorder():
    return sha(HERE + "/tools/reapertino_cov.lua")


def last_line(out):
    return (
        [l for l in out.strip().split("\n") if " ok, " in l][-1:]
        or out.strip().split("\n")[-1:]
        or [""]
    )[0]


def slug(n):
    return re.sub(r"\W+", "_", n)


def run(a):
    data = os.path.abspath(a.data)
    parts = [x for x in PARTS if not a.names or any(n in x[0] for n in a.names)]
    if not parts:
        raise SystemExit("no part has such a name")
    os.makedirs(data + "/parts", exist_ok=True)
    print(f"{len(parts)} parts, data in {data}", flush=True)
    copy = recorded(data + "/copy")
    now = {n: sha(p) for n, p in sources().items()}
    print("which lines can run ...", flush=True)
    json.dump({"sha": now, "functions": runnable(ROOT, a.display)}, open(data + "/lines.json", "w"))
    guard()
    os.makedirs(data + "/sources", exist_ok=True)
    [shutil.copy(p, data + "/sources/" + now[n]) for n, p in sources().items()]
    slots = queue.Queue()
    [slots.put(i) for i in range(a.j)]
    bad = []

    def one(part):
        name, cmd = part
        hits = f"{data}/hits/{slug(name)}"
        shutil.rmtree(hits, ignore_errors=True)
        os.makedirs(hits)
        s = slots.get()
        try:
            ok, out, sec = run_part(
                copy, cmd, a.display + 10 * s, a.limit, {"REAPERTINO_COV_DIR": hits}.items()
            )
        finally:
            slots.put(s)
        got = {}
        for f in os.listdir(hits):
            for l in open(hits + "/" + f, errors="replace"):
                m = re.fullmatch(r"(reapertino_\w+\.lua):(\d+\+?)\n", l)
                if m and m[1] in now:
                    got.setdefault(m[1], set()).add(
                        -int(m[2][:-1]) if m[2][-1] == "+" else int(m[2])
                    )
        shutil.rmtree(hits)
        out_file = f"{data}/parts/{slug(name)}.json"
        # an earlier try that was not whole, or this one: both count together, as long as the files
        # are the same
        if os.path.exists(out_file):
            d = json.load(open(out_file))
            if d.get("recorder") != recorder():
                ok_all = ok
            elif not (ok and d["passed"]):
                for f, l in d["lines"].items():
                    if d["sha"][f] == now.get(f):
                        got.setdefault(f, set()).update(l)
                ok_all = ok or d["passed"] and all(now.get(f) == h for f, h in d["sha"].items())
            else:
                ok_all = ok
        else:
            ok_all = ok
        json.dump(
            {
                "name": name,
                "recorder": recorder(),
                "passed": bool(ok_all),
                "seconds": sec,
                "sha": {f: now[f] for f in got},
                "lines": {f: sorted(l) for f, l in got.items()},
            },
            open(out_file, "w"),
        )
        if not ok:
            bad.append(name)
        print(
            f"{'ok      ' if ok else 'not whole'} {name:22} {sec:5.0f} s  {sum(len({abs(x) for x in l}) for l in got.values()):5} lines  {last_line(out)}",
            *(
                []
                if ok
                else [l.strip()[:200] for l in out.split("\n") if l.lstrip().startswith("FAIL ")][
                    :4
                ]
            ),
            sep="\n            ",
            flush=True,
        )

    with F.ThreadPoolExecutor(a.j) as ex:
        list(ex.map(one, parts))
    if bad:
        print("Once more, one at a time:")
        again = [x for x in parts if x[0] in bad]
        bad.clear()
        [one(x) for x in again]
    if bad:
        print(
            f"Failed twice, in a copy that is slowed down: {', '.join(bad)}. Their lines may be too few. A limit of time says nothing here, anything else may be a real failure: run_all.py tells."
        )


def same_lines(old, new):
    """{line of the old text: the same line in the new text}"""
    return {
        b[0] + i + 1: b[1] + i + 1
        for b in difflib.SequenceMatcher(
            None, old.split("\n"), new.split("\n"), False
        ).get_matching_blocks()
        for i in range(b[2])
    }


def load(data, join=False):
    """(functions per file, {file: {line: {parts}}}, {part: its data}). A line on which a function begins and also does something counts only when that function ran.
    Data of files that have changed since is left out; join: kept for the lines that are the same"""
    try:
        j = json.load(open(data + "/lines.json"))
    except FileNotFoundError:
        raise SystemExit(f"no data in {data}: first tests/coverage.py run")
    now = {n: sha(p) for n, p in sources().items()}
    who = {}
    parts = {}
    old = set()
    maps = {}
    kept = set()
    src = sources()
    first = {f: {q[0] for q in v if q[0] and q[0] in q[2]} for f, v in j["functions"].items()}
    for p in sorted(glob.glob(data + "/parts/*.json")):
        d = json.load(open(p))
        if d.get("recorder") != recorder():
            continue
        parts[d["name"]] = d
        for f, l in d["lines"].items():
            m = None
            if d["sha"][f] != now.get(f):
                q = f"{data}/sources/{d['sha'][f]}"
                if not join or f not in now or not os.path.exists(q):
                    old.add(f)
                    continue
                if (f, q) not in maps:
                    maps[f, q] = same_lines(
                        open(q, encoding="utf-8").read(), open(src[f], encoding="utf-8").read()
                    )
                m = maps[f, q]
                kept.add(f)
            for x in l:
                if m is not None:
                    y = m.get(abs(x))
                    if not y:
                        continue
                    x = -y if x < 0 else y
                if x < 0 or x not in first[f]:
                    who.setdefault(f, {}).setdefault(abs(x), set()).add(d["name"])
    fn = {f: v for f, v in j["functions"].items() if j["sha"][f] == now.get(f)}
    old |= set(now) - set(fn)
    if old:
        print("changed since the measurement, run it again for: " + " ".join(sorted(old)))
    if kept:
        print(
            "joined with what an earlier version of these files gave, only for lines that are the same: "
            + " ".join(sorted(kept))
        )
    return fn, who, parts


def report(a):
    fn, who, parts = load(a.data, a.join)
    print(
        f"{len(parts)} parts"
        + (
            ", not whole: " + ", ".join(n for n, d in parts.items() if not d["passed"])
            if not all(d["passed"] for d in parts.values())
            else ""
        )
    )
    lines = lambda f: {x for q in fn[f] for x in q[2]}
    small = [f for f in fn if len(lines(f)) <= 4 and f != "reapertino_menus.lua"]
    ran = [f for f in small if who.get(f)]
    print(
        f"small files of the commands: {len(ran)} of {len(small)} ran. Never: {' '.join(f[6:-4] for f in small if f not in ran) or 'none'}"
    )
    tot = hit = 0
    for f in fn:
        if f in small or a.files and not any(x in f for x in a.files):
            continue
        L = lines(f)
        h = L & set(who.get(f, {}))
        tot += len(L)
        hit += len(h)
        inner = [(x, y, set(l)) for x, y, l in fn[f] if x]
        dead = [q for q in inner if not q[2] & h]
        print(
            f"{f:36} lines {len(h):4} of {len(L):4} {100 * len(h) / len(L):5.1f} %   functions {len(inner) - len(dead):3} of {len(inner):3}"
        )
        if a.missing:
            src = open(sources()[f], encoding="utf-8").read().split("\n")
            for x in sorted(L - h):
                print(f"    {x:5}  {src[x - 1].strip()[:150]}")
    if tot:
        print(f"all: {hit} of {tot} lines, {100 * hit / tot:.1f} %")


def who(a):
    _, w, _ = load(a.data)
    f, l = a.line.split(":")
    print("\n".join(sorted(w.get(f, {}).get(int(l), ()))) or "no part")


def main():
    p = argparse.ArgumentParser(
        description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter
    )
    s = p.add_subparsers(dest="do", required=True)
    r = s.add_parser("run")
    r.add_argument("names", nargs="*")
    r.add_argument("-j", type=int, default=2)
    r.add_argument(
        "--display", type=int, default=160, help="each worker takes ten numbers from here"
    )
    r.add_argument("--limit", type=int, default=1200, help="seconds for one part")
    q = s.add_parser("report")
    q.add_argument("--join", action="store_true")
    q.add_argument("--missing", action="store_true")
    q.add_argument("--files", nargs="*")
    w = s.add_parser("who")
    w.add_argument("line")
    for x in (r, q, w):
        x.add_argument("--data", default=default())
    a = p.parse_args()
    {"run": run, "report": report, "who": who}[a.do](a)


if __name__ == "__main__":
    main()
