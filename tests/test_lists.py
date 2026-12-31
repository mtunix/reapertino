#!/usr/bin/env python3
"""The list editors: test_lists.py events (random edits of MIDI events against a slow calculation in Python, exact ways back, loops, play rate, takes, pooled notes), meanwhile (somebody else changes the region while an edit goes on), order (RPN, bank and program, the end of the region, loops), places (bars, regions,
markers), tempo (tempo and signature changes against REAPER's own dialog, random edits, both time bases), dialog (random songs against the dialog, everything behind the change), panel (mouse and keys), hands (the panel while other things happen), follow (arrange window, piano roll, takes, projects, playback), big (ten thousand events, what an idle panel costs), look [classic], ink [dark13|classic] [1|1.5|2] (figures measured in pictures)"""

from common import *
import json, random, re, struct

MOD = ROOT + "/scripts/reapertino_list_data.lua"


def engine(**k):
    return lab(sws=True, ini={"undomaxmem": 100, "midioctoffs": 0}, **k)


CODE = (
    """r=reaper E=dofile("%s")
function EMPTY(itl,tel) local f=os.getenv("RP_OUT").."/empty.rpp" local h=io.open(f,"w") h:write('<REAPER_PROJECT 0.1 "7.86" 0\\n  TEMPO 120 4 4\\n>\\n') h:close() r.Main_openProject("noprompt:"..f) r.SNM_SetIntConfigVar("itemtimelock",itl or 1) r.SNM_SetIntConfigVar("tempoenvtimelock",tel or 1) end
function hex(s) return (s:gsub("%%x%%x",function(x) return string.char(tonumber(x,16)) end)) end
function tohex(s) return (s:gsub(".",function(c) return ("%%02x"):format(c:byte()) end)) end
function STEP(name,f) r.Undo_BeginBlock2(0) local a,b=f() r.Undo_EndBlock2(0,a==false and "" or "ReaPertino: "..name,a==false and 0 or -1) return a,b end
"""
    % MOD
)


def stream(ev):
    """[(tick, flag, bytes)] -> what MIDI_SetAllEvts takes"""
    o = b""
    t = 0
    for a, f, m in ev:
        o += struct.pack("<iBi", a - t, f, len(m)) + m
        t = a
    return o


def unstream(b):
    o = []
    t = i = 0
    while i < len(b):
        d, f, n = struct.unpack_from("<iBi", b, i)
        t += d
        o.append((t, f, b[i + 9 : i + 9 + n]))
        i += 9 + n
    return o


# REAPER's own view of a take, not that of the engine
READ = """function READ(tk) local o={} local _,n,c,x=r.MIDI_CountEvts(tk) for i=0,n-1 do local _,s,m,a,b,ch,p,v=r.MIDI_GetNote(tk,i) o[#o+1]=("n %.0f %.0f %d %d %d %d"):format(a,b,ch,p,v,(s and 1 or 0)+(m and 2 or 0)) end
for i=0,c-1 do local _,s,m,t,k,ch,a,b=r.MIDI_GetCC(tk,i) local _,sh,bz=r.MIDI_GetCCShape(tk,i) o[#o+1]=("c %.0f %d %d %d %d %d %d %.3f"):format(t,k,ch,a,b,(s and 1 or 0)+(m and 2 or 0),sh,bz) end
for i=0,x-1 do local _,s,m,t,k,g=r.MIDI_GetTextSysexEvt(tk,i) o[#o+1]=("x %.0f %d %s %d"):format(t,k,tohex(g),(s and 1 or 0)+(m and 2 or 0)) end return table.concat(o,"\\n") end"""
END = 3840


def random_events(rnd, n):
    """notes that do not overlap within a pitch, controllers with curves, bends, programs, texts, notation, many of them at the same tick"""
    ev = []
    busy = {}
    for _ in range(n):
        t = rnd.choice((rnd.randrange(0, END - 40), rnd.randrange(0, 16) * 240))
        k = rnd.random()
        f = rnd.choice((0, 0, 0, 1, 2, 3))
        c = rnd.choice((0, 0, 1))
        if k < 0.6:
            p = rnd.randrange(58, 64)
            b = min(END, t + rnd.choice((1, 30, 240, 500)))
            l = busy.setdefault((c, p), [])
            if any(t < y and b > x for x, y in l) or any(x == t for x, y in l):
                continue
            l.append((t, b))
            ev.append((t, 3, len(ev), f, bytes((0x90 | c, p, rnd.randrange(1, 128)))))
            ev.append((b, 0, len(ev), f, bytes((0x80 | c, p, rnd.choice((0, 64))))))
            if rnd.random() < 0.1:
                ev.append((t, 3, len(ev), 0, b"\xff\x0fNOTE %d %d custom x%d" % (c, p, t)))
        elif k < 0.8:
            a, v = rnd.choice((0, 1, 7, 32, 64)), rnd.randrange(128)
            sh = rnd.choice((0, 0x10, 0x50))
            ev.append((t, 1, len(ev), f | sh, bytes((0xB0 | c, a, v))))
            if sh == 0x50:
                ev.append((t, 1, len(ev), 0, b"\xff\x0fCCBZ \0" + struct.pack("<f", 0.25)))
        elif k < 0.87:
            ev.append((t, 1, len(ev), f, bytes((0xE0 | c, rnd.randrange(128), rnd.randrange(128)))))
        elif k < 0.91:
            ev.append((t, 1, len(ev), f, bytes((0xC0 | c, rnd.randrange(128)))))
        elif k < 0.95:
            ev.append(
                (t, 1, len(ev), f, bytes((rnd.choice((0xD0, 0xA0)) | c, rnd.randrange(128))) + b"")
            )
            ev[-1] = ev[-1][:4] + (
                (ev[-1][4] + bytes((5,))) if ev[-1][4][0] >> 4 == 0xA else ev[-1][4],
            )
        else:
            ev.append(
                (
                    t,
                    1,
                    len(ev),
                    f & 1,
                    rnd.choice((b"\xf0\x01\x02\xf7", b"\xff\x01hi", b"\xff\x05la")),
                )
            )
    ev.sort(key=lambda e: (e[0], e[1], e[2]))
    return [(t, f, m) for t, _, _, f, m in ev] + [(END, 0, b"\xb0\x7b\0")]


class Slow:
    """what an edit has to do, calculated note by note"""

    def __init__(s, text):
        s.l = [l.split(" ") for l in text.split("\n") if l]

    def text(s):
        return sorted(" ".join(x) for x in s.l)

    KIND = {
        "144": "note",
        "176": "ctrl",
        "224": "bend",
        "192": "prog",
        "208": "touch",
        "160": "poly",
    }

    def kind(s, x):
        return (
            "note"
            if x[0] == "n"
            else s.KIND[x[2]]
            if x[0] == "c"
            else "sysex"
            if x[2] == "-1"
            else "text"
        )

    def get(s, x, w):
        k = s.kind(x)
        if w == "t":
            return int(x[1])
        if w == "len":
            return int(x[2]) - int(x[1]) if k == "note" else None
        if k in ("sysex", "text"):
            return None
        if w == "ch":
            return int(x[3]) + 1
        if k == "note":
            return int(x[{"num": 4, "val": 5}[w]]) if w in ("num", "val") else None
        a, b = int(x[4]), int(x[5])
        if k in ("prog", "touch"):
            return a if w == "val" else None
        return (
            a
            if w == "num"
            else b
            if w == "val"
            else (b << 7 | a) - 8192
            if w == "info" and k == "bend"
            else None
        )

    def lim(s, x, w):
        k = s.kind(x)
        return {
            "t": (0, END - max(1, int(x[2]) - int(x[1])) if k == "note" else END),
            "len": (1, END - int(x[1])),
            "ch": (1, 16),
            "info": (-8192, 8191),
            "num": (0, 127),
            "val": (int(k == "note"), 127),
        }[w]

    def edit(s, sel, w, d, how):
        lead = sel[0]
        l = [
            x
            for x in sel
            if s.get(x, w) is not None and (w in ("t", "ch") or s.kind(x) == s.kind(lead))
        ]
        if s.get(lead, w) is None:
            return False
        if how is None:
            while d and not all(
                s.lim(x, w)[0] <= s.get(x, w) + d <= s.lim(x, w)[1]
                or s.lim(x, w)[0] <= s.get(x, w) <= s.lim(x, w)[1]
                and False
                for x in l
            ):
                d -= 1 if d > 0 else -1
        clip = lambda x, v: max(s.lim(x, w)[0], min(s.lim(x, w)[1], v))
        to = clip(lead, s.get(lead, w) + d)
        ch = []
        old = [(x, int(x[1]), int(x[2])) for x in s.l if x[0] == "n"]
        for x in l:
            was = s.get(x, w)
            v = clip(x, to if how == "same" else was + d)
            if v == was:
                continue
            ch.append(x)
            k = s.kind(x)
            if w == "t":
                if k == "note":
                    x[2] = str(min(END, v + max(1, int(x[2]) - was)))
                x[1] = str(v)
            elif w == "len":
                x[2] = str(int(x[1]) + v)
            elif w == "ch":
                x[3] = str(v - 1)
            elif w == "info":
                x[4], x[5] = str(v + 8192 & 127), str(v + 8192 >> 7)
            elif w == "num":
                x[4] = str(v)
            elif k == "note":
                x[5] = str(v)
            else:
                x[4 if k in ("prog", "touch") else 5] = str(v)
        s.untangle(ch)
        return bool(ch)

    def untangle(s, ch):
        n = sorted((x for x in s.l if x[0] == "n"), key=lambda x: (int(x[1]), s.l.index(x)))
        ids = {id(x) for x in ch}
        for i, x in enumerate(n):
            for y in n[i + 1 :]:
                if x[3:5] == y[3:5] and int(y[1]) < int(x[2]) and (id(x) in ids or id(y) in ids):
                    if x[1] == y[1]:
                        x[2] = y[2] = str(min(int(x[2]), int(y[2])))
                    else:
                        x[2] = y[1]

    def link(s):
        s.notation = {}
        for x in s.l:
            if x[0] == "x" and x[2] == "15" and bytes.fromhex(x[3]).startswith(b"NOTE "):
                c, p = bytes.fromhex(x[3]).split()[1:3]
                for y in s.l:
                    if y[0] == "n" and y[1] == x[1] and y[3] == c.decode() and y[4] == p.decode():
                        s.notation[id(y)] = (x, y)
                        break

    def follow(s):
        for x, y in s.notation.values():
            if y not in s.l:
                if x in s.l:
                    s.l.remove(x)
                continue
            q = bytes.fromhex(x[3]).decode().split(" ", 3)
            x[1] = y[1]
            x[3] = " ".join((q[0], y[3], y[4], q[3])).encode().hex()


ROWS = """function LINE(n) local s=n.f&3 if n.k=="note" then return ("n %d %d %d %d %d %d"):format(n.t,n.b,n.c,n.m:byte(2),n.m:byte(3),s) elseif n.k=="sysex" or n.k=="text" then return ("x %d %d %s %d"):format(n.t,n.k=="sysex" and -1 or n.m:byte(2),tohex(n.k=="sysex" and n.m:sub(2,-2) or n.m:sub(3)),s) else local a,b,c=n.m:byte(1,3) return ("c %d %d %d %d %d %d"):format(n.t,a&240,a&15,b,c or 0,s) end end"""


def setup(r):
    r.lua(CODE)
    r.lua(READ)
    r.lua(ROWS)
    r.lua(
        """function TAKE() EMPTY() r.InsertTrackAtIndex(0,false) IT=r.CreateNewMIDIItemInProj(r.GetTrack(0,0),0,2) TK=r.GetActiveTake(IT) end"""
    )


def put(r, ev, tk="TK"):
    r.lua(f'r.MIDI_SetAllEvts({tk},hex("{stream(ev).hex()}")) r.MIDI_Sort({tk})')


def raw(r, tk="TK"):
    return r.lua(f'local _,s=r.MIDI_GetAllEvts({tk},"") return tohex(s)')


