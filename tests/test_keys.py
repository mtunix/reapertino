#!/usr/bin/env python3
"""Presses every key of a key map with real key events and checks which section and key REAPER saw.

  test_keys.py classic|classic12|dark13 [main|midi|list]      classic12: the classic look with the keys of Logic 12.3

Every action is replaced by a probe script, so nothing is changed and no dialog opens. First the untouched key map is loaded once and
compared with REAPER's own list of shortcuts: each key must belong to exactly the command of the map."""

from common import *

sys.path.insert(0, ROOT)
import install as I

T0 = time.time()
PROBE = b"""local _,f,s,c,m,res,v,ctx=reaper.get_action_context()
local g=io.open(os.getenv("RP_OUT").."/hits.txt","a"); g:write(s," ",tostring(ctx),"\\n"); g:close()"""


def expected(ch, sec):
    f, c, _ = B.code(ch)
    if f == 255:
        return f"{sec} wheel"
    m, k = B.split(ch)
    if k.isdigit() and "shift" in m:
        return f"{sec} key:{''.join(l for b, l in ((16, 'A'), (8, 'C'), (32, 'W')) if f & b)}:{c}"
    l = "".join(l for b, l in ((16, "A"), (8, "C"), (4, "S"), (32, "W")) if f and f - 1 & b)
    # characters: Shift is part of them
    if k in B.PUNCT:
        return f"{sec} key:{l.replace('S', '')}:{ord(B.PUNCT[k][2 if 'shift' in m else 1])}"
    return f"{sec} key:{''.join(sorted(l + 'V'))}:{c}"


def seen(line):
    s, _, k = line.partition(" ")
    if "wheel" in k:
        return s + " wheel"
    p = k.split(":")
    return f"{s} {p[0]}:{''.join(sorted(p[1]))}:{p[2]}" if len(p) == 3 else line


def shortcuts(rep, variant, km):
    """what REAPER itself says about the shortcuts of every action"""
    with lab(files=files(variant), sws=True) as r:
        t = r.lua(
            """local o={} for _,s in ipairs{0,32060,32061} do local i=0 while true do local id,n=reaper.kbd_enumerateActions(s,i) if not id or id==0 then break end
          for k=0,reaper.CountActionShortcuts(s,id)-1 do local _,d=reaper.GetActionShortcutDesc(s,id,k); local nm=reaper.ReverseNamedCommandLookup(id); o[#o+1]=s.."\\t"..(nm and "_"..nm or id).."\\t"..d end i=i+1 end end return table.concat(o,"\\n")""",
            timeout=40,
        )
    real = {}
    v = reaper_version() or (99, 0)
    for l in t.split("\n"):
        s, c, d = l.split("\t")
        real.setdefault((int(s), d), []).append(c)
    for s in km:
        for ch, (cmd, _) in km[s].items():
            # an older REAPER gets another command or none, see NEW in install.py
            if s == B.MAIN and cmd.isdigit():
                cmd = I.older(cmd, v) or "0"
            have = real.get((s, B.code(ch)[2]), [])
            want = [] if cmd == "0" else [cmd]
            rep.check(f"{s} {ch}", have == want, f"REAPER has {have}, map wants {want}")


def press(rep, variant, km, which):
    sec = {"main": 0, "midi": 32060, "list": 32061}[which]
    kb = "".join(f'SCR 4 {s} RSPROBE{s} "Custom: probe" "probe.lua"\n' for s in km) + "".join(
        "KEY %d %d _RSPROBE%d %d\n" % (*B.code(ch)[:2], s, s) for s in km for ch in km[s]
    )
    with lab(
        {"main": 0, "midi": 1, "list": 2}[which],
        files={"reaper-kb.ini": kb.encode(), "Scripts/probe.lua": PROBE},
    ) as r:
        r.scene(mixer=False)
        k = Keys(r.d)
        k.numlock()
        hits = r.dir + "/hits.txt"
        # wheel events go to the window under the mouse
        over = (900, 500) if which == "main" else (600, 200)
        if which != "main":
            r.lua("reaper.Main_OnCommand(40153,0) return 1")
            if which == "list":
                r.lua("reaper.MIDIEditor_OnCommand(reaper.MIDIEditor_GetActive(),40056) return 1")
            wait(lambda: "MIDI take" in r.windows())
            r.xkey("focus:MIDI take")
        else:
            r.xkey("focus:REAPER v7")
        k.move(*over)
        size = lambda: os.path.getsize(hits) if os.path.exists(hits) else 0

        def one(ch, t):
            a = size()
            k.down(ch)
            wait(lambda: size() > a, t, 0.01)
            k.up()
            time.sleep(0.01)
            return seen(open(hits).read()[a:].split("\n")[0]) if size() > a else "nothing"

        for ch in km[sec]:
            want = expected(ch, sec)
            got = one(ch, 1.5)
            # the machine may be busy: once more, slower
            if got != want:
                time.sleep(0.5)
                r.xkey("focus:MIDI take" if which != "main" else "focus:REAPER v7")
                k.move(*over)
                time.sleep(0.2)
                got = one(ch, 5)
            if os.environ.get("V"):
                print(f"{time.time() - T0:.2f}", ch, got, flush=True)
            rep.check(ch, got == want, f"expected {want}, got {got}")


if __name__ == "__main__":
    v = sys.argv[1]
    km = B.keymap(v)
    w = sys.argv[2] if len(sys.argv) > 2 else "names"
    rep = Report(f"keys {v} {w}")
    if w == "names":
        shortcuts(rep, v, km)
    else:
        press(rep, v, km, w)
    sys.exit(rep.end())