def test_events(T):
    r = engine()
    with r:
        r.close_about()
        setup(r)
        r.lua('TAKE() r.Undo_OnStateChangeEx2(0,"start",-1,-1)')
        rnd = random.Random(7)
        bad = 0
        done = 0
        kinds = set()
        for trial in range(170):
            put(r, random_events(rnd, rnd.choice((3, 12, 40, 40))))
            r.lua('r.Undo_OnStateChangeEx2(0,"events",-1,-1)')
            base = raw(r)
            s = Slow(r.lua("return READ(TK)"))
            n = int(r.lua("O=E.read(TK) return #O.rows"))
            if n == 0:
                continue
            pick = rnd.sample(range(1, n + 1), rnd.choice((1, 1, min(n, 3), min(n, 10), n)))
            lines = r.lua(
                f'P={{}} local o={{}} for _,i in ipairs{{{",".join(map(str, pick))}}} do P[#P+1]=O.rows[i] o[#o+1]=LINE(O.rows[i]) end return table.concat(o,"\\n")'
            ).split("\n")
            sel = []
            missing = 0
            for l in lines:
                q = [
                    x
                    for x in s.l
                    if " ".join(x[: 7 if x[0] != "x" else 5]) == l and not any(x is y for y in sel)
                ]
                if q:
                    sel.append(q[0])
                else:
                    missing += 1
            what, how = (
                rnd.choice(("t", "t", "t", "len", "len", "ch", "num", "num", "val", "info")),
                rnd.choice((None, None, "past", "same")),
            )
            d = rnd.choice((1, -1, rnd.randrange(-12, 13), rnd.randrange(-900, 900)))
            if missing:
                T.check("every row is an event of REAPER", False, lines)
                continue
            s.link()
            want = s.edit(sel, what, d, how)
            s.follow()
            got = r.lua(
                f'local new=E.plan(O,P,"{what}",{d},{json.dumps(how) if how else "nil"}) if not new then return "false" end return tostring(STEP("x",function() return E.commit(O,new) end)~=false)'
            )
            after = sorted(r.lua("return READ(TK)").split("\n"))
            done += want
            kinds.add((what, how)) if want else None
            if (got == "true") != want or after != s.text():
                bad += 1
                T.check(
                    f"random edit {trial} {what} {d} {how}",
                    False,
                    (
                        got,
                        want,
                        [x for x in after if x not in s.text()][:4],
                        [x for x in s.text() if x not in after][:4],
                    ),
                )
            if want:
                und = r.lua(
                    "local n=r.Undo_CanUndo2(0) r.Undo_DoUndo2(0) TK=r.GetActiveTake(r.GetMediaItem(0,0)) return n"
                )
                if und != "ReaPertino: x" or raw(r) != base:
                    bad += 1
                    T.check(f"undo of {trial}", False, und)
            elif raw(r) != base:
                bad += 1
                T.check("no change, no bytes", False, trial)
            if bad > 5:
                break
        T.check(
            f"{done} random edits as calculated, undo exact, {len(kinds)} kinds",
            bad == 0 and done > 100,
            (bad, done),
        )
        # exactly back: every kind of step, single and all together
        put(
            r,
            sorted(random_events(random.Random(3), 60)[:-1], key=lambda e: e[0])
            + [(END, 0, b"\xb0\x7b\0")],
        )
        r.lua(
            "O=E.read(TK) for i=1,1 do local all={} for _,n in ipairs(O.rows) do all[n]={f=n.f} end E.write(TK,E.build(O,all)) end"
        )
        q = r.lua(
            """local out={} local function bytes() return select(2,r.MIDI_GetAllEvts(TK,"")) end local base=bytes() local count=0
          for _,w in ipairs{"ch","val","num"} do for _,d in ipairs{1,-1} do for i=0,#E.read(TK).rows do
            local o=E.read(TK) local rows={o.rows[i]} if i==0 then rows={table.unpack(o.rows)} end if #rows>0 then local new,way=E.plan(o,rows,w,d) if new and (w~="num" or i==0 or o.rows[i].k~="ctrl" or not o.rows[i].curve) then E.commit(o,new) local o2=E.read(TK) if i>0 or w~="num" then
              local again={} if i==0 then for _,n in ipairs(o2.rows) do again[#again+1]=n end end
              local clash=false if i>0 and (w=="num" or w=="ch") then local a=o.rows[i] for _,n in ipairs(o.rows) do if n~=a and n.k=="note" and a.k=="note" and n.t<a.b and a.t<n.b then clash=true end end end
              if i>0 then for _,n in ipairs(o2.rows) do if n.k==rows[1].k and n.t==rows[1].t and E.get(n,w)==E.get(rows[1],w)+way and n.f==rows[1].f and (w=="val" or n.m:byte(3)==rows[1].m:byte(3)) then again={n} end end end
              if #again>0 and not clash then local back=E.plan(o2,again,w,-way) if back then E.commit(o2,back) count=count+1 if READ(TK)==nil then end end end end
              if i>0 and not clash then local x=bytes() if #x~=#base then out[#out+1]=w..d.." "..i end end E.write(TK,base) end end
          end end end return count.." "..table.concat(out,",")""",
        )
        T.check("values there and back", int(q.split()[0]) > 50 and len(q.split()) == 1, q)
        put(
            r,
            [
                (480, 1, b"\x90\x3c\x50"),
                (480, 0, b"\x90\x40\x50"),
                (480, 0, b"\x90\x43\x50"),
                (480, 0, b"\xb0\0\1"),
                (480, 0, b"\xb0\x20\2"),
                (480, 0, b"\xc0\5"),
                (720, 1, b"\x80\x3c\0"),
                (720, 0, b"\x80\x40\0"),
                (720, 0, b"\x80\x43\0"),
                (END, 0, b"\xb0\x7b\0"),
            ],
        )
        base = raw(r)
        q = r.lua(
            """local o={} for i=1,6 do for _,d in ipairs{1,-1,240,-240} do for _,w in ipairs{"t","len"} do local b=select(2,r.MIDI_GetAllEvts(TK,"")) local a=E.read(TK) local n=a.rows[i] local new,way=E.plan(a,{n},w,d) if new then E.commit(a,new) local z=E.read(TK) for _,m in ipairs(z.rows) do if m.m==n.m and (w=="len" or m.t==n.t+way) then E.commit(z,E.plan(z,{m},w,-way)) break end end if select(2,r.MIDI_GetAllEvts(TK,""))~=b then o[#o+1]=i..w..d end E.write(TK,b) end end end end return table.concat(o," ")"""
        )
        T.check("a place and a length there and back, byte for byte", q == "" and raw(r) == base, q)
        # bank select has to come before the program and the other controllers at its new place, or
        # the instrument takes the wrong sound
        put(
            r,
            [
                (240, 0, b"\xb0\x20\x02"),
                (241, 0, b"\xb0\x00\x01"),
                (480, 0, b"\xc0\x05"),
                (480, 0, b"\xb0\x07\x64"),
                (END, 0, b"\xb0\x7b\x00"),
            ],
        )
        q = r.lua(
            'for i=1,2 do local a=E.read(TK) for _,n in ipairs(a.rows) do if n.t<300 then E.commit(a,E.plan(a,{n},"t",480-n.t)) break end end end local o={} for _,n in ipairs(E.read(TK).rows) do o[#o+1]=n.t..n.k..n.m:byte(2) end return table.concat(o," ")'
        )
        T.check("bank, bank, program at one place", q == "480ctrl0 480ctrl32 480prog5 480ctrl7", q)
        put(
            r,
            [
                (240, 0, b"\xe0\x00\x40"),
                (480, 0, b"\xe0\x7f\x7f"),
                (720, 0, b"\xe0\x00\x00"),
                (END, 0, b"\xb0\x7b\x00"),
            ],
        )
        q = r.lua(
            'local a=E.read(TK) local o={} for i=1,3 do o[i]=E.get(a.rows[i],"info") end E.commit(a,E.plan(a,{a.rows[1]},"info",130)) return table.concat(o," ").." "..E.read(TK).rows[1].m:byte(2).." "..E.read(TK).rows[1].m:byte(3)'
        )
        T.check(
            "pitch bend: middle, top, bottom, 130 above the middle", q == "0 8191 -8192 2 65", q
        )
        put(r, [(240, 0, b"\x90\x3c\x50"), (480, 0, b"\x80\x3c\x00"), (1920, 0, b"\xb0\x7b\x00")])
        q = r.lua(
            'r.SetMediaItemInfo_Value(IT,"B_LOOPSRC",1) r.SetMediaItemInfo_Value(IT,"D_LENGTH",4) local o={} for _,t in ipairs{0,.25,1.25,2.5,3.999,4.1} do local a=E.playhead(E.read(TK),t) o[#o+1]=a and ("%.0f"):format(a) or "out" end return table.concat(o," ")'
        )
        T.check("the playhead in later rounds of a loop", q == "0 480 480 960 1918 out", q)
        q = r.lua(
            'r.SetMediaItemTakeInfo_Value(TK,"D_PLAYRATE",1.3) local bad={} for _,t in ipairs{0,17,240,1001} do for n=1,400 do for s=-1,1,2 do local a=E.read(TK) local w=E.way(a,t,s*n/960) local x=n*1.3 local d=math.abs(math.abs(w)-x) if d>.5001 or w*s<1 or E.way(a,t+w,-s*n/960)~=-w and math.abs(d-.5)>1e-3 then bad[#bad+1]=t..":"..s*n..":"..w end end end end return #bad.." "..table.concat(bad," ",1,math.min(5,#bad))'
        )
        T.check("ways in a stretched region: the nearest tick, the same back", q == "0 ", q)
        r.lua(
            'r.SetMediaItemTakeInfo_Value(TK,"D_PLAYRATE",1) r.SetMediaItemInfo_Value(IT,"D_LENGTH",2)'
        )
        # notes that lie over each other already, an end without a beginning, a note without end
        put(
            r,
            [
                (0, 0, b"\x90\x3c\1"),
                (100, 0, b"\x90\x3c\2"),
                (200, 0, b"\x80\x3c\0"),
                (960, 0, b"\x80\x3c\0"),
                (1000, 0, b"\x90\x3d\1"),
                (END, 0, b"\xb0\x7b\0"),
            ],
        )
        q = r.lua(
            'local a=E.read(TK) local n=a.rows[2] E.commit(a,E.plan(a,{n},"val",5)) return READ(TK)'
        )
        T.check(
            "overlapping notes stay as they are",
            q.split("\n") == ["n 0 200 0 60 1 0", "n 100 200 0 60 7 0", "n 1000 3840 0 61 1 0"],
            q,
        )
        q = r.lua('local a=E.read(TK) E.commit(a,E.plan(a,{a.rows[1]},"num",12)) return READ(TK)')
        T.check(
            "one of them gets an end of its own",
            q.split("\n") == ["n 0 200 0 72 1 0", "n 100 200 0 60 7 0", "n 1000 3840 0 61 1 0"],
            q,
        )
        q = r.lua("local a=E.read(TK) E.commit(a,{[a.rows[2]]={del=true}}) return READ(TK)")
        T.check(
            "delete takes its end along",
            q.split("\n") == ["n 0 200 0 72 1 0", "n 1000 3840 0 61 1 0"],
            q,
        )
        # selection: nothing dirty, no undo step, only the flags
        put(r, random_events(random.Random(5), 60))
        r.lua(
            'local f=os.getenv("RP_OUT").."/s.rpp" r.Main_SaveProjectEx(0,f,0) r.Main_openProject("noprompt:"..f) TK=r.GetActiveTake(r.GetMediaItem(0,0))'
        )
        b0 = unstream(bytes.fromhex(raw(r)))
        q = r.lua(
            'local a=E.read(TK) local w={} for i=1,#a.rows,3 do w[a.rows[i]]=true end E.select(a,w) local b,n=E.read(TK),0 for i,x in ipairs(b.rows) do if (x.f&1==1)==(i%3==1) then n=n+1 end end return tostring(n==#b.rows).." "..r.IsProjectDirty(0).." "..tostring(r.Undo_CanUndo2(0)).." "..tostring(E.select(b,(function() local w={} for i=1,#b.rows,3 do w[b.rows[i]]=true end return w end)()))'
        )
        b1 = unstream(bytes.fromhex(raw(r)))
        T.check(
            "selecting changes only the flags",
            q == "true 0 nil false"
            and [(a, f & ~1, m) for a, f, m in b0] == [(a, f & ~1, m) for a, f, m in b1],
            q,
        )
        # new, copy, paste, grid, doubles
        r.lua("TAKE()")
        put(r, [(END, 0, b"\xb0\x7b\0")])
        q = r.lua(
            'for _,k in ipairs{"note","ctrl","bend","prog","touch","poly","sysex"} do local a=E.read(TK) E.commit(a,{[E.new(a,k,480)]={}}) end return READ(TK)'
        ).split("\n")
        T.check(
            "new events",
            sorted(q)
            == sorted(
                [
                    "n 480 720 0 60 80 1",
                    "c 480 176 0 1 64 1 0 0.000",
                    "c 480 224 0 0 64 1 0 0.000",
                    "c 480 192 0 0 0 1 0 0.000",
                    "c 480 208 0 64 0 1 0 0.000",
                    "c 480 160 0 60 64 1 0 0.000",
                    "x 480 -1 7d 1",
                ]
            ),
            q,
        )
        q = r.lua(
            'local a=E.read(TK) local c=E.copy(a,a.rows) local new,out=E.paste(a,c,E.q(a,1920)) E.commit(a,new) return out.."\\n"..READ(TK)'
        ).split("\n")
        T.check(
            "paste keeps all, the new ones are selected",
            q[0] == "0"
            and len(q) == 15
            and sum(
                l.startswith(("n 1920 2160", "c 1920", "x 1920"))
                and (l.split() + [""] * 3)[6 if l[0] != "x" else 4] == "1"
                for l in q
            )
            == 7,
            q,
        )
        q = r.lua(
            "local a=E.read(TK) local new,out=E.paste(a,E.copy(a,a.rows),E.q(a,3000)) return out"
        )
        T.check("what finds no place is counted", q == "7", q)
        put(
            r,
            [
                (5, 0, b"\x90\x3c\x50"),
                (235, 0, b"\xb0\1\1"),
                (245, 0, b"\x80\x3c\0"),
                (700, 0, b"\x90\x3d\x50"),
                (700, 0, b"\x90\x3d\x51"),
                (900, 0, b"\x80\x3d\0"),
                (900, 0, b"\x80\x3d\0"),
                (END, 0, b"\xb0\x7b\0"),
            ],
        )
        q = r.lua("local a=E.read(TK) E.commit(a,E.grid(a,a.rows,.25)) return READ(TK)").split("\n")
        T.check(
            "quantize",
            q
            == [
                "n 0 240 0 60 80 0",
                "n 720 920 0 61 80 0",
                "n 720 920 0 61 81 0",
                "c 240 176 0 1 1 0 0 0.000",
            ],
            q,
        )
        q = r.lua("local a=E.read(TK) E.commit(a,E.doubles(a,a.rows)) return READ(TK)").split("\n")
        T.check(
            "doubles",
            q == ["n 0 240 0 60 80 0", "n 720 920 0 61 80 0", "c 240 176 0 1 1 0 0 0.000"],
            q,
        )
        T.check(
            "hex",
            r.lua(
                'return E.hex(E.from_hex("f0 7E 1 02,f7")).."|"..tostring((E.from_hex("80"))).."|"..tostring((E.from_hex("xy"))).."|"..E.hex(E.from_hex("7d01"))'
            )
            == "F0 7E 01 02 F7|nil|nil|F0 7D 01 F7",
        )
        # locked: refused; a .mid file: comes into the project; pooled notes: both regions change
        q = r.lua(
            'r.SetMediaItemInfo_Value(IT,"C_LOCK",1) local a=E.read(TK) local x,y=E.commit(a,E.plan(a,a.rows,"t",5)) local s=READ(TK) r.SetMediaItemInfo_Value(IT,"C_LOCK",0) return tostring(x)..y.."|"..s'
        ).split("|")
        T.check(
            "a locked region",
            q[0].startswith("falseThis region is locked") and "n 0 240" in q[1],
            q,
        )
        r.lua("""local h=io.open(os.getenv("RP_OUT").."/f.mid","wb") h:write(hex("4d546864000000060000000101e04d54726b0000000d00903c648360803c4000ff2f00")) h:close() EMPTY() r.InsertTrackAtIndex(0,false) r.SetOnlyTrackSelected(r.GetTrack(0,0)) r.SNM_SetIntConfigVar("importmidi",0)
          local it=r.AddMediaItemToTrack(r.GetTrack(0,0)) TK=r.AddTakeToMediaItem(it) r.SetMediaItemTake_Source(TK,r.PCM_Source_CreateFromFileEx(os.getenv("RP_OUT").."/f.mid",true)) r.SetMediaItemInfo_Value(it,"D_LENGTH",2) r.Undo_OnStateChangeEx2(0,"start",-1,-1)""")
        q = r.lua(
            'local a=E.read(TK) local file=E.from_file(TK) TK=STEP("x",function() return E.commit(a,E.plan(a,a.rows,"num",2)) end) return tostring(file).." "..tostring(E.from_file(TK)).." "..#a.rows.." "..READ(TK)'
        ).split()
        T.check("notes out of a file", q[:3] == ["true", "false", "1"] and q[7] == "62", q)
        q = r.lua(
            'r.Undo_DoUndo2(0) TK=r.GetActiveTake(r.GetMediaItem(0,0)) return READ(TK).." "..tostring(E.from_file(TK))'
        ).split()
        T.check("... undo brings the file back", q[4] == "60" and q[-1] == "true", q)
        r.lua("TAKE()")
        put(r, [(0, 0, b"\x90\x3c\x50"), (240, 0, b"\x80\x3c\0"), (END, 0, b"\xb0\x7b\0")])
        r.lua(
            "r.SelectAllMediaItems(0,true) r.SetOnlyTrackSelected(r.GetTrack(0,0)) r.SetEditCurPos2(0,4,false,false) r.Main_OnCommand(40698,0) r.Main_OnCommand(41072,0)"
        )
        q = r.lua(
            'local a=E.read(TK) E.commit(a,E.plan(a,a.rows,"num",3)) return r.CountMediaItems(0).." "..READ(r.GetActiveTake(r.GetMediaItem(0,0))).."|"..READ(r.GetActiveTake(r.GetMediaItem(0,1)))'
        )
        T.check("pooled regions change together", q == "2 n 0 240 0 63 80 0|n 0 240 0 63 80 0", q)
        # an edit counts for quantized regions like one in the piano roll: Off brings back what was
        # not touched, the edited note keeps its edit
        q = r.lua(
            """TAKE() Q=dofile("%s/scripts/reapertino_region_quantize.lua") r.MIDI_InsertNote(TK,false,false,10,200,0,60,80,true) r.MIDI_InsertNote(TK,false,false,490,700,0,62,80,true) r.MIDI_Sort(TK) Q.set(TK,{grid=.25}) local a=E.read(TK) E.commit(a,E.plan(a,{a.rows[2]},"t",240)) Q.set(TK,{grid=0}) return READ(TK)"""
            % ROOT
        )
        T.check(
            "quantized region: Off after an edit",
            q.split("\n") == ["n 10 200 0 60 80 0", "n 720 930 0 62 80 0"],
            q,
        )


# a project with everything that can move: tempo changes, 7/8, a ramp, notes, regions with each time
# base, volume points, markers, a cycle. SNAP: all places of it
SONG = r"""function SONG(itl,tel) EMPTY(itl,tel) local S=r.SetTempoTimeSigMarker
  S(0,-1,0,-1,-1,120,4,4,false) S(0,-1,8,-1,-1,140,0,0,false) S(0,-1,-1,6,0,140,7,8,false) S(0,-1,-1,10,0,100,4,4,true) S(0,-1,-1,14,0,130,0,0,false) S(0,-1,-1,17,0,130,3,4,false) r.GetSetTempoTimeSigMarkerFlag(0,5,3,true) r.UpdateTimeline()
  for i=0,2 do r.InsertTrackAtIndex(i,false) end local t=r.GetTrack(0,0)
  for _,q in ipairs{0,10,22,40,61} do local it=r.CreateNewMIDIItemInProj(t,r.TimeMap2_QNToTime(0,q),r.TimeMap2_QNToTime(0,q+7)) local tk=r.GetActiveTake(it) for k=0,6 do local x=r.MIDI_GetPPQPosFromProjQN(tk,q+k) r.MIDI_InsertNote(tk,false,false,x,x+480,0,60+k,90,true) end r.MIDI_Sort(tk) end
  for i=0,5 do local it=r.AddMediaItemToTrack(r.GetTrack(0,1)) r.SetMediaItemInfo_Value(it,"D_POSITION",i*7.3+1) r.SetMediaItemInfo_Value(it,"D_LENGTH",3) if i>2 then r.SetMediaItemInfo_Value(it,"C_BEATATTACHMODE",i-3) end end
  r.SetOnlyTrackSelected(t) r.Main_OnCommand(40406,0) local e=r.GetTrackEnvelopeByName(t,"Volume") for i=0,20 do r.InsertEnvelopePoint(e,i*2.1,.5+i/50,0,0,false,true) end r.Envelope_SortPoints(e)
  for i=0,5 do r.AddProjectMarker2(0,i%2==1,i*6.1+2,i*6.1+4,"m"..i,-1,0) end r.GetSet_LoopTimeRange2(0,true,true,9,20,false) r.SetEditCurPos2(0,17,false,false) r.SelectAllMediaItems(0,false) r.UpdateTimeline() end
function SNAP() local o={} local f=function(...) local t={...} for k,v in ipairs(t) do t[k]=type(v)=="number" and ("%.6f"):format(v+0.0):gsub("%-(0%.0+)$","%1") or tostring(v) end o[#o+1]=table.concat(t," ") end
  for i=0,r.CountTempoTimeSigMarkers(0)-1 do local _,t,m,b,bpm,n,d,l=r.GetTempoTimeSigMarker(0,i) f("tempo",t,r.TimeMap2_timeToQN(0,t),bpm,n,d,l,"flag",r.GetSetTempoTimeSigMarkerFlag(0,i,0,false)) end
  for i=0,r.CountMediaItems(0)-1 do local it=r.GetMediaItem(0,i) local tk=r.GetActiveTake(it) f("item",r.GetMediaItemInfo_Value(it,"D_POSITION"),r.GetMediaItemInfo_Value(it,"D_LENGTH"),tk and r.GetMediaItemTakeInfo_Value(tk,"D_PLAYRATE") or 0) if tk and r.TakeIsMIDI(tk) then for k=0,6,3 do local _,_,_,a=r.MIDI_GetNote(tk,k) f("  note",a,r.MIDI_GetProjTimeFromPPQPos(tk,a)) end end end
  local e=r.GetTrackEnvelopeByName(r.GetTrack(0,0),"Volume") for i=0,r.CountEnvelopePoints(e)-1 do local _,t,v=r.GetEnvelopePoint(e,i) f("env",t,v) end
  for i=0,r.CountProjectMarkers(0)-1 do local _,g,a,b,n=r.EnumProjectMarkers2(0,i) f("mark",a,b,n) end f("loop",r.GetSet_LoopTimeRange2(0,false,true,0,0,false)) f("cursor",r.GetCursorPosition()) return table.concat(o,"\n") end"""


def test_meanwhile(T):
    """an edit is laid on what is in the region when it is written: a second editor (a script, the piano roll, Undo) changes the take at random moments between the reading and the writing.
    The model: the present state, in which only the chosen events change; one of them is not there any more as it was: nothing is done"""
    r = engine()
    with r:
        r.close_about()
        setup(r)
        r.lua('TAKE() r.Undo_OnStateChangeEx2(0,"start",-1,-1)')
        rnd = random.Random(21)
        bad = done = left = 0
        kinds = set()
        plain = lambda l: [x for x in l.split("\n") if x]
        # what the other one does, with REAPER's own functions. a: a place, b: any number
        N = "local _,n,c=r.MIDI_CountEvts(TK) "
        OTHER = {
            "a new note": "r.MIDI_InsertNote(TK,false,false,a,a+1+b%200,3,58+b%6,99,false)",
            "a new controller": "r.MIDI_InsertCC(TK,false,false,a,0xB0,4,11,7)",
            "another selection": "r.MIDI_SelectAll(TK,true)",
            "nothing selected": "r.MIDI_SelectAll(TK,false)",
            "a note deleted": N + "if n>0 then r.MIDI_DeleteNote(TK,b%n) end",
            "a controller deleted": N + "if c>0 then r.MIDI_DeleteCC(TK,b%c) end",
            "another velocity": N
            + "if n>0 then r.MIDI_SetNote(TK,b%n,nil,nil,nil,nil,nil,nil,127,true) end",
            "a note muted": N
            + "if n>0 then r.MIDI_SetNote(TK,b%n,nil,true,nil,nil,nil,nil,nil,true) end",
            "undo and redo": "r.Undo_DoUndo2(0) r.Undo_DoRedo2(0) TK=r.GetActiveTake(r.GetMediaItem(0,0))",
        }
        # place, length, channel, values. Not: selected, muted
        same = lambda f: " ".join(f[: 6 if f[0] == "n" else 4 if f[0] == "x" else 6])
        for trial in range(110):
            put(r, random_events(rnd, rnd.choice((4, 12, 30))))
            r.lua(f'r.Undo_OnStateChangeEx2(0,"events{trial}",-1,-1)')
            n = int(r.lua("O=E.read(TK) return #O.rows"))
            if n == 0:
                continue
            pick = rnd.sample(range(1, n + 1), rnd.choice((1, 1, min(n, 3))))
            lines = plain(
                r.lua(
                    f'P={{}} local o={{}} for _,i in ipairs{{{",".join(map(str, pick))}}} do P[#P+1]=O.rows[i] o[#o+1]=LINE(O.rows[i]) end return table.concat(o,"\\n")'
                )
            )
            other = rnd.choice(sorted(OTHER))
            r.lua(
                f'local a,b={rnd.randrange(0, END - 300)},{rnd.randrange(1000)} {OTHER[other]} r.Undo_OnStateChangeEx2(0,"other",-1,-1)'
            )
            base = raw(r)
            now = Slow(r.lua("return READ(TK)"))
            sel = []
            for w in lines:
                q = [
                    x
                    for x in now.l
                    if same(x) == same(w.split(" ")) and not any(x is y for y in sel)
                ]
                if q:
                    sel.append(q[0])
            gone = len(sel) < len(lines)
            what, how = (
                rnd.choice(("t", "t", "len", "ch", "num", "val")),
                rnd.choice((None, None, "past", "same")),
            )
            d = rnd.choice((1, -1, rnd.randrange(-12, 13), rnd.randrange(-900, 900)))
            now.link()
            had = (
                r.lua(
                    f'NEW=E.plan(O,P,"{what}",{d},{json.dumps(how) if how else "nil"}) return tostring(NEW~=nil)'
                )
                == "true"
            )
            want = had and not gone and now.edit(sel, what, d, how)
            now.follow()
            got = r.lua(
                'if not NEW then return "false" end local a,b=STEP("x",function() local a,b=E.commit(O,NEW) return a and true or false,b end) return tostring(a)..tostring(b)'
            )
            after = sorted(plain(r.lua("return READ(TK)")))
            good = (
                after == now.text()
                and got.startswith("true") == want
                and (want or raw(r) == base)
                and (not (had and gone) or "elsewhere" in got)
            )
            if want:
                und = r.lua(
                    "local n=r.Undo_CanUndo2(0) r.Undo_DoUndo2(0) TK=r.GetActiveTake(r.GetMediaItem(0,0)) return n"
                )
                good = good and und == "ReaPertino: x" and raw(r) == base
                done += 1
                kinds.add(other)
            left += had and gone
            if not good:
                bad += 1
                T.check(
                    f"{trial}: {what} {d} {how}, meanwhile {other}",
                    False,
                    (
                        got,
                        want,
                        gone,
                        [x for x in after if x not in now.text()][:3],
                        [x for x in now.text() if x not in after][:3],
                    ),
                )
            if bad > 5:
                break
        T.check(
            f"{done} random edits with a second editor, {left} left out because their events were gone, {len(kinds)} kinds of changes in between",
            bad == 0 and done > 70 and left >= 5 and len(kinds) == len(OTHER),
            (bad, done, left, kinds),
        )
        END_ = (END, 0, b"\xb0\x7b\0")
        put(r, [(0, 0, b"\x90\x3c\x50"), (240, 0, b"\x80\x3c\0"), END_])
        q = r.lua("""O=E.read(TK) local new=E.plan(O,{O.rows[1]},"t",480) P0=r.EnumProjects(-1) r.Main_OnCommand(41929,0) local a,b=E.commit(O,new) r.Main_OnCommand(40860,0) r.SelectProjectInstance(P0) local c=E.commit(O,new) O=E.read(TK) new=E.plan(O,{O.rows[1]},"t",480)
          r.DeleteTrackMediaItem(r.GetTrack(0,0),r.GetMediaItem(0,0)) local d,e=E.commit(O,new) return tostring(a)..b:sub(1,16).." "..tostring(c~=false).." "..tostring(d)..e:sub(1,16)""")
        T.check(
            "another project, a deleted region: left out",
            q == "falseThis was changed true falseThis was changed",
            q,
        )


def test_order(T):
    """events that only mean something in their order (RPN, NRPN, bank and program), the end of a region, loops, notes of length 0, the grid, Unquantize"""
    r = engine()
    with r:
        r.close_about()
        setup(r)
        r.lua("TAKE()")
        END_ = (END, 0, b"\xb0\x7b\0")
        B = lambda *l: [bytes(x) for x in l]
        cc = lambda a, v: (0xB0, a, v)
        bad = n = 0
        SEQ = {
            "RPN": B(cc(101, 0), cc(100, 1), cc(6, 12), cc(38, 0), cc(100, 127), cc(101, 127)),
            "NRPN": B(cc(99, 5), cc(98, 6), cc(6, 7), cc(96, 0)),
            "bank and program": B(cc(0, 1), cc(32, 2), (0xC0, 5)),
            "the fine half first": B(cc(32, 2), cc(0, 1), (0xC0, 5)),
        }
        param = {6, 38, 96, 97, 98, 99, 100, 101}
        note = [(960, 0, b"\x90\x3c\x50"), (1200, 0, b"\x80\x3c\0")]
        here = B(cc(7, 100), cc(101, 0), cc(100, 2), cc(6, 1), (0xE0, 0, 64))
        got = lambda: [m for t, f, m in unstream(bytes.fromhex(raw(r)))[:-1] if t == 960]
        run = lambda l, s: any(l[i : i + len(s)] == s for i in range(len(l)))
        WAYS = {
            "moved": (lambda i: 250, 'E.plan(O,P,"t",710)'),
            "to one place": (lambda i: 250 + 3 * i, 'E.plan(O,P,"t",710,"same")'),
            "on the grid": (lambda i: 945 + 3 * i, "E.grid(O,P,1)"),
            "pasted": (lambda i: 250, "E.paste(O,E.copy(O,P),1)"),
            "to another channel": (lambda i: 960, 'E.plan(O,P,"ch",3)'),
        }
        for name, seq in SEQ.items():
            for where, there in (
                ("alone", []),
                ("onto another sequence", here),
                ("onto its like", seq),
            ):
                for way, (at, code) in WAYS.items():
                    if there and "channel" in way:
                        continue
                    # chosen in the wrong order: the line under the mouse stands first
                    put(
                        r,
                        sorted(
                            [(at(i), 0, m) for i, m in enumerate(seq)]
                            + [(960, 0, m) for m in there]
                            + note
                            + [END_],
                            key=lambda e: e[0],
                        ),
                    )
                    r.lua(
                        f"O=E.read(TK) P={{}} for i=1,{len(seq)} do P[i]=O.rows[i] end {'' if way == 'pasted' or way == 'to one place' else 'table.insert(P,1,table.remove(P))'} E.commit(O,({code}))"
                    )
                    l = got()
                    n += 1
                    want = [bytes([m[0] | 3]) + m[1:] for m in seq] if "channel" in way else seq
                    p = [m for m in l if m[0] >> 4 == 11 and m[1] in param]
                    b = [m for m in l if m[0] >> 4 == 12 or m[0] >> 4 == 11 and m[1] in (0, 32)]
                    good = (
                        run(p, want) and (there is not here or run(p, here[1:4]))
                        if name in ("RPN", "NRPN")
                        else [m for m in b if m[0] >> 4 == 11][-2:] == want[:2]
                        and b[-1] == want[-1]
                    )
                    if len(l) != len(seq) + len(there) + 1 or not good:
                        bad += 1
                        T.check(
                            f"{name}, {way}, {where}: in its order", False, [m.hex() for m in l]
                        )
        T.check(
            f"RPN, NRPN, bank and program keep their order in {n} edits",
            bad == 0 and n == 52,
            (bad, n),
        )
        torn = []  # REAPER's own sorting tears them apart when the fine half is selected
        for i in range(6):
            put(r, [(960, 0, m) for m in SEQ["RPN"]] + [END_])
            r.lua(
                f'O=E.read(TK) E.select(O,{{[O.rows[{i + 1}]]=true}}) O=E.read(TK) E.commit(O,E.plan(O,{{O.rows[{i + 1}]}},"val",5))'
            )
            w = [
                bytes([*m[:2], min(127, m[2] + 5) if k == i else m[2]]).hex()
                for k, m in enumerate(SEQ["RPN"])
            ]
            if [m.hex() for m in got()] != w:
                torn.append((i, [m.hex() for m in got()]))
        T.check("one selected part gets another value: it stays in its place", not torn, torn)
        q = r.lua("""TAKE() r.SetMediaItemInfo_Value(IT,"D_LENGTH",6) TK=r.GetActiveTake(IT) r.MIDI_InsertNote(TK,false,false,0,240,0,60,80,false) O=E.read(TK) local c=E.copy(O,{O.rows[1]}) local o={}
          for _,at in ipairs{1,5,9.5,13,-1} do local new,out=E.paste(O,c,at) local t="-" for n in pairs(new) do if n.new then t=n.t end end o[#o+1]=t end return table.concat(o," ")""")
        T.check(
            "a loop: what is pasted in a later round goes into the source",
            q == "960 960 1440 - -",
            q,
        )
        put(
            r,
            [
                (0, 0, b"\x90\x3c\x50"),
                (480, 0, b"\x80\x3c\0"),
                (1000, 0, b"\x90\x40\x50"),
                (1000, 0, b"\x80\x40\0"),
                (3700, 0, b"\x90\x3e\x50"),
                (3800, 0, b"\x80\x3e\0"),
                END_,
            ],
        )
        q = r.lua("""local o={} local function N() local s={} for _,n in ipairs(E.read(TK).rows) do s[#s+1]=n.t.."+"..n.b-n.t end return table.concat(s," ") end o[1]=N() O=E.read(TK) E.commit(O,E.plan(O,{O.rows[1]},"t",9999)) o[2]=N() O=E.read(TK) E.commit(O,E.plan(O,{O.rows[1]},"t",10)) o[3]=N()
          O=E.read(TK) local new,out=E.grid(O,O.rows,1) E.commit(O,new) o[4]=N().." "..out return table.concat(o," | ")""")
        T.check(
            "the end of the region: a note keeps its length, Q leaves alone what belongs on the end; length 0 stays short",
            q
            == "0+480 1000+0 3700+100 | 1000+0 3360+480 3700+100 | 1010+1 3360+480 3700+100 | 960+1 2880+480 3700+100 1"
            or q
            == "0+480 1000+0 3700+100 | 1000+0 3360+480 3700+100 | 1010+1 3360+480 3700+100 | 960+1 3360+480 3700+100 2",
            q,
        )

        # REAPER knows where quantized notes were. An edit keeps that for all that it does not move
        for name, edit, want in (
            ("a selection", "E.select(O,{[O.rows[2]]=true})", "20-130 250-400 700-990"),
            ("a velocity", 'E.commit(O,E.plan(O,{O.rows[2]},"val",9))', "20-130 250-400 700-990"),
            (
                "another place of one note",
                'E.commit(O,E.plan(O,{O.rows[2]},"t",7))',
                "20-130 247-397 700-990",
            ),
        ):
            r.lua(
                """TAKE() for i,n in ipairs{{20,130},{250,400},{700,990}} do r.MIDI_InsertNote(TK,true,false,n[1],n[2],0,58+2*i,90,true) end r.MIDI_Sort(TK)
                r.SetMediaItemSelected(IT,true) r.Main_OnCommand(40153,0) ME=r.MIDIEditor_GetActive() r.MIDIEditor_OnCommand(ME,40469)
                function PLACES() local o={} for i=0,2 do local _,_,_,a,b=r.MIDI_GetNote(TK,i) o[i+1]=string.format("%d-%d",a,b) end return table.concat(o," ") end"""
            )
            quantized = r.lua("return PLACES()")
            r.lua(f"O=E.read(TK) {edit}")
            r.lua("r.MIDI_SelectAll(TK,true) r.MIDIEditor_OnCommand(ME,40402)")
            unquantized = r.lua("local s=PLACES() r.MIDIEditor_OnCommand(ME,2) return s")
            T.check(
                f"{name}, then Unquantize",
                quantized == "0-110 240-390 720-1010" and unquantized == want,
                (quantized, unquantized),
            )


def test_places(T):
    r = engine()
    with r:
        r.close_about()
        setup(r)
        r.lua(SONG)
        L = lambda c: r.lua(c)
        q = L("""SONG(1,1) local bad={} math.randomseed(5) for i=1,3000 do local k=math.random(0,75*960) local q=k/960 local p=E.place(q) local back=E.from_place(p)
          local s=r.format_timestr_pos(E.time(q)+1e-7,"",2) local m,b,h=s:match("(%-?%d+)%.(%d+)%.(%d+)") local _,_,_,_,d=r.TimeMap_GetMeasureInfo(0,p[1]-1) local part=((p[3]-1)*240+p[4]-1)/(3840/d)
          if h=="00" and part>.995 then m=p[1] b=p[2]+1 end if math.abs(back-q)>1e-7 or p[1]~=tonumber(m) or math.abs(p[2]+part-tonumber(b)-tonumber(h)/100)>.0101 then bad[#bad+1]=q..": "..table.concat(p,".").." "..s.." "..back end end return #bad.." "..(bad[1] or "")""")
        T.check("3000 places as REAPER shows them, and back", q == "0 ", q)
        T.check(
            "typed places",
            L(
                'local o={} for _,s in ipairs{"7","7 2","7.2.2.5","7, 3","3 / 2","a","7 9 1 1","1 1 1 1 1"} do local n=E.numbers(s) o[#o+1]=n and ("%.4f"):format(E.from_place(n)) or "-" end return table.concat(o," ")'
            )
            == "24.0000 24.5000 24.7542 25.0000 - - 28.0000 -",
            L("return E.from_place{7,2,2,5}"),
        )
        T.check(
            "a bar further is the same place in the bar",
            L(
                'return E.step(17,1,2).." "..E.step(24.5,1,4).." "..E.step(38.5,1,-4).." "..E.step(24.5,2,1).." "..E.step(24.5,3,-1)'
            )
            == "25.0 38.5 24.5 25.0 24.25",
            L(
                'return E.step(17,1,2).." "..E.step(24.5,1,4).." "..E.step(38.5,1,-4).." "..E.step(24.5,2,1).." "..E.step(24.5,3,-1)'
            ),
        )
        T.check(
            "lengths",
            L(
                'return table.concat(E.length(0,5.3),".").." "..table.concat(E.length(24,28),".").." "..E.from_length(24,{1,1,0,0})'
            )
            == "1.1.1.48 1.1.0.0 4.0",
            L(
                'return table.concat(E.length(0,5.3),".").." "..table.concat(E.length(24,28),".").." "..E.from_length(24,{1,1,0,0})'
            ),
        )
        q = L(
            'r.SNM_SetIntConfigVar("projmeasoffs",-3) local a=table.concat(E.place(0),".").." "..E.from_place{-2} r.SNM_SetIntConfigVar("projmeasoffs",0) return a.." "..table.concat(E.place(-1.5),".").." "..E.from_place(E.place(-5.25))'
        )
        T.check("other first bar, places before the start", q == "-2.1.1.1 0.0 0.3.3.1 -5.25", q)
        q = L(
            'local o={} for _,t in ipairs{0,61.5,3723.25} do local c=E.clock(t) o[#o+1]=table.concat(c,":").."="..("%.4f"):format(E.from_clock(table.concat(c,":"))) end o[#o+1]=E.from_clock("1:05").." "..E.from_clock("2.5").." "..tostring((E.from_clock("x"))) return table.concat(o," ")'
        )
        T.check(
            "times",
            q.replace("65.0", "65")
            == "0:0:0:0:0=0.0000 0:1:1:15:0=61.5000 1:2:3:7:40=3723.2500 65 2.5 nil",
            q,
        )
        T.check(
            "note names",
            L(
                'return E.note_name(60).." "..E.note_name(0).." "..E.note_name(127).." "..E.note_number("c#3").." "..E.note_number("Bb-1").." "..E.note_number("61").." "..tostring((E.note_number("H2"))).." "..tostring((E.note_number("A9")))'
            )
            == "C3 C-2 G8 61 22 61 nil nil",
        )
        # the controllers of the MIDI 1.0 standard, written down from its table 3 and not from the
        # list: number, words of the name there. All others have no name
        std = {
            0: "bank msb",
            1: "mod",
            2: "breath",
            4: "foot",
            5: "port time",
            6: "data msb",
            7: "volume",
            8: "balance",
            10: "pan",
            11: "express",
            12: "effect 1",
            13: "effect 2",
            16: "general 1",
            17: "general 2",
            18: "general 3",
            19: "general 4",
            64: "sustain",
            65: "portamento",
            66: "sostenuto",
            67: "soft",
            68: "legato",
            69: "hold 2",
            70: "variation",
            71: "resonance",
            72: "release",
            73: "attack",
            74: "cutoff",
            75: "decay",
            76: "vib rate",
            77: "vib depth",
            78: "vib delay",
            79: "sound 10",
            80: "general 5",
            81: "general 6",
            82: "general 7",
            83: "general 8",
            84: "port ctrl",
            88: "velocity",
            91: "reverb",
            92: "tremolo",
            93: "chorus",
            94: "detune",
            95: "phaser",
            96: "data +",
            97: "data -",
            98: "nrpn lsb",
            99: "nrpn msb",
            100: "rpn lsb",
            101: "rpn msb",
            120: "sound off",
            121: "reset",
            122: "local",
            123: "notes off",
            124: "omni off",
            125: "omni on",
            126: "mono",
            127: "poly",
        }
        std.update({n + 32: std[n].replace(" msb", "") + " lsb" for n in range(32) if n in std})
        names = L(
            'local o={} for i=0,127 do o[#o+1]=tostring(E.CONTROL[i]) end return table.concat(o,"\\n")'
        ).split("\n")
        odd = [
            (n, x, std.get(n))
            for n, x in enumerate(names)
            if (x != "nil") != (n in std)
            or n in std
            and not all(w in x.lower() for w in std[n].split())
            or n in (100, 101)
            and not x.startswith("RPN")
        ]
        T.check(
            "128 controller names as in the MIDI standard, no two alike",
            len(names) == 128 and not odd and len(set(names) - {"nil"}) == len(std),
            odd[:6],
        )
        # a project that starts at 1 h: a place shows it, a length does not
        q = L(
            """r.SNM_SetDoubleConfigVar("projtimeoffs",3600) local a=table.concat(E.clock(1.5,true),":").." "..table.concat(E.clock(1.5),":").." "..E.from_clock("1:00:02").." "..E.from_clock("2",true).." " local bad=0 for i=1,300 do local t=i*7.31 if math.abs(E.from_clock(table.concat(E.clock(t),":"))-t)>4e-4 or math.abs(E.from_clock(table.concat(E.clock(t,true),":"),true)-t)>4e-4 then bad=bad+1 end end r.SNM_SetDoubleConfigVar("projtimeoffs",0) return a..bad"""
        ).replace("2.0", "2")
        T.check(
            "a project that starts at one hour: places with it, lengths without, there and back",
            q == "0:0:1:15:0 1:0:1:15:0 2 2 0",
            q,
        )
        # loops, offsets, play rate, a take that ignores the tempo of the project: which events are
        # heard, where the playhead stands, one tick there and back
        for rate, offs, loop, length, own in (
            (1, 0, 1, 9, 0),
            (1, 0.8, 1, 9, 0),
            (1.37, 0.8, 1, 7.3, 0),
            (0.71, 0.3, 0, 2.2, 0),
            (1, 0, 0, 30, 0),
            (1.25, 0.4, 1, 8, 97),
        ):
            q = L(f"""SONG(1,1) local it=r.GetMediaItem(0,1) local tk=r.GetActiveTake(it) r.SetMediaItemTakeInfo_Value(tk,"D_PLAYRATE",{rate}) r.SetMediaItemTakeInfo_Value(tk,"D_STARTOFFS",{offs}) r.SetMediaItemInfo_Value(it,"B_LOOPSRC",{loop}) r.SetMediaItemInfo_Value(it,"D_LENGTH",{length}) if {own}>0 then r.BR_SetMidiTakeTempoInfo(tk,true,{own},4,4) end r.UpdateTimeline()
              local a=E.read(tk) local bad={{}} local at,len=r.GetMediaItemInfo_Value(it,"D_POSITION"),{length} local f,l=r.MIDI_GetPPQPosFromProjTime(tk,at),r.MIDI_GetPPQPosFromProjTime(tk,at+len)
              for t=0,a.stop-1,97 do local on=false for k=0,30 do local x=t+k*a.stop if x>=f-.01 and x<l-.01 and (k==0 or {loop}==1) then on=true end end if on~=E.heard(a,t) then bad[#bad+1]="heard "..t end
                local d=E.way(a,t,1/960) if t+d<a.stop and E.way(a,t+d,-1/960)~=-d then bad[#bad+1]="way "..t end end
              for i=0,40 do local x=at-1+i*(len+2)/40 local p=E.playhead(a,x) local want if x>=at and x<at+len then want=r.MIDI_GetPPQPosFromProjTime(tk,x) while {loop}==1 and want>=a.stop do want=want-a.stop end if want>a.stop then want=nil end end if (p==nil)~=(want==nil) or p and math.abs(p-want)>1e-6 then bad[#bad+1]="playhead "..x.." "..tostring(p).." "..tostring(want) end end
              local b=select(2,r.MIDI_GetAllEvts(tk,"")) for _,d in ipairs{{1,-1}} do local n=a.rows[3] E.commit(a,E.plan(a,{{n}},"t",E.way(a,n.t,d/960))) local z=E.read(tk) for _,m in ipairs(z.rows) do if m.m==n.m then E.commit(z,E.plan(z,{{m}},"t",E.way(z,m.t,-d/960))) break end end if select(2,r.MIDI_GetAllEvts(tk,""))~=b then bad[#bad+1]="back" end end return #bad.." "..(bad[1] or "")""")
            T.check(f"rate {rate}, offset {offs}, loop {loop}, own tempo {own}", q == "0 ", q)
        # regions: all by one bar over tempo changes, each lands on its own place in bars; back is
        # exact; volume points go along as REAPER is set
        for base in ((1, 1), (0, 0)):
            L(
                f'SONG{base} r.SNM_SetIntConfigVar("envattach",1) r.Undo_OnStateChangeEx2(0,"start",-1,-1)'
            )
            a = L("return SNAP()")
            q = L(
                """W={} for i,x in ipairs(E.regions()) do if i%2==0 then W[#W+1]=x end end local want={} for i,x in ipairs(W) do want[i]=x.q+4 end r.SetMediaItemSelected(r.GetMediaItem(0,0),true) local ok=STEP("m",function() return E.move_regions(W,4) end) local bad=0 for i,x in ipairs(W) do if math.abs(E.qn(r.GetMediaItemInfo_Value(x.it,"D_POSITION"))-want[i])>1e-7 then bad=bad+1 end end return tostring(ok)..bad.." "..r.CountSelectedMediaItems(0)..tostring(r.IsMediaItemSelected(r.GetMediaItem(0,0)))"""
            )
            T.check(f"regions a bar later {base}", q == "true0 1true", q)
            b = L(
                'local by={} for _,x in ipairs(E.regions()) do by[tostring(x.it)]=x end local l={} for i,x in ipairs(W) do l[i]=by[tostring(x.it)] end STEP("m",function() return E.move_regions(l,-4) end) return SNAP()'
            )
            T.check(
                "... and back",
                [x for x in a.split("\n") if x[:3] != "env"]
                == [x for x in b.split("\n") if x[:3] != "env"],
                [x for x in zip(a.split("\n"), b.split("\n")) if x[0] != x[1]][:3],
            )
            q = L("r.Undo_DoUndo2(0) r.Undo_DoUndo2(0) return SNAP()")
            T.check("... and undone", q == a)
        q = L(
            """SONG(1,1) local a=E.regions() local len=function(i) return ("%.4f"):format(E.regions()[i].e-E.regions()[i].q) end local o={} E.size_regions({a[1],a[3]},1) o[1]=len(1).." "..len(3) E.size_regions({E.regions()[1],E.regions()[3]},-1) o[2]=len(1).." "..len(3) E.size_regions({E.regions()[1]},-100) o[3]=len(1) return table.concat(o," ")"""
        )
        T.check(
            "lengths of regions",
            q.split()[0] == "8.0000"
            and q.split()[2] == "7.0000"
            and abs(float(q.split()[1]) - float(q.split()[3]) - 1) < 1e-3
            and float(q.split()[4]) < 0.0011,
            q,
        )
        q = L(
            """SONG(1,1) local a=E.regions() r.SetMediaItemInfo_Value(a[2].it,"C_LOCK",1) local s=SNAP() local o={} for _,f in ipairs{"move_regions","size_regions","delete_regions"} do local x,y=E[f](a,1) o[#o+1]=tostring(x)..tostring(y and y:match("locked")) end return table.concat(o," ").." "..tostring(SNAP()==s)"""
        )
        T.check(
            "one locked region: nothing moves", q == "falselocked falselocked falselocked true", q
        )
        q = L(
            'SONG(1,1) local a=E.regions() local x,y=a[1],a[4] local w=x.q+1.5 local z=y.e-y.q E.move_regions({x,y},1.5,"same") local o={} for _,n in ipairs{x,y} do o[#o+1]=("%.4f"):format(E.qn(r.GetMediaItemInfo_Value(n.it,"D_POSITION"))-w) end return table.concat(o," ")'
        )
        T.check("two regions to the same place", q == "0.0000 0.0000", q)
        q = L(
            """SONG(1,1) local a=E.regions() local o={tostring(E.name_region(a[1],"New")),tostring(E.name_region(a[1],"New")),E.region_name(a[1]),tostring(E.name_region(a[2],"Empty one")),E.region_name(a[2]),tostring(E.mute_regions(a,1)),tostring(E.mute_regions(a,1)),#E.regions(true),tostring(E.move_regions({a[1]},-9))} E.delete_regions{a[1],a[2]} o[#o+1]=#E.regions() return table.concat(o,"|")"""
        )
        T.check("names, mute, delete", q == "true|false|New|true|Empty one|true|false|5|false|9", q)
        # markers and arrangement markers
        L('SONG(1,1) r.Undo_OnStateChangeEx2(0,"start",-1,-1)')
        a = L("return SNAP()")
        q = L(
            """local m=E.markers() local o={#m} STEP("m",function() return E.move_markers(m,4) end) for i,x in ipairs(E.markers()) do if math.abs(x.q-m[i].q-4)>1e-7 or x.area and math.abs(x.e-m[i].e-4)>1e-7 or x.id~=m[i].id then o[#o+1]=i end end STEP("m",function() return E.move_markers(E.markers(),-4) end) o[#o+1]=tostring(E.move_markers(E.markers(),0)) return table.concat(o," ")"""
        )
        T.check("all markers a bar later", q == "6 false", q)
        b = L("return SNAP()")
        T.check(
            "... and back",
            a == b,
            [x for x in zip(a.split("\n"), b.split("\n")) if x[0] != x[1]][:3],
        )
        q = L("r.Undo_DoUndo2(0) r.Undo_DoUndo2(0) return SNAP()")
        T.check("... and undone", q == a)
        q = L(
            """local m=E.markers() local by=function(n) for _,x in ipairs(E.markers()) do if x.name==n then return x end end end local o={} E.move_markers({by"m1"},60) o[1]=("%.3f %.3f"):format(by"m1".q-m[2].q,by"m1".e-m[2].e) E.move_markers({by"m1"},-60) o[2]=("%.3f %.3f"):format(by"m1".q-m[2].q,by"m1".e-m[2].e) E.size_markers({by"m1",by"m0"},2) o[3]=("%.3f"):format(by"m1".e-m[2].e) E.name_marker(by"m0","Verse") E.color_markers({by"Verse"},0x1000000|255) o[4]=tostring(by"Verse".own) o[5]=tostring(E.new_marker(by"Verse".q)) o[6]=#E.markers() local id=E.new_marker(8) o[7]=#E.markers() id=E.new_marker(12,20) for _,x in ipairs(E.markers()) do if x.id==id then o[8]=x.q.." "..x.e end end o[9]="-" E.delete_markers{by"m1",by"m2",by"m3"} o[10]=#E.markers() r.Main_OnCommand(40589,0) r.Main_OnCommand(40569,0) local x,y=E.move_markers({by"Verse"},1) o[11]=tostring(x)..y:sub(1,18) r.Main_OnCommand(40570,0) o[12]=E.move_markers({by"Verse"},1) and "moved" return table.concat(o,"|")"""
        )
        T.check(
            "far moves, length, name, colour, new, delete, locked",
            q.replace("-0.000", "0.000")
            == "60.000 60.000|0.000 0.000|2.000|true|false|6|7|12.0 20.0|-|5|falseMarkers are locked|moved",
            q,
        )


TEMPO = r"""-- do the times of the markers fit their tempos and places?
function WHOLE() local t,q,b,l0=0,0,nil,nil for i=0,r.CountTempoTimeSigMarkers(0)-1 do local _,tt,_,_,bpm,_,_,l=r.GetTempoTimeSigMarker(0,i) local qq=r.TimeMap2_timeToQN(0,tt) if b then t=t+(qq-q)*60/(l0 and (b+bpm)/2 or b) end if math.abs(t-tt)>2e-3 then return false end q,b,l0=qq,bpm,l end return true end
function LIST() local o={} for _,x in ipairs(E.tempos()) do local m,a,_,b=E.bar_of(x.q) o[#o+1]=("t %d %.4f %.4f %s"):format(m,(x.q-a)/b+1e-9,x.bpm,x.line and "ramp" or "-") end for _,x in ipairs(E.signatures()) do o[#o+1]=("s %d %d/%d"):format(x.m,x.n,x.d) end return table.concat(o,"\n") end
function HEARD(a,b) local o={} for q=a,b,.5 do o[#o+1]=("%.3f"):format(r.TimeMap2_QNToTime(0,q)) end return table.concat(o," ") end
function T_(l) local a,o=E.tempos(),{} for i,k in ipairs(l) do o[i]=a[k] end return o end function S_(l) local a,o=E.signatures(),{} for i,k in ipairs(l) do o[i]=a[k] end return o end"""


def test_tempo(T):
    r = engine()
    with r:
        r.close_about()
        setup(r)
        r.lua(SONG)
        r.lua(TEMPO)
        L = lambda c: r.lua(c)
        k = Keys(r.d, r)

        # the same as REAPER's own dialog, for every place in the project
        def at(x, y):
            k.move(x, y)
            time.sleep(0.1)
            k.button(1, 1)
            time.sleep(0.05)
            k.button(1, 0)
            time.sleep(0.2)

        def typed(s):
            [k.press({".": "period"}.get(c, c), 0.01, seen=False) for c in s]

        def dialog(i, *steps):
            L(f"r.defer(function() r.EditTempoTimeSigMarker(0,{i}) end) return 1")
            wait(lambda: "Edit Tempo" in str(r.windows()))
            time.sleep(0.3)
            r.xkey("focus:Edit Tempo")
            for s in steps:
                if isinstance(s, str):
                    typed(s)
                else:
                    at(*s[:2])
                    if len(s) > 2:
                        k.press("cmd+a", seen=False)
                        typed(s[2])
            time.sleep(0.2)
            k.press("enter", seen=False)
            wait(lambda: "Edit Tempo" not in str(r.windows()))
            time.sleep(0.3)

        # an older REAPER marks more bars as "partial before it" (flag 4) while something moves over
        # them, and forgets it again: that is not compared. And before 7.23 its dialog counts the
        # way with
        # the tempo and the signature of the change that moves, so it lands beside the bar that was
        # typed: there only the place is asked, for the bar that a present REAPER brings it to
        def same(what, base, a, b, q):
            if VERSION < 7061:
                a, b = (
                    re.sub(r"flag ([4567])\.", lambda m: f"flag {int(m[1]) - 4}.", x)
                    for x in (a, b)
                )
            if VERSION < 7023 and "later" in what:
                T.check(
                    f"{what} {base}: at its bar",
                    (
                        "tempo 13.142857 28.000000 140.000000 7"
                        if "signature" in what
                        else "tempo 11.000000 22.000000 140.000000 -1"
                    )
                    in b,
                    (q, b),
                )
                return
            # its dialog says 17.43: 24.5 beats at 140 after 8 s are 18.5
            if VERSION < 7023 and what == "signature earlier" and a != b:
                T.check(
                    f"{what} {base}: times that fit the tempos",
                    base == (0, 0) and "tempo 18.500000 40.500000 100.000000 4" in b,
                    (q, b),
                )
                return
            T.check(
                f"{what} {base}: as with the dialog",
                a == b,
                (q, [x for x in zip(a.split("\n"), b.split("\n")) if x[0] != x[1]][:4]),
            )

        for base in ((0, 0), (1, 1)):
            for name, steps, code in (
                ("tempo of the first one", (0, "100"), "E.set_tempo(T_{1},-20)"),
                ("tempo of the second", (1, "90.5"), "E.set_tempo(T_{2},-49.5)"),
                ("a tempo later", (1, (235, 22, "6.3.00")), "E.move_tempos(T_{2},6)"),
                ("a tempo earlier", (1, (235, 22, "4.2.50")), "E.move_tempos(T_{2},-2.5)"),
                (
                    "time signature 5/8",
                    (2, (197, 88, "5"), (248, 88, "8")),
                    "E.set_signature(S_{2},5,8)",
                ),
                ("3/4 at the start", (0, (197, 88, "3")), "E.set_signature(S_{1},3)"),
                (
                    "a signature without tempo changes",
                    (5, (197, 88, "5")),
                    "E.set_signature(S_{4},5)",
                ),
                (
                    "the signature goes, its tempo stays",
                    (2, (16, 88)),
                    "E.delete_signatures(S_{2})",
                ),
                ("the tempo goes, its signature stays", (2, (16, 56)), "E.delete_tempos(T_{3})"),
            ):
                L(f"SONG{base}")
                dialog(*steps)
                a = L("return SNAP()")
                L(f"SONG{base}")
                q = L(f"local x,y={code} return tostring(x)..tostring(y)")
                b = L("return SNAP()")
                same(name, base, a, b, q)
        # a signature without a tempo of its own: REAPER moves it as a whole
        for base in ((0, 0), (1, 1)):
            for name, pos, d in (("later", "8.1.00", 1), ("earlier", "5.1.00", -2)):
                S = f"SONG{base} r.GetSetTempoTimeSigMarkerFlag(0,2,3,true) "
                L(S)
                dialog(2, (235, 22, pos))
                a = L("return SNAP()")
                q = L(S + f"local x,y=E.move_signatures(S_{{2}},{d}) return tostring(x)")
                b = L("return SNAP()")
                same(f"signature {name}", base, a, b, q)
        # in a ramp: the tempo that is heard stays the same, whatever is done with the signature
        L(
            "EMPTY(1,1) local S=r.SetTempoTimeSigMarker S(0,-1,0,-1,-1,120,4,4,false) S(0,-1,-1,4,0,60,0,0,true) S(0,-1,-1,12,0,180,0,0,false)"
        )
        h = L("return HEARD(0,60)")
        q = L('local a=tostring((E.new_signature(33))) return a..LIST():gsub("\\n","|")')
        near = lambda a, b: all(
            abs(float(x) - float(y)) < 0.0011 for x, y in zip(a.split(), b.split())
        )
        g = L("return HEARD(0,48)")
        T.check(
            "a signature inside a ramp keeps it",
            near(g, h) and q.count("ramp") == 2 and "|s 8 4/4" in q,
            (q, g[-60:], h[:9]),
        )
        q = L("local x,y=E.delete_tempos(T_{3}) return tostring(x)..tostring(y)")
        T.check("... its tempo cannot go", q.startswith("falseThe time signature at"), q)
        q = L("E.delete_signatures(S_{2}) return HEARD(0,48)")
        T.check("... the signature can", near(q, h), q[-60:])
        q = L(
            'local a={E.new_tempo(20)} local b={E.new_tempo(20)} local c={E.move_tempos(T_{1},4)} local d={E.move_tempos(T_{2},4)} local e={E.delete_signatures(S_{1})} local f={E.move_signatures(S_{1},1)} r.Main_OnCommand(40592,0) r.Main_OnCommand(40569,0) local g={E.set_tempo(T_{1},5)} r.Main_OnCommand(40570,0) local o={} for i,x in ipairs{a,b,c,d,e,f,g} do o[i]=tostring(x[1])..tostring(x[2]):sub(1,12) end return table.concat(o,"|")'
        )
        T.check(
            "refused with a word",
            q.split("|")[1:]
            == [
                "falseThere is alr",
                "falseThe first te",
                "falseThere is alr",
                "falseThe first ti",
                "falseThe first ti",
                "falseTempo and ti",
            ]
            and q.startswith("truetable"),
            q,
        )
        q = L(
            'EMPTY(1,1) local a={STEP("a",function() return E.set_tempo(T_{1},-20.5) end)} local o={r.Master_GetTempo(),r.CountTempoTimeSigMarkers(0)} STEP("b",function() return E.set_signature(S_{1},7,8) end) o[3]=r.Master_GetTempo() o[4]=LIST():gsub("\\n","|") r.Undo_DoUndo2(0) r.Undo_DoUndo2(0) o[5]=r.Master_GetTempo() o[6]=LIST():gsub("\\n","|") return table.concat(o," ")'
        )
        T.check(
            "a project without tempo markers",
            q == "99.5 0 99.5 t 0 0.0000 99.5000 -|s 0 7/8 120.0 t 0 0.0000 120.0000 -|s 0 4/4",
            q,
        )
        q = L(
            'local a=E.key() E.set_key(22) local b=E.KEYS[E.key()] local _,v=r.GetProjExtState(0,"ReaPertino","key") return a..b..v'
        )
        T.check("the key of the control bar", q == "1A minor21", q)
        # random edits against a small model: {(bar, beat): tempo}, {bar: signature}; beats time base, no ramps
        rnd = random.Random(11)
        L('EMPTY(1,1) r.Undo_OnStateChangeEx2(0,"start",-1,-1)')
        tem = {(0, 0): 120.0}
        sig = {0: (4, 4)}
        bad = 0
        n = 0
        kinds = {}

        def shown():
            return sorted(
                [f"t {m} {b:.4f} {v:.4f} -" for (m, b), v in tem.items()]
                + [f"s {m} {a}/{d}" for m, (a, d) in sig.items()]
            )

        def beats(m):
            return sig[max(x for x in sig if x <= m)][0]

        for i in range(260):
            ts, ss = sorted(tem), sorted(sig)
            op = (
                rnd.choice(
                    (
                        "new t",
                        "new t",
                        "new s",
                        "new s",
                        "bpm",
                        "move t",
                        "move t",
                        "del t",
                        "sig",
                        "move s",
                        "del s",
                    )
                )
                if len(ts) < 12
                else rnd.choice(("del t", "del s", "move t", "move s", "bpm", "sig"))
            )
            before = L("return SNAP2()") if False else shown()
            old = (dict(tem), dict(sig))
            want = True
            if op == "new t":
                m, b = rnd.randrange(0, 20), rnd.choice((0, 1, 2.5))
                want = (m, b) not in tem
                q = L(
                    f'return tostring((STEP("x",function() local a,_,bt=select(2,E.bar_of(0)) local g,h=r.TimeMap_GetMeasureInfo(0,{m}) return E.new_tempo(h+{b}*({{E.bar_of(h)}})[4]) end)))'
                )
                if want:
                    tem[m, b] = tem[max(x for x in ts if x < (m, b))]
            elif op == "new s":
                m = rnd.randrange(0, 20)
                want = m not in sig
                q = L(
                    f'return tostring((STEP("x",function() local _,h=r.TimeMap_GetMeasureInfo(0,{m}) return E.new_signature(h+1) end)))'
                )
                if want:
                    sig[m] = sig[max(x for x in ss if x < m)]
            elif op == "bpm":
                l = rnd.sample(range(len(ts)), rnd.randint(1, min(3, len(ts))))
                d = rnd.randrange(-30, 31)
                want = d != 0
                q = L(
                    f'return tostring((STEP("x",function() return E.set_tempo(T_{{{",".join(str(x + 1) for x in l)}}},{d}) end)))'
                )
                d = (
                    max(d, *(5 - tem[ts[x]] for x in l))
                    if d < 0
                    else min(d, *(960 - tem[ts[x]] for x in l))
                )
                if d == 0:
                    want = False
                for x in l:
                    tem[ts[x]] += d
            elif op == "sig":
                l = rnd.sample(range(len(ss)), rnd.randint(1, min(2, len(ss))))
                a = rnd.randrange(3, 8)
                want = any(sig[ss[x]] != (a, 4) for x in l)
                q = L(
                    f'return tostring((STEP("x",function() return E.set_signature(S_{{{",".join(str(x + 1) for x in l)}}},{a},4) end)))'
                )
                for x in l:
                    sig[ss[x]] = (a, 4)
            elif op == "del t":
                x = rnd.randrange(len(ts))
                want = x > 0
                q = L(
                    f'return tostring((STEP("x",function() return E.delete_tempos(T_{{{x + 1}}}) end)))'
                )
                if want:
                    del tem[ts[x]]
            elif op == "del s":
                x = rnd.randrange(len(ss))
                want = x > 0
                q = L(
                    f'return tostring((STEP("x",function() return E.delete_signatures(S_{{{x + 1}}}) end)))'
                )
                if want:
                    del sig[ss[x]]
            elif op == "move s":
                l = rnd.sample(range(len(ss)), rnd.randint(1, min(2, len(ss))))
                d = rnd.randrange(-4, 5)
                q = L(
                    f'return tostring((STEP("x",function() return E.move_signatures(S_{{{",".join(str(x + 1) for x in l)}}},{d}) end)))'
                )
                want = 0 not in l
                if want:
                    d = max(d, 1 - min(ss[x] for x in l))
                    rest = {m: v for m, v in sig.items() if m not in [ss[x] for x in l]}
                    want = d != 0 and not any(ss[x] + d in rest for x in l)
                    if want:
                        sig = {**rest, **{ss[x] + d: sig[ss[x]] for x in l}}
            else:
                l = rnd.sample(range(len(ts)), rnd.randint(1, min(3, len(ts))))
                d = rnd.randrange(-3, 4)
                q = L(
                    f'return tostring((STEP("x",function() local l=T_{{{",".join(str(x + 1) for x in l)}}} local m,a=E.bar_of(l[1].q) local _,z=r.TimeMap_GetMeasureInfo(0,m+{d}) WAY=z-a return E.move_tempos(l,z-a) end)))'
                )
                want = 0 not in l
                if want:  # places in quarter notes from the model
                    st = [0]
                    for m in range(60):
                        st.append(st[-1] + beats(m))
                    qq = lambda p: st[p[0]] + p[1]

                    def pl(v):
                        m = max(i for i in range(60) if st[i] <= v + 1e-9)
                        return (m, round(v - st[m], 4))

                    m0 = ts[l[0]][0]
                    way = max(
                        (st[m0 + d] if m0 + d >= 0 else (m0 + d) * sig[0][0]) - st[m0],
                        1 / 960 - min(qq(ts[x]) for x in l),
                    )
                    rest = {p: v for p, v in tem.items() if p not in [ts[x] for x in l]}
                    new = {pl(qq(ts[x]) + way): tem[ts[x]] for x in l}
                    want = abs(way) > 1e-3 and not any(
                        abs(qq(a) - qq(b)) < 1e-4 for a in new for b in rest
                    )
                    if want:
                        tem = {**rest, **new}

            def read():
                t_, s_ = {}, {}
                for l in L("return LIST()").split("\n"):
                    l = l.split()
                    if l[0] == "t":
                        t_[int(l[1]), round(float(l[2]), 4)] = float(l[3])
                    else:
                        s_[int(l[1])] = tuple(int(v) for v in l[2].split("/"))
                return t_, s_

            # what stands behind it keeps its place in the music and gets other bar numbers: as with
            # REAPER's action
            if op in ("del s", "sig") and want:
                a = read()
                good = len(a[0]) == len(tem) and (
                    op == "del s"
                    or op == "sig"
                    and [v for _, v in sorted(a[1].items())] == [v for _, v in sorted(sig.items())]
                    and [v for _, v in sorted(a[0].items())] == [v for _, v in sorted(tem.items())]
                )
                if op == "del s":
                    one = L("return LIST()")
                    L("r.Undo_DoUndo2(0)")
                    # 2: times that do not fit the tempos, before or after it: REAPER's action and
                    # dialog leave that when the next signature falls into a bar, and the next
                    # action shifts bars then
                    how = L(
                        f"local x=S_{{{x + 1}}}[1] if x.f&2==0 then return 0 end local fits=WHOLE() r.SetEditCurPos2(0,x.t,false,false) r.Main_OnCommand(40617,0) return fits and WHOLE() and 1 or 2"
                    )
                    theirs = L("return LIST()")
                    if how != "0":
                        good = good and (how == "2" or theirs == one)
                        L("r.Undo_DoUndo2(0)")
                        kinds["as the action"] = kinds.get("as the action", 0) + (how == "1")
                        kinds["unfinished"] = kinds.get("unfinished", 0) + (how == "2")
                    L(f'STEP("x",function() return E.delete_signatures(S_{{{x + 1}}}) end)')
                if not good:
                    bad += 1
                    T.check(
                        f"random {i} {op}",
                        False,
                        (how, L("return tostring(WHOLE())"), theirs.split("\n"), one.split("\n"))
                        if op == "del s"
                        else (a, tem, sig, old),
                    )
                tem, sig = a
            n += want
            kinds[op] = kinds.get(op, 0) + want
            # a bar that got shorter: places behind its end are REAPER's matter, the model starts anew there
            got = sorted(L("return LIST()").split("\n"))

            # a tick is 0.00104 beats, the model has 0.001
            def near(a, b):
                a, b = [x.split() for x in a], [x.split() for x in b]
                return len(a) == len(b) and all(
                    x[:2] == y[:2]
                    and x[3:] == y[3:]
                    and (x[2] == y[2] or x[0] == "t" and abs(float(x[2]) - float(y[2])) < 3e-4)
                    for x, y in zip(a, b)
                )

            if not near(got, shown()) or (q == "true") != want:
                over = any(b >= beats(m) for m, b in tem)
                if not over:
                    bad += 1
                    T.check(
                        f"random {i} {op}",
                        False,
                        (
                            q,
                            want,
                            l if op[:4] == "move" else "",
                            d if op[:4] == "move" else "",
                            [x for x in got if x not in shown()][:4],
                            [x for x in shown() if x not in got][:4],
                            old,
                        ),
                    )
                L('EMPTY(1,1) r.Undo_OnStateChangeEx2(0,"start",-1,-1)')
                tem = {(0, 0): 120.0}
                sig = {0: (4, 4)}
                continue
            if want and i % 4 == 0:
                a = L("return LIST()")
                u = L("local n=r.Undo_CanUndo2(0) r.Undo_DoUndo2(0) return n")
                keep = tem, sig
                tem, sig = old
                if u != "ReaPertino: x" or sorted(L("return LIST()").split("\n")) != before:
                    bad += 1
                    T.check(f"undo {i} {op}", False, u)
                tem, sig = keep
                L("r.Undo_DoRedo2(0)")
                T.check("redo", L("return LIST()") == a) if L("return LIST()") != a else None
            if bad > 5:
                break
        print("  ", kinds)
        T.check(
            f"{n} random changes of tempo and signature, {kinds}", bad == 0 and n > 120, (bad, n)
        )


SONG2 = r"""function SONG2(itl,tel,seed,ramps,partial) math.randomseed(seed) local R=math.random EMPTY(itl,tel) local S,F=r.SetTempoTimeSigMarker,r.GetSetTempoTimeSigMarkerFlag
  S(0,-1,0,-1,-1,R(70,170),R(2,5),4,false) local m=0 for i=1,R(2,4) do m=m+R(1,4) local kind=R(1,3) if kind==1 then S(0,-1,-1,m,R(0,1)*1.5,R(60,180),0,0,ramps and R(1,2)==1) elseif kind==2 then S(0,-1,-1,m,0,R(60,180),R(3,7),R(1,2)*4,ramps and R(1,3)==1) else S(0,-1,-1,m,0,100,R(2,7),4,false) F(0,r.CountTempoTimeSigMarkers(0)-1,3,true) end end
  for i=1,r.CountTempoTimeSigMarkers(0)-1 do local f=F(0,i,0,false) if f&1==1 then F(0,i,f|R(0,3)*8|(partial and 4 or 0),true) end end r.UpdateTimeline()
  for i=0,2 do r.InsertTrackAtIndex(i,false) r.SetMediaTrackInfo_Value(r.GetTrack(0,i),"C_BEATATTACHMODE",i-1) end local t=r.GetTrack(0,0)
  for j=0,2 do for _,q in ipairs{0,10,22,40,61} do local tr=r.GetTrack(0,j) local it=r.CreateNewMIDIItemInProj(tr,r.TimeMap2_QNToTime(0,q),r.TimeMap2_QNToTime(0,q+7)) local tk=r.GetActiveTake(it) for x0=0,6 do local x=r.MIDI_GetPPQPosFromProjQN(tk,q+x0) r.MIDI_InsertNote(tk,false,false,x,x+480,0,60+x0,90,true) end r.MIDI_Sort(tk) end end
  for i=0,5 do local it=r.AddMediaItemToTrack(r.GetTrack(0,1)) r.SetMediaItemInfo_Value(it,"D_POSITION",i*7.3+1) r.SetMediaItemInfo_Value(it,"D_LENGTH",3) if i>2 then r.SetMediaItemInfo_Value(it,"C_BEATATTACHMODE",i-3) end end
  r.SetOnlyTrackSelected(t) r.Main_OnCommand(40406,0) local e=r.GetTrackEnvelopeByName(t,"Volume") for i=0,20 do r.InsertEnvelopePoint(e,i*2.1,.5+i/50,0,0,false,true) end r.Envelope_SortPoints(e)
  for i=0,5 do r.AddProjectMarker2(0,i%2==1,i*6.1+2,i*6.1+4,"m"..i,-1,0) end r.GetSet_LoopTimeRange2(0,true,true,9,20,false) r.SetEditCurPos2(0,17,false,false) r.SelectAllMediaItems(0,false) r.UpdateTimeline() end
function MAP() local o={} for i=0,r.CountTempoTimeSigMarkers(0)-1 do local _,t,m,b,bpm,n,d,l=r.GetTempoTimeSigMarker(0,i) o[#o+1]=("%d %.3f %.3f %d/%d %s %d"):format(m,b,bpm,n,d,l and "ramp" or "-",r.GetSetTempoTimeSigMarkerFlag(0,i,0,false)) end return table.concat(o,"\n") end
function FIND(list,i) for n,x in ipairs(list) do if x.i==i then return x end end end"""


def test_dialog(T):
    """changes of tempo and time signature in random songs against REAPER's own dialog: all markers with their flags, regions, notes, automation, markers and the cycle behind the changed place"""
    r = engine()
    with r:
        r.close_about()
        setup(r)
        k = Keys(r.d, r)
        L = lambda c, t=20: r.lua(c, t)
        [L(c) for c in (SONG, TEMPO, SONG2)]
        rnd = random.Random(5)
        count = {}
        bad = 0
        kept = broken = late = 0

        def at(x, y):
            k.move(x, y)
            time.sleep(0.08)
            k.button(1, 1)
            time.sleep(0.04)
            k.button(1, 0)
            time.sleep(0.15)

        def typed(s):
            [k.press({".": "period"}.get(c, c), 0.01, seen=False) for c in s]

        def dialog(i, *steps):
            L(f"r.defer(function() r.EditTempoTimeSigMarker(0,{i}) end) return 1")
            wait(lambda: "Edit Tempo" in str(r.windows()))
            time.sleep(0.25)
            r.xkey("focus:Edit Tempo")
            for s in steps:
                if isinstance(s, str):
                    typed(s)
                else:
                    at(*s[:2])
                    if len(s) > 2:
                        k.press("cmd+a", 0.01, seen=False)
                        typed(s[2])
            time.sleep(0.15)
            k.press("enter", seen=False)
            wait(lambda: "Edit Tempo" not in str(r.windows()), 4)
            time.sleep(0.2)

        def differ(a, b):
            def near(u, v):
                try:
                    return abs(float(u) - float(v)) < 2e-3
                except ValueError:
                    return u == v

            a, b = a.split("\n"), b.split("\n")
            return [
                (x, y)
                for x, y in zip(a, b)
                if len(x.split()) != len(y.split())
                or not all(near(u, v) for u, v in zip(x.split(), y.split()))
            ] or (["length"] if len(a) != len(b) else [])

        places = lambda m, i: sorted(
            " ".join(x.split()[:2]) for j, x in enumerate(m.split("\n")) if j != i
        )
        t0 = time.time()
        while time.time() - t0 < 80 and sum(count.values()) < 42 and bad < 6:
            itl, tel, seed = rnd.randrange(3), rnd.randrange(2), rnd.randrange(10**6)
            S = f"SONG2({itl},{tel},{seed},{str(rnd.random() < 0.3).lower()},{str(rnd.random() < 0.4).lower()})"
            L(S)
            was = L("return MAP()")
            M = [x.split() for x in was.split("\n")]
            i = rnd.randrange(len(M))
            m, f = int(M[i][0]), int(M[i][5])
            ops = (
                ["bpm"] * (not f & 2)
                + ["signature"] * (f & 1)
                + (
                    ["move", "delete"]
                    if i and not f & 3
                    else ["move the signature"] * 2
                    if i and f & 3 == 3
                    else ["the signature goes", "the tempo goes"]
                    if i
                    else []
                )
            )
            op = min(ops, key=lambda o: (count.get(o, 0), rnd.random()))
            to = max(1, m + rnd.choice((-1, 1, 2)))
            b = rnd.choice((0, 1))
            v = rnd.choice((61.5, 99, 177))
            n, d = rnd.choice(((5, 4), (7, 8), (3, 4), (2, 4)))
            steps, code = {
                "bpm": (
                    [str(v)],
                    f"E.set_tempo({{FIND(E.tempos(),{i})}},{v}-FIND(E.tempos(),{i}).bpm)",
                ),
                "signature": (
                    [(197, 88, str(n)), (248, 88, str(d))],
                    f"E.set_signature({{FIND(E.signatures(),{i})}},{n},{d})",
                ),
                "move": (
                    [(235, 22, f"{to + 1}.{b + 1}.00")],
                    f"E.move_tempos({{FIND(E.tempos(),{i})}},E.from_place{{{to + 1},{b + 1}}}-FIND(E.tempos(),{i}).q)",
                ),
                "delete": (None, f"E.delete_tempos{{FIND(E.tempos(),{i})}}"),
                "move the signature": (
                    [(235, 22, f"{to + 1}.1.00")],
                    f"E.move_signatures({{FIND(E.signatures(),{i})}},{to - m})",
                ),
                "the signature goes": (
                    [(16, 88)],
                    f"E.delete_signatures{{FIND(E.signatures(),{i})}}",
                ),
                "the tempo goes": ([(16, 56)], f"E.delete_tempos{{FIND(E.tempos(),{i})}}"),
            }[op]
            q = L(f"local a=({code}) return tostring(a)")
            # refused, or the same as before: nothing to compare
            if q != "true":
                continue
            if not steps:
                L("r.SetEditCurPos2(0,17,false,false)")
            B, MB, fits = L("return SNAP()"), L("return MAP()"), L("return tostring(WHOLE())")
            L(S)
            if steps:
                dialog(i, *steps)
            else:
                L(
                    f"local _,t=r.GetTempoTimeSigMarker(0,{i}) r.SetEditCurPos2(0,t,false,false) r.Main_OnCommand(40617,0) r.SetEditCurPos2(0,17,false,false)"
                )
            A, MA = L("return SNAP()"), L("return MAP()")
            count[op] = count.get(op, 0) + 1
            # it gives and takes the flag "partial bar" as it likes
            if VERSION < 7061:
                MA, MB = (
                    re.sub(r"\d+$", lambda m: str(int(m[0]) & ~4), x, flags=re.M) for x in (MA, MB)
                )
                A, B = (
                    re.sub(r"flag (\d+)\.", lambda m: f"flag {int(m[1]) & ~4}.", x) for x in (A, B)
                )
            if MA == MB and not differ(A, B):
                continue
            if fits != "true":
                bad += 1
                T.check(f"{op} {S}: times and tempos fit each other", False, MB)
                continue
            # REAPER's own result can be unfinished: times that do not fit its tempos. Then the
            # places decide. Its action for deleting shifts the bars behind although the map follows
            # the beats, and
            # its dialog can miss the bar that was typed when one marker passes another. Here the
            # moved one stands where it was put, and all others stay in their bar
            if L("return tostring(WHOLE())") == "false" and MA == MB:
                broken += 1
                continue
            goal = places(was, i) + {
                "move": [f"{to} {b:.3f}"],
                "move the signature": [f"{to} 0.000"],
            }.get(op, [])
            # its dialog counts in the marker that is on its way and lands beside the typed bar
            if (
                VERSION < 7023
                and op in ("move", "move the signature")
                and sorted(set(goal)) == places(MB, -1)
            ):
                late += 1
                continue
            if (
                tel
                and op in ("delete", "move", "move the signature")
                and sorted(set(goal)) == places(MB, -1)
                and sorted(set(goal)) != places(MA, -1)
            ):
                kept += 1
                continue
            bad += 1
            T.check(
                f"{op} {steps} of marker {i}, {S}",
                False,
                (
                    was.split("\n"),
                    "REAPER",
                    MA.split("\n"),
                    "list",
                    MB.split("\n"),
                    differ(A, B)[:3],
                ),
            )
        T.check(
            f"{sum(count.values())} random changes as in the dialog {count}; {kept} where REAPER shifts bars and the list does not, {broken} where its times do not fit its tempos",
            bad == 0 and len(count) == 7 and sum(count.values()) >= 28 and kept + broken <= 8,
            (bad, count, kept, broken),
        )
        # several signatures at once, also those with a tempo of their own: they take their flags
        # along, everything else keeps its bar and beat
        bad = n = 0
        kinds = set()
        for trial in range(110):
            L(f"SONG2({rnd.randrange(3)},1,{rnd.randrange(10**6)},false,false)")
            M = [x.split() for x in L("return MAP()").split("\n")]
            sig = {int(x[0]): (x[3], int(x[5]) & 24) for x in M if int(x[5]) & 1}
            tem = sorted((int(x[0]), x[1], x[2]) for x in M if not int(x[5]) & 2)
            bars = sorted(sig)[1:]
            if not bars:
                continue
            l = sorted(rnd.sample(bars, rnd.randint(1, len(bars))))
            d = rnd.choice((-2, -1, 1, 2, 3))
            if l[0] + d < 1 or any(x + d in sig and x + d not in l for x in l):
                continue
            want = {**{x: v for x, v in sig.items() if x not in l}, **{x + d: sig[x] for x in l}}
            q = L(
                f"local o={{}} for _,x in ipairs(E.signatures()) do if ({{{','.join(f'[{x}]=1' for x in l)}}})[x.m] then o[#o+1]=x end end local a=E.move_signatures(o,{d}) return tostring(a)..MAP()"
            )
            M = [x.split() for x in q[4:].split("\n")]
            got = {int(x[0]): (x[3], int(x[5]) & 24) for x in M if int(x[5]) & 1}
            gt = sorted((int(x[0]), x[1], x[2]) for x in M if not int(x[5]) & 2)
            n += 1
            kinds.add(len(l))
            if q[:4] != "true" or got != want or gt != tem:
                bad += 1
                T.check(f"signatures {l} by {d}", False, (q, want, tem))
            if bad > 4:
                break
        T.check(
            f"{n} times one or several signatures moved: flags come along, all others and every tempo stay in their bars",
            bad == 0 and n > 60 and len(kinds) > 2,
            (bad, n, kinds),
        )


if VERSION < 7050:

    class Keys(Keys):
        """before 7.50 Undo and Redo of REAPER also bring back which regions were selected, and with them the panel would leave the region. The selection of before is put back here"""

        def __init__(s, display, lab):
            super().__init__(display, lab)
            s.lua = lab.lua

        def press(s, combo, *a, **k):
            u = "z" in combo.split("+") and "cmd" in combo
            if u:
                s.lua("KEPT()")
            super().press(combo, *a, **k)
            if u:
                s.seen(4)
                time.sleep(0.2)
                s.lua("BACK()")


def panel_lab(variant="dark13", **k):
    """an installed copy with the panel open at the right (300 wide) and a small song: a MIDI region at bar 2 with four notes and a controller, one at bar 6, an empty region, two markers, a tempo change"""
    r = installed(
        variant=variant, ini={"dockheight": 398, "diskcheck": 0, "toolbars_inspector": 0}, **k
    )
    r.start()
    r.close_about()
    setup(r)
    r.lua(SONG)
    r.lua(TEMPO)
    r.lua("""function PIECE() EMPTY(1,1) for i=0,1 do r.InsertTrackAtIndex(i,true) r.GetSetMediaTrackInfo_String(r.GetTrack(0,i),"P_NAME",i==0 and "Keys" or "Tape",true) end
      IT=r.CreateNewMIDIItemInProj(r.GetTrack(0,0),2,6) TK=r.GetActiveTake(IT) r.GetSetMediaItemTakeInfo_String(TK,"P_NAME","Theme",true) for i=0,3 do r.MIDI_InsertNote(TK,false,false,i*480,i*480+240,0,60+i,80+i,true) end r.MIDI_InsertCC(TK,false,false,960,0xB0,0,1,64) r.MIDI_Sort(TK)
      IT2=r.CreateNewMIDIItemInProj(r.GetTrack(0,0),10,14) r.MIDI_InsertNote(r.GetActiveTake(IT2),false,false,0,480,0,72,100,false) IT3=r.AddMediaItemToTrack(r.GetTrack(0,1)) r.SetMediaItemInfo_Value(IT3,"D_POSITION",4) r.SetMediaItemInfo_Value(IT3,"D_LENGTH",2)
      r.AddProjectMarker2(0,false,4,0,"Verse",-1,0) r.AddProjectMarker2(0,false,8,0,"Chorus",-1,0) r.AddProjectMarker2(0,true,12,16,"End",-1,0) r.SetTempoTimeSigMarker(0,-1,-1,4,0,140,0,0,false) r.SelectAllMediaItems(0,false) r.SetEditCurPos(0,false,false) r.GetSet_ArrangeView2(0,true,0,0,0,20) r.UpdateTimeline() r.UpdateArrange()
      local f=os.getenv("RP_OUT").."/piece.rpp" r.Main_SaveProjectEx(0,f,0) r.Main_openProject("noprompt:"..f) IT=r.GetMediaItem(0,0) IT2=r.GetMediaItem(0,1) IT3=r.GetMediaItem(0,2) TK=r.GetActiveTake(IT) end
      function NOTES() IT=r.GetMediaItem(0,0) TK=r.GetActiveTake(IT) local o={} local _,n=r.MIDI_CountEvts(TK) for i=0,n-1 do local _,s,m,a,b,c,p,v=r.MIDI_GetNote(TK,i) o[#o+1]=("%d+%d c%d p%d v%d%s%s"):format(a,b-a,c+1,p,v,s and "*" or "",m and "m" or "") end return table.concat(o,", ") end
      function PANEL(v) local id=r.NamedCommandLookup("_RSREAPERTINO_LISTS") if v~=nil and (r.GetToggleCommandState(id)==1)~=v then r.Main_OnCommand(id,0) end return r.GetToggleCommandState(id)==1 end""")
    if VERSION < 7050:
        r.lua("""local W={} function KEPT() W={} for i=0,r.CountMediaItems(0)-1 do local x=r.GetMediaItem(0,i) if r.IsMediaItemSelected(x) then W[select(2,r.GetSetMediaItemInfo_String(x,"GUID","",false))]=true end end end
      function BACK() for i=0,r.CountMediaItems(0)-1 do local x=r.GetMediaItem(0,i) r.SetMediaItemSelected(x,W[select(2,r.GetSetMediaItemInfo_String(x,"GUID","",false))] or false) end r.UpdateArrange() end
      local u=r.Undo_DoUndo2 r.Undo_DoUndo2=function(p) KEPT() local a=u(p) BACK() return a end""")
    r.lua("PIECE()")
    if r.lua("return tostring(PANEL())") != "true":
        r.lua("PANEL(true)")
    wait(lambda: r.lua("return tostring(PANEL())") == "true")
    time.sleep(1.2)
    return r


# places in a window of 1920x1080: the middle of the first line, of the columns
EV, LI = 280, 229
X = dict(
    bar=1645, beat=1656, div=1667, tick=1692, status=1712, ch=1765, num=1792, val=1822, len=1890
)


def test_own(T):
    """somebody who keeps the own keys and settings, so REAPER counts selecting as an undo step: Undo after an edit stays in the notes, and the next Delete does not hit the region"""
    r = panel_lab(more=("--no-keys", "--no-mouse", "--no-menus", "--no-prefs"))
    k = Keys(r.d, r)
    L = r.lua
    row = lambda i: EV + 20 * i
    now = lambda: (
        len(re.findall(" p", L("return NOTES()"))),
        L('return r.CountMediaItems(0).." "..r.CountSelectedMediaItems(0)'),
    )
    try:
        T.check(
            "selecting is an undo step here",
            int(L('return select(2,r.get_config_var_string("undomask"))')) & 1 == 1,
        )
        k.click(1720, row(1))
        k.seen(8)
        T.check(
            "chosen in the list: a step, as in REAPER itself",
            L("return tostring(r.Undo_CanUndo2(0))") == "Change media item selection",
        )
        panel_double(k, 1720, row(0))
        k.seen(12)
        for i in (1, 2):
            k.click(1720, row(1))
            k.press("delete")
            T.until(f"{i}: Delete takes a note", lambda: now() == (3, "3 1"), now)
            k.press("cmd+z")
            T.until(
                f"{i}: Ctrl+Z brings it back, the region stays chosen",
                lambda: now() == (4, "3 1"),
                now,
            )
            k.seen(6)
    finally:
        r.stop()


def test_panel(T):
    r = panel_lab()
    k = Keys(r.d, r)
    L = lambda c: r.lua(c)
    notes = lambda: L("return NOTES()")
    undo = lambda: L("return tostring(r.Undo_CanUndo2(0))")

    def page(p):
        L(f'r.SetExtState("ReaPertinoLive","ListsPage","{p}",false)')
        wait(lambda: L('return r.GetExtState("ReaPertinoLive","ListsPage")') == "")
        k.seen(4)

    def say(t):
        for c in t:
            k.press(
                {" ": "space", ".": "period", "/": "slash", "#": "shift+3"}.get(c, c),
                0.02,
                seen=False,
            )
        k.seen()

    def is_(what, f, want, timeout=4):
        v = [None]
        T.until(what, lambda: (v.__setitem__(0, f()), v[0] == want)[1], lambda: v[0], timeout)

    row = lambda i, base=EV: base + 20 * i

    # which notes are chosen: the selection stays in the list, so Delete shows it, and Undo brings
    # notes and selection back
    def picked():
        a = notes().replace("*", "").split(", ")
        k.press("delete")
        k.seen(3)
        b = notes().replace("*", "").split(", ")
        if a != b:
            k.press("cmd+z")
            k.seen(3)
        return " ".join(x.split(" p")[1][:2] for x in a if x not in b)

    try:
        # showing changes nothing
        c0 = L("return r.GetProjectStateChangeCount(0)")
        [page(p) for p in ("marker", "tempo", "signature", "event")]
        T.check(
            "looking at the lists changes nothing",
            L(
                'return r.GetProjectStateChangeCount(0).." "..r.IsProjectDirty(0).." "..tostring(r.Undo_CanUndo2(0))'
            )
            == f"{c0} 0 nil",
        )
        N0 = "0+240 c1 p60 v80, 480+240 c1 p61 v81, 960+240 c1 p62 v82, 1440+240 c1 p63 v83"
        # the regions, double-click goes in, the arrow goes back
        k.click(1720, row(1))
        is_(
            "a click in the list selects the region",
            lambda: L(
                'return tostring(r.IsMediaItemSelected(IT3)).." "..r.CountSelectedMediaItems(0)'
            ),
            "true 1",
        )
        panel_double(k, 1720, row(0))
        k.click(1720, row(0))
        k.click(1720, row(1))
        T.check(
            "selecting makes no undo step",
            undo() == "nil" and L("return r.IsProjectDirty(0)") == "0",
            undo(),
        )
        L(
            'r.Undo_BeginBlock2(0) r.SetMediaItemInfo_Value(IT2,"D_LENGTH",2) r.Undo_EndBlock2(0,"shorter",-1) r.Undo_DoUndo2(0)'
        )
        k.seen(6)
        k.click(1720, row(0))
        k.press("escape")
        k.click(1300, 500)
        L("r.Main_OnCommand(40036,0)")
        k.seen(3)
        T.check(
            "selecting and then anything else keeps Redo",
            L("return tostring(r.Undo_CanRedo2(0))") == "shorter",
            L(
                "return tostring(r.Undo_CanUndo2(0)).tostring(r.Undo_CanRedo2(0))".replace(
                    ").t", ")..t"
                )
            ),
        )
        L(
            "PIECE() r.SelectAllMediaItems(0,false) r.SetMediaItemSelected(IT,true) r.UpdateArrange()"
        )
        k.seen(12)
        k.click(1720, row(0))
        is_("a click selects the first note", picked, "60")
        k.click(1646, 149)
        k.click(1720, row(2))
        is_(
            "the arrow goes back to the regions",
            lambda: L("return tostring(r.IsMediaItemSelected(IT2))"),
            "true",
        )
        L("r.SelectAllMediaItems(0,false) r.SetMediaItemSelected(IT,true) r.UpdateArrange()")
        k.seen(12)
        k.click(1720, row(1))
        is_("a region selected in the arrange window opens itself", picked, "61")
        # dragging: one step, the others keep their distance, back is exact
        k.drag(X["num"], row(1), X["num"], row(1) - 10)
        is_("drag of a note number", notes, N0.replace("p61 v81", "p66 v81*"))
        T.check("one undo step", undo() == "ReaPertino: Event number", undo())
        k.press("cmd+z")
        is_("Ctrl+Z in the panel", lambda: notes().replace("*", ""), N0)
        is_("... the selection too", picked, "61")
        T.check("... and nothing before it", undo() == "nil", undo())
        k.click(1720, row(0))
        k.click(1720, row(1), ("shift",))
        is_("Shift selects a range", picked, "60 61")
        k.click(1720, row(4), ("cmd",))
        is_("Ctrl adds a line", picked, "60 61 63")
        k.click(1720, row(0))
        k.click(1720, row(1), ("cmd",))
        k.drag(X["tick"], row(1), X["tick"], row(1) - 7)
        is_(
            "two places together, tick by tick",
            notes,
            "7+240 c1 p60 v80*, 487+240 c1 p61 v81*, 960+240 c1 p62 v82, 1440+240 c1 p63 v83",
        )
        k.drag(X["tick"], row(1), X["tick"], row(1) + 7)
        is_("... and back", notes, N0.replace("v80", "v80*").replace("v81", "v81*"))
        k.drag(X["val"], row(0), X["val"], row(0) + 200)
        is_(
            "they stop together at the limit", notes, N0.replace("v80", "v1*").replace("v81", "v2*")
        )
        k.press("cmd+z")
        k.click(1720, row(0))
        k.click(1720, row(1), ("cmd",))
        k.drag(X["val"], row(0), X["val"], row(0) - 10, ("alt", "shift"))
        is_("Alt+Shift: all the same", notes, N0.replace("v80", "v85*").replace("v81", "v85*"))
        k.press("cmd+z")
        k.click(1720, row(0))
        k.drag(X["bar"], row(0), X["bar"], row(0) - 7)
        is_("a bar later", lambda: notes().split(", ")[-1], "3840+240 c1 p60 v80*")
        k.press("cmd+z")
        is_("undo", lambda: notes().replace("*", ""), N0)
        # Escape in the middle of a drag: as if nothing had been
        k.click(1720, row(0))
        u = undo()
        k.move(X["num"], row(0))
        time.sleep(0.2)
        k.button(1, 1)
        time.sleep(0.2)
        [(k.move(X["num"], row(0) - i), time.sleep(0.05)) for i in range(0, 21, 2)]
        k.seen()
        mid = notes()
        k.press("escape")
        k.button(1, 0)
        k.seen(4)
        T.check(
            "Escape in a drag: nothing has happened, no undo step",
            notes().replace("*", "") == N0 and undo() == u,
            (notes(), undo()),
        )
        # typing: from the left, Tab, Escape, nonsense
        panel_double(k, X["bar"], row(0))
        say("3 2")
        k.press("enter")
        is_("typed 3 2: bar 3, beat 2", lambda: notes().split(", ")[-1], "4800+240 c1 p60 v80*")
        k.press("cmd+z")
        is_("undo", lambda: notes().replace("*", ""), N0)
        u0 = undo()
        panel_double(k, X["tick"], row(0))
        k.press("tab")
        say("5")
        k.press("tab")
        say("d#3")
        k.press("tab")
        say("99")
        k.press("tab")
        say("0 1")
        k.press("enter")
        is_(
            "Tab: channel, note, velocity, length",
            lambda: notes().split(", ")[0],
            "0+960 c5 p63 v99*",
        )
        T.check("one step for each", undo() == "ReaPertino: Event length", undo())
        [k.press("cmd+z") for _ in range(4)]
        is_("undone", lambda: notes().replace("*", "") + undo(), N0 + u0)
        panel_double(k, X["num"], row(0))
        say("hello")
        k.press("enter")
        k.press("escape")
        panel_double(k, X["num"], row(0))
        say("77")
        k.press("escape")
        T.check(
            "nonsense and Escape change nothing",
            notes().replace("*", "") == N0 and undo() == u0,
            (notes(), undo()),
        )
        panel_double(k, X["bar"], row(0))
        k.press("enter")
        T.check("Enter without typing changes nothing", undo() == u0, undo())
        # keyboard
        k.click(1720, row(0))
        k.press("down")
        k.press("down")
        k.press("down")
        is_("arrow keys walk through the list, over the controller too", picked, "62")
        k.press("shift+down")
        k.press("delete")
        is_("Delete", lambda: notes().replace("*", ""), ", ".join(N0.split(", ")[:2]))
        T.check(
            "Delete: one step",
            undo() == "ReaPertino: Delete events" and L("return r.CountMediaItems(0)") == "3",
            undo(),
        )
        k.press("cmd+z")
        # the keyboard is in the list, so no key for deleting may reach the tracks and regions:
        # nothing is selected here, or the panel has no use for the key
        for key in (
            "cmd+backspace",
            "ctrl+cmd+backspace",
            "cmd+delete",
            "shift+delete",
            "shift+backspace",
        ):
            L("r.SetOnlyTrackSelected(r.GetTrack(0,1)) r.SetMediaItemSelected(IT,true)")
            k.seen(4)
            n0, u0 = notes(), undo()
            k.click(1720, row(0))
            k.press(key, seen=False)
            time.sleep(0.5)
            T.check(
                f"{key} in the list deletes no track and no region",
                L('return r.CountTracks(0).." "..r.CountMediaItems(0)') == "2 3",
                L('return r.CountTracks(0).." "..r.CountMediaItems(0)').__str__() + " " + undo(),
            )
            for _ in range(3):
                if undo() != u0:
                    k.press("cmd+z")
        # Super with a letter belongs to REAPER. Super+H arrives as Backspace: it hides the track
        # and must not delete the notes, Super+X must not cut them, Super+R arms the track
        L("r.SetOnlyTrackSelected(r.GetTrack(0,1))")
        k.seen(4)
        seen = lambda: L("return tostring(r.IsTrackVisible(r.GetTrack(0,1),false))")
        n0 = notes()
        k.click(1720, row(0))
        k.press("ctrl+h", seen=False)
        is_("Super+H hides the track", seen, "false")
        T.check("... the notes stay", notes() == n0, notes())
        k.press("ctrl+shift+h", seen=False)
        is_("Super+Shift+H shows it", seen, "true")
        L("r.SetOnlyTrackSelected(r.GetTrack(0,1))")
        k.seen(4)
        k.click(1720, row(0))
        k.press("ctrl+r", seen=False)
        is_(
            "Super+R arms the track",
            lambda: L(
                'return r.GetMediaTrackInfo_Value(r.GetTrack(0,1),"I_RECARM").." "..r.CountMediaItems(0)'
            ),
            "1.0 3",
        )
        k.click(1720, row(0))
        k.press("ctrl+r", seen=False)
        is_(
            "... and again",
            lambda: L('return r.GetMediaTrackInfo_Value(r.GetTrack(0,1),"I_RECARM")'),
            "0.0",
        )
        k.click(1720, row(0))
        k.press("ctrl+x", seen=False)
        T.until(
            "Super+X opens the window of Remove Silence",
            lambda: "Auto trim" in str(r.windows()),
            lambda: r.windows(),
        )
        r.xkey("focus:Auto trim", "Escape")
        wait(lambda: "Auto trim" not in str(r.windows()))
        T.check(
            "... and does not cut the notes",
            notes() == n0 and L("return r.CountMediaItems(0)") == "3",
            notes(),
        )
        k.press("space")
        T.until("Space plays", lambda: L("return r.GetPlayState()") == "1")
        k.press("space")
        T.until("... and stops", lambda: L("return r.GetPlayState()") == "0")
        k.click(1720, row(0))
        k.press("cmd+c")
        L("r.SetEditCurPos(5,false,false)")
        k.press("cmd+v")
        is_(
            "copy and paste at the playhead",
            lambda: notes().split(", ")[-1] + undo(),
            "5760+240 c1 p60 v80*ReaPertino: Paste events",
        )
        k.press("cmd+z")
        # create, filters, quantize
        L("r.SetEditCurPos(3.05,false,false)")
        k.seen(4)
        k.click(1646, 232)
        is_(
            "+ creates a note at the playhead and selects it",
            lambda: [x for x in notes().split(", ") if "*" in x],
            ["2016+240 c1 p60 v80*"],
        )
        k.click(1897, 232)
        is_(
            "Q puts it on the grid",
            lambda: [x for x in notes().split(", ") if "*" in x],
            ["1920+240 c1 p60 v80*"],
        )
        k.press("cmd+z")
        k.press("cmd+z")
        k.click(1665, 180)
        k.press("cmd+a")
        k.press("delete")
        is_(
            "a hidden kind is safe from Delete",
            lambda: notes() + " " + L("return select(3,r.MIDI_CountEvts(TK))"),
            N0 + " 0",
        )
        k.press("cmd+z")
        k.click(1665, 180)
        L("r.SetEditCurPos(20,false,false)")
        k.seen(4)
        k.click(1646, 232)
        T.check("outside of the region: no event", notes().replace("*", "") == N0, notes())
        # changes from elsewhere
        L("r.MIDI_SetNote(TK,0,nil,nil,nil,nil,nil,nil,90) r.MIDI_Sort(TK)")
        k.seen(12)
        k.click(1720, row(0))
        k.drag(X["val"], row(0), X["val"], row(0) - 10)
        is_("a change from elsewhere is seen", notes, N0.replace("v80", "v95*"))
        L("PIECE()")
        k.seen(12)
        L("r.SetMediaItemSelected(IT,true) r.UpdateArrange()")
        k.seen(12)
        L("r.DeleteTrackMediaItem(r.GetTrack(0,0),IT) r.UpdateArrange()")
        k.seen(12)
        k.click(1720, row(1))
        is_(
            "the open region is deleted: back to the regions",
            lambda: L(
                'return tostring(r.IsMediaItemSelected(r.GetMediaItem(0,0))).." "..tostring(PANEL())'
            ),
            "true true",
        )
        L('PIECE() r.SetMediaItemInfo_Value(IT,"C_LOCK",1) r.SetMediaItemSelected(IT,true)')
        k.seen(12)
        k.drag(X["num"], row(0), X["num"], row(0) - 20)
        T.check(
            "a locked region stays",
            notes().replace("*", "") == N0 and undo() == "nil",
            (notes(), undo()),
        )
        L('r.SetMediaItemInfo_Value(IT,"C_LOCK",0)')
        k.press("escape")
        # regions
        L("PIECE()")
        k.seen(12)
        k.click(1720, row(0))
        k.drag(X["bar"], row(0), X["bar"], row(0) - 7)
        is_(
            "a region a bar later",
            lambda: L('return r.GetMediaItemInfo_Value(IT,"D_POSITION")') + undo(),
            "4.0ReaPertino: Move regions",
        )
        k.press("cmd+z")
        is_(
            "undo",
            lambda: L('IT=r.GetMediaItem(0,0) return r.GetMediaItemInfo_Value(IT,"D_POSITION")'),
            "2.0",
        )
        k.press("down")
        k.press("enter")
        # markers
        L("PIECE()")
        page("marker")
        k.click(1720, row(1, LI))
        is_("a click on a marker goes there", lambda: L("return r.GetCursorPosition()"), "8.0")
        k.drag(1660, row(1, LI), 1660, row(1, LI) - 7)
        is_(
            "a marker one bar later",
            lambda: L('return ("%.4f"):format(E.markers()[2].q)') + undo(),
            "20.0000ReaPertino: Move markers",
        )
        panel_double(k, 1750, row(1, LI))
        say("drop")
        k.press("enter")
        is_("a marker is renamed", lambda: L("return E.markers()[2].name"), "drop")
        L("r.SetEditCurPos(0.3,false,false)")
        k.seen(4)
        k.click(1646, 181)
        say("intro")
        k.press("enter")
        is_(
            "+ makes a marker on the bar line and asks for its name",
            lambda: L('local m=E.markers() return #m.." "..m[1].name.." "..m[1].q'),
            "4 intro 0.0",
        )
        k.press("delete")
        is_("Delete removes it", lambda: L("return #E.markers()"), "3")
        L(
            'PIECE() r.Undo_BeginBlock2(0) r.SetMediaItemInfo_Value(IT2,"D_LENGTH",2) r.Undo_EndBlock2(0,"shorter",-1) r.Undo_DoUndo2(0)'
        )
        k.seen(6)
        k.click(1720, row(0, LI))
        k.press("escape")
        k.click(1300, 500)
        L("r.Main_OnCommand(40036,0)")
        k.seen(3)
        T.check(
            "selecting a marker keeps Redo", L("return tostring(r.Undo_CanRedo2(0))") == "shorter"
        )
        L(
            'for i=0,2 do local m=r.GetRegionOrMarker(0,i,"") local _,n=r.GetSetRegionOrMarkerInfo_String(0,m,"P_NAME","",false) r.SetRegionOrMarkerInfo_Value(0,m,"B_UISEL",n=="Chorus" and 1 or 0) end'
        )
        k.seen(12)
        k.move(1700, 900)
        U0 = L("return #E.markers()")
        k.drag(1660, row(1, LI), 1660, row(1, LI) - 7)
        is_(
            "a marker chosen in the ruler is chosen in the list",
            lambda: L('return ("%.4f"):format(E.markers()[2].q)'),
            "20.0000",
        )
        # tempo
        L("PIECE()")
        page("tempo")
        k.click(1660, row(1, LI))
        k.drag(1705, row(1, LI), 1705, row(1, LI) - 10)
        is_(
            "tempo dragged",
            lambda: L("return E.tempos()[2].bpm") + undo(),
            "145.0ReaPertino: Tempo",
        )
        panel_double(k, 1720, row(0, LI))
        say("99.5")
        k.press("enter")
        is_("tempo typed", lambda: L("return E.tempos()[1].bpm"), "99.5")
        k.drag(1650, row(1, LI), 1650, row(1, LI) - 7)
        is_(
            "a tempo change one bar later",
            lambda: L("return LIST()").split("\n")[1],
            "t 5 0.0000 145.0000 -",
        )
        L("r.SetEditCurPos2(0,E.time(10),false,false)")
        k.seen(4)
        k.click(1646, 181)
        is_(
            "+ makes a tempo change",
            lambda: L("return LIST()").split("\n")[1],
            "t 2 2.0000 99.5000 -",
        )
        k.press("delete")
        is_("Delete", lambda: L("return #E.tempos()"), "2")
        k.click(1660, row(0, LI))
        k.press("delete")
        T.check("the first tempo stays", L("return #E.tempos()") == "2")
        # signature
        L("PIECE() r.SetEditCurPos2(0,E.time(9),false,false)")
        page("signature")
        k.click(1646, 181)
        is_(
            "+ makes a time signature at the bar",
            lambda: L("return LIST()").split("\n")[-1],
            "s 2 4/4",
        )
        panel_double(k, 1770, row(2, LI))
        say("7/8")
        k.press("enter")
        is_(
            "typed 7/8",
            lambda: L("return LIST()").split("\n")[-1] + undo(),
            "s 2 7/8ReaPertino: Time signature",
        )
        k.drag(1765, row(2, LI), 1765, row(2, LI) + 14)
        is_("the upper number dragged", lambda: L("return LIST()").split("\n")[-1], "s 2 5/8")
        k.drag(1650, row(2, LI), 1650, row(2, LI) - 7)
        is_("one bar later", lambda: L("return LIST()").split("\n")[-1], "s 3 5/8")
        k.move(1905, row(1, LI))
        time.sleep(0.2)
        k.button(1, 1)
        time.sleep(0.1)
        k.button(1, 0)
        time.sleep(0.6)
        [k.press(c, seen=False) for c in ("down", "down", "down")]
        k.press("enter", seen=False)
        time.sleep(0.5)
        is_("the key of the project from the menu", lambda: L("return E.KEYS[E.key()]"), "D major")
        # another project tab, no project at all
        L("r.Main_OnCommand(41929,0)")
        k.seen(12)
        [page(p) for p in ("event", "marker", "tempo", "signature", "event")]
        k.click(1646, 232)
        T.check(
            "an empty project", L('return tostring(PANEL()).." "..r.IsProjectDirty(0)') == "true 0"
        )
        L("r.Main_OnCommand(40860,0)")
        k.seen(6)
        L("PIECE()")
        page("tempo")
        L("PANEL(false)")
        wait(lambda: L("return tostring(PANEL())") == "false")
        time.sleep(1.2)
        L("PANEL(true)")
        wait(lambda: L("return tostring(PANEL())") == "true")
        time.sleep(1)
        T.check(
            "the last tab is remembered",
            L('return r.GetExtState("ReaPertino","lists_page")') == "tempo",
        )
        T.check(
            "no error window",
            not any("Error" in str(w) or "ReaScript" in str(w) for w in r.windows()),
            r.windows(),
        )
    finally:
        r.stop()


def test_hands(T):
    """the panel while other things happen: another take, the piano roll, a script, Undo in the middle of a drag, another project tab, typing that ends with a click elsewhere, odd texts"""
    # empty: before 7.50 a command that changed nothing leaves a step without a name when another
    # region was selected before
    r = panel_lab()
    k = Keys(r.d, r)
    L = lambda c: r.lua(c)
    notes = lambda: L("return NOTES()")
    undo = lambda: L("return tostring(r.Undo_CanUndo2(0))")
    empty = lambda: VERSION < 7050 and undo() == "(Unknown action)"
    redo = lambda: L("return tostring(r.Undo_CanRedo2(0))")
    row = lambda i, base=EV: base + 20 * i

    def is_(what, f, want, timeout=4):
        v = [None]
        T.until(what, lambda: (v.__setitem__(0, f()), v[0] == want)[1], lambda: v[0], timeout)

    def page(p):
        L(f'r.SetExtState("ReaPertinoLive","ListsPage","{p}",false)')
        wait(lambda: L('return r.GetExtState("ReaPertinoLive","ListsPage")') == "")
        k.seen(4)

    def say(t):
        for c in t:
            k.press({" ": "space", ".": "period", "/": "slash"}.get(c, c), 0.02, seen=False)
        k.seen()

    def piece(sel=True):
        L(
            "PIECE()"
            + (
                " r.SelectAllMediaItems(0,false) r.SetMediaItemSelected(IT,true) r.UpdateArrange()"
                if sel
                else ""
            )
        )
        k.seen(12)

    def put_(ev):
        put(r, ev)
        L('r.UpdateArrange() r.Undo_OnStateChangeEx2(0,"x",-1,-1)')
        k.seen(15)

    def hold(x, y, n=20):
        k.move(x, y)
        time.sleep(0.2)
        k.button(1, 1)
        time.sleep(0.2)
        [(k.move(x, y - i), time.sleep(0.05)) for i in range(0, n + 1, 2)]
        k.seen()

    def roll(on):
        L(
            "local e=r.MIDIEditor_GetActive() if e then r.MIDIEditor_OnCommand(e,2) end"
            if not on
            else "r.Main_OnCommand(40153,0)"
        )
        wait(lambda: (L("return tostring(r.MIDIEditor_GetActive()~=nil)") == "true") == on)
        time.sleep(1.2 if on else 0.5)
        k.seen(6)

    REG = 'local o={} for i=0,r.CountMediaItems(0)-1 do o[#o+1]=("%.4f"):format(r.GetMediaItemInfo_Value(r.GetMediaItem(0,i),"D_POSITION")) end return table.concat(o," ")'
    N = ["0+240 c1 p60 v80", "480+240 c1 p61 v81", "960+240 c1 p62 v82", "1440+240 c1 p63 v83"]
    N0 = ", ".join(N)
    clean = lambda: notes().replace("*", "")
    END_ = (7680, 0, b"\xb0\x7b\0")
    lib = lambda: L('return r.GetToggleCommandState(r.NamedCommandLookup("_RSREAPERTINO_LIBRARY"))')
    try:
        page("event")
        # a drag and somebody else
        piece()
        k.click(1720, row(0))
        k.drag(X["val"], row(0), X["val"], row(0) - 10)
        is_("a note is louder", clean, N0.replace("v80", "v85"))
        hold(X["num"], row(0))
        T.check(
            "while the mouse is down the project stays as it is",
            clean() == N0.replace("v80", "v85") and undo() == "ReaPertino: Event value",
            (notes(), undo()),
        )
        k.press("cmd+z")
        k.seen(4)
        k.button(1, 0)
        k.seen(5)
        T.check(
            "Ctrl+Z in the middle of a drag: the undone edit does not come back, the drag is left out",
            clean() == N0 and (undo() == "nil" and redo() == "ReaPertino: Event value" or empty()),
            (notes(), undo(), redo()),
        )
        hold(X["num"], row(1))
        L(
            'r.Undo_BeginBlock2(0) r.MIDI_InsertNote(TK,false,false,100,200,0,40,50,false) r.Undo_EndBlock2(0,"script",-1)'
        )
        k.seen(4)
        k.button(1, 0)
        is_(
            "a script writes a note in the middle of a drag: both are there",
            clean,
            ", ".join([N[0], "100+100 c1 p40 v50", N[1].replace("p61", "p71")] + N[2:]),
        )
        T.check("... each with its own step", undo() == "ReaPertino: Event number", undo())
        k.press("cmd+z")
        is_(
            "... undone one by one",
            lambda: clean() + undo(),
            ", ".join([N[0], "100+100 c1 p40 v50"] + N[1:]) + "script",
        )
        # typing and somebody else
        piece()
        panel_double(k, X["val"], row(0))
        L(
            "r.MIDI_SetNote(TK,1,nil,nil,nil,nil,nil,nil,9,true) r.MIDI_InsertNote(TK,false,false,100,200,0,40,50,false)"
        )
        say("99")
        k.press("enter")
        is_(
            "typed while a script changes other notes",
            clean,
            ", ".join(
                [N[0].replace("v80", "v99"), "100+100 c1 p40 v50", N[1].replace("v81", "v9")]
                + N[2:]
            ),
        )
        piece()
        b = lib()
        panel_double(k, X["val"], row(0))
        say("9")
        L("r.MIDI_DeleteNote(TK,0)")
        k.seen(12)
        [k.press("b", 0.05, seen=False) for _ in range(3)]
        k.press("enter")
        k.seen(10)
        T.check(
            "the note is deleted while its value is typed: nothing is changed, the keys are no commands",
            clean() == ", ".join(N[1:]) and lib() == b and undo() == "nil",
            (notes(), b, lib(), undo()),
        )
        # typing that ends with a click elsewhere
        piece(False)
        b = L(REG)
        panel_double(k, X["bar"], row(0))
        say("3")
        k.click(1200, 200)
        k.seen(10)
        q = L(REG)
        T.check(
            "a typed place moves only its own region",
            q.split()[1:] == b.split()[1:] and q != b and undo() == "ReaPertino: Move regions",
            (b, q, undo()),
        )
        piece()
        panel_double(k, X["bar"], row(3))
        say("99")
        k.press("enter")
        is_(
            "a place behind the end: the note stays whole, inside",
            lambda: notes().split(", ")[-1],
            "7440+240 c1 p62 v82*",
        )
        # the piano roll
        piece()
        roll(True)
        panel_double(k, X["val"], row(0))
        say("99")
        k.drag(1040, 868, 1100, 868, ("cmd",))
        k.seen(10)
        q = notes()
        T.check(
            "a value is typed, then a note is drawn in the piano roll: both are there",
            len(q.split(", ")) == 5 and "0+240 c1 p60 v99" in q,
            q,
        )
        roll(False)
        piece()
        roll(True)
        k.click(1720, row(0))
        time.sleep(0.8)
        k.seen(6)
        u0 = undo()
        n0 = L("return r.GetProjectStateChangeCount(0)")
        [k.press("down", 0.03, seen=False) for _ in range(4)]
        [k.press(c, 0.03, seen=False) for _ in range(12) for c in ("up", "down")]
        k.press("up")
        time.sleep(1)
        k.seen(8)
        T.check(
            "the arrow keys rest: the piano roll shows the line",
            notes() == N0.replace("v82", "v82*"),
            notes(),
        )
        n1 = L("return r.GetProjectStateChangeCount(0)")
        k.press("cmd+z")
        k.seen(6)
        T.check(
            "30 steps with the arrow keys are one undo step",
            u0 == "ReaPertino: Select events"
            and undo() == u0
            and L("r.Undo_DoUndo2(0) return tostring(r.Undo_CanUndo2(0))")
            != "ReaPertino: Select events",
            (u0, undo(), n0, n1),
        )
        roll(False)
        piece()
        roll(True)
        k.click(1720, row(1))
        k.press("delete")
        is_(
            "a click and Delete at once: one step",
            lambda: clean() + undo(),
            ", ".join([N[0]] + N[2:]) + "ReaPertino: Delete events",
        )
        k.press("cmd+z")
        k.seen(4)
        T.check("... and back", clean() == N0, notes())
        roll(False)
        # another take is heard now
        piece()
        L(
            "r.Main_OnCommand(40639,0) local tk=r.GetTake(IT,1) for j=0,3 do r.MIDI_SetNote(tk,j,nil,nil,nil,nil,nil,72+j,nil,true) end r.MIDI_Sort(tk) r.SelectAllMediaItems(0,false) r.UpdateArrange()"
        )
        k.seen(12)
        L("r.SetMediaItemSelected(IT,true) r.UpdateArrange()")
        k.seen(12)
        L("r.Main_OnCommand(40126,0)")
        k.seen(20)
        k.click(1720, row(0))
        k.drag(X["val"], row(0), X["val"], row(0) - 20)
        is_(
            "after a take switch the edit goes into the take that is heard",
            lambda: L(
                'local o={} for i=0,1 do local _,_,_,_,_,_,p,v=r.MIDI_GetNote(r.GetTake(IT,i),0) o[#o+1]=p..":"..v end return table.concat(o," ")'
            ),
            "60:90 72:80",
        )
        # Q without a selection, a controller and its menu
        piece()
        L(
            'for i=0,63 do r.MIDI_InsertCC(TK,false,false,2000+i*20,0xB0,0,1,i*2) end r.MIDI_SetNote(TK,1,nil,nil,470,700,nil,nil,nil,true) r.MIDI_Sort(TK) r.Undo_OnStateChangeEx2(0,"cc",-1,-1)'
        )
        k.seen(15)
        k.click(1897, 232)
        k.seen(6)
        n = L(
            "local s,n={},0 for i=0,64 do local _,_,_,t=r.MIDI_GetCC(TK,i) if not s[t] then n=n+1 s[t]=1 end end return n"
        )
        T.check(
            "Q with nothing chosen: the notes, not a controller curve",
            n == "65" and "480+230" in notes(),
            (n, notes()),
        )
        piece()
        L("r.MIDI_SetCC(TK,0,nil,nil,nil,nil,nil,7) r.MIDI_Sort(TK)")
        k.seen(15)
        w0 = len(r.windows())
        k.move(1905, row(2))
        time.sleep(0.3)
        k.button(1, 1)
        time.sleep(0.1)
        k.button(1, 0)
        T.until(
            "the menu of a controller opens",
            lambda: len(r.windows()) > w0,
            lambda: (w0, len(r.windows())),
        )
        k.press("down", seen=False)
        k.press("down", seen=False)
        k.press("enter", seen=False)
        time.sleep(0.5)
        is_(
            "... and changes its number",
            lambda: L("local _,_,_,_,_,_,n=r.MIDI_GetCC(TK,0) return n"),
            "2",
        )
        # nothing can move: no step, Redo stays
        piece(False)
        L(
            'r.Undo_BeginBlock2(0) r.SetMediaItemInfo_Value(IT2,"D_LENGTH",2) r.Undo_EndBlock2(0,"shorter",-1) r.SetMediaItemInfo_Value(IT,"I_GROUPID",5) r.SetMediaItemInfo_Value(IT2,"I_GROUPID",5) r.SetMediaItemInfo_Value(IT,"C_LOCK",1) r.Undo_OnStateChangeEx2(0,"base",-1,-1)'
        )
        k.seen(8)
        b = L(REG)
        for what, x in (("moved", X["bar"]), ("made longer", 1868)):
            k.drag(x, row(2), x, row(2) - 7)
            k.seen(4)
            T.check(
                f"a region in a group with a locked one is {what}: nothing happens, no step",
                L(REG) == b and (undo() == "base" or empty()),
                (b, L(REG), undo()),
            )
        # old lyrics and other odd texts: what is typed goes into the line
        page("event")
        for name, t in (
            ("a long Latin-1 lyric", b"M\xfcller und die sch\xf6ne lange Zeile die nicht passt"),
            ("a short one", b"M\xfcl"),
            ("a lyric cut inside of a letter", b"M\xc3\xbcller und die sch\xc3"),
            ("a text with line breaks", b"one\r\ntwo\tthree"),
            ("odd bytes only", b"\xff\xfe\x80\xc0"),
            ("nothing but blanks", b"   "),
        ):
            piece()
            put_([(0, 0, b"\xff\x05" + t), END_])
            b = lib()
            panel_double(k, 1880, row(0))
            k.seen(4)
            say("b")
            k.seen(4)
            k.press("b", seen=False)
            k.press("enter")
            k.seen(10)
            is_(
                f"{name}: typing replaces it, no key is a command",
                lambda: L("local _,_,_,_,_,s=r.MIDI_GetTextSysexEvt(TK,0) return tohex(s)") + lib(),
                "6262" + b,
            )
        # the line goes away while somebody types: the rest of the word is no command, after a pause
        # the keys are commands again
        piece()
        put_([(0, 0, b"\xff\x05some words"), END_])
        b = lib()
        panel_double(k, 1880, row(0))
        k.seen(4)
        say("a")
        k.seen(2)
        L("r.DeleteTrackMediaItem(r.GetMediaItem_Track(IT),IT) r.UpdateArrange()")
        k.seen(5)
        k.press("b", seen=False)
        time.sleep(0.6)
        T.check(
            "the line went away while typing: the rest of the word is no command",
            lib() == b,
            (b, lib()),
        )
        time.sleep(2)
        k.press("b", seen=False)
        T.until("and a key after a pause is one again", lambda: lib() != b, lib)
        page("event")
        # tempo and signature lines of another project tab. The second tab moves everything 16 pixels down
        for p, at in (("tempo", "E.tempos()"), ("signature", "E.signatures()")):
            piece(False)
            L(
                'r.SetTempoTimeSigMarker(0,-1,-1,6,0,110,3,4,false) r.UpdateTimeline() r.Undo_OnStateChangeEx2(0,"a",-1,-1)'
            )
            page(p)
            k.click(1650, row(2, LI) + (16 if p == "signature" else 0))
            L(
                'P0=r.EnumProjects(-1) r.Main_OnCommand(40859,0) r.SetTempoTimeSigMarker(0,-1,0,-1,-1,100,4,4,false) r.SetTempoTimeSigMarker(0,-1,-1,4,0,77,0,0,false) r.SetTempoTimeSigMarker(0,-1,-1,6,0,78,3,4,false) r.UpdateTimeline() r.Undo_OnStateChangeEx2(0,"b",-1,-1)'
            )
            k.seen(15)
            # the keyboard, without a click on a line
            b = L(f"return #{at}")
            x = (1870, 1806) if p == "tempo" else (1806, 1870)
            k.click(x[0], 133)
            k.click(x[1], 133)
            k.press("delete")
            k.seen(4)
            T.check(
                f"{p}: a line chosen in one tab is not chosen in the other",
                L(f"return #{at}") == b and undo() == "b",
                (b, L("return LIST()"), undo()),
            )
            L("r.SelectProjectInstance(P0)")
            k.seen(10)
        T.check(
            "no error window",
            not any("Error" in str(w) or "ReaScript" in str(w) for w in r.windows()),
            r.windows(),
        )
    finally:
        r.stop()


def test_follow(T):
    """the list and the rest of REAPER: arrange window, piano roll, takes, other projects, closing in the middle of a drag, playback"""
    r = panel_lab()
    k = Keys(r.d, r)
    L = lambda c: r.lua(c)
    notes = lambda: L("return NOTES()")
    undo = lambda: L("return tostring(r.Undo_CanUndo2(0))")
    row = lambda i: EV + 20 * i

    def is_(what, f, want, timeout=4):
        v = [None]
        T.until(what, lambda: (v.__setitem__(0, f()), v[0] == want)[1], lambda: v[0], timeout)

    N0 = "0+240 c1 p60 v80, 480+240 c1 p61 v81, 960+240 c1 p62 v82, 1440+240 c1 p63 v83"
    hold = lambda x, y: (
        k.move(x, y),
        time.sleep(0.2),
        k.button(1, 1),
        time.sleep(0.2),
        [(k.move(x, y - i), time.sleep(0.05)) for i in range(0, 21, 2)],
        k.seen(),
    )
    try:
        L("r.SetMediaItemSelected(IT,true) r.UpdateArrange()")
        k.seen(12)
        # closed, moved to another page, another project in the middle of a drag: nothing stays behind
        k.click(1720, row(0))
        hold(X["num"], row(0))
        L("PANEL(false)")
        wait(lambda: L("return tostring(PANEL())") == "false")
        k.button(1, 0)
        time.sleep(1.2)
        T.check(
            "closed while dragging: the notes are back",
            notes().replace("*", "") == N0 and undo() == "nil",
            (notes(), undo()),
        )
        L("PANEL(true)")
        wait(lambda: L("return tostring(PANEL())") == "true")
        time.sleep(1.2)
        L("r.SelectAllMediaItems(0,false) r.UpdateArrange()")
        k.seen(12)
        L("r.SetMediaItemSelected(IT,true) r.UpdateArrange()")
        k.seen(12)
        k.click(1720, row(0))
        hold(X["num"], row(0))
        L('r.SetExtState("ReaPertinoLive","ListsPage","tempo",false)')
        k.seen(6)
        k.button(1, 0)
        k.seen(4)
        T.check(
            "another page while dragging: the notes are back",
            notes().replace("*", "") == N0 and undo() == "nil",
            (notes(), undo()),
        )
        L('r.SetExtState("ReaPertinoLive","ListsPage","event",false)')
        k.seen(6)
        k.click(1720, row(0))
        hold(X["num"], row(0))
        L("P0=r.EnumProjects(-1) r.Main_OnCommand(41929,0)")
        k.seen(8)
        k.button(1, 0)
        k.seen(8)
        L("r.SelectProjectInstance(P0)")
        k.seen(8)
        T.check(
            "another project while dragging: the notes are back",
            notes().replace("*", "") == N0 and undo() == "nil",
            (notes(), undo()),
        )
        L(
            "r.SelectProjectInstance(r.EnumProjects(1)) r.Main_OnCommand(40860,0) r.SelectProjectInstance(P0)"
        )
        k.seen(8)
        # the piano roll: the same selection on both sides, another take goes into the list
        L(
            "r.SelectAllMediaItems(0,false) r.SetMediaItemSelected(IT,true) r.Main_OnCommand(40153,0)"
        )
        wait(lambda: L("return tostring(r.MIDIEditor_GetActive()~=nil)") == "true")
        time.sleep(1)
        L("PANEL(true)")
        k.seen(6)
        L('r.SetExtState("ReaPertinoLive","ListsPage","event",false)')
        k.seen(6)
        k.click(1720, row(1))
        is_("a line selects the note in the piano roll", notes, N0.replace("v81", "v81*"))
        L("r.MIDIEditor_OnCommand(r.MIDIEditor_GetActive(),40003)")
        k.seen(12)
        k.press("escape")
        k.drag(X["val"], row(0), X["val"], row(0) - 10)
        is_(
            "all selected in the piano roll: a drag in the list moves them all",
            notes,
            "0+240 c1 p60 v85*, 480+240 c1 p61 v86*, 960+240 c1 p62 v87*, 1440+240 c1 p63 v88*",
        )
        L(
            "r.Undo_DoUndo2(0) local e=r.MIDIEditor_GetActive() if e then r.MIDIEditor_OnCommand(e,2) end"
        )
        k.seen(12)
        # a track above all others: still the same song, what is chosen stays chosen
        L('PIECE() r.SetExtState("ReaPertinoLive","ListsPage","marker",false)')
        k.seen(12)
        marks = lambda: int(float(L("local _,m,g=r.CountProjectMarkers(0) return m+g")))
        for what, code in (
            ("a new track above all others", "r.InsertTrackAtIndex(0,true)"),
            (
                "the old first track moved down",
                "r.SetOnlyTrackSelected(r.GetTrack(0,0)) r.ReorderSelectedTracks(2,0)",
            ),
        ):
            k.click(1650, LI)
            k.seen(4)
            n = marks()
            L(code + " r.TrackList_AdjustWindows(false)")
            k.seen(12)
            k.press("delete")
            is_(what + ": the chosen marker stays chosen", marks, n - 1)
        L('r.SetExtState("ReaPertinoLive","ListsPage","event",false)')
        k.seen(6)
        # the last event goes: the panel lives on with an empty region, + works in it
        L(
            "PIECE() r.SelectAllMediaItems(0,false) r.SetMediaItemSelected(IT,true) r.UpdateArrange()"
        )
        k.seen(12)
        k.click(1720, row(0))
        k.press("cmd+a")
        k.seen(3)
        k.press("delete")
        is_(
            "all events deleted",
            lambda: L(
                "local _,a,b=r.MIDI_CountEvts(r.GetActiveTake(r.GetMediaItem(0,0))) return a+b"
            ),
            "0",
        )
        time.sleep(1.5)
        T.check(
            "an empty region: the panel is still there",
            L("return tostring(PANEL())") == "true"
            and not any("ReaScript" in w for w in re.findall(r"'([^']*)'", str(r.windows()))),
            r.windows(),
        )
        L("r.Undo_DoUndo2(0)")
        k.seen(12)
        k.click(1720, row(1))
        k.press("delete")
        is_(
            "... and works after Undo",
            lambda: L(
                "local _,a,b=r.MIDI_CountEvts(r.GetActiveTake(r.GetMediaItem(0,0))) return a+b"
            ),
            "4",
        )
        # takes: the list shows the active one
        L("""PIECE() local t=r.AddTakeToMediaItem(IT) r.SetActiveTake(r.GetTake(IT,0)) r.SelectAllMediaItems(0,false) r.SetMediaItemSelected(IT,true)
             local x=r.CreateNewMIDIItemInProj(r.GetTrack(0,1),30,32) r.MIDI_InsertNote(r.GetActiveTake(x),false,false,0,960,2,40,50,false) IT4=x r.UpdateArrange()""")
        k.seen(12)
        k.click(1720, row(1))
        k.drag(X["val"], row(1), X["val"], row(1) - 10)
        is_("takes: the active one", notes, N0.replace("v81", "v86*"))
        L("r.SelectAllMediaItems(0,false) r.SetMediaItemSelected(IT4,true) r.UpdateArrange()")
        k.seen(12)
        k.click(1720, row(0))
        k.drag(X["ch"], row(0), X["ch"], row(0) - 10)
        is_(
            "another region selected: the list goes there",
            lambda: L(
                'local _,_,_,a,b,c,p,v=r.MIDI_GetNote(r.GetActiveTake(IT4),0) return a.." "..b.." "..c+1 .." "..p'
            ),
            "0.0 960.0 8 40",
        )
        # nothing selected: the regions. The panel does not follow its own clicks
        L("r.SelectAllMediaItems(0,false) r.UpdateArrange()")
        k.seen(12)
        k.click(1720, row(0))
        k.seen(8)
        T.check(
            "nothing selected: the list of the regions, a click in it stays there",
            L(
                'return r.CountSelectedMediaItems(0).." "..tostring(r.IsMediaItemSelected(r.GetMediaItem(0,0)))'
            )
            == "1 true",
        )
        k.press("down")
        is_(
            "arrow down: the next region",
            lambda: L("return tostring(r.IsMediaItemSelected(IT3))"),
            "true",
        )
        # playback: the line goes along, the list scrolls with it
        L(
            """PIECE() local tk=TK for n=4,300 do r.MIDI_InsertNote(tk,false,false,n*480,n*480+240,0,40+n%60,90,true) end r.MIDI_Sort(tk) r.SetMediaItemInfo_Value(IT,"D_LENGTH",80) r.SelectAllMediaItems(0,false) r.SetMediaItemSelected(IT,true) r.UpdateArrange() r.SetEditCurPos(20,false,false) r.Main_OnCommand(1007,0)"""
        )
        time.sleep(1.5)
        L("r.Main_OnCommand(1016,0)")
        k.drag(X["val"], row(12), X["val"], row(12) - 10)
        first = notes().split(", ")
        at = [int(n.split("+")[0]) for n in first if "*" in n]
        T.check(
            "the list follows the playhead",
            at and abs(at[0] - (20 - 2) * 2 * 960) < 480 * 60 and at[0] > 480 * 50,
            at,
        )
        T.check(
            "no error window",
            not any("Error" in str(w) or "ReaScript" in str(w) for w in r.windows()),
            r.windows(),
        )
    finally:
        r.stop()


def test_big(T):
    """ten thousand notes in one region, 1200 regions, 200 markers: how long the work takes, what an idle panel costs"""
    import glob

    r = panel_lab()
    k = Keys(r.d, r)
    L = lambda c: r.lua(c)
    row = lambda i: EV + 20 * i

    def pid():
        for p in glob.glob("/proc/[0-9]*"):
            try:
                if (
                    os.path.basename(os.readlink(p + "/exe")) == "reaper"
                    and r.dir in open(p + "/cmdline").read()
                ):
                    return p
            except OSError:
                pass

    P = pid()
    ticks = lambda: sum(int(x) for x in open(P + "/stat").read().rsplit(")", 1)[1].split()[11:13])

    def cost(sec=3):
        a = ticks()
        time.sleep(sec)
        return (ticks() - a) / sec

    def show(v):
        L(f"PANEL({v})")
        wait(lambda: L("return tostring(PANEL())") == v)
        time.sleep(1.5)

    try:
        L("""EMPTY(1,1) math.randomseed(3) r.PreventUIRefresh(1) for t=0,59 do r.InsertTrackAtIndex(t,false) for i=0,19 do local it=r.CreateNewMIDIItemInProj(r.GetTrack(0,t),i*4,i*4+4) local tk=r.GetActiveTake(it) for n=0,7 do r.MIDI_InsertNote(tk,false,false,n*480,n*480+240,0,50+n,90,true) end end end
          BIG=r.CreateNewMIDIItemInProj(r.GetTrack(0,0),100,1400) local tk=r.GetActiveTake(BIG) for n=0,9999 do r.MIDI_InsertNote(tk,false,false,n*240,n*240+math.random(100,900),n%16,30+n%60,1+n%100,true) end r.MIDI_Sort(tk) for i=0,199 do r.AddProjectMarker(0,false,i*3,0,"m"..i,-1) end r.PreventUIRefresh(-1) r.UpdateArrange() r.Undo_OnStateChangeEx2(0,"base",-1,-1)
          function SUM() local tk=r.GetActiveTake(r.GetTrackMediaItem(r.GetTrack(0,0),20)) local _,n=r.MIDI_CountEvts(tk) local a,b,c,d=0,0,0,0 for i=0,n-1 do local _,_,_,s,e,ch,p,v=r.MIDI_GetNote(tk,i) a=a+s b=b+e c=c+p d=d+v end return ("%d %.0f %.0f %.0f %.0f"):format(n,a,b,c,d) end""")
        time.sleep(2)
        lib = lambda: (
            L('r.Main_OnCommand(r.NamedCommandLookup("_RSREAPERTINO_LIBRARY"),0)'),
            time.sleep(2.5),
        )
        # measured against the library: any running panel makes REAPER go round more often
        show("false")
        lib()
        base = min(cost(), cost())
        lib()
        show("true")
        for p in ("event", "marker", "tempo"):
            L(f'r.SetExtState("ReaPertinoLive","ListsPage","{p}",false)')
            time.sleep(1)
            c = min(cost(), cost(2))
            T.check(f"idle, {p}: no more than the library", c - base < 6, (c, base))
        L(
            'r.SetExtState("ReaPertinoLive","ListsPage","event",false) r.SelectAllMediaItems(0,false) r.SetMediaItemSelected(BIG,true) r.UpdateArrange()'
        )
        time.sleep(2)
        c = min(cost(), cost(2))
        T.check("idle, 10000 notes open", c - base < 8, (c, base))
        s0 = L("return SUM()").split()
        k.click(1720, row(3))
        t = time.time()
        k.press("down")
        k.press("down")
        T.check(
            "two steps with the arrow keys: under 1.5 s", time.time() - t < 1.5, time.time() - t
        )
        k.press("cmd+a")
        k.drag(X["num"], row(5), X["num"], row(5) - 4)
        k.seen(3, 8)
        s1 = L("return SUM()").split()
        T.check(
            "all notes two half tones up, nothing else changed",
            int(s1[3]) - int(s0[3]) == 20000 and s1[:3] + s1[4:] == s0[:3] + s0[4:],
            (s0, s1),
        )
        T.check("one undo step", L("return r.Undo_CanUndo2(0)") == "ReaPertino: Event number")
        t = time.time()
        k.press("cmd+z")
        T.until("undo", lambda: L("return SUM()").split() == s0, lambda: L("return SUM()"), 10)
        k.press("end")
        k.press("delete")
        k.seen(3, 8)
        T.check(
            "End and Delete: the last note is gone",
            L("return SUM()").split()[0] == "9999",
            L("return SUM()"),
        )
    finally:
        r.stop()


def test_look(T, variant="dark13"):
    from PIL import Image

    dark = variant == "dark13"
    r = panel_lab(variant)
    k = Keys(r.d, r)
    L = lambda c: r.lua(c)
    near = lambda a, b, t=4: max(abs(p - q) for p, q in zip(a, b)) <= t

    def pic():
        k.move(1300, 300)
        time.sleep(0.5)
        k.seen()
        r.shot(r.dir + "/p.png")
        return Image.open(r.dir + "/p.png").convert("RGB")

    # the box around everything that stands out from the background at the left upper corner
    def ink(im, box, least=70):
        x0, y0, x1, y1 = box
        b = im.getpixel((x0, y0))
        p = [
            (x, y)
            for y in range(y0, y1)
            for x in range(x0, x1)
            if max(abs(p - q) for p, q in zip(im.getpixel((x, y)), b)) > least
        ]
        return (
            (min(x for x, _ in p), min(y for _, y in p), max(x for x, _ in p), max(y for _, y in p))
            if p
            else None
        )

    def page(p):
        L(f'r.SetExtState("ReaPertinoLive","ListsPage","{p}",false)')
        k.seen(8)

    try:
        BLUE = (0, 98, 173) if dark else (52, 110, 182)
        L("r.SetMediaItemSelected(IT,true) r.UpdateArrange()")
        k.seen(12)
        im = pic()
        T.check("the tab is lit", near(im.getpixel((1640, 112)), BLUE, 8), im.getpixel((1640, 112)))
        T.check(
            "rows: 20 high, striped",
            not near(im.getpixel((1628, EV + 5)), im.getpixel((1628, EV + 25)), 1)
            and near(im.getpixel((1628, EV + 5)), im.getpixel((1628, EV + 45)), 1),
            [im.getpixel((1628, EV + 5 + 20 * i)) for i in range(3)],
        )
        b = [ink(im, (1627, EV - 9 + 20 * i, 1914, EV + 10 + 20 * i)) for i in range(4)]
        T.check(
            "the figures stand in the middle of their lines",
            all(q and abs((q[1] + q[3]) / 2 - (EV + 20 * i)) <= 1.5 for i, q in enumerate(b)),
            b,
        )
        e = [ink(im, (1680, EV - 9 + 20 * i, 1697, EV + 10 + 20 * i)) for i in range(4)]
        T.check("ticks end at the same place", len({q[2] for q in e if q}) == 1, e)
        e = [ink(im, (1865, EV - 9 + 20 * i, 1914, EV + 10 + 20 * i)) for i in (0, 1)]
        T.check("lengths too, before the bar", e[0][2] == e[1][2] < 1911, e)
        # the playhead: a white line between two events
        L("r.SetEditCurPos(2.3,false,false)")
        k.seen(6)
        im = pic()
        w = [
            y
            for y in range(EV - 12, EV + 90)
            if all(im.getpixel((x, y)) == (255, 255, 255) for x in (1630, 1700, 1800, 1900))
        ]
        T.check(
            "the playhead is one line after the second event",
            len(w) == 1 and abs(w[0] - (EV + 29)) <= 1,
            w,
        )
        k.click(1720, EV)
        im = pic()
        T.check(
            "the selected line",
            im.getpixel((1628, EV))[2] > im.getpixel((1628, EV))[0] + 60,
            im.getpixel((1628, EV)),
        )
        for p in ("marker", "tempo", "signature"):
            page(p)
            im = pic()
            b = [ink(im, (1650, LI - 9 + 20 * i, 1900, LI + 9 + 20 * i)) for i in range(2)]
            T.check(
                f"{p}: figures in the middle of their lines",
                all(q and abs((q[1] + q[3]) / 2 - (LI + 20 * i)) <= 1.5 for i, q in enumerate(b)),
                b,
            )
        # narrow, wide, low, a window by itself: no error, the last line ends above the foot
        for w, h in ((230, 520), (300, 180), (600, 300), (900, 398), (120, 90)):
            L("PANEL(false)")
            wait(lambda: L("return tostring(PANEL())") == "false")
            time.sleep(1.1)
            L(f'r.SetExtState("ReaPertino","place_lists","0 {w} {h} 20 130",true) PANEL(true)')
            wait(lambda: L("return tostring(PANEL())") == "true")
            time.sleep(0.7)
            [page(p) for p in ("event", "marker", "tempo", "signature")]
            T.check(
                f"{w}x{h}: runs without an error",
                L("return tostring(PANEL())") == "true"
                and not any("Error" in str(x) or "ReaScript" in str(x) for x in r.windows()),
                r.windows(),
            )
    finally:
        r.stop()


def test_ink(T, variant="dark13", scale="1"):
    """measured in pictures at 100, 150 or 200 %: figures of one place stand below each other, in the middle of their lines, and no column runs into the next one"""
    from PIL import Image

    k_ = float(scale)
    p_ = lambda v: int(v * k_ + 0.5)
    r = panel_lab(variant, **({"scale": k_} if k_ != 1 else {}))
    k = Keys(r.d, r)
    L = lambda c: r.lua(c)
    worst = {}

    def window(w, h):
        L("PANEL(false)")
        wait(lambda: L("return tostring(PANEL())") == "false")
        time.sleep(1.1)
        L(f'r.SetExtState("ReaPertino","place_lists","0 {p_(w)} {p_(h)} 100 150",true) PANEL(true)')
        wait(lambda: L("return tostring(PANEL())") == "true")
        time.sleep(1)

    def look(p, w):
        L(f'r.SetExtState("ReaPertinoLive","ListsPage","{p}",false)')
        k.move(1700, 40)
        k.seen(8)
        r.shot(os.environ.get("INK_OUT", r.dir) + "/p.png", f"{p_(w)}x800+100+150")
        return Image.open(os.environ.get("INK_OUT", r.dir) + "/p.png").convert("RGB")

    def columns_(im, y):  # the thin lines between the heads
        h = p_(21)
        b = im.getpixel((2, y + h // 2))
        on = lambda x: all(
            im.getpixel((x, yy)) != b and im.getpixel((x, yy)) == im.getpixel((x, y + h // 2))
            for yy in range(y + p_(4) + 1, y + h - p_(4) - 2)
        )
        return [0] + [x for x in range(2, im.width - 2) if on(x) and not on(x - 1)]

    def runs(im, x0, x1, y0, y1):  # pieces of ink from the right: (left, right, top, bottom)
        b = im.getpixel((2, (y0 + y1) // 2))
        o = []
        cur = None
        for x in range(x0, x1):
            ys = [
                y
                for y in range(y0 + 1, y1 - 1)
                if max(abs(p - q) for p, q in zip(im.getpixel((x, y)), b)) > 100
            ]
            if ys:
                cur = (
                    [cur[0], x, min(cur[2], *ys), max(cur[3], *ys)]
                    if cur
                    else [x, x, min(ys), max(ys)]
                )
            elif cur:
                o.append(cur)
                cur = None
        return (o + ([cur] if cur else []))[::-1]

    def measure(name, im, top, cols, rows, edges=True):
        c = columns_(im, top - p_(21))
        T.check(f"{name}: the columns are found", len(c) > max(cols), c)
        c = c + [im.width - p_(10)]
        for i in cols:
            if i + 1 >= len(c):
                continue
            place = {}
            ink = []
            mid = []
            for n in rows:
                y = top + p_(20) * n
                l = runs(im, c[i] + 1, c[i + 1], y, y + p_(20))
                if not l:
                    continue
                tall = max(q[3] - q[2] for q in l)
                dots = figs = 0
                for q in l:
                    if (
                        q[3] - q[2] < tall * 0.35
                        or q[1] - q[0] <= p_(2)
                        and q[3] - q[2] < tall * 0.8
                    ):
                        dots += 1
                        figs = 0
                        continue
                    # two figures that touch: counted, but not measured
                    two = q[1] - q[0] > 8.5 * k_
                    figs += 1 + two
                    if not two:
                        place.setdefault((dots, figs), []).append((q[0] + q[1]) / 2)
                    mid.append(((q[2] + q[3] + 1) / 2 - y - p_(20) / 2, q[2] - y, q[3] - y))
                ink.append((l[-1][0] - c[i], c[i + 1] - l[0][1]))
            wide = max((max(v) - min(v) for v in place.values()), default=99)
            worst[name] = max(worst.get(name, 0), wide / k_)
            T.check(
                f"{name}, column {i}: figures below each other",
                len(place) > 1 and wide <= 1.01 * k_ + 0.5,
                {q: (min(v), max(v)) for q, v in place.items()},
            )
            T.check(
                f"{name}, column {i}: in the middle of their lines, all at one height",
                mid
                and all(abs(m[0]) <= k_ for m in mid)
                and max(m[2] for m in mid) - min(m[2] for m in mid) <= 1,
                sorted(set(mid)),
            )
            if edges:
                T.check(
                    f"{name}, column {i}: free at both sides",
                    min(a for a, _ in ink) >= 2 and min(b for _, b in ink) >= 2,
                    ink,
                )

    try:
        L(
            """function INK() PIECE() for i=4,13 do r.MIDI_InsertNote(TK,false,false,i*473,i*473+97*i,i%16,28+i*7,9+i*8,true) end r.MIDI_DeleteCC(TK,0) r.MIDI_Sort(TK) for i=0,8 do r.AddProjectMarker2(0,true,20+i*7.77,23+i*6.77,"Mark "..i,-1,0) r.SetTempoTimeSigMarker(0,-1,-1,6+i*3,i%2*1.5,61+i*17.0371,0,0,i%3==0) end r.UpdateTimeline() r.SelectAllMediaItems(0,false) r.SetMediaItemSelected(IT,true) r.UpdateArrange() end INK()"""
        )
        k.seen(10)
        ev, li = p_(32) * 3 + p_(51) + p_(21), p_(32) * 3 + p_(21)
        window(300, 430)
        im = look("event", 300)
        measure("events", im, ev, (0, 2, 4, 5), range(1, 11))
        im = look("marker", 300)
        measure("markers", im, li, (1, 3), range(3, 11))
        im = look("tempo", 300)
        measure("tempos", im, li, (0, 1, 3), range(1, 10))
        # 230 wide with twelve beats to the bar, and times instead of bars: nothing runs into its neighbour
        # at 150 % the letters are a little wider: no room for the SMPTE position
        L("INK() r.SetTempoTimeSigMarker(0,-1,-1,50,0,140,12,8,false) r.UpdateTimeline()")
        k.seen(10)
        window(230, 430)
        im = look("event", 230)
        c = columns_(im, ev - p_(21))
        measure("events, 230 wide, 12/8", im, ev, (0, len(c) - 1), range(1, 11))
        im = look("tempo", 230)
        c = columns_(im, li - p_(21))
        measure(
            "tempos, 230 wide, 12/8",
            im,
            li,
            (0, 1) if k_ == 1.5 else (0, 1, len(c) - 1),
            range(1, 10),
        )

        L('r.SetExtState("ReaPertino","lists_time","1",true)')
        window(230, 430)
        im = look("event", 230)
        measure("events as time, 230 wide", im, ev, (0,), range(1, 11))
        im = look("tempo", 230)
        measure("tempos as time, 230 wide", im, li, (0, 1), range(1, 10))
        L('r.SetExtState("ReaPertino","lists_time","0",true)')
        # a low panel has no room for the filter buttons: it says that something is hidden, and brings it back
        L(
            'PIECE() r.SelectAllMediaItems(0,false) r.SetMediaItemSelected(IT,true) r.UpdateArrange() r.SetExtState("ReaPertino","lists_hide","note",true)'
        )
        window(300, 250)
        look("event", 300)
        im = look("event", 300)
        x, y = 100 + p_(292 - 30), 150 + p_(64) + p_(10)
        n = runs(
            im,
            4,
            im.width - p_(10),
            p_(64) + p_(22) + p_(32) + p_(21),
            p_(64) + p_(22) + p_(32) + p_(21) + p_(20),
        )
        T.check("a low panel shows the one event that is not hidden", len(n) > 3, n)
        k.move(x, y)
        time.sleep(0.2)
        k.button(1, 1)
        time.sleep(0.1)
        k.button(1, 0)
        k.seen(5)
        T.until(
            "Show All brings the notes back",
            lambda: L('return r.GetExtState("ReaPertino","lists_hide")') == "",
            lambda: L('return r.GetExtState("ReaPertino","lists_hide")'),
        )
        print(
            "  widest spread of a figure in pixels of 100 %:",
            {a: round(b, 2) for a, b in worst.items()},
        )
    finally:
        r.stop()


def main():
    T = Report(" ".join(["lists", *sys.argv[1:]]))
    names = sys.argv[1:] or ["events"]
    globals()["test_" + names[0]](T, *names[1:])
    return T.end()


if __name__ == "__main__":
    sys.exit(main())
